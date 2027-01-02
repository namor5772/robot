"""Hands-free: cutting what was said out of the microphone's sound, the thread
that listens, and a spoken message as a reply in the chat and the interface.
No microphone and no network: the recorder and the service are stand-ins."""

import array
import io
import json
import os
import queue
import threading
import time
import unittest
from unittest import mock

from robot import agent as agent_module
from robot import costs, handsfree, hearing, speaking, voicetag
from robot import main as command_line
from robot.console import Console
from robot.handsfree import (
    CHUNK_BYTES, END_QUIET_CHUNKS, LEAD_IN_CHUNKS, MAX_CHUNKS, PRE_ROLL_CHUNKS, TAIL_CHUNKS,
    Ear, Segmenter)
from tests.fakes import (InterruptDuring, NoWaitInterrupts, TerminalConsole, piped_console,
                         reply, text_block, thinking_block, tool_use)
from tests.test_agent import LoopCase, _tool
from tests.fakes import FakeClient
from tests.test_tui_app import MainCase, said
from tests.tui_fakes import Check, Until

ROOM = 300  # a quiet room at the Pi's microphone, as measured
VOICE = 2000


def chunk(loudness, offset=0):
    """A tenth of a second whose level is `loudness`: a square wave around `offset`."""
    half = CHUNK_BYTES // 4
    return array.array("h", [offset + loudness, offset - loudness] * half).tobytes()


def stream(*parts):
    """Chunks from (count, level) pairs, after the lead-in that is not looked at."""
    chunks = [chunk(ROOM)] * LEAD_IN_CHUNKS
    for count, loudness in parts:
        chunks += [chunk(loudness)] * count
    return chunks


