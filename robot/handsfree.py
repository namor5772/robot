"""Hands-free: while the robot waits for a message, listen for one.

The microphone runs for as long as the wait lasts. A `Segmenter` watches how
loud each tenth of a second is and cuts out what was said: from just before
the sound rose above the room's own level to the pause that follows. An `Ear`
feeds it from `arecord` on a thread of its own, has each cut-out piece turned
into text (see robot.hearing), and holds the words for whoever is waiting.
Pieces in which the service finds no speech are dropped, so a noise is not a
message and silence never is.

The ear also switches the listening light (robot.light). It comes on only
once the microphone has settled and the room's level is known, which is a
good second after the wait begins: what is said before then is not heard,
and the light must not invite it. It is off while what was said is turned
into words, and whenever there is no recorder.

In a conversation that shows its work with the busy light (robot.agent), the
ear lights that one for as long as what was said is being turned into words:
the listening light goes out and the busy light comes on in the same moment.

In a conversation that is told of the voices it hears (robot.voicetag), the
ear also has each message's voice judged: whose it is, and how it was spoken.
That is worked out beside the request for the words, from the same sound, and
handed over with them.
"""

import array
import collections
import math
import queue
import subprocess
import threading

from robot import hearing, light, turns

RATE = hearing.RATE
CHUNK_BYTES = RATE * 2 // 10  # a tenth of a second of 16-bit sound

# A microphone that has been resting starts with a thump and takes most of a
# second to settle (measured on the Pi: 7,100, 2,500, then 600 to 1,300 for
# seven tenths, in a room whose own level was 300). That much is not looked at.
LEAD_IN_CHUNKS = 10
PRE_ROLL_CHUNKS = 5   # kept from before the sound rose: the start of a word is soft
START_WINDOW = 4      # speech has started when 3 of the last 4 tenths were loud
START_LOUD = 3
END_QUIET_CHUNKS = 15  # and has ended after a second and a half of quiet
TAIL_CHUNKS = 3        # of which this much is kept
MAX_CHUNKS = 600       # a minute: longer than that is cut and sent as it is
MIN_LOUD_CHUNKS = 3    # less than this in all was a click, not a word

MIN_FLOOR = 40.0  # a room is never taken to be quieter than this

LISTENING, HEARING, WORKING = "listening", "hearing", "working"
OPENING = "opening"      # the microphone is open and settling: nothing is heard yet
REOPENING = "reopening"  # waiting to start the recorder again
# The microphone is closed while the webcam, whose microphone it is, takes a
# photo, or while the watch turns the head it sits on (robot.turns): nothing
# is heard, and the light is out.
CAMERA = "camera"
_NOT_AFTER_PHOTO = "it could not be opened again after the camera's photo"
LIT = (LISTENING, HEARING)  # the states in which the listening light is on

# A recorder that ends by itself, or a microphone that cannot be opened when
# listening begins, is tried again after REOPEN_AFTER seconds, up to
# REOPEN_TRIES times in a row; a recorder that gives sound starts the count
# anew. Only when every try has failed has listening ended (`problem`).
# Since 2026-12-10, at the owner's word: the microphone is the webcam's, and
# with the watch's photo several times a minute a recorder is more often
# started while the camera is busy. Without this, a conversation that nobody types to
# heard nothing more for the rest of the wait.
REOPEN_AFTER = 3.0
REOPEN_TRIES = 5


