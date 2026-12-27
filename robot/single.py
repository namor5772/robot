"""One at a time: the conversation the watch starts, and any conversation that
listens.

The watch starts a conversation with whoever comes into view: the instruction
JustChat, unless ROBOT_WATCH_CHAT names another. Two runs of it at once would
both listen through the one microphone and both answer through the one
speaker. The owner's word, 2026-12-27: "only one JustChat conversation is
running at a time". And later that day, of every conversation that listens
(Convo and Hands-free on), whatever its instruction: "refuse a second
listening conversation too".

So there are two locks. A run of the watch's instruction holds the first from
its start to its end, whoever started it: the watch, START in the interface,
the start with the Pi, the chat, another run. A conversation that listens
holds the second, the same way; a run that began typed takes it when it first
comes to listen (its Hands-free box was ticked later), or is told to type
while another conversation has it. A second run finds the lock held and does
not start, and the watch asks before it starts a conversation.

The locks are the kernel's (flock, on files in the data folder). One is taken
in one step, so of two programs that start in the same moment only one has it.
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
LISTENING = "listening.lock"  # in that folder: the lock of the one that listens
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


def listening_path(datadir) -> Path:
    """The file whose lock the one conversation that listens holds."""
    return datadir.root / FOLDER / LISTENING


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


def _take(path: Path, rule: str, sign: dict, tries: int = TRIES):
    """The lock on this file, for the program that asks: a Held, or None
    while another program has it. `rule` is what the lock is there for, in
    words: where the lock cannot be had at all, the Held locks nothing and
    its note says so."""
    if not _locks():
        return Held()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    except OSError as error:
        return Held(note=f"{rule}, but its lock could not be made "
                         f"({path}: {error.strerror or error}): started without it.")
    try:
        for attempt in range(max(1, tries)):
            if _lock(fd):
                _sign(fd, sign)
                return Held(fd)
            if attempt + 1 < tries:
                time.sleep(PAUSE)
    except OSError as error:
        os.close(fd)
        return Held(note=f"{rule}, but its lock could not be taken "
                         f"({error.strerror or error}): started without it.")
    os.close(fd)
    return None


def _sign(fd, more: dict) -> None:
    """Write into the lock file who holds it, for whoever is refused. Only a
    note: the lock itself is what counts."""
    try:
        text = json.dumps({"pid": os.getpid(), "since": time.strftime("%Y-%m-%d %H:%M:%S"),
                           **more})
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, text.encode("ascii"))
    except OSError:
        pass


def _held(path: Path) -> bool:
    """Whether some program holds the lock on this file. Asked without
    waiting, and it never raises. False where nothing ever took it, and where
    there are no such locks."""
    if not _locks():
        return False
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return False  # no file: nothing has taken it here
    try:
        # A lock shared with nobody is refused while a run holds its own.
        return not _lock(fd, shared=True)
    except OSError:
        return False
    finally:
        os.close(fd)


def _signed(path: Path) -> dict:
    """What the holder of a lock wrote of itself, {} where it cannot be read."""
    try:
        found = json.loads(path.read_text(encoding="ascii"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _pid(who: dict):
    """The holder's process number as it wrote it, None where it wrote none."""
    pid = who.get("pid")
    return pid if isinstance(pid, int) and not isinstance(pid, bool) else None


# ---- the conversation the watch starts ----

def take(datadir, name: str):
    """Take the lock for a run of this instruction, at its start. Returns what
    the run then holds (release() it when the run has ended), or None when
    another run has the lock: this one must not start. An instruction that
    is not the one at a time gets a Held that locks nothing, and so does a
    machine without such locks or a lock file that cannot be opened."""
    if not is_single(name):
        return Held()
    return _take(lock_path(datadir, name), f"'{name}' runs one at a time", {})


def taken(datadir, name: str) -> bool:
    """Whether a run of this instruction is under way: some program holds its
    lock."""
    return bool(name) and _held(lock_path(datadir, name))


def holder(datadir, name: str) -> dict:
    """What the run that holds the lock wrote of itself: {"pid": ..., "since":
    ...}, or {} where that cannot be read."""
    return _signed(lock_path(datadir, name))


