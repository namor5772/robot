"""The head: the chip's registers, a servo's figures, the moves, the command
line, the tuning and the two tools. No servo is ever moved: a stand-in that
behaves as the chip's data sheet says is put where the bus is."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robot import head, tools, watch
from robot.tui import editor

AI, SLEEP, FULL_OFF = head.AI, head.SLEEP, head.FULL_OFF


class Chip:
    """A PCA9685 as its data sheet describes it, as far as head.py uses it."""

    def __init__(self):
        self.registers = bytearray(256)
        self.registers[head.MODE1] = 0x11  # asleep, and answering the all-call address
        self.registers[head.MODE2] = 0x04
        self.registers[head.PRE_SCALE] = 30  # 200 pulses a second
        for channel in range(16):
            self.registers[head.LED0_ON_L + 4 * channel + 3] = FULL_OFF
        self.pointer = 0
        self.writes = []  # (register, the bytes) of every write that carried any
        self.refused = []  # prescaler values written while the chip was awake
        self.silent = False  # nothing answers: no power, or a wire off
        self.deaf = False  # it takes what is written and gives back nothing but zeros

    def _after(self, register: int) -> int:
        if not self.registers[head.MODE1] & AI:
            return register
        return 0 if register in (69, 254) else (register + 1) & 0xFF

    def _store(self, register: int, value: int) -> None:
        if register == head.PRE_SCALE:
            if self.registers[head.MODE1] & SLEEP:
                self.registers[register] = max(value, 3)
            else:
                self.refused.append(value)
        elif 0xFA <= register <= 0xFD:  # loaded into every channel
            for channel in range(16):
                self._store(head.LED0_ON_L + 4 * channel + register - 0xFA, value)
        elif head.LED0_ON_L <= register <= 69 and (register - head.LED0_ON_L) % 2:
            self.registers[register] = value & 0x1F  # the high bytes have five bits
        elif register == head.MODE1:
            self.registers[register] = value & 0x7F  # a 0 written to RESTART does nothing
        else:
            self.registers[register] = value

    def write(self, register: int, values=()) -> None:
        if self.silent:
            raise head.HeadError("the servo board does not answer")
        self.pointer = register
        if values:
            self.writes.append((register, bytes(values)))
        for value in values:
            self._store(self.pointer, value)
            self.pointer = self._after(self.pointer)

    def read(self, register: int, count: int = 1) -> bytes:
        if self.silent:
            raise head.HeadError("the servo board does not answer")
        self.pointer = register
        data = bytearray()
        for _ in range(count):
            hidden = self.deaf or 0xFA <= self.pointer <= 0xFD
            data.append(0 if hidden else self.registers[self.pointer])
            self.pointer = self._after(self.pointer)
        return bytes(data)

    # What a test looks at.
    def channel(self, number: int) -> bytes:
        start = head.LED0_ON_L + 4 * number
        return bytes(self.registers[start:start + 4])

    def count(self, number: int) -> int:
        raw = self.channel(number)
        return raw[2] | (raw[3] & 0x0F) << 8

    def off(self, number: int) -> bool:
        return bool(self.channel(number)[3] & FULL_OFF)

    def sent(self, number: int) -> list:
        """Every count the channel was given, in order."""
        register = head.LED0_ON_L + 4 * number
        return [data[2] | (data[3] & 0x0F) << 8 for where, data in self.writes
                if where == register and len(data) == 4]


class Bus:
    """The bus the tests give head.py: the chip above, and whether it is open."""
    number, address = 1, 0x40

    def __init__(self, chip):
        self.chip = chip
        self.open = False
        self.opened = 0
        self.busy = False

    def __enter__(self):
        if self.busy:
            raise head.HeadBusy("another program has the head and is still using it")
        assert not self.open, "the bus was opened twice"
        self.open = True
        self.opened += 1
        return self

    def __exit__(self, *_):
        self.open = False

    def write(self, register, values=()):
        assert self.open, "written to a bus that is not open"
        self.chip.write(register, values)

    def read(self, register, count=1):
        assert self.open, "read from a bus that is not open"
        return self.chip.read(register, count)


def counts(us: float) -> int:
    return round(us / head.US_PER_COUNT)


class HeadCase(unittest.TestCase):
    """A data folder of the test's own, the stand-in chip, and no waiting."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.chip = Chip()
        self.bus = Bus(self.chip)
        self.pauses = []
        # No home but the program's own unless a test names one: head.main
        # reads the checkout's .env, where the Pi's owner may have named theirs.
        for patch in (mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": folder.name,
                                                   head.HOME_ENV: ""}),
                      mock.patch.object(head, "open_bus", lambda wait=None: self.bus),
                      mock.patch.object(head.time, "sleep", self.pauses.append)):
            patch.start()
            self.addCleanup(patch.stop)

    def board(self) -> head.Board:
        self.bus.open = True
        self.addCleanup(setattr, self.bus, "open", False)
        return head.Board(self.bus)

    def tune_both(self):
        """A head as a careful owner would have saved it: pan turns the other
        way round (a longer pulse is to the left), tilt is let go after a move."""
        head.save_servo(head.Servo("pan", 0, 1480, -10.0, 680, 2330, True, True))
        head.save_servo(head.Servo("tilt", 1, 1520, 8.0, 1200, 2000, False, True))
        return head.saved_servos()

    def run_main(self, *words):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = head.main(list(words))
        return code, out.getvalue(), err.getvalue()


class TheFigures(unittest.TestCase):
    def test_fifty_pulses_a_second_need_the_prescaler_121(self):
        # The data sheet's formula: round(25 MHz / (4096 * rate)) - 1; its own
        # example is 30 for 200 a second.
        self.assertEqual(head.PRESCALE, 121)
        self.assertEqual(round(25_000_000 / (4096 * 200)) - 1, 30)

    def test_a_pulse_is_set_in_steps_of_under_five_microseconds(self):
        self.assertAlmostEqual(head.US_PER_COUNT, 4.88, places=2)
        self.assertAlmostEqual(4096 * head.US_PER_COUNT, 1_000_000 / 50.03, delta=5)

    def test_the_narrow_range_is_inside_the_widest_there_is(self):
        self.assertLess(head.HARD_MIN_US, head.SAFE_MIN_US)
        self.assertLess(head.SAFE_MAX_US, head.HARD_MAX_US)
        self.assertLess(head.MAX_COUNT, 4096)