def _end(process) -> None:
    """Kill a recorder, wait for it, and close its pipes. Harmless on one that
    has ended already."""
    if process is None:
        return
    try:
        process.kill()
    except OSError:
        pass
    try:
        process.wait(timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        pass
    for stream in (process.stdout, process.stderr):
        try:
            stream.close()
        except OSError:
            pass


def level(chunk: bytes) -> float:
    """How loud a piece of 16-bit sound is: the RMS of its samples around
    their own average, so that a microphone's steady offset counts as nothing."""
    samples = array.array("h")
    samples.frombytes(chunk[:len(chunk) - len(chunk) % 2])
    if not samples:
        return 0.0
    mean = sum(samples) / len(samples)
    return math.sqrt(max(0.0, sum(s * s for s in samples) / len(samples) - mean * mean))


class Segmenter:
    """Cuts what was said out of a stream of sound, a tenth of a second at a time.

    `feed` takes each chunk and returns the sound of an utterance when one has
    just ended, else None. The room's own level (`floor`) is followed all the
    time, so the same code serves a quiet room and a noisy one.
    """

    def __init__(self):
        self.floor = None
        self.hearing = False
        self._seen = 0
        self._recent = collections.deque(maxlen=START_WINDOW)
        # The pre-roll, and the loud tenths that came before speech was sure.
        self._before = collections.deque(maxlen=PRE_ROLL_CHUNKS + START_LOUD - 1)
        self._kept = []
        self._levels = []
        self._loud = 0
        self._quiet_run = 0
        self.last_levels = []  # of the utterance returned last

    @property
    def ready(self) -> bool:
        """The lead-in is over and the room's level is known: from now on
        speech is heard."""
        return self.floor is not None

    def _start_level(self):
        return max(self.floor * 2.5, self.floor + 300.0)

    def _end_level(self):
        return max(self.floor * 1.6, self.floor + 150.0)

    def feed(self, chunk: bytes):
        self._seen += 1
        if self._seen <= LEAD_IN_CHUNKS:
            return None
        loud = level(chunk)
        if self.floor is None:
            # The first tenth is taken for the room. Should somebody be talking
            # already, the level comes down within a second of their stopping.
            self.floor = max(MIN_FLOOR, loud)
        if not self.hearing:
            return self._while_quiet(chunk, loud)
        return self._while_hearing(chunk, loud)

    def _while_quiet(self, chunk, loud):
        if loud < self.floor:  # the room is quieter than was thought: follow fast
            self.floor = max(MIN_FLOOR, 0.7 * self.floor + 0.3 * loud)
        elif loud < self._start_level():  # a little louder: follow slowly
            self.floor = 0.98 * self.floor + 0.02 * loud
        self._recent.append(loud >= self._start_level())
        if sum(self._recent) >= START_LOUD:
            self.hearing = True
            self._kept = list(self._before) + [chunk]
            self._levels = [loud]
            self._loud = sum(self._recent)
            self._quiet_run = 0
            self._recent.clear()
            self._before.clear()
        else:
            self._before.append(chunk)
        return None

    def _while_hearing(self, chunk, loud):
        self._kept.append(chunk)
        self._levels.append(loud)
        if loud >= self._end_level():
            self._quiet_run = 0
            if loud >= self._start_level():
                self._loud += 1
        else:
            self._quiet_run += 1
        if self._quiet_run < END_QUIET_CHUNKS and len(self._kept) < MAX_CHUNKS:
            return None
        kept, loud_chunks = self._kept, self._loud
        drop = max(0, self._quiet_run - TAIL_CHUNKS)
        if drop:
            kept = kept[:-drop]
        self.last_levels = self._levels
        self.hearing = False
        self._kept, self._quiet_run = [], 0
        if loud_chunks < MIN_LOUD_CHUNKS:
            return None
        return b"".join(kept)

    def not_speech(self):
        """The utterance returned last held no words: it was the room. Take the
        room to be that loud, so that the same noise does not start another."""
        if self.last_levels:
            typical = sorted(self.last_levels)[len(self.last_levels) // 2]
            self.floor = max(self.floor, typical / 2.0)


class Said(str):
    """The words of a spoken message, as take() gives them: a string like any
    other. `voice` is what the ear made of the voice that said them (a
    voicetag.Voice), None where nothing was made of it."""

    voice = None


class Ear:
    """Listens on a thread while the robot waits, and holds what was said.

    start() opens the microphone, take() gives the words of an utterance once
    there are some (else None), stop() closes the microphone. `state` says
    what the ear is doing, and `problem` why it is not listening. A recorder
    that ends by itself, or a microphone that cannot be opened when listening
    begins, is tried again (see REOPEN_AFTER); `note` then says so, once.
    `busy` is for the ear of a run that shows its work with the busy light:
    such an ear lights it while it turns what was said into words. `voices`
    is for the ear of a run that is told whose voice a message was and how it
    was spoken (a voicetag.Conversation): the words then come with that.
    """

    def __init__(self, transcribe=hearing.transcribe, busy=False, voices=None):
        self._transcribe = transcribe
        self._voices = voices
        self._heard = queue.Queue()
        self._process = None
        self._lock = threading.Lock()  # the recorder is swapped while stop() may run
        self._thread = None
        self._stopping = threading.Event()
        # The listening light: None until this ear's microphone has given sound
        # (until then the light is not this ear's to touch), then whether it is on.
        self._lit = None
        self._light_lock = threading.Lock()  # stop() puts it out while the thread runs
        # Words have been handed over: whoever waits takes them and stops the
        # ear a moment later, and what is said meanwhile is dropped. The light
        # stays out from then on, or it blinks between the two.
        self._handed = False
        # The busy light, where the run shows one: it is out when a wait
        # begins (the run puts it out), and this is whether the ear has lit it.
        self._shows_busy = bool(busy)
        self._busy_lit = False
        self.state = OPENING
        self.problem = ""   # why listening ended, when it ended by itself
        self.trouble = ""   # the last thing that went wrong without ending it
        self.note = ""      # something that went wrong and was put right
        self._not_opened = ""  # why start() could not open the microphone
        self._camera_first = False  # start() found the camera wanted, and opened nothing

    def start(self) -> bool:
        """Open the microphone. False, with `problem` set, only when hearing
        cannot work here at all: no recorder program, or no key. A microphone
        that cannot be opened yet (none found: a USB device coming back after
        a reset) is tried again on the ear's thread, as a recorder that ends
        by itself is."""
        if not hearing.available():
            self.problem = (f"there is no microphone recorder here, or {hearing.KEY_ENV} "
                            "is not set")
            return False
        if self._voices is not None:
            try:
                self._voices.warm()  # the model, before the first message needs it
            except Exception:
                pass
        if turns.camera_wanted():
            # A photo is being taken: the thread opens the microphone after it.
            self._camera_first = True
        else:
            try:
                self._process = self._recorder()
            except (OSError, RuntimeError) as error:
                self._not_opened = " ".join(str(error).split())[:200] or "no reason given"
        self._thread = threading.Thread(target=self._listen, name="ear", daemon=True)
        self._thread.start()
        return True

    @staticmethod
    def _recorder():
        """A recorder running on the microphone. Raises OSError or RuntimeError."""
        device, _ = hearing.find_microphone()
        return subprocess.Popen(
            ["arecord", "-q", "-D", device, "-t", "raw", "-f", "S16_LE", "-c", "1",
             "-r", str(RATE)],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def take(self):
        """The words of an utterance that has been heard, or None."""
        try:
            return self._heard.get_nowait()
        except queue.Empty:
            return None

    def stop(self) -> None:
        """Close the microphone. What is being worked out is dropped. The light
        goes out first, while the microphone is still this ear's."""
        self._stopping.set()
        self._light(False)
        self._busy(False)
        with self._lock:
            process = self._process
        if process is not None:
            try:
                process.kill()  # ends the thread's wait for sound
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2)
        with self._lock:  # the one the thread had started, if it swapped it meanwhile
            process = self._process
        _end(process)

    def _set_state(self, state):
        self.state = state
        self._light(state in LIT)
        self._busy(state == WORKING)

    def _light(self, on, first=False):
        """Switch the listening light to `on`, when this ear has the microphone
        (`first`: it has just been shown to have it, and the light is put out to
        begin with, in case a program that died left it on). Never on once the
        ear is being stopped or has handed words over. A light that cannot be
        switched is said once."""
        with self._light_lock:
            if self._lit is None and not first:
                return
            on = on and not self._stopping.is_set() and not self._handed
            if on == self._lit:
                return
            self._lit = on
            problem = light.LISTENING.switch(on)
        if problem:
            self.note = (f"the listening light cannot be switched ({problem}); "
                         "listening goes on without it")

    def _busy(self, on):
        """Switch the busy light to `on`, in a run that shows one: it is on
        while what was said is turned into words, and goes out again when no
        words were in it. Once words have been handed over it is left on: the
        run takes them and goes on working, and puts the light out itself
        when it next waits. A light that cannot be switched is said once."""
        if not self._shows_busy:
            return
        with self._light_lock:
            if self._handed or on == self._busy_lit:
                return
            self._busy_lit = on
            problem = light.BUSY.switch(on)
        if problem:
            self.note = (f"the busy light cannot be switched ({problem}); "
                         "listening goes on without it")

    def _listen(self):
        try:
            self._listen_until_stopped()
        finally:
            self._light(False)
            self._busy(False)

    def _listen_until_stopped(self):
        segmenter = Segmenter()
        process = self._process
        # Why there is no recorder, while one is being started again, and
        # whether one had run (it stopped) or none could be opened yet.
        why, stopped, tries = self._not_opened, False, 0
        if process is None and self._camera_first:
            process = self._after_camera(None)
            if process is None:
                why = _NOT_AFTER_PHOTO
        if process is None:
            process, tries = self._reopen(tries)
            if process is None:
                self._give_up(why, stopped)
                return
        while not self._stopping.is_set():
            # The camera is wanted: the microphone is given up for the photo,
            # but not in the middle of what somebody is saying.
            if turns.camera_wanted() and not segmenter.hearing:
                process = self._after_camera(process)
                segmenter = Segmenter()  # a new recorder starts with its thump again
                if process is None:
                    if self._stopping.is_set():
                        return
                    why, stopped = why or _NOT_AFTER_PHOTO, True
                    process, tries = self._reopen(tries)
                    if process is None:
                        self._give_up(why, stopped)
                        return
                continue
            chunk = process.stdout.read(CHUNK_BYTES)
            if len(chunk) < CHUNK_BYTES:  # the recorder has ended
                if self._stopping.is_set():
                    return
                if not why:
                    said = process.stderr.read().decode("utf-8", "replace")
                    why, stopped = " ".join(said.split())[:200] or "no reason given", True
                _end(process)
                process, tries = self._reopen(tries)
                if process is None:
                    self._give_up(why, stopped)
                    return
                segmenter = Segmenter()  # a new recorder starts with its thump again
                continue
            if why:  # the new recorder gives sound: listening is as it was
                self.note = (f"the microphone stopped ({why}) and was opened again" if stopped
                             else f"the microphone could not be opened at first ({why}) and "
                                  "was opened a moment later")
                why, tries = "", 0
            if self._lit is None:  # the first sound: the microphone is this ear's
                self._light(False, first=True)
            sound = segmenter.feed(chunk)
            if sound is None:
                self._set_state(HEARING if segmenter.hearing
                                else LISTENING if segmenter.ready else OPENING)
                continue
            self._set_state(WORKING)
            # Whose voice it is, is worked out beside the request for the
            # words: the sound is here, and the request waits on the network.
            whose = self._begin_voice(sound)
            try:
                text = self._transcribe(hearing.wav_file(sound))
            except RuntimeError as error:
                self.trouble = str(error)
                text = ""
            if self._stopping.is_set():
                return
            if text:
                said = Said(text)
                said.voice = self._voice(whose, text, segmenter)
                self._handed = True
                self._heard.put(said)
            else:
                segmenter.not_speech()
            self._set_state(LISTENING)

    def _begin_voice(self, sound):
        """Start on whose voice this sound is, where the run is told of
        voices. Whatever goes wrong there, the words are still heard."""
        if self._voices is None:
            return None
        try:
            return self._voices.begin(sound)
        except Exception:
            return None

    def _voice(self, whose, text, segmenter):
        """What to tell of the voice that said these words, or None."""
        if self._voices is None:
            return None
        try:
            return self._voices.judge(whose, text, segmenter.last_levels, segmenter.floor)
        except Exception:
            return None

    def _reopen(self, tries):
        """Start the recorder again, after a pause, and again while starting
        fails (no microphone for a moment: the USB device coming back), up to
        REOPEN_TRIES tries in a row in all. Returns (the new recorder, the
        tries so far), or (None, ...) when the ear was stopped meanwhile or no
        try is left. A recorder that starts and ends at once costs a try too:
        `_listen` comes back here with the count."""
        while tries < REOPEN_TRIES:
            tries += 1
            self._set_state(REOPENING)
            if self._stopping.wait(REOPEN_AFTER):
                return None, tries
            while turns.camera_wanted():  # not into a photo: that is what ends recorders
                if self._stopping.wait(turns.POLL):
                    return None, tries
            try:
                process = self._recorder()
            except (OSError, RuntimeError):
                continue
            with self._lock:
                if self._stopping.is_set():  # stop() has come and gone: not for anybody
                    _end(process)
                    return None, tries
                self._process = process
            self._set_state(OPENING)  # a new recorder settles again before it hears
            return process, tries
        return None, tries

    def _after_camera(self, process):
        """Close the microphone (`process`, or None when there is none yet)
        for the camera's photo, wait until the camera is no longer wanted,
        and open it again at once. Returns the new recorder, or None when the
        ear was stopped meanwhile or the microphone could not be opened."""
        with self._lock:
            self._process = None
        _end(process)
        self._set_state(CAMERA)
        while turns.camera_wanted():
            if self._stopping.wait(turns.POLL):
                return None
        if self._stopping.is_set():
            return None
        try:
            process = self._recorder()
        except (OSError, RuntimeError):
            return None
        with self._lock:
            if self._stopping.is_set():  # stop() has come and gone: not for anybody
                _end(process)
                return None
            self._process = process
        self._set_state(OPENING)
        return process

    def _give_up(self, why, stopped):
        """Every try has failed: listening is at an end, and `problem` says
        why. Nothing is said when the ear was stopped meanwhile."""
        if self._stopping.is_set():
            return
        if stopped:
            self.problem = f"the microphone stopped: {why}" + (
                f" (tried {REOPEN_TRIES} times to start it again)" if REOPEN_TRIES else "")
        else:
            self.problem = f"the microphone could not be opened: {why}" + (
                f" (tried {REOPEN_TRIES} more times)" if REOPEN_TRIES else "")
