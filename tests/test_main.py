"""The command line: choosing a run's settings, the listings, and failing to start."""

import contextlib
import io
import json
import os
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robot import instructions, main
from robot.datastore import DataDir
from robot.skills import SkillStore, manage_skills
from tests.fakes import piped_console


class MainCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "data"
        self.datadir = DataDir(self.root)
        self.datadir.ensure()
        self.console, self.out = piped_console("")
        # main() installs signal handlers; put the test runner's own back.
        for name in ("SIGINT", "SIGTERM", "SIGHUP"):
            if hasattr(signal, name):
                number = getattr(signal, name)
                self.addCleanup(signal.signal, number, signal.getsignal(number))

    def args(self, *argv):
        return main.build_parser().parse_args(list(argv))

    def save(self, **entries):
        library = instructions.ensure_default(self.datadir)
        library.update(entries)
        instructions.save_instructions(self.datadir, library)
        return library

    def run_main(self, *argv, stdin="", env=None):
        """Run main() with its own stdin, stdout and data folder."""
        out = io.StringIO()
        environment = {"ROBOT_DATA_DIR": str(self.root)}
        environment.update(env or {})
        with mock.patch.dict(os.environ, environment), \
                mock.patch.object(sys, "stdin", io.StringIO(stdin)), \
                contextlib.redirect_stdout(out):
            code = main.main(list(argv))
        return code, out.getvalue()


class ChoosingSettings(MainCase):
    def test_a_chat_without_a_name_borrows_the_default_settings(self):
        library = self.save()
        library["Default"]["model"] = "claude-haiku-5-5"
        library["Default"]["text"] = "ignored for a typed chat"
        settings = main.resolve_settings(self.args(), library, self.console)
        self.assertEqual(settings.name, "")
        self.assertEqual(settings.text, "")
        self.assertEqual(settings.model, "claude-haiku-5-5")
        self.assertTrue(settings.conversational)
        self.assertTrue(settings.meta)

    def test_a_named_instruction_supplies_text_and_settings(self):
        library = self.save(Patrol={"text": "Walk the hall.", "model": "claude-haiku-5-5",
                                    "thinking_mode": "low"})
        settings = main.resolve_settings(self.args("-l", "Patrol"), library, self.console)
        self.assertEqual(settings.name, "Patrol")
        self.assertEqual(settings.text, "Walk the hall.")
        self.assertFalse(settings.conversational)

    def test_an_unknown_name_cannot_start_and_lists_what_exists(self):
        library = self.save(Patrol={"text": "Walk."})
        with self.assertRaises(main.CannotStart) as caught:
            main.resolve_settings(self.args("-l", "Petrol"), library, self.console)
        self.assertIn("No saved instruction named 'Petrol'", str(caught.exception))
        self.assertIn("Default, Patrol", str(caught.exception))

    def test_an_empty_library_still_gives_built_in_settings(self):
        settings = main.resolve_settings(self.args(), {}, self.console)
        self.assertEqual(settings.model, "claude-opus-5-5")
        self.assertEqual(settings.thinking_mode, "low")

    def test_model_and_mode_options_override_the_run_only(self):
        library = self.save()
        settings = main.resolve_settings(self.args(), library, self.console)
        main.apply_overrides(settings, self.args("--model", "claude-haiku-5-5",
                                                 "--mode", "medium"), self.console)
        self.assertEqual(settings.model, "claude-haiku-5-5")
        self.assertEqual(settings.thinking_mode, "medium")
        self.assertEqual(instructions.load_instructions(self.datadir)["Default"]["model"],
                         "claude-opus-5-5")

    def test_settings_warnings_are_shown(self):
        library = self.save(Odd={"text": "x", "model": "claude-sonnet-5-5", "fast_mode": True})
        main.resolve_settings(self.args("-l", "Odd"), library, self.console)
        self.assertIn("warning: claude-sonnet-5-5 has no fast mode", self.out.getvalue())