def _about(datadir, pid) -> str:
    """Of the run that has a lock, for one that is refused beside it: whose it
    is, and that it is ending where its record says so. Each sentence with a
    blank before it; '' where the holder is not known."""
    if pid is None:
        return ""
    words = ""
    try:
        from robot import costs, watch

        if pid in watch.chat_sessions():
            words = " It is the watch's conversation: `watch.sh show` joins it."
        else:
            words = (" The watch did not start that one: it runs in an interface or a chat "
                     "that somebody opened.")
        record = json.loads(costs.progress_path(datadir.runs_dir, pid)
                            .read_text(encoding="utf-8"))
        if isinstance(record, dict) and record.get("ending"):
            words += " It is ending: try again in a moment."
    except (OSError, ValueError):
        pass
    return words


def refusal(datadir, name: str) -> str:
    """What a run is told that may not start, in one line."""
    who = holder(datadir, name)
    pid = _pid(who)
    which = f" (process {pid}, since {who.get('since')})" if pid is not None else ""
    return (f"'{name}' is already running{which}, and only one conversation of it runs at a "
            f"time: this one was not started.{_about(datadir, pid)}")


# ---- the conversation that listens ----

def take_listening(datadir, name: str = "", tries: int = TRIES):
    """Take the lock of the one conversation that listens, for a run of this
    instruction. A Held, or None while another conversation has it."""
    return _take(listening_path(datadir), "Only one conversation listens at a time",
                 {"instruction": name or ""}, tries)


def listener(datadir) -> dict:
    """The conversation that listens now: {"instruction": its name, "pid": its
    program, "since": when it took the lock}, or {} where none does. Asked
    without waiting, and it never raises."""
    path = listening_path(datadir)
    if not _held(path):
        return {}
    who = _signed(path)
    return {"instruction": " ".join(str(who.get("instruction") or "").split()),
            "pid": _pid(who), "since": str(who.get("since") or "")}


def _who_listens(who: dict) -> str:
    """The one that listens, as a sentence begins with it."""
    return f"'{who['instruction']}'" if who.get("instruction") else "A conversation"


def listening_refusal(datadir) -> str:
    """What a conversation is told that would listen and may not start, in
    one line."""
    who = listener(datadir)
    pid = who.get("pid")
    which = f" (process {pid}, since {who.get('since')})" if pid is not None else ""
    return (f"{_who_listens(who)} is already listening{which}, and only one conversation "
            f"listens at a time: this one was not started.{_about(datadir, pid)} Without "
            "Hands-free it can start: it is then typed.")


# ---- a run's locks ----

class Run:
    """What one run holds: the locks it took at its start, and the one for
    listening if it comes to listen later. release() gives them all up, and
    so does the end of the program."""

    def __init__(self, datadir, name: str = ""):
        self.datadir = datadir
        self.name = name
        self.held = []
        self.notes = []       # what could not be locked: a warning each
        self.listens = False  # this run has the lock of the one that listens

    def keep(self, held) -> None:
        self.held.append(held)
        if held.note:
            self.notes.append(held.note)

    def listen(self, tries: int = 1) -> str:
        """Have this run listen. '' when it may: it has the lock of the one
        conversation that listens, or gets it now. Otherwise what keeps it
        from listening, in a few words for the person. Asked whenever a run
        is about to open the microphone for a message (Console._open_ear),
        so a run that began typed, and whose Hands-free box is ticked later,
        is held to the same rule as one that began listening."""
        if self.listens:
            return ""
        held = take_listening(self.datadir, self.name, tries)
        if held is None:
            who = listener(self.datadir)
            which = f" (process {who['pid']})" if who.get("pid") is not None else ""
            return (f"{_who_listens(who)} is listening already{which}, and only one "
                    "conversation listens at a time")
        self.keep(held)
        self.listens = True
        return ""

    def release(self) -> None:
        for held in self.held:
            held.release()
        self.held = []
        self.listens = False


def begin(datadir, name: str, listens: bool = False):
    """The locks a run needs at its start: (a Run to release() when the run
    has ended, ''), or (None, what to tell the person) for a run that may
    not start. `listens` says that it is a conversation that listens: Convo
    on, and Hands-free on as it starts."""
    run = Run(datadir, name)
    first = take(datadir, name)
    if first is None:
        return None, refusal(datadir, name)
    run.keep(first)
    if listens and run.listen(TRIES):
        run.release()
        return None, listening_refusal(datadir)
    return run, ""
