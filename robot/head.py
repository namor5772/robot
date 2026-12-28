"""The head: two small servos that turn and tilt the webcam.

The servos are plugged into a PCA9685 board, a chip that makes their pulses
itself. A servo is told where to stand by a pulse of one to two thousandths of
a second, fifty times a second, and the chip goes on sending whatever it was
last told, with no help from the Pi. So nothing here times a pulse: the Pi
only writes a few numbers into the chip over I2C, a bus of two wires, through
the kernel's own /dev/i2c-N. No library is imported for it, and nothing at the
top of this file is Linux-only, so it imports on a PC as well.

What a pulse means for one servo is found by hand, once, with `tune` (below):
where straight ahead is, how far it may turn each way, and how many
microseconds make a degree. That is kept in a file in the data folder. Every
pulse that is written is held inside those limits, because a servo driven
against its stop is held there: it gets hot and takes all the current it can.

Three things use this file. The command line, which is how the servos are
tried and tuned:

    bash ~/robot/scripts/head.sh check             is the board there, and where each servo stands
    bash ~/robot/scripts/head.sh pulse 0 1500      a raw pulse, in microseconds, to channel 0
    bash ~/robot/scripts/head.sh to pan 30         to 30 degrees
    bash ~/robot/scripts/head.sh by tilt -10       ten degrees down from where it is
    bash ~/robot/scripts/head.sh centre            every servo to 0 degrees
    bash ~/robot/scripts/head.sh home              the head to where it waits: pan 0, tilt 25 up
    bash ~/robot/scripts/head.sh sweep pan         slowly to one limit, the other, and the centre
    bash ~/robot/scripts/head.sh release           stop holding: the servos go limp
    bash ~/robot/scripts/head.sh tune pan          find a servo's centre, limits and scale, and save them
    bash ~/robot/scripts/head.sh off               every output off and the chip asleep

A servo is named (pan, tilt) or given as the number of its channel on the
board, 0 to 15. The tools move_head and head_position, which are how the
model looks around. And the tests, which put a stand-in where the bus is.
"""

import argparse
import json
import math
import os
import re
import sys
import tempfile
import time
from dataclasses import dataclass, replace
from pathlib import Path

from robot.datastore import DataDir, atomic_write_text

BUS_ENV = "ROBOT_HEAD_BUS"  # the I2C bus's number, or "none" for no head at all (the tests)
ADDRESS_ENV = "ROBOT_HEAD_ADDRESS"  # the board's address, where its jumpers were bridged
DEFAULT_BUS = 1  # the bus on the header's pins 3 and 5
DEFAULT_ADDRESS = 0x40  # the board as it comes
NO_BUS = ("none", "off", "no", "-")
I2C_SLAVE = 0x0703  # the kernel's request "this file talks to the chip at that address"

# The chip's registers and their bits, from its data sheet (NXP, PCA9685).
MODE1, MODE2 = 0x00, 0x01
LED0_ON_L = 0x06  # four registers a channel: ON low, ON high, OFF low, OFF high
ALL_LED_ON_L = 0xFA  # the same four, loaded into every channel at once
PRE_SCALE = 0xFE
RESTART, AI, SLEEP = 0x80, 0x20, 0x10  # in MODE1; AI: a write runs on into the next register
OUTDRV = 0x04  # in MODE2: the outputs drive high as well as low
FULL_OFF = 0x10  # in OFF high: no pulse at all on this channel
CHANNELS = 16

OSCILLATOR_HZ = 25_000_000  # the chip's own clock, as its data sheet names it
FREQUENCY_HZ = 50  # pulses a second, what an analogue servo expects
PRESCALE = round(OSCILLATOR_HZ / (4096 * FREQUENCY_HZ)) - 1  # 121
# One of the 4096 steps of a pulse's period, in microseconds: 4.88. Nothing
# finer can be asked of the chip. Its clock is only about 25 MHz, so a real
# pulse is some percent off what is written here; tuning a servo by hand takes
# that in, since the figures it saves are the ones this chip was given.
US_PER_COUNT = 1_000_000 * (PRESCALE + 1) / OSCILLATOR_HZ

# No servo is ever sent a pulse outside these, whatever a file says.
HARD_MIN_US, HARD_MAX_US = 500, 2500
MIN_COUNT, MAX_COUNT = round(HARD_MIN_US / US_PER_COUNT), round(HARD_MAX_US / US_PER_COUNT)
# A servo that has not been tuned gets the narrow range every hobby servo takes.
SAFE_MIN_US, SAFE_MAX_US = 1000, 2000
DEFAULT_CENTRE_US = 1500
NOMINAL_US_PER_DEGREE = 10.0  # about what a small servo has, until it is measured
MIN_SCALE, MAX_SCALE = 2.0, 30.0  # microseconds a degree that a real servo can have

STEP_SECONDS = 1 / FREQUENCY_HZ  # a move gives the servo a new place with every pulse
DEFAULT_SPEED = 60.0  # degrees a second, on average over a move
MIN_SPEED, MAX_SPEED = 5.0, 600.0
SETTLE_SECONDS = 0.3  # after the last step, for the servo to arrive
LOCK_WAIT_SECONDS = 30  # how long to wait for another program that is moving the head

PAN, TILT = "pan", "tilt"
DEFAULT_CHANNELS = {PAN: 0, TILT: 1}  # where the two are plugged in, unless a file says otherwise
SIDES = {PAN: ("left", "right"), TILT: ("down", "up")}  # a negative angle, a positive one
CALIBRATION_NAME = "head_calibration.json"  # in the data folder
POSITION_NAME = "head_position.json"  # in the data folder: the last pulse sent to each channel
_NAME = re.compile(r"[a-z][a-z0-9_-]{0,19}")

# The head's home: where it points while it has nobody to look at. The watch
# takes it back there, and `home` on the command line does by hand. The
# owner's word, 2026-12-27: "25 degrees up (NOT straight ahead)"; until then
# it went back to 0 and 0. The angles are counted as everywhere here, pan
# from straight ahead and tilt from level: 0 is still level.
HOME_ENV = "ROBOT_HEAD_HOME"  # "PAN,TILT" in degrees: another home
DEFAULT_HOME = {PAN: 0.0, TILT: 25.0}

# At rest: at its home, and to stay there. A conversation that ends with the
# Pi powering off takes the head home first (the owner's word, 2026-12-29:
# "return to the base position ... and also not keep following me ... before
# the Pi loses power"). The watch's looks go on until the system stops them,
# so the run leaves a file that says the head is at rest, and a program that
# turns the head by what its camera sees leaves it alone while that file is
# new (rest, at_rest, look_towards). The file is in the temp folder, on the Pi
# a disk in memory: it is gone with the power. Where the power-off does not
# come it stops counting after REST_SECONDS, and the head is turned again.
REST_ENV = "ROBOT_HEAD_REST_FILE"  # another file, or "none" for no such file (the tests)
REST_NAME = "robot-head-at-rest"
REST_SECONDS = 120.0  # more than a run takes to wind down and the system to stop

