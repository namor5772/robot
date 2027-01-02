"""How a message was spoken: its pace, its pauses and how loud it was, from the
words' times and the level of each tenth of a second. Nothing is recorded: the
times and the levels are made up."""

import unittest

from robot import manner
from robot.manner import describe, figures, measure, syllables


def words(text, each=0.3, gap=0.05, start=0.5, gaps=None):
    """(word, start, end) for every word of `text`: each lasts `each` seconds
    with `gap` after it; `gaps` gives some of the gaps another length, by the
    number of the word they follow (from 0)."""
    found, at = [], start
    for number, word in enumerate(text.split()):
        found.append((word, at, at + each))
        at += each + (gaps or {}).get(number, gap)
    return found


TEN = "one two three four five six eight nine ten twelve"  # ten words, ten syllables
TWENTY = TEN + " " + TEN


class Syllables(unittest.TestCase):
    def test_a_word_has_about_as_many_as_it_has_groups_of_vowels(self):
        for word, count in (("the", 1), ("robot", 2), ("weather", 2), ("afternoon", 3),
                            ("tomorrow", 3), ("I", 1), ("strengths", 1), ("banana", 3)):
            self.assertEqual(syllables(word), count, word)

    def test_an_e_at_the_end_that_is_not_spoken_is_not_counted(self):
        for word, count in (("like", 1), ("time", 1), ("table", 2), ("be", 1), ("see", 1),
                            ("toe", 1), ("orange", 2)):
            self.assertEqual(syllables(word), count, word)

    def test_what_is_written_around_a_word_changes_nothing(self):
        self.assertEqual(syllables("Morning,"), 2)
        self.assertEqual(syllables("it?"), 1)
        self.assertEqual(syllables("I'm"), 1)

    def test_a_figure_is_counted_by_its_digits_and_a_mark_alone_is_nothing(self):
        self.assertEqual(syllables("42"), 2)
        self.assertEqual(syllables("8:50"), 3)
        self.assertEqual(syllables("-"), 0)
        self.assertEqual(syllables(""), 0)


class Measuring(unittest.TestCase):
    def test_the_pace_is_syllables_in_a_second_of_speaking_time(self):
        found = measure(words(TEN, each=0.2, gap=0.05))
        self.assertEqual((found.words, found.syllables), (10, 10))
        # From the first word's start to the last word's end, whatever came before it.
        self.assertAlmostEqual(found.seconds, 10 * 0.2 + 9 * 0.05)
        self.assertAlmostEqual(found.spoken, found.seconds)  # such short gaps are speaking time
        self.assertAlmostEqual(found.rate, 10 / found.seconds)

    def test_a_gap_between_words_is_not_time_spent_speaking(self):
        found = measure(words(TEN, each=0.2, gap=0.05, gaps={3: 0.4, 6: 0.9}))
        self.assertAlmostEqual(found.seconds, 10 * 0.2 + 7 * 0.05 + 0.4 + 0.9)
        self.assertAlmostEqual(found.spoken, found.seconds - 0.4 - 0.9)
        # Only the longer of the two is a pause.
        self.assertAlmostEqual(found.pauses, 0.9)
        self.assertAlmostEqual(found.longest, 0.9)

    def test_a_short_message_has_no_pace(self):
        self.assertIsNone(measure(words("yes I think so")).rate)
        self.assertIsNone(measure(words("one two three four five six seven")).rate)
        self.assertIsNotNone(measure(words("one two three four five six seven eight")).rate)

    def test_words_said_in_a_moment_have_none_either(self):
        found = measure(words(TEN, each=0.1, gap=0.0))
        self.assertLess(found.spoken, manner.MIN_SPOKEN)
        self.assertIsNone(found.rate)

    def test_without_times_nothing_is_known_of_the_pace(self):
        for nothing in ((), None, [("a",), "b", ("c", "x", "y"), ("d", 2.0, 1.0), ("e", -1, 0)]):
            found = measure(nothing)
            self.assertEqual((found.words, found.rate, found.seconds), (0, None, 0.0))

    def test_the_level_is_that_of_the_tenths_in_which_somebody_spoke(self):
        # The room, then speech, then the pause that ended it.
        levels = [320, 1800, 2200, 2000, 1900, 310, 300, 300]
        found = measure((), levels, floor=300)
        self.assertEqual(found.level, 1950)
        self.assertEqual(found.floor, 300)

    def test_without_the_rooms_level_it_is_the_middle_of_them_all(self):
        self.assertEqual(measure((), [100, 2000, 3000]).level, 2000)
        self.assertIsNone(measure((), []).level)
        self.assertIsNone(measure((), [300, 310], floor=300).level)  # nobody spoke


