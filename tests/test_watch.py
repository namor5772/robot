"""The watch: the instruction it makes, one look with stand-ins for the
camera, the model and the speakers, the switch, and the timer deploy.sh
writes. Nothing is photographed, sent or spoken."""

import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from robot import instructions, main, system_prompts, watch
from robot.datastore import DataDir
from robot.skills import SkillStore
from tests.test_autostart import ScriptCase

REPO = Path(__file__).resolve().parent.parent


class WatchCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.datadir = DataDir(self.folder / "data")
        self.datadir.ensure()
        self.work = self.folder / "work"
        patch = mock.patch.dict(os.environ, {watch.WORK_ENV: str(self.work)})
        patch.start()
        self.addCleanup(patch.stop)
        self.said = []
        self.photos = []
        self.timer_calls = []

    def timer(self, *words):
        self.timer_calls.append(" ".join(words))
        return 0, "active"

    def on(self):
        return watch.switch_on(self.datadir, timer=self.timer)

    def look(self, answer="PERSON", *, photo=None, ask=None, say=None, busy=None):
        def take(path):
            self.photos.append(path)
            path.write_bytes(b"jpeg")

        return watch.look(
            self.datadir, photo=photo or take, ask=ask or (lambda picture, work: answer),
            say=say or self.said.append, busy=busy or (lambda datadir: []),
            now=datetime(2026, 12, 8, 12, 0, 0))


class TheAnswer(unittest.TestCase):
    def test_one_word_either_way(self):
        self.assertEqual(watch.verdict("PERSON"), watch.PERSON)
        self.assertEqual(watch.verdict("NOBODY"), watch.NOBODY)

    def test_small_letters_and_a_full_stop_do_not_matter(self):
        self.assertEqual(watch.verdict(" person.\n"), watch.PERSON)
        self.assertEqual(watch.verdict("**Nobody**"), watch.NOBODY)

    def test_neither_word_or_both_is_no_answer(self):
        for answer in ("", "I cannot tell.", "PERSON or NOBODY", "personal", "somebody"):
            self.assertIsNone(watch.verdict(answer), answer)


class TheInstruction(WatchCase):
    def test_on_makes_the_instruction_and_its_prompt(self):
        told = self.on()
        self.assertIn("Made the system prompt 'Watch'.", told)
        self.assertIn("Made the instruction 'Watch' (claude-haiku-5-5).", told)
        self.assertEqual(system_prompts.read(self.datadir.prompts_dir, "Watch"),
                         watch.PROMPT_TEXT)
        entry = instructions.load_instructions(self.datadir)["Watch"]
        settings, warnings = instructions.settings_from_entry("Watch", entry)
        self.assertEqual(warnings, [])
        self.assertEqual(settings.model, "claude-haiku-5-5")
        self.assertEqual(settings.system_prompt, "Watch")
        self.assertFalse(settings.meta or settings.conversational or settings.memory)

    def test_the_run_is_offered_view_image_and_nothing_else(self):
        self.on()
        entry = instructions.load_instructions(self.datadir)["Watch"]
        settings, _ = instructions.settings_from_entry("Watch", entry)
        store = SkillStore(self.datadir.skills_dir)
        store.load()
        with mock.patch.object(main, "available_tools",
                               return_value=["run_shell_command", "get_current_datetime",
                                             "view_image", "microphone_listen", "speak",
                                             "voice_settings"]):
            self.assertEqual(main.offered_tool_names(settings, store), ["view_image"])

    def test_every_skill_there_is_is_switched_off_for_it(self):
        for name in ("take-photo", "weather"):
            folder = self.datadir.skills_dir / name
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: A skill.\nmode: enabled\n---\n\nText.\n",
                encoding="utf-8")
        self.on()
        entry = instructions.load_instructions(self.datadir)["Watch"]
        self.assertEqual(entry["skill_modes"], {"take-photo": "disabled", "weather": "disabled"})
        store = SkillStore(self.datadir.skills_dir)
        store.load()
        self.assertEqual(store.apply_instruction_modes(entry["skill_modes"]), [])
        self.assertEqual([skill["mode"] for skill in store.skills.values()],
                         ["disabled", "disabled"])

    def test_what_the_owner_has_changed_is_left_alone(self):
        self.on()
        library = instructions.load_instructions(self.datadir)
        library["Watch"]["text"] = "My own words."
        instructions.save_instructions(self.datadir, library)
        system_prompts.write(self.datadir.prompts_dir, "Watch", "My own prompt.")
        watch.switch_off(self.datadir, timer=self.timer)
        told = self.on()
        self.assertFalse([line for line in told if line.startswith("Made")])
        self.assertEqual(instructions.load_instructions(self.datadir)["Watch"]["text"],
                         "My own words.")
        self.assertEqual(system_prompts.read(self.datadir.prompts_dir, "Watch").strip(),
                         "My own prompt.")

    def test_the_other_instructions_stay(self):
        instructions.save_instructions(self.datadir, {"Mine": {"text": "Hello"}})
        self.on()
        self.assertEqual(sorted(instructions.load_instructions(self.datadir)), ["Mine", "Watch"])