TUNE_MAX_NUDGE = 200  # microseconds in one step of tuning
TUNE_SPEED = 30.0
TUNE_HELP = """\
  +N or -N      a longer or a shorter pulse by N microseconds (+ or - alone: 10)
  N             go to the pulse N, slowly
  centre        it now looks straight ahead: this is 0 degrees
  limit         it must go no further this way (stop a little before it strains)
  angle D       it now stands D degrees from the centre
                (pan: positive is to the robot's right; tilt: positive is up);
                given once on each side of the centre, each side gets its own scale
  hold on|off   after a move, go on holding the servo (on) or let it go (off)
  release       let it go now
  show          what has been marked
  save          write it to the calibration file
  quit          leave; what was not saved is dropped"""


class HeadError(RuntimeError):
    """The head could not do what was asked; the message says why."""


class HeadBusy(HeadError):
    """Another program has the bus."""


def _posix() -> bool:
    return os.name == "posix"


def bus_number():
    """The number of the I2C bus the board is on, or None for no head at all."""
    given = os.environ.get(BUS_ENV, "").strip().lower()
    if not given:
        return DEFAULT_BUS
    if given in NO_BUS or not given.isdigit():
        return None
    return int(given)


def board_address() -> int:
    """The board's address on the bus: 0x40 unless the environment names another."""
    given = os.environ.get(ADDRESS_ENV, "").strip().lower()
    try:
        address = int(given, 0) if given else DEFAULT_ADDRESS
    except ValueError:
        return DEFAULT_ADDRESS
    return address if 0x08 <= address <= 0x77 else DEFAULT_ADDRESS


def device_path(number) -> str:
    return f"/dev/i2c-{number}"


class Bus:
    """The board on the Pi's I2C bus, through /dev/i2c-N.

    One program has it at a time: the file is locked for as long as it is
    open. So two runs cannot move the head against each other, and nothing of
    theirs comes between naming a register and reading it. A register is read
    by naming it in one message and reading in the next; the chip keeps the
    name it was given.
    """

    def __init__(self, number=None, address=None, wait=LOCK_WAIT_SECONDS):
        self.number = bus_number() if number is None else number
        self.address = board_address() if address is None else address
        self.wait = wait
        self.fd = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()

    def open(self) -> None:
        if self.number is None:
            raise HeadError(f"the head is switched off here ({BUS_ENV} names no bus)")
        try:
            import fcntl
        except ImportError:  # Windows
            raise HeadError("the head is on the Pi's own bus, and this machine has none") from None
        path = device_path(self.number)
        try:
            self.fd = os.open(path, os.O_RDWR)
        except FileNotFoundError:
            raise HeadError(f"there is no {path}: I2C is not switched on on this Pi "
                            "('sudo raspi-config nonint do_i2c 0' switches it on)") from None
        except PermissionError:
            raise HeadError(f"{path} may not be opened: the user must be in the group "
                            "i2c") from None
        except OSError as error:
            raise HeadError(f"{path} could not be opened: {error.strerror or error}") from None
        try:
            self._lock(fcntl)
            fcntl.ioctl(self.fd, I2C_SLAVE, self.address)
        except OSError as error:
            self.close()
            raise HeadError(f"{path} could not be taken for the address {self.address:#04x}: "
                            f"{error.strerror or error}") from None
        except BaseException:
            self.close()
            raise

    def _lock(self, fcntl) -> None:
        give_up = time.monotonic() + self.wait
        while True:
            try:
                fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except BlockingIOError:
                if time.monotonic() >= give_up:
                    raise HeadBusy("another program has the head and is still "
                                   "using it") from None
                time.sleep(0.05)

    def close(self) -> None:
        if self.fd is not None:
            try:
                os.close(self.fd)  # which gives the lock up as well
            except OSError:
                pass
            self.fd = None

    def write(self, register: int, values=()) -> None:
        try:
            os.write(self.fd, bytes([register, *values]))
        except OSError as error:
            raise self._silent(error) from None

    def read(self, register: int, count: int = 1) -> bytes:
        try:
            os.write(self.fd, bytes([register]))
            data = os.read(self.fd, count)
        except OSError as error:
            raise self._silent(error) from None
        if len(data) != count:
            raise HeadError(f"the servo board gave {len(data)} bytes where {count} were asked for")
        return data

    def _silent(self, error) -> HeadError:
        return HeadError(
            f"the servo board does not answer at {self.address:#04x} on I2C bus {self.number} "
            f"({error.strerror or error}). Check its four wires (VCC to 3.3 V, GND, SDA, SCL); "
            f"'i2cdetect -y {self.number}' should show {self.address:02x}")


def open_bus(wait=LOCK_WAIT_SECONDS):
    """The bus, to be used in a `with`. The tests put a stand-in here."""
    return Bus(wait=wait)


