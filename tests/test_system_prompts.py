"""Named system prompts: the files, the tool, a run, and the two windows."""

import tempfile
import unittest
from pathlib import Path

from robot import instructions, memory, prompts, system_prompts
from robot.agent import Agent
from robot.datastore import DataDir
from robot.instructions import RunSettings
from robot.meta import MANAGE_SYSTEM_PROMPTS_TOOL, manage_instructions
from robot.skills import SkillStore, manage_skills
from robot.system_prompts import manage_system_prompts
from tests.fakes import FakeClient, piped_console, reply, text_block, tool_use
from tests.tui_fakes import AppCase, Check, FakeScreen, typed

PIRATE = "You are a pirate.\n\nBegin every reply with ARRR."


class PromptsCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.datadir = DataDir(Path(self._tmp.name) / "data")
        self.datadir.ensure()
        self.root = self.datadir.prompts_dir

    def library(self, **entries):
        library = instructions.load_instructions(self.datadir)
        library.update(entries)
        instructions.save_instructions(self.datadir, library)

    def entry(self, name):
        return instructions.load_instructions(self.datadir)[name]


class Names(unittest.TestCase):
    def test_what_will_do_as_a_name(self):
        for name in ("Pirate", "night watch", "a", "A-1_b", "9 lives", "x" * 40, ""):
            self.assertEqual(system_prompts.name_problem(name), "", name)

    def test_what_will_not(self):
        for name in ("x" * 41, " lead", "trail ", "a/b", "../up", "a.b", "-dash", "ä", "a\nb"):
            self.assertIn("1 to 40 letters", system_prompts.name_problem(name), name)
        for name in ("default", "Default", "CON", "nul", "com1", "LPT9"):
            self.assertIn("cannot be a system prompt's name",
                          system_prompts.name_problem(name), name)
        self.assertIn("must be text", system_prompts.name_problem(3))

    def test_the_prompt_an_entry_names(self):
        self.assertEqual(system_prompts.prompt_of({"system_prompt": "Pirate"}), "Pirate")
        for entry in ({}, {"system_prompt": ""}, {"system_prompt": None},
                      {"system_prompt": 7}, {"system_prompt": "../up"}, "text only", None):
            self.assertEqual(system_prompts.prompt_of(entry), "")

    def test_the_built_in_one_is_called_default(self):
        self.assertEqual(system_prompts.label(""), "Default")
        self.assertEqual(system_prompts.label("Pirate"), "Pirate")