class TheBus(unittest.TestCase):
    def named(self, **given):
        with mock.patch.dict(os.environ, given):
            return head.bus_number(), head.board_address()

    def test_the_tests_name_no_bus(self):
        self.assertIsNone(head.bus_number())  # tests/__init__.py
        with self.assertRaisesRegex(head.HeadError, "ROBOT_HEAD_BUS names no bus"):
            head.Bus().open()

    def test_it_is_bus_1_and_0x40_unless_the_environment_says_otherwise(self):
        self.assertEqual(self.named(ROBOT_HEAD_BUS="", ROBOT_HEAD_ADDRESS=""), (1, 0x40))
        self.assertEqual(self.named(ROBOT_HEAD_BUS="0", ROBOT_HEAD_ADDRESS="0x41"), (0, 0x41))
        self.assertEqual(self.named(ROBOT_HEAD_BUS="3", ROBOT_HEAD_ADDRESS="65"), (3, 0x41))

    def test_the_environment_can_name_no_bus(self):
        for given in ("none", "off", "No", "-", "x7"):
            self.assertIsNone(self.named(ROBOT_HEAD_BUS=given)[0], given)

    def test_an_address_that_is_none_is_not_used(self):
        for given in ("zz", "0x03", "0x78", "400"):
            self.assertEqual(self.named(ROBOT_HEAD_BUS="1", ROBOT_HEAD_ADDRESS=given)[1], 0x40)

    @unittest.skipUnless(os.name == "nt", "Windows has no such bus")
    def test_a_pc_has_no_bus(self):
        with self.assertRaisesRegex(head.HeadError, "this machine has none"):
            head.Bus(number=1).open()

    @unittest.skipUnless(os.name == "posix", "needs the bus's own kind of file")
    def test_a_pi_with_i2c_off_is_told_how_to_switch_it_on(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(head, "device_path", lambda number: f"{folder}/i2c-{number}"):
            with self.assertRaisesRegex(head.HeadError, "I2C is not switched on.*do_i2c 0"):
                head.Bus(number=1).open()

    @unittest.skipUnless(os.name == "posix", "needs the bus's own kind of file")
    def test_a_file_that_is_no_bus_is_closed_again(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "i2c-1").write_bytes(b"")
            bus = head.Bus(number=1)
            with mock.patch.object(head, "device_path", lambda number: f"{folder}/i2c-{number}"):
                with self.assertRaisesRegex(head.HeadError, "could not be taken"):
                    bus.open()
            self.assertIsNone(bus.fd)

    @unittest.skipUnless(os.name == "posix", "needs the bus's own kind of file")
    def test_one_program_has_it_at_a_time(self):
        import fcntl
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(head, "device_path", lambda number: f"{folder}/i2c-{number}"), \
                mock.patch.object(fcntl, "ioctl", return_value=0) as asked:
            Path(folder, "i2c-1").write_bytes(b"")
            with head.Bus(number=1, address=0x41) as first:
                self.assertEqual(asked.call_args.args[1:], (head.I2C_SLAVE, 0x41))
                second = head.Bus(number=1, wait=0)
                with self.assertRaises(head.HeadBusy):
                    second.open()
                self.assertIsNone(second.fd)
                self.assertIsNotNone(first.fd)
            with head.Bus(number=1, wait=0):  # given up when the first was closed
                pass


class TheChip(HeadCase):
    def test_fresh_from_power_up_it_is_set_up_while_it_sleeps(self):
        self.assertTrue(self.board().wake())
        self.assertEqual(self.chip.registers[head.PRE_SCALE], 121)
        self.assertEqual(self.chip.refused, [])  # the prescaler was written asleep
        self.assertEqual(self.chip.registers[head.MODE1] & (SLEEP | AI), AI)
        self.assertEqual(self.chip.registers[head.MODE2], head.OUTDRV)
        for channel in range(16):
            self.assertEqual(self.chip.channel(channel), bytes([0, 0, 0, FULL_OFF]))
        self.assertIn(0.005, self.pauses)  # its clock is given time to start

    def test_one_that_is_as_wanted_is_not_touched(self):
        board = self.board()
        board.wake()
        board.set_pulse(0, 1500)
        self.chip.writes.clear()
        self.assertFalse(board.wake())
        self.assertEqual(self.chip.writes, [])
        self.assertFalse(self.chip.off(0))  # its pulses go on

    def test_the_all_call_bit_is_left_as_it_was_found(self):
        self.board().wake()
        self.assertEqual(self.chip.registers[head.MODE1] & 0x01, 0x01)
        self.chip.registers[head.MODE1] = 0x10
        self.board().wake()
        self.assertEqual(self.chip.registers[head.MODE1] & 0x01, 0x00)

    def test_one_awake_at_another_setting_has_its_outputs_stopped_first(self):
        # As another program would leave it: awake, 200 a second, channel 2 pulsing.
        self.chip.registers[head.MODE1] = 0x01
        start = head.LED0_ON_L + 8
        self.chip.registers[start:start + 4] = bytes([0, 0, 0x90, 0x01])
        self.assertTrue(self.board().wake())
        self.assertEqual(self.chip.channel(2), bytes([0, 0, 0, FULL_OFF]))
        self.assertEqual(self.chip.registers[head.PRE_SCALE], 121)
        self.assertEqual(self.chip.refused, [])
        # Stopped while still awake, and given a period's time to take it.
        first_off = next(index for index, (where, _) in enumerate(self.chip.writes)
                         if where == head.ALL_LED_ON_L)
        asleep = next(index for index, (where, data) in enumerate(self.chip.writes)
                      if where == head.MODE1 and data[0] & SLEEP)
        self.assertLess(first_off, asleep)
        self.assertIn(0.1, self.pauses)

    def test_a_pulse_is_written_as_a_count_and_read_back(self):
        board = self.board()
        board.wake()
        made = board.set_pulse(0, 1500)
        self.assertEqual(self.chip.channel(0), bytes([0, 0, 0x33, 0x01]))  # 307 of 4096
        self.assertAlmostEqual(made, 307 * head.US_PER_COUNT)
        us, held = board.pulse(0)
        self.assertAlmostEqual(us, made)
        self.assertTrue(held)

    def test_a_servo_let_go_keeps_its_count(self):
        board = self.board()
        board.wake()
        board.set_pulse(5, 1800)
        board.release(5)
        self.assertTrue(self.chip.off(5))
        us, held = board.pulse(5)
        self.assertAlmostEqual(us, counts(1800) * head.US_PER_COUNT)
        self.assertFalse(held)
        board.set_pulse(5, 1800)  # and is held again by the next pulse
        self.assertFalse(self.chip.off(5))

    def test_a_channel_never_used_has_no_pulse(self):
        board = self.board()
        board.wake()
        self.assertEqual(board.pulse(3), (None, False))

    def test_what_is_no_servos_pulse_reads_as_none(self):
        board = self.board()
        board.wake()
        start = head.LED0_ON_L + 4
        for raw in (bytes([5, 0, 0x33, 0x01]),  # it does not begin at the period's start
                    bytes([0, 0, 0xA0, 0x0F]),  # most of the period: a lamp, not a servo
                    bytes([0, 0, 0x20, 0x00])):  # 0.16 ms
            self.chip.registers[start:start + 4] = raw
            self.assertEqual(board.pulse(1), (None, False), raw.hex())

    def test_no_pulse_outside_what_any_servo_is_sent(self):
        board = self.board()
        board.wake()
        self.chip.writes.clear()
        for us in (0, 300, 2700, 20000):
            with self.assertRaisesRegex(head.HeadError, "500 to 2500"):
                board.set_pulse(0, us)
        self.assertEqual(self.chip.writes, [])
        board.set_pulse(0, 500)
        board.set_pulse(0, 2500)

    def test_the_two_ends_of_that_range_read_back_as_pulses(self):
        board = self.board()
        board.wake()
        for us in (500, 2500):
            board.set_pulse(0, us)
            self.assertIsNotNone(board.pulse(0)[0], us)

    def test_sleep_stops_every_output_and_forgets_every_count(self):
        board = self.board()
        board.wake()
        board.set_pulse(0, 1500)
        board.set_pulse(1, 1700)
        board.sleep()
        self.assertTrue(self.chip.registers[head.MODE1] & SLEEP)
        for channel in (0, 1):
            self.assertEqual(self.chip.channel(channel), bytes([0, 0, 0, FULL_OFF]))
        self.assertTrue(board.wake())  # and it is set up afresh when next used

    def test_the_read_back_test_leaves_the_channel_as_it_was(self):
        board = self.board()
        board.wake()
        self.assertIn("what was written came back", board.read_back(15))
        self.assertEqual(self.chip.channel(15), bytes([0, 0, 0, FULL_OFF]))
        probes = [data for where, data in self.chip.writes if where == head.LED0_ON_L + 60]
        self.assertTrue(all(data[3] & FULL_OFF for data in probes))  # never a pulse

    def test_the_read_back_test_keeps_off_a_channel_in_use(self):
        board = self.board()
        board.wake()
        board.set_pulse(15, 1500)
        self.chip.writes.clear()
        self.assertIn("left out", board.read_back(15))
        self.assertEqual(self.chip.writes, [])

    def test_a_chip_that_gives_back_something_else_is_said_loudly(self):
        board = self.board()
        board.wake()
        self.chip.deaf = True
        with mock.patch.object(self.chip, "read", wraps=self.chip.read) as read:
            read.side_effect = [bytes([0, 0, 0, FULL_OFF]), bytes(4)]
            said = board.read_back(15)
        self.assertIn("READ-BACK FAILED", said)
        self.assertIn("00 00 33 11 was written and 00 00 00 00 came back", said)


class AServo(unittest.TestCase):
    def test_an_angle_and_its_pulse(self):
        servo = head.Servo("pan", 0, 1480, -10.0, 680, 2330, True, True)
        self.assertEqual(servo.pulse_for(0), 1480)
        self.assertEqual(servo.pulse_for(30), 1180)  # to the right is a shorter pulse here
        self.assertEqual(servo.degrees_of(1680), -20)
        self.assertEqual(servo.limits(), (-85.0, 80.0))  # the lower angle first, either way

    def test_one_that_is_not_tuned_has_the_narrow_range(self):
        servo = head.Servo("channel 4", 4)
        self.assertFalse(servo.tuned)
        self.assertEqual((servo.min_us, servo.centre_us, servo.max_us), (1000, 1500, 2000))
        self.assertEqual(servo.limits(), (-50.0, 50.0))

    def test_an_angle_past_a_limit_is_brought_in_and_said(self):
        servo = head.Servo("tilt", 1, 1520, 8.0, 1200, 2000, True, True)
        self.assertEqual(head.aim(servo, 10), (1600.0, False))
        self.assertEqual(head.aim(servo, 90), (2000, True))
        self.assertEqual(head.aim(servo, -90), (1200, True))
        self.assertEqual(head.aim(servo, 60), (2000.0, False))  # the limit itself

    def test_a_second_figure_for_the_angles_below_0(self):
        # A tilt servo that is quicker above level than below, a longer pulse
        # tilting it down: 9.4 us a degree up, 10.8 down.
        servo = head.Servo("tilt", 1, 1700, -9.4, 1000, 2500, True, True, -10.8)
        self.assertEqual(servo.pulse_for(0), 1700)
        self.assertAlmostEqual(servo.pulse_for(50), 1230)
        self.assertAlmostEqual(servo.pulse_for(-50), 2240)
        self.assertAlmostEqual(servo.degrees_of(1230), 50)
        self.assertAlmostEqual(servo.degrees_of(2240), -50)
        for degrees in (-70, -0.5, 0, 0.5, 33, 74):
            self.assertAlmostEqual(servo.degrees_of(servo.pulse_for(degrees)), degrees)
        low, high = servo.limits()
        self.assertAlmostEqual(low, -800 / 10.8)
        self.assertAlmostEqual(high, 700 / 9.4)
        self.assertEqual(head.aim(servo, -90), (2500, True))
        self.assertEqual(head.aim(servo, 90), (1000, True))

    def test_the_second_figure_whichever_way_the_servo_turns(self):
        servo = head.Servo("jaw", 4, 1500, 8.0, 1100, 1900, True, True, 10.0)
        self.assertEqual(servo.pulse_for(10), 1580)
        self.assertEqual(servo.pulse_for(-10), 1400)
        self.assertEqual(servo.degrees_of(1400), -10)
        self.assertEqual(servo.limits(), (-40.0, 50.0))

    def test_without_a_second_figure_one_does_for_both_sides(self):
        self.assertIsNone(head.Servo("pan", 0).us_per_degree_below)
        servo = head.Servo("pan", 0, 1480, -10.0, 680, 2330, True, True)
        self.assertEqual(servo.scale_for(-30), servo.scale_for(30))


class TheCalibrationFile(HeadCase):
    def write(self, text: str):
        (self.data / head.CALIBRATION_NAME).write_text(text, encoding="utf-8")

    def test_with_nothing_saved_the_two_are_assumed_on_channels_0_and_1(self):
        self.assertEqual(head.saved_servos(), {})
        self.assertEqual(head.find_servo("pan"), head.Servo("pan", 0))
        self.assertEqual(head.find_servo(" TILT "), head.Servo("tilt", 1))
        self.assertEqual(head.find_servo("7"), head.Servo("channel 7", 7))

    def test_what_is_saved_comes_back(self):
        saved = self.tune_both()
        self.assertEqual(saved["pan"], head.Servo("pan", 0, 1480, -10.0, 680, 2330, True, True))
        self.assertEqual(saved["tilt"], head.Servo("tilt", 1, 1520, 8.0, 1200, 2000, False, True))
        raw = json.loads((self.data / head.CALIBRATION_NAME).read_text(encoding="utf-8"))
        self.assertEqual(raw["servos"]["tilt"], {
            "channel": 1, "centre_us": 1520, "us_per_degree": 8.0, "min_us": 1200,
            "max_us": 2000, "hold": False})

    def test_saving_one_keeps_the_others_and_whatever_else_the_file_holds(self):
        self.write('{"note": "mine", "servos": {"jaw": {"channel": 4, "centre_us": 1500, '
                   '"us_per_degree": 9, "min_us": 1300, "max_us": 1700}}}')
        self.tune_both()
        raw = json.loads((self.data / head.CALIBRATION_NAME).read_text(encoding="utf-8"))
        self.assertEqual(raw["note"], "mine")
        self.assertEqual(sorted(raw["servos"]), ["jaw", "pan", "tilt"])
        self.assertTrue(head.saved_servos()["jaw"].hold)  # held unless the file says not

    def test_a_tuned_servo_is_found_by_its_channel_as_well(self):
        self.tune_both()
        self.assertEqual(head.find_servo("1").name, "tilt")
        self.assertEqual(head.find_servo("2"), head.Servo("channel 2", 2))

    def test_a_name_or_a_channel_there_is_not(self):
        self.tune_both()
        with self.assertRaisesRegex(head.HeadError, "no servo called 'jaw'.*pan, tilt"):
            head.find_servo("jaw")
        with self.assertRaisesRegex(head.HeadError, "channels are 0 to 15"):
            head.find_servo("16")

    def test_entries_that_make_no_sense_are_left_out(self):
        good = {"channel": 2, "centre_us": 1500, "us_per_degree": 10, "min_us": 900,
                "max_us": 2100}
        entries = {"good": good, "nochannel": dict(good, channel=16),
                   "truechannel": dict(good, channel=True), "upside": dict(good, min_us=2200),
                   "outside": dict(good, centre_us=800), "flat": dict(good, us_per_degree=0),
                   "steep": dict(good, us_per_degree=45), "beyond": dict(good, max_us=2600),
                   "words": dict(good, centre_us="1500"), "9lives": good, "list": [1, 2]}
        self.write(json.dumps({"servos": entries}))
        self.assertEqual(list(head.saved_servos()), ["good"])

    def test_a_second_figure_is_saved_and_comes_back(self):
        tilt = head.Servo("tilt", 1, 1708.0, -9.4, 1000.4, 2498.6, True, True, -10.8)
        head.save_servo(tilt)
        self.assertEqual(head.saved_servos()["tilt"], tilt)
        raw = json.loads((self.data / head.CALIBRATION_NAME).read_text(encoding="utf-8"))
        self.assertEqual(raw["servos"]["tilt"]["us_per_degree_below"], -10.8)
        # Saved again with one figure, the second is gone from the file.
        head.save_servo(head.Servo("tilt", 1, 1708.0, -10.1, 1000.4, 2498.6, True, True))
        raw = json.loads((self.data / head.CALIBRATION_NAME).read_text(encoding="utf-8"))
        self.assertNotIn("us_per_degree_below", raw["servos"]["tilt"])
        self.assertIsNone(head.saved_servos()["tilt"].us_per_degree_below)

    def test_a_second_figure_that_makes_no_sense_leaves_the_entry_out(self):
        good = {"channel": 2, "centre_us": 1500, "us_per_degree": -10, "min_us": 900,
                "max_us": 2100, "us_per_degree_below": -11.5}
        entries = {"good": good, "otherway": dict(good, us_per_degree_below=11.5),
                   "flat": dict(good, us_per_degree_below=-1),
                   "steep": dict(good, us_per_degree_below=-45),
                   "words": dict(good, us_per_degree_below="-11"),
                   "yes": dict(good, us_per_degree_below=True)}
        self.write(json.dumps({"servos": entries}))
        self.assertEqual(list(head.saved_servos()), ["good"])
        self.assertEqual(head.saved_servos()["good"].us_per_degree_below, -11.5)

    def test_a_file_that_is_not_one_reads_as_nothing_saved(self):
        for text in ("", "not json", "[1, 2]", '{"servos": 7}'):
            self.write(text)
            self.assertEqual(head.saved_servos(), {}, text)

    def test_a_damaged_file_is_not_written_over(self):
        for text in ("not json", "[1, 2]", '{"servos": 7}'):
            self.write(text)
            with self.assertRaisesRegex(head.HeadError, "left alone"):
                head.save_servo(head.Servo("pan", 0, tuned=True))
            self.assertEqual((self.data / head.CALIBRATION_NAME).read_text(encoding="utf-8"),
                             text)


class ThePositionFile(HeadCase):
    def test_what_was_sent_is_added_to_what_was_there(self):
        self.assertEqual(head.remembered(), {})
        head.remember({0: 1498.2, 1: 1702.0})
        head.remember({1: 1300.0})
        self.assertEqual(head.remembered(), {0: 1498.2, 1: 1300.0})

    def test_nothing_sent_writes_nothing(self):
        head.remember({})
        self.assertFalse((self.data / head.POSITION_NAME).exists())

    def test_what_makes_no_sense_in_it_is_not_gone_by(self):
        (self.data / head.POSITION_NAME).write_text(
            '{"0": 1500, "1": 90, "2": "far", "16": 1500, "x": 1500, "3": true}',
            encoding="utf-8")
        self.assertEqual(head.remembered(), {0: 1500.0})
        for text in ("", "junk", "[1500]"):
            (self.data / head.POSITION_NAME).write_text(text, encoding="utf-8")
            self.assertEqual(head.remembered(), {}, text)

    def test_a_file_that_cannot_be_written_stops_nothing(self):
        with mock.patch.object(head, "atomic_write_text", side_effect=OSError("full")):
            head.remember({0: 1500.0})

    def test_the_two_ends_of_what_a_servo_is_sent_are_remembered(self):
        # Asked for 500 us the chip makes 497.8: under 500 as a figure, and
        # still the pulse the servo was left at.
        lowest, highest = (counts(us) * head.US_PER_COUNT for us in (500, 2500))
        self.assertLess(lowest, head.HARD_MIN_US)
        head.remember({0: lowest, 1: highest})
        self.assertEqual(json.loads((self.data / head.POSITION_NAME).read_text(encoding="utf-8")),
                         {"0": 497.8, "1": 2498.6})
        self.assertEqual(head.remembered(), {0: 497.8, 1: 2498.6})
        # One step of the chip's further out is no pulse of a servo's.
        (self.data / head.POSITION_NAME).write_text(
            json.dumps({"0": round((counts(500) - 1) * head.US_PER_COUNT, 1),
                        "1": round((counts(2500) + 1) * head.US_PER_COUNT, 1)}), encoding="utf-8")
        self.assertEqual(head.remembered(), {})


class Moving(HeadCase):
    def setUp(self):
        super().setUp()
        self.servo = head.Servo("pan", 0, 1500, 10.0, 600, 2400, True, True)

    def at(self, us, servo=None):
        """A board whose chip already has the servo at this pulse."""
        board = self.board()
        board.wake()
        board.set_pulse((servo or self.servo).channel, us)
        self.chip.writes.clear()
        self.pauses.clear()
        return board

    def test_from_a_known_place_it_goes_in_small_steps(self):
        board = self.at(1500)
        # The chip made 1498.2 us of the 1500, so this is 30.2 degrees: at 60 a
        # second, a little over half a second, 26 steps of a fiftieth.
        head.move(board, {self.servo: 1800})
        sent = self.chip.sent(0)
        self.assertEqual(len(sent), 26)
        self.assertEqual(sent, sorted(sent))  # never back
        self.assertEqual(sent[-1], counts(1800))
        self.assertLessEqual(max(b - a for a, b in zip([counts(1500)] + sent, sent)), 5)
        self.assertEqual(self.pauses, [head.STEP_SECONDS] * 25 + [head.SETTLE_SECONDS])

    def test_exactly_half_a_second_is_25_steps_and_not_one_more(self):
        head.remember({0: 1200.0})  # 30 degrees to go, to the hundredth
        head.move(self.board(), {self.servo: 1500})
        self.assertEqual(len(self.chip.sent(0)), 25)

    def test_a_move_is_timed_by_its_degrees_on_whichever_side_of_the_centre(self):
        # 15 us make a degree below 0 for this servo and 10 above: 30 degrees
        # are half a second at the usual speed, 25 steps, wherever they lie.
        servo = head.Servo("tilt", 1, 1500, 10.0, 600, 2400, True, True, 15.0)
        for start, target in ((1500.0, 1050), (1500.0, 1800), (1275.0, 1650)):
            self.chip = Chip()
            self.bus.chip = self.chip
            head.remember({1: start})
            head.move(self.board(), {servo: target})
            self.assertEqual(len(self.chip.sent(1)), 25, (start, target))

    def test_it_starts_and_stops_slowly(self):
        board = self.at(1000)
        head.move(board, {self.servo: 2000}, speed=30)
        sent = [counts(1000)] + self.chip.sent(0)
        steps = [b - a for a, b in zip(sent, sent[1:])]
        middle = steps[len(steps) // 2]
        self.assertLess(steps[0], middle)
        self.assertLess(steps[-1], middle)

    def test_faster_means_fewer_steps(self):
        board = self.at(1500)
        head.move(board, {self.servo: 1800}, speed=120)
        self.assertEqual(len(self.chip.sent(0)), 13)

    def test_two_servos_arrive_together(self):
        tilt = head.Servo("tilt", 1, 1500, 10.0, 1000, 2000, True, True)
        board = self.at(1500)
        board.set_pulse(1, 1500)
        self.chip.writes.clear()
        head.move(board, {self.servo: 1800, tilt: 1600})
        self.assertEqual(len(self.chip.sent(0)), 26)  # the one with further to go sets the time
        self.assertEqual(len(self.chip.sent(1)), 26)
        self.assertEqual(self.chip.count(1), counts(1600))

    def test_from_an_unknown_place_it_can_only_go_at_once(self):
        board = self.board()
        head.move(board, {self.servo: 1800})
        self.assertEqual(self.chip.sent(0), [counts(1800)])
        self.assertEqual(self.pauses[-1], head.SETTLE_SECONDS)
        self.assertNotIn(head.STEP_SECONDS, self.pauses)

    def test_after_power_up_it_starts_from_where_it_was_left(self):
        head.remember({0: 1200.0})
        board = self.board()  # the chip fresh from power-up: it knows no pulse
        head.move(board, {self.servo: 1500})
        sent = self.chip.sent(0)
        self.assertEqual(len(sent), 25)
        self.assertLessEqual(abs(sent[0] - counts(1200)), 2)
        self.assertEqual(sent[-1], counts(1500))

    def test_a_servo_whose_place_is_unknown_goes_at_once_beside_one_that_steps(self):
        tilt = head.Servo("tilt", 1, 1500, 10.0, 1000, 2000, True, True)
        board = self.at(1500)
        head.move(board, {self.servo: 1800, tilt: 1700})
        self.assertEqual(self.chip.sent(1), [counts(1700)] * 2)  # at once, and at the end
        self.assertEqual(len(self.chip.sent(0)), 26)

    def test_what_was_sent_is_remembered(self):
        made = head.move(self.at(1500), {self.servo: 1800})
        self.assertEqual(made, {0: counts(1800) * head.US_PER_COUNT})
        self.assertAlmostEqual(head.remembered()[0], made[0], places=1)

    def test_a_move_that_is_stopped_stays_where_it_got_to_and_remembers_it(self):
        board = self.at(1500)
        calls = []

        def stopped_at_the_fifth(seconds):
            calls.append(seconds)
            if len(calls) == 5:
                raise KeyboardInterrupt

        with mock.patch.object(head.time, "sleep", stopped_at_the_fifth):
            with self.assertRaises(KeyboardInterrupt):
                head.move(board, {self.servo: 1800})
        sent = self.chip.sent(0)
        self.assertEqual(len(sent), 5)
        self.assertEqual(self.chip.count(0), sent[-1])
        self.assertLess(sent[-1], counts(1800))
        self.assertAlmostEqual(head.remembered()[0], sent[-1] * head.US_PER_COUNT, places=1)

    def test_a_pulse_past_the_servos_limits_is_refused_before_anything_moves(self):
        board = self.at(1500)
        for us in (500, 2450):
            with self.assertRaisesRegex(head.HeadError, "600 to 2400 us that pan may be sent"):
                head.move(board, {self.servo: us})
        self.assertEqual(self.chip.writes, [])

    def test_a_servo_standing_outside_its_limits_is_never_sent_back_out_there(self):
        # Tuning and `pulse --wide` leave a servo where its limits do not
        # reach. The chip says so truthfully; the move begins at the limit.
        narrow = head.Servo("pan", 0, 1500, 10.0, 1000, 2000, True, True)
        board = self.at(2425, narrow)
        head.move(board, {narrow: 1500})
        sent = self.chip.sent(0)
        self.assertEqual(max(sent), counts(2000))
        self.assertEqual(sent[-1], counts(1500))
        self.assertEqual(sent, sorted(sent, reverse=True))  # inwards all the way
        board = self.at(600, narrow)
        head.move(board, {narrow: 1500})
        self.assertEqual(min(self.chip.sent(0)), counts(1000))

    def test_a_place_remembered_outside_the_limits_is_not_gone_back_to(self):
        # After the power was off the servo may be anywhere. What the file
        # remembers must not take it past a limit at full speed.
        narrow = head.Servo("pan", 0, 1500, 10.0, 1000, 2000, True, True)
        head.remember({0: 2425.0})
        head.move(self.board(), {narrow: 1500})
        sent = self.chip.sent(0)
        self.assertLessEqual(max(sent), counts(2000))
        self.assertEqual(sent[0], counts(2000))
        self.assertEqual(sent[-1], counts(1500))

    def test_a_servo_that_is_not_to_be_held_is_let_go_once_it_has_arrived(self):
        loose = head.Servo("tilt", 1, 1500, 10.0, 1000, 2000, False, True)
        board = self.at(1500, loose)
        head.move(board, {loose: 1600})
        self.assertTrue(self.chip.off(1))
        self.assertEqual(self.chip.count(1), counts(1600))
        self.assertLess(self.pauses.index(head.SETTLE_SECONDS), len(self.pauses))
        head.move(board, {self.servo: 1600})
        self.assertFalse(self.chip.off(0))  # one that is held stays held

    def test_a_speed_that_is_none_is_the_slowest_there_is(self):
        board = self.at(1500)
        head.move(board, {self.servo: 1510}, speed=0)
        self.assertEqual(self.chip.count(0), counts(1510))

    def test_a_move_sets_up_a_chip_that_was_asleep(self):
        head.move(self.board(), {self.servo: 1500})
        self.assertEqual(self.chip.registers[head.PRE_SCALE], 121)
        self.assertFalse(self.chip.registers[head.MODE1] & SLEEP)


class TheCommandLine(HeadCase):
    def test_check_on_a_board_fresh_from_power_up(self):
        code, out, err = self.run_main("check")
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertEqual(lines[0], "The servo board answers at 0x40 on I2C bus 1.")
        self.assertIn("It was asleep (MODE1 0x11, prescaler 30)", lines[1])
        self.assertIn("50 pulses a second (prescaler 121)", lines[2])
        self.assertIn("steps of 4.88 us", lines[2])
        self.assertIn("It had to be set up for that", lines[2])
        self.assertIn("Read-back test on channel 15", lines[3])
        self.assertEqual(lines[4], "pan (channel 0): nothing sent since the board was set up, "
                         "so where it stands is not known [not tuned: 10 us a degree assumed, "
                         "only 1000 to 2000 us allowed]")
        self.assertTrue(lines[5].startswith("tilt (channel 1): nothing sent"))
        self.assertFalse(self.bus.open)

    def test_no_word_at_all_is_a_check(self):
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("The servo board answers", out)

    def test_check_names_the_tuned_servos_and_tests_a_channel_they_do_not_use(self):
        head.save_servo(head.Servo("pan", 15, 1480, -10.0, 680, 2330, True, True))
        self.run_main("pulse", "pan", "1480")
        code, out, _ = self.run_main("check")
        self.assertEqual(code, 0)
        self.assertIn("Read-back test on channel 14", out)
        self.assertIn("pan (channel 15): 1479 us, +0.1 degrees, held "
                      "[tuned: -85 to +80 degrees]", out)
        self.assertNotIn("had to be set up", out)

    def test_a_board_that_does_not_answer(self):
        self.chip.silent = True
        code, out, err = self.run_main("check")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "Not done: the servo board does not answer.\n")

    def test_a_raw_pulse_to_a_channel(self):
        code, out, _ = self.run_main("pulse", "0", "1500")
        self.assertEqual(code, 0)
        self.assertEqual(self.chip.count(0), 307)
        self.assertIn("channel 0: 1498 us, -0.2 degrees, held [not tuned", out)

    def test_a_servo_that_is_not_tuned_is_kept_to_the_narrow_range(self):
        code, out, err = self.run_main("pulse", "0", "2300")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("2300 us is outside the 1000 to 2000 us that channel 0 may be sent", err)
        self.assertIn("--wide allows 500 to 2500", err)
        self.assertEqual(self.chip.sent(0), [])

    def test_wide_is_how_its_limits_are_found(self):
        self.assertEqual(self.run_main("pulse", "0", "2300", "--wide")[0], 0)
        self.assertEqual(self.chip.count(0), counts(2300))
        code, _, err = self.run_main("pulse", "0", "2600", "--wide")
        self.assertEqual(code, 1)
        self.assertIn("outside the 500 to 2500 us", err)
        self.assertNotIn("--wide allows", err)

    def test_to_an_angle_and_by_an_angle(self):
        self.assertEqual(self.run_main("to", "pan", "30")[0], 0)
        self.assertEqual(self.chip.count(0), counts(1800))
        code, out, _ = self.run_main("by", "pan", "-20")  # a negative number is no option
        self.assertEqual(code, 0)
        self.assertEqual(self.chip.count(0), counts(1600))
        self.assertIn("pan (channel 0): 1601 us, +10.1 degrees, held", out)

    def test_servo_1_by_so_many_degrees(self):
        self.run_main("pulse", "1", "1500")
        self.assertEqual(self.run_main("by", "1", "20")[0], 0)
        self.assertEqual(self.chip.count(1), counts(307 * head.US_PER_COUNT + 200))

    def test_by_an_angle_needs_to_know_where_it_stands(self):
        code, _, err = self.run_main("by", "pan", "10")
        self.assertEqual(code, 1)
        self.assertIn("where pan stands is not known yet", err)
        self.assertIn("Send it somewhere first: pulse pan 1500.", err)
        self.assertEqual(self.chip.sent(0), [])
        code, _, err = self.run_main("by", "1", "10")  # by its channel: the hint says so too
        self.assertIn("where channel 1 stands is not known yet", err)
        self.assertIn("pulse 1 1500.", err)

    def test_an_angle_past_the_limit_goes_as_far_as_it_may_and_says_so(self):
        code, out, _ = self.run_main("to", "pan", "80")
        self.assertEqual(code, 0)
        self.assertEqual(self.chip.count(0), counts(2000))
        self.assertIn("+80.0 degrees is past its limit: it went as far as it may.", out)

    def test_a_tuned_servo_goes_by_its_own_figures(self):
        self.tune_both()
        self.run_main("to", "pan", "30")
        self.assertEqual(self.chip.count(0), counts(1180))  # a shorter pulse, here
        self.run_main("to", "1", "10")  # tilt, by its channel
        self.assertEqual(self.chip.count(1), counts(1600))
        self.assertTrue(self.chip.off(1))  # and let go, as its file says

    def test_centre_takes_every_tuned_servo_to_0_degrees(self):
        self.tune_both()
        code, out, _ = self.run_main("centre")
        self.assertEqual(code, 0)
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(1480), counts(1520)))
        self.assertEqual(len(out.splitlines()), 2)

    def test_center_is_centre_and_can_name_its_servos(self):
        self.assertEqual(self.run_main("center", "tilt")[0], 0)
        self.assertEqual(self.chip.count(1), 307)
        self.assertEqual(self.chip.sent(0), [])

    def test_home_takes_the_head_to_where_it_waits(self):
        self.tune_both()
        code, out, err = self.run_main("home")
        self.assertEqual((code, err), (0, ""))
        # Pan straight ahead and tilt 25 degrees up, which is 200 us more for
        # this tilt servo: not the centre.
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(1480), counts(1720)))
        self.assertEqual(len(out.splitlines()), 2)
        self.assertIn("tilt (channel 1): 1718 us, +24.7 degrees, let go", out)

    def test_home_is_where_the_setting_says(self):
        self.tune_both()
        with mock.patch.dict(os.environ, {head.HOME_ENV: "-20, 10"}):
            code, out, _ = self.run_main("home", "--speed", "120")
        self.assertEqual(code, 0)
        # Twenty degrees to the left is a longer pulse for this pan servo.
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(1680), counts(1600)))
        self.assertNotIn("note:", out)

    def test_a_home_past_a_limit_is_the_limit(self):
        self.tune_both()  # tilt may be sent 1200 to 2000 us: 40 degrees down to 60 up
        with mock.patch.dict(os.environ, {head.HOME_ENV: "0,80"}):
            self.assertEqual(self.run_main("home")[0], 0)
        self.assertEqual(self.chip.count(1), counts(2000))
        self.assertLessEqual(max(self.chip.sent(1)), counts(2000))

    def test_a_setting_that_is_not_two_angles_is_said_and_25_up_it_is(self):
        self.tune_both()
        with mock.patch.dict(os.environ, {head.HOME_ENV: "25"}):
            code, out, _ = self.run_main("home")
        self.assertEqual(code, 0)
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(1480), counts(1720)))
        self.assertIn("note: ROBOT_HEAD_HOME=25 is not two angles in degrees, pan and tilt, as "
                      "in ROBOT_HEAD_HOME=0,25. It went to pan 0, tilt 25 up.", out)

    def test_home_before_anything_is_tuned_goes_by_the_assumed_figures(self):
        self.assertEqual(self.run_main("home")[0], 0)
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(1500), counts(1750)))

    def test_home_is_for_pan_and_tilt_and_says_where_there_is_neither(self):
        head.save_servo(head.Servo("arm", 5, 1500, 10.0, 1000, 2000, True, True))
        code, out, err = self.run_main("home")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "Not done: the calibration file has no servo called pan or tilt.\n")
        self.assertEqual(self.chip.sent(5), [])

    def test_a_sweep_goes_to_both_limits_and_ends_at_the_centre(self):
        self.tune_both()
        self.run_main("to", "pan", "0")
        self.chip.writes.clear()
        self.assertEqual(self.run_main("sweep", "pan", "--speed", "120")[0], 0)
        sent = self.chip.sent(0)
        self.assertEqual((min(sent), max(sent)), (counts(680), counts(2330)))
        self.assertEqual(sent[-1], counts(1480))
        self.assertLess(sent.index(counts(680)), sent.index(counts(2330)))

    def test_release_lets_go_and_off_puts_the_chip_to_sleep(self):
        self.run_main("pulse", "0", "1500")
        code, out, _ = self.run_main("release", "0")
        self.assertEqual(code, 0)
        self.assertTrue(self.chip.off(0))
        self.assertIn("channel 0: 1498 us, -0.2 degrees, let go", out)
        code, out, _ = self.run_main("off")
        self.assertEqual(code, 0)
        self.assertTrue(self.chip.registers[head.MODE1] & SLEEP)
        self.assertIn("The servos are not held.", out)

    def test_after_off_the_place_is_the_one_remembered(self):
        self.run_main("pulse", "0", "1700")
        self.run_main("off")
        code, out, _ = self.run_main("check")
        self.assertEqual(code, 0)
        self.assertIn("pan (channel 0): nothing sent since the board was set up; the last "
                      "pulse before that was 1698 us, +19.8 degrees [not tuned", out)

    def test_after_the_power_was_off_a_servo_left_at_its_shortest_pulse_is_still_known(self):
        self.run_main("pulse", "0", "500", "--wide")
        self.run_main("off")
        code, out, _ = self.run_main("check")
        self.assertEqual(code, 0)
        self.assertIn("pan (channel 0): nothing sent since the board was set up; the last "
                      "pulse before that was 498 us", out)
        # So the next move steps away from there and does not leap. It begins
        # at the narrow range's end, which a servo that is not tuned is held to.
        self.chip.writes.clear()
        self.run_main("pulse", "0", "1100")
        sent = self.chip.sent(0)
        self.assertGreater(len(sent), 3)
        self.assertEqual(sent[-1], counts(1100))
        self.assertLess(sent[0], counts(1010))

    def test_an_angle_is_never_minus_nothing(self):
        self.assertEqual(head._signed(-0.04), "+0.0")
        self.assertEqual(head._signed(-0.4, 0), "+0")
        self.assertEqual(head._signed(-12.26), "-12.3")
        self.tune_both()
        self.run_main("to", "tilt", "0")  # the chip makes 1517.7 us of the 1520
        self.chip.writes.clear()
        code, out, _ = self.run_main("by", "tilt", "0.3")
        self.assertNotIn("-0.0", out)

    def test_ctrl_c_says_that_the_servos_stay(self):
        with mock.patch.object(head, "check", side_effect=KeyboardInterrupt):
            code, _, err = self.run_main("check")
        self.assertEqual(code, 130)
        self.assertIn("The servos stay where they have got to.", err)

    def test_the_bus_is_given_up_after_every_command(self):
        for words in (("check",), ("pulse", "0", "1500"), ("to", "pan", "5"), ("centre",),
                      ("home",), ("sweep", "0"), ("release",), ("off",),
                      ("pulse", "0", "9999")):
            self.run_main(*words)
            self.assertFalse(self.bus.open, words)


