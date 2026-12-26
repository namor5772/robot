"""The measuring program (scripts/head_measure.py): its arithmetic on made-up
pictures, the frames of a stream, and its walks, bursts, tours and saves with
a stand-in for the camera and the stand-in chip of the head's own tests. No
camera is opened, no servo is moved, and nothing is written outside a folder
of the test's own. It needs numpy and Pillow, as the program does: where they
are missing, as on the desktop, the whole file is skipped."""

import contextlib
import importlib.util
import io
import math
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robot import head, watch
from tests.test_head import HeadCase, counts

REPO = Path(__file__).resolve().parent.parent
if not all(importlib.util.find_spec(name) for name in ("numpy", "PIL")):
    raise unittest.SkipTest("needs numpy and Pillow: pip install -r requirements-yoloe.txt")

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

_spec = importlib.util.spec_from_file_location("head_measure",
                                               REPO / "scripts" / "head_measure.py")
measure = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(measure)

W, H, FOCAL, US = measure.W, measure.H, measure.FOCAL, measure.US
# One made-up picture, wide and high enough to cut frames from at any place a
# test turns its camera to, with detail as fine as a frame of the camera has.
PICTURE = measure.made_up(H + 700, W + 900, detail=0.04)


def view(right: int = 0, up: int = 0) -> "measure.Frame":
    """What a camera turned so many pixels to the right and up would see: what
    is further right and higher in the picture."""
    y0, x0 = 350 - up, 450 + right
    return measure.Frame(np.ascontiguousarray(PICTURE[y0:y0 + H, x0:x0 + W]))


def degrees(pixels: float) -> float:
    """The turn that slides the picture by so many pixels."""
    return math.degrees(2 * math.atan(pixels / 2 / FOCAL))


