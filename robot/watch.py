"""Watching: a look through the camera every twenty seconds (once a minute with
the API), and a sentence through the speakers when what is seen changes.

A timer on the Pi runs `python -m robot.watch tick` every twenty seconds
(deploy.sh sets the timer up, `on` and `off` here start and stop it; `look`
is one look now, by hand). YOLOE looks at every one of these ticks; the
API's paid looks keep to the first of each minute, and the other ticks do
nothing. One look is:

1. a photo, taken here and kept as one file that the next look replaces;
2. the answer PERSON or NOBODY, from one of two detectors, which
   ROBOT_WATCH_DETECTOR chooses for every look (in ~/robot/.env, which each
   look reads): "api", the default, is a short run of the instruction
   "Watch", which looks at the photo with view_image (a paid call); "yoloe"
   is YOLOE on the Pi itself (robot/yoloe.py: no API call, no network);
3. when that answer differs from the last one, the sentence that goes with
   it, in the robot's voice: a sound file made once and played from then on.

So the detector only looks. The photo before it and the speaking after it
are done here, which keeps a look of the model's at two calls and makes sure
that the robot does not say the same sentence at every look. Everything
after the answer is the same whichever detector gave it.

When somebody has come into view the watch starts a conversation with them
in place of its sentence (the conversation begins with a greeting of its
own): a saved instruction, run in a headless interface that listens, in a
unit of its own beside the look's (in_own_unit): it outlasts the look. It
ends that conversation when nobody has been seen for a minute (three with
the API's looks, END_CHAT_AFTER), and nobody heard either: a person whom
the conversation has heard speak within that time is there, whatever the
camera saw. It ends it by telling it that nobody is there (end_chat,
GONE_SIGNAL): the conversation is then remembered at once and closes by
itself, where a program that is closed is remembered at the next start. One
that is only finishing (its goodbye, its remembering), ended by the person
or so by the watch, is left to finish (FINISH_GRACE). One at a time: it starts none while a run of that instruction is
under way, its own or one that somebody else started (robot/single.py), and
none beside any other conversation that listens (listening_now). A spoken
"bye", "shut down" or "power off" in it powers the Pi off, as in any
conversation.
The photos of the looks that missed somebody while a conversation ran are
kept beside the photo (KEPT_FOLDER), so that a miss can be looked at
afterwards.

A look is made whatever else is running. Only the sentence waits: while the
microphone or the speakers are in use it is held back, so that a robot that
listens does not hear the watch, and it is said at the first look after that.

Where the robot has a head whose servos are tuned, YOLOE's looks turn it
(`follow`): a person's face, as judged from the box around them, is brought
to the middle of the photo (ROBOT_WATCH_AIM=middle: the middle of them), and
when nobody has been seen for as long as ends a conversation it goes back to
its home: straight ahead and 25 degrees up, unless ROBOT_HEAD_HOME names
another place (robot/head.py). After a start of the Pi the first look that
sees nobody takes it there at once (PLACED_NOTE): the power-off left it limp.
ROBOT_WATCH_FOLLOW=no leaves the head alone.
So does a spoken word that powers the Pi off: the conversation takes the head
home first, and the looks that are still made until the power is gone leave
it there (head.at_rest).
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import wave
from datetime import datetime
from pathlib import Path

from robot import head, instructions, single, system_prompts, turns
from robot.datastore import DataDir, atomic_write_text

REPO = Path(__file__).resolve().parent.parent

INSTRUCTION = "Watch"  # the instruction a look runs, and its system prompt
PROMPT = "Watch"
MODEL = "claude-haiku-5-5"

PERSON, NOBODY = "person", "nobody"
SENTENCES = {PERSON: "Let us have a chat", NOBODY: "I see nobody so I'll stop listening"}

# The instruction and its prompt as `on` first makes them. Afterwards they are
# the owner's: they are never written again while they exist.
PROMPT_TEXT = """\
You are the eyes of a small robot. Once a minute you are shown one photo of what is in front of the robot, and your only job is to say whether a person is in it.

Look at the photo with the view_image tool, once. Then reply with exactly one word and nothing else:

PERSON if a person, or any part of one, can be seen in the photo.
NOBODY if no person can be seen. A picture that is dark or empty is NOBODY.

