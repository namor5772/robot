"""Finding a passage of an earlier conversation: the passages, the model's
word pieces, the index, the search, the tool and the command line.

No model and no network: where numbers are needed, a stand-in gives a few by
which words a text has. The tests that put numbers side by side need numpy,
which the real model needs too, and are skipped without it.
"""

import contextlib
import importlib.util
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from robot import chats, instructions, recall
from robot.datastore import DataDir
from robot.instructions import RunSettings

HAS_NUMPY = importlib.util.find_spec("numpy") is not None

TALK = """=== Talk_2026-12-30_101500 | claude-haiku-5-5 | Low ===
you> Tell me your name and ask if I want to chat.
robot> I'm Otto. Do you want to chat?
  call 1: $0.0010 this call  |  $0.00 total  (in:4  out:12)
you> (heard) My neighbour keeps bees, and his dog is called Bracken.
robot> Bees and a dog called Bracken: that is a lively garden.
And a second line of the same reply.
  call 2: $0.0011 this call
[tool: run_shell_command: {"command": "date"}]
robot asks> Shall I look the weather up?
you> What is the weather like in Tarn?
robot> I cannot look outside, but I can look it up for you.
  Conversation ended.
Remembering this conversation...
  Remembered, by claude-sonnet-5-6: $0.0040 this call
"""
LOUD = """=== Talk_2026-12-31_090000 | claude-haiku-5-5 | Low ===
you> Tell me your name and ask if I want to chat.
robot> I'm Otto. Do you want to chat?
you> The firecrackers were very loud last night.
robot> I hope nobody lost an eyebrow.
"""
OTHERS = """=== Night Watch_2026-12-31_230000 | claude-haiku-5-5 | Low ===
you> Keep watch.
robot> I will.
you> The bees are asleep and the dog Bracken is with me.
robot> Then all is well.
"""


class DataCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.datadir = DataDir(folder.name)
        self.datadir.ensure()
        self.index = recall.Index(self.datadir)
        self.addCleanup(self.index.close)

    def chat(self, stem, text):
        path = self.datadir.chats_dir / f"{stem}.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def three(self):
        self.chat("Talk_2026-12-30_101500", TALK)
        self.chat("Talk_2026-12-31_090000", LOUD)
        self.chat("Night Watch_2026-12-31_230000", OTHERS)
        return self.index.refresh()

    def found(self, query, **how):
        return [(entry["chat"], entry["line"]) for entry in self.index.search(query, **how)]


class ByTopic:
    """A stand-in for the model: a text's numbers say which of a few topics
    its words belong to, so 'fireworks' lies beside 'firecrackers'."""

    TOPICS = (("bee", "dog", "bracken"), ("firecracker", "firework", "loud", "bang"),
              ("weather", "rain", "tarn"))

    def __init__(self):
        import numpy

        self.numpy = numpy
        self.asked = []

    def embed(self, texts):
        rows = []
        for text in texts:
            self.asked.append(text)
            low = text.lower()
            row = self.numpy.array([float(sum(low.count(word) for word in topic))
                                    for topic in self.TOPICS] + [0.01], dtype=self.numpy.float32)
            rows.append(row / float(self.numpy.linalg.norm(row)))
        return rows


class AChatsName(unittest.TestCase):
    def test_the_instruction_and_the_time_are_read_from_it(self):
        self.assertEqual(recall.chat_parts("JustChat_2027-01-01_065733"),
                         ("JustChat", datetime(2027, 1, 1, 6, 57, 33)))
        # A second run of the same second has its process number at the end,
        # and an instruction's own name may hold an underscore or a space.
        self.assertEqual(recall.chat_parts("ZZ Mem S_2027-01-01_084140_1234_2"),
                         ("ZZ Mem S", datetime(2027, 1, 1, 8, 41, 40)))
        self.assertEqual(recall.chat_parts("JustChat_TEXT_2026-12-31_195915")[0], "JustChat_TEXT")

    def test_a_name_without_a_time_is_all_instruction(self):
        self.assertEqual(recall.chat_parts("notes"), ("notes", None))
        self.assertEqual(recall.chat_parts("Talk_2026-13-45_999999"), ("Talk", None))


