"""One at a time: the conversation the watch starts never runs twice at once.

The watch starts a conversation with whoever comes into view: the instruction
JustChat, unless ROBOT_WATCH_CHAT names another. Two runs of it at once would
both listen through the one microphone and both answer through the one
speaker. The owner's word, 2026-12-27: "only one JustChat conversation is
running at a time".

So a run of that instruction holds a lock from its start to its end, whoever
started it: the watch, START in the interface, the start with the Pi, the
chat, another run. A second one finds the lock held and does not start, and
the watch asks before it starts one.

The lock is the kernel's (flock, on a file in the data folder). It is taken in
one step, so of two programs that start in the same moment only one has it.
And it belongs to the program that took it: it is given up the moment that
program ends, however it ends, so a crash or a power cut leaves nothing to
clear away. Where there are no such locks (Windows), or the file cannot be
made, a run starts as it always did: a lock that cannot be had must not keep
the robot from talking.

Standard library only, and `fcntl` is imported where it is used, so this file
imports on a PC as well.
"""

import hashlib
import json
import os
import re
import time
from pathlib import Path

FOLDER = "locks"  # in the data folder
# A look of the watch that only asks has the lock for an instant, so a run
# that finds it held asks again a few times before it believes it.
TRIES = 6
PAUSE = 0.1  # seconds between two tries


def single_instruction() -> str:
    """The instruction that runs one at a time: the one the watch starts its
    conversation with, '' where it starts none."""
    from robot import watch

    return watch.chat_instruction()


def is_single(name: str) -> bool:
    return bool(name) and name == single_instruction()


def lock_path(datadir, name: str) -> Path:
    """The file whose lock a run of this instruction holds. An instruction's
    name can hold anything, so the file is named by what is plain in it and
    by a few characters that only this name gives."""
    plain = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")[:40] or "run"
    mark = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    return datadir.root / FOLDER / f"{plain}_{mark}.lock"


class Held:
    """What a run holds for as long as it lasts. release() gives the lock up,
    and so does the end of the program. One that locks nothing (`fd` None) is
    what a run gets that needs no lock or cannot have one; `note` then says
    why, where that is worth a warning."""

    def __init__(self, fd=None, note: str = ""):
        self.fd = fd
        self.note = note

    def release(self) -> None:
        if self.fd is not None:
            try:
                os.close(self.fd)  # which gives the lock up as well
            except OSError:
                pass
            self.fd = None


def _lock(fd, shared: bool = False) -> bool:
    """Try for the lock without waiting. True when it was got."""
    import fcntl

    try:
        fcntl.flock(fd, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def _locks() -> bool:
    """Whether this machine has such locks at all."""
    try:
        import fcntl  # noqa: F401
    except ImportError:
        return False
    return True


def take(datadir, name: str):
    """Take the lock for a run of this instruction, at its start. Returns what
    the run then holds (release() it when the run has ended), or None when
    another run has the lock: this one must not start. An instruction that
    is not the one at a time gets a Held that locks nothing, and so does a
    machine without such locks or a lock file that cannot be opened."""
    if not is_single(name) or not _locks():
        return Held()
    path = lock_path(datadir, name)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    except OSError as error:
        return Held(note=f"'{name}' runs one at a time, but its lock could not be made "
                         f"({path}: {error.strerror or error}): started without it.")
    try:
        for attempt in range(TRIES):
            if _lock(fd):
                _sign(fd)
                return Held(fd)
            if attempt + 1 < TRIES:
                time.sleep(PAUSE)
    except OSError as error:
        os.close(fd)
        return Held(note=f"'{name}' runs one at a time, but its lock could not be taken "
                         f"({error.strerror or error}): started without it.")
    os.close(fd)
    return None


def _sign(fd) -> None:
    """Write into the lock file who holds it, for whoever is refused. Only a
    note: the lock itself is what counts."""
    try:
        text = json.dumps({"pid": os.getpid(), "since": time.strftime("%Y-%m-%d %H:%M:%S")})
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, text.encode("ascii"))
    except OSError:
        pass


def taken(datadir, name: str) -> bool:
    """Whether a run of this instruction is under way: some program holds its
    lock. Asked without waiting, and it never raises. False where nothing
    ever took it, and where there are no such locks."""
    if not name or not _locks():
        return False
    try:
        fd = os.open(lock_path(datadir, name), os.O_RDONLY)
    except OSError:
        return False  # no file: no run of it has started here
    try:
        # A lock shared with nobody is refused while a run holds its own.
        return not _lock(fd, shared=True)
    except OSError:
        return False
    finally:
        os.close(fd)


def holder(datadir, name: str) -> dict:
    """What the run that holds the lock wrote of itself: {"pid": ..., "since":
    ...}, or {} where that cannot be read."""
    try:
        found = json.loads(lock_path(datadir, name).read_text(encoding="ascii"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def refusal(datadir, name: str) -> str:
    """What a run is told that may not start, in one line."""
    who = holder(datadir, name)
    pid = who.get("pid")
    which = where = ending = ""
    if isinstance(pid, int) and not isinstance(pid, bool):
        which = f" (process {pid}, since {who.get('since')})"
        try:
            from robot import costs, watch

            if pid in watch.chat_sessions():
                where = " It is the watch's conversation: `watch.sh show` joins it."
            else:
                where = (" The watch did not start that one: it runs in an interface or a chat "
                         "that somebody opened.")
            record = json.loads(costs.progress_path(datadir.runs_dir, pid)
                                .read_text(encoding="utf-8"))
            if isinstance(record, dict) and record.get("ending"):
                ending = " It is ending: try again in a moment."
        except (OSError, ValueError):
            pass
    return (f"'{name}' is already running{which}, and only one conversation of it runs at a "
            f"time: this one was not started.{where}{ending}")
