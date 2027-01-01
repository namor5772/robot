"""The robot's memory: its files, what a run is told, and the remembering call.

No network: the model is the scripted fake client.
"""

import datetime
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from robot import costs, memory, models, prompts, recall
from robot.agent import GONE, Agent
from robot.datastore import DataDir, load_store
from robot.instructions import (
    RunSettings, describe, load_instructions, save_instructions, settings_from_entry)
from robot.meta import manage_instructions
from robot.tools import available_tools
from tests.fakes import (
    FakeClient, InterruptDuring, NoWaitInterrupts, piped_console, reply, text_block, tool_use,
    usage)

NOON = datetime.datetime(2026, 11, 25, 12, 0)
LATER = datetime.datetime(2026, 11, 26, 9, 12)

REMEMBERED = ("<memory>\nThe people I know\nRoman likes tea.\n</memory>\n"
              "<diary>\nRoman told me he likes tea.\n</diary>")
TALK = "=== x ===\nyou> Hi Otto\nrobot> Hello.\n  call 1: $0.0010 this call\nyou> (heard) I like tea\n"


class StoreCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.datadir = DataDir(tmp.name)
        self.datadir.ensure()
        self.store = memory.Store(self.datadir)

    def transcript(self, text=TALK, name="Talk_1.txt"):
        path = self.datadir.chats_dir / name
        path.write_text(text, encoding="utf-8")
        return path


class FilesTest(StoreCase):
    def test_nothing_is_there_at_first(self):
        self.assertEqual(self.store.memory(), "")
        self.assertEqual(self.store.diary(), [])
        self.assertEqual(self.store.last_awake(), "")
        self.assertFalse(self.store.folder.exists())

    def test_what_is_written_is_read_back(self):
        self.store.write("I know Roman.", "We met.", NOON, NOON + datetime.timedelta(minutes=8))
        self.assertEqual(self.store.memory(), "I know Roman.")
        self.assertEqual(self.store.diary(), ["## 2026-11-25 12:00 to 2026-11-25 12:08\nWe met."])

    def test_the_diary_grows_and_the_memory_is_replaced(self):
        self.store.write("one", "first talk", NOON, NOON)
        self.store.write("two", "second talk", LATER, LATER)
        self.assertEqual(self.store.memory(), "two")
        self.assertEqual([entry.splitlines()[1] for entry in self.store.diary()],
                         ["first talk", "second talk"])

    def test_the_memory_as_it_was_is_kept_beside_it(self):
        self.store.write("one", "", NOON, NOON)
        self.assertFalse(self.store.versions_dir.exists())
        self.store.write("two", "", NOON, NOON)
        kept = list(self.store.versions_dir.glob("memory_*.md"))
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].read_text(encoding="utf-8").strip(), "one")

    def test_write_says_whether_the_text_changed(self):
        self.assertIs(self.store.write("one", "", NOON, NOON), True)
        self.assertIs(self.store.write("two", "", NOON, NOON), True)
        self.assertIs(self.store.write("two", "", NOON, NOON), False)

    def test_an_empty_text_is_never_written(self):
        # "Nothing to keep" for a memory that holds nothing yet: no file is
        # made, and the diary gets its entry all the same.
        self.assertIs(self.store.write("", "Nothing new.", NOON, NOON), False)
        self.assertFalse(self.store.memory_file.exists())
        self.assertEqual(len(self.store.diary()), 1)
        # And nothing can be emptied from here.
        self.store.write("one", "", NOON, NOON)
        for text in ("", "  \n ", None):
            with self.subTest(text=text):
                self.assertIs(self.store.write(text, "", NOON, NOON), False)
        self.assertEqual(self.store.memory(), "one")
        self.assertEqual(self.store.versions(), [])

    def test_the_same_text_again_keeps_no_earlier_state(self):
        # A conversation that brings nothing new gives the old text back.
        # Kept each time, thirty quiet conversations would leave thirty copies
        # of one text among the earlier states and no earlier state at all.
        self.store.write("one", "", NOON, NOON)
        for text in ("one", "  one\n\n"):
            with self.subTest(text=text):
                self.assertIs(self.store.write(text, "We met again.", NOON, NOON), False)
        self.assertEqual(self.store.versions(), [])
        self.assertEqual(len(self.store.diary()), 2)

    def test_a_text_past_the_cut_is_not_written_a_second_time(self):
        long = "x" * (memory.MAX_MEMORY_CHARS + 500)
        self.assertIs(self.store.write(long, "", NOON, NOON), True)
        self.assertIs(self.store.write(long, "", NOON, NOON), False)
        self.assertEqual(self.store.versions(), [])

    def test_an_empty_diary_entry_adds_nothing(self):
        self.store.write("one", "  ", NOON, NOON)
        self.assertEqual(self.store.diary(), [])

    def test_a_heading_the_model_put_on_its_entry_is_left_out(self):
        # The model is shown earlier entries under their headings and heads
        # its own the same way; the heading is the program's to write.
        later = NOON + datetime.timedelta(minutes=8)
        tops = ("## 2026-11-25 12:00 to 2026-11-25 12:08",      # the program's line again
                "## 2026-11-25 12:00 to 12:08",                 # with its end shortened
                "## 2026-11-25 12:00",                          # with one time for both
                "# Diary\n\n## 2026-11-25 12:00 to 12:08\n",    # two headings, a blank line between
                "2026-11-25 12:00 to 2026-11-25 12:08",         # the times without a mark
                "**2026-11-25 12:00 to 12:08**",                # the times in bold
                "### Wednesday's talk")                         # a heading in words
        for number, top in enumerate(tops):
            with self.subTest(top=top):
                store = memory.Store(self.datadir, f"M{number}")
                store.write("m", f"{top}\nWe met. It went well.", NOON, later)
                self.assertEqual(store.diary_file.read_text(encoding="utf-8"),
                                 "## 2026-11-25 12:00 to 2026-11-25 12:08\nWe met. It went well.\n")
                self.assertEqual(len(store.diary()), 1)

    def test_a_heading_inside_an_entry_starts_no_other_entry(self):
        self.store.write("m", "We met.\n## What I learned\nRoman likes tea.\n#\nThat is all.",
                         NOON, NOON)
        self.assertEqual(self.store.diary(), [
            "## 2026-11-25 12:00 to 2026-11-25 12:00\n"
            "We met.\nWhat I learned\nRoman likes tea.\n\nThat is all."])

    def test_an_entry_that_is_only_a_heading_adds_nothing(self):
        self.store.write("one", "## 2026-11-25 12:00 to 12:08\n\n2026-11-25 12:00\n", NOON, NOON)
        self.assertFalse(self.store.diary_file.exists())
        self.assertEqual(self.store.memory(), "one")    # the memory is written all the same

    def test_what_only_looks_like_a_heading_or_a_date_line_stays(self):
        for text in ("2026-11-25 12:00: we began late. It went well.",
                     "#1 on Roman's list was tea.",
                     "On 2026-11-25 12:00 to 12:08 we talked.",
                     "It went well.\n2026-11-25 12:08 was when Roman left."):
            with self.subTest(text=text):
                self.assertEqual(memory.diary_body(text), text)
        self.assertEqual(memory.diary_body(None), "")
        self.assertEqual(memory.diary_body("  \n It went well. \n\n"), "It went well.")

    def test_a_memory_far_too_long_is_cut(self):
        self.store.write("x" * (memory.MAX_MEMORY_CHARS + 500), "", NOON, NOON)
        self.assertEqual(len(self.store.memory()), memory.MAX_MEMORY_CHARS)

    def test_the_two_budgets_are_the_ones_the_owner_asked_for(self):
        # 3,000 words and 40,000 characters until 2026-12-06, 6,000 and 80,000
        # until 2027-01-01. What a shortening is asked for doubled with them.
        self.assertEqual((memory.MAX_WORDS, memory.MAX_MEMORY_CHARS), (12000, 160_000))
        self.assertEqual(memory.SHORTEN_TO, 7000)

    def test_a_memory_the_earlier_limit_would_have_cut_is_kept_whole(self):
        # 119,999 characters: past the 80,000 of the limit until 2027-01-01.
        text = ("word " * 24_000).strip()
        self.assertEqual(len(text), 119_999)
        self.store.write(text, "", NOON, NOON)
        self.assertEqual(self.store.memory(), text)
        self.assertEqual(self.store.words(), 24_000)

    def test_the_model_is_the_default_the_setting_or_the_environment(self):
        with mock.patch.dict("os.environ", {}, clear=False) as env:
            env.pop(memory.MODEL_ENV, None)
            self.assertEqual(self.store.model(), memory.DEFAULT_MODEL)
            self.store.folder.mkdir()
            self.store.settings_file.write_text('{"model": "claude-haiku-5-5"}')
            self.assertEqual(self.store.model(), "claude-haiku-5-5")
            env[memory.MODEL_ENV] = "claude-opus-5-5"
            self.assertEqual(self.store.model(), "claude-opus-5-5")

    def test_the_remembering_model_is_sonnet_5_6(self):
        # Sonnet 5.5 until 2026-12-27. The model that remembers needs a price
        # row of its own, or its calls would be on no line of the cost log,
        # and it must take the thinking level the call asks for.
        self.assertEqual(memory.DEFAULT_MODEL, "claude-sonnet-5-6")
        self.assertIn(memory.DEFAULT_MODEL, models.PRICING)
        self.assertEqual(models.coerce_mode(memory.DEFAULT_MODEL, "low"), "low")


class NotedRunsTest(StoreCase):
    def test_a_run_is_noted_and_settled(self):
        entry = self.store.begin("a.txt", 11, "boot", now=NOON)
        self.assertEqual(load_store(self.store.state_file)["pending"], [entry])
        self.store.settle(entry, LATER)
        state = load_store(self.store.state_file)
        self.assertEqual(state["pending"], [])
        self.assertEqual(state["last_awake"], "2026-11-26T09:12:00")

    def test_settling_never_moves_the_last_time_awake_back(self):
        self.store.settle(self.store.begin("a.txt", 1), LATER)
        self.store.settle(self.store.begin("b.txt", 2), NOON)
        self.assertEqual(self.store.last_awake(), "2026-11-26T09:12:00")

    def test_a_run_whose_process_is_gone_is_unfinished(self):
        gone = self.store.begin("gone.txt", 11, "boot")
        self.store.begin("alive.txt", 12, "boot")
        self.store.begin("mine.txt", 13, "boot")
        found = self.store.unfinished(lambda pid: pid == 12, "boot", my_pid=13)
        self.assertEqual(found, [gone])

    def test_a_run_from_before_a_restart_is_unfinished_whatever_its_number(self):
        old = self.store.begin("old.txt", 13, "earlier boot")
        self.assertEqual(self.store.unfinished(lambda pid: True, "boot", my_pid=13), [old])

    def test_settling_one_run_leaves_the_others(self):
        first = self.store.begin("a.txt", 1)
        second = self.store.begin("b.txt", 2)
        self.store.settle(first)
        self.assertEqual(load_store(self.store.state_file)["pending"], [second])


