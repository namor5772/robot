"""The line the program writes in front of a spoken message: whose voice the
ear took it for, and how it was spoken. The model and the folder of the voices
are stand-ins: nothing is loaded and nothing is read."""

import os
import unittest
from unittest import mock

from robot import hearing, manner, voiceprint, voicetag
from robot.voicetag import Conversation, Voice
from tests.test_manner import TEN, TWENTY, words
from tests.test_voiceprint import ANNA, BEN, like


class TheLine(unittest.TestCase):
    def test_a_known_voice_is_named_with_how_sure_the_ear_is(self):
        self.assertEqual(Voice("Anna", "likely").tag(), '<heard speaker="Anna" match="likely"/>')
        self.assertEqual(Voice("Anna", "possibly").tag(),
                         '<heard speaker="Anna" match="possibly"/>')

    def test_a_voice_without_a_name_has_no_match(self):
        self.assertEqual(Voice("unknown").tag(), '<heard speaker="unknown"/>')
        self.assertEqual(Voice("unclear").tag(), '<heard speaker="unclear"/>')

    def test_what_stood_out_in_how_it_was_spoken_follows(self):
        self.assertEqual(Voice("Anna", "likely", ["fast", "quieter than before"]).tag(),
                         '<heard speaker="Anna" match="likely" manner="fast, quieter than before"/>')
        self.assertEqual(Voice(manner=["slow"]).tag(), '<heard manner="slow"/>')

    def test_with_nothing_to_tell_there_is_no_line(self):
        self.assertEqual(Voice().tag(), "")
        self.assertEqual(Voice(figures="3 words in 1.0 s").tag(), "")
        self.assertFalse(Voice())
        self.assertTrue(Voice("unknown"))
        self.assertTrue(Voice(manner=["fast"]))

    def test_nothing_in_a_value_can_end_the_line_early(self):
        self.assertEqual(Voice('A"/><b', "likely").tag(),
                         '<heard speaker="A&quot;/&gt;&lt;b" match="likely"/>')


class TheSameInWords(unittest.TestCase):
    def test_for_the_screen_and_the_chats_record(self):
        self.assertEqual(Voice("Anna", "likely").note(),
                         "The ear took that for Anna's voice (likely).")
        self.assertEqual(Voice("Anna", "possibly", ["fast"]).note(),
                         "The ear took that for Anna's voice (possibly). How it was spoken: fast.")
        self.assertEqual(Voice("unknown").note(),
                         "The ear took that for a voice it does not know.")
        self.assertEqual(Voice("unclear").note(), "The ear could not tell whose voice that was.")
        self.assertEqual(Voice(manner=["slow", "long pauses"]).note(),
                         "How that was spoken, by the ear's measure: slow, long pauses.")
        self.assertEqual(Voice().note(), "")


class Switch(unittest.TestCase):
    def test_the_line_is_given_unless_it_is_switched_off(self):
        with mock.patch.dict(os.environ, {voicetag.OFF_ENV: ""}):
            self.assertTrue(voicetag.wanted())
        for off in ("no", "No", "none", "off", "0"):
            with mock.patch.dict(os.environ, {voicetag.OFF_ENV: off}):
                self.assertFalse(voicetag.wanted(), off)


class Made:
    """Stands in for a voiceprint being made: done, with this result."""

    def __init__(self, vector=None, why="", took=0.31):
        self.vector, self.why, self.took = vector, why, took
        self.waited = None

    def result(self, timeout):
        self.waited = timeout
        return self.vector


def said(text=TEN, each=0.15, gap=0.05, **how):
    """Words as robot.hearing gives them: a string with each word's times.
    Unless said otherwise they are spoken at an ordinary pace."""
    heard = hearing.Words(text)
    heard.times = words(text, each=each, gap=gap, **how)
    return heard