class Tuning(HeadCase):
    def tune(self, *typed, which="pan", channel=None):
        """Type these lines into a tuning; what it said, line by line."""
        said, lines = [], list(typed)

        def ask(prompt):
            self.assertFalse(self.bus.open, "the bus was held while waiting for a line")
            said.append(prompt)
            if not lines:
                raise EOFError
            return lines.pop(0)

        head.tune(which, channel, ask=ask, say=said.append)
        return said

    def test_a_servo_is_found_and_saved(self):
        said = self.tune("+", "-10", "centre", "1100", "limit", "1900", "limit", "angle -40",
                         "hold off", "save", "quit")
        middle = 307 * head.US_PER_COUNT  # where the two nudges left it
        saved = head.saved_servos()["pan"]
        self.assertEqual(saved.channel, 0)
        self.assertAlmostEqual(saved.centre_us, middle, places=1)
        self.assertAlmostEqual(saved.min_us, counts(1100) * head.US_PER_COUNT, places=1)
        self.assertAlmostEqual(saved.max_us, counts(1900) * head.US_PER_COUNT, places=1)
        # A longer pulse was said to be 40 degrees to the left.
        self.assertAlmostEqual(saved.us_per_degree, -10.0, delta=0.1)
        self.assertFalse(saved.hold)
        self.assertTrue(saved.tuned)
        self.assertIn("Saved in", said[-2])
        self.assertIn("pan on channel 0 turns from -40 to +40 degrees.", said[-2])

    def test_it_says_at_the_start_that_the_first_step_is_a_jump(self):
        said = self.tune()
        self.assertEqual(said[0], "Tuning pan on channel 0. 'help' lists what can be typed.")
        self.assertIn("the first step takes it to about 1500 us at once", said[1])
        self.assertEqual(said[2], "pan at 1500 us> ")
        self.assertEqual(self.chip.sent(0), [])  # nothing moves before a line is typed

    def test_where_it_stands_is_known_it_starts_there_and_says_nothing_of_a_jump(self):
        self.run_main("pulse", "0", "1700")
        said = self.tune()
        self.assertEqual(said[1], "pan at 1698 us> ")

    def test_a_nudge_is_one_small_step_and_is_remembered(self):
        said = self.tune("+25", "-")
        first = counts(1525)
        self.assertEqual(self.chip.sent(0), [first, counts(first * head.US_PER_COUNT - 10)])
        self.assertEqual(said[3], "pan at 1523 us> ")
        self.assertAlmostEqual(head.remembered()[0], self.chip.count(0) * head.US_PER_COUNT,
                               places=1)

    def test_a_nudge_is_never_a_leap(self):
        said = self.tune("+500")
        self.assertIn("At most 200 us in one step.", said)
        self.assertEqual(self.chip.sent(0), [])

    def test_the_widest_range_is_the_end_of_it(self):
        said = self.tune("600", "-150", "2600")
        self.assertEqual(self.chip.count(0), counts(600))
        self.assertTrue(any("outside the 500 to 2500 us" in line for line in said))

    def test_limits_at_the_two_ends_of_what_a_servo_is_sent_are_kept(self):
        # The shortest pulse the chip makes is 497.8 us: saved as that figure,
        # the servo must still be there when the file is read again.
        said = self.tune("+", "centre", "500", "limit", "2500", "limit", "angle -90", "save",
                         "quit")
        self.assertTrue(any("Saved in" in line for line in said))
        saved = head.saved_servos()["pan"]
        self.assertTrue(saved.tuned)
        self.assertAlmostEqual(saved.min_us, counts(500) * head.US_PER_COUNT, places=1)
        self.assertAlmostEqual(saved.max_us, counts(2500) * head.US_PER_COUNT, places=1)
        self.chip.writes.clear()
        code, _, err = self.run_main("sweep", "pan")
        self.assertEqual((code, err), (0, ""))
        sent = self.chip.sent(0)
        self.assertEqual((min(sent), max(sent)), (counts(500), counts(2500)))

    def test_nothing_is_saved_until_everything_is_marked(self):
        said = self.tune("save", "+", "centre", "save")
        self.assertIn("Not saved. Still to be marked: centre, limit (shorter pulses), limit "
                      "(longer pulses), angle.", said)
        self.assertIn("Not saved. Still to be marked: limit (shorter pulses), limit (longer "
                      "pulses), angle.", said)
        self.assertFalse((self.data / head.CALIBRATION_NAME).exists())

    def test_a_limit_and_an_angle_need_the_centre_first(self):
        said = self.tune("limit", "angle 30")
        self.assertIn("Mark the centre first: which limit this is is told from it.", said)
        self.assertIn("Mark the centre first: the angle is counted from it.", said)

    def test_an_angle_must_be_one_and_must_be_away_from_the_centre(self):
        said = self.tune("+", "centre", "angle 30", "+100", "angle", "angle x", "angle 2",
                         "angle 10")
        hint = ("Give the angle at which it now stands, well away from the centre (angle 90, "
                "angle -45).")
        self.assertEqual(said.count(hint), 3)
        self.assertTrue(any("which no servo has" in line for line in said))
        self.assertTrue(any("us make a degree." in line for line in said))

    def test_the_centre_itself_is_no_limit(self):
        self.assertIn("This is the centre itself.", self.tune("+", "centre", "limit"))

    def test_leaving_without_saving_drops_what_was_marked(self):
        self.tune("+", "centre", "1100", "limit", "1900", "limit", "angle 40", "quit")
        self.assertFalse((self.data / head.CALIBRATION_NAME).exists())

    def test_a_tuned_servo_starts_from_its_saved_marks(self):
        self.tune_both()
        said = self.tune("show", "hold on", "save", which="tilt")
        shown = said[said.index("tilt at 1500 us> ") + 1]
        self.assertIn("centre: 1520 us", shown)
        self.assertIn("scale: +8.00 us a degree", shown)
        self.assertIn("after a move: let go", shown)
        self.assertTrue(head.saved_servos()["tilt"].hold)
        self.assertEqual(head.saved_servos()["pan"].us_per_degree, -10.0)  # left as it was

    def test_an_angle_on_each_side_gives_each_side_its_own_scale(self):
        said = self.tune("+", "centre", "1100", "limit", "angle 40", "1900", "limit",
                         "angle -30", "show", "save", "quit")
        middle = counts(1510) * head.US_PER_COUNT
        above = (counts(1100) * head.US_PER_COUNT - middle) / 40
        under = (counts(1900) * head.US_PER_COUNT - middle) / -30
        saved = head.saved_servos()["pan"]
        self.assertAlmostEqual(saved.us_per_degree, above, places=2)  # about -10.25
        self.assertAlmostEqual(saved.us_per_degree_below, under, places=2)  # about -13.01
        self.assertIn(f"{above:+.2f} us make a degree.", said)
        self.assertIn(f"{under:+.2f} us make a degree to the left; to the right it stays "
                      f"{above:+.2f}.", said)
        shown = next(line for line in said if line.startswith("  centre:"))
        self.assertIn(f"  scale: {above:+.2f} us a degree to the right, {under:+.2f} to the "
                      "left", shown)
        self.assertIn("pan on channel 0 turns from -30 to +40 degrees.", said[-2])

    def test_an_angle_marked_anew_takes_the_place_of_the_one_figure_a_servo_had(self):
        self.tune_both()  # tilt: 8 us a degree, for both sides
        said = self.tune("1280", "angle -20", "save", which="tilt")
        saved = head.saved_servos()["tilt"]
        figure = (counts(1280) * head.US_PER_COUNT - 1520) / -20
        self.assertAlmostEqual(saved.us_per_degree, figure, places=2)  # about +12.07
        self.assertIsNone(saved.us_per_degree_below)
        self.assertIn(f"{figure:+.2f} us make a degree.", said)

    def test_a_servo_with_two_figures_keeps_the_side_that_is_not_marked(self):
        head.save_servo(head.Servo("tilt", 1, 1500, -9.0, 1000, 2000, True, True, -11.0))
        said = self.tune("show", "1300", "angle 25", "save", which="tilt")
        shown = next(line for line in said if line.startswith("  centre:"))
        self.assertIn("  scale: -9.00 us a degree up, -11.00 down", shown)
        figure = (counts(1300) * head.US_PER_COUNT - 1500) / 25
        saved = head.saved_servos()["tilt"]
        self.assertAlmostEqual(saved.us_per_degree, figure, places=2)  # about -8.08
        self.assertEqual(saved.us_per_degree_below, -11.0)
        self.assertIn(f"{figure:+.2f} us make a degree up; down it stays -11.00.", said)

    def test_two_angles_that_have_it_turn_opposite_ways_are_not_saved(self):
        said = self.tune("+", "centre", "1100", "limit", "angle 40", "angle -40", "1900",
                         "limit", "save")
        self.assertIn("Not saved: the two angles have the servo turn opposite ways. Mark one of "
                      "them again.", said)
        self.assertFalse((self.data / head.CALIBRATION_NAME).exists())

    def test_release_and_help_and_a_word_that_is_none(self):
        said = self.tune("+", "release", "help", "dance", "")
        self.assertTrue(self.chip.off(0))
        self.assertIn("Let go.", said)
        self.assertIn(head.TUNE_HELP, said)
        self.assertIn("That is none of the commands: 'help' lists them.", said)

    def test_a_board_that_stops_answering_is_said_and_the_tuning_goes_on(self):
        said, lines = [], ["+", "+", "quit"]

        def ask(prompt):
            self.chip.silent = len(lines) == 2  # for the second nudge only
            return lines.pop(0)

        head.tune("pan", ask=ask, say=said.append)
        self.assertIn("Not done: the servo board does not answer", said)
        self.assertEqual(lines, [])

    def test_a_servo_is_tuned_under_a_name(self):
        for which in ("0", "7x", "Pan Left"):
            with self.assertRaisesRegex(head.HeadError, "tune takes a servo's name"):
                self.tune(which=which)

    def test_a_new_name_says_where_it_is_plugged_in(self):
        with self.assertRaisesRegex(head.HeadError, "'jaw' is a new name.*--channel N"):
            self.tune(which="jaw")
        with self.assertRaisesRegex(head.HeadError, "channels are 0 to 15"):
            self.tune(which="jaw", channel=16)
        said = self.tune("+", "centre", "1300", "limit", "1700", "limit", "angle 20", "save",
                         which="jaw", channel=4)
        self.assertEqual(said[0], "Tuning jaw on channel 4. 'help' lists what can be typed.")
        self.assertEqual(head.saved_servos()["jaw"].channel, 4)
        self.assertEqual(self.chip.sent(0), [])

    def test_the_channel_can_be_said_for_pan_as_well(self):
        self.tune("+", which="pan", channel=3)
        self.assertEqual(self.chip.sent(3), [counts(1510)])

    def test_from_the_command_line(self):
        with mock.patch.object(head, "tune") as tuned:
            self.assertEqual(self.run_main("tune", "tilt", "--channel", "2")[0], 0)
        tuned.assert_called_once_with("tilt", 2)