class Board:
    """The PCA9685, on a bus that is open."""

    def __init__(self, bus):
        self.bus = bus

    def state(self):
        """(MODE1, the prescaler) as the chip has them."""
        return self.bus.read(MODE1)[0], self.bus.read(PRE_SCALE)[0]

    def wake(self) -> bool:
        """Have the chip awake and making fifty pulses a second. True if it
        had to be set up for that, which leaves every output off and every
        count forgotten: after power-up, after `sleep`, or after another
        program has used it otherwise. A chip that is as wanted is not
        touched, so the pulses it is sending go on."""
        mode1, prescale = self.state()
        if not mode1 & SLEEP and mode1 & AI and prescale == PRESCALE:
            return False
        base = (mode1 & ~(RESTART | SLEEP) & 0xFF) | AI
        if not mode1 & SLEEP:
            # Awake at another setting. Its outputs are stopped first, awake,
            # because the chip takes such a change at the end of a pulse's period.
            self.bus.write(MODE1, [base])
            self.bus.write(ALL_LED_ON_L, [0, 0, 0, FULL_OFF])
            time.sleep(0.1)
        self.bus.write(MODE1, [base | SLEEP])
        # At another frequency the counts that are there would be other pulses.
        self.bus.write(ALL_LED_ON_L, [0, 0, 0, FULL_OFF])
        self.bus.write(PRE_SCALE, [PRESCALE])  # taken only while the chip sleeps
        self.bus.write(MODE2, [OUTDRV])
        self.bus.write(MODE1, [base])
        time.sleep(0.005)  # its clock needs half a millisecond to start
        return True

    def pulse(self, channel: int):
        """(the pulse the channel was last given, in microseconds; whether it
        is being sent now). The pulse is None where the chip knows none: since
        power-up, or where what is there is no servo's pulse."""
        on_low, on_high, off_low, off_high = self.bus.read(LED0_ON_L + 4 * channel, 4)
        count = off_low | (off_high & 0x0F) << 8
        if on_low or on_high or not MIN_COUNT <= count <= MAX_COUNT:
            return None, False
        return count * US_PER_COUNT, not off_high & FULL_OFF

    def set_pulse(self, channel: int, us: float) -> float:
        """Send the channel this pulse from now on. Returns the pulse the chip
        really makes, the nearest of its steps."""
        count = round(us / US_PER_COUNT)
        if not MIN_COUNT <= count <= MAX_COUNT:
            raise HeadError(f"a pulse of {us:.0f} us is outside the {HARD_MIN_US} to "
                            f"{HARD_MAX_US} us that a servo is ever sent")
        self.bus.write(LED0_ON_L + 4 * channel, [0, 0, count & 0xFF, count >> 8])
        return count * US_PER_COUNT

    def release(self, channel: int) -> None:
        """Stop the channel's pulses. The servo is then not held: it stays
        where it is by the friction of its gears alone. The chip keeps the
        count, so the next move starts from it."""
        register = LED0_ON_L + 4 * channel + 3
        self.bus.write(register, [self.bus.read(register)[0] | FULL_OFF])

    def sleep(self) -> None:
        """Every output off, every count forgotten and the chip asleep, as it
        is after power-up."""
        base = (self.bus.read(MODE1)[0] & ~RESTART & 0xFF) | AI
        self.bus.write(MODE1, [base])
        self.bus.write(ALL_LED_ON_L, [0, 0, 0, FULL_OFF])
        if not base & SLEEP:
            time.sleep(0.1)  # the outputs stop at the end of a period: let it pass
        self.bus.write(MODE1, [base | SLEEP])

    def read_back(self, channel: int) -> str:
        """Write a count to a channel whose output stays off, read it again
        and put back what was there. Says whether the chip gives back what it
        was given, which is what a smooth move goes by."""
        register = LED0_ON_L + 4 * channel
        before = self.bus.read(register, 4)
        if not before[3] & FULL_OFF:
            return f"The read-back test was left out: channel {channel} is sending pulses."
        probe = bytes([0, 0, 0x33, FULL_OFF | 0x01])  # the count 307, its output off
        try:
            self.bus.write(register, probe)
            after = self.bus.read(register, 4)
        finally:
            self.bus.write(register, before)
        if after == probe:
            return (f"Read-back test on channel {channel}, its output off throughout: what "
                    "was written came back.")
        return (f"READ-BACK FAILED on channel {channel}: {probe.hex(' ')} was written and "
                f"{after.hex(' ')} came back. Moves still stay inside their limits, but they "
                "cannot start gently from where a servo stands: robot/head.py reads the chip "
                "wrongly and needs putting right.")


def ready_board(bus) -> Board:
    board = Board(bus)
    board.wake()
    return board


@dataclass(frozen=True)
class Servo:
    """One servo: where it is plugged in, and what a pulse means for it."""
    name: str
    channel: int
    centre_us: float = DEFAULT_CENTRE_US  # the pulse at 0 degrees
    # Negative where a longer pulse turns it the other way.
    us_per_degree: float = NOMINAL_US_PER_DEGREE
    min_us: float = SAFE_MIN_US  # the shortest and the longest pulse it may be sent
    max_us: float = SAFE_MAX_US
    hold: bool = True  # after a move: go on sending the pulse, or let the servo go
    tuned: bool = False  # found by hand and saved, not assumed
    # A servo need not be as quick on one side of its centre as on the other
    # (the tilt servo of 2026-12-26: 9.4 microseconds a degree above level,
    # 10.8 below). Then this is the figure for the angles below 0, and
    # us_per_degree the one for those above. None: one figure for both.
    us_per_degree_below: float = None

    def scale_for(self, degrees: float) -> float:
        """The microseconds that make a degree on the side an angle is on."""
        if degrees < 0 and self.us_per_degree_below is not None:
            return self.us_per_degree_below
        return self.us_per_degree

    def pulse_for(self, degrees: float) -> float:
        return self.centre_us + degrees * self.scale_for(degrees)

    def degrees_of(self, us: float) -> float:
        # The two figures have one sign, so either tells which side a pulse is on.
        degrees = (us - self.centre_us) / self.us_per_degree
        if degrees < 0 and self.us_per_degree_below is not None:
            return (us - self.centre_us) / self.us_per_degree_below
        return degrees

    def limits(self):
        """The lowest and the highest angle it may stand at, in degrees."""
        low, high = sorted((self.degrees_of(self.min_us), self.degrees_of(self.max_us)))
        return low, high

    def held_in(self, us: float) -> float:
        """The pulse, brought inside the limits."""
        return min(max(us, self.min_us), self.max_us)


def calibration_file() -> Path:
    return DataDir().root / CALIBRATION_NAME


def position_file() -> Path:
    return DataDir().root / POSITION_NAME


def _number(value, low, high):
    """The value as a float where it is a number from low to high, else None."""
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not low <= value <= high):
        return None
    return float(value)


def _pulse(value):
    """The value as a pulse in microseconds where it is one a servo is ever
    sent, else None. What decides is the step of the chip's that it lands on,
    as in `Board.set_pulse`, and not the figure: asked for 500 us the chip
    makes 497.8, and that is what a file then holds. Held to 500 as a figure,
    a servo left at its shortest pulse was forgotten once the power had been
    off, and one whose limit was marked there was dropped from the calibration
    file when it was next read (found on 2026-12-25, a day after the owner had
    taken the pan servo to that end)."""
    us = _number(value, 0, 10 * HARD_MAX_US)
    if us is None or not MIN_COUNT <= round(us / US_PER_COUNT) <= MAX_COUNT:
        return None
    return us


def _servo_from(name, entry):
    """A tuned Servo from one entry of the calibration file, or None where the
    entry cannot be used as it is."""
    if not isinstance(name, str) or not _NAME.fullmatch(name) or not isinstance(entry, dict):
        return None
    channel = entry.get("channel")
    if isinstance(channel, bool) or not isinstance(channel, int) or not 0 <= channel < CHANNELS:
        return None
    centre, low, high = (_pulse(entry.get(key)) for key in ("centre_us", "min_us", "max_us"))
    scale = _number(entry.get("us_per_degree"), -MAX_SCALE, MAX_SCALE)
    if (None in (centre, low, high, scale) or abs(scale) < MIN_SCALE
            or low >= high or not low <= centre <= high):
        return None
    below = entry.get("us_per_degree_below")
    if below is not None:
        # A second figure, for the angles below 0: a number as the first is,
        # and turning the servo the same way.
        below = _number(below, -MAX_SCALE, MAX_SCALE)
        if below is None or abs(below) < MIN_SCALE or (below > 0) != (scale > 0):
            return None
    return Servo(name, channel, centre, scale, low, high, entry.get("hold") is not False, True,
                 below)


