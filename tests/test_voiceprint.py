"""Whose voice: the voiceprints that are kept, holding a voice against them,
learning one, and what the model is fed. No microphone, no model's file and no
network: each is a stand-in. The tests of the numbers themselves need numpy
and are skipped where it is not installed."""

import hashlib
import importlib.util
import io
import json
import math
import os
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

from robot import single, voiceprint
from robot.datastore import DataDir

HAS_NUMPY = importlib.util.find_spec("numpy") is not None
ON = {voiceprint.OFF_ENV: ""}  # the tests have it switched off (tests/__init__.py)


def vector(*leading):
    """A voiceprint with these numbers first and nothing after, at length one."""
    return voiceprint._unit(list(leading) + [0.0] * (voiceprint.DIMENSIONS - len(leading)))


def like(anna, ben=0.0):
    """A voiceprint that is this much like ANNA's and like BEN's."""
    return vector(anna, ben, math.sqrt(max(0.0, 1.0 - anna * anna - ben * ben)))


ANNA, BEN = vector(1.0), vector(0.0, 1.0)


class Folder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.datadir = DataDir(temp.name)
        self.folder = voiceprint.folder_of(self.datadir)
        self.said = []

    def say(self, line):
        self.said.append(line)

    def told(self):
        return "\n".join(self.said)

    def keep(self, **people):
        voiceprint.write(self.folder, {name: {"print": numbers, "enrolled": "2027-01-02 19:00",
                                              "sentences": 5} for name, numbers in people.items()})


class Names(unittest.TestCase):
    def test_a_name_is_a_word_or_two_of_letters(self):
        for name in ("Anna", "Anna-Lena", "O'Brien", "Jean Luc", "Zo\u00eb", "Anna 2"):
            self.assertEqual(voiceprint.name_wanted(name), name)
        self.assertEqual(voiceprint.name_wanted("  Anna   Maria "), "Anna Maria")

    def test_nothing_else_is_let_into_the_line_the_model_is_shown(self):
        for name in ("", None, "2pac", "a" * 31, 'Anna"', "<b>", "Anna/>", "An&na", "_x"):
            with self.assertRaises(ValueError, msg=repr(name)):
                voiceprint.name_wanted(name)

    def test_what_a_voice_without_a_name_is_called_is_no_name(self):
        for name in ("unknown", "Unknown", "UNCLEAR"):
            with self.assertRaises(ValueError):
                voiceprint.name_wanted(name)


class TheVoiceprintsThatAreKept(Folder):
    def test_what_is_kept_is_read_again(self):
        self.keep(Anna=ANNA, Ben=BEN)
        kept = voiceprint.read(self.folder)
        self.assertEqual(sorted(kept), ["Anna", "Ben"])
        self.assertEqual(kept["Anna"]["enrolled"], "2027-01-02 19:00")
        self.assertEqual(voiceprint.prints(self.folder), {"Anna": ANNA, "Ben": BEN})

    def test_the_file_says_which_model_made_them(self):
        self.keep(Anna=ANNA)
        held = json.loads((self.folder / voiceprint.PEOPLE_FILE).read_text(encoding="utf-8"))
        self.assertEqual(held["model"], voiceprint.MODEL_MARK)
        self.assertEqual(len(held["people"]["Anna"]["print"]), voiceprint.DIMENSIONS)

    def test_voiceprints_of_another_model_are_not_used(self):
        self.keep(Anna=ANNA)
        path = self.folder / voiceprint.PEOPLE_FILE
        path.write_text(path.read_text(encoding="utf-8").replace(voiceprint.MODEL_MARK, "another"),
                        encoding="utf-8")
        self.assertEqual(voiceprint.read(self.folder), {})

    def test_no_file_or_a_damaged_one_is_nobody(self):
        self.assertEqual(voiceprint.read(self.folder), {})
        self.folder.mkdir(parents=True)
        for text in ("", "{not json", "[]", '{"model": "%s", "people": 7}' % voiceprint.MODEL_MARK):
            (self.folder / voiceprint.PEOPLE_FILE).write_text(text, encoding="utf-8")
            self.assertEqual(voiceprint.prints(self.folder), {}, text)

    def test_an_entry_that_is_no_voiceprint_is_left_out(self):
        voiceprint.write(self.folder, {
            "Anna": {"print": ANNA}, "Short": {"print": [1.0, 0.0]},
            "Words": {"print": ["a"] * voiceprint.DIMENSIONS},
            "Nothing": {"print": [0.0] * voiceprint.DIMENSIONS}, "Bare": 5})
        self.assertEqual(sorted(voiceprint.prints(self.folder)), ["Anna"])

    def test_one_that_was_kept_at_another_length_is_brought_to_length_one(self):
        voiceprint.write(self.folder, {"Anna": {"print": [3.0] + [0.0] * 511}})
        self.assertAlmostEqual(voiceprint.prints(self.folder)["Anna"][0], 1.0)

    def test_the_file_is_written_whole(self):
        self.keep(Anna=ANNA)
        self.keep(Anna=ANNA, Ben=BEN)
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()),
                         [voiceprint.PEOPLE_FILE])

    @unittest.skipUnless(os.name == "posix", "file modes")
    def test_only_its_owner_can_read_it(self):
        self.keep(Anna=ANNA)
        self.assertEqual((self.folder / voiceprint.PEOPLE_FILE).stat().st_mode & 0o777, 0o600)