class TheArithmetic(unittest.TestCase):
    def setUp(self):
        measure.reset()
        self.addCleanup(measure.reset)

    def test_what_slides_left_in_the_picture_the_camera_turned_right_of(self):
        seen = measure.measure(view(), view(right=74))
        self.assertTrue(seen["ok"] and seen["fine"])
        self.assertAlmostEqual(seen["right"], degrees(74), delta=0.03)  # 6.4 degrees
        self.assertAlmostEqual(seen["up"], 0.0, delta=0.03)
        self.assertAlmostEqual(seen["roll"], 0.0, delta=0.05)
        seen = measure.measure(view(), view(right=-120))
        self.assertAlmostEqual(seen["right"], -degrees(120), delta=0.05)

    def test_what_slides_down_in_the_picture_the_camera_tilted_up_from(self):
        seen = measure.measure(view(), view(up=40))
        self.assertAlmostEqual(seen["up"], degrees(40), delta=0.03)
        self.assertAlmostEqual(seen["right"], 0.0, delta=0.03)
        seen = measure.measure(view(), view(right=-30, up=-25))
        self.assertAlmostEqual(seen["up"], -degrees(25), delta=0.05)
        self.assertAlmostEqual(seen["right"], -degrees(30), delta=0.05)

    def test_frames_that_share_nothing_are_no_match(self):
        other = measure.Frame(np.ascontiguousarray(view().img[::-1, ::-1]))
        seen = measure.measure(view(), other)
        self.assertFalse(seen["ok"])
        self.assertLess(seen["q"], measure.QMIN)
        self.assertIsNone(seen["roll"])
        self.assertIn("NO MATCH", measure.told(seen))

    def test_a_turn_of_the_picture_about_its_middle(self):
        seen = measure.measure(view(), measure.turned_back(view(), -1.0))  # clockwise
        self.assertAlmostEqual(seen["roll"], 1.0, delta=0.08)
        self.assertAlmostEqual(seen["right"], 0.0, delta=0.05)
        seen = measure.measure(view(), measure.turned_back(view(), 0.5))
        self.assertAlmostEqual(seen["roll"], -0.5, delta=0.08)

    def test_a_turn_of_several_degrees_is_found_by_turning_the_picture_back(self):
        turned = measure.turned_back(view(right=20, up=8), -5.6)
        self.assertFalse(measure.measure(view(), turned)["fine"])  # too much for the plain way
        seen = measure.measure_spin(view(), turned)
        self.assertTrue(seen["ok"])
        self.assertAlmostEqual(seen["roll"], 5.6, delta=0.1)
        self.assertAlmostEqual(seen["right"], degrees(20), delta=0.1)
        self.assertAlmostEqual(seen["up"], degrees(8), delta=0.1)

    def test_a_smooth_picture_has_the_turn_of_its_two_sides_read_low(self):
        # What the note on turned_about() says, held to: detail eight pixels
        # across in place of four, and a turn of one degree reads a tenth less.
        # Turning the picture back until it fits does not lean that way.
        smooth = measure.Frame(measure.made_up(H, W, detail=0.02))
        seen = measure.measure(smooth, measure.turned_back(smooth, -1.0))
        self.assertAlmostEqual(seen["roll"], 0.9, delta=0.07)
        spun = measure.measure_spin(smooth, measure.turned_back(smooth, -3.0))
        self.assertAlmostEqual(spun["roll"], 3.0, delta=0.1)

    def test_two_frames_too_far_apart_to_match_whole_are_matched_by_their_sides(self):
        found = measure.far_apart(view(right=-200), view(right=200))
        self.assertTrue(found)
        quality, right, up, _ = found[0]
        self.assertGreater(quality, measure.QMIN)
        self.assertAlmostEqual(right, degrees(400), delta=0.5)  # 33.6 degrees
        self.assertAlmostEqual(up, 0.0, delta=0.3)
        self.assertEqual(measure.far_apart(view(), measure.Frame(view().img[::-1, ::-1].copy())),
                         [])

    def test_a_strip_of_the_picture_is_enough_for_a_shift_to_the_side(self):
        measure.ROWS[:] = [0, 96]
        a, b = view(), view(right=74)
        seen = measure.measure(a, b)
        self.assertTrue(seen["ok"])
        self.assertAlmostEqual(seen["right"], degrees(74), delta=0.05)
        self.assertEqual(measure.band(a).img.shape, (96, W))
        self.assertIs(measure.band(a), measure.band(a))  # cut once
        measure.reset()
        self.assertIs(measure.band(a), a)

    def test_the_figures_it_shares_with_the_watch(self):
        self.assertEqual(measure.VIEW_ACROSS, watch.VIEW_ACROSS)
        self.assertEqual(measure.WATCH_FLAG, watch.FLAG_NAME)