class OneLook(WatchCase):
    def test_switched_off_nothing_is_done(self):
        worked, line = self.look()
        self.assertEqual((worked, line), (True, "the watch is off: no look"))
        self.assertEqual((self.photos, self.said), ([], []))

    def test_the_first_look_says_what_it_sees(self):
        self.on()
        worked, line = self.look("PERSON")
        self.assertTrue(worked)
        self.assertEqual(line, "person: said 'Hello unidentified person'")
        self.assertEqual(self.said, ["Hello unidentified person"])
        self.assertEqual(self.photos, [self.work / "photo.jpg"])
        self.assertEqual(watch.read_state(self.datadir),
                         {"seen": "person", "since": "2026-12-08 12:00:00"})

    def test_the_same_again_is_not_said_again(self):
        self.on()
        self.look("PERSON")
        self.assertEqual(self.look("PERSON"), (True, "person, as before"))
        self.assertEqual(self.said, ["Hello unidentified person"])

    def test_a_change_is_said_each_way(self):
        self.on()
        for answer in ("NOBODY", "NOBODY", "PERSON", "NOBODY"):
            self.look(answer)
        self.assertEqual(self.said, ["I see nobody", "Hello unidentified person",
                                     "I see nobody"])

    def test_switched_on_again_it_says_what_it_sees_once_more(self):
        self.on()
        self.look("NOBODY")
        watch.switch_off(self.datadir, timer=self.timer)
        self.on()
        self.look("NOBODY")
        self.assertEqual(self.said, ["I see nobody", "I see nobody"])

    def test_the_model_is_given_the_photo_that_was_taken(self):
        self.on()
        given = []
        self.look(ask=lambda picture, work: given.append((picture, work)) or "NOBODY")
        self.assertEqual(given, [(self.work / "photo.jpg", self.work)])

    def test_while_another_run_is_in_progress_there_is_no_look(self):
        self.on()
        worked, line = self.look(busy=lambda datadir: [4321])
        self.assertEqual((worked, line), (True, "a run is in progress: no look"))
        self.assertEqual((self.photos, self.said), ([], []))

    def test_a_run_that_began_during_the_look_is_not_spoken_into(self):
        self.on()
        answers = iter([[], [4321]])
        worked, line = self.look("PERSON", busy=lambda datadir: next(answers))
        self.assertEqual((worked, line), (True, "person, not said: a run has begun"))
        self.assertEqual(self.said, [])
        # Not written down as said, so the next look that is free says it.
        self.assertEqual(watch.read_state(self.datadir), {})
        self.look("PERSON")
        self.assertEqual(self.said, ["Hello unidentified person"])

    def test_no_photo_is_a_look_that_failed(self):
        self.on()

        def no_photo(path):
            raise watch.LookFailed("no photo: the camera did not deliver a picture")

        asked = []
        worked, line = self.look(photo=no_photo, ask=lambda *a: asked.append(a) or "PERSON")
        self.assertEqual((worked, line),
                         (False, "no photo: the camera did not deliver a picture"))
        self.assertEqual((asked, self.said), ([], []))

    def test_a_run_that_failed_changes_nothing(self):
        self.on()
        self.look("PERSON")

        def failed(picture, work):
            raise watch.LookFailed("the run failed: no network")

        self.assertEqual(self.look(ask=failed), (False, "the run failed: no network"))
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")
        self.assertEqual(self.said, ["Hello unidentified person"])

    def test_an_answer_that_is_neither_word_changes_nothing(self):
        self.on()
        self.look("PERSON")
        worked, line = self.look("I am not sure\nwhat this is.")
        self.assertEqual((worked, line), (False, "no clear answer: I am not sure what this is."))
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")

    def test_a_sentence_that_could_not_be_said_is_tried_at_the_next_look(self):
        self.on()

        def mute(text):
            raise RuntimeError("xAI could not be reached")

        worked, line = self.look("PERSON", say=mute)
        self.assertEqual(
            (worked, line),
            (False, "person, but it could not be said: xAI could not be reached"))
        self.assertEqual(watch.read_state(self.datadir), {})
        self.look("PERSON")
        self.assertEqual(self.said, ["Hello unidentified person"])