class HoldingAVoiceAgainstThem(unittest.TestCase):
    KEPT = {"Anna": ANNA, "Ben": BEN}

    def judged(self, anna, ben=0.0, held=""):
        return voiceprint.judge(voiceprint.ranked(like(anna, ben), self.KEPT), held)

    def test_the_likenesses_come_nearest_first(self):
        scores = voiceprint.ranked(like(0.3, 0.8), self.KEPT)
        self.assertEqual([name for name, _ in scores], ["Ben", "Anna"])
        self.assertAlmostEqual(scores[0][1], 0.8)
        self.assertAlmostEqual(scores[1][1], 0.3)

    def test_near_enough_is_likely_less_is_possibly_and_far_is_unknown(self):
        self.assertEqual(self.judged(0.8), ("Anna", "likely"))
        self.assertEqual(self.judged(voiceprint.LIKELY + 0.001), ("Anna", "likely"))
        self.assertEqual(self.judged(0.45), ("Anna", "possibly"))
        self.assertEqual(self.judged(voiceprint.POSSIBLY + 0.001), ("Anna", "possibly"))
        self.assertEqual(self.judged(0.3), ("unknown", ""))
        self.assertEqual(self.judged(-0.2), ("unknown", ""))

    def test_with_nobody_kept_every_voice_is_unknown(self):
        self.assertEqual(voiceprint.judge([]), ("unknown", ""))

    def test_two_voices_about_as_near_are_only_possibly_the_nearer(self):
        self.assertEqual(self.judged(0.62, 0.58), ("Anna", "possibly"))
        self.assertEqual(self.judged(0.62, 0.5), ("Anna", "likely"))

    def test_the_voice_of_the_message_before_stays_theirs_on_less(self):
        self.assertEqual(self.judged(0.4, held="Anna"), ("Anna", "likely"))
        self.assertEqual(self.judged(0.4, held="Ben"), ("Anna", "possibly"))
        self.assertEqual(self.judged(0.2, held="Anna"), ("unknown", ""))

    def test_one_voice_kept_needs_no_second_to_be_clear_of(self):
        scores = voiceprint.ranked(like(0.7), {"Anna": ANNA})
        self.assertEqual(voiceprint.judge(scores), ("Anna", "likely"))

    def test_the_two_thresholds_can_be_set(self):
        with mock.patch.dict(os.environ, {voiceprint.LIKELY_ENV: "0.7",
                                          voiceprint.POSSIBLY_ENV: "0.55"}):
            self.assertEqual(voiceprint.thresholds(), (0.7, 0.55))
            self.assertEqual(self.judged(0.65), ("Anna", "possibly"))
            self.assertEqual(self.judged(0.5), ("unknown", ""))

    def test_what_is_no_figure_leaves_them_as_they_are(self):
        usual = (voiceprint.LIKELY, voiceprint.POSSIBLY)
        for nonsense in ("", "high", "7", "nan"):
            with mock.patch.dict(os.environ, {voiceprint.LIKELY_ENV: nonsense,
                                              voiceprint.POSSIBLY_ENV: nonsense}):
                self.assertEqual(voiceprint.thresholds(), usual, nonsense)

    def test_possibly_is_never_above_likely(self):
        with mock.patch.dict(os.environ, {voiceprint.LIKELY_ENV: "0.3"}):
            self.assertEqual(voiceprint.thresholds(), (0.3, 0.3))