A person in a picture on a wall or on a screen does not count. Do not describe the photo, do not say who a person is, and do not ask anything.
"""
TASK_TEXT = "Look at the photo named below and answer PERSON or NOBODY."
NOTES = ("Run once a minute by the watch (watch.sh on / off / status). It looks at one "
         "photo and answers PERSON or NOBODY; the watch takes the photo and does the "
         "speaking.")
# Everything a run could be offered except view_image.
BLOCKED_TOOLS = ["conversation_cost", "edit_image", "get_current_datetime", "get_skill",
                 "head_position", "microphone_listen", "move_head",
                 "run_shell_command", "speak", "user_prompt", "voice_settings", "web_fetch",
                 "web_search"]

FLAG_NAME = "watch_on"  # in the data folder: the switch
STATE_NAME = "watch_state.json"  # in the data folder: what was seen and said last
TIMER = "robot-watch.timer"

DEVICE = "/dev/video0"
SIZE_ENV = "ROBOT_WATCH_SIZE"  # WIDTHxHEIGHT, one of the sizes the camera has
DEFAULT_SIZE = (640, 360)  # the owner's choice: half the cost of 1280 x 720
WORK_ENV = "ROBOT_WATCH_DIR"  # where the photo and the look's small files go
PHOTO_TIMEOUT = 20
RUN_TIMEOUT = 75
KEEP_CHATS = 60  # the saved chats of the newest looks; older ones are removed

# What looks at the photo: the model through the API, or YOLOE on the Pi.
DETECTOR_ENV = "ROBOT_WATCH_DETECTOR"
API, YOLOE = "api", "yoloe"
YOLOE_TIMEOUT = 60  # YOLOE takes about 2 s of a look on the Pi 4 (size s)

# The conversation the watch starts with whoever comes into view.
CHAT_ENV = "ROBOT_WATCH_CHAT"  # another instruction's name; set but empty: none
CHAT_INSTRUCTION = "JustChat"
CHAT_SESSION = "watch"  # what its interface's name begins with: watch-HHMMSS
# The names of the watch's interfaces. Each start has a name of its own, the
# time in it, so no interface somebody opened by hand can have taken it. The
# bare "watch" is what a conversation was named until 2026-12-08.
_CHAT_SESSION = re.compile(r"^" + CHAT_SESSION + r"(-\d{6})?$")
SOCKET_ENV = "ROBOT_SOCKET"  # the tmux of the interfaces, as ui.sh has it
# The conversation is started in a unit of its own: a scope of the user's own
# systemd, named for its interface (robot-chat-watch-HHMMSS.scope). It has to
# outlast the look that starts it, and the look is one run of a oneshot
# service: whatever such a run leaves running, systemd takes for its leftovers
# and says so in the journal at every later look, a line for each program, for
# as long as the conversation lasts. In a unit of its own the conversation is
# nobody's leftover, and the look's service ends with nothing in it.
OWN_UNIT_ENV = "ROBOT_WATCH_OWN_UNIT"  # no, off, 0 or false: started as the look's own child
UNIT_PREFIX = "robot-chat-"
UNIT_STOP_SECONDS = 20  # what a stop of the unit gives its programs before it kills them
LINGER_DIR = "/var/lib/systemd/linger"  # a file per user whose systemd outlasts their logins
# The first line the launcher gives out when it ran in such a unit. Without it
# the unit could not be made, and nothing of the launcher has run.
IN_UNIT = "robot-watch: in a unit of its own"
# The timer's ticks (deploy.sh): every twenty seconds since 2026-12-11, the
# owner's choice (every ten from 2026-12-10, once YOLOE made a look cost
# nothing). The API's looks keep to the first tick of each minute: each of
# them is a paid call.
TICK = 20
# Seconds of nobody in view, then the watch ends its conversation: a minute
# with YOLOE's looks (the owner's word, 2026-12-10; the fourth look in a row
# without the person, at twenty seconds a look), three with the API's once a
# minute. A look's moment wanders by a second or two,
# so one that falls just short of the mark still counts (END_SLACK).
END_CHAT_AFTER = {API: 180, YOLOE: 60}
END_SLACK = 3
# How long a conversation that is only finishing is left to it once nobody is
# there: its goodbye, its remembering, and a shortening of its memory, which
# alone takes a minute and a half at the budgets of 2027-01-01. Until that
# day one that was still finishing when the minute was up was ended like any
# other, and a call under way was stopped, and paid for, for nothing. One that
# has not finished after this long is taken for stuck, and ended: it holds the
# place of the one conversation that listens. The owner's word, 2027-01-01.
FINISH_GRACE = 300
# The photos of the looks that saw nobody while a conversation of the
# watch's was running, in a folder beside the photo (memory on the Pi: gone
# when it is switched off), the newest KEEP_MISSES of them. The owner's word,
# 2026-12-16, after a conversation was ended while they sat talking to it.
KEPT_FOLDER = "missed"
KEEP_MISSES = 30

# The head follows whoever YOLOE's looks see (the owner's word, 2026-12-25:
# "the webcam follows the person around"). YOLOE's answer says where in the
# photo the best person is; the head's servos bring the middle of that box
# to the middle of the picture. No model is asked: the look is YOLOE's, the
# rest is arithmetic and robot/head.py.
FOLLOW_ENV = "ROBOT_WATCH_FOLLOW"  # no, off, 0 or false: the looks leave the head alone
# Degrees the webcam sees from left to right: what Logitech's "58 degrees"
# across the diagonal comes to for a 16:9 picture, and what the camera's own
# frames bore out on 2026-12-26 (51, give or take one; see "The head" in the
# notes). It was 55.4 for a day, from a first count that things near the
# camera had made too wide. For a photo as wide as the camera sees: its 16:9
# sizes.
VIEW_ACROSS = 51.6
FOLLOW_DEAD = 3.0  # degrees: a person nearer the middle than this is in the middle
FOLLOW_SPEED = 30.0  # degrees a second: half of what a move of the head usually has
FOLLOW_WAIT = 2.0  # seconds to wait for a head that another program is moving
# What a look's line says where the head was taken home before a power-off and
# is to stay there (head.rest): a look turns it to nobody then.
AT_REST = "; the head stays: it is at rest before a power-off"
_WHERE = re.compile(r"\bat (\d+),(\d+) to (\d+),(\d+) of (\d+)x(\d+)")
# What of the person comes to the middle of the photo: their face (the owner's
# word later that day: "Try Aiming at the face"), or with ROBOT_WATCH_AIM=middle
# the middle of their box, as it was first built.
AIM_ENV = "ROBOT_WATCH_AIM"
FACE, MIDDLE = "face", "middle"
# No model here finds a face: YOLOE gives the box around the whole person, and
# where the face is in it is judged. A head is about half as high as the
# shoulders are wide, so the middle of the face lies about a quarter of the
# box's width under its top: that holds for somebody sitting behind a desk
# and for somebody standing, whose boxes differ in height and not in that.
# Arms held out widen the box: then never lower than a fifth of its height.
FACE_BELOW_TOP = (0.25, 0.20)  # of the box's width, and at most of its height
# A box that begins this near the photo's top is cut off there: the head is at
# the edge or above it, and the edge itself is what to look at.
TOP_EDGE = 2
# While somebody is in the photo the looks come quicker, so that the head
# follows in shorter steps (the owner's word the same day: "Try shorter gaps
# between looks"). The timer still ticks every twenty seconds and an empty
# room is looked at as often as before. But a tick whose look sees a person,
# where there is a head to turn, goes on looking in the same process, the
# looks spread evenly over its twenty seconds: three in all, one about every
# seven seconds, unless ROBOT_WATCH_QUICK says 1 (as before) or 2.
QUICK_ENV = "ROBOT_WATCH_QUICK"
DEFAULT_QUICK = 3
# A look takes about four seconds, and about five and a half with a turn of
# the head. One that could not end before the next tick is not begun: systemd
# skips a tick that finds the last one still running, and the gap would then
# be forty seconds, not seven.
LOOK_ROOM = 5.5
QUICK_MARGIN = 0.5
QUICK_GRACE = 20  # seconds after a person was last seen for which the looks stay quick
SEEN_NOTE = "person_seen.txt"  # beside the photo: when a look last saw a person
# After a start of the Pi no look has set the head yet. With the power off its
# servos were limp, and where they stand is only what was remembered. So the
# first look that sees nobody, before anybody has been seen, takes the head to
# its home at once, and the first time it is taken home after a start it is
# sent there whatever is remembered of it (the owner's word, 2026-12-29: the
# base position "always ..., even after reboot/restart"). This note beside the
# photo says that a look has set the head since the Pi started. It holds the
# name of that start (boot_id); on the Pi the folder is memory as well, and
# gone with the power.
PLACED_NOTE = "head_placed.txt"
# In a look's line, where "back to" would be: the look that set it at once.
AFTER_START = "to its home after the start:"

_CHAT_NAME = re.compile(
    r"^" + re.escape(INSTRUCTION) + r"_\d{4}-\d\d-\d\d_\d{6}(_\d+)?\.(json|txt)$")


class LookFailed(Exception):
    """A look that could not be finished. Its text says why."""


# ---- the files ----


def work_dir() -> Path:
    """The folder of the photo. The temp folder is memory on the Pi, so a
    photo every twenty seconds wears nothing out and is gone when the Pi is
    switched off."""
    given = os.environ.get(WORK_ENV, "").strip()
    return Path(given) if given else Path(tempfile.gettempdir()) / "robot-watch"


def is_on(datadir) -> bool:
    return (datadir.root / FLAG_NAME).exists()


BOOT_ID = "/proc/sys/kernel/random/boot_id"  # another one at every start of the Pi


def boot_id() -> str:
    """What names this start of the machine, '' where there is no such file."""
    try:
        return Path(BOOT_ID).read_text(encoding="ascii").strip()
    except (OSError, ValueError):
        return ""


def read_state(datadir) -> dict:
    """What was seen and said last, {} when nothing was, or when it was
    before the Pi was last started: the file is on the card and outlasts a
    restart, but whoever sits there after one has not been greeted and has
    no conversation, so the first look has to speak."""
    try:
        state = json.loads((datadir.root / STATE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(state, dict) or state.get("boot", "") != boot_id():
        return {}
    return state


def write_state(datadir, seen: str, now=None) -> None:
    stamp = (now or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    atomic_write_text(datadir.root / STATE_NAME,
                      json.dumps({"seen": seen, "since": stamp, "boot": boot_id()}, indent=1))


def forget_state(datadir) -> None:
    try:
        (datadir.root / STATE_NAME).unlink()
    except OSError:
        pass


# ---- the instruction and its prompt ----


def instruction_entry(skill_names=()) -> dict:
    """The instruction as it is first made. Every skill there is gets named as
    disabled: an entry that names none would be given all that are enabled,
    and their text would be sent with every look."""
    return {
        "text": TASK_TEXT,
        "notes": NOTES,
        "provider": instructions.PROVIDER,
        "model": MODEL,
        "thinking_mode": "off",
        "fast_mode": False,
        "meta": False,
        "conversational": False,
        "blocked_tools": list(BLOCKED_TOOLS),
        "skill_modes": {name: "disabled" for name in skill_names},
        "system_prompt": PROMPT,
    }


def setup(datadir) -> list:
    """Make the instruction and its prompt where they are missing. Returns a
    line for each thing made; what is there already is left as it is."""
    made = []
    if not system_prompts.find(datadir.prompts_dir, PROMPT):
        system_prompts.write(datadir.prompts_dir, PROMPT, PROMPT_TEXT)
        made.append(f"Made the system prompt '{PROMPT}'.")
    library = instructions.load_instructions(datadir)
    if INSTRUCTION not in library:
        from robot.skills import SkillStore

        store = SkillStore(datadir.skills_dir)
        try:
            store.load()
        except OSError:
            pass
        library[INSTRUCTION] = instruction_entry(sorted(store.skills))
        instructions.save_instructions(datadir, library)
        made.append(f"Made the instruction '{INSTRUCTION}' ({MODEL}).")
    return made


# ---- one look ----


def photo_size() -> tuple:
    given = re.fullmatch(r"(\d{2,4})x(\d{2,4})", os.environ.get(SIZE_ENV, "").strip())
    return (int(given.group(1)), int(given.group(2))) if given else DEFAULT_SIZE


def take_photo(path: Path) -> None:
    """One frame from the webcam into `path`. An MJPG frame is a JPEG file as
    it comes; the frames skipped first give the camera a second for its
    exposure."""
    width, height = photo_size()
    try:
        path.unlink()  # a photo left from the last look must not pass for this one
    except OSError:
        pass
    command = ["v4l2-ctl", "-d", DEVICE,
               f"--set-fmt-video=width={width},height={height},pixelformat=MJPG",
               "--stream-mmap", "--stream-skip=30", "--stream-count=1", f"--stream-to={path}"]
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=PHOTO_TIMEOUT)
    except FileNotFoundError:
        raise LookFailed("no photo: v4l2-ctl is not installed") from None
    except subprocess.TimeoutExpired:
        raise LookFailed("no photo: the camera did not answer in time") from None
    if not path.is_file() or path.stat().st_size == 0:
        said = " ".join(done.stderr.decode("utf-8", "replace").split())[-200:]
        raise LookFailed("no photo: the camera did not deliver a picture"
                         + (f" ({said})" if said else ""))


def ask_the_model(photo: Path, work: Path) -> str:
    """Run the instruction on the photo and return what it answered."""
    extra, result = work / "extra.txt", work / "result.json"
    extra.write_text(f"The photo: {photo}\n", encoding="utf-8")
    try:
        result.unlink()
    except OSError:
        pass
    command = [sys.executable, "-m", "robot.main", "-l", INSTRUCTION, "--headless",
               "--no-activity", "--result-file", str(result), "--extra-file", str(extra)]
    try:
        done = subprocess.run(command, cwd=str(REPO), stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise LookFailed(f"the run did not end within {RUN_TIMEOUT} s and was stopped") from None
    try:
        outcome = json.loads(result.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        outcome = {}
    if outcome.get("status") != "completed":
        why = outcome.get("error") or ""
        if not why:
            said = (done.stderr + done.stdout).decode("utf-8", "replace").strip().splitlines()
            why = said[-1] if said else f"exit code {done.returncode}"
        raise LookFailed(f"the run failed: {' '.join(str(why).split())[:300]}")
    return str(outcome.get("final_text") or "")


def detector() -> str:
    """What looks at the photo, as ROBOT_WATCH_DETECTOR says: API (the
    default) or YOLOE. Anything else raises LookFailed: a look must not turn
    to the detector that costs money without a word."""
    given = os.environ.get(DETECTOR_ENV, "").strip().lower()
    if given in ("", API):
        return API
    if given == YOLOE:
        return YOLOE
    raise LookFailed(f"{DETECTOR_ENV} is '{given}', which is neither {API} nor {YOLOE}")


def due(now: datetime) -> bool:
    """Whether the timer's tick at `now` is a look: every tick with YOLOE,
    the first of each minute with the API. A detector that is no detector
    fails once a minute, not at every tick."""
    try:
        return detector() == YOLOE or now.second < TICK
    except LookFailed:
        return now.second < TICK


def end_after() -> int:
    """Seconds of nobody in view before the watch ends its conversation."""
    try:
        return END_CHAT_AFTER[detector()]
    except LookFailed:
        return END_CHAT_AFTER[API]


def asker():
    """The function that asks the detector chosen for this look. With YOLOE
    chosen but not installed, LookFailed says what is missing before any photo
    is taken."""
    if detector() == API:
        return ask_the_model
    from robot import yoloe

    trouble = yoloe.problem()
    if trouble:
        raise LookFailed(f"YOLOE cannot look: {trouble}")
    return ask_yoloe


def ask_yoloe(photo: Path, work: Path) -> str:
    """Have YOLOE look at the photo, on the Pi itself, and return its line
    ("PERSON (YOLOE 0.87)"): robot/yoloe.py in a process of its own, as the
    model's run is, so that one which hangs can be stopped. `work` is not
    needed: it is there so that the two detectors are asked alike."""
    command = [sys.executable, "-m", "robot.yoloe", str(photo)]
    try:
        done = subprocess.run(command, cwd=str(REPO), stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=YOLOE_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise LookFailed(f"YOLOE did not answer within {YOLOE_TIMEOUT} s and was stopped") from None
    said = done.stdout.decode("utf-8", "replace").strip().splitlines()
    if done.returncode != 0 or not said:
        why = done.stderr.decode("utf-8", "replace").strip().splitlines()
        reason = why[-1] if why else f"exit code {done.returncode}"
        raise LookFailed(f"YOLOE failed: {' '.join(reason.split())[:300]}")
    return said[-1]


def _aside(answer: str) -> str:
    """What an answer says beside its word, in brackets, for the look's line:
    YOLOE's score ("PERSON (YOLOE 0.87)"). The model's answer is one word."""
    found = re.search(r"\([^()\n]{1,60}\)", answer)
    return f" {found.group(0)}" if found else ""


def verdict(answer: str):
    """PERSON or NOBODY out of the model's answer, or None when it says
    neither or both."""
    words = set(re.findall(r"[A-Za-z]+", answer.upper()))
    person, nobody = "PERSON" in words, "NOBODY" in words
    if person == nobody:
        return None
    return PERSON if person else NOBODY


SOUND_PROGRAMS = {"arecord": "the microphone", "aplay": "the speakers"}


def _programs(proc="/proc") -> set:
    """The names of the programs that are running; empty where the list of
    processes cannot be read (not Linux)."""
    try:
        numbers = [name for name in os.listdir(proc) if name.isdigit()]
    except OSError:
        return set()
    found = set()
    for number in numbers:
        try:
            with open(os.path.join(proc, number, "comm"), encoding="ascii",
                      errors="replace") as source:
                found.add(source.read().strip())
        except OSError:
            continue  # the process ended meanwhile
    return found


def sound_in_use(proc="/proc") -> str:
    """What of the sound is in use right now: 'the microphone' while a
    recorder runs (a robot that listens, or one that records), 'the speakers'
    while a player does, '' when neither. Read from the list of processes;
    where there is none to read (not Linux) the answer is ''."""
    found = _programs(proc)
    for program, what in SOUND_PROGRAMS.items():
        if program in found:
            return what
    return ""


# ---- the camera's turn ----

# On a USB controller of these kinds a photo taken while the webcam's own
# microphone records can end the recording, and in the end takes the webcam
# off the bus (measured on the Pi 3 A+, 2026-12-17; the Pi 4's controller,
# xhci_hcd, does both at once). There the look asks for the camera first
# (robot.turns) and the listening ear closes the microphone for the photo.
#
# The cause, on dwc_otg, is the part its fast interrupt takes in high-speed
# streams, which a webcam's picture and sound are: bit 2 of the driver's
# fiq_fsm_mask. With `dwc_otg.fiq_fsm_mask=0x3` on the Pi's boot line that
# part is off, the webcam does both at once (measured the same day), and no
# turns are taken.
TURNS_ENV = "ROBOT_WATCH_TURNS"  # yes or no; not set: by the camera's controller
TURN_DRIVERS = ("dwc_otg", "dwc2")
FIQ_MASK = "/sys/module/dwc_otg/parameters/fiq_fsm_mask"
FIQ_STREAMS = 4  # bit 2: high-speed streams go through the fast interrupt
TURN_SETTLE = 0.3  # an ear that was just opening its microphone has it by then
TURN_WAIT = 4.0    # how long the look waits for the microphone to be closed
TURN_POLL = 0.1
SKIPPED = "no look: the microphone was in use and was not given up for the photo"


def camera_controller(device=DEVICE, sys_root="/sys", *, realpath=os.path.realpath,
                      readlink=os.readlink) -> str:
    """The driver of the USB controller the camera is on ('dwc_otg',
    'xhci_hcd', ...), read from /sys; '' when it cannot be told."""
    path = realpath(os.path.join(sys_root, "class", "video4linux",
                                 os.path.basename(device), "device"))
    while True:
        parent = os.path.dirname(path)
        if parent == path:
            return ""
        if re.fullmatch(r"usb\d+", os.path.basename(path)):  # the root hub
            try:
                return os.path.basename(readlink(os.path.join(parent, "driver")))
            except OSError:
                return ""
        path = parent


def fiq_streams(path=FIQ_MASK) -> bool:
    """Whether dwc_otg's fast interrupt takes part in high-speed streams:
    bit 2 of its fiq_fsm_mask, as the driver itself reports it. True when
    that cannot be read: the driver's own choice has the bit set."""
    try:
        with open(path, encoding="ascii") as source:
            return bool(int(source.read().strip(), 0) & FIQ_STREAMS)
    except (OSError, ValueError):
        return True