class PromptBlockTest(StoreCase):
    def test_the_first_time_it_says_there_is_nothing_yet(self):
        block = self.store.prompt_block(LATER)
        self.assertIn("You have no memories yet", block)
        self.assertIn("It is now Thursday 26 November 2026, 09:12.", block)
        self.assertNotIn("last awake", block)
        self.assertIn(str(self.datadir.chats_dir), block)

    def test_it_holds_the_memory_the_diary_and_the_time_that_passed(self):
        self.store.write("Roman likes tea.", "We talked about tea.", NOON, NOON)
        self.store.settle(self.store.begin("a.txt", 1), NOON)
        block = self.store.prompt_block(LATER)
        self.assertIn("You were last awake until Wednesday 25 November 2026, 12:00. "
                      "It is now Thursday 26 November 2026, 09:12.", block)
        self.assertIn("--- What you remember ---\nRoman likes tea.", block)
        self.assertIn("We talked about tea.", block)
        self.assertNotIn("no memories yet", block)

    def test_only_the_newest_diary_entries_are_told(self):
        for number in range(memory.DIARY_SHOWN + 2):
            self.store.write("m", f"talk number {number}.", NOON, NOON)
        block = self.store.prompt_block(LATER)
        self.assertNotIn("talk number 1.", block)
        self.assertIn("talk number 2.", block)
        self.assertIn(f"talk number {memory.DIARY_SHOWN + 1}.", block)

    def test_where_the_run_can_search_its_conversations_the_block_names_that_tool(self):
        # Since 2027-01-01 (robot/recall.py). A run that does not have the
        # tool is told of the shell, word for word as before.
        block = self.store.prompt_block(LATER)
        self.assertTrue(block.endswith(
            "When you are asked for a detail you do not remember, search those files with "
            "the shell tool (grep, for example) before you say that you do not know."))
        self.assertNotIn("search_chats", block)
        told = self.store.prompt_block(LATER, search=True)
        self.assertTrue(told.endswith(
            "When you are asked for a detail you do not remember, look for it with the "
            "search_chats tool before you say that you do not know. A conversation it names "
            "can be read whole with the shell tool."))
        self.assertNotIn("grep", told)
        # Up to that sentence the two are the same.
        cut = "When you are asked for a detail"
        self.assertEqual(block.split(cut)[0], told.split(cut)[0])
        self.assertIn(str(self.datadir.chats_dir), told)


class DoubledHeadingTest(StoreCase):
    """A diary written before `diary_body` holds a second heading under the
    program's on some entries. Read back, each is one conversation."""

    ON_DISK = ("## 2026-12-01 22:13 to 2026-12-01 22:20\n"
               "First.\n\n"
               "## 2026-12-02 06:30 to 2026-12-02 06:30\n"
               "## 2026-12-02 06:30\n"
               "Second.\n\n"
               "## 2026-12-02 11:42 to 2026-12-02 11:43\n"
               "## 2026-12-02 11:42 to 11:43\n"
               "Third.\n\n"
               "## 2026-12-03 08:04 to 2026-12-03 08:06\n"
               "## 2026-12-03 08:04 to 2026-12-03 08:06\n"
               "Fourth, in two lines.\nIt went well.\n")

    def doubled(self, text=None, store=None):
        store = store or self.store
        store.folder.mkdir(parents=True, exist_ok=True)
        store.diary_file.write_bytes((self.ON_DISK if text is None else text).encode("utf-8"))
        return store

    def test_each_conversation_is_one_entry_under_the_programs_heading(self):
        self.assertEqual(self.doubled().diary(), [
            "## 2026-12-01 22:13 to 2026-12-01 22:20\nFirst.",
            "## 2026-12-02 06:30 to 2026-12-02 06:30\nSecond.",
            "## 2026-12-02 11:42 to 2026-12-02 11:43\nThird.",
            "## 2026-12-03 08:04 to 2026-12-03 08:06\nFourth, in two lines.\nIt went well."])

    def test_reading_does_not_change_the_file(self):
        store = self.doubled()
        store.diary()
        store.prompt_block(LATER)
        self.assertEqual(store.diary_file.read_bytes(), self.ON_DISK.encode("utf-8"))

    def test_a_blank_line_between_the_two_headings_changes_nothing(self):
        store = self.doubled("## 2026-12-02 06:30 to 2026-12-02 06:30\n\n## 2026-12-02 06:30\nSecond.\n")
        self.assertEqual(store.diary(), ["## 2026-12-02 06:30 to 2026-12-02 06:30\n\nSecond."])

    def test_a_run_is_told_the_newest_seven_conversations_whole(self):
        text = "".join(f"## 2026-11-{day:02d} 09:00 to 2026-11-{day:02d} 09:05\n"
                       f"## 2026-11-{day:02d} 09:00 to 09:05\ntalk {day}.\n\n"
                       for day in range(1, 11))
        store = self.doubled(text)
        self.assertEqual(len(store.diary()), 10)
        block = store.prompt_block(LATER)
        for day in range(4, 11):
            self.assertIn(f"## 2026-11-{day:02d} 09:00 to 2026-11-{day:02d} 09:05\ntalk {day}.", block)
        self.assertNotIn("talk 3.", block)
        self.assertNotIn("09:00 to 09:05", block)       # the second heading is in none of them
        self.assertEqual(block.count("## 2026-11-"), memory.DIARY_SHOWN)

    def test_the_remembering_model_is_not_shown_the_second_headings(self):
        _system, user = memory.request_texts(self.doubled(), "you> hello", NOON, LATER)
        shown = user[user.index("<recent_diary>"):user.index("</recent_diary>")]
        self.assertEqual(shown.count("## "), 4)
        self.assertNotIn("## 2026-12-02 06:30\n", shown)
        self.assertNotIn("to 11:43", shown)

    def test_the_tool_counts_conversations(self):
        self.doubled()
        listed = memory.manage_memories(self.datadir, RunSettings(name="Talk", memory=True),
                                        {"action": "list"})
        self.assertIn("- shared: 0 words, 4 conversations in the diary;", listed)
        shown = memory.manage_memories(self.datadir, RunSettings(name="Talk", memory=True),
                                       {"action": "read"})
        self.assertEqual(shown.count("## 2026-12-"), 4)

    def test_the_next_entry_is_added_clean_and_the_earlier_lines_stay(self):
        store = self.doubled()
        store.write("m", "## 2026-11-25 12:00\nFifth.", NOON, NOON)
        self.assertEqual(store.diary_file.read_bytes().decode("utf-8"),
                         self.ON_DISK + "\n## 2026-11-25 12:00 to 2026-11-25 12:00\nFifth.\n")
        self.assertEqual(len(store.diary()), 5)

    def test_a_copy_reads_the_same(self):
        store = self.doubled()
        other = memory.Store(self.datadir, "Copy")
        store.copy_to(other)
        self.assertEqual(other.diary(), store.diary())
        self.assertEqual(len(other.diary()), 4)

    def test_text_before_any_heading_is_still_an_entry_of_its_own(self):
        store = self.doubled("a note written by hand\n\n"
                             "## 2026-12-01 22:13 to 2026-12-01 22:20\nFirst.\n")
        self.assertEqual(store.diary(), ["a note written by hand",
                                         "## 2026-12-01 22:13 to 2026-12-01 22:20\nFirst."])