class TheStream(unittest.TestCase):
    def jpeg(self, pixels) -> bytes:
        out = io.BytesIO()
        Image.fromarray(pixels).save(out, "JPEG", quality=90)
        return out.getvalue()

    def test_whole_frames_come_out_of_a_stream_cut_anywhere(self):
        pictures = [self.jpeg(np.full((36, 64), grey, dtype=np.uint8)) for grey in (10, 120, 240)]
        stream = b"junk" + b"".join(pictures) + measure.Frames.MARK
        frames, got = measure.Frames(), []
        for start in range(0, len(stream), 97):
            got += frames.feed(stream[start:start + 97])
        self.assertEqual(got, pictures)
        self.assertEqual(frames.feed(b""), [])  # the last one has not ended yet

    def test_a_frame_of_the_camera_is_made_grey_and_small(self):
        ramp = np.tile((np.arange(1280) // 5).astype(np.uint8), (720, 1))
        picture = measure.decode(self.jpeg(np.dstack([ramp, ramp, ramp])))
        self.assertEqual(picture.shape, (H, W))
        self.assertEqual(picture.dtype, np.float32)
        self.assertAlmostEqual(float(picture[180, 320]), 128, delta=3)


class Camera:
    """What the camera would see: the made-up picture, slid by where the
    stand-in chip has the two servos. A servo can be given a place it cannot
    pass or a way of lagging, and part of the view can be bare."""

    def __init__(self, chip):
        self.chip = chip
        self.stops = {}  # channel: the shortest and the longest pulse the servo reaches
        self.lag = None  # (channel, pulse) -> the pulse the servo really stands at
        self.bare = None  # degrees to the right between which there is nothing to see
        self.fail_after = None  # frames after which the camera sends no more
        self.asked = self.opened = self.closed = 0

    def place(self, channel) -> float:
        """Degrees to the right (channel 0) or up (channel 1): 10 us a degree
        from 1500, a longer pulse to the left and down."""
        count = self.chip.count(channel)
        us = count * US if count else 1500.0
        low, high = self.stops.get(channel, (0, 9999))
        us = min(max(us, low), high)
        if self.lag:
            us = self.lag(channel, us)
        return (1500.0 - us) / 10.0

    def fresh(self, skip=3, timeout=6.0):
        self.asked += 1
        if self.fail_after is not None and self.asked > self.fail_after:
            raise measure.MeasureError("the camera sends no frames")
        right, up = self.place(0), self.place(1)
        if self.bare and self.bare[0] < right < self.bare[1]:
            return np.full((H, W), 128, dtype=np.float32)
        # So many pixels a degree, as in the middle of a real picture, and no
        # further than the made-up picture reaches.
        across = max(-440, min(440, round(FOCAL * math.radians(right))))
        above = max(-340, min(340, round(FOCAL * math.radians(up))))
        return view(across, above).img

    def close(self):
        self.closed += 1


class Measuring(HeadCase):
    """The stand-in chip and bus of the head's tests, a head tuned at 10 us a
    degree, the camera above, and a folder for the frames."""

    def setUp(self):
        super().setUp()
        frames = tempfile.TemporaryDirectory()
        self.addCleanup(frames.cleanup)
        self.frames = Path(frames.name) / "frames"
        self.camera = Camera(self.chip)

        def open_camera():
            self.camera.opened += 1
            return self.camera

        for patch in (mock.patch.dict(os.environ, {measure.WORK_ENV: str(self.frames)}),
                      mock.patch.object(measure, "open_camera", open_camera),
                      mock.patch.object(measure, "board_health", lambda: "well"),
                      mock.patch.object(measure, "STILL_WAIT", 0.0)):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(measure.reset)
        head.save_servo(head.Servo("pan", 0, 1500, -10.0, 600, 2400, True, True))
        head.save_servo(head.Servo("tilt", 1, 1500, -10.0, 600, 2400, True, True))

    def held(self, name: str, us: float) -> None:
        """Have the servo stand at a pulse, held, as after a burst and a hold."""
        with head.open_bus() as bus:
            head.ready_board(bus).set_pulse(head.find_servo(name).channel, us)
        self.chip.writes.clear()

    def line(self, *words):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = measure.run(list(words))
        return code, out.getvalue()

    def turned(self, said: str, which: str = "right") -> float:
        """What a walk said the view turned by in all."""
        return float(re.search(r"the view turned right ([-+.\d]+), up ([-+.\d]+)",
                               said).group(1 if which == "right" else 2))


class Walking(Measuring):
    def test_a_walk_adds_up_what_the_camera_saw(self):
        self.held("pan", 1500)
        code, said = self.line("walk", "pan", "1205", "97.6")
        self.assertEqual(code, 0, said)
        self.assertIn("walk ended (arrived): pan at 1205.4 us", said)
        self.assertEqual(self.chip.count(0), counts(1205))
        self.assertFalse(self.chip.off(0))  # held where it arrived
        # Three steps of 20 of the chip's: 292.8 us, 29.28 degrees to the right.
        self.assertAlmostEqual(self.turned(said), 29.28, delta=0.3)
        self.assertIn("full steps: 3", said)
        self.assertEqual(self.camera.opened, 1)
        self.assertEqual(self.camera.closed, 1)

    def test_tilt_is_walked_by_how_far_the_view_goes_up(self):
        self.held("tilt", 1500)
        code, said = self.line("walk", "tilt", "1596", "48.8")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.chip.count(1), counts(1596))
        self.assertAlmostEqual(self.turned(said, "up"), -9.76, delta=0.3)  # a longer pulse: down
        self.assertEqual(self.chip.sent(0), [])

    def test_a_place_it_cannot_pass_ends_the_walk_and_takes_the_servo_back(self):
        self.held("pan", 1500)
        self.camera.stops[0] = (counts(1400) * US, 9999)
        code, said = self.line("walk", "pan", "1205", "97.6")
        self.assertEqual(code, 0, said)
        self.assertIn("walk ended (STOP: the step 1400.6 -> 1303.0 us gave", said)
        self.assertEqual(self.chip.count(0), counts(1400))  # back at its last full step
        self.assertTrue((self.frames / "stop_pan.jpg").exists())

    def test_a_step_that_sticks_is_noted_and_the_walk_goes_on(self):
        # The servo stands half a step short once, and catches up on the next.
        self.held("pan", 1500)
        stuck = counts(1400) * US
        self.camera.lag = lambda channel, us: us + 24.4 if abs(us - stuck) < 1 else us
        code, said = self.line("walk", "pan", "1303", "48.8")
        self.assertEqual(code, 0, said)
        self.assertIn("a short step", said)
        self.assertIn("walk ended (arrived)", said)
        self.assertEqual(self.chip.count(0), counts(1303))
        self.assertAlmostEqual(self.turned(said), 19.52, delta=0.3)

    def test_two_short_steps_in_a_row_end_it(self):
        # From 1449 us on something gives way a little and no more: every
        # step moves the view by four tenths of what it should.
        self.held("pan", 1500)
        soft = counts(1449) * US
        self.camera.lag = lambda channel, us: us if us >= soft else soft - (soft - us) * 0.4
        code, said = self.line("walk", "pan", "1205", "48.8")
        self.assertEqual(code, 0, said)
        self.assertEqual(said.count("a short step"), 1)
        self.assertIn("walk ended (STOP", said)
        self.assertEqual(self.chip.count(0), counts(1400))  # where the first short step left it

    def test_where_nothing_can_be_told_it_goes_back(self):
        self.held("pan", 1500)
        self.camera.bare = (15, 99)
        code, said = self.line("walk", "pan", "1205", "97.6")
        self.assertEqual(code, 0, said)
        self.assertIn("walk ended (BLIND at 1303.0 us", said)
        self.assertEqual(self.chip.count(0), counts(1400))
        self.assertTrue((self.frames / "blind_pan.jpg").exists())

    def test_over_ground_known_to_be_free_what_cannot_be_told_is_left_out(self):
        self.held("pan", 1500)
        self.camera.bare = (15, 25)
        code, said = self.line("walk", "pan", "1205", "97.6", "30", "-", "free")
        self.assertEqual(code, 0, said)
        self.assertIn("walk ended (arrived)", said)
        self.assertIn("2 steps could not be told and are left out", said)
        self.assertEqual(self.chip.count(0), counts(1205))

    def test_a_walk_can_look_for_a_view_it_has_kept(self):
        self.held("pan", 1500)
        code, said = self.line("ref", "home", ",", "walk", "pan", "1693", "97.6", "30", "-",
                               "free", ",", "walk", "pan", "1205", "97.6", "30", "home")
        self.assertEqual(code, 0, said)
        self.assertIn("walk ended (FOUND home", said)
        self.assertEqual(self.chip.count(0), counts(1500))
        self.assertEqual(self.camera.opened, 1)  # one opening for the three commands

    def test_a_servo_that_is_not_held_is_not_walked(self):
        code, said = self.line("walk", "pan", "1205")
        self.assertEqual(code, 1)
        self.assertIn("Not done: pan is not held at a pulse the chip knows", said)
        self.assertEqual(self.chip.sent(0), [])
        self.assertEqual(self.camera.closed, self.camera.opened)

    def test_whatever_goes_wrong_in_a_walk_the_servo_is_let_go(self):
        self.held("pan", 1500)
        self.camera.fail_after = 5  # in the middle of the second step
        code, said = self.line("walk", "pan", "1205", "97.6")
        self.assertEqual(code, 1)
        self.assertIn("pan let go after an error", said)
        self.assertIn("Not done: the camera sends no frames.", said)
        self.assertTrue(self.chip.off(0))
        self.assertEqual(self.camera.closed, 1)

    def test_its_pulses_are_the_ones_any_servo_is_sent_and_no_others(self):
        # Past the servo's saved limits, on purpose, and never past the chip's.
        self.held("pan", 2400)
        code, said = self.line("walk", "pan", "2600", "48.8", "30", "-", "free")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.chip.count(0), head.MAX_COUNT)
        self.assertLessEqual(max(self.chip.sent(0)), head.MAX_COUNT)
        # So far round the stand-in's camera sees nothing move: said, not divided by.
        self.assertIn("the view did not move", said)