class Files(PromptsCase):
    def test_with_no_folder_there_are_no_prompts(self):
        self.assertFalse(self.root.exists())
        self.assertEqual(system_prompts.names(self.root), [])
        self.assertEqual(system_prompts.find(self.root, "Pirate"), "")
        self.assertEqual(system_prompts.versions(self.root, "Pirate"), [])

    def test_a_written_prompt_is_one_file_and_is_read_back(self):
        self.assertEqual(system_prompts.write(self.root, "Pirate", "  " + PIRATE + "\n\n"),
                         "Pirate")
        self.assertEqual((self.root / "Pirate.md").read_bytes(),
                         (PIRATE + "\n").encode("utf-8"))
        self.assertEqual(system_prompts.read(self.root, "Pirate"), PIRATE + "\n")
        self.assertEqual(system_prompts.names(self.root), ["Pirate"])

    def test_the_list_is_in_order_and_holds_only_prompts(self):
        for name in ("zebra", "Apple", "mango"):
            system_prompts.write(self.root, name, "x")
        (self.root / "notes.txt").write_text("not a prompt", encoding="utf-8")
        (self.root / "bad name!.md").write_text("nor this", encoding="utf-8")
        system_prompts.write(self.root, "zebra", "y")  # makes the versions folder
        self.assertEqual(system_prompts.names(self.root), ["Apple", "mango", "zebra"])

    def test_capitals_make_no_difference_to_a_name(self):
        system_prompts.write(self.root, "Pirate", "one")
        self.assertEqual(system_prompts.find(self.root, "PIRATE"), "Pirate")
        self.assertEqual(system_prompts.read(self.root, "pirate"), "one\n")
        self.assertEqual(system_prompts.write(self.root, "pirate", "two"), "Pirate")
        self.assertEqual(system_prompts.names(self.root), ["Pirate"])

    def test_a_prompt_that_is_not_there_cannot_be_read(self):
        with self.assertRaises(ValueError) as raised:
            system_prompts.read(self.root, "Ghost")
        self.assertIn("there is no system prompt named 'Ghost'", str(raised.exception))

    def test_an_empty_text_or_a_bad_name_is_not_written(self):
        for name, text in (("Pirate", "  \n"), ("Pirate", ""), ("a/b", "x"), ("", "x"),
                           ("default", "x")):
            with self.assertRaises(ValueError):
                system_prompts.write(self.root, name, text)
        self.assertEqual(system_prompts.names(self.root), [])

    def test_the_text_before_a_change_is_kept(self):
        system_prompts.write(self.root, "Pirate", "one")
        self.assertEqual(system_prompts.versions(self.root, "Pirate"), [])
        system_prompts.write(self.root, "Pirate", "two")
        system_prompts.write(self.root, "Pirate", "three")
        kept = system_prompts.versions(self.root, "Pirate")
        self.assertEqual([path.read_text(encoding="utf-8") for path in kept],
                         ["one\n", "two\n"])
        self.assertTrue(all(path.parent.name == "versions" for path in kept))

    def test_the_same_text_again_keeps_nothing(self):
        system_prompts.write(self.root, "Pirate", "one")
        system_prompts.write(self.root, "Pirate", " one \n")
        self.assertEqual(system_prompts.versions(self.root, "Pirate"), [])

    def test_only_the_newest_twenty_are_kept(self):
        for count in range(25):
            system_prompts.write(self.root, "Pirate", f"text {count}")
        kept = system_prompts.versions(self.root, "Pirate")
        self.assertEqual(len(kept), system_prompts.KEPT_VERSIONS)
        self.assertEqual(kept[0].read_text(encoding="utf-8"), "text 4\n")
        self.assertEqual(kept[-1].read_text(encoding="utf-8"), "text 23\n")

    def test_one_prompts_versions_are_not_anothers(self):
        for name in ("Pirate", "Pirate 2"):
            system_prompts.write(self.root, name, "one")
            system_prompts.write(self.root, name, "two")
        self.assertEqual(len(system_prompts.versions(self.root, "Pirate")), 1)
        self.assertEqual(len(system_prompts.versions(self.root, "Pirate 2")), 1)

    def test_a_deleted_prompt_leaves_its_text_behind(self):
        system_prompts.write(self.root, "Pirate", "one")
        self.assertTrue(system_prompts.delete(self.root, "PIRATE"))
        self.assertEqual(system_prompts.names(self.root), [])
        kept = system_prompts.versions(self.root, "Pirate")
        self.assertEqual([path.read_text(encoding="utf-8") for path in kept], ["one\n"])
        self.assertFalse(system_prompts.delete(self.root, "Pirate"))

    def test_who_uses_which(self):
        library = {"B": {"system_prompt": "Pirate"}, "a": {"system_prompt": "pirate"},
                   "C": {"text": "x"}, "D": {"system_prompt": ""}, "E": "only text"}
        self.assertEqual(system_prompts.users(library, "Pirate"), ["a", "B"])
        self.assertEqual(system_prompts.users(library, ""), ["C", "D", "E"])
        self.assertEqual(system_prompts.users(library, "Ghost"), [])

    def test_words(self):
        self.assertEqual(system_prompts.words("one"), "1 word")
        self.assertEqual(system_prompts.words("a b  c\nd"), "4 words")
        self.assertEqual(system_prompts.words(""), "0 words")


class TheBuiltInPrompt(unittest.TestCase):
    def test_a_run_without_a_prompt_of_its_own_is_sent_what_it_always_was(self):
        for conversational in (True, False):
            self.assertEqual(prompts.base_system_prompt(conversational),
                             prompts.default_text(conversational))
            self.assertEqual(prompts.base_system_prompt(conversational, ""),
                             prompts.default_text(conversational))
            self.assertEqual(prompts.base_system_prompt(conversational, "  \n"),
                             prompts.default_text(conversational))
        self.assertNotEqual(prompts.default_text(True), prompts.default_text(False))

    def test_a_named_prompt_takes_the_whole_of_its_place(self):
        for conversational in (True, False):
            self.assertEqual(prompts.base_system_prompt(conversational, PIRATE + "\n"), PIRATE)

    def test_who_the_robot_is_told_it_is(self):
        self.assertEqual(prompts.character(), prompts.default_text(True).split("\n\n")[0])
        self.assertEqual(prompts.character(PIRATE), "You are a pirate.")
        self.assertEqual(prompts.character("  \n"), prompts.character())