class WhetherAVoiceprintCanBeMade(Folder):
    def small_model(self, data=b"model" * 10):
        patch = mock.patch.dict(voiceprint.MODEL_FILES, {voiceprint.MODEL_FILE: (
            "name.onnx", len(data), hashlib.sha256(data).hexdigest())})
        patch.start()
        self.addCleanup(patch.stop)
        return data

    def test_the_tests_have_it_switched_off(self):
        self.assertTrue(voiceprint.switched_off())
        self.assertIn(voiceprint.OFF_ENV, voiceprint.model_problem(self.folder))

    def test_without_the_models_file_it_says_how_to_get_it(self):
        with mock.patch.dict(os.environ, ON):
            self.assertFalse(voiceprint.switched_off())
            problem = voiceprint.model_problem(self.folder)
        self.assertTrue(problem.startswith("the model's file is not in"))
        self.assertIn("python -m robot.voiceprint fetch", problem)

    def test_a_file_that_is_not_whole_is_not_used(self):
        data = self.small_model()
        self.folder.mkdir(parents=True)
        (self.folder / voiceprint.MODEL_FILE).write_bytes(data[:7])
        with mock.patch.dict(os.environ, ON):
            self.assertIn("is not whole (7 of 50 bytes)", voiceprint.model_problem(self.folder))

    def test_with_the_file_it_needs_the_two_packages(self):
        data = self.small_model()
        self.folder.mkdir(parents=True)
        (self.folder / voiceprint.MODEL_FILE).write_bytes(data)
        with mock.patch.dict(os.environ, ON):
            with mock.patch("importlib.util.find_spec", return_value=None):
                self.assertEqual(voiceprint.model_problem(self.folder),
                                 "numpy is not installed (requirements-yoloe.txt has it)")
            with mock.patch("importlib.util.find_spec", return_value=object()):
                self.assertEqual(voiceprint.model_problem(self.folder), "")

    def test_the_file_is_fetched_and_checked(self):
        data = self.small_model()
        with mock.patch("urllib.request.urlopen", return_value=io.BytesIO(data)) as opened:
            self.assertTrue(voiceprint.fetch(self.folder, self.say))
        self.assertEqual(opened.call_args.args[0], voiceprint.MODEL_SOURCE + "name.onnx")
        self.assertEqual((self.folder / voiceprint.MODEL_FILE).read_bytes(), data)
        self.assertIn("model.onnx: done", self.told())

    def test_a_file_that_is_there_is_not_fetched_again(self):
        data = self.small_model()
        self.folder.mkdir(parents=True)
        (self.folder / voiceprint.MODEL_FILE).write_bytes(data)
        with mock.patch("urllib.request.urlopen") as opened:
            self.assertTrue(voiceprint.fetch(self.folder, self.say))
        opened.assert_not_called()
        self.assertEqual(self.said, ["model.onnx: already there"])

    def test_what_is_not_the_file_expected_is_not_put_in_its_place(self):
        data = self.small_model()
        wrong = b"x" * len(data)
        with mock.patch("urllib.request.urlopen", return_value=io.BytesIO(wrong)):
            self.assertFalse(voiceprint.fetch(self.folder, self.say))
        self.assertFalse((self.folder / voiceprint.MODEL_FILE).exists())
        self.assertIn("is not the file expected", self.told())

    def test_a_network_that_is_down_is_said(self):
        self.small_model()
        with mock.patch("urllib.request.urlopen", side_effect=OSError("no route to host")):
            self.assertFalse(voiceprint.fetch(self.folder, self.say))
        self.assertIn("could not be fetched (no route to host)", self.told())