class TheFirstMoves(Measuring):
    BURST = 313 * US  # 1527.44 us: 2.74 degrees down for the stand-in's tilt

    def test_a_burst_is_the_pulse_on_for_a_moment_and_off_again(self):
        code, said = self.line("burst", "tilt", f"{self.BURST:.2f}")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.chip.count(1), 313)
        self.assertTrue(self.chip.off(1))
        self.assertIn(0.06, self.pauses)  # three pulses, not two
        self.assertAlmostEqual(head.remembered()[1], self.BURST, places=1)
        seen = re.search(r"burst of 0\.06 s at 1527\.4 us on tilt: right +([-+.\d]+) +up "
                         r"+([-+.\d]+)", said)
        self.assertAlmostEqual(float(seen.group(2)), -2.74, delta=0.2)

    def test_hold_goes_on_sending_the_pulse_the_chip_has(self):
        self.line("burst", "tilt", f"{self.BURST:.2f}")
        code, said = self.line("hold", "tilt")
        self.assertEqual(code, 0, said)
        self.assertFalse(self.chip.off(1))
        self.assertEqual(self.chip.count(1), 313)
        self.assertIn("tilt held at 1527.4 us (it was let go)", said)

    def test_there_is_nothing_to_hold_before_a_burst(self):
        code, said = self.line("hold", "pan")
        self.assertEqual(code, 1)
        self.assertIn("Not done: the chip has no pulse for pan: burst first.", said)

    def test_release_lets_go(self):
        self.held("pan", 1500)
        self.assertEqual(self.line("release", "pan")[0], 0)
        self.assertTrue(self.chip.off(0))

    def test_with_the_watch_on_neither_the_camera_nor_a_servo_is_touched(self):
        (self.data / watch.FLAG_NAME).write_text("", encoding="utf-8")
        self.held("pan", 1500)
        for words in (("walk", "pan", "1205"), ("burst", "pan", "1500"), ("ref", "a"),
                      ("to", "pan", "10"), ("status", ",", "release")):
            code, said = self.line(*words)
            self.assertEqual(code, 1, words)
            self.assertIn("Not done: the watch is on.", said)
        self.assertEqual(self.chip.writes, [])
        self.assertEqual(self.camera.opened, 0)
        code, said = self.line("status")  # which moves nothing
        self.assertEqual(code, 0, said)
        self.assertIn("the watch is ON", said)