def saved_servos() -> dict:
    """The servos the calibration file holds, by name: the entries that make sense."""
    try:
        raw = json.loads(calibration_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    entries = raw.get("servos") if isinstance(raw, dict) else None
    found = {}
    for name, entry in (entries.items() if isinstance(entries, dict) else ()):
        servo = _servo_from(name, entry)
        if servo is not None:
            found[name] = servo
    return found


def save_servo(servo: Servo) -> None:
    """Write one servo's figures into the calibration file. The others in it
    stay as they are, and a file that cannot be read is not written over."""
    path = calibration_file()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raw = {}
    except (OSError, ValueError):
        raw = None
    if not isinstance(raw, dict) or not isinstance(raw.setdefault("servos", {}), dict):
        raise HeadError(f"{path} is there but cannot be read as a calibration file. It was "
                        "left alone: move it away, then save again")
    entry = {
        "channel": servo.channel, "centre_us": round(servo.centre_us, 1),
        "us_per_degree": round(servo.us_per_degree, 3), "min_us": round(servo.min_us, 1),
        "max_us": round(servo.max_us, 1), "hold": servo.hold}
    if servo.us_per_degree_below is not None:
        entry["us_per_degree_below"] = round(servo.us_per_degree_below, 3)
    raw["servos"][servo.name] = entry
    atomic_write_text(path, json.dumps(raw, indent=2) + "\n")


def find_servo(which: str) -> Servo:
    """The servo a command names: by its name in the calibration file, or by
    the number of its channel on the board. One that has not been tuned is
    assumed: the narrow range, and about ten microseconds a degree."""
    saved = saved_servos()
    which = which.strip().lower()
    if which in saved:
        return saved[which]
    if which.isdigit():
        channel = int(which)
        if channel >= CHANNELS:
            raise HeadError(f"the board's channels are 0 to {CHANNELS - 1}")
        for servo in saved.values():
            if servo.channel == channel:
                return servo
        return Servo(f"channel {channel}", channel)
    if which in DEFAULT_CHANNELS:
        return Servo(which, DEFAULT_CHANNELS[which])
    names = sorted(set(saved) | set(DEFAULT_CHANNELS))
    raise HeadError(f"there is no servo called '{which}': name one of {', '.join(names)}, or "
                    f"a channel from 0 to {CHANNELS - 1}")


def remembered() -> dict:
    """The last pulse sent to each channel, as the position file has it:
    {channel: microseconds}. It is what is left to go by once the chip has
    lost its power, and with it what it was sending."""
    try:
        raw = json.loads(position_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    kept = {}
    for key, value in (raw.items() if isinstance(raw, dict) else ()):
        us = _pulse(value)
        if key.isdigit() and int(key) < CHANNELS and us is not None:
            kept[int(key)] = us
    return kept


def remember(pulses: dict) -> None:
    """Add the pulses just sent to the position file. Where it cannot be
    written, all that is lost is the gentle start of the first move after the
    next power-up."""
    if not pulses:
        return
    kept = remembered()
    kept.update(pulses)
    text = json.dumps({str(channel): round(us, 1) for channel, us in sorted(kept.items())})
    try:
        atomic_write_text(position_file(), text + "\n")
    except OSError:
        pass


def where(board: Board, servo: Servo):
    """(pulse, held, sure) for a servo. The pulse is the chip's own where it
    has one. Where it has none, it is the one remembered from before the chip
    lost its power, and `sure` is False: the servo is probably still there. It
    is None where nothing is known at all."""
    us, held = board.pulse(servo.channel)
    if us is not None:
        return us, held, True
    return remembered().get(servo.channel), False, False


def aim(servo: Servo, degrees: float):
    """(the pulse for an angle, brought inside the servo's limits; whether it
    had to be brought in)."""
    wanted = servo.pulse_for(degrees)
    us = servo.held_in(wanted)
    return us, abs(us - wanted) > US_PER_COUNT / 2


def _ease(part: float) -> float:
    """0 to 1, slowly at both ends: the head neither starts nor stops with a jerk."""
    return (1 - math.cos(math.pi * part)) / 2


def move(board: Board, targets: dict, speed: float = DEFAULT_SPEED) -> dict:
    """Take each servo to its pulse, all of them arriving together. Returns
    the pulses the chip was left making, {channel: microseconds}.

    `targets` is {Servo: microseconds}. A servo whose place is known is taken
    there in small steps, one with each pulse. One whose place is not known
    cannot be (the first move after power-up, where nothing was remembered):
    it is sent its target at once and goes there as fast as it can. What was
    sent last is remembered whatever ends the move, Ctrl-C included, and the
    head then stays where it has got to.

    No pulse of a move is outside the servo's limits: not the target, and
    not a step on the way. A servo can stand outside them (tuning and
    `pulse --wide` leave it there, and the chip or the position file then
    say so): its move begins at the limit, and never sends it back out to
    where it was said to be.
    """
    speed = min(max(speed, MIN_SPEED), MAX_SPEED)
    board.wake()
    starts, furthest = {}, 0.0
    for servo, target in targets.items():
        if not servo.min_us <= target <= servo.max_us:
            raise HeadError(f"{target:.0f} us is outside the {servo.min_us:.0f} to "
                            f"{servo.max_us:.0f} us that {servo.name} may be sent")
        start = where(board, servo)[0]
        starts[servo] = None if start is None else servo.held_in(start)
        if start is not None:
            furthest = max(furthest, abs(servo.degrees_of(target)
                                         - servo.degrees_of(starts[servo])))
    # Rounded first: half a second of steps must not come out as 25.000000000000004.
    steps = math.ceil(round(furthest / (speed * STEP_SECONDS), 6))
    sent = {}
    try:
        for step in range(1, steps):
            part = _ease(step / steps)
            for servo, target in targets.items():
                start = starts[servo]
                if start is None and servo.channel in sent:
                    continue  # it was sent straight to its target in the first step
                us = target if start is None else start + (target - start) * part
                sent[servo.channel] = board.set_pulse(servo.channel, servo.held_in(us))
            time.sleep(STEP_SECONDS)
        for servo, target in targets.items():
            sent[servo.channel] = board.set_pulse(servo.channel, target)
        time.sleep(SETTLE_SECONDS)
        for servo in targets:
            if not servo.hold:
                board.release(servo.channel)
    finally:
        remember(sent)
    return sent


# ---- Where the head waits ---------------------------------------------------

def _home_given():
    """(pan, tilt) as ROBOT_HEAD_HOME gives them, or None where it is not set
    or is not two angles."""
    words = os.environ.get(HOME_ENV, "").replace(",", " ").split()
    try:
        angles = tuple(float(word) for word in words)
    except ValueError:
        return None
    if len(angles) != 2 or not all(math.isfinite(angle) and abs(angle) <= 360
                                   for angle in angles):
        return None
    return angles


def home_asked() -> dict:
    """Where the head is to wait while it has nobody to look at: {"pan":
    degrees, "tilt": degrees}. DEFAULT_HOME, unless ROBOT_HEAD_HOME names
    another place."""
    given = _home_given()
    return dict(DEFAULT_HOME) if given is None else dict(zip((PAN, TILT), given))


def home_problem() -> str:
    """What is wrong with ROBOT_HEAD_HOME, in a few words; '' where it is not
    set or can be gone by. One that cannot is left out: the head then waits
    at DEFAULT_HOME."""
    given = " ".join(os.environ.get(HOME_ENV, "").split())
    if not given or _home_given() is not None:
        return ""
    return (f"{HOME_ENV}={given[:30]} is not two angles in degrees, pan and tilt, as in "
            f"{HOME_ENV}=0,25")


def in_words(angles: dict) -> str:
    """Angles of the head as they are said: 'pan 0, tilt 25 up'."""
    said = []
    for name, degrees in angles.items():
        whole = round(degrees)
        said.append(f"{name} {abs(whole)}" + (f" {SIDES[name][whole > 0]}" if whole else ""))
    return ", ".join(said)


def home() -> dict:
    """The head's home as its servos can reach it: {"pan": degrees, "tilt":
    degrees} for those that are tuned, each held inside its limits. Moves
    nothing and needs no bus."""
    asked = home_asked()
    return {name: servo.degrees_of(aim(servo, asked[name])[0])
            for name, servo in _head().items()}


# ---- The command line -------------------------------------------------------

def _signed(degrees: float, places: int = 1) -> str:
    """An angle with its sign, and never "-0.0"."""
    return f"{round(degrees, places) + 0.0:+.{places}f}"


def describe(servo: Servo, us, held: bool, sure: bool = True) -> str:
    """One line on where a servo stands."""
    line = servo.name
    if servo.name != f"channel {servo.channel}":
        line += f" (channel {servo.channel})"
    if us is None:
        line += ": nothing sent since the board was set up, so where it stands is not known"
    elif not sure:
        line += (": nothing sent since the board was set up; the last pulse before that was "
                 f"{us:.0f} us, {_signed(servo.degrees_of(us))} degrees")
    else:
        line += (f": {us:.0f} us, {_signed(servo.degrees_of(us))} degrees, "
                 + ("held" if held else "let go"))
    if servo.tuned:
        low, high = servo.limits()
        return f"{line} [tuned: {_signed(low, 0)} to {_signed(high, 0)} degrees]"
    return (f"{line} [not tuned: {NOMINAL_US_PER_DEGREE:g} us a degree assumed, only "
            f"{SAFE_MIN_US} to {SAFE_MAX_US} us allowed]")


def _named(names) -> list:
    """The servos a command means: those named, else every tuned one, else
    the head's two where they are assumed to be."""
    if names:
        return [find_servo(name) for name in names]
    return list(saved_servos().values()) or [find_servo(PAN), find_servo(TILT)]


def check() -> list:
    """Is the board there, is it set up, and where does each servo stand."""
    servos = _named(())
    spare = max(set(range(CHANNELS)) - {servo.channel for servo in servos})
    with open_bus() as bus:
        board = Board(bus)
        mode1, prescale = board.state()
        lines = [f"The servo board answers at {bus.address:#04x} on I2C bus {bus.number}."]
        if mode1 & SLEEP:
            lines.append(f"It was asleep (MODE1 {mode1:#04x}, prescaler {prescale}), as it is "
                         "after power-up or `off`.")
        fresh = board.wake()
        lines.append(f"It is awake and makes {FREQUENCY_HZ} pulses a second (prescaler "
                     f"{PRESCALE}); a pulse is set in steps of {US_PER_COUNT:.2f} us."
                     + (" It had to be set up for that: every output is off." if fresh else ""))
        lines.append(board.read_back(spare))
        lines += [describe(servo, *where(board, servo)) for servo in servos]
    return lines


def to_pulse(which: str, us: float, wide: bool = False, speed: float = DEFAULT_SPEED) -> list:
    """Send a servo a raw pulse: how one that is not tuned yet is tried."""
    servo = find_servo(which)
    if wide:  # on purpose past the servo's own limits: for finding them
        servo = replace(servo, min_us=HARD_MIN_US, max_us=HARD_MAX_US)
    if not servo.min_us <= us <= servo.max_us:
        hint = ("" if wide else f"; --wide allows {HARD_MIN_US} to {HARD_MAX_US}, for finding "
                "a servo's limits in small steps")
        raise HeadError(f"{us:g} us is outside the {servo.min_us:g} to {servo.max_us:g} us "
                        f"that {servo.name} may be sent{hint}")
    with open_bus() as bus:
        board = ready_board(bus)
        move(board, {servo: us}, speed)
        return [describe(servo, *where(board, servo))]


def turn(which: str, degrees: float, relative: bool = False,
         speed: float = DEFAULT_SPEED) -> list:
    """Take a servo to an angle, or by an angle from where it stands."""
    servo = find_servo(which)
    with open_bus() as bus:
        board = ready_board(bus)
        if relative:
            now = where(board, servo)[0]
            if now is None:
                raise HeadError(f"where {servo.name} stands is not known yet, so nothing can "
                                f"be added to it. Send it somewhere first: pulse {which} "
                                f"{DEFAULT_CENTRE_US}")
            degrees += servo.degrees_of(now)
        us, held_back = aim(servo, degrees)
        move(board, {servo: us}, speed)
        lines = [describe(servo, *where(board, servo))]
    if held_back:
        lines.append(f"{_signed(degrees)} degrees is past its limit: it went as far as it may.")
    return lines


def centre(names=(), speed: float = DEFAULT_SPEED) -> list:
    servos = _named(names)
    with open_bus() as bus:
        board = ready_board(bus)
        move(board, {servo: servo.held_in(servo.centre_us) for servo in servos}, speed)
        return [describe(servo, *where(board, servo)) for servo in servos]


def go_home(speed: float = DEFAULT_SPEED) -> list:
    """The head to its home, asked for by hand: pan and tilt, tuned or as they
    are assumed, each as far as its limits let it."""
    asked = home_asked()
    servos = [servo for servo in _named(()) if servo.name in asked]
    if not servos:
        raise HeadError("the calibration file has no servo called pan or tilt")
    with open_bus() as bus:
        board = ready_board(bus)
        move(board, {servo: aim(servo, asked[servo.name])[0] for servo in servos}, speed)
        lines = [describe(servo, *where(board, servo)) for servo in servos]
    problem = home_problem()
    if problem:
        lines.append(f"note: {problem}. It went to {in_words(asked)}.")
    return lines


def sweep(which: str, times: int = 1, speed: float = DEFAULT_SPEED) -> list:
    """To one limit, to the other and back to the centre, slowly, so that the
    whole range can be watched and listened to."""
    servo = find_servo(which)
    with open_bus() as bus:
        board = ready_board(bus)
        for _ in range(min(max(times, 1), 20)):
            for us in (servo.min_us, servo.max_us):
                move(board, {servo: us}, speed)
        move(board, {servo: servo.held_in(servo.centre_us)}, speed)
        return [describe(servo, *where(board, servo))]


def release(names=()) -> list:
    servos = _named(names)
    with open_bus() as bus:
        board = ready_board(bus)
        for servo in servos:
            board.release(servo.channel)
        return [describe(servo, *where(board, servo)) for servo in servos]


def switch_off() -> list:
    with open_bus() as bus:
        Board(bus).sleep()
    return ["Every output is off and the chip is asleep. The servos are not held."]


def _sides(name: str) -> tuple:
    """What the angles under 0 and those above it are called for a servo, in a
    sentence: (under, above)."""
    if name == PAN:
        return tuple(f"to the {side}" for side in SIDES[PAN])
    return SIDES.get(name, ("under 0", "above 0"))


def tune(which: str, channel=None, ask=input, say=print) -> None:
    """Find a servo's centre, limits and scale by hand, and save them.

    The bus is opened for each step and closed again: it is never held while
    this waits for a line to be typed.
    """
    which = which.strip().lower()
    if not _NAME.fullmatch(which):
        raise HeadError("tune takes a servo's name (pan, tilt), and --channel N for where "
                        "it is plugged in: the name is what its figures are saved under")
    if channel is not None and not 0 <= channel < CHANNELS:
        raise HeadError(f"the board's channels are 0 to {CHANNELS - 1}")
    saved = saved_servos()
    if which in saved:
        servo = saved[which]
    elif which in DEFAULT_CHANNELS or channel is not None:
        servo = Servo(which, DEFAULT_CHANNELS.get(which, 0))
    else:
        raise HeadError(f"'{which}' is a new name: say where it is plugged in, with "
                        "--channel N")
    if channel is not None:
        servo = replace(servo, channel=channel)
    hold = servo.hold
    middle = servo.centre_us if servo.tuned else None
    low = servo.min_us if servo.tuned else None
    high = servo.max_us if servo.tuned else None
    # The microseconds that make a degree: one figure, or one for each side of
    # the centre once an angle has been marked on both. `above` and `under`
    # are those marks; a side that has none takes the other side's.
    above = servo.us_per_degree if servo.tuned else None
    under = servo.us_per_degree_below if servo.tuned else None
    # A saved servo with one figure has it for both sides: the next angle that
    # is marked, on whichever side, takes its place.
    one_for_both = servo.tuned and under is None
    under_words, above_words = _sides(servo.name)
    # While tuning, the whole range any servo is sent, and always held.
    wide = replace(servo, min_us=HARD_MIN_US, max_us=HARD_MAX_US, hold=True)
    with open_bus() as bus:
        us = where(ready_board(bus), wide)[0]
    say(f"Tuning {servo.name} on channel {servo.channel}. 'help' lists what can be typed.")
    if us is None:
        us = float(DEFAULT_CENTRE_US)
        say(f"Where it stands is not known: the first step takes it to about {us:.0f} us at "
            "once, as fast as it goes. Keep clear of it.")

    def marked() -> list:
        def said(value, unit="us"):
            return "not marked" if value is None else f"{value:.0f} {unit}"
        if above is None and under is None:
            scale = "not marked (angle D)"
        elif above is None or under is None:
            scale = f"{(under if above is None else above):+.2f} us a degree"
        else:
            scale = f"{above:+.2f} us a degree {above_words}, {under:+.2f} {under_words}"
        lines = [f"  centre: {said(middle)}", f"  limit of the shorter pulses: {said(low)}",
                 f"  limit of the longer pulses: {said(high)}", f"  scale: {scale}",
                 f"  after a move: {'held' if hold else 'let go'}"]
        return lines

    while True:
        try:
            typed = ask(f"{servo.name} at {us:.0f} us> ")
        except (EOFError, KeyboardInterrupt):
            say("")
            return
        words = typed.strip().lower().split()
        if not words:
            continue
        word, rest = words[0], words[1:]
        try:
            if word in ("quit", "q", "exit"):
                return
            if word in ("help", "?"):
                say(TUNE_HELP)
            elif word[0] in "+-" and (len(word) == 1 or word[1:].replace(".", "", 1).isdigit()):
                step = float(word[1:] or 10) * (1 if word[0] == "+" else -1)
                if abs(step) > TUNE_MAX_NUDGE:
                    say(f"At most {TUNE_MAX_NUDGE} us in one step.")
                    continue
                with open_bus() as bus:
                    us = ready_board(bus).set_pulse(wide.channel, us + step)
                remember({wide.channel: us})
            elif word.replace(".", "", 1).isdigit():
                with open_bus() as bus:
                    us = move(ready_board(bus), {wide: float(word)}, TUNE_SPEED)[wide.channel]
            elif word in ("centre", "center"):
                middle = us
                say(f"The centre, 0 degrees, is {us:.0f} us.")
            elif word == "limit":
                if middle is None:
                    say("Mark the centre first: which limit this is is told from it.")
                elif us == middle:
                    say("This is the centre itself.")
                elif us < middle:
                    low = us
                    say(f"The shorter pulses end at {us:.0f} us.")
                else:
                    high = us
                    say(f"The longer pulses end at {us:.0f} us.")
            elif word == "angle":
                try:
                    degrees = float(rest[0])
                except (IndexError, ValueError):
                    degrees = 0.0  # no angle was given
                if middle is None:
                    say("Mark the centre first: the angle is counted from it.")
                elif not degrees or abs(us - middle) < 50:
                    say("Give the angle at which it now stands, well away from the centre "
                        "(angle 90, angle -45).")
                elif not MIN_SCALE <= abs((us - middle) / degrees) <= MAX_SCALE:
                    say(f"That would be {(us - middle) / degrees:+.1f} us a degree, which no "
                        "servo has: check the angle and the centre.")
                else:
                    figure = (us - middle) / degrees
                    if one_for_both:
                        above = under = None
                        one_for_both = False
                    if degrees > 0:
                        above, other, words = figure, under, (above_words, under_words)
                    else:
                        under, other, words = figure, above, (under_words, above_words)
                    if other is None:
                        say(f"{figure:+.2f} us make a degree.")
                    else:
                        say(f"{figure:+.2f} us make a degree {words[0]}; {words[1]} it stays "
                            f"{other:+.2f}.")
            elif word == "hold" and rest and rest[0] in ("on", "off"):
                hold = rest[0] == "on"
                say("After a move it is " + ("held." if hold else "let go."))
            elif word == "release":
                with open_bus() as bus:
                    ready_board(bus).release(wide.channel)
                say("Let go.")
            elif word == "show":
                say("\n".join(marked()))
            elif word == "save":
                scale = under if above is None else above
                both = above is not None and under is not None
                missing = [name for name, value in (
                    ("centre", middle), ("limit (shorter pulses)", low),
                    ("limit (longer pulses)", high), ("angle", scale)) if value is None]
                if missing:
                    say("Not saved. Still to be marked: " + ", ".join(missing) + ".")
                elif not low <= middle <= high:
                    say("Not saved: the centre is outside the two limits. Mark them again.")
                elif both and (above > 0) != (under > 0):
                    say("Not saved: the two angles have the servo turn opposite ways. Mark one "
                        "of them again.")
                else:
                    second = under if both and round(under, 3) != round(above, 3) else None
                    tuned = Servo(servo.name, servo.channel, middle, scale, low, high, hold, True,
                                  second)
                    save_servo(tuned)
                    lowest, highest = tuned.limits()
                    say(f"Saved in {calibration_file()}: {tuned.name} on channel "
                        f"{tuned.channel} turns from {lowest:+.0f} to {highest:+.0f} degrees.")
            else:
                say("That is none of the commands: 'help' lists them.")
        except (HeadError, ValueError) as error:
            say(f"Not done: {error}")


# ---- The tools --------------------------------------------------------------

def available() -> bool:
    """Whether the head can be used here: the Pi's bus is there, a servo of
    the head has been tuned and saved, and the board answers. Asked once, as a
    run starts, and it never raises."""
    try:
        number = bus_number()
        return (_posix() and number is not None and os.path.exists(device_path(number))
                and any(name in saved_servos() for name in (PAN, TILT)) and _answers())
    except Exception:
        return False


def _answers() -> bool:
    """Whether the board is there, asked without waiting for the bus: where
    another program has it, the board is there."""
    try:
        with open_bus(wait=0) as bus:
            bus.read(MODE1)
    except HeadBusy:
        return True
    except HeadError:
        return False
    return True


def _head() -> dict:
    """The head's tuned servos by name: pan, tilt or both."""
    saved = saved_servos()
    parts = {name: saved[name] for name in (PAN, TILT) if name in saved}
    if not parts:
        raise HeadError("the head has not been set up: the calibration file has no servo "
                        "called pan or tilt")
    return parts


def _direction(name: str, degrees: float) -> str:
    whole = round(degrees)
    if whole == 0:
        return f"{name} 0 ({'straight ahead' if name == PAN else 'level'})"
    return f"{name} {whole} ({abs(whole)} degrees {SIDES[name][whole > 0]})"


def _points(board: Board, parts: dict) -> str:
    """Where the head points, in a sentence: each of its servos as far as it
    is known."""
    said = []
    for name, servo in parts.items():
        us, _, sure = where(board, servo)
        if us is None:
            said.append(f"{name} not known (nothing has been sent to it yet)")
        elif sure:
            said.append(_direction(name, servo.degrees_of(us)))
        else:
            said.append(_direction(name, servo.degrees_of(us))[:-1] + "; where it was last "
                        "sent, before the servo board was off: it may have been moved since)")
    return f"The head points: {', '.join(said)}."


def _reach(parts: dict) -> str:
    """How far the head can go, in whole degrees. Each can be asked for: an
    angle that is short of a limit by less than aim() lets pass counts as it."""
    spans = []
    for name, servo in parts.items():
        low, high = servo.limits()
        # Half a step of the chip, in degrees, on the side each limit is on.
        below, above = (US_PER_COUNT / 2 / abs(servo.scale_for(angle)) for angle in (low, high))
        spans.append(f"{name} {math.ceil(low - below)} to {math.floor(high + above)}")
    return f"Limits: {', '.join(spans)}."


def _degrees_wanted(tool_input: dict, name: str):
    value = tool_input.get(name)
    if value is None:
        return None
    if _number(value, -360, 360) is None:
        raise ValueError(f"'{name}' must be a number of degrees")
    return float(value)


def move_head(tool_input: dict) -> str:
    """The move_head tool: turn the head to the angles given, or by them."""
    wanted = {name: _degrees_wanted(tool_input, name) for name in (PAN, TILT)}
    relative = tool_input.get("relative", False)
    if not isinstance(relative, bool):
        raise ValueError("'relative' must be true or false")
    if all(degrees is None for degrees in wanted.values()):
        raise ValueError("give 'pan', 'tilt' or both, in degrees")
    parts = _head()
    for name, degrees in wanted.items():
        if degrees is not None and name not in parts:
            raise HeadError(f"the head has no {name} servo set up, only {' and '.join(parts)}")
    notes, targets = [], {}
    with open_bus() as bus:
        board = ready_board(bus)
        for name, degrees in wanted.items():
            if degrees is None:
                continue
            servo = parts[name]
            if relative:
                now = where(board, servo)[0]
                if now is None:
                    raise HeadError("where the head points is not known yet, so nothing can "
                                    "be added to it: give the angles without 'relative' "
                                    "first (pan 0 and tilt 0 are straight ahead)")
                degrees += servo.degrees_of(now)
            targets[servo], held_back = aim(servo, degrees)
            if held_back:
                notes.append(f"{name} {round(degrees)} is past its limit, so it went as far "
                             "as it can.")
        move(board, targets)
        now = _points(board, parts)
    return " ".join(["The head has moved.", now, *notes, _reach(parts)])


def head_position(tool_input: dict = None) -> str:
    """The head_position tool: where the head points, and how far it can go."""
    parts = _head()
    with open_bus() as bus:
        now = _points(ready_board(bus), parts)
    return (f"{now} {_reach(parts)} Positive pan is to the robot's own right, positive tilt "
            "is up.")


# ---- For a program that turns the head by what its camera sees --------------

def aim_at(pan: float, tilt: float, right: float, up: float) -> tuple:
    """Where the head must point to look straight at what its camera now sees
    `right` degrees to the right of the middle of its picture and `up`
    degrees above it: (pan, tilt) in degrees, from the (pan, tilt) it has
    now. For a camera on a pan axis that stands upright with the tilt axis
    across it: looking up or down, a turn of pan moves the middle of the
    picture sideways by less than itself, and what is off to one side stands
    a little lower or higher than it looks."""
    across, above = math.tan(math.radians(right)), math.tan(math.radians(up))
    lean = math.radians(tilt)
    ahead = math.cos(lean) - above * math.sin(lean)
    height = above * math.cos(lean) + math.sin(lean)
    return (pan + math.degrees(math.atan2(across, ahead)),
            math.degrees(math.atan2(height, math.hypot(across, ahead))))


def pointing(wait: float = LOCK_WAIT_SECONDS) -> dict:
    """Where the head points, as far as that is known: {"pan": degrees,
    "tilt": degrees} for its tuned servos, and None for one that nothing has
    been sent to. After the board was off it is where the servo was last
    sent. Moves nothing."""
    parts = _head()
    with open_bus(wait) as bus:
        board = ready_board(bus)
        found = {}
        for name, servo in parts.items():
            us = where(board, servo)[0]
            found[name] = None if us is None else servo.degrees_of(us)
    return found


def look_towards(right: float, up: float, speed: float = DEFAULT_SPEED,
                 wait: float = LOCK_WAIT_SECONDS) -> dict:
    """Turn the head so that what its camera sees `right` degrees to the right
    of the middle of its picture and `up` degrees above it comes to the middle
    (aim_at), as far as the servos' limits let it. A servo that nothing has
    been sent to yet is taken to stand at 0. Returns where the head was sent,
    as pointing() gives it. A move like any other: through move(), every
    pulse inside the limits.

    A head that is at rest is not turned, and nothing is returned for it."""
    parts = _head()
    with open_bus(wait) as bus:
        if at_rest():
            # Asked with the bus in hand, not before: a rest() that was waiting
            # for this program's last move has written its file by now, and
            # one that comes after this cannot be followed by a turn.
            return {}
        board = ready_board(bus)
        now = {}
        for name in (PAN, TILT):
            us = where(board, parts[name])[0] if name in parts else None
            now[name] = 0.0 if us is None else parts[name].degrees_of(us)
        wanted = dict(zip((PAN, TILT), aim_at(now[PAN], now[TILT], right, up)))
        targets = {servo: aim(servo, wanted[name])[0] for name, servo in parts.items()}
        move(board, targets, speed)
        return {servo.name: servo.degrees_of(us) for servo, us in targets.items()}


def look_home(speed: float = DEFAULT_SPEED, wait: float = LOCK_WAIT_SECONDS) -> dict:
    """The head back to its home (home_asked): each of its tuned servos whose
    place is known, as far as its limits let it. Returns where those were
    sent, as pointing() gives it: nothing for a head of which nothing is
    known."""
    parts, asked = _head(), home_asked()
    with open_bus(wait) as bus:
        board = ready_board(bus)
        targets = {servo: aim(servo, asked[name])[0] for name, servo in parts.items()
                   if where(board, servo)[0] is not None}
        if targets:
            move(board, targets, speed)
        return {servo.name: servo.degrees_of(us) for servo, us in targets.items()}


# ---- At rest: at its home until the Pi is off --------------------------------

def rest_file():
    """The file that says the head is at rest, or None where there is none."""
    given = os.environ.get(REST_ENV, "").strip()
    if given.lower() in NO_BUS:
        return None
    return Path(given) if given else Path(tempfile.gettempdir()) / REST_NAME


def at_rest(now=None) -> bool:
    """Whether the head is at rest: taken home before a power-off, and to be
    left there. A file older than REST_SECONDS (or from a time that is yet to
    come: the Pi's clock was set meanwhile) says so no longer."""
    path = rest_file()
    if path is None:
        return False
    try:
        written = path.stat().st_mtime
    except OSError:
        return False
    return abs((time.time() if now is None else now) - written) < REST_SECONDS


def _say_rest() -> bool:
    """Write the file, or write it anew. False where that cannot be done: the
    head is taken home all the same, and a look may then turn it again."""
    path = rest_file()
    if path is None:
        return False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="ascii")
        os.utime(path)  # a file left from before counts from now
    except OSError:
        return False
    return True


def end_rest() -> None:
    """The head is at rest no longer: it may be turned again at once."""
    path = rest_file()
    if path is None:
        return
    try:
        path.unlink()
    except OSError:
        pass


def rest(speed: float = DEFAULT_SPEED, wait: float = LOCK_WAIT_SECONDS) -> dict:
    """The head to its home, there to stay: for a run that is about to power
    the Pi off. The file is written first, so that no look turns the head
    once this move is made (look_towards asks with the bus in hand, and this
    waits for the bus like every move). Returns where the head was sent, as
    look_home does. Asked again while the head is at rest, it writes the file
    anew and brings back a head that was turned meanwhile."""
    _say_rest()
    return look_home(speed, wait)


def _load_env() -> None:
    """The checkout's .env, the file robot.main reads, where the two settings
    of the head may be. The command line works without it, and without the
    package that reads it."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="head.sh",
        description="Try and tune the head's servos on the PCA9685 board. A servo is "
                    "named (pan, tilt) or given as its channel on the board (0 to 15).")
    speed = argparse.ArgumentParser(add_help=False)
    speed.add_argument("--speed", type=float, default=DEFAULT_SPEED,
                       help=f"degrees a second (default {DEFAULT_SPEED:g})")
    actions = parser.add_subparsers(dest="action")
    actions.add_parser("check", help="is the board there, and where does each servo stand")
    one = actions.add_parser("pulse", parents=[speed], help="send a raw pulse in microseconds")
    one.add_argument("servo")
    one.add_argument("us", type=float)
    one.add_argument("--wide", action="store_true",
                     help=f"allow {HARD_MIN_US} to {HARD_MAX_US} us, past the servo's limits")
    for name, text in (("to", "go to an angle in degrees"),
                       ("by", "go by so many degrees from where it stands")):
        one = actions.add_parser(name, parents=[speed], help=text)
        one.add_argument("servo")
        one.add_argument("degrees", type=float)
    one = actions.add_parser("centre", aliases=["center"], parents=[speed],
                             help="to 0 degrees: the servos named, or all of them")
    one.add_argument("servos", nargs="*")
    actions.add_parser("home", parents=[speed],
                       help="the head to where it waits when it has nobody to look at: "
                            f"{in_words(DEFAULT_HOME)}, or what {HOME_ENV} says")
    one = actions.add_parser("sweep", parents=[speed],
                             help="to one limit, the other, and the centre")
    one.add_argument("servo")
    one.add_argument("--times", type=int, default=1)
    one = actions.add_parser("release", help="stop holding: the servos named, or all of them")
    one.add_argument("servos", nargs="*")
    one = actions.add_parser("tune", help="find a servo's centre, limits and scale, and save")
    one.add_argument("servo")
    one.add_argument("--channel", type=int, help="where it is plugged in (pan 0, tilt 1)")
    actions.add_parser("off", help="every output off and the chip asleep")
    args = parser.parse_args(argv)
    _load_env()
    try:
        if args.action == "pulse":
            lines = to_pulse(args.servo, args.us, args.wide, args.speed)
        elif args.action in ("to", "by"):
            lines = turn(args.servo, args.degrees, args.action == "by", args.speed)
        elif args.action in ("centre", "center"):
            lines = centre(args.servos, args.speed)
        elif args.action == "home":
            lines = go_home(args.speed)
        elif args.action == "sweep":
            lines = sweep(args.servo, args.times, args.speed)
        elif args.action == "release":
            lines = release(args.servos)
        elif args.action == "tune":
            tune(args.servo, args.channel)
            lines = []
        elif args.action == "off":
            lines = switch_off()
        else:
            lines = check()
    except HeadError as error:
        print(f"Not done: {error}.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped. The servos stay where they have got to.", file=sys.stderr)
        return 130
    if lines:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