class FakeModel:
    """Stands in for the speaker model: a voiceprint for each sound, taken in
    turn from `prints` (None: too little sound; an exception is raised)."""

    def __init__(self, *prints):
        self.prints = list(prints)
        self.sounds = []

    def print_of(self, sound):
        self.sounds.append(sound)
        found = self.prints.pop(0) if len(self.prints) > 1 else self.prints[0]
        if isinstance(found, Exception):
            raise found
        return found


class AVoiceprintBeingMade(unittest.TestCase):
    def pending(self, model, why=""):
        return voiceprint.Pending("folder", b"sound", model_of=lambda folder: (model, why))

    def test_it_is_made_on_a_thread_of_its_own_and_handed_over(self):
        model = FakeModel(ANNA)
        pending = self.pending(model)
        self.assertEqual(pending.result(5), ANNA)
        self.assertEqual(model.sounds, [b"sound"])
        self.assertEqual(pending.why, "")
        self.assertGreaterEqual(pending.took, 0.0)

    def test_too_little_sound_is_no_voiceprint_and_says_so(self):
        pending = self.pending(FakeModel(None))
        self.assertIsNone(pending.result(5))
        self.assertEqual(pending.why, voiceprint.TOO_LITTLE)

    def test_a_model_that_cannot_be_had_is_the_reason(self):
        pending = self.pending(None, "only 120 MB of memory are free")
        self.assertIsNone(pending.result(5))
        self.assertEqual(pending.why, "only 120 MB of memory are free")

    def test_whatever_goes_wrong_in_it_is_a_reason_and_no_crash(self):
        pending = self.pending(FakeModel(RuntimeError("the  model\nbroke")))
        self.assertIsNone(pending.result(5))
        self.assertEqual(pending.why, "the model broke")

    def test_one_that_is_not_done_in_time_is_not_waited_for(self):
        release = threading.Event()
        self.addCleanup(release.set)

        class Slow:
            def print_of(self, sound):
                release.wait(10)
                return ANNA

        pending = self.pending(Slow())
        self.assertIsNone(pending.result(0.05))
        self.assertEqual(pending.why, "")
        release.set()
        self.assertEqual(pending.result(5), ANNA)


class Hearing:
    """Stands in for the ear: what each reading is heard as, in turn, as
    (sound, words). `ready` is called as the real one calls it."""

    def __init__(self, *heard):
        self.heard = list(heard)
        self.asked = 0
        self.meanwhile = None

    def __call__(self, ready=None):
        self.asked += 1
        if ready is not None:
            ready()
        if self.meanwhile is not None:
            self.meanwhile()
        return self.heard.pop(0) if self.heard else (b"", "")


def readings(sentences=voiceprint.SENTENCES):
    return [(bytes([number]) * 32000, sentence) for number, sentence in enumerate(sentences)]