def turns_needed() -> bool:
    """Whether the camera and the microphone must take turns here."""
    given = os.environ.get(TURNS_ENV, "").strip().lower()
    if given in ("yes", "on", "1", "true"):
        return True
    if given in ("no", "off", "0", "false"):
        return False
    try:
        driver = camera_controller()
    except OSError:
        return False
    if driver == "dwc_otg":
        return fiq_streams()
    return driver in TURN_DRIVERS


def recording(proc="/proc") -> bool:
    """Whether a recorder is running: the microphone is open."""
    return "arecord" in _programs(proc)


def camera_turn(*, needed=turns_needed, busy=recording, sleep=time.sleep,
                clock=time.monotonic) -> bool:
    """Get the camera for a photo. True when the photo may be taken; False
    when a recorder went on running (somebody is speaking, or something
    records that knows nothing of turns): no photo then, which would end that
    recording. Whoever calls this calls turns.done() afterwards, either way."""
    if turns.wanted_file() is None or not needed() or not turns.ask():
        return True
    sleep(TURN_SETTLE)
    deadline = clock() + TURN_WAIT
    while busy():
        if clock() >= deadline:
            turns.done()
            return False
        sleep(TURN_POLL)
    return True


# ---- the head follows ----


def following() -> bool:
    """Whether the looks may turn the head: yes, unless ROBOT_WATCH_FOLLOW
    says no."""
    return os.environ.get(FOLLOW_ENV, "").strip().lower() not in ("no", "off", "0", "false")


