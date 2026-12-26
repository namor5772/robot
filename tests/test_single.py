"""One at a time: the lock a run of the watch's conversation holds. The lock
is the kernel's, so what it does is tried for real where there is one (the
Pi); a PC has none, and what is done without one is tried everywhere."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from robot import single, watch
from robot.datastore import DataDir

REPO = Path(__file__).resolve().parent.parent
LOCKS = single._locks()
REAL_SLEEP = time.sleep  # the tests put a stand-in where single.py pauses


class SingleCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.datadir = DataDir(Path(folder.name) / "data")
        self.datadir.ensure()
        self.pauses = []
        # The watch's conversation is JustChat unless a test says otherwise,
        # whatever the machine's own environment names; and no waiting.
        for patch in (mock.patch.dict(os.environ, {watch.CHAT_ENV: "JustChat"}),
                      mock.patch.object(single.time, "sleep", self.pauses.append)):
            patch.start()
            self.addCleanup(patch.stop)

    def take(self, name="JustChat"):
        held = single.take(self.datadir, name)
        if held is not None:
            self.addCleanup(held.release)
        return held


class WhichInstruction(SingleCase):
    def test_it_is_the_one_the_watch_starts_its_conversation_with(self):
        self.assertEqual(single.single_instruction(), "JustChat")
        self.assertTrue(single.is_single("JustChat"))
        self.assertFalse(single.is_single("Zero state chat"))
        self.assertFalse(single.is_single(""))
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: "Other Chat"}):
            self.assertTrue(single.is_single("Other Chat"))
            self.assertFalse(single.is_single("JustChat"))

    def test_where_the_watch_starts_no_conversation_nothing_runs_one_at_a_time(self):
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: ""}):
            self.assertFalse(single.is_single("JustChat"))
            self.assertFalse(single.is_single(""))
            held = single.take(self.datadir, "JustChat")
        self.assertIsNone(held.fd)

    def test_each_name_has_a_file_of_its_own_whatever_is_in_it(self):
        one = single.lock_path(self.datadir, "JustChat")
        self.assertEqual(one.parent, self.datadir.root / "locks")
        self.assertRegex(one.name, r"^JustChat_[0-9a-f]{8}\.lock$")
        names = {single.lock_path(self.datadir, name).name
                 for name in ("Just Chat", "Just/Chat", "Just_Chat", "../../etc/passwd", "?", "")}
        self.assertEqual(len(names), 6)
        for name in names:
            self.assertRegex(name, r"^[A-Za-z0-9_-]+\.lock$")


class WithoutLocks(SingleCase):
    """A PC, or a lock that cannot be had: the run goes ahead."""

    def test_another_instruction_takes_no_lock_and_makes_no_file(self):
        held = self.take("Zero state chat")
        self.assertIsNone(held.fd)
        self.assertEqual(held.note, "")
        self.assertFalse((self.datadir.root / "locks").exists())
        self.assertFalse(single.taken(self.datadir, "Zero state chat"))
        held.release()  # nothing to give up, and no harm in it

    def test_a_machine_without_such_locks_starts_every_run(self):
        with mock.patch.object(single, "_locks", lambda: False):
            first, second = self.take(), self.take()
            self.assertIsNone(first.fd)
            self.assertIsNone(second.fd)
            self.assertFalse(single.taken(self.datadir, "JustChat"))

    def test_a_lock_file_that_cannot_be_made_is_said_and_the_run_goes_ahead(self):
        (self.datadir.root / "locks").write_text("in the way", encoding="ascii")
        with mock.patch.object(single, "_locks", lambda: True):
            held = self.take()
        self.assertIsNone(held.fd)
        self.assertIn("'JustChat' runs one at a time, but its lock could not be made", held.note)
        self.assertIn("started without it", held.note)

    def test_nothing_is_taken_where_nothing_ever_was(self):
        with mock.patch.object(single, "_locks", lambda: True):
            self.assertFalse(single.taken(self.datadir, "JustChat"))
            self.assertFalse(single.taken(self.datadir, ""))
        self.assertEqual(single.holder(self.datadir, "JustChat"), {})

    def test_what_a_run_is_told_that_may_not_start(self):
        plain = ("'JustChat' is already running, and only one conversation of it runs at a "
                 "time: this one was not started.")
        self.assertEqual(single.refusal(self.datadir, "JustChat"), plain)
        path = single.lock_path(self.datadir, "JustChat")
        path.parent.mkdir()
        path.write_text(json.dumps({"pid": 4321, "since": "2026-12-27 10:00:05"}),
                        encoding="ascii")
        # Whose it is: the watch's conversations are known by their programs.
        with mock.patch.object(watch, "chat_sessions", lambda: {4321: "watch-100005"}):
            said = single.refusal(self.datadir, "JustChat")
        self.assertEqual(said, "'JustChat' is already running (process 4321, since 2026-12-27 "
                               "10:00:05), and only one conversation of it runs at a time: this "
                               "one was not started. It is the watch's conversation: `watch.sh "
                               "show` joins it.")
        with mock.patch.object(watch, "chat_sessions", lambda: {77: "watch-090000"}):
            said = single.refusal(self.datadir, "JustChat")
        self.assertTrue(said.endswith("this one was not started. The watch did not start that "
                                      "one: it runs in an interface or a chat that somebody "
                                      "opened."), said)
        # The run that has it says in its record that the person has ended it.
        (self.datadir.runs_dir / "agent_run_4321.json").write_text(
            json.dumps({"pid": 4321, "ending": "the person's word 'stop'"}), encoding="utf-8")
        with mock.patch.object(watch, "chat_sessions", lambda: {4321: "watch-100005"}):
            said = single.refusal(self.datadir, "JustChat")
        self.assertTrue(said.endswith("`watch.sh show` joins it. It is ending: try again in a "
                                      "moment."), said)
        for unreadable in ("not json", "[1, 2]", '{"pid": true}', '{"pid": "4321"}'):
            path.write_text(unreadable, encoding="ascii")
            self.assertEqual(single.refusal(self.datadir, "JustChat"), plain, unreadable)


@unittest.skipUnless(LOCKS, "needs the kernel's file locks, as on the Pi")
class TheLock(SingleCase):
    def test_the_first_run_has_it_and_a_second_one_is_refused(self):
        first = self.take()
        self.assertIsNotNone(first.fd)
        self.assertEqual(first.note, "")
        self.assertTrue(single.taken(self.datadir, "JustChat"))
        self.assertIsNone(self.take())
        # It asked again a few times first: a look that only asks has the
        # lock for an instant.
        self.assertEqual(self.pauses, [single.PAUSE] * (single.TRIES - 1))
        self.assertTrue(single.taken(self.datadir, "JustChat"))

    def test_given_up_it_is_there_for_the_next_run(self):
        first = self.take()
        first.release()
        self.assertFalse(single.taken(self.datadir, "JustChat"))
        second = self.take()
        self.assertIsNotNone(second.fd)
        self.assertEqual(self.pauses, [])
        first.release()  # a second time: nothing happens, and the next run keeps its own
        self.assertTrue(single.taken(self.datadir, "JustChat"))

    def test_asking_takes_nothing(self):
        for _ in range(3):
            self.assertFalse(single.taken(self.datadir, "JustChat"))
        self.assertFalse(single.lock_path(self.datadir, "JustChat").exists())
        held = self.take()
        for _ in range(3):
            self.assertTrue(single.taken(self.datadir, "JustChat"))
        held.release()
        self.assertFalse(single.taken(self.datadir, "JustChat"))
        self.assertIsNotNone(self.take().fd)

    def test_a_run_that_finds_it_held_for_an_instant_gets_it_at_its_next_try(self):
        # As a look of the watch's holds it while it asks.
        asker = os.open(self.make_file(), os.O_RDONLY)
        self.addCleanup(lambda: asker is None or os.close(asker))
        self.assertTrue(single._lock(asker, shared=True))

        def pause(seconds):
            nonlocal asker
            self.pauses.append(seconds)
            os.close(asker)
            asker = None

        with mock.patch.object(single.time, "sleep", pause):
            held = self.take()
        self.assertIsNotNone(held.fd)
        self.assertEqual(self.pauses, [single.PAUSE])

    def make_file(self):
        path = single.lock_path(self.datadir, "JustChat")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        return path

    def test_who_has_it_is_written_into_the_file(self):
        self.take()
        who = single.holder(self.datadir, "JustChat")
        self.assertEqual(who["pid"], os.getpid())
        self.assertRegex(who["since"], r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
        said = single.refusal(self.datadir, "JustChat")
        self.assertIn(f"(process {os.getpid()}, since {who['since']})", said)
        self.assertIn("The watch did not start that one", said)  # a test is no conversation

    def test_one_instructions_lock_is_not_anothers(self):
        self.take()
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: "Other Chat"}):
            other = self.take("Other Chat")
            self.assertIsNotNone(other.fd)
            self.assertTrue(single.taken(self.datadir, "Other Chat"))
        self.assertTrue(single.taken(self.datadir, "JustChat"))

    def test_a_data_folder_of_its_own_has_locks_of_its_own(self):
        self.take()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        other = DataDir(Path(folder.name) / "data")
        self.assertFalse(single.taken(other, "JustChat"))
        held = single.take(other, "JustChat")
        self.addCleanup(held.release)
        self.assertIsNotNone(held.fd)

    def test_the_lock_is_not_handed_on_to_a_program_the_run_starts(self):
        # A run starts recorders, players and shell commands, and one that
        # outlived it would otherwise keep the lock for ever.
        held = self.take()
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        held.release()
        self.assertFalse(single.taken(self.datadir, "JustChat"))


HOLD = """
import os, sys, time
sys.path.insert(0, sys.argv[1])
os.environ["ROBOT_WATCH_CHAT"] = "JustChat"
from robot import single
from robot.datastore import DataDir
held = single.take(DataDir(sys.argv[2]), "JustChat")
print("refused" if held is None else "held" if held.fd is not None else "no lock", flush=True)
time.sleep(60)
"""


@unittest.skipUnless(LOCKS, "needs the kernel's file locks, as on the Pi")
class BetweenTwoPrograms(SingleCase):
    """The case it is there for: one program has it, another asks."""

    def program(self):
        process = subprocess.Popen(
            [sys.executable, "-c", HOLD, str(REPO), str(self.datadir.root)],
            stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return process, process.stdout.readline().strip()

    def gone(self):
        deadline = time.monotonic() + 10
        while single.taken(self.datadir, "JustChat") and time.monotonic() < deadline:
            REAL_SLEEP(0.02)
        return not single.taken(self.datadir, "JustChat")

    def test_while_another_program_runs_it_nothing_else_may_start_it(self):
        first, said = self.program()
        self.assertEqual(said, "held")
        self.assertTrue(single.taken(self.datadir, "JustChat"))
        self.assertIsNone(self.take())
        self.assertEqual(single.holder(self.datadir, "JustChat")["pid"], first.pid)
        second, said = self.program()
        self.assertEqual(said, "refused")

    def test_a_program_that_is_killed_outright_leaves_nothing_behind(self):
        first, said = self.program()
        self.assertEqual(said, "held")
        os.kill(first.pid, signal.SIGKILL)
        first.wait()
        self.assertTrue(self.gone())
        self.assertIsNotNone(self.take().fd)
        self.assertEqual(single.holder(self.datadir, "JustChat")["pid"], os.getpid())

    def test_a_program_that_ends_gives_it_up(self):
        first, said = self.program()
        self.assertEqual(said, "held")
        first.terminate()
        first.wait()
        self.assertTrue(self.gone())


if __name__ == "__main__":
    unittest.main()