class WhatWasSaid(unittest.TestCase):
    def test_the_messages_without_the_task_and_without_what_the_program_noted(self):
        self.assertEqual(recall.turns(TALK), [
            (3, "robot", "I'm Otto. Do you want to chat?"),
            (5, "you", "My neighbour keeps bees, and his dog is called Bracken."),
            (6, "robot", "Bees and a dog called Bracken: that is a lively garden. "
                         "And a second line of the same reply."),
            (10, "robot", "Shall I look the weather up?"),
            (11, "you", "What is the weather like in Tarn?"),
            (12, "robot", "I cannot look outside, but I can look it up for you.")])

    def test_a_task_of_several_lines_is_left_out_whole(self):
        text = "=== x ===\nyou> Do this:\nfirst one thing\nthen another\nrobot> Done.\n"
        self.assertEqual(recall.turns(text), [(5, "robot", "Done.")])

    def test_nothing_said_is_no_messages(self):
        self.assertEqual(recall.turns(""), [])
        self.assertEqual(recall.turns("=== x ===\nyou> Say hello.\n  call 1: $0.01\n"), [])
        self.assertEqual(recall.passages(""), [])

    def test_a_short_chat_is_one_passage_with_who_said_what(self):
        (line, text), = recall.passages(TALK)
        self.assertEqual(line, 3)
        self.assertTrue(text.startswith("robot: I'm Otto. Do you want to chat?\n"
                                        "you: My neighbour keeps bees"))
        self.assertNotIn("call 1", text)
        self.assertNotIn("run_shell_command", text)
        self.assertNotIn("Remember", text)

    def chat_of(self, *lengths):
        lines = ["=== x ===", "you> The task."]
        for number, length in enumerate(lengths):
            who = "you" if number % 2 == 0 else "robot"
            lines.append(f"{who}> " + " ".join(f"w{number}" for _ in range(length)))
        return "\n".join(lines) + "\n"

    def test_a_long_chat_is_cut_where_a_message_ends(self):
        found = recall.passages(self.chat_of(50, 50, 50, 50), words=110)
        self.assertEqual([line for line, _text in found], [3, 5])
        for _line, text in found:
            self.assertLessEqual(len(text.split()), 110)
        # Every message is in a passage, whole, and in none twice: these are
        # too long to be said again at the next one's start.
        joined = "\n".join(text for _line, text in found)
        for number in range(4):
            self.assertEqual(joined.count(" ".join([f"w{number}"] * 50)), 1)
        # Two that do not fit together are a passage each.
        self.assertEqual([line for line, _text in
                          recall.passages(self.chat_of(60, 60, 60), words=110)], [3, 4, 5])

    def test_a_short_last_message_is_said_again_so_an_answer_keeps_its_question(self):
        found = recall.passages(self.chat_of(100, 8, 100), words=110)
        self.assertEqual(len(found), 2)
        question = "robot: " + " ".join(["w1"] * 8)
        self.assertTrue(found[0][1].endswith(question))
        self.assertTrue(found[1][1].startswith(question))
        self.assertEqual(found[1][0], 4)

    def test_a_message_far_too_long_is_cut_into_several(self):
        found = recall.passages(self.chat_of(500), words=110)
        self.assertEqual(len(found), 5)
        self.assertEqual({line for line, _text in found}, {3})
        self.assertEqual(sum(text.count("w0") for _line, text in found), 500)


class TheModelsWordPieces(unittest.TestCase):
    """The cases are those of the tests BERT's own tokenizer has."""

    def setUp(self):
        self.pieces = recall.WordPieces(
            ["[UNK]", "[CLS]", "[SEP]", "want", "##want", "##ed", "wa", "un", "runn", "##ing", ","])

    def test_small_letters_no_accents_and_every_mark_a_word_of_its_own(self):
        words = recall.WordPieces.words
        self.assertEqual(words(" \tHeLLo!how  \n Are yoU?  "),
                         ["hello", "!", "how", "are", "you", "?"])
        self.assertEqual(words("H\u00e9llo"), ["hello"])
        self.assertEqual(words("ah\u535a\u63a8zz"), ["ah", "\u535a", "\u63a8", "zz"])
        self.assertEqual(words("a\x00b\ufffdc\u200dd"), ["abcd"])
        self.assertEqual(words("don't"), ["don", "'", "t"])
        self.assertEqual(words(""), [])

    def test_a_word_is_the_longest_pieces_the_vocabulary_has(self):
        self.assertEqual(self.pieces.encode("UNwant\u00e9d,running"), [1, 7, 4, 5, 10, 8, 9, 2])
        self.assertEqual(self.pieces.encode("unwantedX running"), [1, 0, 8, 9, 2])
        self.assertEqual(self.pieces.encode(""), [1, 2])
        self.assertEqual(self.pieces.pieces("w" * 101), [0])

    def test_no_more_pieces_than_the_model_reads(self):
        numbers = self.pieces.encode("running " * 400, limit=16)
        self.assertEqual(len(numbers), 16)
        self.assertEqual((numbers[0], numbers[-1]), (1, 2))


class AQuestionsWords(unittest.TestCase):
    def test_the_commonest_words_are_left_out(self):
        self.assertEqual(recall.word_query("What did he say about the bees, and his dog?"),
                         '"bees" OR "dog"')

    def test_a_question_of_nothing_else_keeps_them(self):
        self.assertEqual(recall.word_query("who was it"), '"who" OR "was" OR "it"')

    def test_marks_that_mean_something_to_the_index_cannot_get_in(self):
        self.assertEqual(recall.word_query('bees" OR NEAR(x) * dog\'s -rex'),
                         '"bees" OR "near" OR "dogs" OR "rex"')
        self.assertEqual(recall.word_query("Bees bees BEES"), '"bees"')

    def test_nothing_to_look_for(self):
        for empty in ("", None, "?! ..."):
            self.assertEqual(recall.word_query(empty), "")