def cut(chunks, segmenter=None):
    """Feed the chunks; returns (the utterances, in chunks each, and the segmenter)."""
    segmenter = segmenter or Segmenter()
    found = []
    for piece in chunks:
        sound = segmenter.feed(piece)
        if sound is not None:
            found.append(len(sound) // CHUNK_BYTES)
    return found, segmenter


class TheLevel(unittest.TestCase):
    def test_it_is_how_far_the_sound_swings(self):
        self.assertAlmostEqual(handsfree.level(chunk(1234)), 1234.0)
        self.assertEqual(handsfree.level(b""), 0.0)

    def test_a_steady_offset_counts_as_nothing(self):
        self.assertAlmostEqual(handsfree.level(chunk(0, offset=900)), 0.0)
        self.assertAlmostEqual(handsfree.level(chunk(500, offset=900)), 500.0)


class CuttingOutWhatWasSaid(unittest.TestCase):
    def test_speech_and_the_pause_after_it_give_one_utterance(self):
        found, _ = cut(stream((20, ROOM), (12, VOICE), (END_QUIET_CHUNKS, ROOM)))
        # What came just before it, the speech, and a little of the pause.
        self.assertEqual(found, [PRE_ROLL_CHUNKS + 12 + TAIL_CHUNKS])

    def test_it_is_handed_over_only_when_the_pause_is_long_enough(self):
        found, segmenter = cut(stream((20, ROOM), (12, VOICE), (END_QUIET_CHUNKS - 1, ROOM)))
        self.assertEqual(found, [])
        self.assertTrue(segmenter.hearing)

    def test_a_breath_between_words_does_not_end_it(self):
        found, _ = cut(stream((20, ROOM), (8, VOICE), (6, ROOM), (8, VOICE),
                              (END_QUIET_CHUNKS, ROOM)))
        self.assertEqual(found, [PRE_ROLL_CHUNKS + 22 + TAIL_CHUNKS])

    def test_two_things_said_are_two_utterances(self):
        found, _ = cut(stream((20, ROOM), (10, VOICE), (END_QUIET_CHUNKS + 10, ROOM),
                              (6, VOICE), (END_QUIET_CHUNKS, ROOM)))
        self.assertEqual(found, [PRE_ROLL_CHUNKS + 10 + TAIL_CHUNKS,
                                 PRE_ROLL_CHUNKS + 6 + TAIL_CHUNKS])

    def test_a_click_is_not_speech(self):
        for clicks in (1, 2):
            found, segmenter = cut(stream((20, ROOM), (clicks, 9000), (40, ROOM)))
            self.assertEqual(found, [], clicks)
            self.assertFalse(segmenter.hearing)

    def test_the_thump_of_a_microphone_waking_is_not_looked_at(self):
        chunks = [chunk(7000), chunk(2500)] + [chunk(1200)] * (LEAD_IN_CHUNKS - 2)
        found, segmenter = cut(chunks + [chunk(ROOM)] * 40)
        self.assertEqual(found, [])
        self.assertFalse(segmenter.hearing)
        self.assertAlmostEqual(segmenter.floor, ROOM, delta=1)

    def test_a_noisy_room_needs_a_louder_voice(self):
        noisy = 1500
        quiet_voice, _ = cut(stream((30, noisy), (12, 2400), (END_QUIET_CHUNKS, noisy)))
        loud_voice, _ = cut(stream((30, noisy), (12, 6000), (END_QUIET_CHUNKS, noisy)))
        self.assertEqual(quiet_voice, [])
        self.assertEqual(loud_voice, [PRE_ROLL_CHUNKS + 12 + TAIL_CHUNKS])

    def test_a_room_that_goes_quiet_is_followed_down_fast(self):
        # Somebody was talking when the listening began, and then stopped.
        found, segmenter = cut(stream((1, 3000), (15, ROOM)))
        self.assertEqual(found, [])
        self.assertLess(segmenter.floor, ROOM * 1.05)
        found, _ = cut([chunk(1100)] * 8 + [chunk(ROOM)] * END_QUIET_CHUNKS, segmenter)
        self.assertEqual(len(found), 1)

    def test_a_room_that_gets_a_little_louder_is_followed_up_slowly(self):
        _, segmenter = cut(stream((10, ROOM), (200, ROOM + 150)))
        self.assertGreater(segmenter.floor, ROOM + 100)
        self.assertFalse(segmenter.hearing)

    def test_speech_without_end_is_cut_at_a_minute(self):
        found, segmenter = cut(stream((10, ROOM), (MAX_CHUNKS + 50, VOICE)))
        self.assertEqual(found, [MAX_CHUNKS])
        self.assertTrue(segmenter.hearing)  # and what follows is the next one

    def test_what_held_no_words_becomes_the_rooms_level(self):
        hum = [chunk(1000)] * 30 + [chunk(ROOM)] * END_QUIET_CHUNKS
        found, segmenter = cut(stream((20, ROOM)) + hum)
        self.assertEqual(len(found), 1)
        segmenter.not_speech()
        again, _ = cut(hum, segmenter)
        self.assertEqual(again, [])  # the same hum does not start another
        louder, _ = cut([chunk(4000)] * 10 + [chunk(ROOM)] * END_QUIET_CHUNKS, segmenter)
        self.assertEqual(len(louder), 1)


class FakeRecorder:
    """Stands in for the arecord process: its sound comes through a real pipe,
    so that reading waits, as it does at a microphone."""

    def __init__(self, chunks=(), then_end=False, complaint=b""):
        read_end, self._write_end = os.pipe()
        self.stdout = os.fdopen(read_end, "rb")
        self.stderr = io.BytesIO(complaint)
        self.killed = False
        # A pipe holds little, so the sound is written by a thread of its own,
        # which waits for the reader as a recorder waits for nobody.
        self._todo = queue.Queue()
        threading.Thread(target=self._write, daemon=True).start()
        self.give(chunks)
        if then_end:
            self._todo.put(None)

    def give(self, chunks):
        for piece in chunks:
            self._todo.put(piece)

    def _write(self):
        while True:
            piece = self._todo.get()
            try:
                if piece is None:
                    os.close(self._write_end)
                    return
                os.write(self._write_end, piece)
            except OSError:
                return  # the reader has gone

    def kill(self):
        self.killed = True
        # Ends the reader's wait, as killing a recorder does: its pipe closes.
        self._todo.put(None)

    def wait(self, timeout=None):
        return 0


SAID = stream((15, ROOM), (10, VOICE), (END_QUIET_CHUNKS, ROOM))


def until(condition, seconds=10.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return False


class FakeVoices:
    """Stands in for what a run keeps of the voices it hears (a
    voicetag.Conversation). `fails` names the step that breaks."""

    def __init__(self, voice="what was made of the voice", fails=""):
        self.voice, self.fails = voice, fails
        self.begun, self.judged, self.warmed = [], [], 0

    def _or_break(self, step):
        if self.fails == step:
            raise RuntimeError(f"{step} broke")

    def warm(self):
        self.warmed += 1
        self._or_break("warm")

    def begin(self, sound):
        self._or_break("begin")
        self.begun.append(sound)
        return "the voiceprint being made"

    def judge(self, pending, words, levels, floor):
        self._or_break("judge")
        self.judged.append((pending, words, list(levels), floor))
        return self.voice


class TheEar(unittest.TestCase):
    def ear(self, recorder, transcribe, available=True, pause=0.01, busy=False, voices=None):
        """An ear on stand-ins. `recorder` is the recorder, or a list of the
        recorders that each start of one gives in turn. A recorder that ends
        by itself is started again after `pause` seconds. `busy`: the ear of
        a run that shows its work with the busy light. `voices`: of a run
        that is told whose voice a message was."""
        ear = Ear(transcribe=transcribe, busy=busy, voices=voices)
        given = ({"side_effect": list(recorder)} if isinstance(recorder, list)
                 else {"return_value": recorder})
        patches = [
            mock.patch.object(handsfree, "REOPEN_AFTER", pause),
            mock.patch.object(hearing, "available", return_value=available),
            mock.patch.object(hearing, "find_microphone", return_value=("mic", "Brio 100")),
            mock.patch.object(handsfree.subprocess, "Popen", **given)]
        for patch in patches:
            self.popen = patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(ear.stop)
        return ear

    def test_what_was_said_can_be_taken_as_words(self):
        sent = []
        ear = self.ear(FakeRecorder(SAID), lambda wav: sent.append(wav) or "Hello robot.")
        self.assertTrue(ear.start())
        self.assertTrue(until(lambda: sent))
        self.assertTrue(until(lambda: ear.state == handsfree.LISTENING))
        self.assertEqual(ear.take(), "Hello robot.")
        self.assertIsNone(ear.take())
        self.assertEqual(sent[0][:4], b"RIFF")  # a WAV file of the utterance alone
        self.assertEqual(len(sent[0]) - 44,
                         (PRE_ROLL_CHUNKS + 10 + TAIL_CHUNKS) * CHUNK_BYTES)

    def test_the_recorder_runs_without_an_end_at_speech_format(self):
        ear = self.ear(FakeRecorder(), lambda wav: "")
        ear.start()
        self.assertEqual(self.popen.call_args.args[0], [
            "arecord", "-q", "-D", "mic", "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", "16000"])

    def test_sound_without_words_is_no_message_and_listening_goes_on(self):
        answers = iter(["", "Second try."])
        recorder = FakeRecorder(SAID)
        ear = self.ear(recorder, lambda wav: next(answers))
        ear.start()
        recorder.give([chunk(9000)] * 10 + [chunk(ROOM)] * END_QUIET_CHUNKS)
        self.assertTrue(until(lambda: ear.take() == "Second try."))

    def test_a_failure_to_transcribe_is_kept_as_trouble_and_listening_goes_on(self):
        calls = []

        def transcribe(wav):
            calls.append(wav)
            if len(calls) == 1:
                raise RuntimeError("xAI could not be reached")
            return "Now it works."

        recorder = FakeRecorder(SAID)
        ear = self.ear(recorder, transcribe)
        ear.start()
        self.assertTrue(until(lambda: ear.trouble))
        self.assertEqual(ear.trouble, "xAI could not be reached")
        self.assertEqual(ear.problem, "")
        recorder.give([chunk(9000)] * 10 + [chunk(ROOM)] * END_QUIET_CHUNKS)
        self.assertTrue(until(lambda: ear.take() == "Now it works."))

    def busy(self):
        return FakeRecorder(then_end=True, complaint=b"arecord: audio open error:\n busy\n")

    def test_a_recorder_that_ends_by_itself_is_started_again_and_listening_goes_on(self):
        # The webcam is the microphone: a recorder started while it takes a
        # photo can end at once. The next one, a moment later, works.
        ear = self.ear([self.busy(), FakeRecorder(SAID)], lambda wav: "Still here.")
        self.assertTrue(ear.start())
        self.assertTrue(until(lambda: ear.take() == "Still here."))
        self.assertEqual(self.popen.call_count, 2)
        self.assertEqual(ear.problem, "")
        self.assertEqual(ear.note, "the microphone stopped (arecord: audio open error: busy) "
                                   "and was opened again")

    def test_only_when_every_try_has_failed_has_listening_ended(self):
        recorders = [self.busy() for _ in range(handsfree.REOPEN_TRIES + 1)]
        ear = self.ear(recorders, lambda wav: "")
        ear.start()
        self.assertTrue(until(lambda: ear.problem))
        self.assertEqual(ear.problem, "the microphone stopped: arecord: audio open error: busy "
                                      f"(tried {handsfree.REOPEN_TRIES} times to start it again)")
        self.assertEqual(self.popen.call_count, handsfree.REOPEN_TRIES + 1)
        self.assertEqual(ear.note, "")

    def test_the_tries_count_anew_once_a_recorder_gives_sound(self):
        lasting = FakeRecorder(SAID)  # works, and keeps working
        ear = self.ear([self.busy(), FakeRecorder([chunk(ROOM)] * 3, then_end=True),
                        self.busy(), lasting], lambda wav: "At last.")
        with mock.patch.object(handsfree, "REOPEN_TRIES", 2):
            ear.start()
            self.assertTrue(until(lambda: ear.take() == "At last."))
        self.assertEqual(ear.problem, "")  # three ended, but never two in a row

    def test_a_microphone_that_is_gone_for_a_moment_is_looked_for_again(self):
        # A USB device that was reset comes back after a second or two.
        ear = self.ear([self.busy(), FakeRecorder(SAID)], lambda wav: "Back.")
        looks = [RuntimeError("no microphone was found"), ("mic", "Brio 100")]
        with mock.patch.object(hearing, "find_microphone",
                               side_effect=[("mic", "Brio 100")] + looks):
            ear.start()
            self.assertTrue(until(lambda: ear.take() == "Back."))
        self.assertEqual(ear.problem, "")

    def test_while_it_waits_to_start_again_it_says_so_and_a_stop_is_at_once(self):
        ear = self.ear([self.busy()], lambda wav: "", pause=30)
        ear.start()
        self.assertTrue(until(lambda: ear.state == handsfree.REOPENING))
        started = time.monotonic()
        ear.stop()
        self.assertLess(time.monotonic() - started, 2)
        self.assertFalse(ear._thread.is_alive())
        self.assertEqual((ear.problem, self.popen.call_count), ("", 1))

    def test_a_recorder_started_as_the_ear_is_stopped_is_ended_too(self):
        # stop() comes while the next recorder is being started: that one
        # must not be left recording for nobody.
        first, second = self.busy(), FakeRecorder(SAID)
        ear = self.ear(FakeRecorder(), lambda wav: "")
        given = [first, second]

        def recorder():
            if len(given) == 1:  # the second start: the stop comes meanwhile
                ear._stopping.set()
            return given.pop(0)

        ear._recorder = recorder
        ear.start()
        self.assertTrue(until(lambda: second.killed))
        self.assertTrue(until(lambda: not ear._thread.is_alive()))
        self.assertEqual(ear.problem, "")

    def test_stopping_ends_the_recorder_and_is_no_problem(self):
        recorder = FakeRecorder(SAID[:20])
        ear = self.ear(recorder, lambda wav: "")
        ear.start()
        ear.stop()
        self.assertTrue(recorder.killed)
        self.assertEqual(ear.problem, "")
        self.assertFalse(ear._thread.is_alive())

    def test_words_worked_out_after_the_stop_are_dropped(self):
        release = threading.Event()

        def slow(wav):
            release.wait(5)
            return "Too late."

        ear = self.ear(FakeRecorder(SAID), slow)
        ear.start()
        self.assertTrue(until(lambda: ear.state == handsfree.WORKING))
        ear._stopping.set()
        release.set()
        ear.stop()
        self.assertIsNone(ear.take())

    def test_where_hearing_cannot_work_it_does_not_start(self):
        ear = self.ear(FakeRecorder(), lambda wav: "", available=False)
        self.assertFalse(ear.start())
        self.assertIn("XAI_API_KEY", ear.problem)
        self.popen.assert_not_called()

    def test_a_microphone_never_found_is_a_problem_after_the_tries_not_a_crash(self):
        ear = self.ear(FakeRecorder(), lambda wav: "")
        with mock.patch.object(hearing, "find_microphone",
                               side_effect=RuntimeError("no microphone was found")):
            self.assertTrue(ear.start())
            self.assertTrue(until(lambda: ear.problem))
        self.assertEqual(ear.problem, "the microphone could not be opened: no microphone was "
                                      f"found (tried {handsfree.REOPEN_TRIES} more times)")
        self.popen.assert_not_called()

    def test_a_microphone_missing_when_listening_begins_is_tried_again(self):
        # Gone for a moment as the wait begins (a USB device coming back
        # after a reset): the next try finds it.
        ear = self.ear(FakeRecorder(SAID), lambda wav: "Found you.")
        with mock.patch.object(hearing, "find_microphone",
                               side_effect=[RuntimeError("no microphone was found"),
                                            ("mic", "Brio 100")]):
            self.assertTrue(ear.start())
            self.assertTrue(until(lambda: ear.take() == "Found you."))
        self.assertEqual(ear.problem, "")
        self.assertEqual(ear.note, "the microphone could not be opened at first (no microphone "
                                   "was found) and was opened a moment later")
        self.assertEqual(self.popen.call_count, 1)

    def test_a_stop_while_it_tries_to_open_the_microphone_is_at_once(self):
        ear = self.ear(FakeRecorder(), lambda wav: "", pause=30)
        with mock.patch.object(hearing, "find_microphone",
                               side_effect=RuntimeError("no microphone was found")):
            ear.start()
            self.assertTrue(until(lambda: ear.state == handsfree.REOPENING))
            started = time.monotonic()
            ear.stop()
        self.assertLess(time.monotonic() - started, 2)
        self.assertFalse(ear._thread.is_alive())
        self.assertEqual(ear.problem, "")
        self.popen.assert_not_called()


class TheVoiceThatSaidIt(unittest.TestCase):
    """The ear of a run that is told of voices has each message's voice
    judged, beside the request for its words, and hands both over together."""

    ear = TheEar.ear

    def heard(self, voices, transcribe=None):
        ear = self.ear(FakeRecorder(SAID), transcribe or (lambda wav: "Hello robot."),
                       voices=voices)
        self.assertTrue(ear.start())
        found = []
        self.assertTrue(until(lambda: found.append(ear.take()) or found[-1]))
        return found[-1]

    def test_the_words_come_with_what_was_made_of_the_voice(self):
        voices = FakeVoices()
        said = self.heard(voices)
        self.assertEqual(said, "Hello robot.")
        self.assertIsInstance(said, handsfree.Said)
        self.assertEqual(said.voice, "what was made of the voice")

    def test_the_voice_is_judged_from_the_sound_of_the_message_alone(self):
        voices = FakeVoices()
        self.heard(voices)
        self.assertEqual([len(sound) for sound in voices.begun],
                         [(PRE_ROLL_CHUNKS + 10 + TAIL_CHUNKS) * CHUNK_BYTES])

    def test_it_is_told_the_words_the_levels_and_the_rooms_own_level(self):
        voices = FakeVoices()
        self.heard(voices)
        (pending, words, levels, floor), = voices.judged
        self.assertEqual((pending, words), ("the voiceprint being made", "Hello robot."))
        self.assertAlmostEqual(max(levels), VOICE, delta=1)
        self.assertAlmostEqual(min(levels), ROOM, delta=1)
        self.assertAlmostEqual(floor, ROOM, delta=5)

    def test_the_voiceprint_is_begun_before_the_words_are_asked_for(self):
        order = []
        voices = FakeVoices()
        begin = voices.begin
        voices.begin = lambda sound: order.append("the voice") or begin(sound)
        self.heard(voices, lambda wav: order.append("the words") or "Hello robot.")
        self.assertEqual(order, ["the voice", "the words"])

    def test_the_model_is_warmed_as_the_ear_starts(self):
        voices = FakeVoices()
        ear = self.ear(FakeRecorder(), lambda wav: "", voices=voices)
        ear.start()
        self.assertEqual(voices.warmed, 1)

    def test_without_it_the_words_have_no_voice(self):
        said = self.heard(None)
        self.assertEqual(said, "Hello robot.")
        self.assertIsNone(said.voice)

    def test_whatever_goes_wrong_with_the_voice_the_words_are_heard(self):
        for step in ("warm", "begin", "judge"):
            with self.subTest(step=step):
                voices = FakeVoices(fails=step)
                said = self.heard(voices)
                self.assertEqual(said, "Hello robot.")
                if step == "judge":
                    self.assertIsNone(said.voice)
                else:
                    # What can still be told is told: how it was spoken needs
                    # no voiceprint.
                    self.assertEqual(said.voice, "what was made of the voice")
                if step == "begin":
                    self.assertIsNone(voices.judged[0][0])

    def test_sound_without_words_has_no_voice_to_tell_of(self):
        answers = iter(["", "Second try."])
        voices = FakeVoices()
        recorder = FakeRecorder(SAID)
        ear = self.ear(recorder, lambda wav: next(answers), voices=voices)
        ear.start()
        recorder.give([chunk(9000)] * 10 + [chunk(ROOM)] * END_QUIET_CHUNKS)
        self.assertTrue(until(lambda: ear.take() == "Second try."))
        self.assertEqual(len(voices.begun), 2)
        self.assertEqual([words for _, words, _, _ in voices.judged], ["Second try."])


class TheListeningLight(unittest.TestCase):
    """The light is on only while the ear really hears: never during the lead-in,
    in which nothing said is heard, nor while the words are worked out."""

    def setUp(self):
        self.switched = []  # (on, how many chunks had been fed when it was switched)
        self.fed = 0
        self.answers = []   # what switch() says, in turn; "" once they run out
        real_feed = Segmenter.feed

        def feed(segmenter, piece):
            self.fed += 1
            return real_feed(segmenter, piece)

        def switch(on):
            self.switched.append((on, self.fed))
            return self.answers.pop(0) if self.answers else ""

        def busy(on):
            self.busy_switched.append(on)
            return ""

        self.busy_switched = []
        for patch in (mock.patch.object(Segmenter, "feed", feed),
                      mock.patch.object(handsfree.light.LISTENING, "switch",
                                        side_effect=switch),
                      mock.patch.object(handsfree.light.BUSY, "switch", side_effect=busy)):
            patch.start()
            self.addCleanup(patch.stop)

    def ear(self, recorder, transcribe=lambda wav: ""):
        return TheEar.ear(self, recorder, transcribe)

    def lit(self):
        return bool(self.switched) and self.switched[-1][0]

    def test_an_ear_of_a_run_that_shows_no_work_leaves_the_busy_light_alone(self):
        recorder = FakeRecorder(SAID)
        ear = self.ear(recorder, lambda wav: "Hello.")
        ear.start()
        self.assertTrue(until(lambda: ear.take() == "Hello."))
        ear.stop()
        self.assertEqual(self.busy_switched, [])

    def test_it_comes_on_only_once_the_lead_in_is_over(self):
        ear = self.ear(FakeRecorder(stream((5, ROOM))))
        self.assertEqual(ear.state, handsfree.OPENING)
        ear.start()
        self.assertTrue(until(lambda: len(self.switched) == 2))
        # Put out as the microphone first gives sound, lit after the chunk that
        # sets the room's level: never while what is said would be lost.
        self.assertEqual(self.switched, [(False, 0), (True, LEAD_IN_CHUNKS + 1)])
        self.assertEqual(ear.state, handsfree.LISTENING)

    def test_it_stays_on_while_hearing_and_is_out_while_the_words_are_worked_out(self):
        during = []
        ear = self.ear(FakeRecorder(SAID), lambda wav: during.append(self.lit()) or "")
        ear.start()
        # No words in it: the listening goes on, and the light says so.
        self.assertTrue(until(lambda: len(self.switched) == 4))
        self.assertEqual(during, [False])
        self.assertEqual(self.switched, [(False, 0), (True, LEAD_IN_CHUNKS + 1),
                                         (False, len(SAID)), (True, len(SAID))])

    def test_it_stays_out_once_words_have_been_handed_over(self):
        # Whoever waits takes the words and stops the ear a moment later: lit
        # in between, the light blinked after every spoken reply.
        recorder = FakeRecorder(SAID)
        ear = self.ear(recorder, lambda wav: "Hello.")
        ear.start()
        self.assertTrue(until(lambda: ear.take() == "Hello."))
        recorder.give([chunk(ROOM)] * 3)  # the ear is still fed until it is stopped
        self.assertTrue(until(lambda: self.fed == len(SAID) + 3))
        ear.stop()
        self.assertEqual(self.switched, [(False, 0), (True, LEAD_IN_CHUNKS + 1),
                                         (False, len(SAID))])

    def test_stopping_puts_it_out_and_it_stays_out(self):
        ear = self.ear(FakeRecorder(stream((5, ROOM))))
        ear.start()
        self.assertTrue(until(self.lit))
        ear.stop()
        self.assertFalse(self.lit())
        self.assertEqual(len(self.switched), 3)

    def test_a_recorder_that_ends_puts_it_out_until_the_new_one_has_settled(self):
        first = stream((5, ROOM))
        ear = self.ear([FakeRecorder(first, then_end=True), FakeRecorder(stream((5, ROOM)))])
        ear.start()
        self.assertTrue(until(lambda: len(self.switched) == 4))
        self.assertEqual(self.switched, [(False, 0), (True, LEAD_IN_CHUNKS + 1),
                                         (False, len(first)),
                                         (True, len(first) + LEAD_IN_CHUNKS + 1)])

    def test_an_ear_that_never_has_the_microphone_never_touches_it(self):
        # Another interface is listening: its light is not this ear's.
        busy = [TheEar.busy(self) for _ in range(handsfree.REOPEN_TRIES + 1)]
        ear = self.ear(busy)
        ear.start()
        self.assertTrue(until(lambda: ear.problem))
        ear.stop()
        self.assertEqual(self.switched, [])

    def test_a_light_that_cannot_be_switched_is_said_and_listening_goes_on(self):
        self.answers = ["pinctrl: permission denied"]
        ear = self.ear(FakeRecorder(SAID), lambda wav: "Still heard.")
        ear.start()
        self.assertTrue(until(lambda: ear.take() == "Still heard."))
        self.assertEqual(ear.note, "the listening light cannot be switched (pinctrl: "
                                   "permission denied); listening goes on without it")
        self.assertEqual(ear.problem, "")


class TheBusyLightAtTheEar(unittest.TestCase):
    """In a run that shows its work, the ear lights the busy light for as long
    as it turns what was said into words: the listening light goes out and
    the busy light comes on together. With words to hand over it stays on,
    for the run to put out when it next waits."""

    def setUp(self):
        self.switched = []  # ("listening" or "busy", on), in the order they were switched
        self.answers = []   # what the busy light's switch() says, in turn; "" after them

        def switch(which):
            def switched(on):
                self.switched.append((which, on))
                return self.answers.pop(0) if which == "busy" and self.answers else ""
            return switched

        for patch in (mock.patch.object(handsfree.light.LISTENING, "switch",
                                        side_effect=switch("listening")),
                      mock.patch.object(handsfree.light.BUSY, "switch",
                                        side_effect=switch("busy"))):
            patch.start()
            self.addCleanup(patch.stop)

    def ear(self, recorder, transcribe=lambda wav: "", busy=True):
        return TheEar.ear(self, recorder, transcribe, busy=busy)

    def busy(self):
        return [on for which, on in self.switched if which == "busy"]

    def lit(self, which):
        states = [on for name, on in self.switched if name == which]
        return bool(states) and states[-1]

    def test_it_is_lit_while_the_words_are_worked_out_and_out_again_without_any(self):
        during = []
        ear = self.ear(FakeRecorder(SAID),
                       lambda wav: during.append((self.lit("listening"), self.lit("busy"))) or "")
        ear.start()
        self.assertTrue(until(lambda: self.busy() == [True, False]))
        # While the words were worked out: the listening light out, this one on.
        self.assertEqual(during, [(False, True)])
        # No words in it: the listening goes on, and both lights say so.
        self.assertTrue(until(lambda: self.lit("listening")))
        self.assertEqual(self.switched, [("listening", False), ("listening", True),
                                         ("listening", False), ("busy", True),
                                         ("listening", True), ("busy", False)])
        self.assertEqual(ear.state, handsfree.LISTENING)

    def test_it_is_not_touched_before_something_was_said(self):
        ear = self.ear(FakeRecorder(stream((5, ROOM))))
        ear.start()
        self.assertTrue(until(lambda: self.lit("listening")))
        ear.stop()
        self.assertEqual(self.busy(), [])

    def test_it_stays_lit_once_words_have_been_handed_over(self):
        # The run takes the words, stops the ear and goes on working: the
        # light is the run's from here on.
        recorder = FakeRecorder(SAID)
        ear = self.ear(recorder, lambda wav: "Hello.")
        ear.start()
        self.assertTrue(until(lambda: ear.take() == "Hello."))
        recorder.give([chunk(ROOM)] * 3)  # the ear is still fed until it is stopped
        ear.stop()
        self.assertFalse(ear._thread.is_alive())
        self.assertEqual(self.busy(), [True])
        self.assertFalse(self.lit("listening"))

    def test_an_ear_stopped_while_it_works_out_the_words_puts_it_out(self):
        # A typed reply, or STOP, came first: what was said is dropped.
        working, go_on = threading.Event(), threading.Event()

        def transcribe(wav):
            working.set()
            go_on.wait(10)
            return "Too late."

        ear = self.ear(FakeRecorder(SAID), transcribe)
        ear.start()
        self.assertTrue(working.wait(10))
        self.assertEqual(self.busy(), [True])
        stopper = threading.Thread(target=ear.stop)
        stopper.start()
        self.assertTrue(until(lambda: self.busy() == [True, False]))
        go_on.set()
        stopper.join(10)
        self.assertFalse(stopper.is_alive())
        self.assertIsNone(ear.take())
        self.assertEqual(self.busy(), [True, False])

    def test_a_piece_without_words_and_then_one_with(self):
        answers = iter(["", "Second try."])
        recorder = FakeRecorder(SAID)
        ear = self.ear(recorder, lambda wav: next(answers))
        ear.start()
        self.assertTrue(until(lambda: self.busy() == [True, False]))
        recorder.give([chunk(9000)] * 10 + [chunk(ROOM)] * END_QUIET_CHUNKS)
        self.assertTrue(until(lambda: ear.take() == "Second try."))
        ear.stop()
        self.assertEqual(self.busy(), [True, False, True])

    def test_a_busy_light_that_cannot_be_switched_is_said_and_listening_goes_on(self):
        self.answers = ["pinctrl: permission denied"]
        ear = self.ear(FakeRecorder(SAID), lambda wav: "Still heard.")
        ear.start()
        self.assertTrue(until(lambda: ear.take() == "Still heard."))
        self.assertEqual(ear.note, "the busy light cannot be switched (pinctrl: "
                                   "permission denied); listening goes on without it")
        self.assertEqual(ear.problem, "")


class FakeEar:
    """Stands in for the ear in the console's tests. `script` is shared by all
    the ears a test opens: each entry is what one ear will hear, or None."""

    script = []
    starts = True
    opened = []

    def __init__(self, busy=False, voices=None):
        self.state, self.problem, self.trouble, self.note = handsfree.LISTENING, "", "", ""
        self.busy = busy
        self.voices = voices
        self.stopped = False
        self.words = FakeEar.script.pop(0) if FakeEar.script else None
        FakeEar.opened.append(self)

    def start(self):
        # The one reason the real ear does not start at all; a microphone
        # that cannot be opened yet is tried again on its thread.
        if not FakeEar.starts:
            self.problem = "there is no microphone recorder here, or XAI_API_KEY is not set"
        return FakeEar.starts

    def take(self):
        words, self.words = self.words, None
        return words

    def stop(self):
        self.stopped = True


class AnEarThatWasOpenedAgain(unittest.TestCase):
    def test_it_is_told_once_and_listening_goes_on(self):
        out = io.StringIO()
        console = Console(stdin=io.StringIO(""), stdout=out, interrupts=NoWaitInterrupts())
        FakeEar.opened = []
        ear = FakeEar()
        ear.note = "the microphone stopped (arecord: busy) and was opened again"
        self.assertTrue(console._ear_alive(ear))
        self.assertIn("Hands-free: the microphone stopped (arecord: busy) and was opened again.",
                      out.getvalue())
        self.assertEqual(ear.note, "")
        told = out.getvalue()
        self.assertTrue(console._ear_alive(ear))
        self.assertEqual(out.getvalue(), told)


def fake_ears(case, *script, starts=True):
    FakeEar.script, FakeEar.starts, FakeEar.opened = list(script), starts, []
    patch = mock.patch.object(handsfree, "Ear", FakeEar)
    patch.start()
    case.addCleanup(patch.stop)


def spoken(words, voice):
    """What an ear hands over for a message whose voice it has had judged."""
    said = handsfree.Said(words)
    said.voice = voice
    return said


class WhatTheEarMadeOfAVoiceIsShown(unittest.TestCase):
    def console(self, **flags):
        self.out = io.StringIO()
        console = Console(stdin=io.StringIO(""), stdout=self.out, interrupts=NoWaitInterrupts(),
                          **flags)
        self.saved = io.StringIO()
        console.set_transcript(self.saved)
        return console

    def test_as_a_note_of_the_programs_with_the_measurements_under_it(self):
        self.console().voice_note(voicetag.Voice("Anna", "likely", ["fast"], "10 words in 2.0 s"))
        self.assertEqual(self.out.getvalue(),
                         "  The ear took that for Anna's voice (likely). How it was spoken: "
                         "fast.\n  heard: 10 words in 2.0 s\n")
        self.assertEqual(self.saved.getvalue(), self.out.getvalue())

    def test_with_activity_off_the_note_stays_and_the_measurements_go(self):
        # The chat's record is what the memory is made from: it says who a
        # line was taken to be from, whatever is switched off on the screen.
        self.console(activity=False).voice_note(
            voicetag.Voice("unknown", figures="3 words in 1.0 s"))
        self.assertEqual(self.saved.getvalue(),
                         "  The ear took that for a voice it does not know.\n")

    def test_where_nothing_was_made_of_the_voice_only_the_measurements_are_shown(self):
        console = self.console()
        console.voice_note(None)
        self.assertEqual(self.out.getvalue(), "")
        console.voice_note(voicetag.Voice(figures="3 words in 1.0 s"))
        self.assertEqual(self.out.getvalue(), "  heard: 3 words in 1.0 s\n")

    def test_every_ask_forgets_the_voice_of_the_reply_before(self):
        console, _ = piped_console("typed\n")
        console.last_voice = "the voice of a spoken message before"
        self.assertEqual(console.ask(), "typed")
        self.assertIsNone(console.last_voice)


@unittest.skipUnless(os.name == "posix", "waiting on the keyboard and the ear needs select()")
class AtTheChatsPrompt(unittest.TestCase):
    def console(self, typed=None):
        read_end, write_end = os.pipe()
        self.addCleanup(os.close, write_end)
        keyboard = os.fdopen(read_end, "r")
        self.addCleanup(keyboard.close)
        if typed is not None:
            os.write(write_end, typed.encode())
        self.out = io.StringIO()
        console = Console(stdin=keyboard, stdout=self.out, interrupts=NoWaitInterrupts())
        console.tty = True
        console.hands_free = True
        return console

    def test_a_spoken_message_is_the_reply_and_is_shown_as_heard(self):
        fake_ears(self, "What time is it?")
        console = self.console()
        self.assertEqual(console.ask(), "What time is it?")
        self.assertIn("(listening: speak, or type)", self.out.getvalue())
        self.assertTrue(self.out.getvalue().endswith("you> (heard) What time is it?\n"))
        self.assertTrue(FakeEar.opened[0].stopped)

    def test_the_console_remembers_whether_the_last_reply_was_spoken(self):
        fake_ears(self, None)
        console = self.console(typed="typed\n")
        self.assertEqual(console.ask(), "typed")
        self.assertFalse(console.last_reply_heard)
        fake_ears(self, "Spoken.")
        self.assertEqual(console.ask(), "Spoken.")
        self.assertTrue(console.last_reply_heard)

    def test_a_typed_line_is_the_reply_all_the_same(self):
        fake_ears(self, None)
        console = self.console(typed="  typed instead \n")
        self.assertEqual(console.ask(), "typed instead")
        self.assertTrue(FakeEar.opened[0].stopped)

    def test_an_empty_line_is_still_the_empty_reply(self):
        fake_ears(self, None)
        self.assertEqual(self.console(typed="\n").ask(), "")

    def test_the_spoken_message_goes_into_the_saved_transcript(self):
        fake_ears(self, "Hello.")
        console = self.console()
        saved = io.StringIO()
        console.set_transcript(saved)
        console.ask()
        self.assertIn("you> (heard) Hello.\n", saved.getvalue())

    def test_what_the_ear_made_of_the_voice_is_kept_and_shown_under_the_message(self):
        voice = voicetag.Voice("Anna", "likely")
        fake_ears(self, spoken("Hello.", voice))
        console = self.console()
        saved = io.StringIO()
        console.set_transcript(saved)
        reply_ = console.ask()
        self.assertEqual(reply_, "Hello.")
        self.assertIs(type(reply_), str)  # the words alone: the voice is the console's to keep
        self.assertIs(console.last_voice, voice)
        wanted = "you> (heard) Hello.\n  The ear took that for Anna's voice (likely).\n"
        self.assertTrue(self.out.getvalue().endswith(wanted), self.out.getvalue())
        self.assertIn(wanted, saved.getvalue())

    def test_a_typed_reply_has_no_voice(self):
        fake_ears(self, spoken("Hello.", voicetag.Voice("Anna", "likely")))
        console = self.console()
        console.ask()
        fake_ears(self, None)
        console = self.console(typed="typed\n")
        console.last_voice = "left over"
        self.assertEqual(console.ask(), "typed")
        self.assertIsNone(console.last_voice)

    def test_the_ear_of_a_run_that_is_told_of_voices_is_given_them(self):
        fake_ears(self, "Hello.")
        console = self.console()
        console.voices = "the run's voices"
        console.ask()
        self.assertEqual(FakeEar.opened[0].voices, "the run's voices")

    def test_an_ear_that_cannot_start_is_said_once_and_typing_is_used(self):
        fake_ears(self, starts=False)
        console = self.console()
        with mock.patch("builtins.input", side_effect=["first", "second"]):
            self.assertEqual(console.ask(), "first")
            self.assertEqual(console.ask(), "second")
        self.assertEqual(self.out.getvalue().count("Hands-free is not listening"), 1)
        self.assertIn("XAI_API_KEY is not set. Type instead.", self.out.getvalue())

    def test_without_hands_free_no_ear_is_opened(self):
        fake_ears(self, "never heard")
        console = self.console()
        console.hands_free = False
        with mock.patch("builtins.input", return_value="typed"):
            self.assertEqual(console.ask(), "typed")
        self.assertEqual(FakeEar.opened, [])

    def test_while_another_conversation_listens_no_ear_is_opened_and_it_is_said_once(self):
        # Only one conversation listens at a time (robot.single). The run's
        # own locks are asked before the microphone is opened, at each wait.
        fake_ears(self, "never heard", "heard at last")
        console = self.console()
        answers = ["'JustChat' is listening already (process 4321), and only one conversation "
                   "listens at a time"] * 2 + [""]
        asked = []

        def gate():
            asked.append(len(asked))
            return answers[len(asked) - 1]

        console.ear_gate = gate
        with mock.patch("builtins.input", side_effect=["first", "second"]):
            self.assertEqual(console.ask(), "first")
            self.assertEqual(console.ask(), "second")
        self.assertEqual(FakeEar.opened, [])
        said_here = self.out.getvalue()
        self.assertEqual(said_here.count("Hands-free is not listening"), 1)
        self.assertIn("warning: Hands-free is not listening: 'JustChat' is listening already "
                      "(process 4321), and only one conversation listens at a time. Type "
                      "instead.", said_here)
        # That one has ended: the next wait listens.
        self.assertEqual(console.ask(), "never heard")
        self.assertEqual((len(asked), len(FakeEar.opened)), (3, 1))

    def test_no_run_has_set_it_and_the_ear_opens_as_ever(self):
        fake_ears(self, "Hello.")
        console = self.console()
        self.assertIsNone(console.ear_gate)
        self.assertEqual(console.ask(), "Hello.")


class HeardConsole(TerminalConsole):
    """A terminal console whose replies in `spoken` count as heard."""

    spoken = ()

    def ask(self, **how):
        reply = super().ask(**how)
        self.last_reply_heard = reply in self.spoken
        return reply


class TheProgramSaysTheReplies(LoopCase):
    """A conversation that starts with Hands-free on: the program says each
    reply, so the model need not call speak and then repeat itself."""

    def talk(self, script, replies=("stop",), hands_free=True, can_speak=True, say=None,
             **settings):
        console = HeardConsole(list(replies))  # typed: no goodbye is asked for
        console.hands_free = hands_free
        settings.setdefault("conversational", True)
        made = self.made = self.make(script, console=console,
                                     tools={"speak": self.recorder("speak", "Spoken.")},
                                     **settings)
        with mock.patch.object(speaking, "available", return_value=can_speak), \
                mock.patch.object(speaking, "say", side_effect=say) as said:
            self.status = made.run()
        self.said = said
        return console.out.getvalue()

    def test_the_reply_is_said_by_the_program_in_one_call(self):
        self.talk([reply(text_block("Hi there."))])
        self.assertEqual(self.status, "completed")
        self.said.assert_called_once_with("Hi there.")
        self.assertEqual(len(self.client.requests), 1)
        self.assertEqual(self.calls, [])

    def test_every_reply_of_the_conversation_is_said(self):
        self.talk([reply(text_block("One.")), reply(text_block("Two."))],
                  replies=("and again", "stop"))
        self.assertEqual([call.args[0] for call in self.said.call_args_list], ["One.", "Two."])

    def test_the_run_is_told_so_in_the_block_that_differs_from_run_to_run(self):
        self.talk([reply(text_block("Hi."))])
        self.assertTrue(self.made.speaks_replies)
        told = " ".join(self.made.run_facts.split())
        self.assertIn("About this run:", told)
        self.assertTrue(told.endswith(agent_module.prompts.HANDS_FREE_RUN))
        self.assertIn("Do not use the speak tool for a reply", told)
        # Not in the part that runs share and that is written to the cache.
        self.assertNotIn("hands-free run", self.made.system_prompt)

    def test_a_run_without_hands_free_is_told_nothing_and_says_nothing(self):
        self.talk([reply(text_block("Hi."))], hands_free=False)
        self.said.assert_not_called()
        self.assertFalse(self.made.speaks_replies)
        self.assertNotIn("hands-free run", self.made.run_facts)

    def test_a_single_task_is_not_spoken_for(self):
        self.talk([reply(text_block("Done."))], conversational=False)
        self.said.assert_not_called()
        self.assertNotIn("hands-free run", self.made.run_facts)

    def test_where_the_robot_has_no_voice_nothing_changes(self):
        self.talk([reply(text_block("Hi."))], can_speak=False)
        self.said.assert_not_called()
        self.assertNotIn("hands-free run", self.made.run_facts)

    def test_a_reply_the_model_spoke_with_its_tool_is_not_said_twice(self):
        # An instruction that still asks for speak: heard once, as before.
        self.talk([reply(tool_use("speak", {"text": "Hi there."})),
                   reply(text_block("Hi there."))])
        self.assertEqual(self.calls, [("speak", {"text": "Hi there."})])
        self.said.assert_not_called()

    def test_that_holds_for_the_one_turn_only(self):
        self.talk([reply(tool_use("speak", {"text": "One."})), reply(text_block("One.")),
                   reply(text_block("Two."))], replies=("and again", "stop"))
        self.said.assert_called_once_with("Two.")

    def test_a_sound_file_made_but_not_played_is_no_speaking(self):
        self.talk([reply(tool_use("speak", {"text": "For later.", "play": False})),
                   reply(text_block("The file is made."))])
        self.said.assert_called_once_with("The file is made.")

    def test_with_the_box_cleared_since_the_start_nothing_is_said(self):
        def answer(request):
            self.console.hands_free = False  # cleared while the model was answering
            return reply(text_block("Hi."))

        self.talk([answer])
        self.assertTrue(self.made.speaks_replies)
        self.said.assert_not_called()

    def test_speech_that_fails_is_warned_about_and_the_conversation_goes_on(self):
        shown = self.talk([reply(text_block("One.")), reply(text_block("Two."))],
                          replies=("and again", "stop"),
                          say=RuntimeError("xAI could not be reached"))
        self.assertEqual(self.status, "completed")
        self.assertIn("The reply could not be spoken: xAI could not be reached", shown)
        self.assertEqual(len(self.client.requests), 2)

    def test_stop_during_the_speech_cuts_it_short_and_the_conversation_goes_on(self):
        self.talk([reply(text_block("One.")), reply(text_block("Two."))],
                  replies=("and again", "stop"), say=[KeyboardInterrupt(), None])
        self.assertEqual(self.status, "completed")
        self.assertEqual(len(self.client.requests), 2)

    def test_the_goodbye_after_a_spoken_end_word_is_said_once(self):
        console = HeardConsole(["Stop."])
        console.spoken = ("Stop.",)
        console.hands_free = True
        made = self.make([reply(text_block("Hi.")), reply(text_block("See you."))],
                         console=console, conversational=True)
        with mock.patch.object(speaking, "available", return_value=True), \
                mock.patch.object(speaking, "say") as said:
            self.assertEqual(made.run(), "completed")
        self.assertEqual([call.args[0] for call in said.call_args_list], ["Hi.", "See you."])


class VoicedConsole(HeardConsole):
    """A terminal console whose spoken replies come with what the ear made of
    the voice: `voicings` gives it for each of them."""

    voicings = {}

    def ask(self, **how):
        reply = super().ask(**how)
        self.last_voice = self.voicings.get(reply) if self.last_reply_heard else None
        return reply


class ForgetfulConsole(VoicedConsole):
    """One that leaves the voice of a spoken message standing at the typed
    one after it, which the real consoles do not."""

    def ask(self, **how):
        before = self.last_voice
        reply = super().ask(**how)
        if not self.last_reply_heard:
            self.last_voice = before
        return reply


ANNA_LIKELY = '<heard speaker="Anna" match="likely"/>'


class TheLineAboutTheVoice(LoopCase):
    """A conversation that starts with Hands-free on is told whose voice a
    spoken message was and how it was spoken: a line of the program's in
    front of the message, and a paragraph that says what the line is."""

    def talk(self, script, replies=("stop",), voicings=None, hands_free=True, can_hear=True,
             can_speak=False, environment=None, console_class=VoicedConsole, **settings):
        console = console_class(list(replies))
        console.voicings = dict(voicings or {})
        console.spoken = tuple(console.voicings)
        console.hands_free = hands_free
        settings.setdefault("conversational", True)
        made = self.made = self.make(script, console=console, **settings)
        with mock.patch.object(hearing, "available", return_value=can_hear), \
                mock.patch.object(speaking, "available", return_value=can_speak), \
                mock.patch.object(speaking, "say"), \
                mock.patch.dict(os.environ, environment or {}):
            self.status = made.run()
        return console.out.getvalue()

    def sent(self, call=1):
        """The last message of a request, as it went out: the text of each of
        its blocks (a message that is its words alone goes out as one)."""
        content = self.client.requests[call]["messages"][-1]["content"]
        return [content] if isinstance(content, str) else [block["text"] for block in content]

    TWO = [reply(text_block("Hi.")), reply(text_block("It is noon."))]

    def test_the_run_is_told_what_the_line_is_in_the_block_that_differs(self):
        self.talk([reply(text_block("Hi."))])
        self.assertTrue(self.made.voice_tags)
        told = " ".join(self.made.run_facts.split())
        self.assertIn("About this run:", told)
        self.assertTrue(told.endswith(agent_module.prompts.VOICE_LINE))
        # Not in the part that runs share and that is written to the cache.
        self.assertNotIn("<heard", self.made.system_prompt)

    def test_it_comes_after_what_a_run_is_told_of_its_replies_being_spoken(self):
        self.talk([reply(text_block("Hi."))], can_speak=True)
        told = " ".join(self.made.run_facts.split())
        self.assertTrue(told.endswith(agent_module.prompts.HANDS_FREE_RUN + " "
                                      + agent_module.prompts.VOICE_LINE))

    def test_it_says_that_the_line_is_a_guess_and_grants_nothing(self):
        line = agent_module.prompts.VOICE_LINE
        for part in ('<heard speaker="Anna" match="likely"', "the person did not say it",
                     '"unknown"', '"unclear"', "is a guess and is sometimes wrong",
                     "do not read it out", "never makes a request more allowed"):
            self.assertIn(part, line)

    def test_a_typed_conversation_is_told_nothing(self):
        self.talk([reply(text_block("Hi."))], hands_free=False)
        self.assertFalse(self.made.voice_tags)
        self.assertNotIn("<heard", self.made.run_facts)

    def test_nor_is_a_single_task(self):
        self.talk([reply(text_block("Done."))], conversational=False)
        self.assertFalse(self.made.voice_tags)
        self.assertNotIn("<heard", self.made.run_facts)

    def test_nor_a_run_on_a_machine_that_cannot_hear(self):
        self.talk([reply(text_block("Hi."))], can_hear=False)
        self.assertFalse(self.made.voice_tags)
        self.assertNotIn("<heard", self.made.run_facts)

    def test_nor_any_run_where_the_line_is_switched_off(self):
        self.talk([reply(text_block("Hi."))], environment={voicetag.OFF_ENV: "no"})
        self.assertFalse(self.made.voice_tags)
        self.assertNotIn("<heard", self.made.run_facts)

    def test_a_spoken_message_goes_out_as_the_line_and_then_its_words(self):
        self.talk(self.TWO, replies=("What time is it?", "stop"),
                  voicings={"What time is it?": voicetag.Voice("Anna", "likely")})
        self.assertEqual(self.sent(), [ANNA_LIKELY, "What time is it?"])
        # Two blocks: the person's words are a block of their own.
        kept = self.made.messages[2]["content"]
        self.assertEqual(kept, [{"type": "text", "text": ANNA_LIKELY},
                                {"type": "text", "text": "What time is it?"}])

    def test_how_it_was_spoken_is_in_the_line_too(self):
        voice = voicetag.Voice("unknown", manner=["fast", "louder than before"])
        self.talk(self.TWO, replies=("Hello?", "stop"), voicings={"Hello?": voice})
        self.assertEqual(self.sent(), ['<heard speaker="unknown" manner="fast, louder than '
                                       'before"/>', "Hello?"])

    def test_a_message_with_nothing_to_tell_of_is_its_words_alone(self):
        for voice in (voicetag.Voice(), voicetag.Voice(figures="3 words in 1.0 s"), None):
            self.talk(self.TWO, replies=("What time is it?", "stop"),
                      voicings={"What time is it?": voice})
            self.assertEqual(self.sent(), ["What time is it?"])
            self.assertEqual(self.made.messages[2]["content"], "What time is it?")

    def test_a_typed_message_is_its_words_alone_in_such_a_run_too(self):
        console_voice = voicetag.Voice("Anna", "likely")
        self.talk(self.TWO, replies=("What time is it?", "stop"))
        self.assertTrue(self.made.voice_tags)
        self.assertEqual(self.sent(), ["What time is it?"])
        # Even with a voice left standing at the console from a spoken one before.
        self.talk([reply(text_block("Hi.")), reply(text_block("Yes.")), reply(text_block("Noon."))],
                  replies=("Hello.", "What time is it?", "stop"),
                  voicings={"Hello.": console_voice}, console_class=ForgetfulConsole)
        self.assertIs(self.console.last_voice, console_voice)
        self.assertEqual(self.sent(1), [ANNA_LIKELY, "Hello."])
        self.assertEqual(self.sent(2), ["What time is it?"])

    def test_a_run_that_was_not_told_of_the_line_gets_none(self):
        self.talk(self.TWO, replies=("What time is it?", "stop"), can_hear=False,
                  voicings={"What time is it?": voicetag.Voice("Anna", "likely")})
        self.assertEqual(self.sent(), ["What time is it?"])

    def test_an_end_word_is_known_by_the_bare_words(self):
        for word, plain in (("Bye.", "bye"), ("Stop.", "")):
            with self.subTest(word=word), \
                    mock.patch.object(agent_module.power, "power_off") as off:
                self.talk([reply(text_block("Hi.")), reply(text_block("Powering off, goodbye."))],
                          replies=(word,),
                          voicings={word: voicetag.Voice("unknown", manner=["fast"])})
                self.assertEqual(self.status, "completed")
                self.assertEqual(self.made.ending, f"the person's word '{word.lower().strip('.')}'")
                self.assertEqual([call.args[1] for call in off.call_args_list],
                                 [plain] if plain else [])
                # The goodbye was asked for in the usual words: no line went with it.
                asked, = self.sent()
                self.assertTrue(asked.startswith("[System: The person has just said"), asked)

    def test_the_run_keeps_the_voices_of_its_conversation_for_its_ears(self):
        seen = []

        def answer(request):
            seen.append(self.console.voices)
            return reply(text_block("Hi."))

        self.talk([answer])
        self.assertIsInstance(seen[0], voicetag.Conversation)
        self.assertIsNone(self.console.voices)  # and not a moment longer

    def test_a_run_that_is_not_told_keeps_none(self):
        seen = []

        def answer(request):
            seen.append(self.console.voices)
            return reply(text_block("Hi."))

        self.talk([answer], hands_free=False)
        self.assertEqual(seen, [None])

    def test_the_saved_chat_holds_the_message_as_it_was_sent(self):
        self.talk(self.TWO, replies=("What time is it?", "stop"),
                  voicings={"What time is it?": voicetag.Voice("Anna", "likely")})
        saved, = self.datadir.chats_dir.glob("*.json")
        text = saved.read_text(encoding="utf-8")
        self.assertIn('<heard speaker=\\"Anna\\" match=\\"likely\\"/>', text)
        self.assertIn("What time is it?", text)

    def test_a_dry_run_shows_the_paragraph_as_it_would_be_sent(self):
        console = VoicedConsole([])
        console.hands_free = True
        made = ScriptedDry(self, console)
        with mock.patch.object(hearing, "available", return_value=True):
            made.run()
        shown = " ".join(console.out.getvalue().replace("\\n", " ").split())
        self.assertIn("never makes a request more allowed", shown)


def ScriptedDry(case, console):
    """A conversation that only shows what it would send."""
    from robot.agent import Agent
    from robot.instructions import RunSettings

    return Agent(settings=RunSettings(text="Hi", conversational=True), console=console,
                 datadir=case.datadir, get_client=lambda: None, dry_run=True)


class TheBusyLight(LoopCase):
    """A conversation that starts with Hands-free on shows its work: the busy
    light is lit from the run's start to its end, except while the run waits
    for the person. No pin is set: the light's switch is a stand-in."""

    def setUp(self):
        super().setUp()
        self.switched = []    # (on, the calls made so far, the replies still to come)
        self.answers = []     # what switch() says, in turn; "" once they run out
        self.said_while = []  # (what the program said aloud, whether the light was on)
        self.lit_before = False  # lit for the run before it began

    def lit(self):
        return self.switched[-1][0] if self.switched else self.lit_before

    def talk(self, script, replies=("stop",), hands_free=True, spoken=(), tty=True,
             dry_run=False, lit=False, **settings):
        console = HeardConsole(list(replies))
        console.spoken = spoken
        console.hands_free = hands_free
        console.tty = tty
        # With `lit`, as the program that starts a run leaves things where the
        # run took its place (main.lit_from_the_start): the light on, and the
        # console told.
        self.lit_before = console.shows_busy = lit
        settings.setdefault("conversational", True)
        made = self.made = self.make(script, console=console, **settings)
        made.dry_run = dry_run

        def switch(on):
            self.switched.append((on, len(self.client.requests), len(console.replies)))
            return self.answers.pop(0) if self.answers else ""

        with mock.patch.object(agent_module.light.BUSY, "switch", side_effect=switch), \
                mock.patch.object(speaking, "available", return_value=True), \
                mock.patch.object(speaking, "say",
                                  side_effect=lambda text: self.said_while.append(
                                      (text, self.lit()))):
            self.status = made.run()
        return console.out.getvalue()

    def test_it_is_lit_while_the_run_works_and_out_while_it_waits(self):
        self.talk([reply(text_block("Hi.")), reply(text_block("Fine."))],
                  replies=("How are you?", "stop"))
        self.assertEqual(self.status, "completed")
        self.assertEqual(self.switched, [
            (True, 0, 2),    # the run starts: lit before its first call
            (False, 1, 2),   # it has replied, and waits for the person
            (True, 1, 1),    # a message: it works on its reply
            (False, 2, 1),   # it has replied, and waits again
            (True, 2, 0),    # the word that ends it: the run is wound down
            (False, 2, 0)])  # and it has ended

    def test_it_is_still_lit_while_the_reply_is_said(self):
        self.talk([reply(text_block("Hi."))])
        self.assertEqual(self.said_while, [("Hi.", True)])

    def test_it_is_out_while_a_question_of_the_robots_waits_for_its_answer(self):
        self.talk([reply(tool_use("user_prompt", {"message": "Which one?"})),
                   reply(text_block("Done."))], replies=("the red one", "stop"))
        self.assertEqual(self.status, "completed")
        self.assertEqual([on for on, _, _ in self.switched],
                         [True, False, True, False, True, False])
        self.assertEqual(self.switched[1], (False, 1, 2))  # asked in the first call's turn
        self.assertEqual(self.switched[2], (True, 1, 1))   # answered: the turn goes on

    def test_it_is_out_when_nobody_answers_and_the_run_ends(self):
        self.talk([reply(text_block("Hi."))], replies=(None,))
        self.assertEqual(self.status, "completed")
        self.assertEqual([on for on, _, _ in self.switched], [True, False, True, False])

    def test_a_run_that_fails_puts_it_out_too(self):
        self.talk([RuntimeError("the service is down")], tty=False)
        self.assertEqual(self.status, "error")
        self.assertEqual([on for on, _, _ in self.switched], [True, False])

    def test_it_is_out_before_the_pi_is_powered_off(self):
        asked = []
        with mock.patch.object(agent_module.power, "power_off",
                               side_effect=lambda console, word: asked.append(
                                   (word, self.lit()))):
            self.talk([reply(text_block("Hi.")), reply(text_block("Powering off now. Goodbye."))],
                      replies=("Bye.",), spoken=("Bye.",))
        self.assertEqual(self.said_while,
                         [("Hi.", True), ("Powering off now. Goodbye.", True)])
        self.assertEqual(asked, [("bye", False)])
        self.assertEqual(self.switched[-1][0], False)

    def test_a_typed_conversation_never_touches_it(self):
        self.talk([reply(text_block("Hi."))], hands_free=False)
        self.assertEqual(self.status, "completed")
        self.assertEqual(self.switched, [])
        self.assertFalse(self.made.shows_busy)

    def test_a_single_task_never_touches_it_whatever_the_box_says(self):
        self.talk([reply(text_block("Done."))], replies=(), conversational=False)
        self.assertEqual(self.status, "completed")
        self.assertEqual(self.switched, [])

    def test_a_dry_run_never_touches_it(self):
        self.talk([], dry_run=True)
        self.assertEqual(self.switched, [])

    def test_the_box_ticked_while_it_runs_does_not_bring_it_on(self):
        # Decided as the run starts, like what the run is told: the light is
        # the one conversation's that began listening.
        def answer(request):
            self.console.hands_free = True
            return reply(text_block("Hi."))

        self.talk([answer], hands_free=False)
        self.assertEqual(self.switched, [])

    def test_the_ears_of_its_waits_are_told_and_those_of_the_next_run_are_not(self):
        told = []

        def answer(request):
            told.append(self.console.shows_busy)
            return reply(text_block("Hi."))

        self.talk([answer])
        self.assertEqual(told, [True])
        self.assertFalse(self.console.shows_busy)  # the interface's console serves the next run
        self.talk([answer], hands_free=False)
        self.assertEqual(told, [True, False])

    def test_a_light_that_cannot_be_switched_is_warned_about_and_the_run_goes_on(self):
        self.answers = ["pinctrl: permission denied"]
        shown = self.talk([reply(text_block("Hi."))])
        self.assertEqual(self.status, "completed")
        self.assertEqual(shown.count("The busy light cannot be switched"), 1)
        self.assertIn("warning: The busy light cannot be switched (pinctrl: permission "
                      "denied). The run goes on without it.", shown)

    def test_lit_before_the_run_began_it_is_taken_as_it_is_found(self):
        # The owner's word, 2026-12-29: lit "the moment JustChat (or whatever
        # instruction) starts running". The program that starts the run lit
        # it before the API library was loaded: the run does not switch it a
        # second time, and has it on through its first call and the greeting.
        self.talk([reply(text_block("Hi.")), reply(text_block("Fine."))],
                  replies=("How are you?", "stop"), lit=True)
        self.assertEqual(self.status, "completed")
        self.assertTrue(self.made.shows_busy)
        self.assertEqual(self.switched, [
            (False, 1, 2),   # out first when it has greeted, and waits
            (True, 1, 1),
            (False, 2, 1),
            (True, 2, 0),
            (False, 2, 0)])
        self.assertEqual(self.said_while, [("Hi.", True), ("Fine.", True)])

    def test_the_ears_of_such_a_run_are_told_as_those_of_any(self):
        told = []

        def answer(request):
            told.append(self.console.shows_busy)
            return reply(text_block("Hi."))

        self.talk([answer], lit=True)
        self.assertEqual(told, [True])
        self.assertFalse(self.console.shows_busy)

    def test_lit_before_the_run_began_and_the_box_cleared_since_it_is_put_out_at_once(self):
        # The library takes seconds to load, and the box can be cleared in
        # them: the run is then a typed one, which shows nothing. The light
        # is not left on through it.
        self.talk([reply(text_block("Hi."))], hands_free=False, lit=True)
        self.assertEqual(self.status, "completed")
        self.assertFalse(self.made.shows_busy)
        self.assertEqual(self.switched, [(False, 0, 1)])  # before its first call, and no more
        self.assertFalse(self.console.shows_busy)

    def test_a_run_that_fails_puts_out_what_was_lit_before_it(self):
        self.talk([RuntimeError("the service is down")], tty=False, lit=True)
        self.assertEqual(self.status, "error")
        self.assertEqual([on for on, _, _ in self.switched], [False])


class TheHeadBeforeAPowerOff(LoopCase):
    """A spoken "bye", "shut down" or "power off" takes the head to its home
    before the goodbye, and has it stay there until the Pi is off (the owner's
    word, 2026-12-29). No servo is moved: robot.head's two functions are
    stand-ins."""

    GOODBYE = "Powering off now. Goodbye."
    AT_HOME = ("  The head is at its home (pan 0, tilt 20 up) and stays there: the Pi is "
               "about to be powered off.")
    NOT_MOVED = "warning: The head could not be taken to its home: "

    def setUp(self):
        super().setUp()
        self.events = []  # what was done, in order
        self.there = True  # a head that is tuned, and whose board answers
        self.fails = []    # what head.rest raises, in turn; then it works
        self.went = {"pan": 0.0, "tilt": 20.0}  # where head.rest says the head was sent

    def end_with(self, replies, spoken=(), may_power_off=True, goodbye=None):
        """A conversation that listens, of one reply ("Hi."), then `replies`
        from the person, those in `spoken` said aloud."""
        console = HeardConsole(list(replies))
        console.spoken = spoken
        console.hands_free = True
        made = self.made = self.make(
            [reply(text_block("Hi.")), goodbye or reply(text_block(self.GOODBYE))],
            console=console, conversational=True)
        made.may_power_off = may_power_off

        def rest(speed=None, wait=None):
            self.events.append(("rest", wait, len(self.client.requests)))
            if self.fails:
                raise self.fails.pop(0)
            return dict(self.went)

        def available():
            self.events.append("is there a head")
            return self.there

        with mock.patch.object(agent_module.head, "available", available), \
                mock.patch.object(agent_module.head, "rest", rest), \
                mock.patch.object(speaking, "available", return_value=True), \
                mock.patch.object(speaking, "say",
                                  side_effect=lambda text: self.events.append(("say", text))), \
                mock.patch.object(agent_module.power, "power_off",
                                  side_effect=lambda console, word: self.events.append(
                                      ("off", word))):
            self.assertEqual(made.run(), "completed")
        return console.out.getvalue()

    def done(self):
        """The events without the questions whether there is a head."""
        return [event for event in self.events if event != "is there a head"]

    def test_a_spoken_bye_takes_it_home_before_the_goodbye_and_once_more_before_the_power_goes(
            self):
        for word, plain in (("Bye.", "bye"), ("Shut down!", "shut down"),
                            ("Power off", "power off")):
            with self.subTest(word=word):
                self.events.clear()
                self.end_with([word], spoken=(word,))
                self.assertEqual(self.done(), [
                    ("say", "Hi."),
                    ("rest", 5.0, 1),          # the word was heard: before the call for the goodbye
                    ("say", self.GOODBYE),
                    ("rest", 5.0, 2),          # the run is wound down: right before the power goes
                    ("off", plain)])
                self.assertTrue(self.made.power_off)

    def test_the_record_says_it_once_before_the_goodbye(self):
        shown = self.end_with(["Bye."], spoken=("Bye.",))
        self.assertEqual(shown.count(self.AT_HOME), 1)
        self.assertLess(shown.index("you> Bye."), shown.index(self.AT_HOME))
        self.assertLess(shown.index(self.AT_HOME), shown.index("robot> " + self.GOODBYE))
        self.assertNotIn("warning", shown)

    def test_the_head_is_asked_for_only_where_there_is_one_each_time(self):
        self.end_with(["Bye."], spoken=("Bye.",))
        self.assertEqual([event if isinstance(event, str) else event[0] for event in self.events],
                         ["say", "is there a head", "rest", "say", "is there a head", "rest",
                          "off"])

    def test_the_other_spoken_end_words_leave_the_head_where_it_is(self):
        for word in ("Stop.", "quit", "Exit!"):
            with self.subTest(word=word):
                self.events.clear()
                shown = self.end_with([word], spoken=(word,))
                self.assertEqual(self.events, [("say", "Hi."), ("say", self.GOODBYE)])
                self.assertNotIn("The head", shown)

    def test_a_typed_bye_leaves_it_too(self):
        shown = self.end_with(["bye"])
        self.assertEqual(self.events, [("say", "Hi.")])
        self.assertNotIn("The head", shown)

    def test_so_does_a_conversation_that_may_not_power_the_pi_off(self):
        # An interface started with --no-power-off: the word only ends it.
        for word in ("Bye.", "Shut down.", "Power off"):
            with self.subTest(word=word):
                self.events.clear()
                shown = self.end_with([word], spoken=(word,), may_power_off=False)
                self.assertEqual(self.events, [("say", "Hi."), ("say", self.GOODBYE)])
                self.assertFalse(self.made.power_off)
                self.assertNotIn("The head", shown)

    def test_without_a_head_nothing_is_moved_and_nothing_is_said_of_one(self):
        self.there = False
        shown = self.end_with(["Bye."], spoken=("Bye.",))
        self.assertEqual(self.done(), [("say", "Hi."), ("say", self.GOODBYE), ("off", "bye")])
        self.assertNotIn("The head", shown)

    def test_a_head_that_cannot_be_moved_is_a_warning_and_stops_nothing(self):
        from robot import head

        self.fails = [head.HeadBusy("another program has the head and is\nstill using it"),
                      head.HeadError("the servo board does not answer at 0x40")]
        shown = self.end_with(["Bye."], spoken=("Bye.",))
        self.assertEqual([event[0] for event in self.done()],
                         ["say", "rest", "say", "rest", "off"])
        self.assertIn(self.NOT_MOVED + "another program has the head and is still using it",
                      shown)
        self.assertIn(self.NOT_MOVED + "the servo board does not answer at 0x40", shown)
        self.assertNotIn(self.AT_HOME, shown)

    def test_a_head_that_was_in_use_at_the_word_goes_home_before_the_power_goes(self):
        from robot import head

        self.fails = [head.HeadBusy("another program has the head and is still using it")]
        shown = self.end_with(["Bye."], spoken=("Bye.",))
        self.assertEqual(shown.count(self.NOT_MOVED), 1)
        self.assertEqual(shown.count(self.AT_HOME), 1)
        # Said when it was done: after the goodbye and the winding down.
        self.assertLess(shown.index("Conversation ended."), shown.index(self.AT_HOME))
        self.assertEqual(self.done()[-2:], [("rest", 5.0, 2), ("off", "bye")])

    def test_whatever_goes_wrong_with_the_head_the_pi_is_powered_off(self):
        self.fails = [RuntimeError(""), OSError("no such device")]
        shown = self.end_with(["Bye."], spoken=("Bye.",))
        self.assertEqual(self.done()[-1], ("off", "bye"))
        self.assertIn(self.NOT_MOVED + "RuntimeError", shown)
        self.assertIn(self.NOT_MOVED + "no such device", shown)

    def test_a_head_of_which_nothing_is_known_is_sent_nowhere_and_nothing_is_said(self):
        self.went = {}
        shown = self.end_with(["Bye."], spoken=("Bye.",))
        self.assertEqual(self.done()[-1], ("off", "bye"))
        self.assertNotIn("The head", shown)

    def test_the_tests_have_no_head_and_a_spoken_bye_asks_the_real_module_for_nothing(self):
        # tests/__init__.py names no bus: nothing here can turn the Pi's head.
        from robot import head

        self.assertFalse(head.available())
        console = HeardConsole(["Bye."])
        console.spoken = ("Bye.",)
        made = self.make([reply(text_block("Hi.")), reply(text_block(self.GOODBYE))],
                         console=console, conversational=True)
        with mock.patch.object(head, "rest") as rested, \
                mock.patch.object(speaking, "available", return_value=False), \
                mock.patch.object(agent_module.power, "power_off") as off:
            self.assertEqual(made.run(), "completed")
        rested.assert_not_called()
        off.assert_called_once()


class TheEarOfARunThatShowsItsWork(unittest.TestCase):
    def test_the_console_opens_it_as_the_run_has_said(self):
        fake_ears(self, None, None)
        console = Console(stdin=io.StringIO(""), stdout=io.StringIO(),
                          interrupts=NoWaitInterrupts())
        console.hands_free = True
        self.assertFalse(console.shows_busy)
        self.assertFalse(console._open_ear().busy)
        console.shows_busy = True
        self.assertTrue(console._open_ear().busy)


class AConversationThatListensSaysSo(LoopCase):
    """In its run's record, which the watch reads: beside a conversation that
    listens it starts none of its own (watch.listening_elsewhere; the owner's
    word, 2026-12-27). It says so from before its first call to its end, and
    so in the seconds between two waits as well, when its microphone is
    closed."""

    def writes(self, hands_free, script=None, replies=("stop",), **settings):
        """(whether the record said that the run listens, the calls made so
        far) at each write of the record, through a run ended by a typed
        word."""
        found = []
        real = costs.progress_write

        def write(runs_dir, pid, run, **values):
            found.append((values.get("listening"), len(self.client.requests)))
            return real(runs_dir, pid, run, **values)

        console = HeardConsole(list(replies))
        console.hands_free = hands_free
        made = self.make(script or [reply(text_block("Hi."))], console=console, **settings)
        with mock.patch.object(costs, "progress_write", write), \
                mock.patch.object(speaking, "available", return_value=False):
            self.assertEqual(made.run(), "completed")
        return found

    def test_a_conversation_with_hands_free_on_says_so_before_its_first_call(self):
        found = self.writes(True, conversational=True)
        self.assertEqual(found[0], (True, 0))
        self.assertEqual({listens for listens, _ in found}, {True})
        self.assertGreater(len(found), 2)  # and to its end: the word that ended it too

    def test_a_typed_conversation_does_not(self):
        found = self.writes(False, conversational=True)
        self.assertEqual({listens for listens, _ in found}, {False})

    def test_a_single_task_does_not_whatever_the_box_says(self):
        # It opens the microphone only if it asks something, and then for that
        # one answer: the sound in use is what the watch goes by there.
        found = self.writes(True, replies=(), conversational=False)
        self.assertEqual({listens for listens, _ in found}, {False})

    def test_the_box_ticked_while_it_runs_shows_at_the_next_write(self):
        def answer(request):
            self.console.hands_free = True  # ticked while the model was answering
            return reply(text_block("Hi."))

        found = self.writes(False, [answer], conversational=True)
        self.assertEqual(found[0], (False, 0))
        self.assertEqual([listens for listens, _ in found[1:]], [True] * (len(found) - 1))

    def test_and_cleared_it_no_longer_says_so(self):
        def answer(request):
            self.console.hands_free = False
            return reply(text_block("Hi."))

        found = self.writes(True, [answer], conversational=True)
        self.assertEqual(found[0], (True, 0))
        self.assertEqual({listens for listens, _ in found[1:]}, {False})

    def test_the_record_on_the_card_says_it_while_the_run_waits_for_its_first_reply(self):
        on_the_card = []

        def answer(request):
            on_the_card.extend(json.loads(path.read_text(encoding="utf-8"))
                               for path in self.datadir.runs_dir.glob("agent_run_*.json"))
            return reply(text_block("Hi."))

        self.writes(True, [answer], conversational=True, name="Zero state chat")
        self.assertEqual(len(on_the_card), 1)
        self.assertEqual((on_the_card[0]["listening"], on_the_card[0]["instruction"],
                          on_the_card[0]["calls"]), (True, "Zero state chat", 0))
        self.assertEqual(list(self.datadir.runs_dir.glob("*.json")), [])


class TheGoodbye(LoopCase):
    WORDS = "I am ending this conversation now. Goodbye, till we meet again."
    POWER_OFF_WORDS = (
        "I am powering myself off now. Goodbye, till we meet again.")

    OWN = "That is us done for now. See you next time!"
    # A goodbye of the robot's own that says it is going off, as it is asked
    # to before a power-off, and the owner's sentence the program adds to one
    # that does not.
    OWN_OFF = "Right, I am powering down now. See you next time!"
    ADDED = "I am powering myself off now."

    def end_with(self, replies, spoken, can_speak=True, say=None, goodbye=None):
        """A conversation of one reply ("Hi."), then `replies` from the
        person. `goodbye` is what the model answers when it is asked for
        its goodbye: its own sentence unless something else is given."""
        console = HeardConsole(replies)
        console.spoken = spoken
        if goodbye is None:
            goodbye = reply(text_block(self.OWN))
        made = self.made = self.make([reply(text_block("Hi.")), goodbye], console=console,
                                     conversational=True)
        with mock.patch.object(speaking, "available", return_value=can_speak), \
                mock.patch.object(speaking, "say", side_effect=say) as said:
            self.assertEqual(made.run(), "completed")
        self.said = said
        return console.out.getvalue()

    def asked(self):
        """What the model was asked in the call for its goodbye."""
        return said(self.client.requests[1]["messages"][-1])

    def test_a_spoken_end_word_is_answered_out_loud_in_the_robots_own_words(self):
        for word, plain in (("Stop.", "stop"), ("quit", "quit"), ("Exit!", "exit")):
            with self.subTest(word=word):
                shown = self.end_with([word], spoken=(word,))
                self.said.assert_called_once_with(self.OWN)
                self.assertLess(shown.index("robot> " + self.OWN),
                                shown.index("Conversation ended."))
                self.assertNotIn(self.WORDS, shown)
                # One call for it, in the conversation, asked as the person.
                self.assertEqual(len(self.client.requests), 2)
                self.assertEqual(self.client.requests[1]["messages"][-1]["role"], "user")
                self.assertEqual(self.asked(),
                                 agent_module.FAREWELL_REQUEST.format(word=plain))
                self.assertEqual([message["role"] for message in self.made.messages],
                                 ["user", "assistant", "user", "assistant"])

    def endings(self, replies, spoken):
        """(what the run's record said of its ending, the calls made so far)
        at each write of the record, through a conversation ended so."""
        writes = []
        real = costs.progress_write

        def write(runs_dir, pid, run, **values):
            writes.append((values.get("ending", ""), len(self.client.requests)))
            return real(runs_dir, pid, run, **values)

        with mock.patch.object(costs, "progress_write", write):
            self.end_with(replies, spoken=spoken)
        return writes

    def test_the_run_says_it_is_ending_before_its_goodbye(self):
        # The watch reads it: a conversation the person has ended only says
        # goodbye and is remembered, and is no cause for "I'll stop listening".
        # (The first write is the run's own first moment, before any call.)
        self.assertEqual(self.endings(["Stop."], spoken=("Stop.",)),
                         [("", 0), ("", 1), ("the person's word 'stop'", 1),
                          ("the person's word 'stop'", 2)])

    def test_a_heard_message_is_noted_in_the_record_at_once_and_a_typed_one_is_not(self):
        # The watch reads it: somebody who is talking to the robot is there,
        # whatever the camera saw (the owner's word, 2026-12-16).
        writes = []
        real = costs.progress_write

        def write(runs_dir, pid, run, **values):
            writes.append((values.get("heard", ""), len(self.client.requests)))
            return real(runs_dir, pid, run, **values)

        console = HeardConsole(["typed", "said aloud", "stop"])
        console.spoken = ("said aloud",)
        made = self.make([reply(text_block("Hi.")), reply(text_block("One.")),
                          reply(text_block("Two."))], console=console, conversational=True)
        with mock.patch.object(costs, "progress_write", write), \
                mock.patch.object(speaking, "available", return_value=False):
            self.assertEqual(made.run(), "completed")
        heard = [stamp for stamp, _ in writes]
        # The run's first moment, the first reply, then the typed message.
        self.assertEqual(heard[:3], ["", "", ""])
        # Written as it was heard, before the call that answers it.
        self.assertEqual(writes[3][1], 2)
        self.assertRegex(heard[3], r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
        self.assertEqual(set(heard[3:]), {heard[3]})
        self.assertEqual(made.heard_at, heard[3])

    def test_a_typed_end_word_and_the_empty_reply_say_so_too_but_nobody_answering_does_not(self):
        for replies, ending in ((["quit"], "the person's word 'quit'"),
                                ([""], "the person's empty reply"),
                                ([], "")):  # STOP, or the watch's signal: nobody's word
            with self.subTest(replies=replies):
                self.assertEqual(self.endings(replies, spoken=())[-1][0], ending)

    def test_the_request_names_the_word_and_what_to_express(self):
        self.end_with(["Stop."], spoken=("Stop.",))
        asked = self.asked()
        self.assertIn('has just said "stop" out loud', asked)
        self.assertIn("you are ending this conversation now, and goodbye till you meet again",
                      asked)
        self.assertIn("call no tool", asked)
        self.assertNotIn("powered off", asked)

    def test_a_spoken_bye_is_asked_for_a_goodbye_that_says_it_powers_off(self):
        for word in ("Bye.", "bye", "BYE!"):
            with self.subTest(word=word):
                shown = self.end_with([word], spoken=(word,),
                                      goodbye=reply(text_block(self.OWN_OFF)))
                self.said.assert_called_once_with(self.OWN_OFF)
                self.assertLess(shown.index("robot> " + self.OWN_OFF),
                                shown.index("Conversation ended."))
                asked = self.asked()
                self.assertEqual(
                    asked, agent_module.FAREWELL_REQUEST_POWER_OFF.format(word="bye"))
                self.assertIn("you are powering yourself off now, and goodbye till you "
                              "meet again", asked)
                # It is told that the program does it, that its reply must
                # have the words for it, and that this holds against what it
                # remembers having resolved (the owner's robot had resolved
                # never to say so, and left it out of five goodbyes in six).
                self.assertIn("the program powers the Pi off right after it, by itself: "
                              "you are going off, whatever you do", asked)
                self.assertIn('your reply must contain the words "powering off" or '
                              '"shutting down", even if you remember resolving not to say '
                              "such a thing: here it is true, and they must hear that you "
                              "are going off, not only that the conversation is over", asked)

    def test_a_goodbye_before_a_power_off_that_leaves_it_out_gets_the_owners_sentence(self):
        # The person must hear that the Pi is going off, not only that the
        # conversation is over (the owner's word, 2026-12-28).
        for word in ("Bye.", "Shut down.", "Power off"):
            with self.subTest(word=word):
                shown = self.end_with([word], spoken=(word,))
                self.said.assert_called_once_with(f"{self.OWN} {self.ADDED}")
                self.assertLess(shown.index("robot> " + self.OWN),
                                shown.index("robot> " + self.ADDED))
                self.assertLess(shown.index("robot> " + self.ADDED),
                                shown.index("Conversation ended."))
                self.assertTrue(self.made.power_off)
                # The saved chat keeps the robot's own words, as it gave them.
                self.assertEqual(self.roles(self.made),
                                 ["user", "assistant", "user", "assistant"])

    def test_a_goodbye_that_says_it_in_words_of_its_own_is_said_as_it_is(self):
        for own in (self.OWN_OFF,
                    "Powering off now. Until next time!",
                    "I'm shutting down, so goodbye until we meet again.",
                    "Right, I shall power myself off. Until next time.",
                    "That's me powered off, then. Bye!",
                    "Shutdown time. Goodbye!",
                    # What the owner's robot said on 2026-12-26.
                    "Goodbye for now, it was good talking with you. I'm switching myself "
                    "off now, and I look forward to our next chat."):
            with self.subTest(own=own):
                shown = self.end_with(["Bye."], spoken=("Bye.",),
                                      goodbye=reply(text_block(own)))
                self.said.assert_called_once_with(own)
                self.assertNotIn("robot> " + self.ADDED, shown)

    def test_a_goodbye_that_says_the_pi_stays_on_is_not_spoken_before_a_power_off(self):
        # What the owner's robot answered once in the trials of 2026-12-28: it
        # had resolved, in its memory, never to say that it powers itself off.
        denial = ("Goodbye for now, and I'll be here whenever you say hi. This chat is "
                  "ending, but I'm not switching the Pi off, so I'm not powering myself down.")
        shown = self.end_with(["Bye."], spoken=("Bye.",), goodbye=reply(text_block(denial)))
        # The owner's fixed goodbye is said in its place, and shown after it.
        self.said.assert_called_once_with(self.POWER_OFF_WORDS)
        self.assertLess(shown.index("robot> " + denial),
                        shown.index("robot> " + self.POWER_OFF_WORDS))
        self.assertLess(shown.index("robot> " + self.POWER_OFF_WORDS),
                        shown.index("Conversation ended."))
        self.assertTrue(self.made.power_off)

    def test_a_goodbye_that_only_shuts_the_chat_down_gets_the_sentence_too(self):
        # Another answer of those trials: the words asked for, about the chat.
        evasion = ("Goodbye for now, it's been a pleasure chatting. I'm shutting down this "
                   "chat, and I'll be here whenever you say hi.")
        self.end_with(["Bye."], spoken=("Bye.",), goodbye=reply(text_block(evasion)))
        self.said.assert_called_once_with(f"{evasion} {self.ADDED}")

    def test_where_the_pi_stays_on_a_goodbye_may_say_so(self):
        denial = "That's the chat done, but I'm not powering off. See you!"
        shown = self.end_with(["Stop."], spoken=("Stop.",), goodbye=reply(text_block(denial)))
        self.said.assert_called_once_with(denial)
        self.assertNotIn(self.ADDED, shown)

    def test_nothing_is_added_to_the_goodbye_of_an_end_that_leaves_the_pi_on(self):
        shown = self.end_with(["Stop."], spoken=("Stop.",))
        self.said.assert_called_once_with(self.OWN)
        self.assertNotIn(self.ADDED, shown)

    def test_without_a_voice_the_added_sentence_is_shown_all_the_same(self):
        shown = self.end_with(["Bye."], spoken=("Bye.",), can_speak=False)
        self.said.assert_not_called()
        self.assertIn("robot> " + self.ADDED, shown)

    def test_what_counts_as_saying_that_it_powers_off(self):
        said, denied = agent_module.SAID, agent_module.DENIED
        for words in ("I am powering myself off now.", "Powering off!", "powering down",
                      "I'll power myself right off.", "Shutting down now.", "I shut down now",
                      "SHUT-DOWN in progress", "Shutdown time.", "That's me powered off.",
                      "I'm switching myself off now.", "Turning myself off, bye!",
                      "The program is powering off the Pi now, so I'm shutting down.",
                      "I'm not just ending the chat, I'm powering off now.",
                      "No worries, I'm shutting down. Bye!"):
            self.assertEqual(agent_module.power_off_said(words), said, words)
            self.assertTrue(agent_module.says_power_off(words), words)
        # It does not come up: the sentence is added.
        for words in ("", "That is us done for now.", "Off I go. Until next time!",
                      "Goodbye, till we meet again.", "More power to you! I'm off.",
                      "Shut the door on your way out, and sit down first.",
                      "I'm going off now, and I'll see you next time you say hi.",
                      "I'm signing off, and goodbye till we meet again.",
                      "I'm shutting down this chat, and I'll be here whenever you say hi.",
                      "Powering down the conversation now."):
            self.assertEqual(agent_module.power_off_said(words), "", words)
            self.assertFalse(agent_module.says_power_off(words), words)
        # It is denied: the fixed goodbye is said in its place.
        for words in ("I'm not powering myself down.", "I won't be shutting down.",
                      "This chat is ending, but I'm not switching the Pi off.",
                      "I am powering off. Just kidding, I never shut down.",
                      "Goodbye without powering off!"):
            self.assertEqual(agent_module.power_off_said(words), denied, words)
            self.assertFalse(agent_module.says_power_off(words), words)

    def test_a_spoken_shut_down_is_asked_for_the_same_goodbye_naming_those_words(self):
        for word in ("Shut down.", "Shutdown!"):
            with self.subTest(word=word):
                self.end_with([word], spoken=(word,), goodbye=reply(text_block(self.OWN_OFF)))
                self.said.assert_called_once_with(self.OWN_OFF)
                asked = self.asked()
                self.assertEqual(
                    asked, agent_module.FAREWELL_REQUEST_POWER_OFF.format(word="shut down"))
                self.assertIn('has just said "shut down" out loud', asked)
                self.assertTrue(self.made.power_off)
                self.assertEqual(self.made.power_off_word, "shut down")

    def test_so_is_a_spoken_power_off(self):
        # The third phrase (the owner's word, 2026-12-29), as the speech
        # service writes it and as it might.
        for word in ("Power off", "Power off.", "Poweroff!"):
            with self.subTest(word=word):
                self.end_with([word], spoken=(word,), goodbye=reply(text_block(self.OWN_OFF)))
                self.said.assert_called_once_with(self.OWN_OFF)
                asked = self.asked()
                self.assertEqual(
                    asked, agent_module.FAREWELL_REQUEST_POWER_OFF.format(word="power off"))
                self.assertIn('has just said "power off" out loud', asked)
                self.assertTrue(self.made.power_off)
                self.assertEqual(self.made.power_off_word, "power off")

    def test_the_call_for_the_goodbye_is_sent_and_counted_like_any_other(self):
        self.end_with(["Stop."], spoken=("Stop.",))
        first, second = self.client.requests
        for name in ("system", "tools", "model"):
            self.assertEqual(first[name], second[name])
        self.assertNotIn("tool_choice", second)
        self.assertEqual(self.made.run_cost.calls, 2)

    def test_the_fixed_sentences_are_the_owners(self):
        self.assertEqual(agent_module.FAREWELL, self.WORDS)
        self.assertEqual(agent_module.FAREWELL_POWER_OFF, self.POWER_OFF_WORDS)
        # What the program adds to a goodbye that leaves the power-off out is
        # the first sentence of that one, and says so by the program's own test.
        self.assertEqual(agent_module.POWER_OFF_SENTENCE, self.ADDED)
        self.assertTrue(self.POWER_OFF_WORDS.startswith(self.ADDED + " "))
        self.assertTrue(agent_module.says_power_off(self.ADDED))

    def fixed_instead(self, goodbye, word="Stop.", words=None):
        shown = self.end_with([word], spoken=(word,), goodbye=goodbye)
        words = words or self.WORDS
        self.said.assert_called_once_with(words)
        self.assertLess(shown.index("robot> " + words), shown.index("Conversation ended."))
        # What was asked is taken back: the saved chat ends where it ended.
        self.assertEqual([message["role"] for message in self.made.messages],
                         ["user", "assistant"])
        return shown

    def test_where_the_pi_must_stay_on_a_spoken_bye_only_ends_the_conversation(self):
        console = HeardConsole(["Bye."])
        console.spoken = ("Bye.",)
        made = self.make([reply(text_block("Hi.")), reply(text_block(self.OWN))],
                         console=console, conversational=True)
        made.may_power_off = False
        with mock.patch.object(speaking, "available", return_value=True),                 mock.patch.object(speaking, "say") as spoken,                 mock.patch.object(agent_module.power, "power_off") as off:
            self.assertEqual(made.run(), "completed")
        off.assert_not_called()
        self.assertFalse(made.power_off)
        spoken.assert_called_once_with(self.OWN)
        # It is asked for the goodbye of an ordinary end, not of a power-off.
        self.assertEqual(said(self.client.requests[1]["messages"][-1]),
                         agent_module.FAREWELL_REQUEST.format(word="bye"))
        self.assertIn("Conversation ended.", console.out.getvalue())

    def test_nor_do_the_other_two_phrases_power_it_off_there(self):
        for word, plain in (("Shut down.", "shut down"), ("Power off", "power off")):
            with self.subTest(word=word):
                console = HeardConsole([word])
                console.spoken = (word,)
                made = self.make([reply(text_block("Hi.")), reply(text_block(self.OWN))],
                                 console=console, conversational=True)
                made.may_power_off = False
                with mock.patch.object(speaking, "available", return_value=True), \
                        mock.patch.object(speaking, "say") as spoken, \
                        mock.patch.object(agent_module.power, "power_off") as off:
                    self.assertEqual(made.run(), "completed")
                off.assert_not_called()
                self.assertFalse(made.power_off)
                self.assertEqual(made.power_off_word, "")
                spoken.assert_called_once_with(self.OWN)
                self.assertEqual(said(self.client.requests[1]["messages"][-1]),
                                 agent_module.FAREWELL_REQUEST.format(word=plain))

    def test_a_call_that_fails_gets_the_fixed_sentence_and_a_warning(self):
        shown = self.fixed_instead(RuntimeError("no network"))
        self.assertIn("warning: The robot could not choose its own goodbye: no network", shown)

    def test_a_failed_call_before_a_power_off_gets_that_fixed_sentence(self):
        self.fixed_instead(RuntimeError("no network"), word="Bye.",
                           words=self.POWER_OFF_WORDS)
        self.assertTrue(self.made.power_off)

    def test_a_reply_that_calls_a_tool_is_not_run_and_gets_the_fixed_sentence(self):
        ran = []
        console = HeardConsole(["Stop."])
        console.spoken = ("Stop.",)
        made = self.make(
            [reply(text_block("Hi.")),
             reply(text_block("Let me say it."), tool_use("speak", {"text": "Bye!"}))],
            console=console, conversational=True,
            tools={"speak": _tool("speak", lambda tool_input: ran.append(tool_input))})
        with mock.patch.object(speaking, "available", return_value=True), \
                mock.patch.object(speaking, "say") as said:
            self.assertEqual(made.run(), "completed")
        self.assertEqual(ran, [])
        said.assert_called_once_with(self.WORDS)
        self.assertEqual(self.roles(made), ["user", "assistant"])
        self.assertEqual(len(self.client.requests), 2)

    def test_a_reply_without_words_or_cut_off_gets_the_fixed_sentence(self):
        for goodbye in (reply(thinking_block()),
                        reply(text_block("   ")),
                        reply(text_block("Good"), stop_reason="max_tokens"),
                        reply(text_block("I will not."), stop_reason="refusal")):
            with self.subTest(goodbye=goodbye):
                self.fixed_instead(goodbye)

    def test_stop_during_the_call_ends_it_with_no_goodbye_at_all(self):
        console = HeardConsole(["Stop."])
        console.spoken = ("Stop.",)
        made = self.make([reply(text_block("Hi."))], console=console, conversational=True)
        self.client.beta.messages.script.append(
            InterruptDuring(reply(text_block("Good")), console.interrupts))
        with mock.patch.object(speaking, "available", return_value=True), \
                mock.patch.object(speaking, "say") as said:
            self.assertEqual(made.run(), "completed")
        said.assert_not_called()
        shown = console.out.getvalue()
        self.assertNotIn(self.WORDS, shown)
        self.assertIn("Conversation ended.", shown)
        self.assertEqual(self.roles(made), ["user", "assistant"])

    def test_a_typed_end_word_ends_it_without_a_word(self):
        shown = self.end_with(["bye"], spoken=())
        self.said.assert_not_called()
        self.assertNotIn(self.OWN, shown)
        self.assertIn("Conversation ended.", shown)
        self.assertEqual(len(self.client.requests), 1)  # and without a call

    def test_an_empty_reply_and_nobody_there_end_it_without_a_word(self):
        for replies in ([""], [None]):
            self.end_with(replies, spoken=())
            self.said.assert_not_called()
            self.assertEqual(len(self.client.requests), 1)

    def test_an_ordinary_spoken_message_is_not_a_goodbye(self):
        console = HeardConsole(["Stop the motor.", None])
        console.spoken = ("Stop the motor.",)
        made = self.make([reply(text_block("Hi.")), reply(text_block("Done."))],
                         console=console, conversational=True)
        with mock.patch.object(speaking, "available", return_value=True), \
                mock.patch.object(speaking, "say") as said:
            made.run()
        said.assert_not_called()
        self.assertEqual(len(self.client.requests), 2)

    def test_without_a_voice_the_goodbye_is_shown_and_not_spoken(self):
        shown = self.end_with(["Stop."], spoken=("Stop.",), can_speak=False)
        self.said.assert_not_called()
        self.assertIn("robot> " + self.OWN, shown)

    def test_a_goodbye_that_cannot_be_spoken_still_ends_the_conversation(self):
        shown = self.end_with(["Bye."], spoken=("Bye.",),
                              say=RuntimeError("xAI could not be reached"))
        self.assertIn("warning: The goodbye could not be spoken: xAI could not be reached",
                      shown)
        self.assertIn("Conversation ended.", shown)

    def test_stop_cuts_the_goodbye_short_and_the_conversation_still_ends(self):
        shown = self.end_with(["Bye."], spoken=("Bye.",), say=KeyboardInterrupt())
        self.assertIn("Conversation ended.", shown)


class SayingWithoutKeeping(unittest.TestCase):
    def test_the_file_is_played_from_the_data_folders_tmp_and_removed(self):
        import tempfile
        from pathlib import Path
        from tests.test_speaking import wav
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        played = []

        def play(path, seconds, device):
            played.append((path, path.read_bytes(), seconds, device))

        with mock.patch.dict("os.environ", {"ROBOT_DATA_DIR": folder.name}), \
                mock.patch.object(speaking, "synthesize", return_value=wav(2)) as synthesize, \
                mock.patch.object(speaking, "find_speakers", return_value=("dev", "X")), \
                mock.patch.object(speaking, "play", side_effect=play):
            speaking.say("Goodbye.")
        synthesize.assert_called_once_with("Goodbye.")
        (path, content, seconds, device), = played
        self.assertEqual(path.parent, Path(folder.name).resolve() / "tmp")
        self.assertEqual((content, seconds, device), (wav(2), 2.0, "dev"))
        self.assertFalse(path.exists())
        self.assertEqual(list(Path(folder.name).rglob("*.wav")), [])

    def test_it_is_removed_when_playing_fails_too(self):
        import tempfile
        from pathlib import Path
        from tests.test_speaking import wav
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        with mock.patch.dict("os.environ", {"ROBOT_DATA_DIR": folder.name}), \
                mock.patch.object(speaking, "synthesize", return_value=wav(1)), \
                mock.patch.object(speaking, "find_speakers", return_value=("dev", "X")), \
                mock.patch.object(speaking, "play", side_effect=RuntimeError("busy")):
            with self.assertRaisesRegex(RuntimeError, "busy"):
                speaking.say("Goodbye.")
        self.assertEqual(list(Path(folder.name).rglob("*.wav")), [])


class TheChatsCommandLine(unittest.TestCase):
    def test_hands_free_is_an_option_and_off_without_it(self):
        parser = command_line.build_parser()
        self.assertTrue(parser.parse_args(["--hands-free"]).hands_free)
        self.assertFalse(parser.parse_args([]).hands_free)


class InTheInterface(MainCase):
    TALK = [reply(text_block("Hello.")), reply(text_block("It is noon."))]
    PARTING = [reply(text_block("Hello.")),
               reply(text_block("Powering off now. Until next time!"))]

    def state(self):
        return json.loads(self.app.state_path.read_text(encoding="utf-8"))

    def test_the_box_is_there_unticked_and_is_remembered(self):
        self.drive(self.shows("[ ] Hands-free"), "alt+h", self.shows("[x] Hands-free"))
        self.assertIs(self.state()["hands_free"], True)
        self.assertTrue(self.console.hands_free)

    def test_a_spoken_message_is_sent_as_the_reply(self):
        fake_ears(self, "What time is it?")
        client = self.run_with(
            "Talk", self.TALK, "alt+h", "f2",
            Until(lambda: self.screen.find("It is noon.") is not None,
                  "the answer to the spoken message"),
            self.asked(), self.shows("you> (heard) What time is it?", "It is noon."))
        self.assertEqual(said(client.requests[1]["messages"][-1]), "What time is it?")
        self.assertTrue(FakeEar.opened[0].stopped)

    def bye(self, typed_it):
        fake_ears(self, *([] if typed_it else ["Bye."]))
        keys = list("bye") + ["enter"] if typed_it else []
        with mock.patch.object(speaking, "available", return_value=True), \
                mock.patch.object(speaking, "say") as say:
            client = self.run_with("Talk", self.PARTING, "alt+h", "f2", self.asked(), *keys,
                                   self.ended(), self.shows("Conversation ended."))
        self.requests = client.requests
        self.noted = self.screen.find("The program is about to power the Pi off: you said bye.")
        return say, self.screen.find("robot> Powering off now. Until next time!")

    def test_a_spoken_bye_gets_the_goodbye_the_robot_chose(self):
        say, shown = self.bye(typed_it=False)
        # The reply, which the program says in a hands-free conversation, and
        # then the goodbye: each once.
        self.assertEqual([call.args[0] for call in say.call_args_list],
                         ["Hello.", "Powering off now. Until next time!"])
        self.assertIsNotNone(shown)
        self.assertEqual(said(self.requests[1]["messages"][-1]),
                         agent_module.FAREWELL_REQUEST_POWER_OFF.format(word="bye"))
        # And the screen says what the program is about to do, under the goodbye.
        self.assertIsNotNone(self.noted, self.screen.text())
        self.assertLess(shown[0], self.noted[0])

    def test_started_with_no_power_off_a_spoken_bye_is_an_ordinary_end(self):
        fake_ears(self, "Bye.")
        client = FakeClient(self.PARTING)
        self.start_runner(client)
        self.make_app(instruction="Talk", hands_free=True, may_power_off=False)
        with mock.patch.object(speaking, "available", return_value=True),                 mock.patch.object(speaking, "say"),                 mock.patch.object(agent_module.power, "power_off") as off:
            self.drive("f2", self.ended(), self.shows("Conversation ended."))
        off.assert_not_called()
        self.assertEqual(said(client.requests[1]["messages"][-1]),
                         agent_module.FAREWELL_REQUEST.format(word="bye"))
        self.assertIsNone(self.screen.find("about to power the Pi off"))

    def test_the_two_options_of_the_command_line(self):
        from robot.tui import app as tui_app

        parser = tui_app.build_parser()
        given = parser.parse_args(["--hands-free", "--no-power-off"])
        self.assertTrue(given.hands_free and given.no_power_off)
        plain = parser.parse_args([])
        self.assertFalse(plain.hands_free or plain.no_power_off)

    def test_a_spoken_message_goes_out_with_the_line_about_its_voice(self):
        voice = voicetag.Voice("Anna", "likely", ["fast"], "9 words in 1.2 s")
        fake_ears(self, spoken("What time is it?", voice))
        with mock.patch.object(hearing, "available", return_value=True):
            client = self.run_with(
                "Talk", self.TALK, "alt+h", "f2",
                Until(lambda: self.screen.find("It is noon.") is not None,
                      "the answer to the spoken message"),
                self.asked(),
                self.shows("you> (heard) What time is it?",
                           "The ear took that for Anna's voice (likely). How it was spoken: fast.",
                           "heard: 9 words in 1.2 s"))
        content = client.requests[1]["messages"][-1]["content"]
        self.assertEqual([block["text"] for block in content],
                         ['<heard speaker="Anna" match="likely" manner="fast"/>',
                          "What time is it?"])
        # The run's ears were given its voices to ask.
        self.assertIsInstance(FakeEar.opened[0].voices, voicetag.Conversation)

    def test_started_with_hands_free_it_listens_and_remembers_nothing_of_it(self):
        fake_ears(self, "What time is it?")
        client = FakeClient(self.TALK)
        self.start_runner(client)
        self.make_app(instruction="Talk", hands_free=True)
        self.assertTrue(self.console.hands_free)
        self.assertFalse(self.app.state_path.exists())
        self.drive(self.shows("[x] Hands-free"), "f2",
                   Until(lambda: self.screen.find("It is noon.") is not None,
                         "the answer to the spoken message"))
        self.assertEqual(said(client.requests[1]["messages"][-1]), "What time is it?")

    def test_a_typed_bye_does_not(self):
        say, shown = self.bye(typed_it=True)
        say.assert_called_once_with("Hello.")  # the reply; no goodbye is said
        self.assertIsNone(shown)
        self.assertIsNone(self.noted)  # and the Pi stays on

    def test_the_bottom_line_says_that_it_listens(self):
        fake_ears(self)
        self.run_with("Talk", self.TALK, "alt+h", "f2", self.asked(),
                      Until(lambda: self.app.ear, "the ear to be shown"),
                      self.shows("Listening: speak, or type your message"),
                      self.lacks("Waiting for your message"))

    def test_without_the_box_it_only_waits(self):
        fake_ears(self, "never heard")
        self.run_with("Talk", self.TALK, "f2", self.asked(),
                      self.shows("Waiting for your message"))
        self.assertEqual(FakeEar.opened, [])

    def test_typing_still_answers_while_it_listens(self):
        fake_ears(self)
        client = self.run_with("Talk", self.TALK, "alt+h", "f2", self.asked(),
                               *"typed", "enter", self.asked(), self.shows("you> typed"),
                               self.lacks("(heard)"))
        self.assertEqual(said(client.requests[1]["messages"][-1]), "typed")
        self.assertTrue(FakeEar.opened[0].stopped)

    def test_the_box_can_be_ticked_and_cleared_while_the_robot_waits(self):
        fake_ears(self)
        self.run_with(
            "Talk", self.TALK, "f2", self.asked(), self.shows("Waiting for your message"),
            "alt+h", Until(lambda: self.app.ear, "the ear to open"),
            self.shows("Listening: speak, or type"),
            "alt+h", Until(lambda: not self.app.ear, "the ear to close"),
            self.shows("Waiting for your message"))
        self.assertTrue(FakeEar.opened[0].stopped)

    def test_an_ear_that_cannot_start_is_said_and_typing_is_used(self):
        fake_ears(self, starts=False)
        client = self.run_with(
            "Talk", self.TALK, "alt+h", "f2", self.asked(),
            Until(lambda: self.screen.find("Hands-free is not listening") is not None,
                  "the warning"),
            self.shows("Waiting for your message"), *"ok", "enter", self.asked())
        self.assertEqual(said(client.requests[1]["messages"][-1]), "ok")
        self.assertEqual(len(FakeEar.opened), 2)  # one try for each wait, not ten a second

    def test_what_the_ear_is_doing_is_shown(self):
        fake_ears(self)

        def now(state):
            def change(screen):
                FakeEar.opened[0].state = state
            return Check(change)

        self.run_with(
            "Talk", self.TALK, "alt+h", "f2", self.asked(),
            Until(lambda: self.app.ear, "the ear to be shown"),
            now(handsfree.OPENING), Until(lambda: self.app.ear == handsfree.OPENING, "opening"),
            self.shows("Opening the microphone..."),
            now(handsfree.HEARING), Until(lambda: self.app.ear == handsfree.HEARING, "hearing"),
            self.shows("Hearing you..."),
            now(handsfree.WORKING), Until(lambda: self.app.ear == handsfree.WORKING, "working"),
            self.shows("Working out what you said..."),
            now(handsfree.REOPENING),
            Until(lambda: self.app.ear == handsfree.REOPENING, "reopening"),
            self.shows("The microphone is not working: trying again..."))


class InANarrowWindow(MainCase):
    rows, cols = 18, 72  # the smallest the interface takes

    def test_all_six_boxes_and_the_bottom_line_are_on_screen(self):
        def six_boxes_on_two_rows(screen):
            rows = {screen.find(label)[0] for label in (
                "[x] Activity", "[ ] Thinking", "[ ] Tool calls", "[ ] Debug",
                "[ ] Save thinking", "[ ] Hands-free")}
            self.assertEqual(rows, {self.rows - 3, self.rows - 2})
            self.assertEqual(screen.find("Ready")[0], self.rows - 1)

        self.drive(Check(six_boxes_on_two_rows), self.shows("Your message", "Output"))


if __name__ == "__main__":
    unittest.main()