class LearningAVoice(Folder):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(os.environ, ON)
        patch.start()
        self.addCleanup(patch.stop)
        self.fetched = []

    def enrol(self, name="Anna", hear=None, model=None, why="", **more):
        self.hear = hear or Hearing(*readings())
        self.model = model or FakeModel(like(0.95), like(0.9), like(0.92), like(0.97), like(0.9))
        return voiceprint.enrol(
            self.datadir, name, say=self.say, hear=self.hear,
            model_of=lambda folder: (self.model if not why else None, why),
            fetch_model=lambda folder, say: self.fetched.append(folder) or True, **more)

    def test_five_readings_become_one_voiceprint_under_the_name(self):
        self.assertTrue(self.enrol())
        kept = voiceprint.read(self.folder)
        self.assertEqual(list(kept), ["Anna"])
        self.assertEqual(len(kept["Anna"]["print"]), voiceprint.DIMENSIONS)
        self.assertEqual(kept["Anna"]["sentences"], 5)
        self.assertEqual(kept["Anna"]["seconds"], 5.0)
        # The average of the five, which all lean towards the same voice.
        self.assertGreater(voiceprint.likeness(kept["Anna"]["print"], ANNA), 0.9)
        self.assertEqual(self.hear.asked, 5)
        self.assertEqual(len(self.model.sounds), 5)

    def test_it_says_what_to_do_and_what_it_learnt(self):
        self.enrol()
        told = self.told()
        self.assertIn("Learning the voice of Anna.", told)
        self.assertIn("1 of 5. Read:  " + voiceprint.SENTENCES[0], told)
        self.assertEqual(told.count("   Now:"), 5)
        self.assertEqual(told.count("   Heard, 1.0 s."), 5)
        self.assertIn("Learnt: the voice of Anna, from 5 sentences (5 s). No recording was kept.",
                      told)
        self.assertIn("alike to one another", told)

    def test_nothing_but_numbers_is_kept(self):
        self.enrol()
        self.assertEqual([path.name for path in self.folder.iterdir()], [voiceprint.PEOPLE_FILE])
        held = (self.folder / voiceprint.PEOPLE_FILE).read_text(encoding="utf-8")
        self.assertEqual(sorted(json.loads(held)["people"]["Anna"]),
                         ["alike", "enrolled", "print", "seconds", "sentences"])

    def test_how_alike_the_readings_are_is_kept_and_said(self):
        self.enrol()
        low, high = voiceprint.read(self.folder)["Anna"]["alike"]
        self.assertTrue(0.5 < low <= high <= 1.0, (low, high))
        self.assertIn(f"The readings are {low:.2f} to {high:.2f} alike", self.told())
        self.assertNotIn("will be unsure of this voice", self.told())

    def test_readings_that_differ_much_are_warned_about(self):
        self.enrol(model=FakeModel(like(0.9), like(0.0, 0.95), like(0.9), like(0.9), like(0.9)))
        self.assertIn("the robot will be unsure of this voice at times", self.told())

    def test_a_reading_that_is_not_the_sentence_is_asked_for_again(self):
        heard = readings()
        heard.insert(1, (b"\1" * 32000, "Turn the radio down, would you?"))
        self.assertTrue(self.enrol(hear=Hearing(*heard)))
        self.assertIn('That was not the sentence (heard: "Turn the radio down, would you?"). '
                      "Once more.", self.told())
        self.assertEqual(self.hear.asked, 6)
        self.assertEqual(voiceprint.read(self.folder)["Anna"]["sentences"], 5)

    def test_what_the_speech_service_wrote_a_little_differently_is_still_the_sentence(self):
        heard = [(sound, words.lower().replace(",", "").replace("the lazy", "a lazy"))
                 for sound, words in readings()]
        self.assertTrue(self.enrol(hear=Hearing(*heard)))
        self.assertEqual(self.hear.asked, 5)

    def test_a_sentence_that_is_never_heard_is_left_out(self):
        heard = readings()
        heard[2:3] = [(b"", "")] * voiceprint.TRIES
        self.assertTrue(self.enrol(hear=Hearing(*heard)))
        self.assertIn("Nothing was heard. Once more.", self.told())
        self.assertIn("   Left out.", self.told())
        self.assertEqual(voiceprint.read(self.folder)["Anna"]["sentences"], 4)

    def test_a_reading_too_short_to_go_by_is_asked_for_again(self):
        model = FakeModel(like(0.9), None, like(0.9), like(0.9), like(0.9), like(0.9))
        heard = readings()
        heard.insert(1, heard[1])
        self.assertTrue(self.enrol(hear=Hearing(*heard), model=model))
        self.assertIn("That was too short to go by. Once more.", self.told())

    def test_with_too_few_readings_nothing_is_kept(self):
        self.assertFalse(self.enrol(hear=Hearing(*readings()[:2])))
        self.assertIn("Only 2 of the sentences were heard", self.told())
        self.assertIn("Nothing was kept.", self.told())
        self.assertEqual(voiceprint.read(self.folder), {})

    def test_a_name_that_will_not_do_is_refused_before_anything_is_heard(self):
        self.assertFalse(self.enrol(name='Anna"/>'))
        self.assertIn("Not that name:", self.told())
        self.assertEqual(self.hear.asked, 0)

    def test_learning_a_voice_again_replaces_it_and_keeps_the_others(self):
        self.keep(Anna=BEN, Ben=BEN)
        self.assertTrue(self.enrol())
        self.assertIn("Learning the voice of Anna again (what was kept of it is replaced).",
                      self.told())
        kept = voiceprint.prints(self.folder)
        self.assertEqual(sorted(kept), ["Anna", "Ben"])
        self.assertGreater(voiceprint.likeness(kept["Anna"], ANNA), 0.9)
        self.assertEqual(kept["Ben"], BEN)

    def test_the_nearest_other_voice_is_said_and_a_close_one_warned_about(self):
        self.keep(Ben=BEN)
        self.enrol()
        self.assertIn("The nearest other voice it knows is Ben's, at 0.00.", self.told())
        self.assertNotIn("That is close", self.told())
        self.said.clear()
        self.keep(Ben=like(0.8))
        self.enrol()
        self.assertIn("That is close: it may take one for the other.", self.told())

    def test_the_models_file_is_fetched_first_where_it_is_not_there(self):
        self.assertTrue(self.enrol())
        self.assertEqual(self.fetched, [self.folder])
        self.assertIn("The voice model is fetched first, once (30 MB).", self.told())

    def test_a_model_that_cannot_be_had_is_said_and_nothing_is_heard(self):
        self.assertFalse(self.enrol(why="onnxruntime is not installed"))
        self.assertIn("No voice can be learnt here: onnxruntime is not installed.", self.told())
        self.assertEqual(self.hear.asked, 0)

    def test_switched_off_nothing_is_learnt(self):
        with mock.patch.dict(os.environ, {voiceprint.OFF_ENV: "none"}):
            self.assertFalse(self.enrol())
        self.assertEqual(self.hear.asked, 0)

    @unittest.skipUnless(os.name == "posix", "the locks are the kernel's (flock)")
    def test_no_conversation_starts_to_listen_meanwhile(self):
        seen = []
        hear = Hearing(*readings())
        hear.meanwhile = lambda: seen.append(single.listener(self.datadir).get("instruction"))
        self.assertTrue(self.enrol(hear=hear))
        self.assertEqual(set(seen), {"learning a voice"})
        self.assertEqual(single.listener(self.datadir), {})

    @unittest.skipUnless(os.name == "posix", "the locks are the kernel's (flock)")
    def test_beside_a_conversation_that_listens_it_does_not_start(self):
        held = single.take_listening(self.datadir, "JustChat")
        self.addCleanup(held.release)
        self.assertFalse(self.enrol())
        self.assertIn("'JustChat' is listening, and the microphone is one", self.told())
        self.assertEqual(self.hear.asked, 0)


