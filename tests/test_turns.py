"""The turns of the webcam's camera and its microphone: the file between the
two programs, the watch that asks for the camera, and the ear that closes the
microphone for the photo. No camera and no microphone: stand-ins throughout."""

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from robot import handsfree, hearing, turns, watch
from robot.handsfree import END_QUIET_CHUNKS, Ear
from tests import test_handsfree as hf
from tests import test_watch as tw


class TurnCase(unittest.TestCase):
    """The file is one in a temp folder: the tests' own setting is none."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "turns" / "camera-wanted"
        patch = mock.patch.dict(os.environ, {turns.FILE_ENV: str(self.file)})
        patch.start()
        self.addCleanup(patch.stop)


class TheFile(TurnCase):
    def test_the_tests_themselves_take_no_part(self):
        with mock.patch.dict(os.environ, {turns.FILE_ENV: "none"}):
            self.assertIsNone(turns.wanted_file())
            self.assertFalse(turns.ask())
            self.assertFalse(turns.camera_wanted())
            turns.done()  # and nothing to remove
        self.assertFalse(self.file.exists())

    def test_without_a_setting_it_is_in_the_temp_folder(self):
        with mock.patch.dict(os.environ, {turns.FILE_ENV: ""}):
            self.assertEqual(turns.wanted_file(),
                             Path(tempfile.gettempdir()) / turns.FILE_NAME)

    def test_asked_for_it_is_wanted_until_done(self):
        self.assertFalse(turns.camera_wanted())
        self.assertTrue(turns.ask())
        self.assertTrue(turns.camera_wanted())
        turns.done()
        self.assertFalse(turns.camera_wanted())
        turns.done()  # twice is harmless

    def test_one_left_behind_stops_counting(self):
        turns.ask()
        old = time.time() - turns.STALE - 1
        os.utime(self.file, (old, old))
        self.assertFalse(turns.camera_wanted())
        self.assertTrue(turns.ask())  # asked again, it counts from now
        self.assertTrue(turns.camera_wanted())

    def test_one_from_a_time_yet_to_come_does_not_count_either(self):
        # The Pi has no clock of its own: a network can set it back.
        turns.ask()
        later = time.time() + turns.STALE + 60
        os.utime(self.file, (later, later))
        self.assertFalse(turns.camera_wanted())

    def test_a_file_that_cannot_be_written_is_no_wish(self):
        self.file.parent.mkdir(parents=True)
        self.file.mkdir()  # a folder where the file would be
        self.assertFalse(turns.ask())

    def test_waiting_ends_when_the_camera_is_free(self):
        turns.ask()
        naps = []

        def nap(seconds):
            naps.append(seconds)
            if len(naps) == 3:
                turns.done()

        self.assertTrue(turns.wait_until_free(10, sleep=nap))
        self.assertEqual(len(naps), 3)

    def test_waiting_ends_at_its_limit(self):
        turns.ask()
        clock = iter(range(100))
        self.assertFalse(turns.wait_until_free(5, sleep=lambda s: None,
                                               clock=lambda: next(clock)))
        self.assertTrue(turns.camera_wanted())


class TheController(unittest.TestCase):
    def controller(self, device_path, driver):
        def readlink(path):
            if driver is None:
                raise OSError("no such link")
            self.asked = path
            return "../../../../bus/platform/drivers/" + driver

        return watch.camera_controller(realpath=lambda path: device_path, readlink=readlink)

    def test_the_older_boards_have_the_kind_that_needs_turns(self):
        found = self.controller(
            "/sys/devices/platform/soc/3f980000.usb/usb1/1-1/1-1:1.0", "dwc_otg")
        self.assertEqual(found, "dwc_otg")
        self.assertIn("3f980000.usb", self.asked)  # the root hub's parent is asked
        self.assertIn(found, watch.TURN_DRIVERS)

    def test_the_pi_4_has_another(self):
        found = self.controller(
            "/sys/devices/platform/scb/fd500000.pcie/pci0000:00/0000:00:00.0/0000:01:00.0/"
            "usb1/1-1/1-1.4/1-1.4:1.0", "xhci_hcd")
        self.assertEqual(found, "xhci_hcd")
        self.assertNotIn(found, watch.TURN_DRIVERS)

    def test_no_camera_or_no_driver_is_no_answer(self):
        self.assertEqual(self.controller("/sys/class/video4linux/video0/device", "dwc_otg"), "")
        self.assertEqual(self.controller("/sys/devices/platform/soc/x.usb/usb1/1-1", None), "")

    def test_the_setting_decides_before_the_board_does(self):
        with mock.patch.object(watch, "camera_controller", return_value="dwc_otg") as asked, \
                mock.patch.object(watch, "fiq_streams", return_value=True):
            for given, needed in (("yes", True), ("no", False), ("", True), ("perhaps", True)):
                with mock.patch.dict(os.environ, {watch.TURNS_ENV: given}):
                    self.assertEqual(watch.turns_needed(), needed, given)
            self.assertEqual(asked.call_count, 2)
        with mock.patch.object(watch, "camera_controller", return_value="xhci_hcd"), \
                mock.patch.dict(os.environ, {watch.TURNS_ENV: ""}):
            self.assertFalse(watch.turns_needed())
        with mock.patch.object(watch, "camera_controller", side_effect=OSError("no /sys")), \
                mock.patch.dict(os.environ, {watch.TURNS_ENV: ""}):
            self.assertFalse(watch.turns_needed())

    def mask(self, text):
        """Whether the fast interrupt has the streams, with `text` as the
        driver's fiq_fsm_mask (None: no such file)."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fiq_fsm_mask"
            if text is not None:
                path.write_text(text, encoding="ascii")
            return watch.fiq_streams(str(path))

    def test_bit_2_of_the_mask_is_the_fast_interrupts_part_in_streams(self):
        self.assertTrue(self.mask("15\n"))   # as the driver comes
        self.assertTrue(self.mask("7\n"))
        self.assertFalse(self.mask("3\n"))   # dwc_otg.fiq_fsm_mask=0x3 on the boot line
        self.assertFalse(self.mask("0x3\n"))
        self.assertFalse(self.mask("0\n"))

    def test_a_mask_that_cannot_be_read_is_taken_as_the_drivers_own(self):
        self.assertTrue(self.mask(None))
        self.assertTrue(self.mask("\n"))
        self.assertTrue(self.mask("Y\n"))

    def test_with_that_part_off_dwc_otg_takes_no_turns(self):
        with mock.patch.dict(os.environ, {watch.TURNS_ENV: ""}):
            with mock.patch.object(watch, "camera_controller", return_value="dwc_otg"):
                with mock.patch.object(watch, "fiq_streams", return_value=False):
                    self.assertFalse(watch.turns_needed())
                with mock.patch.object(watch, "fiq_streams", return_value=True):
                    self.assertTrue(watch.turns_needed())
            # The other driver for that controller has no such mask: untried, so turns.
            with mock.patch.object(watch, "camera_controller", return_value="dwc2"), \
                    mock.patch.object(watch, "fiq_streams", return_value=False):
                self.assertTrue(watch.turns_needed())
        # And the setting still overrules what the board says.
        with mock.patch.dict(os.environ, {watch.TURNS_ENV: "yes"}), \
                mock.patch.object(watch, "camera_controller", return_value="dwc_otg"), \
                mock.patch.object(watch, "fiq_streams", return_value=False):
            self.assertTrue(watch.turns_needed())