class Tool(PromptsCase):
    def call(self, own="", conversational=True, **params):
        return manage_system_prompts(self.datadir, own, params, conversational)

    def test_an_unknown_action_is_refused(self):
        self.assertEqual(self.call(action="rename"),
                         "Error: 'action' must be one of list, read, create, update, copy, "
                         "delete.")
        self.assertIn("Error: the tool takes an object",
                      manage_system_prompts(self.datadir, "", "list"))

    def test_the_list_names_each_prompt_its_size_and_its_users(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        system_prompts.write(self.root, "Spare", "x")
        self.library(Talk={"text": "Hi", "system_prompt": "Pirate"}, Plain={"text": "x"})
        size = system_prompts.words(prompts.default_text(True))
        self.assertEqual(self.call(action="list", own="Pirate").splitlines(), [
            "System prompts:",
            f"- Default (built in, {size}, as a conversation is sent it): used by every "
            "instruction that names no other (1 now)",
            "- Pirate (9 words): used by Talk  <- this run's",
            "- Spare (1 word): used by no instruction"])
        self.assertIn("as a single task run is sent it): used by every instruction that "
                      "names no other (1 now)  <- this run's",
                      self.call(action="list", conversational=False))

    def test_read_gives_a_prompts_text(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        self.assertEqual(self.call(action="read", name="pirate"),
                         f"System prompt 'Pirate' (9 words):\n\n{PIRATE}")

    def test_read_with_no_name_is_the_runs_own(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        self.assertTrue(self.call(action="read", own="Pirate").startswith(
            "System prompt 'Pirate' (9 words):"))
        self.assertTrue(self.call(action="read").startswith("System prompt 'Default' ("))

    def test_default_reads_the_built_in_prompt_of_this_kind_of_run(self):
        for conversational in (True, False):
            shown = self.call(action="read", name="Default", conversational=conversational)
            self.assertTrue(shown.endswith(prompts.default_text(conversational)))
            self.assertIn(system_prompts.default_form(conversational) + "):", shown)

    def test_reading_one_that_is_not_there(self):
        self.assertEqual(self.call(action="read", name="Ghost"),
                         "Error: there is no system prompt named 'Ghost'.")

    def test_create(self):
        self.assertEqual(
            self.call(action="create", name=" Pirate ", content=PIRATE),
            "System prompt 'Pirate' created (9 words). An instruction is sent it once its "
            "system_prompt is set to that name (manage_instructions).")
        self.assertEqual(system_prompts.read(self.root, "Pirate"), PIRATE + "\n")

    def test_create_does_not_replace(self):
        system_prompts.write(self.root, "Pirate", "one")
        self.assertEqual(self.call(action="create", name="pirate", content="two"),
                         "Error: there is a system prompt named 'Pirate' already. Use update "
                         "to replace its text.")
        self.assertEqual(system_prompts.read(self.root, "Pirate"), "one\n")

    def test_create_and_update_need_a_name_and_a_text(self):
        self.assertEqual(self.call(action="create", content="x"),
                         "Error: 'name' is required for create.")
        for content in (None, "", "  ", 5):
            self.assertEqual(self.call(action="create", name="Pirate", content=content),
                             "Error: 'content' is required for create: the prompt's whole "
                             "text.")
        self.assertIn("1 to 40 letters", self.call(action="create", name="a/b", content="x"))
        self.assertEqual(self.call(action="create", name=5, content="x"),
                         "Error: 'name' must be a string.")
        self.assertEqual(system_prompts.names(self.root), [])

    def test_update_replaces_the_text_and_keeps_the_old_one(self):
        system_prompts.write(self.root, "Pirate", "one")
        self.assertEqual(
            self.call(action="update", name="Pirate", content="two words"),
            "System prompt 'Pirate' updated (2 words); the text it had is kept among its "
            "earlier ones. It reaches the next run of each instruction that names it.")
        self.assertEqual(system_prompts.read(self.root, "Pirate"), "two words\n")
        self.assertEqual(len(system_prompts.versions(self.root, "Pirate")), 1)

    def test_updating_the_runs_own_prompt_says_that_this_run_keeps_its_text(self):
        system_prompts.write(self.root, "Pirate", "one")
        self.assertTrue(self.call(action="update", name="Pirate", content="two",
                                  own="pirate").endswith(
            "that names it: this run keeps the text it started with."))

    def test_update_does_not_create(self):
        self.assertEqual(self.call(action="update", name="Ghost", content="x"),
                         "Error: there is no system prompt named 'Ghost'. Use create to make "
                         "it.")

    def test_the_built_in_prompt_cannot_be_changed_or_deleted(self):
        for params in ({"action": "update", "name": "default", "content": "x"},
                       {"action": "create", "name": "Default", "content": "x"},
                       {"action": "delete", "name": "DEFAULT"},
                       {"action": "delete", "name": ""}):
            self.assertEqual(self.call(**params),
                             "Error: the built-in prompt cannot be changed or deleted. Copy "
                             "it (action copy, name 'default', new_name ...) and change the "
                             "copy.")
        self.assertEqual(system_prompts.names(self.root), [])

    def test_copy_from_the_built_in_prompt(self):
        for conversational, name in ((True, "Chatty"), (False, "Worker")):
            self.assertEqual(
                self.call(action="copy", name="default", new_name=name,
                          conversational=conversational),
                f"System prompt '{name}' created as a copy of 'Default'. An instruction is "
                "sent it once its system_prompt is set to that name (manage_instructions).")
            self.assertEqual(system_prompts.read(self.root, name),
                             prompts.default_text(conversational) + "\n")

    def test_copy_with_no_name_copies_the_runs_own(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        self.assertIn("as a copy of 'Pirate'",
                      self.call(action="copy", new_name="Second", own="Pirate"))
        self.assertEqual(system_prompts.read(self.root, "Second"), PIRATE + "\n")

    def test_copy_needs_a_new_name_that_is_free(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        self.assertEqual(self.call(action="copy", name="Pirate"),
                         "Error: 'new_name' is required for copy, and cannot be the built-in "
                         "prompt.")
        self.assertIn("cannot be the built-in prompt",
                      self.call(action="copy", name="Pirate", new_name="default"))
        self.assertEqual(self.call(action="copy", name="Pirate", new_name="pirate"),
                         "Error: there is a system prompt named 'Pirate' already.")
        self.assertEqual(self.call(action="copy", name="Ghost", new_name="X"),
                         "Error: there is no system prompt named 'Ghost'.")
        self.assertIn("1 to 40 letters", self.call(action="copy", name="Pirate",
                                                   new_name="a/b"))
        self.assertEqual(system_prompts.names(self.root), ["Pirate"])

    def test_delete_says_who_is_left_naming_it(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        self.library(Talk={"text": "Hi", "system_prompt": "Pirate"})
        self.assertEqual(
            self.call(action="delete", name="pirate"),
            "System prompt 'Pirate' deleted; the text it had is kept among its earlier "
            "ones. Talk still name it and will be sent the built-in prompt, with a warning "
            "at each run, until given another.")
        self.assertEqual(system_prompts.names(self.root), [])
        self.assertEqual(len(system_prompts.versions(self.root, "Pirate")), 1)
        self.assertEqual(self.call(action="delete", name="Pirate"),
                         "Error: there is no system prompt named 'Pirate'.")

    def test_a_prompt_nobody_names_is_just_deleted(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        self.assertEqual(self.call(action="delete", name="Pirate"),
                         "System prompt 'Pirate' deleted; the text it had is kept among its "
                         "earlier ones.")

    def test_the_tools_schema_offers_what_the_code_does(self):
        schema = MANAGE_SYSTEM_PROMPTS_TOOL["input_schema"]
        self.assertEqual(schema["properties"]["action"]["enum"], list(system_prompts.ACTIONS))
        self.assertEqual(sorted(schema["properties"]), ["action", "content", "name",
                                                        "new_name"])


class Settings(PromptsCase):
    def test_an_entry_carries_its_prompt_into_the_runs_settings(self):
        settings, warnings = instructions.settings_from_entry(
            "Talk", {"text": "Hi", "system_prompt": "Pirate"})
        self.assertEqual((settings.system_prompt, warnings), ("Pirate", []))

    def test_an_entry_without_one_has_the_built_in_prompt(self):
        for entry in ({"text": "Hi"}, {"text": "Hi", "system_prompt": ""},
                      {"text": "Hi", "system_prompt": None}, {"text": "Hi", "system_prompt": 4}):
            settings, warnings = instructions.settings_from_entry("Talk", entry)
            self.assertEqual((settings.system_prompt, warnings), ("", []))

    def test_a_name_that_will_not_do_is_a_warning_and_the_built_in_prompt(self):
        settings, warnings = instructions.settings_from_entry(
            "Talk", {"text": "Hi", "system_prompt": "../up"})
        self.assertEqual(settings.system_prompt, "")
        self.assertEqual(len(warnings), 1)
        self.assertTrue(warnings[0].endswith("This run uses the built-in system prompt."))

    def test_a_listing_says_which_prompt(self):
        self.assertIn("[convo, prompt: Pirate]", instructions.describe(
            "Talk", {"text": "Hi", "conversational": True, "system_prompt": "Pirate"}))
        self.assertNotIn("prompt", instructions.describe("Talk", {"text": "Hi"}))


class ManageInstructions(PromptsCase):
    def setUp(self):
        super().setUp()
        self.running = RunSettings(name="Patrol", model="claude-haiku-5-5")
        system_prompts.write(self.root, "Pirate", PIRATE)

    def call(self, **params):
        return manage_instructions(self.datadir, self.running, params)

    def test_create_gives_an_instruction_a_prompt_there_is(self):
        self.assertEqual(self.call(action="create", name="Talk", text="Hi",
                                   system_prompt="pirate"),
                         "Instruction 'Talk' created successfully.")
        self.assertEqual(self.entry("Talk")["system_prompt"], "Pirate")

    def test_an_instruction_made_without_one_has_no_such_key(self):
        self.call(action="create", name="Talk", text="Hi")
        self.call(action="create", name="Other", text="Hi", system_prompt="default")
        self.assertNotIn("system_prompt", self.entry("Talk"))
        self.assertNotIn("system_prompt", self.entry("Other"))

    def test_a_prompt_there_is_none_of_is_refused(self):
        for action in ("create", "update"):
            self.library(Talk={"text": "Hi"}) if action == "update" else None
            self.assertEqual(
                self.call(action=action, name="Talk", text="Hi", system_prompt="Ghost"),
                "Error: there is no system prompt named 'Ghost'. Make it first "
                "(manage_system_prompts, action create), or give 'default' for the built-in "
                "one.")
        self.assertNotIn("system_prompt", self.entry("Talk"))
        self.assertIn("1 to 40 letters",
                      self.call(action="update", name="Talk", system_prompt="a/b"))
        self.assertEqual(self.call(action="update", name="Talk", system_prompt=5),
                         "Error: 'system_prompt' must be a string.")

    def test_update_gives_one_and_takes_it_away_again(self):
        self.library(Talk={"text": "Hi", "notes": "keep me"})
        self.assertEqual(self.call(action="update", name="Talk", system_prompt="Pirate"),
                         "Instruction 'Talk' updated successfully.")
        self.assertEqual(self.entry("Talk")["system_prompt"], "Pirate")
        self.call(action="update", name="Talk", notes="other")
        self.assertEqual(self.entry("Talk")["system_prompt"], "Pirate")
        for word in ("default", ""):
            self.library(Talk={"text": "Hi", "system_prompt": "Pirate"})
            self.assertEqual(self.call(action="update", name="Talk", system_prompt=word),
                             "Instruction 'Talk' updated successfully.")
            self.assertNotIn("system_prompt", self.entry("Talk"))

    def test_read_shows_it(self):
        self.library(Talk={"text": "Hi", "system_prompt": "Pirate"}, Plain={"text": "x"})
        self.assertIn('"system_prompt": "Pirate"', self.call(action="read", name="Talk"))
        self.assertIn('"system_prompt": ""', self.call(action="read", name="Plain"))


class ARun(PromptsCase):
    def make(self, script=None, **settings):
        self.console, self.out = piped_console("")
        self.client = FakeClient(script or [reply(text_block("ok"))])
        settings.setdefault("text", "do the task")
        store = SkillStore(self.datadir.skills_dir)
        store.load()
        return Agent(settings=RunSettings(**settings), console=self.console,
                     datadir=self.datadir, get_client=lambda: self.client, skills=store)

    def system(self, request=0):
        return self.client.requests[request]["system"]

    def test_a_run_is_sent_its_instructions_prompt_in_the_built_in_ones_place(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        for conversational in (False, True):
            made = self.make([reply(text_block("ok"))], system_prompt="Pirate",
                             conversational=conversational)
            if conversational:
                self.console, self.out = piped_console("\n")
                made.console = self.console
            made.run()
            self.assertEqual(self.system()[0]["text"], PIRATE)
            self.assertEqual(made.prompt_name, "Pirate")
            self.assertNotIn("Otto", self.system()[0]["text"])

    def test_a_run_without_one_is_sent_the_built_in_prompt(self):
        made = self.make()
        made.run()
        self.assertEqual(self.system()[0]["text"], prompts.default_text(False))
        self.assertEqual(made.prompt_name, "")
        self.assertNotIn("could not be used", self.out.getvalue())

    def test_the_run_paragraph_and_the_skills_follow_a_named_prompt_too(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        store = SkillStore(self.datadir.skills_dir)
        store.load()
        manage_skills(store, {"action": "create", "name": "knots", "mode": "enabled",
                              "content": "Tie a bowline."})
        made = self.make(system_prompt="Pirate", name="Talk")
        made.run()
        first = self.system()[0]["text"]
        self.assertTrue(first.startswith(PIRATE + "\n"))
        self.assertIn("Tie a bowline.", first)
        self.assertIn('the saved instruction named "Talk"', " ".join(
            self.system()[1]["text"].split()))

    def test_a_prompt_that_is_gone_is_a_warning_and_the_built_in_one(self):
        made = self.make(system_prompt="Vanished")
        self.assertEqual(made.run(), "completed")
        self.assertEqual(self.system()[0]["text"], prompts.default_text(False))
        self.assertEqual(made.prompt_name, "")
        self.assertIn("The system prompt 'Vanished' could not be used: there is no system "
                      "prompt named 'Vanished'. This run uses the built-in one.",
                      " ".join(self.out.getvalue().split()))

    def test_an_empty_file_is_a_warning_too(self):
        self.root.mkdir(parents=True)
        (self.root / "Blank.md").write_text("  \n", encoding="utf-8")
        made = self.make(system_prompt="Blank")
        made.run()
        self.assertEqual(self.system()[0]["text"], prompts.default_text(False))
        self.assertIn("The system prompt 'Blank' is empty.", self.out.getvalue())

    def test_a_change_made_during_a_run_does_not_reach_it(self):
        system_prompts.write(self.root, "Pirate", PIRATE)
        made = self.make([
            reply(tool_use("manage_system_prompts",
                           {"action": "update", "name": "Pirate", "content": "Be a parrot."})),
            reply(text_block("done"))], system_prompt="Pirate", meta=True)
        made.run()
        self.assertEqual(system_prompts.read(self.root, "Pirate"), "Be a parrot.\n")
        self.assertEqual(self.system(0)[0]["text"], self.system(1)[0]["text"])
        self.assertTrue(self.system(1)[0]["text"].startswith(PIRATE))
        result = self.client.requests[1]["messages"][-1]["content"][0]["content"]
        self.assertIn("this run keeps the text it started with", str(result))

    def test_the_tool_reads_the_built_in_prompt_as_this_run_was_sent_it(self):
        made = self.make([
            reply(tool_use("manage_system_prompts", {"action": "read"})),
            reply(text_block("done"))], meta=True)
        made.run()
        result = str(self.client.requests[1]["messages"][-1]["content"][0]["content"])
        self.assertIn("System prompt 'Default' (", result)
        self.assertIn("This is a single task run.", result)

    def test_a_blocked_tool_is_not_offered(self):
        made = self.make(meta=True, blocked_tools=["manage_system_prompts"])
        made.run()
        offered = [tool["name"] for tool in self.client.requests[0]["tools"]]
        self.assertNotIn("manage_system_prompts", offered)
        self.assertIn("manage_memories", offered)


class Remembering(PromptsCase):
    def test_a_noted_run_carries_its_prompts_name(self):
        store = memory.Store(self.datadir)
        self.assertNotIn("prompt", store.begin("a.txt", 1))
        self.assertEqual(store.begin("b.txt", 2, prompt="Pirate")["prompt"], "Pirate")

    def test_the_keeper_is_told_who_that_run_was_told_it_is(self):
        store = memory.Store(self.datadir)
        system, _ = memory.request_texts(store, "you> hello", None or _NOON, _NOON,
                                         character="You are a pirate.")
        self.assertIn("This is how the robot is told who it is:\n\nYou are a pirate.\n",
                      system)
        self.assertNotIn("Otto", system)
        system, _ = memory.request_texts(store, "you> hello", _NOON, _NOON)
        self.assertIn(prompts.character(), system)


import datetime  # noqa: E402

_NOON = datetime.datetime(2026, 11, 30, 12, 0)


# ---- the interface -----------------------------------------------------------


class WindowCase(AppCase):
    """Two named prompts; the instruction Talk names Pirate."""

    def setUp(self):
        super().setUp()
        self.root = self.datadir.prompts_dir
        system_prompts.write(self.root, "Pirate", PIRATE)
        system_prompts.write(self.root, "Spare", "A spare prompt.")
        self.library(Talk={"text": "Hi", "system_prompt": "Pirate", "conversational": True},
                     Plain={"text": "x"})

    def shows(self, *texts):
        def check(screen):
            for text in texts:
                self.assertIsNotNone(screen.find(text), f"{text!r} is not on screen:\n"
                                     + screen.text())
        return Check(check)

    def lacks(self, *texts):
        def check(screen):
            for text in texts:
                self.assertIsNone(screen.find(text), f"{text!r} is on screen:\n" + screen.text())
        return Check(check)

    def using(self, name):
        self.make_app()
        self.app.instruction = name


class TheWindow(WindowCase):
    def window(self, *script):
        return self.drive("f7", *script)

    def test_f7_opens_it_on_the_built_in_prompt(self):
        self.window(self.shows(
            "System Prompts: Default", "|Default", "|Pirate", "|Spare",
            "Used by: all that name no other (2 now)",
            "Built in (conversation form), 335 words.",
            "Your name is Otto.", "[ New ]", "[ Edit ]", "[ Copy ]", "[ Delete ]"))

    def test_the_built_in_prompt_is_shown_as_the_instruction_in_use_is_sent_it(self):
        self.using("Plain")
        self.window(self.shows("Built in (single task form), "))

    def test_it_opens_on_the_prompt_of_the_instruction_in_use(self):
        self.using("Talk")
        self.window(self.shows("System Prompts: Pirate", "Used by: Talk",
                               "9 words. Earlier texts kept: 0.", "You are a pirate."),
                    self.lacks("Your name is Otto."))

    def test_a_prompt_whose_file_is_gone_is_listed_and_says_so(self):
        self.library(Lost={"text": "x", "system_prompt": "Vanished"})
        self.using("Lost")
        self.window(self.shows("System Prompts: Vanished", "|Vanished", "Used by: Lost",
                               "Its file is gone"),
                    "alt+y", self.shows("there is nothing to copy"), "enter",
                    "alt+d", self.shows("This prompt's file is gone already."), "enter")

    def test_moving_down_shows_each_prompt(self):
        self.window("down", self.shows("System Prompts: Pirate", "Used by: Talk"),
                    "down", self.shows("System Prompts: Spare", "Used by: no instruction",
                                       "A spare prompt."))

    def test_the_built_in_prompt_cannot_be_edited_or_deleted(self):
        self.window("alt+e", self.shows("The built-in prompt cannot be changed."), "enter",
                    "alt+d", self.shows("The built-in prompt cannot be deleted."), "enter")
        self.assertEqual(system_prompts.names(self.root), ["Pirate", "Spare"])

    def test_new_starts_from_the_built_in_text(self):
        self.using("Plain")
        self.window("alt+n", self.shows("Name of the new system prompt"), typed("Brief"),
                    "alt+o", self.shows("System prompt 'Brief'", "This is a single task run.",
                                        "Replaces the built-in prompt, from the next run."),
                    "ctrl+end", typed(" Be brief."), "alt+o",
                    self.shows("System Prompts: Brief", "Saved the system prompt 'Brief'.",
                               "Used by: no instruction"))
        self.assertEqual(system_prompts.read(self.root, "Brief"),
                         prompts.default_text(False) + " Be brief.\n")

    def test_a_new_one_given_up_is_not_made(self):
        self.window("alt+n", typed("Brief"), "alt+o", "esc",
                    self.shows("System Prompts: Default"))
        self.window("alt+n", "esc")
        self.assertEqual(system_prompts.names(self.root), ["Pirate", "Spare"])

    def test_a_name_that_will_not_do_or_is_taken_is_refused(self):
        self.window("alt+n", typed("a/b"), "alt+o", self.shows("1 to 40 letters"), "enter",
                    "alt+n", typed("pirate"), "alt+o",
                    self.shows("There is a system prompt named 'Pirate' already."), "enter",
                    "alt+n", typed("default"), "alt+o",
                    self.shows("cannot be a system prompt's name"), "enter")
        self.assertEqual(system_prompts.names(self.root), ["Pirate", "Spare"])

    def test_edit_changes_a_prompt_and_keeps_the_text_it_had(self):
        self.window("down", "alt+e", self.shows("System prompt 'Pirate'"), "ctrl+end",
                    typed(" Loudly."), "alt+o",
                    self.shows("Saved the system prompt 'Pirate'.",
                               "Earlier texts kept: 1."))
        self.assertEqual(system_prompts.read(self.root, "Pirate"), PIRATE + " Loudly.\n")
        kept = system_prompts.versions(self.root, "Pirate")
        self.assertEqual(kept[0].read_text(encoding="utf-8"), PIRATE + "\n")

    def test_an_edit_given_up_or_unchanged_writes_nothing(self):
        self.window("down", "alt+e", "esc", "alt+e", "alt+o",
                    self.shows("Earlier texts kept: 0."))
        self.assertEqual(system_prompts.read(self.root, "Pirate"), PIRATE + "\n")

    def test_a_prompt_cannot_be_emptied(self):
        self.window("down", "down", "alt+e", ["backspace"] * 15, "alt+o",
                    self.shows("A system prompt cannot be empty."), "enter")
        self.assertEqual(system_prompts.read(self.root, "Spare"), "A spare prompt.\n")

    def test_copy_makes_a_second_prompt_with_the_same_text(self):
        self.window("down", "alt+y", self.shows("Name of the copy"), typed("Parrot"), "alt+o",
                    self.shows("System Prompts: Parrot", "Copied 'Pirate' to 'Parrot'.",
                               "You are a pirate."))
        self.assertEqual(system_prompts.read(self.root, "Parrot"), PIRATE + "\n")

    def test_copy_of_the_built_in_prompt(self):
        self.window("alt+y", typed("Mine"), "alt+o", self.shows("Copied 'Default' to 'Mine'."))
        self.assertEqual(system_prompts.read(self.root, "Mine"),
                         prompts.default_text(True) + "\n")

    def test_delete_names_who_loses_it_and_keeps_the_text(self):
        self.window("down", "alt+d",
                    self.shows("Delete the system prompt 'Pirate'?",
                               "Talk will be sent the built-in", "prompt instead"), "y",
                    self.shows("Deleted the system prompt 'Pirate'.",
                               "System Prompts: Default"), self.lacks("|Pirate"))
        self.assertEqual(system_prompts.names(self.root), ["Spare"])
        self.assertEqual(len(system_prompts.versions(self.root, "Pirate")), 1)

    def test_a_no_deletes_nothing(self):
        self.window("down", "alt+d", "n", self.shows("System Prompts: Pirate"))
        self.assertEqual(system_prompts.names(self.root), ["Pirate", "Spare"])

    def test_escape_closes_it(self):
        self.window("esc", self.lacks("System Prompts"), self.shows("[ START ]"))

    def test_the_top_line_names_the_prompt_of_the_instruction_in_use(self):
        self.make_app(instruction="Talk")
        self.drive(self.shows("prompt: Pirate"))


class TheButton(WindowCase):
    """The main window's Prompts button, which needs 81 columns."""

    def sized(self, cols):
        self.screen = FakeScreen(24, cols)

    def press(self):
        """Tab from Instruction (where the focus starts) to Prompts, and Enter."""
        return ["tab", "tab", "tab", "enter"]

    def test_a_wide_window_has_the_button_and_it_opens_the_window(self):
        self.sized(100)
        self.drive(self.shows("[ Memories ] [ Prompts ]", "[ Help ]", "[ Quit ]"),
                   self.press(), self.shows("System Prompts: Default"), "esc",
                   self.lacks("System Prompts"), self.shows("[ Prompts ]"))

    def test_the_button_is_where_a_click_looks_for_it(self):
        self.sized(100)
        self.drive(self.shows("[ Prompts ]"))
        y, x = self.screen.find("[ Prompts ]")
        self.assertTrue(self.app.main.prompts.contains(y, x))
        self.assertTrue(self.app.main.prompts.can_focus())

    def test_at_eighty_columns_there_is_no_room_and_f7_still_works(self):
        self.drive(self.shows("[ Memories ]", "[ Help ]", "[ Quit ]"),
                   self.lacks("[ Prompts ]"), "f7", self.shows("System Prompts: Default"))
        self.assertFalse(self.app.main.prompts.can_focus())

    def test_from_eighty_one_columns_help_gives_up_its_place_to_it(self):
        for cols, help_shows in ((81, False), (89, False), (90, True)):
            self.sized(cols)
            self.app = None
            wanted = ["[ Prompts ]", "[ Quit ]", "F1 Help"] + (["[ Help ]"] if help_shows
                                                              else [])
            self.drive(self.shows(*wanted),
                       self.shows() if help_shows else self.lacks("[ Help ]"))
            y, x = self.screen.find("[ Prompts ]")
            self.assertEqual(self.screen.line(y)[x + 11], " ", cols)

    def test_it_has_no_alt_letter_of_its_own(self):
        self.sized(100)
        self.drive(self.shows("[ Prompts ]"))
        self.assertEqual(self.app.main.prompts.hotkey, "")


class TheEditor(WindowCase):
    def editor(self, *script):
        return self.drive("f4", *script)

    def test_the_form_shows_each_instructions_prompt(self):
        self.editor(self.shows("Prompt: [Default"), "t", self.shows("Name: Talk",
                                                                    "Prompt: [Pirate"))

    def test_the_list_holds_default_the_prompts_and_the_way_to_the_window(self):
        self.editor("p", "alt+p", self.shows("|Default", "|Pirate", "|Spare",
                                             "|write prompts..."))

    def test_a_prompt_is_chosen_saved_and_taken_away_again(self):
        self.editor("p", self.shows("Name: Plain"), "alt+p", "down", "enter",
                    self.shows("Prompt: [Pirate", "(changed)"), "alt+s")
        self.assertEqual(self.saved("Plain")["system_prompt"], "Pirate")
        self.editor("p", "alt+p", "home", "enter", self.shows("Prompt: [Default"), "alt+s")
        self.assertNotIn("system_prompt", self.saved("Plain"))

    def test_saving_something_else_leaves_the_prompt_alone(self):
        self.editor("t", "alt+x", typed("x"), "alt+s")
        self.assertEqual(self.saved("Talk")["system_prompt"], "Pirate")
        self.assertNotIn("system_prompt", self.saved("Plain"))

    def test_a_prompt_whose_file_is_gone_is_still_what_the_form_shows(self):
        self.library(Lost={"text": "x", "system_prompt": "Vanished"})
        self.editor("l", self.shows("Prompt: [Vanished"), self.lacks("(changed)"),
                    "alt+p", self.shows("|Vanished"), "esc", "alt+x", typed("y"), "alt+s")
        self.assertEqual(self.saved("Lost")["system_prompt"], "Vanished")

    def test_the_last_row_opens_the_window_and_chooses_nothing(self):
        self.editor("p", "alt+p", "end", "enter",
                    self.shows("System Prompts: Default", "Built in (single task form)"),
                    "alt+y", typed("Fresh"), "alt+o", "esc",
                    self.shows("Instruction Editor: Plain", "Prompt: [Default"),
                    self.lacks("(changed)"),
                    "alt+p", self.shows("|Fresh"), "esc")
        self.assertNotIn("system_prompt", self.saved("Plain"))

    def test_the_window_opens_on_the_forms_prompt_and_its_kind_of_run(self):
        self.editor("t", "alt+p", "end", "enter",
                    self.shows("System Prompts: Pirate"), "up",
                    self.shows("Built in (conversation form)"))

    def test_a_new_instruction_keeps_the_prompt_that_was_showing(self):
        self.editor("t", "alt+w", typed("Second"), "alt+x", typed("Go."), "alt+s")
        self.assertEqual(self.saved("Second")["system_prompt"], "Pirate")

    def test_the_tools_list_has_the_new_tool(self):
        # Below the fold of this window since the head's two tools: after End.
        self.editor("alt+l", "end", self.shows("manage_system_prompts"))


if __name__ == "__main__":
    unittest.main()