class WhetherThereIsAHead(HeadCase):
    def setUp(self):
        super().setUp()
        self.tune_both()
        device = self.data / "i2c-1"
        device.write_bytes(b"")
        for patch in (mock.patch.dict(os.environ, {"ROBOT_HEAD_BUS": "1"}),
                      mock.patch.object(head, "_posix", return_value=True),
                      mock.patch.object(head, "device_path", lambda number: str(device))):
            patch.start()
            self.addCleanup(patch.stop)
        self.device = device

    def test_with_the_bus_a_tuned_servo_and_a_board_that_answers(self):
        self.assertTrue(head.available())
        self.assertEqual(self.chip.writes, [])  # asking changes nothing on the chip
        self.assertFalse(self.bus.open)

    def test_the_tests_have_none(self):
        # As tests/__init__.py leaves it: on a Pi with a real head as well, no
        # run under test is offered the two tools.
        self.assertIn("move_head", tools.available_tools())
        with mock.patch.dict(os.environ, {"ROBOT_HEAD_BUS": "none"}):
            self.assertFalse(head.available())
            self.assertNotIn("move_head", tools.available_tools())
            self.assertNotIn("head_position", tools.available_tools())

    def test_not_on_a_pc(self):
        with mock.patch.object(head, "_posix", return_value=False):
            self.assertFalse(head.available())

    def test_not_where_i2c_is_off(self):
        self.device.unlink()
        self.assertFalse(head.available())

    def test_not_before_pan_or_tilt_has_been_tuned(self):
        (self.data / head.CALIBRATION_NAME).unlink()
        self.assertFalse(head.available())
        head.save_servo(head.Servo("jaw", 4, tuned=True))  # no part of the head
        self.assertFalse(head.available())
        head.save_servo(head.Servo("tilt", 1, tuned=True))
        self.assertTrue(head.available())

    def test_not_where_the_board_does_not_answer(self):
        self.chip.silent = True
        self.assertFalse(head.available())

    def test_a_board_another_program_is_using_is_there(self):
        self.bus.busy = True
        self.assertTrue(head.available())

    def test_it_is_asked_without_waiting_for_the_bus(self):
        with mock.patch.object(head, "open_bus", return_value=self.bus) as opened:
            head.available()
        opened.assert_called_once_with(wait=0)

    def test_whatever_goes_wrong_it_only_says_no(self):
        with mock.patch.object(head, "saved_servos", side_effect=RuntimeError("odd")):
            self.assertFalse(head.available())


