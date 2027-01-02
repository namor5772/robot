"""The line the program writes in front of a spoken message: whose voice the
ear took it for, and how it was spoken.

    <heard speaker="Anna" match="likely" manner="fast, quieter than before"/>

Claude takes no sound, so what a voice tells beyond its words can reach the
model only as text. Two things are told. Whose voice it was: the name of
somebody whose voice the robot has learnt (robot.voiceprint), "unknown" for a
voice that is none of those, "unclear" where there was too little to go by.
And how it was spoken, where something stood out (robot.manner).

It is the program's guess, and the model is told that it is one
(prompts.VOICE_LINE). The words of the message are never changed by it: the
line is a block of its own in front of them, and an end word is known by the
bare words, as ever.

One `Conversation` is kept for the length of a run. It holds what a message
is compared with: how loud the ones before it were, and whose voice the last
one was. The ear (robot.handsfree) asks it about every message it hears.

Standard library only.
"""

import html
import os

from robot import manner, voiceprint

TAG = "heard"
# "no" in ~/robot/.env: no run is told of the line, and no message gets one.
OFF_ENV = "ROBOT_VOICE_TAGS"
# How long a message waits for its voiceprint once its words are there. It is
# made beside the request for the words and is nearly always done by then.
WAIT = 2.0


def wanted() -> bool:
    """Whether spoken messages get the line here at all."""
    return os.environ.get(OFF_ENV, "").strip().lower() not in ("no", "none", "off", "0")


class Voice:
    """What the ear made of one spoken message."""

    def __init__(self, speaker="", match="", manner=(), figures=""):
        self.speaker = speaker       # a name, "unknown" or "unclear"; '' where voices are not told
        self.match = match           # "likely" or "possibly" beside a name, else ''
        self.manner = tuple(manner)  # what stood out in how it was spoken
        self.figures = figures       # the measurements, for the line that shows them

    def __bool__(self):
        return bool(self.speaker or self.manner)

    def tag(self) -> str:
        """The line for the model, '' where there is nothing to tell."""
        told = []
        if self.speaker:
            told.append(("speaker", self.speaker))
            if self.match:
                told.append(("match", self.match))
        if self.manner:
            told.append(("manner", ", ".join(self.manner)))
        if not told:
            return ""
        return f"<{TAG}" + "".join(f' {name}="{html.escape(value, quote=True)}"'
                                   for name, value in told) + "/>"

    def note(self) -> str:
        """The same in words, for the screen and the chat's record; '' where
        there is nothing to tell."""
        parts = []
        if self.speaker == voiceprint.UNKNOWN:
            parts.append("The ear took that for a voice it does not know.")
        elif self.speaker == voiceprint.UNCLEAR:
            parts.append("The ear could not tell whose voice that was.")
        elif self.speaker:
            parts.append(f"The ear took that for {self.speaker}'s voice ({self.match}).")
        if self.manner:
            parts.append(("How it was spoken: " if parts else "How that was spoken, by the "
                          "ear's measure: ") + ", ".join(self.manner) + ".")
        return " ".join(parts)


class Conversation:
    """What is kept of the voices of one conversation, and the judging of each
    of its messages against it."""

    def __init__(self, folder=None, pending=voiceprint.Pending):
        self._folder = folder
        self._pending = pending
        self._usual = manner.Usual()
        self._held = ""     # whose voice the message before was taken for
        self._kept = None   # the voiceprints that are kept, read once
        self._warmed = False

    def _where(self):
        if self._folder is None:
            self._folder = voiceprint.folder_of()
        return self._folder

    def _people(self) -> dict:
        if self._kept is None:
            self._kept = {} if voiceprint.switched_off() else voiceprint.prints(self._where())
        return self._kept

    def warm(self) -> None:
        """Have the model loaded before the first message needs it. Asked by
        every ear of the run, and done once."""
        if not self._warmed:
            self._warmed = True
            if self._people():
                voiceprint.warm(self._where())

    def begin(self, sound):
        """Start working out whose voice this sound is, on a thread of its
        own: what comes back is handed to judge() with the words. None where
        no voice is kept, so that there is nobody to tell apart."""
        if not self._people():
            return None
        return self._pending(self._where(), sound)

    def judge(self, pending=None, words="", levels=(), floor=None) -> Voice:
        """What to tell of a message: `words` as robot.hearing gave them
        (with their times), the level of each tenth of a second of it and the
        room's own level as the ear has them, and what begin() gave."""
        measured = manner.measure(getattr(words, "times", ()), levels, floor)
        speaker = match = ""
        voices = ""
        if pending is not None:
            vector = pending.result(WAIT)
            if vector is not None:
                scores = voiceprint.ranked(vector, self._people())
                speaker, match = voiceprint.judge(scores, self._held)
                self._held = speaker if match == voiceprint.MATCH_LIKELY else ""
                voices = ("voices: " + ", ".join(f"{name} {score:.2f}" for name, score in scores)
                          + f" ({pending.took:.1f} s)")
            elif pending.why == voiceprint.TOO_LITTLE:
                # A word or two is too little to know a voice by. In the
                # middle of a talk with somebody it is most likely theirs.
                if self._held:
                    speaker, match = self._held, voiceprint.MATCH_POSSIBLY
                else:
                    speaker = voiceprint.UNCLEAR
                voices = "too short to tell the voice"
            else:
                voices = "the voice was not judged: " + (pending.why or "not done in time")
        whose = speaker if match else ""
        stood_out = manner.describe(measured, self._usual.of(whose))
        self._usual.add(whose, measured.level)
        figures = "; ".join(part for part in (manner.figures(measured), voices) if part)
        return Voice(speaker, match, stood_out, figures)