class RunsInProgress(WatchCase):
    def record(self, pid):
        (self.datadir.runs_dir / f"agent_run_{pid}.json").write_text("{}", encoding="ascii")

    def test_none_when_the_folder_is_empty(self):
        self.assertEqual(watch.other_runs(self.datadir, is_alive=lambda pid: True), [])

    def test_a_record_whose_program_runs_counts(self):
        self.record(4321)
        self.record(99)
        self.assertEqual(watch.other_runs(self.datadir, is_alive=lambda pid: True), [99, 4321])

    def test_a_record_left_by_a_program_that_is_gone_does_not(self):
        self.record(4321)
        self.assertEqual(watch.other_runs(self.datadir, is_alive=lambda pid: False), [])

    def test_other_files_there_do_not(self):
        (self.datadir.runs_dir / "notes.txt").write_text("x", encoding="ascii")
        self.assertEqual(watch.other_runs(self.datadir, is_alive=lambda pid: True), [])


class TheSavedChats(WatchCase):
    def chat(self, stem):
        for ending in (".json", ".txt"):
            (self.datadir.chats_dir / (stem + ending)).write_text("x", encoding="ascii")

    def names(self):
        return sorted(os.listdir(self.datadir.chats_dir))

    def test_only_the_newest_looks_keep_theirs(self):
        for minute in range(5):
            self.chat(f"Watch_2026-12-08_12{minute:02d}00")
        self.assertEqual(watch.prune_chats(self.datadir, keep=2), 6)
        self.assertEqual(self.names(), [
            "Watch_2026-12-08_120300.json", "Watch_2026-12-08_120300.txt",
            "Watch_2026-12-08_120400.json", "Watch_2026-12-08_120400.txt"])

    def test_no_other_instructions_chat_is_touched(self):
        self.chat("Watch_2026-12-08_120000")
        self.chat("Watch_2026-12-08_120100_4321")
        self.chat("Watch_2026-12-08_120200")
        for stem in ("Night watch_2026-12-08_120000", "Watch tower_2026-12-08_120000",
                     "Watch_notes", "Agent_2026-12-08_120000"):
            self.chat(stem)
        self.assertEqual(watch.prune_chats(self.datadir, keep=1), 4)
        left = self.names()
        self.assertEqual(len(left), 10)
        self.assertIn("Watch_2026-12-08_120200.json", left)
        self.assertIn("Watch tower_2026-12-08_120000.json", left)

    def test_a_look_removes_them_as_it_goes(self):
        self.on()
        for minute in range(watch.KEEP_CHATS + 3):
            self.chat(f"Watch_2026-12-08_{12 + minute // 60:02d}{minute % 60:02d}00")
        self.look("NOBODY")
        self.assertEqual(len(self.names()), 2 * watch.KEEP_CHATS)