class TheIndex(DataCase):
    def test_new_chats_are_taken_in_once(self):
        self.assertEqual(self.three(), {"new": 3, "changed": 0, "gone": 0, "passages": 3})
        self.assertEqual(self.index.refresh(), {"new": 0, "changed": 0, "gone": 0, "passages": 0})
        told = self.index.status()
        self.assertEqual((told["chats"], told["passages"], told["with_numbers"]), (3, 3, 0))
        self.assertEqual(told["by_instruction"], [("Talk", 2), ("Night Watch", 1)])

    def test_a_chat_that_has_grown_is_taken_in_again_and_one_that_is_gone_is_dropped(self):
        self.three()
        path = self.chat("Talk_2026-12-31_090000",
                         LOUD + "you> And the cat hid under the bed.\nrobot> Poor cat.\n")
        os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
        self.assertEqual(self.index.refresh(),
                         {"new": 0, "changed": 1, "gone": 0, "passages": 1})
        self.assertEqual(self.found("cat"), [("Talk_2026-12-31_090000", 3)])
        (self.datadir.chats_dir / "Talk_2026-12-30_101500.txt").unlink()
        self.assertEqual(self.index.refresh()["gone"], 1)
        self.assertEqual(self.found("bees"), [("Night Watch_2026-12-31_230000", 3)])
        self.assertEqual(self.index.status()["chats"], 2)

    def test_the_chat_of_the_run_that_asks_is_left_out(self):
        self.chat("Talk_2026-12-30_101500", TALK)
        self.chat("Talk_2026-12-31_090000", LOUD)
        self.index.refresh(skip={"Talk_2026-12-31_090000"})
        self.assertEqual(self.found("firecrackers"), [])
        self.assertEqual(self.found("bees"), [("Talk_2026-12-30_101500", 3)])
        # Left out, it is not taken for one that has gone either.
        self.index.refresh()
        self.assertEqual(self.index.refresh(skip={"Talk_2026-12-31_090000"})["gone"], 0)
        self.assertEqual(self.found("firecrackers"), [("Talk_2026-12-31_090000", 3)])

    def test_a_file_that_is_no_chat_does_no_harm(self):
        self.chat("notes", "just some lines\nwith nothing said\n")
        (self.datadir.chats_dir / "Talk_2026-12-30_101500.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.index.refresh(), {"new": 1, "changed": 0, "gone": 0, "passages": 0})

    def test_no_saved_chats_at_all(self):
        self.assertEqual(self.index.refresh(), {"new": 0, "changed": 0, "gone": 0, "passages": 0})
        self.assertEqual(self.found("anything"), [])

    def test_a_file_that_is_no_index_any_more_is_put_aside_and_made_anew(self):
        # What a power cut in the middle of a write to the card can leave.
        self.three()
        self.index.close()
        self.index.path.write_bytes(b"this is no database " * 300)
        self.assertEqual(self.index.refresh(), {"new": 3, "changed": 0, "gone": 0, "passages": 3})
        self.assertEqual(self.found("firecracker"), [("Talk_2026-12-31_090000", 3)])
        aside = Path(str(self.index.path) + ".damaged")
        self.assertTrue(aside.read_bytes().startswith(b"this is no database"))

    def test_what_is_damaged_and_what_is_not(self):
        self.assertTrue(recall.damaged(sqlite3.DatabaseError("database disk image is malformed")))
        self.assertTrue(recall.damaged(sqlite3.DatabaseError("file is not a database")))
        self.assertFalse(recall.damaged(sqlite3.OperationalError("database is locked")))
        self.assertFalse(recall.damaged(OSError("malformed")))
        # By the error's number where it has one, whatever its words: 267 is
        # a damaged part of the word index (11, and where: 1).
        for number, expected in ((11, True), (267, True), (26, True), (5, False), (1, False)):
            error = sqlite3.DatabaseError("fts5: some words of its own")
            error.sqlite_errorcode = number
            self.assertEqual(recall.damaged(error), expected, number)

    def test_a_damaged_word_index_is_not_passed_over(self):
        # What cannot be read by word is looked for by meaning alone, but a
        # damaged index is for the caller to make anew.
        self.three()

        class Broken:
            def __init__(self, db, error):
                self.db, self.error = db, error

            def execute(self, statement, *values):
                if "MATCH" in statement:
                    raise self.error
                return self.db.execute(statement, *values)

        real = self.index.db()
        malformed = sqlite3.DatabaseError("database disk image is malformed")
        with mock.patch.object(self.index, "db", lambda: Broken(real, malformed)):
            with self.assertRaises(sqlite3.DatabaseError):
                self.index.search("bees")
        syntax = sqlite3.OperationalError("fts5: syntax error near")
        with mock.patch.object(self.index, "db", lambda: Broken(real, syntax)):
            self.assertEqual(self.index.search("bees"), [])

    def test_an_index_that_cannot_be_made_at_all_is_said(self):
        with mock.patch.object(recall.Index, "_open",
                               side_effect=sqlite3.OperationalError("no such module: fts5")):
            with self.assertRaises(recall.RecallUnavailable) as raised:
                self.index.refresh()
        self.assertEqual(str(raised.exception),
                         "the index could not be made (no such module: fts5)")

    def test_how_many_passages_have_no_numbers_yet(self):
        self.three()
        self.assertEqual(self.index.without_numbers(), 3)
        self.assertEqual(self.index.without_numbers(["Talk"]), 2)
        self.assertEqual(self.index.without_numbers(["Talk", "Night Watch"]), 3)
        self.assertEqual(self.index.without_numbers([]), 0)


class ByWord(DataCase):
    def test_a_word_finds_its_passage_whatever_its_ending(self):
        self.three()
        self.assertEqual(self.found("firecracker"), [("Talk_2026-12-31_090000", 3)])
        self.assertEqual(sorted(self.found("What is his dog called?")),
                         [("Night Watch_2026-12-31_230000", 3), ("Talk_2026-12-30_101500", 3)])
        self.assertEqual(self.found("fireworks"), [])  # another word: the model's to find

    def test_only_the_chats_of_the_instructions_named(self):
        self.three()
        self.assertEqual(self.found("bees", instructions=["Talk"]),
                         [("Talk_2026-12-30_101500", 3)])
        self.assertEqual(self.found("bees", instructions=["Night Watch"]),
                         [("Night Watch_2026-12-31_230000", 3)])
        self.assertEqual(self.found("bees", instructions=[]), [])
        self.assertEqual(self.found("bees", instructions=["Tal"]), [])

    def test_only_the_days_asked_for(self):
        self.three()
        self.assertEqual(self.found("bees", after="2026-12-31"),
                         [("Night Watch_2026-12-31_230000", 3)])
        self.assertEqual(self.found("bees", before="2026-12-30"),
                         [("Talk_2026-12-30_101500", 3)])
        self.assertEqual(self.found("bees", after="2026-12-30", before="2026-12-30"),
                         [("Talk_2026-12-30_101500", 3)])
        self.assertEqual(self.found("bees", after="2027-01-01"), [])

    def test_no_more_than_asked_for_and_of_one_chat_no_more_than_two(self):
        lines = ["=== x ===", "you> The task."]
        for number in range(12):
            lines.append("you> " + " ".join(["bees"] + [f"w{number}"] * 100))
        self.chat("Talk_2026-12-29_080000", "\n".join(lines) + "\n")
        self.three()
        found = self.found("bees", limit=10)
        self.assertEqual(sum(1 for chat, _line in found if chat == "Talk_2026-12-29_080000"), 2)
        self.assertEqual(len(found), 4)
        self.assertEqual(len(self.found("bees", limit=1)), 1)

    def test_a_question_the_index_cannot_read_finds_nothing_and_breaks_nothing(self):
        self.three()
        for query in ("", "?!", '"', "AND OR NOT", "bees*"):
            self.found(query)
        self.assertEqual(sorted(self.found('"bees')), [("Night Watch_2026-12-31_230000", 3),
                                                       ("Talk_2026-12-30_101500", 3)])


@unittest.skipUnless(HAS_NUMPY, "needs numpy, as the model does (requirements-yoloe.txt)")
class ByMeaning(DataCase):
    def setUp(self):
        super().setUp()
        self.model = ByTopic()

    def test_passages_get_their_numbers_the_newest_chats_first(self):
        self.three()
        self.assertEqual(self.index.embed(self.model, seconds=0), 1)
        self.assertIn("Bracken is with me", self.model.asked[0])  # the newest chat
        self.assertEqual(self.index.status()["with_numbers"], 1)
        self.assertEqual(self.index.embed(self.model), 2)
        self.assertEqual(self.index.embed(self.model), 0)
        self.assertEqual(self.index.status()["with_numbers"], 3)

    def test_it_stops_where_it_is_told_to_and_goes_on_from_there(self):
        self.three()
        self.assertEqual(self.index.embed(self.model, pause=lambda: True), 1)
        self.assertEqual(self.index.without_numbers(["Night Watch"]), 0)  # the newest, first
        self.assertEqual(self.index.without_numbers(["Talk"]), 2)
        self.assertEqual(self.index.embed(self.model), 2)

    def test_each_passage_is_written_as_soon_as_it_has_its_numbers(self):
        # So that another program can write between two of them: a search,
        # while the one that indexes after a conversation is at work.
        self.three()
        other = recall.Index(self.datadir)
        self.addCleanup(other.close)
        seen = []

        def look():
            seen.append(other.status()["with_numbers"])
            other.db().execute("UPDATE chats SET size=size")   # and it can write
            other.db().commit()
            return False

        self.assertEqual(self.index.embed(self.model, pause=look), 3)
        self.assertEqual(seen, [1, 2, 3])

    def test_numbers_of_another_model_are_dropped_and_made_anew(self):
        self.three()
        self.index.embed(self.model)
        self.assertEqual(self.index.status()["with_numbers"], 3)
        other = dict(recall.MODEL_FILES)
        other[recall.MODEL_FILE] = ("onnx/other.onnx", 5, "f" * 64)
        with mock.patch.object(recall, "MODEL_FILES", other):
            # Nothing of the old model's is put beside the new one's question.
            self.assertEqual(self.found("fireworks", model=self.model), [])
            self.assertEqual(self.index.status()["with_numbers"], 0)
            self.assertEqual(self.index.embed(self.model), 3)
            self.assertEqual(self.found("fireworks", model=self.model, limit=1),
                             [("Talk_2026-12-31_090000", 3)])
            self.assertEqual(self.index.embed(self.model), 0)
            self.assertEqual(self.index.status()["with_numbers"], 3)   # and not dropped twice

    def test_an_index_made_before_the_model_was_noted_keeps_its_numbers(self):
        self.three()
        self.index.embed(self.model)
        self.index.db().execute("DELETE FROM facts")
        self.index.db().commit()
        self.assertEqual(self.found("fireworks", model=self.model, limit=1),
                         [("Talk_2026-12-31_090000", 3)])
        self.assertEqual(self.index.status()["with_numbers"], 3)

    def test_numbers_of_another_length_are_not_put_beside_the_question(self):
        self.three()
        self.index.embed(self.model)
        db = self.index.db()
        db.execute("UPDATE passages SET vector=? WHERE chat=(SELECT id FROM chats WHERE "
                   "stem='Talk_2026-12-31_090000')", (b"\x00" * 12,))
        db.commit()
        self.assertEqual(sorted(self.found("fireworks", model=self.model)),
                         [("Night Watch_2026-12-31_230000", 3), ("Talk_2026-12-30_101500", 3)])

    def test_another_word_for_the_same_thing_is_found(self):
        self.three()
        self.index.embed(self.model)
        self.assertEqual(self.found("fireworks"), [])
        self.assertEqual(self.found("fireworks", model=self.model, limit=1),
                         [("Talk_2026-12-31_090000", 3)])

    def test_what_both_ways_find_comes_first(self):
        self.three()
        self.index.embed(self.model)
        # By its words alone the question fits the bees and the weather alike.
        found = self.found("the weather and the loud bang", model=self.model, limit=3)
        self.assertEqual(found[0][0], "Talk_2026-12-31_090000")
        self.assertEqual(self.found("rain", model=self.model, limit=1),
                         [("Talk_2026-12-30_101500", 3)])

    def test_the_instructions_and_the_days_hold_for_it_too(self):
        self.three()
        self.index.embed(self.model)
        self.assertEqual(self.found("a dog", model=self.model, instructions=["Night Watch"],
                                    limit=5), [("Night Watch_2026-12-31_230000", 3)])
        self.assertEqual(self.found("a dog", model=self.model, before="2026-12-30", limit=5),
                         [("Talk_2026-12-30_101500", 3)])

    def test_a_chat_taken_in_again_loses_its_numbers_until_it_gets_new_ones(self):
        self.three()
        self.index.embed(self.model)
        path = self.chat("Talk_2026-12-31_090000", LOUD + "you> More.\nrobot> Yes.\n")
        os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
        self.index.refresh()
        self.assertEqual(self.index.status()["with_numbers"], 2)
        # Only what has numbers can be found by meaning: not this one, yet.
        self.assertNotIn("Talk_2026-12-31_090000",
                         [chat for chat, _line in self.found("fireworks", model=self.model)])
        self.index.embed(self.model)
        self.assertEqual(self.found("fireworks", model=self.model, limit=1)[0][0],
                         "Talk_2026-12-31_090000")


class TheModelsFiles(DataCase):
    FILES = {recall.MODEL_FILE: ("onnx/m.onnx", 5, ""), recall.VOCAB_FILE: ("vocab.txt", 3, "")}

    def source(self, content):
        asked = []

        def urlopen(url, timeout=None):
            asked.append(url)
            return contextlib.closing(io.BytesIO(content[url.rsplit("/", 1)[1]]))

        return asked, mock.patch("urllib.request.urlopen", urlopen)

    def test_both_are_fetched_into_the_folder_and_only_once(self):
        asked, patched = self.source({"m.onnx": b"model", "vocab.txt": b"abc"})
        said = []
        with mock.patch.object(recall, "MODEL_FILES", self.FILES), patched:
            self.assertTrue(recall.fetch(self.index.folder, say=said.append))
            self.assertEqual((self.index.folder / recall.MODEL_FILE).read_bytes(), b"model")
            self.assertEqual((self.index.folder / recall.VOCAB_FILE).read_bytes(), b"abc")
            self.assertEqual(asked, [recall.MODEL_SOURCE + "onnx/m.onnx",
                                     recall.MODEL_SOURCE + "vocab.txt"])
            self.assertTrue(recall.fetch(self.index.folder, say=said.append))
            self.assertEqual(len(asked), 2)
        self.assertIn("model.onnx: already there", said)

    def test_what_is_not_the_file_expected_is_not_taken(self):
        import hashlib

        asked, patched = self.source({"m.onnx": b"mod", "vocab.txt": b"abc"})
        with mock.patch.object(recall, "MODEL_FILES", self.FILES), patched:
            self.assertFalse(recall.fetch(self.index.folder, say=lambda line: None))
        self.assertFalse((self.index.folder / recall.MODEL_FILE).exists())
        wrong = dict(self.FILES)
        wrong[recall.MODEL_FILE] = ("onnx/m.onnx", 5, hashlib.sha256(b"other").hexdigest())
        asked, patched = self.source({"m.onnx": b"model", "vocab.txt": b"abc"})
        with mock.patch.object(recall, "MODEL_FILES", wrong), patched:
            self.assertFalse(recall.fetch(self.index.folder, say=lambda line: None))
        self.assertFalse((self.index.folder / recall.MODEL_FILE).exists())
        right = dict(self.FILES)
        right[recall.MODEL_FILE] = ("onnx/m.onnx", 5, hashlib.sha256(b"model").hexdigest())
        with mock.patch.object(recall, "MODEL_FILES", right), patched:
            self.assertTrue(recall.fetch(self.index.folder, say=lambda line: None))

    def test_a_site_that_cannot_be_reached_is_said_and_nothing_is_left_half_done(self):
        def refused(url, timeout=None):
            raise OSError("no network")

        said = []
        with mock.patch("urllib.request.urlopen", refused):
            self.assertFalse(recall.fetch(self.index.folder, say=said.append))
        self.assertTrue(any("could not be fetched (no network)" in line for line in said))
        self.assertFalse((self.index.folder / recall.MODEL_FILE).exists())

    def test_the_files_that_are_fetched_are_pinned(self):
        self.assertIn("/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/", recall.MODEL_SOURCE)
        for name, (where, length, digest) in recall.MODEL_FILES.items():
            self.assertGreater(length, 0, name)
            self.assertRegex(digest, r"^[0-9a-f]{64}$", name)

    def test_why_there_is_no_search_by_meaning(self):
        self.assertIn("python -m robot.recall fetch gets them",
                      recall.model_problem(self.index.folder))
        self.index.folder.mkdir()
        for name in recall.MODEL_FILES:
            (self.index.folder / name).write_bytes(b"x")
        with mock.patch("importlib.util.find_spec", lambda name: None):
            self.assertIn("numpy is not installed", recall.model_problem(self.index.folder))
        with mock.patch("importlib.util.find_spec", lambda name: object()):
            self.assertEqual(recall.model_problem(self.index.folder), "")
            # With little memory free the model is not loaded: by word, then.
            with mock.patch.object(recall, "free_mb", lambda: 120.0):
                self.assertEqual(recall.embedder(self.index.folder),
                                 (None, "only 120 MB of memory are free"))
            # And files that are no model are a reason, not a crash.
            with mock.patch.object(recall, "Embedder", side_effect=ValueError("not a model")):
                model, why = recall.embedder(self.index.folder)
            self.assertIsNone(model)
            self.assertEqual(why, "the model could not be loaded: not a model")


class TheTool(DataCase):
    def setUp(self):
        super().setUp()
        library = instructions.ensure_default(self.datadir)
        library["Talk"] = {"text": "Hi", "memory": True, "memory_name": "otto"}
        library["Night Watch"] = {"text": "Hi", "memory": True, "memory_name": "night"}
        library["Second Talk"] = {"text": "Hi", "memory": True, "memory_name": "otto"}
        library["Plain"] = {"text": "Hi"}
        instructions.save_instructions(self.datadir, library)
        self.three()
        self.talk = RunSettings(name="Talk", memory=True, memory_name="otto")
        patch = mock.patch.object(recall, "embedder", lambda folder: (None, "no model here"))
        patch.start()
        self.addCleanup(patch.stop)

    def call(self, settings=None, current="", **params):
        return recall.search_tool(self.datadir, settings or self.talk, params, current)

    def test_a_run_finds_the_chats_of_its_own_instruction(self):
        told = self.call(query="the bees")
        self.assertIn("1 passage from earlier conversations of 'Talk', the best fit first.", told)
        self.assertIn("1. Talk_2026-12-30_101500 (Wednesday 30 December 2026, 10:15), "
                      "from line 3:", told)
        self.assertIn("   you: My neighbour keeps bees, and his dog is called Bracken.", told)
        self.assertNotIn("Night Watch", told)
        self.assertIn(f"{self.datadir.chats_dir}", told)
        night = RunSettings(name="Night Watch", memory=True, memory_name="night")
        self.assertIn("1. Night Watch_2026-12-31_230000", self.call(night, query="the bees"))

    def test_each_instruction_has_a_search_space_of_its_own(self):
        # The owner's word, 2027-01-01. Second Talk shares Talk's memory, and
        # Talk_TEXT's name begins as Talk's does: neither finds the other's,
        # and each finds its own.
        stems = {"Talk": "Talk_2026-12-30_101500",
                 "Second Talk": "Second Talk_2026-12-30_120000",
                 "Talk_TEXT": "Talk_TEXT_2026-12-30_130000"}
        for stem in stems.values():
            self.chat(stem, TALK)
        for name, stem in stems.items():
            settings = RunSettings(name=name, memory=True, memory_name="otto")
            self.assertEqual(recall.search_space(settings), name)
            told = self.call(settings, query="the bees", limit=10)
            self.assertIn(f"1 passage from earlier conversations of '{name}', ", told)
            self.assertIn(f"1. {stem} (", told)

    def test_a_run_of_an_instruction_that_is_not_saved_still_finds_its_own(self):
        adhoc = RunSettings(name="Night Watch", memory=True, memory_name="somewhere else")
        self.assertIn("1. Night Watch_2026-12-31_230000", self.call(adhoc, query="the bees"))

    def test_the_space_is_named_as_the_chats_files_are(self):
        # A chat without an instruction is named Agent_..., and a name that
        # no file could have is written as the chat's file writes it.
        plain = RunSettings(name="", memory=True, memory_name="otto")
        self.assertEqual(recall.search_space(plain), "Agent")
        self.chat("Agent_2026-12-30_140000", TALK)
        self.assertIn("1. Agent_2026-12-30_140000", self.call(plain, query="the bees"))
        odd = RunSettings(name="  Tea / time ", memory=True, memory_name="solo")
        stem = chats.new_chat_name(odd.name, now=datetime(2026, 12, 30, 15, 0, 0))
        self.assertNotIn("/", stem)
        self.chat(stem, TALK)
        self.assertIn(f"1. {stem} (", self.call(odd, query="the bees"))

    def test_a_damaged_index_is_made_anew_and_the_question_answered(self):
        self.index.close()
        real, calls = recall.Index.refresh, []

        def once_broken(index, skip=()):
            calls.append(skip)
            if len(calls) == 1:
                raise sqlite3.DatabaseError("database disk image is malformed")
            return real(index, skip)

        with mock.patch.object(recall.Index, "refresh", once_broken):
            told = self.call(query="the bees")
        self.assertIn("1. Talk_2026-12-30_101500", told)
        self.assertEqual(len(calls), 2)
        self.assertTrue(Path(str(self.index.path) + ".damaged").is_file())

    def test_a_search_that_fails_otherwise_says_so_and_puts_nothing_aside(self):
        self.index.close()

        def locked(index, skip=()):
            raise sqlite3.OperationalError("database is locked")

        with mock.patch.object(recall.Index, "refresh", locked):
            self.assertEqual(self.call(query="the bees"),
                             "Error: the search failed (database is locked).")
        self.assertFalse(Path(str(self.index.path) + ".damaged").exists())

        def broken(index, skip=()):
            raise sqlite3.DatabaseError("database disk image is malformed")

        # Damaged again right after it was made anew: said, not tried for ever.
        with mock.patch.object(recall.Index, "refresh", broken):
            self.assertEqual(self.call(query="the bees"),
                             "Error: the search failed (database disk image is malformed).")

    def test_it_says_when_it_looked_by_word_only_and_why(self):
        self.assertIn("Looked for by its words only, not by its meaning: no model here.",
                      self.call(query="the bees"))

    def test_nothing_found_is_said_plainly(self):
        told = self.call(query="a submarine")
        self.assertTrue(told.startswith(
            "Nothing was found for that in the conversations of 'Talk'."), told)

    def test_the_conversation_it_is_asked_from_is_not_searched(self):
        # Not even where another program has taken its chat in meanwhile (the
        # one that indexes after a conversation), as the set-up here has.
        self.assertIn("1. Talk_2026-12-31_090000", self.call(query="firecrackers"))
        told = self.call(query="firecrackers", current="Talk_2026-12-31_090000")
        self.assertTrue(told.startswith("Nothing was found"), told)

    def test_the_days_and_the_number_asked_for(self):
        self.assertIn("Nothing was found", self.call(query="bees", after="2026-12-31"))
        self.assertIn("1 passage", self.call(query="bees", before="2026-12-30", limit=50))
        for wrong in ({"after": "yesterday"}, {"before": "31.12.2026"}, {"after": 20261231}):
            self.assertIn("must be a day as YYYY-MM-DD", self.call(query="bees", **wrong))
        for wrong in ("5", 2.5, True):
            self.assertIn("'limit' must be a whole number", self.call(query="bees", limit=wrong))

    def test_what_cannot_be_asked(self):
        for query in (None, "", "   ", 7):
            self.assertIn("'query' must say what to look for", self.call(query=query))
        self.assertIn("this run has no memory", self.call(RunSettings(name="Plain"), query="bees"))

    def test_an_index_that_cannot_be_made_is_an_answer_not_a_crash(self):
        def broken(self_, skip=()):
            raise recall.RecallUnavailable("no such module: fts5")

        with mock.patch.object(recall.Index, "refresh", broken):
            self.assertEqual(self.call(query="bees"),
                             "Error: the earlier conversations cannot be searched here: "
                             "no such module: fts5.")

    def test_the_tool_is_described_to_the_model(self):
        tool = recall.SEARCH_CHATS_TOOL
        self.assertEqual(tool["name"], "search_chats")
        self.assertEqual(tool["input_schema"]["required"], ["query"])
        self.assertEqual(sorted(tool["input_schema"]["properties"]),
                         ["after", "before", "limit", "query"])


@unittest.skipUnless(HAS_NUMPY, "needs numpy, as the model does (requirements-yoloe.txt)")
class TheToolByMeaning(DataCase):
    def setUp(self):
        super().setUp()
        library = instructions.ensure_default(self.datadir)
        library["Talk"] = {"text": "Hi", "memory": True}
        instructions.save_instructions(self.datadir, library)
        self.three()
        self.model = ByTopic()
        patch = mock.patch.object(recall, "embedder", lambda folder: (self.model, ""))
        patch.start()
        self.addCleanup(patch.stop)

    def call(self, **params):
        return recall.search_tool(self.datadir, RunSettings(name="Talk", memory=True), params)

    def test_new_passages_get_their_numbers_as_it_is_asked_and_the_meaning_finds(self):
        told = self.call(query="fireworks")
        self.assertIn("1. Talk_2026-12-31_090000", told)
        self.assertNotIn("words only", told)
        # Those it looked through: not the third, another instruction's.
        self.assertEqual(self.index.without_numbers(["Talk"]), 0)
        self.assertEqual(self.index.without_numbers(["Night Watch"]), 1)

    def test_it_says_how_many_of_its_passages_cannot_be_found_by_meaning_yet(self):
        # No time to give them their numbers: one gets them all the same.
        with mock.patch.object(recall, "SEARCH_CATCH_UP", 0):
            told = self.call(query="bees")
        self.assertIn("1. Talk_2026-12-30_101500", told)
        self.assertTrue(told.endswith(
            "1 passage of these conversations could be found by their words only: they have "
            "not been taken in by meaning yet."), told)
        self.assertEqual(self.index.without_numbers(["Talk"]), 1)


class AfterAConversation(DataCase):
    def test_nothing_is_started_where_there_is_no_model(self):
        with mock.patch("subprocess.Popen") as started:
            self.assertFalse(recall.index_in_background(self.datadir))
        started.assert_not_called()

    def test_a_program_of_its_own_is_started_that_nothing_waits_for(self):
        import subprocess
        import sys

        with mock.patch.object(recall, "model_problem", lambda folder: ""), \
                mock.patch("subprocess.Popen") as started:
            self.assertTrue(recall.index_in_background(self.datadir))
        (command,), how = started.call_args
        self.assertEqual(command, [sys.executable, "-m", "robot.recall", "index", "--background"])
        self.assertEqual(how["env"]["ROBOT_DATA_DIR"], str(self.datadir.root))
        self.assertTrue(how["start_new_session"])
        self.assertEqual(how["stdin"], subprocess.DEVNULL)
        self.assertEqual(Path(how["cwd"]), Path(recall.__file__).resolve().parent.parent)

    def test_a_program_that_cannot_be_started_stops_nothing(self):
        with mock.patch.object(recall, "model_problem", lambda folder: ""), \
                mock.patch("subprocess.Popen", side_effect=OSError("no memory")):
            self.assertFalse(recall.index_in_background(self.datadir))


class TheCommandLine(DataCase):
    def run_it(self, *words):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                contextlib.redirect_stdout(out):
            code = recall.main(list(words))
        return code, out.getvalue()

    def test_index_status_and_search(self):
        self.chat("Talk_2026-12-30_101500", TALK)
        self.chat("Night Watch_2026-12-31_230000", OTHERS)
        code, told = self.run_it("index", "--words-only")
        self.assertEqual(code, 0)
        self.assertIn("2 new, 0 changed, 0 gone: 2 passages taken in", told)
        self.assertIn("No numbers given to passages: left out.", told)
        code, told = self.run_it("status")
        self.assertIn("2 chats, 2 passages (0 with their numbers)", told)
        self.assertIn("    1  Talk", told)
        self.assertIn("By meaning: no, the model's files are not in", told)
        code, told = self.run_it("search", "bees", "--for", "Talk", "--words-only")
        self.assertIn("1. Talk_2026-12-30_101500 (Wednesday 30 December 2026, 10:15)", told)
        self.assertNotIn("Night Watch", told)
        code, told = self.run_it("search", "a submarine", "--words-only")
        self.assertEqual((code, told.strip()), (0, "Nothing found."))

    def test_a_search_without_the_model_says_why_it_was_by_word(self):
        self.chat("Talk_2026-12-30_101500", TALK)
        code, told = self.run_it("search", "bees")
        self.assertIn("1. Talk_2026-12-30_101500", told)
        self.assertIn("(By word only: the model's files are not in", told)

    def test_in_the_background_it_says_nothing_and_is_not_begun_twice(self):
        self.chat("Talk_2026-12-30_101500", TALK)
        # The priority is this program's own from then on: not the tests'.
        with mock.patch.object(recall.os, "nice", create=True) as nice:
            self.assertEqual(self.run_it("index", "--background"), (0, ""))
            nice.assert_called_once_with(19)
            self.assertEqual(self.index.status()["passages"], 1)
            with mock.patch.object(recall, "_lock", lambda folder: None), \
                    mock.patch.object(recall.Index, "refresh") as refreshed:
                self.assertEqual(self.run_it("index", "--background"), (0, ""))
            refreshed.assert_not_called()

    def test_in_the_background_a_damaged_index_is_made_anew(self):
        self.chat("Talk_2026-12-30_101500", TALK)
        self.index.refresh()
        self.index.close()
        real, calls = recall.Index.refresh, []

        def once_broken(index, skip=()):
            calls.append(skip)
            if len(calls) == 1:
                raise sqlite3.DatabaseError("database disk image is malformed")
            return real(index, skip)

        with mock.patch.object(recall.os, "nice", create=True), \
                mock.patch.object(recall.Index, "refresh", once_broken):
            self.assertEqual(self.run_it("index", "--background"), (0, ""))
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.index.status()["passages"], 1)
        self.index.close()

        def locked(index, skip=()):
            raise sqlite3.OperationalError("database is locked")

        # Anything else ends it, quietly: the next conversation's end tries again.
        with mock.patch.object(recall.os, "nice", create=True), \
                mock.patch.object(recall.Index, "refresh", locked):
            self.assertEqual(self.run_it("index", "--background"), (1, ""))


if __name__ == "__main__":
    unittest.main()