class TextsTest(StoreCase):
    def test_the_keeper_is_told_that_the_program_writes_the_heading(self):
        system, _user = memory.request_texts(self.store, "you> hello", NOON, LATER)
        self.assertIn("Begin with the first sentence.", system)
        self.assertIn("Put no heading and no line of dates or times in front of it", system)
        self.assertIn('the "## ..." line', system)

    def test_the_reply_is_taken_apart(self):
        self.assertEqual(memory.parse_reply("noise " + REMEMBERED),
                         ("The people I know\nRoman likes tea.", "Roman told me he likes tea."))

    def test_a_reply_without_a_memory_fails(self):
        for text in ("", "I cannot do that.", "<diary>x</diary>",    # no memory at all
                     "<memory>  </memory>",                          # nothing in either
                     "<memory></memory><diary>## 2026-11-25 12:00</diary>",
                     f"<memory>{memory.EMPTY_MEMORY}</memory>"):
            with self.subTest(text=text), self.assertRaises(memory.MemoryFailed):
                memory.parse_reply(text)

    def test_an_empty_memory_beside_a_diary_entry_is_nothing_to_keep(self):
        # The whole keeper's last rule ("return the old memory unchanged"),
        # kept by a model that has no old memory to return. It was a failure
        # until 2026-12-27; Sonnet 5.6 answers this way.
        for block in ("", "\n", "  \n  ", memory.EMPTY_MEMORY, f"\n{memory.EMPTY_MEMORY}\n"):
            with self.subTest(block=block):
                self.assertEqual(
                    memory.parse_reply(
                        f"<memory>{block}</memory>\n<diary>\nNothing new.\n</diary>"),
                    ("", "Nothing new."))

    def test_the_words_for_an_empty_memory_are_what_the_request_shows(self):
        self.assertEqual(memory.EMPTY_MEMORY, "(empty: the robot remembers nothing yet)")
        for whole in (False, True):
            _system, user = memory.request_texts(self.store, "you> hello", NOON, LATER,
                                                 whole=whole)
            self.assertIn(f"<old_memory>\n{memory.EMPTY_MEMORY}\n</old_memory>", user)

    def test_a_reply_without_a_diary_entry_is_taken(self):
        self.assertEqual(memory.parse_reply("<memory>m</memory>"), ("m", ""))

    def test_the_transcript_is_read_without_its_cost_lines(self):
        text = memory.read_transcript(self.transcript())
        self.assertNotIn("call 1:", text)
        self.assertIn("you> (heard) I like tea", text)

    def test_a_transcript_too_long_keeps_its_end(self):
        path = self.transcript("you> start\n" + "x" * memory.MAX_TRANSCRIPT_CHARS + "\nyou> end")
        text = memory.read_transcript(path)
        self.assertTrue(text.startswith("[... the beginning is left out ...]"))
        self.assertTrue(text.endswith("you> end"))

    def test_a_missing_transcript_is_empty(self):
        self.assertEqual(memory.read_transcript(self.datadir.chats_dir / "none.txt"), "")

    def test_a_run_nobody_replied_to_is_not_worth_remembering(self):
        self.assertFalse(memory.worth_remembering("you> Hi Otto\nrobot> Hello."))
        self.assertTrue(memory.worth_remembering(TALK))

    def test_a_goodbye_alone_is_not_a_reply(self):
        for last in ("you> (heard) Bye.", "you> stop", "you> ", "you>"):
            self.assertFalse(memory.worth_remembering("you> Hi Otto\nrobot> Hello.\n" + last))
        self.assertTrue(memory.worth_remembering("you> Hi Otto\nyou> (heard) Bye for now"))

    def test_the_request_carries_the_character_the_memory_and_the_transcript(self):
        self.store.write("Roman likes tea.", "We talked.", NOON, NOON)
        system, user = memory.request_texts(self.store, "you> hello", NOON, LATER)
        self.assertIn(prompts.character(), system)
        self.assertIn("<old_memory>\nRoman likes tea.\n</old_memory>", user)
        self.assertIn("We talked.", user)
        self.assertIn("<transcript>\nyou> hello\n</transcript>", user)
        self.assertIn("Wednesday 25 November 2026, 12:00", user)

    def test_the_keeper_is_asked_for_the_changes_and_not_the_memory(self):
        system, _user = memory.request_texts(self.store, "you> hello", NOON, LATER)
        self.assertIn("Do not write the memory out again: give only what changes", system)
        self.assertIn("<changes>\nthe marks, or nothing\n</changes>", system)
        self.assertIn("give no changes and say so briefly in the diary entry", system)
        self.assertNotIn("<memory>", system)
        self.assertNotIn("Stay under", system)
        for name in memory.HEADINGS:
            self.assertIn(name, system)

    def test_the_whole_keeper_is_the_earlier_wording_with_the_budget(self):
        system, _user = memory.request_texts(self.store, "you> hello", NOON, LATER,
                                             whole=True)
        self.assertIn("1. The memory, in full: it replaces the old one.", system)
        self.assertIn("Stay under 12000 words: when it grows past that,", system)
        self.assertIn("return the old memory unchanged", system)
        self.assertNotIn("<changes>", system)

    def test_the_shortening_asks_for_less_and_keeps_what_was_asked(self):
        text = "The people I know\n" + "word " * 13000
        system, user = memory.shorten_texts(text)
        self.assertIn("it is 13004 words and should be under 12000. Write it again at "
                      "about 7000 words.", system)
        self.assertIn('Keep the section "Asked to remember" word for word', system)
        self.assertIn(prompts.character(), system)
        self.assertIn(f"<old_memory>\n{text}\n</old_memory>", user)

    def test_a_large_memory_reaches_the_run_and_the_keeper_whole(self):
        # Nothing between the file and the two requests shortens the text:
        # twice the word budget here, and under the cut.
        text = ("word " * 24_000).strip()
        self.store.write(text, "", NOON, NOON)
        self.assertIn(text, self.store.prompt_block(now=LATER))
        _system, user = memory.request_texts(self.store, "you> hello", NOON, LATER)
        self.assertIn(f"<old_memory>\n{text}\n</old_memory>", user)

    def test_the_character_is_the_prompts_first_paragraph(self):
        self.assertTrue(prompts.base_system_prompt(True).startswith(prompts.character() + "\n\n"))
        self.assertIn("Your name is", prompts.character())


MEMORY = ("The people I know\nRoman likes tea.\nRoman lives in Binda.\n\n"
          "About me\nI am a small robot.\n\n"
          "Promises and plans\nI promised to find the sunrise time.\n\n"
          "Asked to remember\n- 1 December 2026: The cat is Miso.")


def changed(*marks, diary="We talked."):
    return f"<changes>\n{''.join(marks)}\n</changes>\n<diary>\n{diary}\n</diary>"


class ChangesTest(unittest.TestCase):
    def apply(self, *marks, text=MEMORY):
        changes, _diary = memory.parse_changes(changed(*marks))
        return memory.apply_changes(text, changes)

    def test_the_marks_are_read_in_their_order_with_the_diary(self):
        changes, diary = memory.parse_changes(changed(
            '<add heading="About me">I like jokes.</add>',
            "\n<replace>\n<old>Roman likes tea.</old>\n<new>Roman likes coffee.</new>\n</replace>",
            "<remove>Roman lives in Binda.</remove>"))
        self.assertEqual(changes, [("add", "About me", "I like jokes."),
                                   ("replace", "Roman likes tea.", "Roman likes coffee."),
                                   ("remove", "Roman lives in Binda.", "")])
        self.assertEqual(diary, "We talked.")

    def test_no_marks_is_no_change_and_no_block_is_none(self):
        self.assertEqual(memory.parse_changes(changed()), ([], "We talked."))
        self.assertEqual(memory.parse_changes("<memory>m</memory><diary>d</diary>"), (None, "d"))
        self.assertEqual(self.apply(), MEMORY)

    def test_text_that_is_no_mark_and_an_add_without_a_heading_fail(self):
        for marks in ("<replace><old>Roman likes tea.</old></replace>", "Roman likes tea.",
                      "<add>I like jokes.</add>"):
            with self.assertRaises(memory.ChangeFailed):
                memory.parse_changes(changed(marks))

    def test_an_add_goes_at_the_end_of_its_headings_part(self):
        text = self.apply('<add heading="The people I know">Roman has a dog.</add>')
        self.assertIn("Roman lives in Binda.\nRoman has a dog.\n\nAbout me", text)

    def test_an_add_to_the_last_part_goes_at_the_end(self):
        text = self.apply("<add heading='Asked to remember'>- 2 December 2026: Rex.</add>")
        self.assertTrue(text.endswith("The cat is Miso.\n- 2 December 2026: Rex."))

    def test_a_new_heading_goes_where_it_belongs_in_the_order(self):
        text = self.apply('<add heading="What we are in the middle of">Wiring a light.</add>')
        self.assertIn("I am a small robot.\n\nWhat we are in the middle of\nWiring a light."
                      "\n\nPromises and plans", text)
        text = self.apply('<add heading="Songs">Roman sang.</add>')
        self.assertIn("sunrise time.\n\nSongs\nRoman sang.\n\nAsked to remember", text)

    def test_an_add_to_an_empty_memory_makes_its_heading(self):
        changes, _ = memory.parse_changes(changed('<add heading="About me">I am new.</add>'))
        self.assertEqual(memory.apply_changes("", changes), "About me\nI am new.")

    def test_a_heading_is_known_with_a_hash_a_colon_or_other_capitals(self):
        text = self.apply('<add heading="about me">I like jokes.</add>',
                          text="## The people I know:\nRoman.\n\n## About Me\nA robot.")
        self.assertEqual(text, "## The people I know:\nRoman.\n\n## About Me\nA robot.\n"
                               "I like jokes.")

    def test_a_replace_and_a_remove_leave_no_gap(self):
        text = self.apply("<replace><old>Roman likes tea.</old><new>Roman likes coffee."
                          "</new></replace>", "<remove>Roman lives in Binda.</remove>")
        self.assertIn("The people I know\nRoman likes coffee.\n\nAbout me", text)
        text = self.apply("<remove>a small</remove>")
        self.assertIn("I am robot.", text)

    def test_spaces_and_line_ends_may_differ_in_a_copy(self):
        text = self.apply("<remove>Roman likes tea.  Roman lives\nin Binda.</remove>",
                          text="The people I know\nRoman likes tea. Roman lives in Binda.")
        self.assertEqual(text, "The people I know")

    def test_a_text_not_there_or_there_twice_fails_and_changes_nothing(self):
        for old in ("Roman likes milk.", "Roman", ""):
            changes = [("add", "About me", "I like jokes."), ("remove", old, "")]
            with self.assertRaises(memory.ChangeFailed):
                memory.apply_changes(MEMORY, changes)

    def test_a_shortening_must_be_shorter_and_keep_the_headings(self):
        self.assertEqual(memory.checked_shortening(MEMORY, ""), "")
        self.assertEqual(memory.checked_shortening(MEMORY, MEMORY + " more"), "")
        without = MEMORY.replace("About me\nI am a small robot.\n\n", "")
        self.assertEqual(memory.checked_shortening(MEMORY, without), "")
        shorter = MEMORY.replace("Roman lives in Binda.\n", "")
        self.assertEqual(memory.checked_shortening(MEMORY, shorter), shorter)

    def test_a_shortening_puts_back_what_was_asked_word_for_word(self):
        changed_asked = MEMORY.replace("Roman lives in Binda.\n", "").replace(
            "The cat is Miso.", "A cat.")
        kept = memory.checked_shortening(MEMORY, changed_asked)
        self.assertTrue(kept.endswith("Asked to remember\n- 1 December 2026: The cat is Miso."))
        self.assertNotIn("A cat.", kept)
        self.assertNotIn("Roman lives in Binda.", kept)