def aim_point() -> str:
    """What of a person the head turns to: FACE, or MIDDLE where
    ROBOT_WATCH_AIM says so."""
    return MIDDLE if os.environ.get(AIM_ENV, "").strip().lower() == MIDDLE else FACE


def person_at(answer: str, point=None):
    """Where the person of an answer is, seen from the middle of the photo:
    (degrees to the right, degrees up) of the point the head is to turn to
    (aim_point: their face as judged from their box, or the box's middle).
    None for an answer that does not say where: YOLOE's does ("PERSON (YOLOE
    0.87) at 212,40 to 420,360 of 640x360"), the model's is one word."""
    found = _WHERE.search(answer)
    if not found:
        return None
    x1, y1, x2, y2, width, height = (int(number) for number in found.groups())
    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
        return None
    across = (x1 + x2) / 2
    if (point or aim_point()) == MIDDLE:
        down = (y1 + y2) / 2
    elif y1 <= TOP_EDGE:
        down = 0.0
    else:
        of_width, of_height = FACE_BELOW_TOP
        down = y1 + min(of_width * (x2 - x1), of_height * (y2 - y1))
    focal = width / 2 / math.tan(math.radians(VIEW_ACROSS / 2))
    return (math.degrees(math.atan((across - width / 2) / focal)),
            math.degrees(math.atan((height / 2 - down) / focal)))


def follow(answer: str, seen: str, gone_for: float, *, turn=None) -> str:
    """Turn the head by what a look of YOLOE's saw, and say so for the look's
    line ('' where nothing was done). A person whose face (or middle: see
    aim_point) is away from the middle of the photo has it brought to the
    middle. When nobody has been seen for as long as
    ends a conversation, the head goes back to its home (head.home: where
    the owner wants it to wait, 25 degrees up), so that whoever comes next
    is seen wherever they come from. Never stops a look.

    A servo is loud right beside the webcam's microphone. So a robot that is
    listening is asked for the microphone first, as for a photo where that
    is needed (robot.turns): it closes it for the move, and keeps it while
    somebody is speaking, in which case the head stays where it is until the
    next look.

    A head that is at rest is left where it is: a conversation that was
    ended with a spoken word that powers the Pi off has taken it home, and
    the Pi is about to go off (head.rest).

    After a start of the Pi no look has set the head yet (_placed): it is
    where the power-off left it, limp, and may have been turned by hand. The
    first look that then sees nobody, before anybody has been seen, takes it
    home at once, without the minute. And the first time it is taken home
    after a start it is sent there even where it is remembered to stand
    there already: only a pulse puts a limp servo where it belongs."""
    try:
        if not following() or detector() != YOLOE:
            return ""
        work = work_dir()
        owed = not _placed(work)  # no look has set the head since the Pi started
        wanted = person_at(answer) if seen == PERSON else None
        # At once after a start, while nobody has been seen yet: there is
        # nobody whom a look could have missed. Otherwise after the minute.
        start = owed and seen == NOBODY and not (work / SEEN_NOTE).exists()
        home = seen == NOBODY and (start or gone_for >= end_after() - END_SLACK)
        if wanted is None and not home:
            return ""
        if wanted is not None and math.hypot(*wanted) < FOLLOW_DEAD:
            return ""
        if not head.available():
            return ""
        if head.at_rest():
            return AT_REST
        if home:
            there = head.home()
            now = head.pointing(wait=FOLLOW_WAIT)
            near = all(angle is None or abs(angle - there.get(name, angle)) < FOLLOW_DEAD
                       for name, angle in now.items())
            known = any(angle is not None for angle in now.values())
            # At home already, as far as its place is known: left alone, unless
            # this start still owes it the pulse that puts it there.
            if near and not (owed and known):
                return ""
        try:
            if not (turn or camera_turn)(needed=lambda: True):
                return "; the head stays: the microphone is in use"
            if home:
                went = head.look_home(speed=FOLLOW_SPEED, wait=FOLLOW_WAIT)
            else:
                went = head.look_towards(*wanted, speed=FOLLOW_SPEED, wait=FOLLOW_WAIT)
        finally:
            turns.done()
    except Exception as error:  # a head that cannot be turned must not cost a look
        return f"; the head was not turned: {' '.join(str(error).split())[:120]}"
    places = ", ".join(f"{name} {round(angle) + 0:+d}" for name, angle in went.items())
    if not places:
        # Nothing was sent: nothing of the head is known, or it came to rest
        # between the question above and the move (head.look_towards).
        return AT_REST if _at_rest() else ""
    if owed:
        _note_placed(work)
    if start:
        return f"; the head {AFTER_START} {places}"
    return f"; the head {'back to' if home else 'turned to'} {places}"


def _at_rest() -> bool:
    try:
        return head.at_rest()
    except Exception:
        return False


def _placed(work: Path) -> bool:
    """Whether a look has set the head since the Pi started: turned it to
    somebody, or taken it home. A note from another start says nothing."""
    try:
        return (work / PLACED_NOTE).read_text(encoding="ascii").strip() == boot_id()
    except (OSError, ValueError):
        return False


def _note_placed(work: Path) -> None:
    """Write down that a look has set the head in this start of the Pi. Never
    stops a look: where it cannot be written, the next homing sends the head
    home once more."""
    try:
        work.mkdir(parents=True, exist_ok=True)
        (work / PLACED_NOTE).write_text(boot_id(), encoding="ascii")
    except OSError:
        pass


def quick_looks() -> int:
    """How many looks each twenty seconds have while somebody is in view:
    DEFAULT_QUICK, unless ROBOT_WATCH_QUICK says 1, 2 or 3."""
    try:
        given = int(os.environ.get(QUICK_ENV, "").strip())
    except ValueError:
        return DEFAULT_QUICK
    return given if 1 <= given <= 3 else DEFAULT_QUICK


def _note_person(work: Path, now: datetime) -> None:
    """Write down when a look saw a person. Never stops a look."""
    try:
        (work / SEEN_NOTE).write_text(now.strftime("%Y-%m-%d %H:%M:%S"), encoding="ascii")
    except OSError:
        pass


def _seen_lately(work: Path, now: datetime) -> bool:
    """Whether a look saw a person within QUICK_GRACE seconds before `now`."""
    try:
        seen = datetime.strptime((work / SEEN_NOTE).read_text(encoding="ascii").strip(),
                                 "%Y-%m-%d %H:%M:%S")
    except (OSError, ValueError):
        return False
    return 0 <= (now - seen).total_seconds() <= QUICK_GRACE


def _quick_wanted() -> bool:
    """Whether a tick's look is followed by quicker ones at all: only where
    they are of use and cost nothing, which is with YOLOE (a look of the
    API's is a paid call) and a head that follows."""
    try:
        return (quick_looks() > 1 and detector() == YOLOE and following()
                and head.available())
    except Exception:
        return False