class ByTheSavedFigures(Measuring):
    def test_a_tour_is_what_was_asked_against_what_the_camera_saw(self):
        code, said = self.line("to", "pan", "0", ",", "tour", "pan", "5", "10", "5", "0")
        self.assertEqual(code, 0, said)
        seen = [(float(a), float(b)) for a, b in
                re.findall(r"asked +([-+.\d]+) +seen +([-+.\d]+)", said)]
        self.assertEqual([asked for asked, _ in seen], [5, 10, 5, 0])
        for asked, saw in seen:
            self.assertAlmostEqual(saw, asked, delta=0.3)
        self.assertEqual(self.chip.count(0), counts(1500))

    def test_a_tour_needs_to_know_where_the_servo_stands(self):
        code, said = self.line("tour", "pan", "5")
        self.assertEqual(code, 1)
        self.assertIn("Not done: where pan stands is not known", said)

    def test_save_hands_its_figures_to_the_program_and_moves_nothing(self):
        head.save_servo(head.Servo("tilt", 1, 1500, -10.0, 600, 2400, False, True))
        code, said = self.line("save", "tilt", "1708.0", "-9.4", "1000.4", "2498.6", "-10.8")
        self.assertEqual(code, 0, said)
        self.assertEqual(head.saved_servos()["tilt"],
                         head.Servo("tilt", 1, 1708.0, -9.4, 1000.4, 2498.6, False, True, -10.8))
        self.assertIn("saved tilt: channel 1, centre 1708.0 us, -9.400 us a degree (-10.800 "
                      "below 0), 1000.4 to 2498.6 us, let go after a move; -73.2 to +75.3 "
                      "degrees", said)
        self.assertEqual(self.chip.writes, [])
        self.assertEqual(self.camera.opened, 0)
        self.assertEqual(self.line("save", "tilt", "1708.0", "-10.1", "1000.4", "2498.6")[0], 0)
        self.assertIsNone(head.saved_servos()["tilt"].us_per_degree_below)

    def test_figures_the_program_would_not_read_are_not_saved(self):
        before = head.saved_servos()
        for words in (("1708", "-9.4", "2498.6", "1000.4"), ("1708", "-9.4", "1000.4", "2600"),
                      ("1708", "-9.4", "1000.4", "2498.6", "10.8"), ("1708", "x", "1000", "2000")):
            code, said = self.line("save", "tilt", *words)
            self.assertEqual(code, 1, words)
            self.assertIn("Not done: ", said)
        self.assertEqual(head.saved_servos(), before)