class WhatStandsOut(unittest.TestCase):
    def test_an_ordinary_message_gets_no_word(self):
        # Five syllables a second: ordinary talk.
        self.assertEqual(describe(measure(words(TEN, each=0.15, gap=0.05))), [])

    def test_fast_and_slow_lie_outside_ordinary_talk(self):
        fast = measure(words(TWENTY, each=0.1, gap=0.02))
        self.assertGreaterEqual(fast.rate, manner.FAST)
        self.assertEqual(describe(fast), ["fast"])
        slow = measure(words(TEN, each=0.35, gap=0.05))
        self.assertLessEqual(slow.rate, manner.SLOW)
        self.assertEqual(describe(slow), ["slow"])

    def test_long_pauses_are_one_long_one_or_much_of_the_time(self):
        one = measure(words(TWENTY, each=0.15, gap=0.05, gaps={4: 1.3}))
        self.assertLess(one.pauses, manner.PAUSE_SHARE * one.seconds)
        self.assertEqual(describe(one), ["long pauses"])
        breath = measure(words(TWENTY, each=0.15, gap=0.05, gaps={4: 0.9}))
        self.assertEqual(describe(breath), [])  # as between two sentences
        many = measure(words(TEN, each=0.15, gap=0.05, gaps={2: 0.7, 5: 0.7, 7: 0.7}))
        self.assertEqual(describe(many), ["long pauses"])
        short = measure(words(TEN, each=0.15, gap=0.05, gaps={4: 0.7}))
        self.assertEqual(describe(short), [])

    def test_a_pause_in_a_few_words_is_not_said(self):
        self.assertEqual(describe(measure(words("well I suppose so", gaps={0: 1.2}))), [])

    def test_loudness_is_held_against_the_same_voice_before(self):
        said = measure((), [2000, 2100, 1900], floor=300)
        self.assertEqual(describe(said), [])            # nothing to hold it against
        self.assertEqual(describe(said, usual=2000), [])
        self.assertEqual(describe(said, usual=900), ["louder than before"])
        self.assertEqual(describe(said, usual=4500), ["quieter than before"])

    def test_the_words_come_in_a_fixed_order(self):
        said = measure(words(TWENTY, each=0.1, gap=0.02, gaps={9: 1.3}), [2000] * 5, floor=300)
        self.assertEqual(describe(said, usual=500), ["fast", "long pauses", "louder than before"])


class TheUsualLevel(unittest.TestCase):
    def test_two_messages_are_needed_before_there_is_one(self):
        usual = manner.Usual()
        self.assertIsNone(usual.of("Anna"))
        usual.add("Anna", 1000)
        self.assertIsNone(usual.of("Anna"))
        usual.add("Anna", 2000)
        self.assertEqual(usual.of("Anna"), 1500)

    def test_each_voice_has_its_own_and_an_unnamed_one_too(self):
        usual = manner.Usual()
        for level in (1000, 1200):
            usual.add("Anna", level)
            usual.add("", level * 3)
        self.assertEqual(usual.of("Anna"), 1100)
        self.assertEqual(usual.of(""), 3300)
        self.assertEqual(usual.of(None), 3300)
        self.assertIsNone(usual.of("Ben"))

    def test_it_is_the_last_few_and_a_message_without_a_level_is_not_one(self):
        usual = manner.Usual()
        for level in [100] * 20 + [900] * manner.USUAL_OF:
            usual.add("", level)
        usual.add("", None)
        usual.add("", 0)
        self.assertEqual(usual.of(""), 900)


class TheFigures(unittest.TestCase):
    def test_they_are_said_in_a_few_words(self):
        said = measure(words(TEN, each=0.2, gap=0.05, gaps={4: 0.8}), [2000, 2200], floor=300)
        self.assertEqual(figures(said), "10 words in 3.2 s, 4.2 syllables a second, "
                                        "0.8 s in pauses, level 2100, the room 300")

    def test_only_what_was_measured(self):
        self.assertEqual(figures(measure(words("Yes."))), "1 word in 0.3 s")
        self.assertEqual(figures(measure(())), "")


if __name__ == "__main__":
    unittest.main()