class TheTools(HeadCase):
    def setUp(self):
        super().setUp()
        self.tune_both()

    def test_the_head_turns_to_the_angles_given(self):
        said = head.move_head({"pan": 30, "tilt": -10})
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(1180), counts(1440)))
        self.assertEqual(said, "The head has moved. The head points: pan 30 (30 degrees "
                         "right), tilt -10 (10 degrees down). Limits: pan -85 to 80, tilt "
                         "-40 to 60.")
        self.assertFalse(self.bus.open)

    def test_one_angle_alone_leaves_the_other_servo_where_it_is(self):
        head.move_head({"pan": 30, "tilt": 20})
        self.chip.writes.clear()
        said = head.move_head({"tilt": 0})
        self.assertEqual(self.chip.sent(0), [])
        self.assertIn("pan 30 (30 degrees right), tilt 0 (level)", said)

    def test_relative_adds_to_where_it_points(self):
        head.move_head({"pan": 30, "tilt": 10})
        said = head.move_head({"pan": -45, "tilt": 5, "relative": True})
        self.assertIn("pan -15 (15 degrees left), tilt 15 (15 degrees up)", said)
        self.assertEqual(head.move_head({"pan": 15, "relative": True}).count("pan 0 (straight "
                                                                             "ahead)"), 1)

    def test_relative_to_a_place_that_is_not_known_is_refused(self):
        with self.assertRaisesRegex(head.HeadError, "not known yet.*without 'relative' first"):
            head.move_head({"pan": 10, "relative": True})
        self.assertEqual(self.chip.sent(0), [])
        self.assertFalse(self.bus.open)

    def test_an_angle_past_a_limit_goes_as_far_as_it_can_and_says_so(self):
        said = head.move_head({"pan": 120, "tilt": -90})
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(680), counts(1200)))
        self.assertIn("pan 80 (80 degrees right), tilt -40 (40 degrees down)", said)
        self.assertIn("pan 120 is past its limit, so it went as far as it can.", said)
        self.assertIn("tilt -90 is past its limit, so it went as far as it can.", said)

    def test_the_limits_it_states_can_be_asked_for(self):
        said = head.move_head({"pan": -85, "tilt": 60})
        self.assertNotIn("past its limit", said)

    def test_no_pulse_of_the_tool_is_outside_the_limits_wherever_the_servo_was_left(self):
        # Left past its limit by hand, with the command line's --wide, and
        # then the chip loses its power: the file remembers the place.
        self.assertEqual(self.run_main("pulse", "pan", "2450", "--wide")[0], 0)
        for chip in (self.chip, Chip()):
            self.bus.chip = self.chip = chip
            chip.writes.clear()
            head.move_head({"pan": 0})
            sent = chip.sent(0)
            self.assertLessEqual(max(sent), counts(2330), "past the longer limit")
            self.assertGreaterEqual(min(sent), counts(680))
            self.assertEqual(sent[-1], counts(1480))
            self.run_main("pulse", "pan", "2450", "--wide")

    def test_a_limit_a_hair_short_of_a_whole_degree_is_stated_as_that_degree(self):
        # As a tuning really saved it: the limit marked at "70 degrees" is
        # 69.99 once the figures are rounded for the file.
        head.save_servo(head.Servo("tilt", 1, 1498.2, 8.575, 1151.7, 2098.4, True, True))
        said = head.move_head({"tilt": 70})
        self.assertIn("Limits: pan -85 to 80, tilt -40 to 70.", said)
        self.assertIn("tilt 70 (70 degrees up)", said)
        self.assertNotIn("past its limit", said)
        self.assertIn("tilt 71 is past its limit", head.move_head({"tilt": 71}))

    def test_the_limits_of_a_servo_with_two_figures_can_be_asked_for(self):
        # As the tilt servo of 2026-12-26 is saved: quicker above level than
        # below, so its limits are counted each with its own figure.
        head.save_servo(head.Servo("tilt", 1, 1708.0, -9.4, 1000.4, 2498.6, True, True, -10.8))
        said = head.move_head({"tilt": -73})
        self.assertIn("Limits: pan -85 to 80, tilt -73 to 75.", said)
        self.assertIn("tilt -73 (73 degrees down)", said)
        self.assertNotIn("past its limit", said)
        self.assertEqual(self.chip.count(1), counts(1708.0 + 73 * 10.8))
        said = head.move_head({"tilt": 75})
        self.assertNotIn("past its limit", said)
        self.assertEqual(self.chip.count(1), counts(1708.0 - 75 * 9.4))
        self.assertIn("tilt 76 is past its limit", head.move_head({"tilt": 76}))
        self.assertIn("tilt -74 is past its limit", head.move_head({"tilt": -74}))

    def test_what_is_given_is_checked_before_anything_moves(self):
        for given, complaint in (({}, "give 'pan', 'tilt' or both"),
                                 ({"relative": True}, "give 'pan', 'tilt' or both"),
                                 ({"pan": "left"}, "'pan' must be a number of degrees"),
                                 ({"tilt": True}, "'tilt' must be a number of degrees"),
                                 ({"pan": 720}, "'pan' must be a number of degrees"),
                                 ({"pan": float("nan")}, "'pan' must be a number"),
                                 ({"pan": 10, "relative": "yes"}, "'relative' must be true")):
            with self.assertRaisesRegex(ValueError, complaint, msg=given):
                head.move_head(given)
        self.assertEqual(self.bus.opened, 0)

    def test_a_head_with_one_servo_says_which_it_has(self):
        (self.data / head.CALIBRATION_NAME).unlink()
        head.save_servo(head.Servo("tilt", 1, 1520, 8.0, 1200, 2000, True, True))
        with self.assertRaisesRegex(head.HeadError, "no pan servo set up, only tilt"):
            head.move_head({"pan": 10, "tilt": 10})
        self.assertEqual(self.bus.opened, 0)
        self.assertEqual(head.move_head({"tilt": 10}), "The head has moved. The head points: "
                         "tilt 10 (10 degrees up). Limits: tilt -40 to 60.")

    def test_a_head_that_was_never_set_up(self):
        (self.data / head.CALIBRATION_NAME).unlink()
        for tool in (head.move_head, head.head_position):
            with self.assertRaisesRegex(head.HeadError, "has not been set up"):
                tool({"pan": 1})

    def test_where_it_points(self):
        head.move_head({"pan": -20, "tilt": 15})
        self.chip.writes.clear()
        said = head.head_position({})
        self.assertEqual(said, "The head points: pan -20 (20 degrees left), tilt 15 (15 "
                         "degrees up). Limits: pan -85 to 80, tilt -40 to 60. Positive pan is "
                         "to the robot's own right, positive tilt is up.")
        self.assertEqual(self.chip.writes, [])  # asking moves nothing
        self.assertEqual(head.head_position(), said)

    def test_before_the_first_move_it_does_not_know(self):
        said = head.head_position({})
        self.assertIn("The head points: pan not known (nothing has been sent to it yet), tilt "
                      "not known (nothing has been sent to it yet). Limits:", said)
        self.assertEqual(self.chip.sent(0), [])

    def test_one_servo_moved_and_the_other_not_yet(self):
        said = head.move_head({"pan": 30})
        self.assertIn("The head points: pan 30 (30 degrees right), tilt not known (nothing has "
                      "been sent to it yet).", said)

    def test_after_a_restart_it_says_where_it_was_last_sent(self):
        head.move_head({"pan": 30, "tilt": -10})
        self.bus.chip = self.chip = Chip()  # the Pi was off: the chip has lost it all
        said = head.head_position({})
        self.assertIn("pan 30 (30 degrees right; where it was last sent, before the servo "
                      "board was off: it may have been moved since)", said)
        # A move from there starts gently, and is then known for sure.
        said = head.move_head({"pan": 10, "relative": True})
        self.assertIn("pan 40 (40 degrees right), tilt -10 (10 degrees down; where", said)
        self.assertGreater(len(self.chip.sent(0)), 5)

    def test_a_board_that_does_not_answer_says_what_to_check(self):
        self.chip.silent = True
        with self.assertRaisesRegex(head.HeadError, "does not answer"):
            head.head_position({})

    def test_the_real_bus_tells_what_to_check(self):
        bus = head.Bus(number=1, address=0x40)
        said = str(bus._silent(OSError(121, "Remote I/O error")))
        self.assertIn("does not answer at 0x40 on I2C bus 1 (Remote I/O error)", said)
        self.assertIn("VCC to 3.3 V, GND, SDA, SCL", said)
        self.assertIn("'i2cdetect -y 1' should show 40", said)