class TryingTheVoices(Folder):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(os.environ, ON)
        patch.start()
        self.addCleanup(patch.stop)

    def listen(self, model, *heard, rounds=None):
        return voiceprint.listen(self.datadir, say=self.say, hear=Hearing(*heard),
                                 model_of=lambda folder: (model, ""),
                                 rounds=rounds or len(heard))

    def test_each_thing_said_is_held_against_every_voice_with_its_figures(self):
        self.keep(Anna=ANNA, Ben=BEN)
        self.assertTrue(self.listen(FakeModel(like(0.9, 0.1), like(0.2, 0.3)),
                                    (b"\0" * 64000, "Hello there."), (b"\0" * 32000, "Who am I?")))
        self.assertIn('  2.0 s, "Hello there.": Anna 0.90, Ben 0.10  ->  Anna (likely)',
                      self.said)
        self.assertIn('  1.0 s, "Who am I?": Ben 0.30, Anna 0.20  ->  unknown', self.said)

    def test_what_is_too_short_or_not_heard_is_said_so(self):
        self.keep(Anna=ANNA)
        self.listen(FakeModel(None), (b"\0" * 6400, "Yes."), (b"", ""))
        self.assertIn('  0.2 s, "Yes.": too short to go by', self.said)
        self.assertIn("  (nothing was heard)", self.said)

    def test_with_no_voice_kept_there_is_nothing_to_try(self):
        self.assertFalse(self.listen(FakeModel(ANNA), (b"\0" * 32000, "Hello.")))
        self.assertIn("No voice is kept yet", self.told())