class SkillsAndTools(MainCase):
    def skills(self):
        store = SkillStore(self.datadir.skills_dir)
        store.load()
        manage_skills(store, {"action": "create", "name": "check-battery",
                              "content": "Read the voltage.", "mode": "enabled",
                              "description": "Reads the battery."})
        manage_skills(store, {"action": "create", "name": "tidy-logs",
                              "content": "Delete old logs.", "mode": "on_demand",
                              "description": "Clears old log files."})
        manage_skills(store, {"action": "create", "name": "unused", "content": "Nothing."})
        return store

    def test_the_banner_names_the_skills_in_use(self):
        self.skills()
        settings = instructions.RunSettings(conversational=True)
        store = main.load_skills(self.datadir, settings, self.console)
        main.show_banner(self.console, settings, store)
        shown = self.out.getvalue()
        self.assertIn("Robot agent: chat. Conversation on claude-opus-5-5 (Low).", shown)
        self.assertIn("Skills: enabled: check-battery; on demand: tidy-logs", shown)
        self.assertNotIn("unused", shown)
        self.assertIn("get_skill", shown)

    def test_an_instructions_skill_modes_apply_to_the_run_and_warn(self):
        self.skills()
        settings = instructions.RunSettings(skill_modes={"tidy-logs": "enabled"})
        store = main.load_skills(self.datadir, settings, self.console)
        self.assertEqual(store.skills["tidy-logs"]["mode"], "enabled")
        self.assertEqual(store.skills["check-battery"]["mode"], "disabled")
        self.assertIn("warning:", self.out.getvalue())
        self.assertIn("check-battery", self.out.getvalue())
        # Nothing on disk changed: a fresh load still sees the saved modes.
        fresh = SkillStore(self.datadir.skills_dir)
        fresh.load()
        self.assertEqual(fresh.skills["check-battery"]["mode"], "enabled")

    def test_offered_tools_follow_skills_and_the_blocklist(self):
        store = self.skills()
        settings = instructions.RunSettings()
        names = main.offered_tool_names(settings, store)
        self.assertEqual(names[-5:], ["user_prompt", "conversation_cost", "get_skill",
                                      "web_search", "web_fetch"])
        settings.blocked_tools = ["web_search", "get_skill"]
        self.assertEqual(main.offered_tool_names(settings, store)[-2:],
                         ["conversation_cost", "web_fetch"])
        settings.blocked_tools = ["web_fetch", "web_search", "get_skill"]
        self.assertEqual(main.offered_tool_names(settings, store)[-1], "conversation_cost")
        self.assertNotIn("get_skill", main.offered_tool_names(instructions.RunSettings(), None))

    def test_a_run_with_a_memory_is_offered_the_search_of_its_conversations(self):
        store = self.skills()
        names = main.offered_tool_names(instructions.RunSettings(memory=True, meta=True), store)
        # Where the agent declares it: after the run's own tools, before Meta's.
        self.assertEqual(names[names.index("get_skill") + 1], "search_chats")
        self.assertEqual(names[names.index("search_chats") + 1], "manage_instructions")
        self.assertNotIn("search_chats",
                         main.offered_tool_names(instructions.RunSettings(meta=True), store))
        blocked = instructions.RunSettings(memory=True, blocked_tools=["search_chats"])
        self.assertNotIn("search_chats", main.offered_tool_names(blocked, store))


class Listings(MainCase):
    def test_list_shows_the_library_and_creates_the_default(self):
        code, shown = self.run_main("--list")
        self.assertEqual(code, 0)
        self.assertIn("- Default  [claude-opus-5-5, Low] [meta, convo]", shown)
        self.assertTrue(self.datadir.instructions_file.exists())

    def test_skills_listing(self):
        code, shown = self.run_main("--skills")
        self.assertEqual(code, 0)
        self.assertIn("(none yet", shown)
        store = SkillStore(self.datadir.skills_dir)
        store.load()
        manage_skills(store, {"action": "create", "name": "check-battery", "content": "x",
                              "mode": "on_demand", "description": "Reads the battery."})
        code, shown = self.run_main("--skills")
        self.assertIn("- check-battery  [on_demand]\n  Reads the battery.", shown)