class ForAProgramThatLooks(HeadCase):
    """aim_at, pointing, look_towards, home and look_home: what the watch
    turns the head with when a look of its own has seen somebody, and takes
    it back with when nobody is there."""

    def angle(self, name):
        servo = head.saved_servos()[name]
        return servo.degrees_of(self.chip.count(servo.channel) * head.US_PER_COUNT)

    def test_level_the_head_turns_by_what_the_camera_sees(self):
        self.assertEqual(head.aim_at(7, -3, 0, 0), (7.0, -3.0000000000000004))
        for now, seen, wanted in (((5, 0), (10, 0), (15, 0)), ((5, 0), (0, -8), (5, -8)),
                                  ((-20, 12), (0, 6), (-20, 18))):
            pan, tilt = head.aim_at(*now, *seen)
            self.assertAlmostEqual(pan, wanted[0], places=6)
            self.assertAlmostEqual(tilt, wanted[1], places=6)

    def test_looking_up_pan_turns_further_for_the_same_place_in_the_picture(self):
        pan, tilt = head.aim_at(0, 40, 10, 0)
        self.assertAlmostEqual(pan, 12.96, places=2)
        # And what is off to one side stands lower than the middle it is level with.
        self.assertAlmostEqual(tilt, 39.27, places=2)
        pan, _ = head.aim_at(0, -40, -10, 0)
        self.assertAlmostEqual(pan, -12.96, places=2)

    def test_what_the_camera_sees_to_one_side_comes_to_the_middle_slowly(self):
        self.tune_both()
        self.run_main("centre")
        before = self.angle("pan")
        self.chip.writes.clear()
        went = head.look_towards(10, 0, speed=30)
        self.assertAlmostEqual(went["pan"], before + 10, places=2)
        self.assertAlmostEqual(self.angle("pan"), before + 10, delta=0.3)
        # To the right is a shorter pulse for this servo, and it went in steps:
        # ten degrees at thirty a second are 17 of them.
        sent = self.chip.sent(0)
        self.assertEqual(len(sent), 17)
        self.assertEqual(sent, sorted(sent, reverse=True))
        self.assertAlmostEqual(self.angle("tilt"), 0, delta=0.4)  # tilt had nowhere to go

    def test_up_and_to_the_left_at_once(self):
        self.tune_both()
        self.run_main("centre")
        pan, tilt = head.aim_at(self.angle("pan"), self.angle("tilt"), -12, 9)
        went = head.look_towards(-12, 9)
        self.assertAlmostEqual(went["pan"], pan, places=6)
        self.assertAlmostEqual(went["tilt"], tilt, places=6)
        # Each servo stands within one step of the chip's of where it was sent:
        # 4.88 us are half a degree for pan and six tenths for tilt.
        self.assertAlmostEqual(self.angle("pan"), pan, delta=0.3)
        self.assertAlmostEqual(self.angle("tilt"), tilt, delta=0.35)
        self.assertLess(self.angle("pan"), -11)
        self.assertGreater(self.angle("tilt"), 8)

    def test_a_servo_nothing_was_sent_to_is_taken_to_stand_at_0(self):
        self.tune_both()
        went = head.look_towards(-15, 0)
        self.assertAlmostEqual(went["pan"], -15, places=6)
        # At once: where it stood was not known. To the left is a longer pulse.
        self.assertEqual(self.chip.sent(0), [counts(1480 + 150)])

    def test_after_the_power_was_off_it_goes_on_from_where_it_was_last_sent(self):
        self.tune_both()
        self.run_main("to", "pan", "30")
        self.run_main("off")
        self.assertAlmostEqual(head.pointing()["pan"], 30, delta=0.3)
        went = head.look_towards(5, 0)
        self.assertAlmostEqual(went["pan"], 35, delta=0.3)

    def test_it_goes_no_further_than_a_limit(self):
        self.tune_both()  # tilt may be sent 1200 to 2000 us: 40 degrees down to 60 up
        self.run_main("to", "tilt", "50")
        went = head.look_towards(0, 25)
        self.assertAlmostEqual(went["tilt"], 60, places=6)
        self.assertEqual(self.chip.count(1), counts(2000))
        self.assertLessEqual(max(self.chip.sent(1)), counts(2000))

    def test_home_is_25_degrees_up_unless_the_setting_names_another_place(self):
        self.assertEqual(head.home_asked(), {"pan": 0.0, "tilt": 25.0})
        self.assertEqual(head.home_problem(), "")
        for given, pan, tilt in (("0,25", 0, 25), ("10, -5", 10, -5), (" -20.5 30 ", -20.5, 30),
                                 ("0,0", 0, 0)):
            with mock.patch.dict(os.environ, {head.HOME_ENV: given}):
                self.assertEqual(head.home_asked(), {"pan": pan, "tilt": tilt}, given)
                self.assertEqual(head.home_problem(), "", given)

    def test_a_setting_that_is_not_two_angles_is_left_out_and_said(self):
        for given in ("25", "up", "0,25,3", "0;25", "nan,0", "0,inf", "0,400"):
            with mock.patch.dict(os.environ, {head.HOME_ENV: given}):
                self.assertEqual(head.home_asked(), {"pan": 0.0, "tilt": 25.0}, given)
                self.assertTrue(head.home_problem().startswith(
                    f"ROBOT_HEAD_HOME={given} is not two angles in degrees"), given)

    def test_the_angles_as_they_are_said(self):
        self.assertEqual(head.in_words({"pan": 0.0, "tilt": 25.0}), "pan 0, tilt 25 up")
        self.assertEqual(head.in_words({"pan": -20.4, "tilt": -0.3}), "pan 20 left, tilt 0")
        self.assertEqual(head.in_words({"pan": 12.6, "tilt": -7}), "pan 13 right, tilt 7 down")

    def test_the_home_is_told_as_the_servos_can_reach_it_and_nothing_moves(self):
        self.tune_both()  # pan 85 degrees left to 80 right, tilt 40 down to 60 up
        self.assertEqual(head.home(), {"pan": 0.0, "tilt": 25.0})
        with mock.patch.dict(os.environ, {head.HOME_ENV: "-90,80"}):
            self.assertEqual(head.home(), {"pan": -85.0, "tilt": 60.0})
        self.assertEqual((self.chip.writes, self.bus.opened), ([], 0))

    def test_back_to_its_home(self):
        self.tune_both()
        self.run_main("to", "pan", "30")
        self.run_main("to", "tilt", "-20")
        self.assertEqual(head.look_home(speed=30), {"pan": 0.0, "tilt": 25.0})
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(1480), counts(1720)))

    def test_back_to_a_home_of_the_owners_own_as_far_as_the_limits_let_it(self):
        self.tune_both()
        self.run_main("to", "pan", "30")
        self.run_main("to", "tilt", "-20")
        with mock.patch.dict(os.environ, {head.HOME_ENV: "-90,80"}):
            self.assertEqual(head.look_home(), {"pan": -85.0, "tilt": 60.0})
        self.assertEqual((self.chip.count(0), self.chip.count(1)), (counts(2330), counts(2000)))
        self.assertLessEqual(max(self.chip.sent(0)), counts(2330))

    def test_home_moves_only_a_servo_whose_place_is_known(self):
        self.tune_both()
        self.assertEqual(head.look_home(), {})
        self.assertEqual((self.chip.sent(0), self.chip.sent(1)), ([], []))
        self.run_main("to", "pan", "30")
        self.chip.writes.clear()
        self.assertEqual(head.look_home(), {"pan": 0.0})
        self.assertEqual(self.chip.sent(1), [])

    def test_where_it_points_is_told_and_nothing_moves(self):
        self.tune_both()
        self.assertEqual(head.pointing(), {"pan": None, "tilt": None})
        self.run_main("to", "pan", "30")
        self.chip.writes.clear()
        now = head.pointing()
        self.assertAlmostEqual(now["pan"], 30, delta=0.3)
        self.assertIsNone(now["tilt"])
        self.assertEqual(self.chip.writes, [])

    def test_a_head_that_was_never_set_up_is_said(self):
        for ask in (head.pointing, head.home, head.look_home, lambda: head.look_towards(1, 1)):
            with self.assertRaisesRegex(head.HeadError, "has not been set up"):
                ask()

    def test_they_wait_for_the_bus_as_long_as_they_are_told_and_give_it_up(self):
        self.tune_both()
        waits = []
        with mock.patch.object(head, "open_bus", lambda wait=None: waits.append(wait) or self.bus):
            head.pointing(wait=2)
            head.look_home(wait=3)
            head.look_towards(0, 0, wait=4)
        self.assertEqual(waits, [2, 3, 4])
        self.assertFalse(self.bus.open)