class TheCommandLine(Measuring):
    def test_frames_are_kept_under_a_name_and_compared(self):
        self.held("pan", 1500)
        code, said = self.line("ref", "a", ",", "step", "pan", "-48.8", ",", "ref", "b", ",",
                               "cmp", "a", "b", ",", "now", "a")
        self.assertEqual(code, 0, said)
        self.assertIn("kept as a;", said)
        self.assertRegex(said, r"b against a: right +\+4\.[89]")
        self.assertRegex(said, r"the view against a: right +\+4\.[89]")
        for name in ("a.npy", "a.jpg", "b.npy", "log.jsonl"):
            self.assertTrue((self.frames / name).exists(), name)
        self.assertEqual(self.camera.opened, 1)
        self.assertEqual(self.camera.closed, 1)

    def test_clean_removes_the_frames(self):
        self.line("ref", "a")
        code, said = self.line("clean")
        self.assertEqual(code, 0, said)
        self.assertFalse(self.frames.exists())
        self.assertIn("there is no", self.line("clean")[1])

    def test_a_name_that_is_a_path_keeps_nothing(self):
        code, said = self.line("ref", "../a")
        self.assertEqual(code, 1)
        self.assertIn("is no name for a kept frame", said)
        self.assertIn("Not done: no frame was kept as 'b'", self.line("now", "b")[1])

    def test_a_word_that_is_no_command_and_a_command_given_too_little(self):
        code, said = self.line("status", ",", "dance")
        self.assertEqual(code, 1)
        self.assertIn("Not done: 'dance' is none of the commands", said)
        self.assertNotIn("== status", said)  # nothing is begun on a line that cannot be done
        code, said = self.line("ref")
        self.assertEqual(code, 1)
        self.assertIn("Not done: ref was not given what it takes: ref NAME", said)

    def test_no_word_at_all_lists_the_commands(self):
        code, said = self.line()
        self.assertEqual(code, 0)
        for name in measure.COMMANDS:
            self.assertRegex(said, rf"(?m)^  {name} ")
        self.assertEqual(self.camera.opened, 0)

    def test_the_settings_are_as_they_come_at_every_start(self):
        self.held("pan", 1500)
        code, said = self.line("rows", "0", "96", ",", "mode", "spin", ",", "ref", "a")
        self.assertEqual(code, 0, said)
        self.assertEqual(measure.ROWS, [0, 96])
        self.line("status")
        self.assertEqual(measure.ROWS, [0, H])
        self.assertIs(measure.MEASURE[0], measure.measure)
        self.assertEqual(self.line("rows", "0", "40")[0], 1)
        self.assertEqual(self.line("mode", "fast")[0], 1)
