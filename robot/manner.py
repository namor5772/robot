"""How a message was spoken: its pace, its pauses and how loud it was.

Worked out from two things the robot has anyway. The speech-to-text service
sends the time of every word back with the words (robot.hearing), and the ear
measures how loud each tenth of a second is, to find speech at all
(robot.handsfree). So this costs nothing, needs no model and no package, and
works on every board.

What comes out describes the voice and names no feeling: "fast", "slow", "long
pauses", "louder than before", "quieter than before". Only what stands out is
said at all: an ordinary message gets no word. Whether somebody who speaks
fast is excited or only in a hurry is for whoever has the words to judge.

Standard library only.
"""

import collections
import re
import statistics

# A message shorter than this, in words or in seconds of speech, is given no
# pace: short turns are slower by nature, whoever says them, and one "Yes, I
# think so" would always read as slow.
MIN_WORDS = 8
MIN_SPOKEN = 1.5
# Between two words: a gap longer than GAP is not time spent speaking, and
# from PAUSE on it is a pause.
GAP = 0.25
PAUSE = 0.6
# Syllables in a second of speaking time. Ordinary talk runs at four to six
# and a half: studies of conversation put the middle a little over five, and
# the speech service's own voices, which are brisk, were measured at 5.7 to
# 6.6 (and at 8.5 and 4.2 when told to speak half as fast again, and at seven
# tenths of their pace). These two lie outside all that, so that a message
# called fast or slow is one. The count of syllables is an estimate (below).
FAST = 7.5
SLOW = 3.5
# "long pauses": one pause this long, or this share of the time in pauses. A
# breath between two sentences is some 0.7 to 0.9 s and is not one; a message
# ends by itself after a second and a half of quiet (robot.handsfree).
LONG_PAUSE = 1.2
PAUSE_SHARE = 0.35
# Loudness is the level at the microphone, which changes with how far away
# somebody stands: it means something only against the same voice a moment
# ago. So it is held against the messages before it in the conversation, and
# said where it is this many times theirs.
LOUDER = 2.0
QUIETER = 0.5
USUAL_OF = 8     # the last so many messages make "before"
USUAL_NEEDS = 2  # and fewer than this are no measure

_LETTERS = re.compile(r"[^a-z]")
_VOWELS = re.compile(r"[aeiouy]+")


def syllables(word: str) -> int:
    """About how many syllables a written word has when it is said: its groups
    of vowels, less a final e that is not spoken. An estimate, good to one in
    ten over a sentence, which is all a pace needs."""
    letters = _LETTERS.sub("", str(word).lower())
    if not letters:
        # A figure is said in about as many syllables as it has digits; a
        # mark of punctuation by itself is not said at all.
        return sum(character.isdigit() for character in str(word))
    count = len(_VOWELS.findall(letters))
    if count > 1 and letters.endswith("e") and not letters.endswith(("le", "ee", "ye", "oe")):
        count -= 1
    return max(1, count)


class Measured:
    """What was measured of one spoken message. A figure that could not be
    had is None."""

    def __init__(self):
        self.seconds = 0.0    # from the first word's start to the last word's end
        self.spoken = 0.0     # of that, the time spent speaking
        self.words = 0
        self.syllables = 0
        self.rate = None      # syllables a second of speaking time
        self.pauses = 0.0     # seconds in pauses
        self.longest = 0.0    # the longest pause
        self.level = None     # how loud the speech was at the microphone
        self.floor = None     # and the room by itself


def _timed(words) -> list:
    """(text, start, end) of each word that has its times, in order."""
    found = []
    for entry in words or ():
        try:
            text, start, end = entry
            start, end = float(start), float(end)
        except (TypeError, ValueError):
            continue
        if end >= start >= 0.0:
            found.append((str(text), start, end))
    return found


def measure(words=(), levels=(), floor=None) -> Measured:
    """Measure a message from its words' times (as robot.hearing gives them:
    (text, start, end), in seconds) and from the level of each tenth of a
    second of it, with the room's own level (as robot.handsfree has them)."""
    out = Measured()
    timed = _timed(words)
    if timed:
        out.words = len(timed)
        out.syllables = sum(syllables(text) for text, _, _ in timed)
        out.seconds = max(0.0, timed[-1][2] - timed[0][1])
        gaps = [max(0.0, later[1] - earlier[2]) for earlier, later in zip(timed, timed[1:])]
        pauses = [gap for gap in gaps if gap >= PAUSE]
        out.pauses = sum(pauses)
        out.longest = max(pauses, default=0.0)
        out.spoken = max(0.0, out.seconds - sum(gap for gap in gaps if gap > GAP))
        if out.words >= MIN_WORDS and out.spoken >= MIN_SPOKEN and out.syllables:
            out.rate = out.syllables / out.spoken
    loud = [float(value) for value in levels or ()]
    if floor is not None and floor > 0:
        out.floor = float(floor)
        # The tenths in which somebody spoke: those the ear itself takes for
        # speech going on (handsfree.Segmenter's end level).
        loud = [value for value in loud if value >= max(1.6 * floor, floor + 150.0)]
    if loud:
        out.level = statistics.median(loud)
    return out


class Usual:
    """How loud the messages of one conversation have been so far, voice by
    voice: what "louder than before" is held against."""

    def __init__(self):
        self._levels = {}

    def of(self, voice=""):
        """The usual level of this voice's messages, None where there have
        been too few to say."""
        levels = self._levels.get(voice or "", ())
        return statistics.median(levels) if len(levels) >= USUAL_NEEDS else None

    def add(self, voice, level) -> None:
        if level:
            self._levels.setdefault(voice or "", collections.deque(maxlen=USUAL_OF)).append(level)


def describe(measured: Measured, usual=None) -> list:
    """The words for what stands out in a message, in a fixed order; none for
    an ordinary one. `usual` is the level of the same voice's earlier messages
    (Usual.of)."""
    found = []
    if measured.rate is not None:
        if measured.rate >= FAST:
            found.append("fast")
        elif measured.rate <= SLOW:
            found.append("slow")
    if measured.words >= MIN_WORDS and measured.seconds > 0 and (
            measured.longest >= LONG_PAUSE
            or measured.pauses >= PAUSE_SHARE * measured.seconds):
        found.append("long pauses")
    if usual and measured.level:
        if measured.level >= LOUDER * usual:
            found.append("louder than before")
        elif measured.level <= QUIETER * usual:
            found.append("quieter than before")
    return found


def figures(measured: Measured) -> str:
    """The measurements in a few words, for the line that shows them."""
    parts = []
    if measured.words:
        parts.append(f"{measured.words} word{'' if measured.words == 1 else 's'} in "
                     f"{measured.seconds:.1f} s")
    if measured.rate is not None:
        parts.append(f"{measured.rate:.1f} syllables a second")
    if measured.pauses:
        parts.append(f"{measured.pauses:.1f} s in pauses")
    if measured.level is not None:
        room = f", the room {measured.floor:.0f}" if measured.floor is not None else ""
        parts.append(f"level {measured.level:.0f}{room}")
    return ", ".join(parts)