class AtRest(HeadCase):
    """rest, at_rest and end_rest: a run that is about to power the Pi off
    takes the head home and has it stay there, and a program that turns the
    head by what its camera sees leaves it alone meanwhile."""

    def setUp(self):
        super().setUp()
        self.file = self.data / "at-rest"
        patch = mock.patch.dict(os.environ, {head.REST_ENV: str(self.file)})
        patch.start()
        self.addCleanup(patch.stop)
        self.tune_both()
        self.run_main("to", "pan", "30")
        self.run_main("to", "tilt", "-20")
        self.chip.writes.clear()

    def at_home(self):
        return (self.chip.count(0), self.chip.count(1)) == (counts(1480), counts(1720))

    def aged(self, seconds):
        """The file as it would be `seconds` after it was written."""
        written = self.file.stat().st_mtime
        os.utime(self.file, (written - seconds, written - seconds))

    def test_the_head_goes_home_and_is_at_rest(self):
        self.assertFalse(head.at_rest())
        self.assertEqual(head.rest(speed=30), {"pan": 0.0, "tilt": 25.0})
        self.assertTrue(self.at_home())
        self.assertTrue(head.at_rest())
        self.assertFalse(self.bus.open)
        # In steps, like every move: tilt has 45 degrees to go, at thirty a second.
        self.assertGreater(len(self.chip.sent(1)), 50)

    def test_to_a_home_of_the_owners_own(self):
        with mock.patch.dict(os.environ, {head.HOME_ENV: "0,20"}):
            self.assertEqual(head.rest(), {"pan": 0.0, "tilt": 20.0})
        self.assertEqual(self.chip.count(1), counts(1680))

    def test_the_file_is_written_before_the_head_moves(self):
        seen = []
        with mock.patch.object(head, "look_home",
                               lambda speed, wait: seen.append((head.at_rest(), wait)) or {}):
            self.assertEqual(head.rest(wait=5), {})
        self.assertEqual(seen, [(True, 5)])

    def test_at_rest_a_program_that_looks_turns_nothing(self):
        head.rest()
        self.chip.writes.clear()
        opened = self.bus.opened
        self.assertEqual(head.look_towards(10, 5), {})
        self.assertEqual((self.chip.sent(0), self.chip.sent(1)), ([], []))
        self.assertTrue(self.at_home())
        # It asked with the bus in hand, and gave the bus back.
        self.assertEqual((self.bus.opened, self.bus.open), (opened + 1, False))

    def test_whether_it_is_at_rest_is_asked_with_the_bus_in_hand(self):
        # Not before: a rest() that waited for this program's last move has
        # written its file by then.
        had = []
        with mock.patch.object(head, "at_rest", lambda: had.append(self.bus.open) or False):
            went = head.look_towards(10, 0)
        self.assertEqual(had, [True])
        self.assertGreater(went["pan"], 39)  # and, not at rest, it turned: from 30

    def test_going_home_is_not_held_back(self):
        # It is where the head is, and a rest asked again goes by it.
        head.rest()
        self.run_main("to", "pan", "30")
        self.assertEqual(head.look_home(), {"pan": 0.0, "tilt": 25.0})
        self.assertTrue(self.at_home())

    def test_asked_again_it_brings_back_a_head_that_was_turned_meanwhile(self):
        head.rest()
        self.aged(head.REST_SECONDS + 1)
        self.assertFalse(head.at_rest())
        self.assertGreater(head.look_towards(10, 0)["pan"], 9)
        self.assertFalse(self.at_home())
        self.assertEqual(head.rest(), {"pan": 0.0, "tilt": 25.0})
        self.assertTrue(self.at_home())
        self.assertTrue(head.at_rest())

    def test_asked_again_at_home_it_sends_nothing_new_and_counts_from_now(self):
        head.rest()
        self.aged(head.REST_SECONDS - 10)
        self.chip.writes.clear()
        self.assertEqual(head.rest(), {"pan": 0.0, "tilt": 25.0})
        self.assertEqual((self.chip.sent(0), self.chip.sent(1)), ([counts(1480)], [counts(1720)]))
        self.aged(head.REST_SECONDS - 10)
        self.assertTrue(head.at_rest())

    def test_it_ends_by_itself_where_the_power_off_did_not_come(self):
        head.rest()
        written = self.file.stat().st_mtime
        self.assertTrue(head.at_rest(now=written + head.REST_SECONDS - 1))
        self.assertFalse(head.at_rest(now=written + head.REST_SECONDS + 1))
        # A file from a time that is yet to come: the Pi's clock was set since.
        self.assertTrue(head.at_rest(now=written - head.REST_SECONDS + 1))
        self.assertFalse(head.at_rest(now=written - head.REST_SECONDS - 1))
        self.assertEqual(head.REST_SECONDS, 120)

    def test_it_can_be_ended(self):
        head.rest()
        head.end_rest()
        self.assertFalse(head.at_rest())
        self.assertFalse(self.file.exists())
        self.assertGreater(head.look_towards(10, 0)["pan"], 9)
        self.assertFalse(self.at_home())
        head.end_rest()  # twice is as good as once

    def test_the_tools_and_the_command_line_move_it_all_the_same(self):
        head.rest()
        self.assertEqual(self.run_main("to", "pan", "10")[0], 0)
        self.assertEqual(self.chip.count(0), counts(1380))
        self.assertIn("The head has moved.", head.move_head({"tilt": 5}))

    def test_by_itself_the_file_is_in_the_temp_folder(self):
        with mock.patch.dict(os.environ, {head.REST_ENV: ""}):
            self.assertEqual(head.rest_file(), Path(tempfile.gettempdir()) / "robot-head-at-rest")
        self.assertEqual(head.rest_file(), self.file)

    def test_with_no_file_the_head_goes_home_and_nothing_says_that_it_rests(self):
        for word in ("none", " NONE ", "off", "no", "-"):
            with self.subTest(word=word), mock.patch.dict(os.environ, {head.REST_ENV: word}):
                self.run_main("to", "pan", "30")
                self.assertIsNone(head.rest_file())
                self.assertEqual(head.rest(), {"pan": 0.0, "tilt": 25.0})
                self.assertFalse(head.at_rest())
                head.end_rest()
        self.assertFalse(self.file.exists())

    def test_a_file_that_cannot_be_written_does_not_keep_the_head_from_its_home(self):
        blocked = self.data / "a-file"
        blocked.write_text("in the way", encoding="ascii")
        with mock.patch.dict(os.environ, {head.REST_ENV: str(blocked / "at-rest")}):
            self.assertEqual(head.rest(), {"pan": 0.0, "tilt": 25.0})
            self.assertFalse(head.at_rest())
            head.end_rest()
        self.assertTrue(self.at_home())

    def test_the_tests_themselves_never_say_it(self):
        # tests/__init__.py: on the Pi the real watch reads the real file.
        import tests

        self.assertEqual(tests.os.environ.get(head.REST_ENV), str(self.file))
        with open(tests.__file__, encoding="utf-8") as source:
            self.assertIn('os.environ["ROBOT_HEAD_REST_FILE"] = "none"', source.read())