class TheWatchAsks(TurnCase):
    def turn(self, needed=True, busy=lambda: False):
        self.naps = []
        clock = iter(range(1000))
        return watch.camera_turn(needed=lambda: needed, busy=busy, sleep=self.naps.append,
                                 clock=lambda: next(clock))

    def test_where_no_turns_are_needed_nothing_is_asked(self):
        self.assertTrue(self.turn(needed=False))
        self.assertFalse(self.file.exists())
        self.assertEqual(self.naps, [])

    def test_in_a_test_nothing_is_asked_and_the_board_is_not_looked_at(self):
        looked = []
        with mock.patch.dict(os.environ, {turns.FILE_ENV: "none"}):
            self.assertTrue(watch.camera_turn(needed=lambda: looked.append(1) or True,
                                              busy=lambda: True, sleep=lambda s: None))
        self.assertEqual(looked, [])

    def test_with_no_recorder_running_the_camera_is_asked_for_and_had(self):
        self.assertTrue(self.turn())
        self.assertTrue(turns.camera_wanted())  # an ear that starts now waits
        self.assertEqual(self.naps, [watch.TURN_SETTLE])

    def test_it_waits_for_the_recorder_to_end(self):
        answers = iter([True, True, False])
        self.assertTrue(self.turn(busy=lambda: next(answers)))
        self.assertEqual(self.naps, [watch.TURN_SETTLE, watch.TURN_POLL, watch.TURN_POLL])

    def test_a_recorder_that_goes_on_means_no_photo(self):
        self.assertFalse(self.turn(busy=lambda: True))
        self.assertGreater(len(self.naps), 2)
        self.assertFalse(turns.camera_wanted())  # the wish is taken back at once

    def test_the_recorder_is_arecord(self):
        with tempfile.TemporaryDirectory() as proc:
            for number, name in (("10", "python"), ("11", "aplay")):
                Path(proc, number).mkdir()
                Path(proc, number, "comm").write_text(name + "\n", encoding="ascii")
            self.assertFalse(watch.recording(proc))
            Path(proc, "12").mkdir()
            Path(proc, "12", "comm").write_text("arecord\n", encoding="ascii")
            self.assertTrue(watch.recording(proc))