class AConversationsVoices(unittest.TestCase):
    def conversation(self, **kept):
        self.begun = []

        def pending(folder, sound):
            self.begun.append((folder, sound))
            return Made()

        talk = Conversation("the folder", pending=pending)
        talk._kept = dict(kept)
        return talk

    def test_with_nobody_kept_no_voice_is_told_apart(self):
        talk = self.conversation()
        self.assertIsNone(talk.begin(b"sound"))
        self.assertEqual(self.begun, [])
        voice = talk.judge(None, said())
        self.assertEqual((voice.speaker, voice.match), ("", ""))

    def test_a_voiceprint_is_begun_on_the_sound_where_somebody_is_kept(self):
        talk = self.conversation(Anna=ANNA)
        self.assertIsInstance(talk.begin(b"sound"), Made)
        self.assertEqual(self.begun, [("the folder", b"sound")])

    def test_the_voices_that_are_kept_are_read_once_and_not_at_all_when_switched_off(self):
        talk = Conversation("the folder")
        with mock.patch.object(voiceprint, "prints", return_value={"Anna": ANNA}) as read:
            self.assertEqual(talk._people(), {})  # the tests have voices switched off
            read.assert_not_called()
        talk = Conversation("the folder")
        with mock.patch.dict(os.environ, {voiceprint.OFF_ENV: ""}), \
                mock.patch.object(voiceprint, "prints", return_value={"Anna": ANNA}) as read:
            self.assertEqual(talk._people(), {"Anna": ANNA})
            talk._people()
            read.assert_called_once_with("the folder")

    def test_a_voice_near_a_kept_one_is_theirs(self):
        talk = self.conversation(Anna=ANNA, Ben=BEN)
        voice = talk.judge(Made(like(0.8, 0.1)), said())
        self.assertEqual((voice.speaker, voice.match), ("Anna", "likely"))
        self.assertEqual(voice.tag(), '<heard speaker="Anna" match="likely"/>')

    def test_a_voice_near_none_is_unknown(self):
        talk = self.conversation(Anna=ANNA, Ben=BEN)
        voice = talk.judge(Made(like(0.1, 0.2)), said())
        self.assertEqual((voice.speaker, voice.match), ("unknown", ""))

    def test_the_voice_of_the_message_before_stays_theirs_on_less(self):
        talk = self.conversation(Anna=ANNA, Ben=BEN)
        self.assertEqual(talk.judge(Made(like(0.4)), said()).match, "possibly")
        self.assertEqual(talk.judge(Made(like(0.8)), said()).match, "likely")
        self.assertEqual(talk.judge(Made(like(0.4)), said()).match, "likely")
        # And an unknown voice in between ends that.
        self.assertEqual(talk.judge(Made(like(0.0)), said()).speaker, "unknown")
        self.assertEqual(talk.judge(Made(like(0.4)), said()).match, "possibly")

    def test_a_word_or_two_in_the_middle_of_a_talk_is_possibly_the_same_voice(self):
        talk = self.conversation(Anna=ANNA)
        short = Made(None, voiceprint.TOO_LITTLE)
        voice = talk.judge(short, said("Yes."))
        self.assertEqual((voice.speaker, voice.match), ("unclear", ""))
        talk.judge(Made(like(0.8)), said())
        voice = talk.judge(short, said("Yes."))
        self.assertEqual((voice.speaker, voice.match), ("Anna", "possibly"))
        # It is still Anna's talk after that.
        self.assertEqual(talk.judge(Made(like(0.4)), said()).match, "likely")

    def test_a_voiceprint_that_could_not_be_made_tells_nothing_of_the_voice(self):
        talk = self.conversation(Anna=ANNA)
        for why in ("only 120 MB of memory are free", ""):
            voice = talk.judge(Made(None, why), said())
            self.assertEqual((voice.speaker, voice.match), ("", ""))
            self.assertEqual(voice.tag(), "")
        self.assertIn("the voice was not judged: not done in time", voice.figures)

    def test_it_waits_a_little_for_the_voiceprint_and_no_longer(self):
        talk = self.conversation(Anna=ANNA)
        made = Made(like(0.8))
        talk.judge(made, said())
        self.assertEqual(made.waited, voicetag.WAIT)

    def test_how_it_was_spoken_is_told_where_it_stands_out(self):
        talk = self.conversation()
        self.assertEqual(talk.judge(None, said(TEN, each=0.15, gap=0.05)).manner, ())
        voice = talk.judge(None, said(TWENTY, each=0.1, gap=0.02))
        self.assertEqual(voice.manner, ("fast",))
        self.assertEqual(voice.tag(), '<heard manner="fast"/>')

    def test_loudness_is_held_against_the_same_voices_messages_before(self):
        talk = self.conversation(Anna=ANNA, Ben=BEN)
        anna, ben = Made(like(0.9)), Made(like(0.0, 0.9))
        for _ in range(2):
            self.assertEqual(talk.judge(anna, said(), [2000] * 6, 300).manner, ())
            self.assertEqual(talk.judge(ben, said(), [6000] * 6, 300).manner, ())
        # Anna as loud as Ben is loud for Anna, and ordinary for Ben.
        self.assertEqual(talk.judge(anna, said(), [6000] * 6, 300).manner,
                         ("louder than before",))
        self.assertEqual(talk.judge(ben, said(), [6000] * 6, 300).manner, ())
        self.assertEqual(talk.judge(ben, said(), [2000] * 6, 300).manner,
                         ("quieter than before",))

    def test_voices_without_a_name_share_one_measure(self):
        talk = self.conversation()
        for _ in range(2):
            talk.judge(None, said(), [2000] * 6, 300)
        self.assertEqual(talk.judge(None, said(), [800] * 6, 300).manner,
                         ("quieter than before",))

    def test_the_measurements_are_kept_for_the_line_that_shows_them(self):
        talk = self.conversation(Anna=ANNA, Ben=BEN)
        voice = talk.judge(Made(like(0.8, 0.1)), said(TEN, each=0.2, gap=0.1), [2000] * 6, 300)
        self.assertEqual(voice.figures, "10 words in 2.9 s, 3.4 syllables a second, level 2000, "
                                        "the room 300; voices: Anna 0.80, Ben 0.10 (0.3 s)")
        short = talk.judge(Made(None, voiceprint.TOO_LITTLE), said("Yes.", each=0.3))
        self.assertEqual(short.figures, "1 word in 0.3 s; too short to tell the voice")

    def test_words_without_times_still_get_their_voice(self):
        talk = self.conversation(Anna=ANNA)
        voice = talk.judge(Made(like(0.8)), "Hello there.")
        self.assertEqual((voice.speaker, voice.match, voice.manner), ("Anna", "likely", ()))

    def test_the_model_is_warmed_only_where_somebody_is_kept_and_once(self):
        with mock.patch.object(voiceprint, "warm") as warm:
            self.conversation().warm()
            warm.assert_not_called()
            talk = self.conversation(Anna=ANNA)
            for _ in range(3):  # every ear of the run asks
                talk.warm()
            warm.assert_called_once_with("the folder")


class TheUsualOfAManner(unittest.TestCase):
    def test_the_conversation_keeps_its_own(self):
        one, other = Conversation("a"), Conversation("b")
        one._kept, other._kept = {}, {}
        for _ in range(3):
            one.judge(None, said(), [2000] * 6, 300)
        self.assertIsInstance(one._usual, manner.Usual)
        self.assertEqual(other.judge(None, said(), [500] * 6, 300).manner, ())


if __name__ == "__main__":
    unittest.main()