class AsTheModelIsOfferedThem(unittest.TestCase):
    def tool(self, name):
        return next(tool for tool in tools.ALL_TOOLS if tool.definition["name"] == name)

    def test_both_run_here_and_are_offered_where_there_is_a_head(self):
        for name, run in (("move_head", head.move_head), ("head_position", head.head_position)):
            tool = self.tool(name)
            self.assertIs(tool.run, run)
            self.assertIs(tool.is_available, head.available)
            # On the main thread, where Ctrl-C and STOP end a move at once.
            self.assertFalse(tool.parallel_safe)

    def test_an_instruction_can_block_them_in_the_editor(self):
        for name in ("move_head", "head_position"):
            self.assertIn(name, editor.TOOL_NAMES)
            self.assertNotIn(name, editor.META_TOOL_NAMES)

    def test_the_watchs_look_is_not_offered_them(self):
        for name in ("move_head", "head_position"):
            self.assertIn(name, watch.BLOCKED_TOOLS)

    def test_the_description_and_the_code_agree_on_which_way_is_which(self):
        described = self.tool("move_head").definition["description"]
        self.assertIn("positive to the robot's own right", described)
        self.assertIn("tilt is positive upwards", described)
        self.assertEqual(head._direction("pan", 12.4), "pan 12 (12 degrees right)")
        self.assertEqual(head._direction("pan", -12.6), "pan -13 (13 degrees left)")
        self.assertEqual(head._direction("tilt", 5), "tilt 5 (5 degrees up)")
        self.assertEqual(head._direction("tilt", -5), "tilt -5 (5 degrees down)")
        self.assertEqual(head._direction("tilt", 0.3), "tilt 0 (level)")

    def test_move_head_takes_what_the_code_reads(self):
        schema = self.tool("move_head").definition["input_schema"]
        self.assertEqual(sorted(schema["properties"]), ["pan", "relative", "tilt"])
        self.assertNotIn("required", schema)  # pan, tilt or both
        self.assertEqual(self.tool("head_position").definition["input_schema"]["properties"],
                         {})


if __name__ == "__main__":
    unittest.main()