class TheLookTakesItsTurn(tw.WatchCase, TurnCase):
    def setUp(self):
        tw.WatchCase.setUp(self)
        TurnCase.setUp(self)
        self.on()

    def look_with(self, turn, photo=None):
        def take(path):
            self.photos.append(path)
            self.wanted_during_photo = turns.camera_wanted()
            path.write_bytes(b"jpeg")

        return watch.look(self.datadir, photo=photo or take, ask=lambda picture, work: "PERSON",
                          say=self.said.append, in_use=lambda: "", turn=turn)

    def test_the_camera_is_wanted_for_the_photo_and_no_longer(self):
        worked, line = self.look_with(lambda: turns.ask())
        self.assertTrue(worked, line)
        self.assertTrue(self.wanted_during_photo)
        self.assertFalse(turns.camera_wanted())

    def test_a_photo_that_fails_gives_the_microphone_back_too(self):
        def no_photo(path):
            raise watch.LookFailed("no photo: the camera did not answer in time")

        worked, line = self.look_with(lambda: turns.ask(), photo=no_photo)
        self.assertFalse(worked)
        self.assertFalse(turns.camera_wanted())

    def test_without_its_turn_there_is_no_look_and_nothing_changes(self):
        turns.ask()
        worked, line = self.look_with(lambda: False)
        self.assertEqual((worked, line), (True, watch.SKIPPED))
        self.assertEqual(self.photos, [])
        self.assertEqual(watch.read_state(self.datadir), {})
        self.assertFalse(turns.camera_wanted())  # and the wish is taken back

    def test_the_status_says_so_where_turns_are_taken(self):
        with mock.patch.dict(os.environ, {watch.TURNS_ENV: "yes"}):
            lines = watch.status(self.datadir, timer=self.timer)
        self.assertTrue(any("take turns" in line for line in lines), lines)
        with mock.patch.dict(os.environ, {watch.TURNS_ENV: "no"}):
            lines = watch.status(self.datadir, timer=self.timer)
        self.assertFalse(any("take turns" in line for line in lines), lines)


