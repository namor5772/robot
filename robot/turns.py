"""The webcam's two halves take turns: its camera and its microphone.

The microphone the robot listens through is the webcam's own. On a board
whose USB controller is the older kind (`dwc_otg`: the Pi 3 and the Zero), a
photo taken while the microphone records can end the recording, and after
enough of that the webcam leaves the bus (see "Hands-free" in the notes).
So where it matters the watch asks for the camera before a photo: it writes
a small file, the listening ear sees it, closes the microphone when nobody
is speaking, and opens it again once the file is gone.

Where the driver's fast interrupt leaves high-speed streams alone (the Pi's
boot line has dwc_otg.fiq_fsm_mask=0x3) the fault is gone, and the watch asks
for nothing: see watch.turns_needed.

The watch asks in the same way, on any board, before it turns the head the
webcam sits on (watch.follow): the servos are right beside that microphone,
and a robot that listens should not hear its own head move. The ear does
what it does for a photo.

The file is all there is between the two programs. One that was left behind
(a look that died with its photo half taken) stops counting after STALE
seconds, so that nothing is deaf for long because of it.
"""

import os
import tempfile
import time
from pathlib import Path

# Names another file, or "none" for no turns at all (the tests do that: an
# ear under test must not close its microphone for a real watch's photo).
FILE_ENV = "ROBOT_CAMERA_TURN_FILE"
NO_FILE = ("none", "off", "no", "-")
FILE_NAME = "robot-camera-wanted"
STALE = 30.0  # longer than a photo may take (the watch gives one 20 s)
POLL = 0.05


def wanted_file():
    """The file that says the camera is wanted, or None for no turns."""
    given = os.environ.get(FILE_ENV, "").strip()
    if given.lower() in NO_FILE:
        return None
    return Path(given) if given else Path(tempfile.gettempdir()) / FILE_NAME


def ask() -> bool:
    """Say that the camera is wanted. False when that cannot be said (no
    turns, or the file cannot be written): the photo is then taken as it
    always was."""
    path = wanted_file()
    if path is None:
        return False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="ascii")
        os.utime(path)  # a file left from before counts from now
    except OSError:
        return False
    return True


def done() -> None:
    """The photo is taken, or was not: the microphone may be opened again."""
    path = wanted_file()
    if path is None:
        return
    try:
        path.unlink()
    except OSError:
        pass


def camera_wanted(now=None) -> bool:
    """Whether the camera is wanted right now. A file older than STALE (or
    from a time that is yet to come: the Pi's clock was set meanwhile) is
    not a wish any more."""
    path = wanted_file()
    if path is None:
        return False
    try:
        written = path.stat().st_mtime
    except OSError:
        return False
    return abs((time.time() if now is None else now) - written) < STALE


def wait_until_free(limit, *, sleep=time.sleep, clock=time.monotonic) -> bool:
    """Wait, `limit` seconds at most, until the camera is not wanted. True
    when it is free."""
    deadline = clock() + limit
    while camera_wanted():
        if clock() >= deadline:
            return False
        sleep(POLL)
    return True