def tick_looks(datadir, *, one=None, clock=time.time, sleep=time.sleep):
    """The looks of one tick of the timer: (worked, line) of each, as it is
    made. The first is the tick's own. While somebody is in view (seen
    within QUICK_GRACE seconds) and the head can follow them, more follow in
    this same process, spread evenly over the twenty seconds up to the next
    tick. A look that could not end before that tick is not begun, and a
    look that failed ends them."""
    started = clock()
    worked, line = (one or look)(datadir, tick=True)
    yield worked, line
    if not worked or not line or not _quick_wanted():
        return
    begun = started // TICK * TICK
    end = begun + TICK - QUICK_MARGIN
    count = quick_looks()
    work = work_dir()
    for number in range(1, count):
        now = clock()
        at = max(now, begun + number * TICK / count)  # at once, where its moment has passed
        if at + LOOK_ROOM > end or not _seen_lately(work, datetime.fromtimestamp(at)):
            return
        if at > now:
            sleep(at - now)
        worked, line = (one or look)(datadir)
        yield worked, line
        if not worked:
            return


def prune_chats(datadir, keep=KEEP_CHATS) -> int:
    """Remove the saved chats of all but the newest looks. A look a minute
    would otherwise leave thousands of files a day; their cost lines stay in
    the cost log. Returns how many files went."""
    try:
        names = [name for name in os.listdir(datadir.chats_dir) if _CHAT_NAME.match(name)]
    except OSError:
        return 0
    stems = sorted({name.rsplit(".", 1)[0] for name in names})
    old = set(stems[:-keep]) if keep else set(stems)
    gone = 0
    for name in names:
        if name.rsplit(".", 1)[0] in old:
            try:
                (datadir.chats_dir / name).unlink()
                gone += 1
            except OSError:
                pass
    return gone


# ---- the conversation with whoever came into view ----


def chat_instruction() -> str:
    """The instruction the watch starts a conversation with, '' for none."""
    given = os.environ.get(CHAT_ENV)
    return CHAT_INSTRUCTION if given is None else given.strip()


def _socket() -> str:
    return os.environ.get(SOCKET_ENV, "").strip() or "robot-ui"


def chat_running() -> bool:
    """Whether a conversation the watch started is running. An interface
    which a person opened by hand is not one, whatever its name."""
    return bool(chat_programs())


def show_chat() -> list:
    """Put the watch's conversation on this terminal: the interface of the
    program that runs it, whose name is read from its command line. Returns
    what to say when there is nothing to show."""
    sessions = chat_sessions()
    if not sessions:
        return ["No conversation is running. The watch starts one when somebody comes "
                "into view."]
    newest = sessions[max(sessions)]
    os.execvp("tmux", ["tmux", "-L", _socket(), "attach-session", "-t", f"=robot-ui-{newest}"])
    return []  # not reached: the terminal is tmux's from here on


def _system_lang() -> str:
    """The system's locale. A timer's service has none, and the lines of the
    interface's windows need UTF-8 when somebody joins it."""
    try:
        for line in Path("/etc/default/locale").read_text(encoding="utf-8").splitlines():
            if line.startswith("LANG="):
                return line[5:].strip().strip('"') or "C.UTF-8"
    except OSError:
        pass
    return "C.UTF-8"


def _user():
    """(the user's number, their name), or None where there is no such thing."""
    try:
        import pwd

        number = os.getuid()
        return number, pwd.getpwuid(number).pw_name
    except (ImportError, AttributeError, KeyError):
        return None


def unit_runtime(environment, *, which=shutil.which, user=_user) -> tuple:
    """Where the user's own systemd is reached, for a conversation that is
    started in a unit of its own: (its runtime folder, ''), or ('', why
    there is no such unit here). The reason is '' where none is to be
    expected: the setting says no, or there is no systemd at all.

    Only where that systemd outlasts the user's logins (lingering). One that
    ends with their last login would take the conversation with it."""
    if environment.get(OWN_UNIT_ENV, "").strip().lower() in ("no", "off", "0", "false"):
        return "", ""
    who = user()
    if which("systemd-run") is None or who is None:
        return "", ""
    number, name = who
    runtime = environment.get("XDG_RUNTIME_DIR", "").strip() or f"/run/user/{number}"
    if not os.path.isdir(runtime):
        return "", f"the user's own systemd is not running: no {runtime}"
    if not os.path.exists(os.path.join(LINGER_DIR, name)):
        return "", f"the user's own systemd ends with their last login: {name} does not linger"
    return runtime, ""


def in_own_unit(command: list, session: str, runtime: str, environment: dict) -> tuple:
    """`command` as it is run in a unit of its own: (the whole command, the
    environment for it). The unit is a scope: the command stays this
    program's child, with its output and its exit code, and only where
    systemd keeps it and what it starts is another place. It ends when the
    last of them has, and `systemctl --user stop` ends them all."""
    own = dict(environment)
    steps = f'echo "{IN_UNIT}"; '
    if not own.get("XDG_RUNTIME_DIR", "").strip():
        # systemd-run finds the user's systemd by it. The conversation's own
        # programs get the environment they always had.
        own["XDG_RUNTIME_DIR"] = runtime
        steps += "unset XDG_RUNTIME_DIR; "
    return (["systemd-run", "--user", "--scope", "--quiet", "--collect",
             f"--unit={UNIT_PREFIX}{session}",
             f"--description=Robot: the conversation the watch started ({session})",
             "-p", f"TimeoutStopSec={UNIT_STOP_SECONDS}",
             "--", "/bin/sh", "-c", steps + 'exec "$@"', "sh", *command], own)


def _launch(command: list, session: str, environment: dict) -> tuple:
    """Run the conversation's launcher and wait for it: (how it ended, why it
    was not run in a unit of its own, '' where it was or none was to be
    expected). Raises what subprocess.run raises.

    Where the unit cannot be made the launcher is run as this program's own
    child, which is how it was until 2026-12-29: a conversation in the look's
    unit is better than none. Only where nothing of the launcher has run: a
    launcher that ran in its unit and refused, or hung, is not run again."""
    def run(words, variables):
        return subprocess.run(words, cwd=str(REPO), stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=60, env=variables)

    runtime, why = unit_runtime(environment)
    if runtime:
        words, variables = in_own_unit(command, session, runtime, environment)
        mark = (IN_UNIT + "\n").encode("ascii")
        try:
            done = run(words, variables)
        except OSError as error:
            why = f"systemd-run could not be run: {error}"
        else:
            if done.stdout.startswith(mark):
                return subprocess.CompletedProcess(
                    done.args, done.returncode, done.stdout[len(mark):], done.stderr), ""
            said = done.stderr.decode("utf-8", "replace").strip().splitlines()
            why = said[0] if said else f"systemd-run ended with code {done.returncode}"
    return run(command, environment), " ".join(why.split())[:160]


def start_chat(name: str, now=None) -> str:
    """Start the conversation: a headless interface of its own that listens.
    A spoken "bye", "shut down" or "power off" in it powers the Pi off, as in
    any conversation that listens (the owner's word; at first this one was
    started with --no-power-off). Returns what to say of it in the look's
    line. The interface's name has the time in it: ui.sh refuses a name
    that is in use, and this one nobody has used before.

    It is started in a unit of its own (in_own_unit), so that it is not what
    the look's service has left running; where that cannot be, as the look's
    own child, and the line says why."""
    session = f"{CHAT_SESSION}-{now or datetime.now():%H%M%S}"
    command = ["bash", str(REPO / "scripts" / "ui.sh"), "-l", name, "--headless",
               "--session", session, "--hands-free"]
    environment = dict(os.environ)
    environment.setdefault("LANG", _system_lang())
    try:
        done, why = _launch(command, session, environment)
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"no chat: {' '.join(str(error).split())[:200]}"
    if done.returncode != 0:
        said = (done.stdout + done.stderr).decode("utf-8", "replace").strip().splitlines()
        return f"no chat: {' '.join((said[0] if said else 'ui.sh failed').split())[:200]}"
    return f"started the chat '{name}'" + (f", without a unit of its own ({why})" if why else "")


def chat_programs(proc="/proc") -> list:
    """The process numbers of the interfaces the watch's conversation runs
    in (one, as a rule)."""
    return sorted(chat_sessions(proc))