class TheCommandLine(Folder):
    def run_it(self, *arguments):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                mock.patch("dotenv.load_dotenv"), mock.patch("sys.stdout", out):
            code = voiceprint.main(list(arguments))
        return code, out.getvalue()

    def test_whose_voices_are_kept(self):
        self.assertEqual(self.run_it("list"), (0, "No voice is kept.\n"))
        self.keep(ben=BEN, Anna=ANNA)
        self.assertEqual(self.run_it("list"), (0, "Anna (learnt 2027-01-02 19:00)\n"
                                                  "ben (learnt 2027-01-02 19:00)\n"))

    def test_a_voice_is_forgotten_by_its_name_however_it_is_written(self):
        self.keep(Anna=ANNA, Ben=BEN)
        self.assertEqual(self.run_it("forget", "anna"), (0, "Forgotten: the voice of Anna.\n"))
        self.assertEqual(sorted(voiceprint.prints(self.folder)), ["Ben"])
        code, said = self.run_it("forget", "Anna")
        self.assertEqual((code, said), (1, "No voice is kept under 'Anna'.\n"))

    def test_the_status_says_what_is_there(self):
        self.keep(Anna=ANNA)
        code, said = self.run_it("status")
        self.assertEqual(code, 0)
        self.assertIn("The model: no, ", said)
        self.assertIn("1 voice kept:\n  Anna: learnt 2027-01-02 19:00 from 5 sentences\n", said)
        self.assertIn(f"from a likeness of {voiceprint.LIKELY:.2f} (ROBOT_VOICE_LIKELY)", said)

    def test_learning_needs_ears(self):
        with mock.patch.dict(os.environ, ON), \
                mock.patch("robot.hearing.available", return_value=False):
            code, said = self.run_it("enrol", "Anna")
        self.assertEqual(code, 1)
        self.assertIn("The robot cannot hear here", said)


def made_up_sound(numpy):
    """A tenth of a second of three notes, the same on every machine."""
    n = numpy.arange(1600)
    return ((8000 * numpy.sin(2 * numpy.pi * 440 * n / 16000)
             + 3000 * numpy.sin(2 * numpy.pi * 1234 * n / 16000 + 1.0)
             + 500 * numpy.sin(2 * numpy.pi * 3100 * n / 16000 + 2.0)) / 32768.0)


class FakeSession:
    """Stands in for the model's file as onnxruntime has it."""

    def __init__(self, numpy, **told):
        self.numpy, self.told, self.fed = numpy, told, []

    def get_modelmeta(self):
        return types.SimpleNamespace(custom_metadata_map=self.told)

    def get_inputs(self):
        return [types.SimpleNamespace(name="x")]

    def get_outputs(self):
        return [types.SimpleNamespace(name="embedding")]

    def run(self, outputs, feed):
        self.fed.append(feed["x"])
        return [self.numpy.array([[3.0, 4.0] + [0.0] * (voiceprint.DIMENSIONS - 2)],
                                 dtype=self.numpy.float32)]