class AskingForTheTask(MainCase):
    def test_a_line_from_the_terminal_itself_is_not_taken_as_the_task(self):
        # What a terminal's answer to tmux left at the prompt on 2026-11-16,
        # followed by Enter. It was sent to the model as the first message.
        self.console.tty = True
        typed = ["11;rgb:0c0c/0c0c/0c0c", "how hot are you?"]
        with mock.patch("builtins.input", side_effect=typed):
            self.assertEqual(main.first_message(self.console), "how hot are you?")
        self.assertEqual(self.out.getvalue().count("(ignored: that line came from"), 1)

    def test_an_empty_line_at_a_terminal_means_no_task(self):
        self.console.tty = True
        with mock.patch("builtins.input", side_effect=["", "how hot are you?"]) as asked:
            self.assertEqual(main.first_message(self.console), "")
        self.assertEqual(asked.call_count, 1)


class StartingAndFailing(MainCase):
    def test_a_dry_run_prints_the_request_and_spends_nothing(self):
        code, shown = self.run_main("--dry-run", stdin="How hot are you?\n")
        self.assertEqual(code, 0)
        self.assertIn("you> How hot are you?", shown)
        self.assertIn('"model": "claude-opus-5-5"', shown)
        self.assertIn("This is a conversation", shown)
        self.assertIn("About this run: your chat terminal was started without a saved instruction.",
                      shown)
        self.assertEqual(list(self.datadir.chats_dir.glob("*")), [])

    def test_a_model_override_is_what_the_run_is_told(self):
        _, shown = self.run_main("--dry-run", "--model", "claude-haiku-5-5",
                                 stdin="How hot are you?\n")
        self.assertIn("It is running on the\\nmodel claude-haiku-5-5.", shown)

    def test_leaving_at_the_first_prompt_ends_quietly(self):
        code, shown = self.run_main("--dry-run", stdin="exit\n")
        self.assertEqual(code, 0)
        self.assertNotIn('"model"', shown)

    def test_a_named_instruction_runs_as_a_single_task(self):
        self.save(Patrol={"text": "Walk the hall.", "model": "claude-haiku-5-5"})
        code, shown = self.run_main("-l", "Patrol", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("Robot agent: instruction 'Patrol'. Single task on claude-haiku-5-5", shown)
        self.assertIn("Walk the hall.", shown)
        self.assertIn("single task run", shown)
        self.assertIn("About this run: your chat terminal is running the saved instruction named", shown)
        self.assertIn('\\"Patrol\\"', shown)

    def test_prepend_and_extra_files_wrap_the_task(self):
        self.save(Patrol={"text": "Walk the hall."})
        before = Path(self._tmp.name) / "before.txt"
        after = Path(self._tmp.name) / "after.txt"
        before.write_text("Tonight only:", encoding="utf-8")
        after.write_text("Skip the kitchen.", encoding="utf-8")
        _, shown = self.run_main("-l", "Patrol", "--dry-run", "--prepend-file", str(before),
                                 "--extra-file", str(after))
        self.assertIn("Tonight only:\\n\\nWalk the hall.\\n\\n--- ADDITIONAL TASK CONTEXT", shown)
        self.assertIn("Skip the kitchen.", shown)

    def test_an_unknown_instruction_fails_and_tells_a_waiting_parent(self):
        result = Path(self._tmp.name) / "result.json"
        code, shown = self.run_main("-l", "Missing", "--headless", "--result-file", str(result))
        self.assertEqual(code, 2)
        self.assertIn("error: No saved instruction named 'Missing'", shown)
        saved = json.loads(result.read_text(encoding="utf-8"))
        self.assertEqual(saved["status"], "error")
        self.assertEqual(saved["instruction"], "Missing")
        self.assertIn("No saved instruction", saved["error"])

    def test_an_unattended_run_of_an_instruction_without_text_cannot_start(self):
        self.save(Blank={"text": "   "})
        code, shown = self.run_main("-l", "Blank", "--headless", "--dry-run")
        self.assertEqual(code, 2)
        self.assertIn("has no text", shown)

    def test_without_a_key_a_real_run_cannot_start(self):
        with mock.patch.object(main, "load_dotenv", lambda *args, **kwargs: None):
            code, shown = self.run_main(stdin="hello\n", env={"ANTHROPIC_API_KEY": ""})
        self.assertEqual(code, 2)
        self.assertIn("No ANTHROPIC_API_KEY found", shown)


class OneAtATime(MainCase):
    """The conversation the watch starts runs one at a time, whoever starts
    it (robot.single): here the chat program, which is also what a child run
    is."""

    ENV = {"ANTHROPIC_API_KEY": "not-a-real-key", "ROBOT_WATCH_CHAT": "JustChat"}

    def setUp(self):
        super().setUp()
        self.save(JustChat={"text": "Greet the person.", "model": "claude-haiku-5-5",
                            "conversational": True},
                  Patrol={"text": "Walk the hall.", "model": "claude-haiku-5-5"})
        self.events = []
        case = self

        class Loader:  # no API library is loaded for a run that never begins
            def is_ready(self):
                return True

            def get(self):
                raise AssertionError("no client is asked for here")

        class Agent:  # stands in for the run itself
            fails = None

            def __init__(self, **options):
                case.events.append(("agent", options["settings"].name))

            def run(self):
                if self.fails:
                    raise self.fails
                case.events.append("ran")
                return "completed"

        self.Agent = Agent
        for patch in (mock.patch.object(main, "ClientLoader", Loader),
                      mock.patch.object(main, "load_dotenv", lambda *args, **kwargs: None),
                      mock.patch("robot.agent.Agent", Agent)):
            patch.start()
            self.addCleanup(patch.stop)

    def lock(self, note=""):
        case = self

        class Held:
            fd = 7

            def __init__(self):
                self.note = note

            def release(self):
                case.events.append("released")

        def take(datadir, name):
            self.events.append(("take", name))
            return Held()

        return mock.patch.object(main.single, "take", take)

    def test_a_second_run_of_it_does_not_start_and_a_waiting_parent_is_told(self):
        result = Path(self._tmp.name) / "result.json"
        with mock.patch.object(main.single, "take", lambda datadir, name: None):
            code, shown = self.run_main("-l", "JustChat", "--headless", "--result-file",
                                        str(result), env=self.ENV)
        self.assertEqual(code, 2)
        self.assertIn("error: 'JustChat' is already running, and only one conversation of it "
                      "runs at a time: this one was not started.", shown)
        self.assertEqual(self.events, [])
        saved = json.loads(result.read_text(encoding="utf-8"))
        self.assertEqual((saved["status"], saved["instruction"]), ("error", "JustChat"))
        self.assertIn("is already running", saved["error"])
        self.assertEqual(list(self.datadir.chats_dir.glob("*")), [])

    def test_a_run_holds_the_lock_from_before_it_begins_until_it_has_ended(self):
        with self.lock():
            code, _ = self.run_main("-l", "JustChat", "--headless", env=self.ENV)
        self.assertEqual(code, 0)
        self.assertEqual(self.events, [("take", "JustChat"), ("agent", "JustChat"), "ran",
                                       "released"])

    def test_a_run_that_breaks_gives_it_up_all_the_same(self):
        self.Agent.fails = RuntimeError("the run broke")
        with self.lock(), self.assertRaisesRegex(RuntimeError, "the run broke"):
            self.run_main("-l", "JustChat", "--headless", env=self.ENV)
        self.assertEqual(self.events, [("take", "JustChat"), ("agent", "JustChat"), "released"])

    def test_a_lock_that_could_not_be_had_is_said_and_the_run_goes_ahead(self):
        with self.lock(note="'JustChat' runs one at a time, but its lock could not be made."):
            code, shown = self.run_main("-l", "JustChat", "--headless", env=self.ENV)
        self.assertEqual(code, 0)
        self.assertIn("warning: 'JustChat' runs one at a time, but its lock could not be made.",
                      shown)
        self.assertIn("ran", self.events)

    def test_a_dry_run_is_no_run_and_asks_for_no_lock(self):
        with mock.patch.object(main.single, "take", lambda datadir, name: None):
            code, shown = self.run_main("-l", "JustChat", "--dry-run", env=self.ENV)
        self.assertEqual(code, 0)
        self.assertNotIn("is already running", shown)
        self.assertEqual(self.events, [("agent", "JustChat"), "ran"])

    def listening(self, granted=True):
        """A stand-in for the lock of the one conversation that listens."""
        case = self

        class Held:
            fd, note = 8, ""

            def release(self):
                case.events.append("no longer listening")

        def take_listening(datadir, name="", tries=None):
            self.events.append(("listen", name))
            return Held() if granted else None

        return mock.patch.object(main.single, "take_listening", take_listening)

    def at_a_terminal(self):
        """The chat listens only where a person is at a terminal."""
        return mock.patch("robot.console._isatty", lambda stream: True)

    def test_a_second_conversation_that_listens_does_not_start(self):
        # The owner's word, 2026-12-27: "refuse a second listening
        # conversation too". Whatever its instruction.
        self.save(Talk={"text": "Greet the person.", "model": "claude-haiku-5-5",
                        "conversational": True})
        result = Path(self._tmp.name) / "result.json"
        with self.lock(), self.listening(granted=False), self.at_a_terminal():
            code, shown = self.run_main("-l", "Talk", "--hands-free", "--result-file",
                                        str(result), env=self.ENV)
        self.assertEqual(code, 2)
        self.assertIn("error: A conversation is already listening, and only one conversation "
                      "listens at a time: this one was not started. Without Hands-free it can "
                      "start: it is then typed.", shown)
        # Nothing ran, and what it had taken for its instruction was given up.
        self.assertEqual(self.events, [("take", "Talk"), ("listen", "Talk"), "released"])
        self.assertIn("is already listening", json.loads(result.read_text("utf-8"))["error"])

    def test_the_one_that_listens_holds_that_lock_to_its_end_too(self):
        with self.lock(), self.listening(), self.at_a_terminal():
            code, _ = self.run_main("-l", "JustChat", "--hands-free", env=self.ENV)
        self.assertEqual(code, 0)
        self.assertEqual(self.events, [("take", "JustChat"), ("listen", "JustChat"),
                                       ("agent", "JustChat"), "ran", "released",
                                       "no longer listening"])

    def test_typed_or_a_single_task_it_asks_for_no_such_lock(self):
        with self.lock(), self.listening(granted=False), self.at_a_terminal():
            # A conversation without --hands-free, and a single task with it.
            self.assertEqual(self.run_main("-l", "JustChat", env=self.ENV)[0], 0)
            self.assertEqual(self.run_main("-l", "Patrol", "--hands-free", env=self.ENV)[0], 0)
        self.assertNotIn(("listen", "JustChat"), self.events)
        self.assertNotIn(("listen", "Patrol"), self.events)
        self.assertEqual(self.events.count("ran"), 2)

    def test_a_run_is_asked_again_before_its_microphone_is_opened(self):
        # Console._open_ear asks the run's own locks: here they are handed to
        # the console for the run, and taken back when it has ended.
        gates = []

        class Agent(self.Agent):
            def run(agent):
                gates.append(self.console_of_the_run.ear_gate)
                return super().run()

        real = main.Console

        def console(**options):
            self.console_of_the_run = real(**options)
            return self.console_of_the_run

        with self.lock(), mock.patch.object(main, "Console", console), \
                mock.patch("robot.agent.Agent", Agent):
            self.assertEqual(self.run_main("-l", "JustChat", "--headless", env=self.ENV)[0], 0)
        self.assertEqual(len(gates), 1)
        self.assertTrue(callable(gates[0]))
        self.assertIsNone(self.console_of_the_run.ear_gate)

    def test_another_instruction_and_a_typed_chat_lock_nothing(self):
        taken = []
        real = main.single.take

        def take(datadir, name):
            held = real(datadir, name)
            taken.append((name, held.fd))
            return held

        with mock.patch.object(main.single, "take", take):
            self.assertEqual(self.run_main("-l", "Patrol", "--headless", env=self.ENV)[0], 0)
            self.assertEqual(self.run_main(stdin="hello\n", env=self.ENV)[0], 0)
        self.assertEqual(taken, [("Patrol", None), ("", None)])
        self.assertFalse((self.root / "locks").exists())


class LitFromTheStart(MainCase):
    """A conversation that listens has the busy light on from the moment it
    has its place: before the API library is waited for and a run is made,
    which is seconds on a Pi (the owner's word, 2026-12-29: "the red led goes
    on the moment JustChat (or whatever instruction) starts running"). No pin
    is set: the light's switch is a stand-in, as are the library's loader, the
    two locks and the run, and what happens is written down in order."""

    ENV = {"ANTHROPIC_API_KEY": "not-a-real-key", "ROBOT_WATCH_CHAT": "JustChat"}
    LIT, OUT = ("light", True), ("light", False)
    PLACE = [("take", "JustChat"), ("listen", "JustChat")]
    GIVEN_UP = ["released", "no longer listening"]

    def setUp(self):
        super().setUp()
        self.save(JustChat={"text": "Greet the person.", "model": "claude-haiku-5-5",
                            "conversational": True},
                  Patrol={"text": "Walk the hall.", "model": "claude-haiku-5-5"})
        self.events = []
        self.answers = []    # what the light's switch says, in turn; "" once they run out
        self.listens = True  # whether the place of the one that listens can be had
        case = self

        class Loader:  # a library that is still loading when the run comes to it
            def is_ready(self):
                case.events.append("the library is waited for")
                return False

            def get(self):
                raise AssertionError("no client is asked for here")

        class Agent:  # stands in for the run itself
            fails = None
            cannot_be_made = None

            def __init__(self, **options):
                if self.cannot_be_made:
                    raise self.cannot_be_made
                self.console = options["console"]
                case.events.append("the run is made")

            def run(self):
                # What a run finds: whether the console says it is lit.
                case.events.append(("the run begins", self.console.shows_busy))
                if self.fails:
                    raise self.fails
                return "completed"

        class Held:
            note = ""

            def __init__(self, fd, word):
                self.fd, self.word = fd, word

            def release(self):
                case.events.append(self.word)

        def take(datadir, name):
            self.events.append(("take", name))
            return Held(7, "released")

        def take_listening(datadir, name="", tries=None):
            self.events.append(("listen", name))
            return Held(8, "no longer listening") if self.listens else None

        def switch(on):
            self.events.append(("light", on))
            return self.answers.pop(0) if self.answers else ""

        self.Agent = Agent
        for patch in (mock.patch.object(main, "ClientLoader", Loader),
                      mock.patch.object(main, "load_dotenv", lambda *args, **kwargs: None),
                      mock.patch("robot.agent.Agent", Agent),
                      mock.patch.object(main.single, "take", take),
                      mock.patch.object(main.single, "take_listening", take_listening),
                      mock.patch.object(main.light.BUSY, "switch", switch),
                      # The chat listens only where a person is at a terminal.
                      mock.patch("robot.console._isatty", lambda stream: True)):
            patch.start()
            self.addCleanup(patch.stop)

    def lights(self):
        return [event for event in self.events if event[0] == "light"]

    def test_it_is_lit_once_the_run_has_its_place_and_before_the_library_is_waited_for(self):
        code, shown = self.run_main("-l", "JustChat", "--hands-free", env=self.ENV)
        self.assertEqual(code, 0)
        self.assertEqual(self.events, self.PLACE + [
            self.LIT, "the library is waited for", "the run is made",
            ("the run begins", True),  # and is told that the light is on already
            self.OUT] + self.GIVEN_UP)
        self.assertIn("Starting up...", shown)

    def test_typed_as_a_single_task_or_unattended_nothing_is_lit(self):
        for words in (("-l", "JustChat"),                    # typed
                      ("-l", "Patrol", "--hands-free"),      # no conversation
                      ("-l", "JustChat", "--hands-free", "--headless")):  # nobody to hear
            with self.subTest(words=words):
                del self.events[:]
                self.assertEqual(self.run_main(*words, env=self.ENV)[0], 0)
                self.assertEqual(self.lights(), [])
                self.assertIn(("the run begins", False), self.events)

    def test_a_dry_run_is_no_run_and_lights_nothing(self):
        self.assertEqual(
            self.run_main("-l", "JustChat", "--hands-free", "--dry-run", env=self.ENV)[0], 0)
        self.assertEqual(self.lights(), [])
        self.assertNotIn(("listen", "JustChat"), self.events)

    def test_refused_its_place_it_is_never_lit(self):
        self.listens = False
        code, shown = self.run_main("-l", "JustChat", "--hands-free", env=self.ENV)
        self.assertEqual(code, 2)
        self.assertIn("is already listening", shown)
        self.assertEqual(self.events, self.PLACE + ["released"])

    def test_a_run_that_breaks_leaves_it_out_and_the_place_is_given_up_after(self):
        self.Agent.fails = RuntimeError("the run broke")
        with self.assertRaisesRegex(RuntimeError, "the run broke"):
            self.run_main("-l", "JustChat", "--hands-free", env=self.ENV)
        self.assertEqual(self.events[-3:], [self.OUT] + self.GIVEN_UP)

    def test_a_run_that_cannot_be_made_does_not_leave_it_on(self):
        self.Agent.cannot_be_made = RuntimeError("the library could not be loaded")
        with self.assertRaisesRegex(RuntimeError, "could not be loaded"):
            self.run_main("-l", "JustChat", "--hands-free", env=self.ENV)
        self.assertEqual(self.events, self.PLACE + [
            self.LIT, "the library is waited for", self.OUT] + self.GIVEN_UP)

    def test_a_light_that_cannot_be_switched_is_said_once_and_the_run_goes_ahead(self):
        self.answers = ["pinctrl: permission denied"]
        code, shown = self.run_main("-l", "JustChat", "--hands-free", env=self.ENV)
        self.assertEqual(code, 0)
        self.assertEqual(shown.count("The busy light cannot be switched"), 1)
        self.assertIn("warning: The busy light cannot be switched (pinctrl: permission "
                      "denied). The run goes on without it.", shown)
        self.assertIn(("the run begins", True), self.events)

    def test_only_the_run_that_holds_the_place_of_the_one_that_listens_is_lit(self):
        # The light is that run's own (robot.single), and no other's to switch.
        from types import SimpleNamespace

        for listens, convo, box, dry_run, lit in (
                (True, True, True, False, True),
                (False, True, True, False, False),  # it began typed: the box was ticked since
                (True, False, True, False, False),  # a single task that asked something aloud
                (True, True, False, False, False),  # the box was cleared since
                (True, True, True, True, False)):   # a dry run is no run
            with self.subTest(listens=listens, convo=convo, box=box, dry_run=dry_run):
                del self.events[:]
                console, _ = piped_console("")
                console.hands_free = box
                settings = instructions.RunSettings(name="Talk", text="x", conversational=convo)
                with main.lit_from_the_start(console, settings, SimpleNamespace(listens=listens),
                                             dry_run=dry_run):
                    self.assertEqual(console.shows_busy, lit)
                    self.assertEqual(self.events, [self.LIT] if lit else [])
                self.assertFalse(console.shows_busy)
                self.assertEqual(self.events, [self.LIT, self.OUT] if lit else [])


if __name__ == "__main__":
    unittest.main()