class TheSwitch(WatchCase):
    def test_it_is_off_until_switched_on(self):
        self.assertEqual(watch.status(self.datadir, timer=self.timer),
                         ["The watch is OFF: no looks through the camera."])
        self.assertEqual(self.timer_calls, [])

    def test_on_starts_the_timer_and_off_stops_it(self):
        told = self.on()
        self.assertTrue((self.datadir.root / "watch_on").exists())
        self.assertEqual(self.timer_calls[0], "enable --now robot-watch.timer")
        self.assertTrue(any(line.startswith("The watch is ON") for line in told))
        self.assertTrue(any("does not start the interface by itself" in line for line in told))
        self.timer_calls.clear()
        told = watch.switch_off(self.datadir, timer=self.timer)
        self.assertEqual(self.timer_calls, ["disable --now robot-watch.timer"])
        self.assertEqual(told, ["The watch is OFF: no looks through the camera."])
        self.assertFalse((self.datadir.root / "watch_on").exists())
        watch.switch_off(self.datadir, timer=self.timer)  # off when it is off already

    def test_it_says_when_the_timer_is_not_running(self):
        told = watch.switch_on(self.datadir, timer=lambda *words: (3, "inactive"))
        self.assertTrue(any("its timer is not running (inactive)" in line for line in told))

    def test_where_there_is_no_systemd_nothing_is_said_of_the_timer(self):
        told = watch.switch_on(self.datadir, timer=lambda *words: (None, ""))
        self.assertFalse(any("timer" in line for line in told))

    def test_the_status_tells_what_was_seen_and_of_a_run_in_progress(self):
        self.on()
        self.look("PERSON")
        self.work.mkdir(exist_ok=True)
        (self.work / "last.txt").write_text("2026-12-08 12:00:09 person, as before\n",
                                            encoding="utf-8")
        told = watch.status(self.datadir, timer=self.timer, busy=lambda datadir: [7])
        self.assertIn("Seen last: person, since 2026-12-08 12:00:00.", told)
        self.assertIn("Last look: 2026-12-08 12:00:09 person, as before", told)
        self.assertIn("A run is in progress: no looks until it has ended.", told)


class TheRunOfALook(WatchCase):
    """ask_the_model, with a stand-in for the program."""

    def ask(self, outcome=None, code=0, said=b""):
        def program(command, **how):
            self.command, self.how = command, how
            if outcome is not None:
                Path(command[command.index("--result-file") + 1]).write_text(
                    json.dumps(outcome), encoding="utf-8")
            return subprocess.CompletedProcess(command, code, b"", said)

        self.work.mkdir(exist_ok=True)
        with mock.patch.object(watch.subprocess, "run", side_effect=program):
            return watch.ask_the_model(self.work / "photo.jpg", self.work)

    def test_the_instruction_is_run_headless_with_the_photo_named(self):
        answer = self.ask({"status": "completed", "error": None, "final_text": "NOBODY"})
        self.assertEqual(answer, "NOBODY")
        self.assertEqual(self.command[1:6], ["-m", "robot.main", "-l", "Watch", "--headless"])
        extra = Path(self.command[self.command.index("--extra-file") + 1])
        self.assertEqual(extra.read_text(encoding="utf-8"),
                         f"The photo: {self.work / 'photo.jpg'}\n")
        self.assertEqual(self.how["cwd"], str(REPO))
        self.assertEqual(self.how["timeout"], watch.RUN_TIMEOUT)

    def test_a_run_that_ended_in_an_error_is_a_failed_look(self):
        with self.assertRaisesRegex(watch.LookFailed, "the run failed: no key"):
            self.ask({"status": "error", "error": "no key", "final_text": ""}, code=1)

    def test_an_earlier_looks_result_is_not_taken_for_this_ones(self):
        self.work.mkdir(exist_ok=True)
        (self.work / "result.json").write_text(
            json.dumps({"status": "completed", "final_text": "PERSON"}), encoding="utf-8")
        with self.assertRaisesRegex(watch.LookFailed, "the run failed: it would not start"):
            self.ask(None, code=2, said=b"error\nit would not start\n")

    def test_a_run_that_does_not_end_is_stopped(self):
        self.work.mkdir(exist_ok=True)
        with mock.patch.object(watch.subprocess, "run",
                               side_effect=subprocess.TimeoutExpired("x", 75)):
            with self.assertRaisesRegex(watch.LookFailed, "did not end within 75 s"):
                watch.ask_the_model(self.work / "photo.jpg", self.work)