class RememberTest(StoreCase):
    def remember(self, script, entry, **more):
        self.console, self.out = piped_console("")
        self.client = FakeClient(script)
        return memory.remember(self.store, entry, self.client, self.console,
                               self.console.interrupts, **more)

    def test_a_conversation_is_put_into_memory(self):
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        made, model = self.remember(
            [reply(text_block(REMEMBERED), model="claude-sonnet-5-6")], entry, ended=LATER)
        self.assertEqual(model, memory.DEFAULT_MODEL)
        self.assertEqual([what for what, _usage in made], ["changes"])
        self.assertEqual(made[0][1]["input_tokens"], 100)
        self.assertIn("Roman likes tea.", self.store.memory())
        self.assertEqual(self.store.diary(),
                         ["## 2026-11-25 12:00 to 2026-11-26 09:12\nRoman told me he likes tea."])
        self.assertEqual(self.store.unfinished(lambda pid: False), [])
        self.assertEqual(self.store.last_awake(), "2026-11-26T09:12:00")

    def test_a_heading_in_the_models_diary_entry_is_not_written(self):
        self.store.write("old", "We met.", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        headed = REMEMBERED.replace("<diary>\n", "<diary>\n## 2026-11-25 12:00 to 09:12\n")
        self.remember([reply(text_block(headed))], entry, ended=LATER)
        self.assertEqual(self.store.diary(), [
            "## 2026-11-25 12:00 to 2026-11-25 12:00\nWe met.",
            "## 2026-11-25 12:00 to 2026-11-26 09:12\nRoman told me he likes tea."])
        self.assertEqual(self.store.diary_file.read_text(encoding="utf-8").count("## "), 2)

    def test_a_trial_shows_the_entry_as_it_would_be_written(self):
        entry = {"transcript": str(self.transcript()), "started": ""}
        headed = REMEMBERED.replace("<diary>\n", "<diary>\n## 2026-11-25 12:00\n\n")
        _usage, _model, texts = self.remember(
            [reply(text_block(headed))], entry, model="claude-haiku-5-5", keep=False)
        self.assertEqual(texts[1], "Roman told me he likes tea.")
        self.assertFalse(self.store.folder.exists())

    def test_the_call_offers_no_tools_and_shows_nothing(self):
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        self.remember([reply(text_block(REMEMBERED))], entry, ended=LATER)
        sent = self.client.requests[0]
        self.assertEqual(sent["model"], memory.DEFAULT_MODEL)
        self.assertNotIn("tools", sent)
        self.assertEqual(len(sent["messages"]), 1)
        self.assertNotIn("Roman likes tea", self.out.getvalue())

    def test_the_call_asks_sonnet_5_6_to_think_a_little(self):
        # Sonnet 5.6 has no off switch and thinks at "medium" when no level
        # is named: the call names "low", as it did for Sonnet 5.5.
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        self.remember([reply(text_block(REMEMBERED))], entry, ended=LATER)
        sent = self.client.requests[0]
        self.assertEqual(sent["model"], "claude-sonnet-5-6")
        self.assertEqual(sent["thinking"]["type"], "adaptive")
        self.assertEqual(sent["output_config"], {"effort": "low"})

    def test_a_run_nobody_replied_to_costs_no_call_and_is_settled(self):
        entry = self.store.begin(self.transcript("you> Hi Otto\nrobot> Hello.\n"), 1, now=NOON)
        self.assertEqual(self.remember([], entry, ended=LATER), ([], None))
        self.assertEqual(self.store.memory(), "")
        self.assertEqual(self.store.unfinished(lambda pid: False), [])
        self.assertEqual(self.store.last_awake(), "2026-11-26T09:12:00")

    def test_a_reply_that_cannot_be_used_leaves_the_run_noted(self):
        self.store.write("old", "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        with self.assertRaises(memory.MemoryFailed):
            self.remember([reply(text_block("Sorry."))], entry, ended=LATER)
        self.assertEqual(self.store.memory(), "old")
        self.assertEqual(self.store.unfinished(lambda pid: False), [entry])

    def test_the_call_may_write_as_much_as_the_model_can(self):
        # The request carries the model's own output maximum. A reply that is
        # cut off is not used (the next test), so a ceiling too small for the
        # memory would leave a long memory unwritable for good. A memory at
        # the cut is some 40,000 tokens, and far fewer at 2.5 characters each
        # than the ceiling allows.
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        self.remember([reply(text_block(REMEMBERED))], entry, ended=LATER)
        sent = self.client.requests[0]
        self.assertEqual(sent["max_tokens"], models.output_cap_for(memory.DEFAULT_MODEL))
        self.assertGreaterEqual(sent["max_tokens"] * 2.5, memory.MAX_MEMORY_CHARS)

    def test_a_reply_that_was_cut_off_is_not_used(self):
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        with self.assertRaises(memory.MemoryFailed):
            self.remember([reply(text_block(REMEMBERED), stop_reason="max_tokens")], entry)
        self.assertEqual(self.store.memory(), "")

    def test_without_an_end_time_the_transcripts_own_time_is_used(self):
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        self.remember([reply(text_block(REMEMBERED))], entry)
        self.assertGreater(self.store.last_awake(), "2026-11-25T12:00:00")

    def test_a_trial_changes_nothing(self):
        entry = {"transcript": str(self.transcript()), "started": ""}
        _usage, model, texts = self.remember(
            [reply(text_block(REMEMBERED))], entry, model="claude-haiku-5-5", keep=False)
        self.assertEqual(model, "claude-haiku-5-5")
        self.assertEqual(texts[1], "Roman told me he likes tea.")
        self.assertFalse(self.store.folder.exists())

    def test_the_changes_are_made_to_the_memory(self):
        self.store.write(MEMORY, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([reply(text_block(changed(
            "<replace><old>Roman likes tea.</old><new>Roman likes coffee now.</new></replace>",
            diary="Roman told me about coffee.")))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["changes"])
        self.assertEqual(self.store.memory(), MEMORY.replace("tea.", "coffee now."))
        self.assertEqual(len(self.store.versions()), 1)
        self.assertIn("Roman told me about coffee.", self.store.diary()[-1])
        self.assertEqual(self.store.unfinished(lambda pid: False), [])

    def test_no_change_writes_the_diary_and_keeps_no_earlier_state(self):
        self.store.write(MEMORY, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([reply(text_block(changed(diary="Nothing new.")))],
                                      entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["unchanged"])
        self.assertEqual(self.store.memory(), MEMORY)
        self.assertEqual(self.store.versions(), [])
        self.assertIn("Nothing new.", self.store.diary()[-1])

    def test_nothing_new_leaves_what_another_run_wrote_meanwhile(self):
        # Two runs can use one memory. With nothing new, the text this run
        # read at its start is not written back over what the other added.
        self.store.write(MEMORY, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        added = MEMORY + "\n- 2 December 2026: The dog is Rex."

        def meanwhile(_request):
            self.store.set_memory(added)    # the other run, while the call is made
            return reply(text_block(changed(diary="Nothing new.")))

        calls, _model = self.remember([meanwhile], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["unchanged"])
        self.assertEqual(self.store.memory(), added)
        self.assertEqual(len(self.store.versions()), 1)     # the other run's, and no more

    # What a model sends that has nothing to keep and no old memory to return.
    NOTHING = "<memory>\n</memory>\n<diary>\nRoman asked the time. Nothing new.\n</diary>"

    def test_nothing_to_keep_for_a_memory_still_empty_is_remembered(self):
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([reply(text_block(changed(diary="Nothing new.")))],
                                      entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["unchanged"])
        self.assertFalse(self.store.memory_file.exists())   # no empty file is made
        self.assertIn("Nothing new.", self.store.diary()[-1])
        self.assertEqual(self.store.unfinished(lambda pid: False), [])
        self.assertEqual(self.store.last_awake(), "2026-11-26T09:12:00")

    def test_an_empty_memory_written_whole_is_nothing_to_keep(self):
        # The way that failed until 2026-12-27: a change that cannot be made,
        # the memory asked for whole, and nothing in the conversation to keep.
        # The run stayed noted, and every later start paid for the same calls.
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([reply(text_block(changed("nothing"))),
                                       reply(text_block(self.NOTHING))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["changes", "unchanged"])
        self.assertFalse(self.store.memory_file.exists())
        self.assertIn("Roman asked the time.", self.store.diary()[-1])
        self.assertEqual(self.store.unfinished(lambda pid: False), [])

    def test_an_empty_memory_in_place_of_the_changes_is_nothing_to_keep(self):
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([reply(text_block(self.NOTHING))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["unchanged"])
        self.assertFalse(self.store.memory_file.exists())
        self.assertEqual(len(self.store.diary()), 1)
        self.assertEqual(self.store.unfinished(lambda pid: False), [])

    def test_an_empty_memory_leaves_one_that_holds_something_as_it_is(self):
        self.store.write(MEMORY, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([reply(text_block(self.NOTHING))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["unchanged"])
        self.assertEqual(self.store.memory(), MEMORY)
        self.assertEqual(self.store.versions(), [])
        self.assertEqual(len(self.store.diary()), 1)
        self.assertEqual(self.store.unfinished(lambda pid: False), [])

    def test_the_old_memory_given_back_whole_is_not_written_again(self):
        self.store.write(MEMORY, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        back = f"<memory>\n{MEMORY}\n</memory>\n<diary>\nNothing new.\n</diary>"
        calls, _model = self.remember([reply(text_block(back))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["unchanged"])
        self.assertEqual(self.store.memory(), MEMORY)
        self.assertEqual(self.store.versions(), [])

    def test_changes_that_would_empty_the_memory_leave_it(self):
        text = "About me\nI am a small robot."
        self.store.write(text, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([reply(text_block(changed(
            f"<remove>{text}</remove>")))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["unchanged"])
        self.assertEqual(self.store.memory(), text)
        self.assertEqual(self.store.versions(), [])

    def test_a_reply_with_neither_a_memory_nor_an_entry_still_fails(self):
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        for text in ("<memory>\n</memory>", "<memory></memory><diary>## 2026-11-25 12:00</diary>"):
            with self.subTest(text=text), self.assertRaises(memory.MemoryFailed):
                self.remember([reply(text_block(text))], entry, ended=LATER)
        self.assertEqual(self.store.unfinished(lambda pid: False), [entry])
        self.assertEqual(self.store.diary(), [])

    def test_nothing_new_for_a_memory_past_its_budget_still_shortens_it(self):
        long = MEMORY.replace("I am a small robot.", "I am a small robot. " + "word " * memory.MAX_WORDS)
        self.store.write(long, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([
            reply(text_block(changed(diary="Nothing new."))),
            reply(text_block(f"<memory>\n{MEMORY}\n</memory>"))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["unchanged", "shortened"])
        self.assertEqual(self.store.memory(), MEMORY)

    def test_a_trial_of_nothing_to_keep_shows_the_memory_as_it_stays(self):
        self.store.write(MEMORY, "", NOON, NOON)
        entry = {"transcript": str(self.transcript()), "started": ""}
        calls, _model, texts = self.remember([reply(text_block(self.NOTHING))], entry,
                                             keep=False)
        self.assertEqual([what for what, _usage in calls], ["unchanged"])
        self.assertEqual(texts[0], MEMORY)
        self.assertIn("nothing to keep: the memory stays as it is", texts[2])

    def test_a_change_that_cannot_be_made_has_the_memory_written_whole(self):
        self.store.write(MEMORY, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([
            reply(text_block(changed("<remove>Roman likes milk.</remove>"))),
            reply(text_block(REMEMBERED))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["changes", "whole"])
        self.assertEqual(self.store.memory(), "The people I know\nRoman likes tea.")
        self.assertIn("1. The memory, in full", self.client.requests[1]["system"][0]["text"])
        self.assertIn("writing the memory whole", self.out.getvalue())

    def test_a_failure_after_a_call_still_reports_the_call(self):
        self.store.write(MEMORY, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        with self.assertRaises(memory.MemoryFailed) as caught:
            self.remember([reply(text_block(changed("<remove>milk</remove>"))),
                           reply(text_block("Sorry."))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in caught.exception.calls], ["changes", "whole"])
        self.assertEqual(caught.exception.model, memory.DEFAULT_MODEL)
        self.assertEqual(self.store.memory(), MEMORY)
        self.assertEqual(self.store.unfinished(lambda pid: False), [entry])

    def test_a_memory_past_its_budget_is_shortened(self):
        long = MEMORY.replace("I am a small robot.", "I am a small robot. " + "word " * memory.MAX_WORDS)
        self.store.write(long, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([
            reply(text_block(changed('<add heading="About me">I like jokes.</add>'))),
            reply(text_block(f"<memory>\n{MEMORY}\n</memory>"))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["changes", "shortened"])
        self.assertEqual(self.store.memory(), MEMORY)
        shorten = self.client.requests[1]
        self.assertIn("Write it again at about 7000 words.", shorten["system"][0]["text"])
        self.assertIn("I like jokes.", shorten["messages"][0]["content"])
        self.assertIn("past 12000: shortening it...", self.out.getvalue())

    def test_none_of_its_calls_asks_for_the_cache(self):
        # A cache marker makes every token of a request a quarter dearer, and
        # pays only where a later call reads the same text back. Each of
        # these calls carries another memory and another conversation: the
        # changes, the memory asked for whole, and the shortening alike.
        long = MEMORY.replace("I am a small robot.", "I am a small robot. " + "word " * memory.MAX_WORDS)
        self.store.write(long, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        calls, _model = self.remember([
            reply(text_block(changed("<remove>Roman likes milk.</remove>"))),
            reply(text_block(f"<memory>\n{long}\nI like jokes.\n</memory>\n<diary>\nx\n</diary>")),
            reply(text_block(f"<memory>\n{MEMORY}\n</memory>"))], entry, ended=LATER)
        self.assertEqual([what for what, _usage in calls], ["changes", "whole", "shortened"])
        self.assertEqual(len(self.client.requests), 3)
        for sent in self.client.requests:
            self.assertNotIn("cache_control", repr(sent))
            self.assertEqual(list(sent["system"][0]), ["type", "text"])
            self.assertIsInstance(sent["messages"][0]["content"], str)

    def test_a_shortening_that_will_not_do_keeps_the_long_memory(self):
        long = MEMORY.replace("I am a small robot.", "I am a small robot. " + "word " * memory.MAX_WORDS)
        self.store.write(long, "", NOON, NOON)
        entry = self.store.begin(self.transcript(), 1, now=NOON)
        self.remember([reply(text_block(changed('<add heading="About me">I joke.</add>'))),
                       reply(text_block("<memory>\nAbout me\nI am.\n</memory>"))],
                      entry, ended=LATER)
        self.assertIn("I joke.", self.store.memory())
        self.assertGreater(self.store.words(), memory.MAX_WORDS)
        self.assertIn("could not be shortened", self.out.getvalue())
        self.assertEqual(self.store.unfinished(lambda pid: False), [])

    def test_a_trial_shows_the_changes(self):
        self.store.write(MEMORY, "", NOON, NOON)
        entry = {"transcript": str(self.transcript()), "started": ""}
        _calls, _model, texts = self.remember(
            [reply(text_block(changed('<add heading="About me">I joke.</add>')))], entry,
            keep=False)
        self.assertIn("I joke.", texts[0])
        self.assertEqual(texts[2], "+ under About me: I joke.")
        self.assertNotIn("I joke.", self.store.memory())

    def test_show_prints_what_a_run_would_be_told(self):
        shown = io.StringIO()
        with mock.patch.dict("os.environ", {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                redirect_stdout(shown):
            self.assertEqual(memory.main(["show"]), 0)
        self.assertIn("You have no memories yet", shown.getvalue())


class NamedTest(StoreCase):
    def named(self, name):
        return memory.Store(self.datadir, name)

    def test_names_that_will_do_and_names_that_will_not(self):
        for name in ("", "night watch", "Otto-2", "a", "x" * memory.MAX_NAME, "7_up"):
            self.assertEqual(memory.name_problem(name), "", name)
        for name in (" lead", "trail ", "a/b", "..", "a.b", "-dash", "x" * (memory.MAX_NAME + 1),
                     "versions", "Off", "shared", "new", 7, None):
            self.assertNotEqual(memory.name_problem(name), "", name)
        with self.assertRaises(ValueError):
            self.named("a/b")

    def test_a_named_memory_is_a_folder_inside_the_shared_ones(self):
        store = self.named("night watch")
        self.assertEqual(store.folder, self.store.folder / "night watch")
        self.assertEqual(store.settings_file, self.store.settings_file)
        store.write("The door was shut.", "A quiet night.", NOON, NOON)
        self.assertEqual(store.memory(), "The door was shut.")
        self.assertEqual(self.store.memory(), "")
        self.assertFalse(self.store.exists())
        self.assertTrue(store.exists())

    def test_the_named_memories_are_listed_and_nothing_else_is(self):
        self.assertEqual(memory.names(self.datadir), [])
        self.store.write("one", "", NOON, NOON)
        self.store.write("two", "", NOON, NOON)    # makes the shared one's versions folder
        self.named("zebra").write("z", "", NOON, NOON)
        self.named("Alpha").write("a", "", NOON, NOON)
        self.assertEqual(memory.names(self.datadir), ["Alpha", "zebra"])

    def test_who_uses_a_memory(self):
        save_instructions(self.datadir, {
            "Talk": {"text": "x", "memory": True},
            "Guard": {"text": "x", "memory": True, "memory_name": "night watch"},
            "Second": {"text": "x", "memory": True, "memory_name": "night watch"},
            "Off": {"text": "x", "memory": False, "memory_name": "night watch"}})
        self.assertEqual(memory.users(self.datadir, ""), ["Talk"])
        self.assertEqual(memory.users(self.datadir, "night watch"), ["Guard", "Second"])
        self.assertEqual(memory.users(self.datadir, "other"), [])

    def test_a_copy_has_the_text_the_diary_and_the_time_but_no_past(self):
        self.store.write("one", "first", NOON, NOON)
        self.store.write("two", "second", NOON, NOON)
        self.store.settle(self.store.begin("a.txt", 1), LATER)
        copy = self.named("trial")
        self.store.copy_to(copy)
        self.assertEqual(copy.memory(), "two")
        self.assertEqual(len(copy.diary()), 2)
        self.assertEqual(copy.last_awake(), self.store.last_awake())
        self.assertEqual(copy.versions(), [])
        copy.write("three", "", NOON, NOON)
        self.assertEqual(self.store.memory(), "two")

    def test_rolling_back_keeps_the_state_it_leaves(self):
        self.store.write("one", "", NOON, NOON)
        self.store.write("two", "", NOON, NOON)
        self.store.roll_back(self.store.versions()[0])
        self.assertEqual(self.store.memory(), "one")
        kept = [path.read_text(encoding="utf-8").strip() for path in self.store.versions()]
        self.assertEqual(sorted(kept), ["one", "two"])

    def test_two_changes_in_one_second_keep_two_states(self):
        for text in ("one", "two", "three"):
            self.store.set_memory(text)
        self.assertEqual(len(self.store.versions()), 2)

    def test_deleting_a_named_memory_removes_its_folder_only(self):
        self.store.write("shared", "", NOON, NOON)
        named = self.named("trial")
        named.write("mine", "entry", NOON, NOON)
        named.delete()
        self.assertFalse(named.folder.exists())
        self.assertEqual(self.store.memory(), "shared")

    def test_deleting_the_shared_memory_keeps_the_named_ones_and_the_setting(self):
        self.store.write("one", "entry", NOON, NOON)
        self.store.write("two", "", NOON, NOON)
        self.store.settle(self.store.begin("a.txt", 1), NOON)
        self.store.settings_file.write_text('{"model": "claude-haiku-5-5"}')
        self.named("trial").write("mine", "", NOON, NOON)
        self.store.delete()
        self.assertFalse(self.store.exists())
        self.assertEqual(self.store.versions(), [])
        self.assertEqual(self.store.diary(), [])
        self.assertEqual(self.named("trial").memory(), "mine")
        self.assertEqual(self.store.model(), "claude-haiku-5-5")

    def test_the_setting_carries_the_name(self):
        settings, warnings = settings_from_entry(
            "A", {"text": "x", "memory": True, "memory_name": "night watch"})
        self.assertEqual((settings.memory, settings.memory_name, warnings),
                         (True, "night watch", []))
        self.assertIn("memory: night watch", describe("A", {
            "text": "x", "memory": True, "memory_name": "night watch"}))

    def test_a_name_without_the_switch_means_nothing(self):
        settings, _ = settings_from_entry("A", {"text": "x", "memory_name": "night watch"})
        self.assertEqual((settings.memory, settings.memory_name), (False, ""))

    def test_a_name_that_will_not_do_gives_a_run_without_memory_not_the_shared_one(self):
        settings, warnings = settings_from_entry(
            "A", {"text": "x", "memory": True, "memory_name": "../elsewhere"})
        self.assertEqual((settings.memory, settings.memory_name), (False, ""))
        self.assertIn("This run has no memory.", warnings[0])

    def test_the_tool_that_manages_instructions_takes_and_checks_the_name(self):
        running = RunSettings(name="Patrol", model="claude-haiku-5-5")
        call = lambda **params: manage_instructions(self.datadir, running, params)  # noqa: E731
        call(action="create", name="Guard", text="Watch", memory=True, memory_name="night watch")
        self.assertEqual(load_instructions(self.datadir)["Guard"]["memory_name"], "night watch")
        self.assertIn('"memory_name": "night watch"', call(action="read", name="Guard"))
        self.assertIn("Error", call(action="update", name="Guard", memory_name="a/b"))
        self.assertIn("Error", call(action="update", name="Guard", memory_name=7))
        self.assertEqual(load_instructions(self.datadir)["Guard"]["memory_name"], "night watch")
        call(action="update", name="Guard", memory_name="")
        self.assertEqual(load_instructions(self.datadir)["Guard"]["memory_name"], "")

    def test_the_command_line_lists_them(self):
        save_instructions(self.datadir, {"Talk": {"text": "x", "memory": True}})
        self.store.write("one two", "entry", NOON, NOON)
        self.named("trial").write("three", "", NOON, NOON)
        shown = io.StringIO()
        with mock.patch.dict("os.environ", {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                redirect_stdout(shown):
            self.assertEqual(memory.main(["list"]), 0)
            self.assertEqual(memory.main(["show", "--name", "trial"]), 0)
            self.assertEqual(memory.main(["show", "--name", "a/b"]), 2)
        text = shown.getvalue()
        self.assertIn("- shared: 2 words, 1 conversation in the diary; used by Talk", text)
        self.assertIn("- trial: 1 word, 0 conversations in the diary; used by no instruction",
                      text)
        self.assertIn("--- What you remember ---\nthree", text)


class ToolTest(StoreCase):
    """manage_memories, as a run with the shared memory calls it."""

    def setUp(self):
        super().setUp()
        self.running = RunSettings(name="Talk", memory=True)
        save_instructions(self.datadir, {
            "Talk": {"text": "x", "memory": True},
            "Guard": {"text": "x", "memory": True, "memory_name": "night watch"}})
        self.store.write("The people I know\nRoman likes tea.", "We talked.", NOON, NOON)
        self.night = memory.Store(self.datadir, "night watch")
        self.night.write("The door was shut.", "A quiet night.", NOON, NOON)

    def call(self, running=None, **params):
        return memory.manage_memories(self.datadir, running or self.running, params)

    def test_list_names_each_memory_its_users_and_the_runs_own(self):
        listed = self.call(action="list")
        self.assertIn("- shared: 7 words, 1 conversation in the diary; used by Talk"
                      "  <- this run's memory", listed)
        self.assertIn("- night watch: 4 words, 1 conversation in the diary; used by Guard\n",
                      listed + "\n")
        self.assertNotIn("no memory of its own", listed)

    def test_list_tells_a_run_without_memory_that_it_has_none(self):
        listed = self.call(RunSettings(name="Plain"), action="list")
        self.assertIn("This run has no memory of its own.", listed)
        self.assertNotIn("<- this run's memory", listed)

    def test_read_gives_the_runs_own_memory_and_diary(self):
        shown = self.call(action="read")
        self.assertIn("Memory 'shared', as it is on disk now (7 words).", shown)
        self.assertIn("----- the text starts -----\n\nThe people I know\nRoman likes tea."
                      "\n\n----- the text ends -----", shown)
        text, diary = shown.split("----- the text ends -----")
        self.assertNotIn("We talked.", text)
        self.assertIn("never goes into 'edit'", diary)
        self.assertIn("## 2026-11-25 12:00 to 2026-11-25 12:00\nWe talked.", diary)

    def test_read_gives_any_memory_by_name(self):
        self.assertIn("The door was shut.", self.call(action="read", name="night watch"))
        self.assertIn("Roman likes tea.",
                      self.call(RunSettings(memory=True, memory_name="night watch"),
                                action="read", name="shared"))
        self.assertIn("(nothing is remembered yet)", self.call(action="read", name="nobody"))

    def test_read_shows_only_the_newest_of_a_long_diary(self):
        for number in range(memory.DIARY_READ + 3):
            self.night.write("m", f"night {number}.", NOON, NOON)
        shown = self.call(action="read", name="night watch")
        self.assertIn(f"Its diary (the newest {memory.DIARY_READ} of "
                      f"{memory.DIARY_READ + 4} entries).", shown)
        self.assertNotIn("A quiet night.", shown)
        self.assertIn(f"night {memory.DIARY_READ + 2}.", shown)

    def test_remember_adds_a_dated_line_under_a_heading_of_its_own(self):
        answer = self.call(action="remember", text="Roman's  cat is\ncalled Miso.")
        self.assertIn("Added to the memory 'shared'.", answer)
        self.assertIn("from the next time you wake", answer)
        lines = self.store.memory().splitlines()
        self.assertEqual(lines[:2], ["The people I know", "Roman likes tea."])
        self.assertEqual(lines[-2], memory.ASKED_HEADING)
        self.assertRegex(lines[-1], r"^- \d+ \w+ \d{4}: Roman's cat is called Miso\.$")
        self.assertEqual(len(self.store.versions()), 1)

    def test_remembering_twice_keeps_one_heading(self):
        self.call(action="remember", text="One.")
        self.call(action="remember", text="Two.")
        text = self.store.memory()
        self.assertEqual(text.count(memory.ASKED_HEADING), 1)
        self.assertTrue(text.splitlines()[-1].endswith(": Two."))
        self.assertTrue(text.splitlines()[-2].endswith(": One."))

    def test_remember_starts_a_memory_that_was_empty(self):
        answer = self.call(action="remember", name="fresh", text="A first thing.")
        self.assertIn("Added to the memory 'fresh'.", answer)
        fresh = memory.Store(self.datadir, "fresh")
        self.assertEqual(fresh.memory().splitlines()[0], memory.ASKED_HEADING)
        self.assertEqual(memory.names(self.datadir), ["fresh", "night watch"])

    def test_remember_needs_a_text_that_is_not_too_long(self):
        self.assertIn("Error: 'text' is required", self.call(action="remember"))
        self.assertIn("Error: 'text' is required", self.call(action="remember", text="  "))
        self.assertIn("is the most", self.call(action="remember",
                                               text="x" * (memory.MAX_REMEMBER_CHARS + 1)))
        self.assertEqual(self.store.versions(), [])

    def test_edit_replaces_the_text_and_keeps_the_old_one(self):
        answer = self.call(action="edit", content="The people I know\nRoman likes coffee.")
        self.assertIn("The memory 'shared' now reads as you gave it (7 words).", answer)
        self.assertIn("kept among its earlier states", answer)
        self.assertEqual(self.store.memory(), "The people I know\nRoman likes coffee.")
        kept = self.store.versions()[0].read_text(encoding="utf-8")
        self.assertIn("Roman likes tea.", kept)
        self.assertEqual(len(self.store.diary()), 1)

    def test_edit_does_not_take_the_diary_for_part_of_the_text(self):
        # What a model did in the first real try: it gave back all that read showed.
        given = ("The people I know\nRoman likes coffee.\n\nDiary:\n\n"
                 "## 2026-11-25 12:00 to 2026-11-25 12:00\nWe talked.")
        self.assertIn("Error: 'content' holds diary entries",
                      self.call(action="edit", content=given))
        whole = self.call(action="read")
        self.assertIn("Error: 'content' holds diary entries",
                      self.call(action="edit", content=whole))
        self.assertIn("Roman likes tea.", self.store.memory())
        self.assertEqual(self.store.versions(), [])
        # A heading of the text's own is not a diary line.
        self.assertIn("now reads as you gave it",
                      self.call(action="edit", content="## About me\nI am here."))

    def test_edit_does_not_write_an_empty_memory(self):
        for content in (None, "", "  \n "):
            self.assertIn("An empty memory is not written", self.call(action="edit",
                                                                     content=content))
        self.assertIn("at most", self.call(action="edit",
                                           content="x" * (memory.MAX_MEMORY_CHARS + 1)))
        self.assertIn("Roman likes tea.", self.store.memory())

    def test_edit_takes_a_text_up_to_the_limit_and_none_longer(self):
        # 120,000 characters: refused until 2027-01-01, when the limit went
        # from 80,000 to 160,000 (and from 40,000 on 2026-12-06).
        text = ("word " * 24_000).strip()
        self.assertIn("The memory 'shared' now reads as you gave it (24000 words).",
                      self.call(action="edit", content=text))
        self.assertEqual(self.store.memory(), text)
        at_the_limit = "y" * memory.MAX_MEMORY_CHARS
        self.assertIn("now reads as you gave it",
                      self.call(action="edit", content=at_the_limit))
        self.assertIn("'content' is 160,001 characters; a memory holds 160,000 at most",
                      self.call(action="edit", content=at_the_limit + "y"))
        self.assertEqual(self.store.memory(), at_the_limit)

    def test_a_run_without_memory_must_say_which_one_it_means(self):
        plain = RunSettings(name="Plain")
        for params in ({"action": "read"}, {"action": "remember", "text": "x"},
                       {"action": "edit", "content": "x"}, {"action": "copy", "new_name": "c"}):
            self.assertIn("Error: this run has no memory of its own", self.call(plain, **params))
        self.assertIn("Added to the memory 'night watch'.",
                      self.call(plain, action="remember", name="night watch", text="A fox."))

    def test_a_run_with_a_named_memory_means_that_one(self):
        guard = RunSettings(name="Guard", memory=True, memory_name="night watch")
        self.call(guard, action="remember", text="A fox came by.")
        self.assertIn("A fox came by.", self.night.memory())
        self.assertNotIn("fox", self.store.memory())

    def test_a_name_that_will_not_do_is_an_error(self):
        for params in ({"action": "read", "name": "../x"},
                       {"action": "remember", "name": "a/b", "text": "x"},
                       {"action": "copy", "new_name": "versions"},
                       {"action": "copy", "new_name": "a.b"}):
            self.assertTrue(self.call(**params).startswith("Error:"), params)
        self.assertEqual(memory.names(self.datadir), ["night watch"])

    def test_copy_makes_a_second_memory(self):
        answer = self.call(action="copy", new_name="trial")
        self.assertIn("Copied the memory 'shared' to 'trial'.", answer)
        self.assertEqual(memory.Store(self.datadir, "trial").memory(), self.store.memory())
        self.assertIn("Copied the memory 'night watch' to 'second'.",
                      self.call(action="copy", name="night watch", new_name="second"))

    def test_copy_refuses_an_empty_source_a_taken_name_and_no_name(self):
        self.assertIn("already", self.call(action="copy", new_name="night watch"))
        self.assertIn("nothing to copy", self.call(action="copy", name="nobody", new_name="c"))
        self.assertIn("'new_name' is required", self.call(action="copy"))
        self.assertEqual(self.night.memory(), "The door was shut.")

    def test_it_does_not_delete_or_go_back(self):
        for action in ("delete", "roll_back"):
            answer = self.call(action=action, name="night watch")
            self.assertIn("does not delete a memory", answer)
        self.assertTrue(self.night.exists())
        self.assertIn("Unknown action", self.call(action="wipe"))

    def test_the_tools_own_list_of_actions_has_no_delete(self):
        from robot.meta import MANAGE_MEMORIES_TOOL

        actions = MANAGE_MEMORIES_TOOL["input_schema"]["properties"]["action"]["enum"]
        self.assertEqual(actions, ["list", "read", "remember", "edit", "copy"])


class QuietAgent(Agent):
    """An Agent without the machine's own tools, which differ from place to place."""

    def tool_registry(self):
        machine = set(available_tools())
        return {name: tool for name, tool in super().tool_registry().items()
                if name not in machine}


class AgentTest(StoreCase):
    def make(self, script, lines="", interrupts=None, **settings):
        self.console, self.out = piped_console(lines, interrupts=interrupts)
        self.client = FakeClient(script)
        settings.setdefault("text", "Hi Otto")
        settings.setdefault("conversational", True)
        settings.setdefault("memory", True)
        return QuietAgent(settings=RunSettings(**settings), console=self.console,
                          datadir=self.datadir, get_client=lambda: self.client)

    def system_text(self, request):
        return "\n".join(block["text"] for block in request["system"])

    def test_the_setting_comes_from_the_entry_and_is_off_unless_asked_for(self):
        self.assertFalse(settings_from_entry("A", {"text": "x"})[0].memory)
        self.assertTrue(settings_from_entry("A", {"text": "x", "memory": True})[0].memory)

    def test_the_tool_that_manages_instructions_sets_and_shows_it(self):
        running = RunSettings(name="Patrol", model="claude-haiku-5-5")
        manage_instructions(self.datadir, running,
                            {"action": "create", "name": "Talk", "text": "Hi", "memory": True})
        library = load_instructions(self.datadir)
        self.assertIs(library["Talk"]["memory"], True)
        shown = manage_instructions(self.datadir, running, {"action": "read", "name": "Talk"})
        self.assertIn('"memory": true', shown)
        manage_instructions(self.datadir, running,
                            {"action": "update", "name": "Talk", "memory": False})
        self.assertIs(load_instructions(self.datadir)["Talk"]["memory"], False)
        self.assertIn("memory", describe("Talk", library["Talk"]))

    def test_the_interfaces_top_row_names_it(self):
        from robot.tui.app import describe_instruction

        manage_instructions(self.datadir, RunSettings(model="claude-haiku-5-5"),
                            {"action": "create", "name": "Talk", "text": "Hi", "memory": True})
        self.assertEqual(describe_instruction(self.datadir, "Talk")[-1], "memory")

    def test_a_run_with_a_named_memory_reads_and_writes_that_one_only(self):
        self.store.write("Roman likes tea.", "", NOON, NOON)
        named = memory.Store(self.datadir, "night watch")
        named.write("The door was shut.", "", NOON, NOON)
        agent = self.make([reply(text_block("Hello.")), reply(text_block("Noted.")),
                           reply(text_block(REMEMBERED))],
                          lines="The window is open\n", memory_name="night watch")
        agent.run()
        told = self.system_text(self.client.requests[0])
        self.assertIn("The door was shut.", told)
        self.assertNotIn("Roman likes tea.", told)
        self.assertIn("<old_memory>\nThe door was shut.",
                      self.client.requests[-1]["messages"][0]["content"])
        self.assertIn("The people I know", named.memory())
        self.assertEqual(self.store.memory(), "Roman likes tea.")
        self.assertEqual(self.store.diary(), [])
        self.assertEqual(len(named.diary()), 1)

    def test_what_the_tool_adds_during_a_run_is_what_the_remembering_starts_from(self):
        added = tool_use("manage_memories", {"action": "remember", "text": "The cat is Miso."})
        agent = self.make([reply(added), reply(text_block("Noted.")), reply(text_block("Yes.")),
                           reply(text_block(REMEMBERED))],
                          lines="Thank you\n", meta=True)
        agent.run()
        self.assertEqual(self.client.remaining, 0)
        material = self.client.requests[-1]["messages"][0]["content"]
        self.assertIn("<old_memory>\n" + memory.ASKED_HEADING, material)
        self.assertIn("The cat is Miso.", material.split("</old_memory>")[0])
        self.assertIn("[tool: manage_memories:", material.split("<transcript>")[1])
        # The run's own prompt was fixed before the tool was called.
        self.assertNotIn("The cat is Miso.", self.system_text(self.client.requests[1]))

    def test_a_run_without_memory_is_as_before(self):
        agent = self.make([reply(text_block("Hello."))], memory=False, conversational=False)
        self.assertEqual(agent.run(), "completed")
        self.assertEqual(len(self.client.requests), 1)
        self.assertNotIn("Your memory.", self.system_text(self.client.requests[0]))
        self.assertFalse(self.store.folder.exists())
        # And it is not to know of the runs before it: no search of them.
        self.assertNotIn("search_chats", self.tool_names(self.client.requests[0]))

    # -- looking into the earlier conversations (robot/recall.py) --------------

    def tool_names(self, request):
        return [tool["name"] for tool in request.get("tools", [])]

    def test_a_run_with_memory_can_search_its_conversations_and_is_told_so(self):
        self.make([reply(text_block("Hello."))]).run()
        request = self.client.requests[0]
        names = self.tool_names(request)
        self.assertIn("search_chats", names)
        self.assertLess(names.index("conversation_cost"), names.index("search_chats"))
        told = self.system_text(request)
        self.assertIn("look for it with the search_chats tool", told)
        self.assertNotIn("grep", told)

    def test_blocked_it_is_not_offered_and_the_run_is_told_of_the_shell_as_before(self):
        self.make([reply(text_block("Hello."))], blocked_tools=["search_chats"]).run()
        request = self.client.requests[0]
        self.assertNotIn("search_chats", self.tool_names(request))
        told = self.system_text(request)
        self.assertIn("search those files with the shell tool (grep, for example)", told)
        self.assertNotIn("search_chats", told)

    def test_the_tool_finds_a_conversation_of_this_memory_and_not_the_one_it_is_in(self):
        chats = self.datadir.chats_dir
        (chats / "Otto_2026-12-30_101500.txt").write_text(
            "=== x ===\nyou> Hi Otto\nrobot> Hello.\nyou> My neighbour keeps bees.\n"
            "robot> A lively garden.\n", encoding="utf-8")
        (chats / "Somebody Else_2026-12-30_111500.txt").write_text(
            "=== x ===\nyou> Hi\nrobot> Hello.\nyou> The bees are mine.\nrobot> Good.\n",
            encoding="utf-8")
        asked = tool_use("search_chats", {"query": "Who keeps bees?"}, "s")
        # It speaks of bees itself before it looks, so that its own chat
        # would be found if it were looked through.
        agent = self.make([reply(text_block("Bees? Let me look."), asked),
                           reply(text_block("Your neighbour does."))], name="Otto")
        self.assertEqual(agent.run(), "completed")
        result = agent.messages[2]["content"][0]["content"]
        self.assertIn("1 passage from earlier conversations of 'Otto'", result)
        self.assertIn("1. Otto_2026-12-30_101500 (Wednesday 30 December 2026, 10:15)", result)
        self.assertIn("you: My neighbour keeps bees.", result)
        self.assertNotIn("Somebody Else", result)
        self.assertNotIn(agent.chat_stem, result)
        own = (chats / f"{agent.chat_stem}.txt").read_text(encoding="utf-8")
        self.assertLess(own.index("robot> Bees? Let me look."), own.index("[tool: search_chats"))
        self.assertIn("[tool: search_chats:", self.out.getvalue())

    def test_when_it_is_over_the_conversation_is_handed_to_the_index(self):
        with mock.patch.object(recall, "index_in_background") as handed:
            self.make([reply(text_block("Hello."))]).run()
        handed.assert_called_once_with(self.datadir)

    def test_not_handed_over_where_there_is_nothing_to_or_no_time_for_it(self):
        with mock.patch.object(recall, "index_in_background") as handed:
            # The tool is blocked: nothing looks into the index.
            self.make([reply(text_block("Hello."))], blocked_tools=["search_chats"]).run()
            # No memory: it has no such tool.
            self.make([reply(text_block("Hello."))], memory=False, conversational=False).run()
            # The program is being closed.
            interrupts = NoWaitInterrupts()

            def closing(_request):
                interrupts.stop.set()
                return reply(text_block("Hello."))

            self.make([closing], interrupts=interrupts).run()
            # The Pi is about to be powered off.
            going = self.make([reply(text_block("Hello."))])
            going._powers_off = lambda: True
            going._rest_head = lambda: None
            with mock.patch("robot.agent.power.power_off"):
                going.run()
        handed.assert_not_called()

    def test_the_run_is_told_its_memory_in_the_block_that_is_not_cached(self):
        self.store.write("Roman likes tea.", "We talked about tea.", NOON, NOON)
        agent = self.make([reply(text_block("Hello."))])
        agent.run()
        blocks = self.client.requests[0]["system"]
        self.assertNotIn("Roman likes tea.", blocks[0]["text"])
        self.assertIn("cache_control", blocks[0])
        self.assertIn("Roman likes tea.", blocks[1]["text"])
        self.assertNotIn("cache_control", blocks[1])
        self.assertTrue(blocks[1]["text"].rstrip().endswith(agent.run_facts.split("\n\n")[-1]))
        self.assertIn("About this run", blocks[1]["text"])

    def test_the_conversation_is_remembered_when_the_run_ends(self):
        agent = self.make([reply(text_block("Hello.")), reply(text_block("Noted.")),
                           reply(text_block(REMEMBERED), model="claude-sonnet-5-6")],
                          lines="I like tea\n")
        self.assertEqual(agent.run(), "completed")
        self.assertEqual(self.client.remaining, 0)
        self.assertIn("Roman likes tea.", self.store.memory())
        self.assertEqual(len(self.store.diary()), 1)
        self.assertEqual(load_store(self.store.state_file)["pending"], [])
        shown = self.out.getvalue()
        self.assertIn("Remembering this conversation...", shown)
        self.assertIn("Remembered, by claude-sonnet-5-6: ", shown)
        self.assertNotIn("nothing new for the memory", shown)
        # The call that remembers is sent what was said, and no tools.
        sent = self.client.requests[-1]
        self.assertEqual(sent["model"], memory.DEFAULT_MODEL)
        self.assertNotIn("tools", sent)
        self.assertIn("you> I like tea", sent["messages"][0]["content"])
        # It asks for no cache, which nothing would read back. The run's own
        # calls do: each reads the one before it.
        self.assertNotIn("cache_control", repr(sent))
        for own in self.client.requests[:-1]:
            self.assertIn("cache_control", repr(own["system"]))
            self.assertIn("cache_control", repr(own["messages"]))

    def test_its_cost_is_on_the_runs_own_line_of_the_cost_log(self):
        agent = self.make([reply(text_block("Hello."), model="claude-haiku-5-5"),
                           reply(text_block("Noted."), model="claude-haiku-5-5"),
                           reply(text_block(REMEMBERED), model="claude-sonnet-5-6",
                                 usage_=usage(input_tokens=1000, output_tokens=500))],
                          lines="I like tea\n", model="claude-haiku-5-5")
        agent.run()
        self.assertIn("claude-sonnet-5-6", agent.run_cost.per_model)
        self.assertIn("claude-haiku-5-5", agent.run_cost.per_model)
        lines = self.datadir.costlog_file.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("claude-sonnet-5-6", lines[0])

    def test_each_call_of_the_remembering_has_its_line_and_its_cost(self):
        self.store.write(MEMORY, "", NOON, NOON)
        agent = self.make([reply(text_block("Hello."), model="claude-haiku-5-5"),
                           reply(text_block("Noted."), model="claude-haiku-5-5"),
                           reply(text_block(changed("<remove>milk</remove>")),
                                 model="claude-sonnet-5-6"),
                           reply(text_block(REMEMBERED), model="claude-sonnet-5-6")],
                          lines="I like tea\n", model="claude-haiku-5-5")
        agent.run()
        shown = self.out.getvalue()
        self.assertIn("Remembered, by claude-sonnet-5-6", shown)
        self.assertIn("Written whole, by claude-sonnet-5-6", shown)
        self.assertEqual(agent.run_cost.per_model["claude-sonnet-5-6"][1], 200)

    def test_a_conversation_that_brings_nothing_new_says_so(self):
        agent = self.make([reply(text_block("Hello."), model="claude-haiku-5-5"),
                           reply(text_block("It is noon."), model="claude-haiku-5-5"),
                           reply(text_block(changed(diary="Roman asked the time.")),
                                 model="claude-sonnet-5-6")],
                          lines="What time is it\n", model="claude-haiku-5-5")
        self.assertEqual(agent.run(), "completed")
        shown = self.out.getvalue()
        self.assertIn("Remembered, by claude-sonnet-5-6, nothing new for the memory: ", shown)
        self.assertNotIn("was not put into memory", shown)
        self.assertFalse(self.store.memory_file.exists())
        self.assertEqual(len(self.store.diary()), 1)
        self.assertEqual(load_store(self.store.state_file)["pending"], [])
        # The call was made: it is on the run's line of the cost log.
        lines = self.datadir.costlog_file.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("claude-sonnet-5-6", lines[0])

    def test_nothing_to_keep_is_not_asked_for_again_at_the_next_start(self):
        # Until 2026-12-27 an empty memory in the reply was a failure: the run
        # stayed noted, and every later start with that memory made, and paid
        # for, the same calls again.
        nothing = "<memory>\n</memory>\n<diary>\nRoman asked the time.\n</diary>"
        agent = self.make([reply(text_block("Hello.")), reply(text_block("It is noon.")),
                           reply(text_block(changed("nothing"))), reply(text_block(nothing))],
                          lines="What time is it\n")
        agent.run()
        self.assertEqual(self.client.remaining, 0)
        shown = self.out.getvalue()
        self.assertIn("nothing new for the memory", shown)
        self.assertNotIn("was not put into memory", shown)
        self.assertEqual(load_store(self.store.state_file)["pending"], [])
        again = self.make([reply(text_block("Hello."))])
        again.run()
        self.assertEqual(len(self.client.requests), 1)
        self.assertNotIn("Remembering an earlier conversation", self.out.getvalue())
        # What the next run is told: the diary, and no memory to speak of.
        told = self.system_text(self.client.requests[0])
        self.assertIn("Roman asked the time.", told)
        self.assertNotIn("--- What you remember ---", told)

    def test_a_run_nobody_replied_to_is_not_sent_anywhere(self):
        agent = self.make([reply(text_block("Hello."))])
        agent.run()
        self.assertEqual(len(self.client.requests), 1)
        self.assertEqual(self.store.memory(), "")
        self.assertNotEqual(self.store.last_awake(), "")

    def test_a_failure_to_remember_warns_and_leaves_the_run_noted(self):
        agent = self.make([reply(text_block("Hello.")), reply(text_block("Noted.")),
                           reply(text_block("Sorry."))], lines="I like tea\n")
        self.assertEqual(agent.run(), "completed")
        self.assertIn("was not put into memory", self.out.getvalue())
        self.assertEqual(len(load_store(self.store.state_file)["pending"]), 1)
        self.assertTrue(self.datadir.costlog_file.exists())

    def test_a_program_that_is_being_closed_leaves_it_for_the_next_start(self):
        interrupts = NoWaitInterrupts()

        def closing(_request):
            interrupts.stop.set()
            return reply(text_block("Hello."))

        agent = self.make([closing], interrupts=interrupts, lines="I like tea\n")
        agent.run()
        self.assertEqual(len(self.client.requests), 1)
        self.assertIn("will be remembered at the next start", self.out.getvalue())
        self.assertEqual(len(load_store(self.store.state_file)["pending"]), 1)

    def test_told_that_nobody_is_there_it_is_remembered_then_and_there(self):
        # The watch's word (SIGUSR1) is no stop. The conversation ends where
        # it waits for the next message, and the run is wound down as after
        # any conversation: until 2027-01-01 the watch closed the program,
        # and the remembering was left for the next start, before its
        # greeting.
        interrupts = NoWaitInterrupts()
        said = []

        def nobody_there(_request):
            interrupts.gone.set()
            return reply(text_block("Noted."))

        def remembering(_request):
            # What the watch reads while the call is under way.
            record = load_store(costs.progress_path(self.datadir.runs_dir, os.getpid()))
            said.append(record.get("ending"))
            return reply(text_block(REMEMBERED))

        agent = self.make([reply(text_block("Hello.")), nobody_there, remembering],
                          interrupts=interrupts, lines="I like tea\nnever read\n")
        self.assertEqual(agent.run(), "completed")
        self.assertEqual(len(self.client.requests), 3)
        shown = self.out.getvalue()
        self.assertIn("Conversation ended.", shown)
        self.assertIn("Remembered, by", shown)
        self.assertNotIn("will be remembered at the next start", shown)
        self.assertNotIn("never read", shown)
        self.assertEqual(said, [GONE])
        self.assertEqual(load_store(self.store.state_file)["pending"], [])
        self.assertIn("Roman likes tea.", self.store.memory())

    def test_told_so_in_the_middle_of_a_reply_it_is_remembered_too(self):
        interrupts = NoWaitInterrupts()
        said = []

        def cut_short(_request):
            interrupts.gone.set()
            return InterruptDuring(reply(text_block("One, two, three")), interrupts)

        def remembering(_request):
            record = load_store(costs.progress_path(self.datadir.runs_dir, os.getpid()))
            said.append(record.get("ending"))
            return reply(text_block(REMEMBERED))

        agent = self.make([reply(text_block("Hello.")), cut_short, remembering],
                          interrupts=interrupts, lines="Count to a hundred\n")
        agent.run()
        self.assertEqual(len(self.client.requests), 3)
        self.assertIn("Remembered, by", self.out.getvalue())
        self.assertEqual(said, [GONE])
        self.assertEqual(load_store(self.store.state_file)["pending"], [])

    def test_that_word_does_not_cut_a_remembering_that_is_under_way(self):
        # The person ended it in the moment the watch sent its word: the
        # conversation is over already, and its remembering goes on.
        interrupts = NoWaitInterrupts()

        def remembering(_request):
            self.assertTrue(interrupts.over)
            with interrupts.raisable():      # as the call is, while it waits
                interrupts._on_gone(None, None)
            return reply(text_block(REMEMBERED))

        agent = self.make([reply(text_block("Hello.")), reply(text_block("Noted.")), remembering],
                          interrupts=interrupts, lines="I like tea\n\n")
        self.assertEqual(agent.run(), "completed")
        shown = self.out.getvalue()
        self.assertIn("Remembered, by", shown)
        self.assertNotIn("was not put into memory", shown)
        self.assertEqual(load_store(self.store.state_file)["pending"], [])
        # The interface runs its next run on the same Interrupts: that run's
        # conversation is not over before it has begun.
        self.assertTrue(interrupts.over)
        interrupts.gone.clear()  # as the interface does between two runs
        began = []

        def first(_request):
            began.append(interrupts.over)
            return reply(text_block("Hello."))

        self.make([first], interrupts=interrupts).run()
        self.assertEqual(began, [False])
        self.assertTrue(interrupts.over)  # wound down in its turn

    def test_a_stop_after_that_word_still_leaves_it_for_the_next_start(self):
        # The program is closed while it finishes (Quit, the watch's five
        # minutes): the stronger of the two holds.
        interrupts = NoWaitInterrupts()

        def both(_request):
            interrupts.gone.set()
            interrupts.stop.set()
            return reply(text_block("Noted."))

        agent = self.make([reply(text_block("Hello.")), both], interrupts=interrupts,
                          lines="I like tea\n")
        agent.run()
        self.assertEqual(len(self.client.requests), 2)
        self.assertIn("will be remembered at the next start", self.out.getvalue())
        self.assertEqual(len(load_store(self.store.state_file)["pending"]), 1)

    def test_the_next_start_makes_up_for_a_run_that_never_remembered(self):
        earlier = self.store.begin(self.transcript(), 999999, "an earlier start", now=NOON)
        self.assertTrue(earlier)
        agent = self.make([reply(text_block(REMEMBERED)), reply(text_block("Hello."))])
        with mock.patch.object(costs, "process_is_robot", lambda pid: False):
            agent.run()
        self.assertIn("Remembering an earlier conversation first...", self.out.getvalue())
        # The first call remembered; the run itself was then told the result.
        self.assertNotIn("tools", self.client.requests[0])
        self.assertIn("Roman likes tea.", self.system_text(self.client.requests[1]))
        self.assertEqual(load_store(self.store.state_file)["pending"], [])

    def test_a_dry_run_shows_the_memory_and_remembers_nothing(self):
        self.store.write("Roman likes tea.", "", NOON, NOON)
        self.store.begin(self.transcript(), 999999, "an earlier start", now=NOON)
        self.console, self.out = piped_console("")
        agent = QuietAgent(settings=RunSettings(text="Hi", memory=True), console=self.console,
                           datadir=self.datadir, get_client=lambda: self.fail("no client"),
                           dry_run=True)
        agent.run()
        self.assertIn("Roman likes tea.", self.out.getvalue())
        self.assertEqual(len(load_store(self.store.state_file)["pending"]), 1)

    def test_the_transcript_of_the_run_is_what_was_noted(self):
        agent = self.make([reply(text_block("Hello."))])
        noted = []
        real = memory.Store.begin

        def begin(store, transcript, *rest, **more):
            noted.append(Path(transcript))
            return real(store, transcript, *rest, **more)

        with mock.patch.object(memory.Store, "begin", begin):
            agent.run()
        self.assertEqual(noted, [self.datadir.chats_dir / f"{agent.chat_stem}.txt"])


if __name__ == "__main__":
    unittest.main()