class TheEarGivesTheMicrophoneUp(TurnCase):
    ear = hf.TheEar.ear

    def quiet(self):
        return hf.FakeRecorder(hf.stream((20, hf.ROOM)))

    def nudge(self, recorder):
        """One more tenth of a second of the room: the ear looks at the file
        between two readings, and a stand-in gives sound only when told to."""
        recorder.give([hf.chunk(hf.ROOM)])

    def test_while_nobody_speaks_it_closes_for_the_photo_and_opens_after_it(self):
        first, second = self.quiet(), hf.FakeRecorder(hf.SAID)
        ear = self.ear([first, second], lambda wav: "Still here.")
        ear.start()
        self.assertTrue(hf.until(lambda: ear.state == handsfree.LISTENING))
        turns.ask()
        self.assertTrue(hf.until(lambda: self.nudge(first) or first.killed))
        self.assertTrue(hf.until(lambda: ear.state == handsfree.CAMERA))
        time.sleep(0.2)
        self.assertEqual(self.popen.call_count, 1)  # not opened while the camera is wanted
        self.assertNotIn(handsfree.CAMERA, handsfree.LIT)
        turns.done()
        self.assertTrue(hf.until(lambda: ear.take() == "Still here."))
        self.assertEqual(self.popen.call_count, 2)
        self.assertEqual((ear.problem, ear.note), ("", ""))  # nothing went wrong

    def test_not_in_the_middle_of_what_somebody_says(self):
        first = hf.FakeRecorder(hf.stream((15, hf.ROOM), (10, hf.VOICE)))
        second = self.quiet()
        ear = self.ear([first, second], lambda wav: "Let me finish.")
        ear.start()
        self.assertTrue(hf.until(lambda: ear.state == handsfree.HEARING))
        turns.ask()
        first.give([hf.chunk(hf.VOICE)] * 5)
        time.sleep(0.2)
        self.assertFalse(first.killed)
        self.assertEqual(ear.state, handsfree.HEARING)
        first.give([hf.chunk(hf.ROOM)] * END_QUIET_CHUNKS)
        self.assertTrue(hf.until(lambda: ear.take() == "Let me finish."))
        self.assertTrue(hf.until(lambda: self.nudge(first) or first.killed))  # and then it does
        turns.done()
        self.assertTrue(hf.until(lambda: self.popen.call_count == 2))

    def test_started_during_a_photo_it_opens_the_microphone_after_it(self):
        turns.ask()
        ear = self.ear(hf.FakeRecorder(hf.SAID), lambda wav: "Hello.")
        self.assertTrue(ear.start())
        self.assertTrue(hf.until(lambda: ear.state == handsfree.CAMERA))
        time.sleep(0.2)
        self.assertEqual(self.popen.call_count, 0)
        turns.done()
        self.assertTrue(hf.until(lambda: ear.take() == "Hello."))
        self.assertEqual((ear.problem, ear.note), ("", ""))

    def test_a_stop_during_the_photo_is_at_once_and_opens_nothing(self):
        first = self.quiet()
        ear = self.ear([first], lambda wav: "")
        ear.start()
        self.assertTrue(hf.until(lambda: ear.state == handsfree.LISTENING))
        turns.ask()
        self.assertTrue(hf.until(lambda: self.nudge(first) or ear.state == handsfree.CAMERA))
        started = time.monotonic()
        ear.stop()
        self.assertLess(time.monotonic() - started, 2)
        self.assertFalse(ear._thread.is_alive())
        self.assertEqual((ear.problem, self.popen.call_count), ("", 1))

    def test_a_microphone_that_will_not_open_after_the_photo_is_tried_again(self):
        first = self.quiet()
        ear = self.ear([first, OSError("no such device"), hf.FakeRecorder(hf.SAID)],
                       lambda wav: "Back again.")
        ear.start()
        self.assertTrue(hf.until(lambda: ear.state == handsfree.LISTENING))
        turns.ask()
        self.assertTrue(hf.until(lambda: self.nudge(first) or first.killed))
        turns.done()
        self.assertTrue(hf.until(lambda: ear.take() == "Back again."))
        self.assertEqual(ear.problem, "")
        self.assertIn("after the camera's photo", ear.note)

    def test_a_recorder_is_not_started_again_into_a_photo(self):
        ear = self.ear(hf.FakeRecorder(hf.SAID), lambda wav: "")
        turns.ask()
        found = []
        thread = threading.Thread(target=lambda: found.append(ear._reopen(0)), daemon=True)
        thread.start()
        time.sleep(0.3)
        self.assertEqual(self.popen.call_count, 0)
        turns.done()
        thread.join(timeout=5)
        self.assertEqual(self.popen.call_count, 1)
        self.assertEqual(found[0][1], 1)


class ARecordingWaitsForThePhoto(unittest.TestCase):
    def test_the_recorder_starts_once_the_camera_is_free(self):
        order = []
        process = mock.Mock(returncode=0)
        process.communicate.return_value = (b"\0\0" * hearing.RATE * 2, b"")
        with mock.patch.object(hearing.turns, "wait_until_free",
                               side_effect=lambda limit: order.append(("wait", limit))), \
                mock.patch.object(hearing.subprocess, "Popen",
                                  side_effect=lambda *a, **k: order.append("record") or process):
            hearing.record(1, "mic")
        self.assertEqual(order, [("wait", hearing.CAMERA_WAIT), "record"])


if __name__ == "__main__":
    unittest.main()