class ThePhoto(WatchCase):
    def test_the_size_can_be_given(self):
        self.assertEqual(watch.photo_size(), watch.DEFAULT_SIZE)
        with mock.patch.dict(os.environ, {watch.SIZE_ENV: "640x480"}):
            self.assertEqual(watch.photo_size(), (640, 480))
        with mock.patch.dict(os.environ, {watch.SIZE_ENV: "big"}):
            self.assertEqual(watch.photo_size(), watch.DEFAULT_SIZE)

    def test_a_camera_that_delivers_nothing_is_a_failed_look(self):
        self.work.mkdir()
        photo = self.work / "photo.jpg"
        photo.write_bytes(b"the last look's")
        done = subprocess.CompletedProcess([], 1, b"", b"Cannot open device /dev/video0\n")
        with mock.patch.object(watch.subprocess, "run", return_value=done) as run:
            with self.assertRaisesRegex(watch.LookFailed, "no photo.*Cannot open device"):
                watch.take_photo(photo)
        self.assertIn("--set-fmt-video=width=1280,height=720,pixelformat=MJPG",
                      run.call_args[0][0])
        self.assertFalse(photo.exists())

    def test_no_camera_program_is_one_too(self):
        with mock.patch.object(watch.subprocess, "run", side_effect=FileNotFoundError()):
            with self.assertRaisesRegex(watch.LookFailed, "v4l2-ctl is not installed"):
                watch.take_photo(self.work / "photo.jpg")


class TheTimerDeployWrites(ScriptCase):
    """deploy.sh's install_watch_timer."""

    def install(self):
        units = self.folder / "units"
        units.mkdir(exist_ok=True)
        (self.folder / "systemctl").write_text("", encoding="ascii")
        source = (REPO / "scripts" / "deploy.sh").read_text(encoding="utf-8")
        script = source.rstrip()[:-len('main "$@"')] + "\ninstall_watch_timer\n"
        done = subprocess.run(["bash", "-s"], input=script, cwd=str(REPO), text=True,
                              env=self.env(ROBOT_SYSTEMD_DIR=str(units)), capture_output=True,
                              timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return ((units / "robot-watch.service").read_text(encoding="ascii"),
                (units / "robot-watch.timer").read_text(encoding="ascii"),
                self.lines("systemctl"), done.stdout)

    def test_the_timer_runs_one_look_a_minute_as_the_owner(self):
        import getpass

        service, timer, calls, told = self.install()
        self.assertIn(f"ExecStart={REPO}/.venv/bin/python -m robot.watch look\n", service)
        self.assertIn(f"WorkingDirectory={REPO}\n", service)
        self.assertIn(f"User={getpass.getuser()}\n", service)
        self.assertIn("Type=oneshot\n", service)
        self.assertIn("OnCalendar=*:*:00\n", timer)
        self.assertIn("WantedBy=timers.target\n", timer)
        self.assertIn("Setting up robot-watch.timer...", told)
        self.assertEqual(calls, ["daemon-reload"])

    def test_a_deploy_neither_starts_nor_stops_the_watch(self):
        self.install()
        _service, _timer, calls, told = self.install()
        self.assertEqual((calls, told), ([], ""))


class AutostartStandsBack(ScriptCase):
    def test_with_the_watch_on_the_interface_is_not_started(self):
        self.run_it("on")
        (self.data / "watch_on").touch()
        code, told = self.run_it("boot")
        self.assertEqual(code, 0)
        self.assertIn("the watch is on (watch.sh): the interface is not started", told)
        self.assertEqual(self.lines("calls"), [])
        self.assertIn("the watch is on", self.run_it("status")[1])

    def test_with_the_watch_off_it_starts_as_ever(self):
        self.run_it("on")
        self.run_it("boot")
        self.assertEqual(self.lines("calls")[-1], "--start")
        self.assertNotIn("watch", self.run_it("status")[1])


if __name__ == "__main__":
    unittest.main()