def chat_sessions(proc="/proc") -> dict:
    """The watch's conversations that are running: process number -> the
    name of its interface. One is a robot.tui started with --headless AND
    a --session name of the watch's. Without the first it is an interface
    somebody opened by hand: not a conversation of the watch's, and not
    the watch's to end."""
    try:
        numbers = [name for name in os.listdir(proc) if name.isdigit()]
    except OSError:
        return {}
    found = {}
    for number in numbers:
        try:
            with open(os.path.join(proc, number, "cmdline"), "rb") as source:
                words = source.read().decode("utf-8", "replace").split("\0")
        except OSError:
            continue
        # The program itself ("-m robot.tui"), not the script that started it,
        # whose command line names the same words.
        if "robot.tui" in words and words[words.index("robot.tui") - 1] == "-m" \
                and "--session" in words and "--headless" in words:
            session = "".join(words[words.index("--session") + 1:][:1])
            if _CHAT_SESSION.match(session):
                found[int(number)] = session
    return found


def chat_ending(proc="/proc", runs_dir=None) -> bool:
    """Whether the watch's conversations that are running are all ending
    already: the person ended them (an end word, or the empty reply), and
    they only say their goodbye or are being remembered. Each one's run says
    so in its in-progress record (agent.Agent.ending). A record that cannot
    be read, or does not say so, is a conversation that still listens."""
    numbers = chat_programs(proc)
    if not numbers:
        return False
    from robot import costs

    folder = runs_dir or DataDir().runs_dir
    for number in numbers:
        try:
            record = json.loads(costs.progress_path(folder, number).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if not (isinstance(record, dict) and record.get("ending")):
            return False
    return True


def chat_heard(proc="/proc", runs_dir=None):
    """When the watch's running conversations last heard the person speak a
    message, as their in-progress records say (agent.Agent.heard_at), or
    None when none of them has heard anything yet. The latest of them, if
    there is more than one."""
    numbers = chat_programs(proc)
    if not numbers:
        return None
    from robot import costs

    folder = runs_dir or DataDir().runs_dir
    latest = None
    for number in numbers:
        try:
            record = json.loads(costs.progress_path(folder, number).read_text(encoding="utf-8"))
            heard = datetime.strptime(str(record.get("heard") or ""), "%Y-%m-%d %H:%M:%S")
        except (OSError, ValueError, AttributeError):
            continue
        if latest is None or heard > latest:
            latest = heard
    return latest


_RUN_RECORD = re.compile(r"agent_run_(\d+)\.json")


def listening_elsewhere(runs_dir=None, proc="/proc", *, alive=None) -> dict:
    """A conversation that listens and is not the watch's own: {"instruction":
    its name, "pid": its program} of the first one found, {} where there is
    none. Beside one the watch starts no conversation (the owner's word,
    2026-12-27: "make the watch hold back beside any listening conversation
    too"): the microphone is one, and so is the person.

    A run says that it listens in its in-progress record (agent.Agent: a
    conversation with Hands-free on), from its first moment to its end, the
    goodbye and the remembering included. So it counts in the seconds in
    which its microphone is closed as well, while it works on a reply: that
    is when a look used to find the sound free and start a conversation
    beside it. A record whose program is gone, or that was written before
    this start of the Pi, is nobody's."""
    from robot import costs

    folder = Path(runs_dir or DataDir().runs_dir)
    alive = alive or costs.process_is_robot
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return {}
    own = set(chat_programs(proc))
    boot = costs.current_boot_id()
    for name in names:
        found = _RUN_RECORD.fullmatch(name)
        if not found or int(found.group(1)) in own:
            continue
        pid = int(found.group(1))
        try:
            record = json.loads((folder / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(record, dict) or record.get("listening") is not True:
            continue
        if boot and record.get("boot_id") and record.get("boot_id") != boot:
            continue
        try:
            if not alive(pid):
                continue
        except Exception:
            continue  # it cannot be told: not held against anybody
        return {"instruction": " ".join(str(record.get("instruction") or "").split()),
                "pid": pid}
    return {}


def listening_now(datadir) -> dict:
    """A conversation that listens and is not the watch's own, as
    listening_elsewhere gives it. Asked two ways: of the lock that the one
    conversation that listens holds from its start (robot.single: a second
    one is refused, since later on 2026-12-27), and of the records, for a
    conversation that holds no lock (one begun before that was deployed, or
    where a lock could not be had)."""
    who = single.listener(datadir)
    if who and who.get("pid") not in chat_programs():
        return {"instruction": who.get("instruction", ""), "pid": who.get("pid")}
    return listening_elsewhere(datadir.runs_dir)


def _listener(other: dict) -> str:
    """A listening conversation in a few words, for a look's line and the
    status: "'Zero state chat' is listening (process 1234)"."""
    name = f"'{other['instruction']}'" if other.get("instruction") else "a conversation"
    which = f" (process {other['pid']})" if other.get("pid") is not None else ""
    return f"{name} is listening{which}"


def keep_miss(work: Path, picture: Path, now: datetime, aside: str) -> None:
    """Keep the photo of a look that saw nobody while a conversation ran, and
    remove the oldest beyond KEEP_MISSES. Named by its time and the score
    ('2026-12-16_114504_YOLOE-0.01.jpg'). Never stops a look."""
    folder = work / KEPT_FOLDER
    score = re.sub(r"[^A-Za-z0-9.]+", "-", aside).strip("-")
    name = f"{now:%Y-%m-%d_%H%M%S}" + (f"_{score}" if score else "") + ".jpg"
    try:
        folder.mkdir(mode=0o700, exist_ok=True)
        shutil.copyfile(picture, folder / name)
        kept = sorted(path for path in folder.glob("*.jpg"))
        for old in kept[:-KEEP_MISSES]:
            old.unlink()
    except OSError:
        pass


# The signal that tells a conversation that nobody is there any more
# (robot.console.Interrupts.gone). None where there is no such signal.
GONE_SIGNAL = getattr(signal, "SIGUSR1", None)


def catches(number: int, signum: int, proc="/proc") -> bool:
    """Whether that program has a handler of its own for the signal, as the
    kernel says (SigCgt in its status: one bit a signal). A program without
    one would be ended on the spot by SIGUSR1, with nothing wound down: an
    interface that was started before the code that takes it was deployed."""
    try:
        text = (Path(proc) / str(number) / "status").read_text(encoding="ascii",
                                                               errors="replace")
        for line in text.splitlines():
            if line.startswith("SigCgt:"):
                return bool(int(line.split()[1], 16) >> (int(signum) - 1) & 1)
    except (OSError, ValueError, IndexError):
        pass
    return False


def end_chat(gently=False) -> bool:
    """End the watch's conversation. True when there was one to end.

    Plainly, the way STOP and Quit would: SIGTERM has the run wound down
    (its cost logged, its chat saved) and the interface closes, and the
    conversation is remembered at the next start with that memory, since a
    program that is being closed sends nothing more.

    Gently, since 2027-01-01, at the owner's word: the signal that says
    nobody is there. The conversation ends, is remembered then and there,
    with a shortening of its memory when one is due, and its interface
    closes by itself when the run is over: nobody waits for any of it. Only
    to a program that takes that signal; another gets SIGTERM, as before."""
    ended = False
    for number in chat_programs():
        chosen = signal.SIGTERM
        if gently and GONE_SIGNAL is not None and catches(number, GONE_SIGNAL):
            chosen = GONE_SIGNAL
        try:
            os.kill(number, chosen)
            ended = True
        except OSError:
            pass
    return ended


def _nobody_for(work: Path, seen: str, now: datetime) -> float:
    """For how many seconds the looks have seen nobody, 0 when the last one
    saw a person. Kept in a small file beside the photo."""
    note = work / "nobody_since.txt"
    if seen != NOBODY:
        try:
            note.unlink()
        except OSError:
            pass
        return 0.0
    try:
        since = datetime.strptime(note.read_text(encoding="ascii").strip(), "%Y-%m-%d %H:%M:%S")
    except (OSError, ValueError):
        since = now
        try:
            note.write_text(now.strftime("%Y-%m-%d %H:%M:%S"), encoding="ascii")
        except OSError:
            pass
    return max(0.0, (now - since).total_seconds())


def _finishing_for(work: Path, finishing: bool, now: datetime) -> float:
    """For how many seconds the looks have found the watch's conversation
    only finishing (its goodbye, its remembering), 0 at the first look that
    finds it so and when it is not. Kept in a small file beside the photo,
    as _nobody_for keeps its own."""
    note = work / "finishing_since.txt"
    if not finishing:
        try:
            note.unlink()
        except OSError:
            pass
        return 0.0
    try:
        since = datetime.strptime(note.read_text(encoding="ascii").strip(), "%Y-%m-%d %H:%M:%S")
    except (OSError, ValueError):
        since = now
        try:
            note.write_text(now.strftime("%Y-%m-%d %H:%M:%S"), encoding="ascii")
        except OSError:
            pass
    return max(0.0, (now - since).total_seconds())


def _mark(note: Path, there: bool) -> None:
    """Make or remove one of the look's small notes."""
    try:
        if there:
            note.write_text("", encoding="ascii")
        else:
            note.unlink()
    except OSError:
        pass


SPEECH_FOLDER = "watch_speech"  # in the data folder: the sentences as sound files


def speech_file(folder: Path, text: str, voice: str, pace: float) -> Path:
    """Where a sentence is kept as sound. The voice and the speed are in the
    name, so a change of either is a file that is not there yet."""
    sentence = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    voice = re.sub(r"[^A-Za-z0-9]", "-", voice)[:40] or "voice"
    return folder / f"{sentence}_{voice}_{pace:g}.wav"


def _seconds(path: Path) -> float:
    """How long a kept sentence plays. Raises wave.Error or EOFError for a
    file that is no sound file."""
    with wave.open(str(path), "rb") as sound:
        if not sound.getnframes():
            raise wave.Error("no sound in it")
        return sound.getnframes() / sound.getframerate()


def _say(text: str) -> None:
    """Say one of the watch's sentences. Each is made into speech ONCE, in
    the voice and at the speed in use, and kept; after that the file is
    played, which costs nothing and needs no network. With another voice
    or speed the sentence is made anew, once, and the old file goes."""
    from robot import speaking

    folder = DataDir().root / SPEECH_FOLDER
    path = speech_file(folder, text, speaking.voice(), speaking.speed())
    try:
        seconds = _seconds(path)
    except (OSError, wave.Error, EOFError):
        sound, seconds = speaking.clean_wav(speaking.synthesize(text))
        folder.mkdir(parents=True, exist_ok=True)
        fresh = path.with_suffix(".tmp")
        fresh.write_bytes(sound)
        os.replace(fresh, path)
        for other in folder.glob(path.name.split("_")[0] + "_*.wav"):
            if other != path:  # the same sentence in the voice it had before
                try:
                    other.unlink()
                except OSError:
                    pass
    device, _ = speaking.find_speakers()
    speaking.play(path, seconds, device)


def look(datadir, *, photo=take_photo, ask=None, say=_say, in_use=sound_in_use,
         now=None, tick=False, turn=camera_turn) -> tuple:
    """One look. Returns (worked, line): the line says what happened, and
    `worked` is False only when the look was tried and could not be finished.
    `ask` is the detector's function; by default the one ROBOT_WATCH_DETECTOR
    chooses. With `tick` (the timer's), a tick that is no look for that
    detector returns (True, ''): nothing is done, and nothing is to be said of
    it. A look asked for by hand is made whenever it is asked for."""
    if not is_on(datadir):
        return True, "the watch is off: no look"
    if tick and not due(now or datetime.now()):
        return True, ""
    work = work_dir()
    picture = work / "photo.jpg"
    try:
        ask = ask or asker()
        work.mkdir(parents=True, exist_ok=True)
        try:
            if not turn():
                # Nothing is known of this moment: the state and the count of
                # looks without anybody stay as they were.
                return True, SKIPPED
            photo(picture)
        finally:
            turns.done()
        answer = ask(picture, work)
    except LookFailed as error:
        return False, str(error)
    except OSError as error:
        return False, f"the look failed: {error}"
    finally:
        prune_chats(datadir)
    seen = verdict(answer)
    if seen is None:
        return False, f"no clear answer: {' '.join(answer.split())[:120] or '(nothing)'}"
    chat = chat_instruction()
    more = _aside(answer)  # YOLOE's score, at the end of the line
    score = more  # by itself: what the kept photo of a miss is named by
    # A note that the watch itself has ended a conversation because nobody
    # was there, and so still owes its sentence. Beside the photo.
    ended_note = work / "chat_ended.txt"
    moment = now or datetime.now()
    if seen == PERSON:
        _note_person(work, moment)  # the looks stay quick while somebody is there
    # The head first: whoever is greeted next has the camera on them.
    more += follow(answer, seen, _nobody_for(work, seen, moment))
    # Seconds since the conversation heard the person speak, when that was
    # within the time that ends it: they are talking to the robot, so they
    # are there, whatever the camera saw (the owner's word, 2026-12-16).
    heard_ago = None
    if chat:
        gone_for = _nobody_for(work, seen, moment)
        running = chat_running()
        # One the person has ended already is only finishing: it says its
        # goodbye or is being remembered, and listens no more.
        finishing = running and chat_ending()
        finishing_for = _finishing_for(work, finishing, moment)
        if seen == NOBODY and running:
            keep_miss(work, picture, moment, score)
            heard = None if finishing else chat_heard()
            if heard is not None:
                ago = max(0.0, (moment - heard).total_seconds())
                if ago < end_after() - END_SLACK:
                    heard_ago = ago
        # A note that the conversation has been told that nobody is there.
        # It is finishing from that moment; one that still listens at a
        # later look did not take the word, and is ended plainly.
        asked_note = work / "chat_asked.txt"
        if not running:
            _mark(asked_note, False)
        if gone_for >= end_after() - END_SLACK and heard_ago is None and running:
            if not finishing:
                again = asked_note.exists()
                if end_chat(gently=not again):
                    more += (f"; ended the chat{' plainly, as it went on' if again else ''}: "
                             f"nobody for {max(1, round(gone_for / 60))} min")
                    _mark(ended_note, True)
                    _mark(asked_note, True)
            elif finishing_for >= FINISH_GRACE:
                # Left to finish, it has not: taken for stuck. Ended by the
                # person, it owes no "I'll stop listening".
                if end_chat():
                    more += ("; ended the chat: still finishing after "
                             f"{max(1, round(finishing_for / 60))} min")
                    _mark(ended_note, False)
            # Otherwise it is left to finish (FINISH_GRACE): its interface
            # closes by itself when the run is over.
        if seen == PERSON:
            if ended_note.exists():
                # Back after the watch ended their conversation, and before
                # it could say so. The sentence is no longer owed; and this
                # is an arrival, though nothing was written down of their
                # going: until 2027-01-01 they were "as before", with no
                # conversation, until they left and came again.
                write_state(datadir, NOBODY, now)
            _mark(ended_note, False)
    if heard_ago is not None:
        # Heard but not seen: nothing changes, nothing is said, and the state
        # stays what it was. The count of looks without them goes on.
        return True, f"{seen}, but heard {round(heard_ago)} s ago: the chat goes on{more}"
    before = read_state(datadir).get("seen")
    if seen == before:
        return True, f"{seen}, as before{more}"
    sentence = SENTENCES[seen]
    # Somebody who gets a conversation is not greeted by the watch as well:
    # the conversation begins with a greeting of its own (the owner's word).
    silent = bool(chat) and seen == PERSON
    if chat and seen == NOBODY and not ended_note.exists() and not chat_running():
        # Nobody there, and no conversation that the watch stops or has
        # stopped: the person ended it themselves (or there never was one),
        # so "I'll stop listening" would tell them nothing. The owner's word.
        write_state(datadir, seen, now)
        return True, f"{seen}: nothing said, no conversation was running{more}"
    if chat and seen == NOBODY and not ended_note.exists() and chat_ending():
        # It runs, but the person has ended it: it only says goodbye or is
        # being remembered, and listens no more. With a look every twenty
        # seconds the first look after they left can find it so (the
        # owner's word, 2026-12-10: stay quiet then too).
        write_state(datadir, seen, now)
        return True, f"{seen}: nothing said, the conversation was ending{more}"
    if silent:
        # Beside a conversation that listens and is not the watch's own, none
        # is started, whatever its instruction and whether or not its
        # microphone is open at this moment (the owner's word, 2026-12-27).
        # Asked before the sound: the arrival is used up at once, as it is
        # beside a chat of the watch's own, and does not hang on which look
        # happens to find the sound free. So no conversation starts either
        # when that one has ended and the person is still there.
        other = listening_now(datadir)
        if other:
            write_state(datadir, seen, now)
            return True, f"{seen}: no chat: {_listener(other)}{more}"
    used = in_use()
    if used:
        # Not written down: the first look that finds the sound free says
        # it, or starts the conversation. Another run has the one microphone.
        waits = "no chat yet" if silent else "not said yet"
        return True, f"{seen}, {waits}: {used} in use{more}"
    if chat and seen == NOBODY and not ended_note.exists() and chat_running():
        # The sound is free because the robot is busy with a reply, and the
        # conversation goes on: it will listen again, so the sentence would
        # not be true yet. Not written down: it is said by the look that ends
        # the conversation, and never if they are back or end it themselves
        # (the owner's word, 2026-12-21).
        return True, f"{seen}, not said yet: the chat still runs{more}"
    if silent:
        if chat_running() and chat_ending():
            # The watch's own conversation is still finishing (it is being
            # remembered): none beside it. Not written down, so that the
            # first look after it has gone starts theirs. Until 2027-01-01
            # the arrival was used up here, and whoever came back in those
            # seconds had to leave and come again.
            return True, f"{seen}, no chat yet: the last one is still finishing{more}"
        write_state(datadir, seen, now)
        # One at a time: the name of a second one would be free, so the look
        # itself has to hold back. That goes for a run of the same instruction
        # which somebody else started as well (the interface's START, the
        # start with the Pi): every run of it holds a lock (robot.single).
        if chat_running():
            started = "the chat is still running"
        elif single.taken(datadir, chat):
            started = f"no chat: '{chat}' is already running, started by somebody else"
        else:
            started = start_chat(chat)
        return True, f"{seen}: {started}{more}"
    try:
        say(sentence)
    except Exception as error:  # the next look tries again: the state is as it was
        return False, f"{seen}, but it could not be said: {' '.join(str(error).split())[:200]}"
    write_state(datadir, seen, now)
    _mark(ended_note, False)
    return True, f"{seen}: said '{sentence}'{more}"


# ---- the switch ----


def systemctl(*words) -> tuple:
    """(exit code, output) of a systemctl call, or (None, '') where there is
    no systemd."""
    if shutil.which("systemctl") is None:
        return None, ""
    try:
        done = subprocess.run(["sudo", "-n", "systemctl", *words], stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, str(error)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace").strip()


def status(datadir, *, timer=systemctl) -> list:
    lines = []
    if not is_on(datadir):
        lines.append("The watch is OFF: no looks through the camera.")
        return lines
    # Whether a tick that is not a minute's first is a look: with YOLOE only.
    every = "twenty seconds" if due(datetime(2000, 1, 1, 0, 0, TICK)) else "minute"
    lines.append(f"The watch is ON: a look through the camera every {every}, and a sentence "
                 "when what it sees changes.")
    lines.extend(detector_lines())
    code, said = timer("is-active", TIMER)
    if code not in (None, 0):
        lines.append(f"note: its timer is not running ({said or 'not set up'}); run "
                     "scripts/deploy.sh, then watch.sh on.")
    state = read_state(datadir)
    if state.get("seen") in SENTENCES:
        lines.append(f"Seen last: {state['seen']}, since {state.get('since', '?')}.")
    try:
        lines.append("Last look: " + (work_dir() / "last.txt").read_text(encoding="utf-8").strip())
    except OSError:
        pass
    lines.append("A sentence waits while the microphone or the speakers are in use.")
    if turns.wanted_file() is not None and turns_needed():
        lines.append("The camera and the microphone take turns here (this board's USB cannot "
                     "do both at once): a robot that listens hears nothing while a photo is "
                     "taken, and there is no look while somebody is speaking.")
    chat = chat_instruction()
    if chat:
        lines.append(_chat_line(datadir, chat))
    return lines


def _chat_line(datadir, chat: str) -> str:
    """What the status says of the conversation the watch starts: that it
    runs, or what keeps the watch from starting one just now."""
    if chat_running():
        how = "(running now: watch.sh show joins it)."
    else:
        other = listening_now(datadir)
        if other:
            how = (f"started for them, but not now: {_listener(other)}, and the watch starts "
                   "none beside a conversation that listens.")
        elif single.taken(datadir, chat):
            how = ("started for them, but not now: one is running that somebody else started, "
                   "and only one runs at a time.")
        else:
            how = "started for them."
    return f"Somebody who comes into view has the chat '{chat}' {how}"


def detector_lines() -> list:
    """What the status says of the detector the looks use."""
    try:
        chosen = detector()
    except LookFailed as error:
        return [f"note: {error}: every look fails until it is put right in ~/robot/.env."]
    minutes = end_after() // 60
    ends = (f"A conversation it started ends once nobody has been seen or heard for {minutes} "
            f"minute{'s' if minutes != 1 else ''}.")
    if chosen == API:
        return [f"It looks with the instruction '{INSTRUCTION}' through Anthropic's API, a "
                f"paid call each time ({DETECTOR_ENV}=yoloe: YOLOE on the Pi instead). {ends}"]
    from robot import yoloe

    lines = [f"It looks with YOLOE on the Pi itself ({DETECTOR_ENV}=yoloe): no API call. A "
             f"person counts from a score of {yoloe.confidence():.2f}. {ends}"]
    trouble = yoloe.problem()
    if trouble:
        lines.append(f"note: YOLOE cannot look: {trouble}.")
    if head.available():
        if following():
            what = ("to the middle of them" if aim_point() == MIDDLE else
                    f"to their face, as judged from their outline ({AIM_ENV}=middle: to "
                    "the middle of them)")
            lines.append(f"The head turns to whoever a look sees, {what}, and back to its "
                         f"home ({head.in_words(head.home())}) once nobody has been seen for "
                         f"{minutes} minute{'s' if minutes != 1 else ''} ({FOLLOW_ENV}=no in "
                         f"~/robot/.env: the looks leave it alone; {head.HOME_ENV}=PAN,TILT: "
                         "another home).")
            trouble = head.home_problem()
            if trouble:
                lines.append(f"note: {trouble}: the home is as said above until that is put "
                             "right in ~/robot/.env.")
            lines.append("After a start of the Pi the first look that sees nobody takes the "
                         "head to its home at once.")
            if quick_looks() > 1:
                lines.append(f"While somebody is in view it looks about every "
                             f"{round(TICK / quick_looks())} seconds: {quick_looks()} looks in "
                             f"each twenty ({QUICK_ENV}=1 in ~/robot/.env: every twenty, as "
                             "when nobody is there).")
        else:
            lines.append(f"The looks leave the head alone ({FOLLOW_ENV} says so).")
    return lines


def switch_on(datadir, *, timer=systemctl) -> list:
    datadir.ensure()
    lines = setup(datadir)
    # The first look after this says what it sees, whatever was seen before.
    forget_state(datadir)
    (datadir.root / FLAG_NAME).touch()
    timer("enable", "--now", TIMER)
    return lines + status(datadir, timer=timer)


def switch_off(datadir, *, timer=systemctl) -> list:
    try:
        (datadir.root / FLAG_NAME).unlink()
    except FileNotFoundError:
        pass
    timer("disable", "--now", TIMER)
    end_chat()  # a conversation the watch started goes with it
    return status(datadir, timer=timer)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m robot.watch",
        description="The watch: a look through the camera every twenty seconds (YOLOE) or "
                    "every minute (the API).")
    # "tick" is what the timer runs every twenty seconds: a look when one is due.
    parser.add_argument("action", nargs="?", default="status",
                        choices=("on", "off", "status", "show", "look", "tick", "setup"))
    args = parser.parse_args(argv)
    from dotenv import load_dotenv

    from robot.main import ENV_FILE

    # For every action: the key the speaking needs, and the watch's own
    # settings (ROBOT_WATCH_CHAT, ROBOT_WATCH_SIZE, ROBOT_WATCH_DETECTOR and
    # YOLOE's), which the status has to report as the looks will find them.
    load_dotenv(ENV_FILE)
    datadir = DataDir()
    if args.action in ("look", "tick"):
        # A tick can be several looks, while somebody is in view (tick_looks);
        # a look asked for by hand is one.
        result = 0
        for worked, line in (tick_looks(datadir) if args.action == "tick"
                             else [look(datadir)]):
            if not line:  # a tick that is no look: nothing to log or to show
                continue
            line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {line}"
            print(line, flush=True)
            if is_on(datadir):
                try:
                    work_dir().mkdir(parents=True, exist_ok=True)
                    (work_dir() / "last.txt").write_text(line + "\n", encoding="utf-8")
                except OSError:
                    pass
            if not worked:
                result = 1
        return result
    if args.action == "on":
        lines = switch_on(datadir)
    elif args.action == "off":
        lines = switch_off(datadir)
    elif args.action == "show":
        lines = show_chat()
    elif args.action == "setup":
        datadir.ensure()
        lines = setup(datadir) or ["The instruction and its system prompt are there already."]
    else:
        lines = status(datadir)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