@unittest.skipUnless(HAS_NUMPY, "numpy is not installed here (requirements-yoloe.txt has it)")
class WhatTheModelIsFed(unittest.TestCase):
    # What the kaldi-native-fbank package gave for made_up_sound() on the Pi
    # (2027-01-02), every tenth of the 80 bands, of the first and the last of
    # its 8 frames.
    FIRST = [-12.7354, -6.0057, -8.9104, 1.3846, -13.4657, -12.0252, -15.9424, -15.9424]
    LAST = [-12.0927, -6.0038, -8.7051, 1.3847, -13.5435, -11.9293, -15.9424, -15.9424]

    def setUp(self):
        import numpy

        self.numpy = numpy

    def test_the_numbers_are_those_of_the_package_the_model_was_trained_with(self):
        rows = voiceprint.Features(self.numpy).rows(made_up_sound(self.numpy))
        self.assertEqual(rows.shape, (8, 80))
        for row, wanted in ((rows[0], self.FIRST), (rows[-1], self.LAST)):
            for found, reference in zip(row[::10].tolist(), wanted):
                self.assertAlmostEqual(found, reference, delta=0.05)

    def test_less_than_one_frame_of_sound_gives_no_row(self):
        rows = voiceprint.Features(self.numpy).rows(self.numpy.zeros(399))
        self.assertEqual(rows.shape, (0, 80))

    def sound(self, seconds):
        samples = (made_up_sound(self.numpy) * 32768).astype("<i2")
        return self.numpy.tile(samples, int(seconds * 10)).tobytes()

    def test_a_voiceprint_is_the_models_numbers_at_length_one(self):
        session = FakeSession(self.numpy)
        found = voiceprint.Model("nowhere", session=session).print_of(self.sound(2))
        self.assertEqual(len(found), voiceprint.DIMENSIONS)
        self.assertAlmostEqual(found[0], 0.6)
        self.assertAlmostEqual(found[1], 0.8)
        self.assertEqual(session.fed[0].shape, (1, 198, 80))
        self.assertEqual(str(session.fed[0].dtype), "float32")

    def test_too_little_sound_is_not_given_to_the_model(self):
        session = FakeSession(self.numpy)
        model = voiceprint.Model("nowhere", session=session)
        self.assertIsNone(model.print_of(self.sound(0.7)))
        self.assertIsNone(model.print_of(b""))
        self.assertEqual(session.fed, [])

    def test_of_a_long_message_it_is_given_the_middle_six_seconds(self):
        session = FakeSession(self.numpy)
        voiceprint.Model("nowhere", session=session).print_of(self.sound(30))
        self.assertEqual(session.fed[0].shape, (1, 598, 80))

    def test_each_band_is_fed_less_its_mean_as_the_file_asks(self):
        session = FakeSession(self.numpy)
        voiceprint.Model("nowhere", session=session).print_of(self.sound(1))
        self.assertLess(float(abs(session.fed[0].mean(axis=1)).max()), 1e-3)
        plain = FakeSession(self.numpy, feature_normalize_type="none")
        voiceprint.Model("nowhere", session=plain).print_of(self.sound(1))
        self.assertGreater(float(abs(plain.fed[0].mean(axis=1)).max()), 1.0)

    def test_the_sound_is_scaled_as_the_file_asks(self):
        small = FakeSession(self.numpy, feature_normalize_type="none")
        large = FakeSession(self.numpy, feature_normalize_type="none", normalize_samples="0")
        for session in (small, large):
            voiceprint.Model("nowhere", session=session).print_of(self.sound(1))
        # Samples 32768 times as large: every band's logarithm 2 ln 32768 more.
        gap = float((large.fed[0] - small.fed[0])[0, 0, 30])
        self.assertAlmostEqual(gap, 2 * math.log(32768.0), delta=0.01)


if __name__ == "__main__":
    unittest.main()
