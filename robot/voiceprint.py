"""Whose voice: telling the people the robot knows apart by how they sound.

A small speaker model (CAM++, from the 3D-Speaker project, trained on English
VoxCeleb: 30 MB) turns a few seconds of speech into 512 numbers, a voiceprint,
that come out alike for one voice and different for another. Somebody who
wants the robot to know their voice reads it five sentences (`enrol`), and the
average of those five voiceprints is kept under their name. The voiceprint of
a spoken message is then held against every one that is kept: a name where one
is near enough, "unknown" where none is.

Nothing leaves the machine. The model runs here, on onnxruntime with numpy,
which requirements-yoloe.txt installs for the watch, and what is kept is the
numbers, never a recording. The model's file is fetched once into the data
folder's `voiceprints` (`fetch`, or the first `enrol`).

A voice match is a guess and no lock. On a short remark across a room models
of this kind are wrong about one time in ten to twenty, and a recording of
somebody passes as them. It is for names, and for what the robot remembers of
whom: never for what somebody may do.

This module imports the standard library only. numpy and onnxruntime are
imported by `Model` alone, when a voiceprint is made.

    python -m robot.voiceprint status          what is there
    python -m robot.voiceprint fetch           get the model's file, once
    python -m robot.voiceprint enrol NAME      learn a voice: five sentences
    python -m robot.voiceprint list            whose voices are kept
    python -m robot.voiceprint forget NAME     remove one
    python -m robot.voiceprint listen          say something: whose voice is it
"""

import hashlib
import json
import math
import os
import re
import sys
import threading
import time
from pathlib import Path

FOLDER = "voiceprints"       # in the data folder
MODEL_FILE = "model.onnx"
PEOPLE_FILE = "people.json"

# The model's file, as its publisher has it: where, how long, and the SHA-256
# a download must have (the release's own checksum.txt says the same).
MODEL_SOURCE = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/"
                "speaker-recongition-models/")
MODEL_FILES = {
    MODEL_FILE: ("3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx", 29596979,
                 "98daf9bcf1c8abf3db374fec4c27a5eda7c58705bb3f180d057b085a72a88bb5"),
}
MODEL_MARK = MODEL_FILES[MODEL_FILE][2][:12]  # kept with the voiceprints made with it
DIMENSIONS = 512
RATE = 16000  # samples a second, mono, 16 bit: what the model was trained on
# Free memory (MB) below which the model is not loaded (a Pi 3 A+ has 415 in
# all): no voice is told then. The model and its library take some 120 MB.
MIN_FREE_MB = 400
# Of a message, the model is given this many seconds at most, from its middle.
# Measured on the Pi 4 (2027-01-02): a second of speech takes 0.15 s of one
# core, 0.09 s of two. So six seconds are done in half a second on two, which
# is about what the request for the same message's words takes: the message
# does not wait for its voiceprint.
MAX_SECONDS = 6.0
THREADS = 2
# And less sound than this is too little to tell a voice by.
MIN_SECONDS = 0.8

# How alike a message's voiceprint and a kept one must be, from -1 to 1. From
# LIKELY on, and clearly ahead of the next nearest voice, the message is taken
# for that person's; from POSSIBLY on it may be theirs. The two can be set in
# ~/robot/.env, since no figure from elsewhere fits another room and voice.
LIKELY = 0.50
POSSIBLY = 0.35
MARGIN = 0.08
LIKELY_ENV = "ROBOT_VOICE_LIKELY"
POSSIBLY_ENV = "ROBOT_VOICE_POSSIBLY"
# "none": no voice is ever told here. The tests set it (tests/__init__.py), so
# that none of them loads the model or reads the voices the Pi's owner keeps.
OFF_ENV = "ROBOT_VOICEPRINTS"

MATCH_LIKELY, MATCH_POSSIBLY = "likely", "possibly"
UNKNOWN = "unknown"  # a voice that is none of those kept
UNCLEAR = "unclear"  # too little sound to tell
TOO_LITTLE = "too little sound"  # why a voiceprint was not made, then

# What somebody reads to the robot so that it learns their voice: five
# sentences of some five seconds, with most of the sounds of English in them.
SENTENCES = (
    "The quick brown fox jumps over the lazy dog while the sun goes down.",
    "Please tell me what the weather will be like tomorrow morning and in the evening.",
    "I would like a cup of tea, some toast with jam and a slice of orange.",
    "My voice is what you are learning now, so that you know me when I speak.",
    "One, two, three, four, five, six, seven, eight, nine and ten, and that is all.",
)
ENOUGH_SENTENCES = 3   # with fewer readings than this no voice is kept
TRIES = 3              # for one sentence
HEAR_SECONDS = 40.0    # how long one reading is waited for
ALIKE_ENOUGH = 0.6     # of a sentence's words must be in what was heard

_NAME = re.compile(r"[^\W\d_][\w' -]{0,29}\Z", re.UNICODE)
_WORD = re.compile(r"[a-z']+")


def switched_off() -> bool:
    return os.environ.get(OFF_ENV, "").strip().lower() in ("none", "no", "off", "0")


def folder_of(datadir=None) -> Path:
    """Where the model and the voiceprints are kept."""
    if datadir is None:
        from robot.datastore import DataDir

        datadir = DataDir()
    return Path(datadir.root) / FOLDER


def _threshold(env, usual) -> float:
    try:
        value = float(os.environ.get(env, "").strip() or usual)
    except ValueError:
        return usual
    return value if -1.0 <= value <= 1.0 else usual


def thresholds() -> tuple:
    """(likely, possibly): how alike two voiceprints must be."""
    likely = _threshold(LIKELY_ENV, LIKELY)
    return likely, min(likely, _threshold(POSSIBLY_ENV, POSSIBLY))


def name_wanted(value) -> str:
    """A person's name as it is kept: a word or two of letters. It goes into
    the line the model is shown, so nothing else is let in."""
    name = " ".join(str(value or "").split())
    if not _NAME.match(name):
        raise ValueError("a name begins with a letter and holds letters, figures, spaces, "
                         "hyphens and apostrophes only, thirty characters at most")
    if name.lower() in (UNKNOWN, UNCLEAR):
        raise ValueError(f"'{name}' is what the robot calls a voice it cannot name")
    return name


# ---- the voiceprints that are kept ---------------------------------------------


def _unit(numbers):
    """The numbers at length one, as a list; None where they have no length."""
    try:
        values = [float(value) for value in numbers]
    except (TypeError, ValueError):
        return None
    length = math.sqrt(sum(value * value for value in values))
    if not values or not length or not math.isfinite(length):
        return None
    return [value / length for value in values]


def read(folder) -> dict:
    """Everything the people's file holds: {name: {"print": [...], "enrolled":
    ..., ...}}. {} where there is none or it cannot be read. Only voiceprints
    made with the model that is used now are given."""
    try:
        kept = json.loads((Path(folder) / PEOPLE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(kept, dict) or kept.get("model") != MODEL_MARK:
        return {}
    found = {}
    people = kept.get("people")
    for name, entry in (people.items() if isinstance(people, dict) else ()):
        numbers = entry.get("print") if isinstance(entry, dict) else None
        if not isinstance(numbers, list) or len(numbers) != DIMENSIONS:
            continue
        unit = _unit(numbers)
        if unit is not None:
            found[str(name)] = {**entry, "print": unit}
    return found


def prints(folder) -> dict:
    """{name: voiceprint} of everybody whose voice is kept."""
    return {name: entry["print"] for name, entry in read(folder).items()}


def write(folder, people) -> None:
    """Keep these people's voiceprints, in one step: the file is whole, or as
    it was."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / PEOPLE_FILE
    part = target.with_name(PEOPLE_FILE + ".part")
    part.write_text(json.dumps({"model": MODEL_MARK, "people": people}, ensure_ascii=False,
                               indent=1), encoding="utf-8")
    try:
        os.chmod(part, 0o600)
    except OSError:
        pass
    os.replace(part, target)


def likeness(one, other) -> float:
    """How alike two voiceprints are: 1 the same, 0 nothing in common."""
    return sum(a * b for a, b in zip(one, other))


def ranked(vector, kept) -> list:
    """[(name, likeness)] of a voiceprint against each that is kept, the
    nearest first."""
    return sorted(((name, likeness(vector, known)) for name, known in kept.items()),
                  key=lambda pair: -pair[1])


def judge(scores, held="") -> tuple:
    """Whose voice, from the likenesses (`ranked`): (name, "likely") or (name,
    "possibly"), or ("unknown", "") where no kept voice is near enough. `held`
    is the person the message before was taken for: a voice that is still
    nearest to theirs stays theirs on less."""
    if not scores:
        return UNKNOWN, ""
    likely, possibly = thresholds()
    name, best = scores[0]
    second = scores[1][1] if len(scores) > 1 else -1.0
    if best >= likely and best - second >= MARGIN:
        return name, MATCH_LIKELY
    if best >= possibly:
        return name, (MATCH_LIKELY if name == held else MATCH_POSSIBLY)
    return UNKNOWN, ""


# ---- the model -------------------------------------------------------------------


def model_problem(folder) -> str:
    """Why no voiceprint can be made here, or '' when one can."""
    import importlib.util

    if switched_off():
        return f"{OFF_ENV} switches it off"
    folder = Path(folder)
    for name, (_where, length, _digest) in MODEL_FILES.items():
        try:
            there = (folder / name).stat().st_size
        except OSError:
            return (f"the model's file is not in {folder}: python -m robot.voiceprint fetch "
                    "gets it")
        if there != length:
            return f"the model's file in {folder} is not whole ({there:,} of {length:,} bytes)"
    for package in ("numpy", "onnxruntime"):
        if importlib.util.find_spec(package) is None:
            return f"{package} is not installed (requirements-yoloe.txt has it)"
    return ""


_FRAME, _SHIFT, _FFT, _BANDS = 400, 160, 512, 80  # 25 ms, 10 ms, and 80 bands


class Features:
    """What the model is fed: for every hundredth of a second of sound, how
    much there is in each of 80 bands. This is Kaldi's "fbank" as the model
    was trained on it: frames of 25 ms, each less its own mean, the high
    notes raised, the Povey window, no dither, the power in 80 triangles on
    the mel scale from 20 Hz to half the sample rate, and of that the
    logarithm.

    Written in numpy so that no package is needed for it. Held against the
    kaldi-native-fbank package on the Pi when it was written (2027-01-02): the
    same to three decimal places, and voiceprints made from the two alike to
    1.0000."""

    def __init__(self, numpy):
        self.numpy = numpy
        self._window = numpy.power(
            0.5 - 0.5 * numpy.cos(2 * numpy.pi * numpy.arange(_FRAME) / (_FRAME - 1)), 0.85)
        mel = lambda hertz: 1127.0 * numpy.log(1.0 + hertz / 700.0)
        half = _FFT // 2
        points = mel(RATE / _FFT * numpy.arange(half))
        bottom, top = mel(20.0), mel(RATE / 2)
        step = (top - bottom) / (_BANDS + 1)
        self._bands = numpy.zeros((_BANDS, half))
        for number in range(_BANDS):
            left = bottom + number * step
            centre, right = left + step, left + 2 * step
            weights = numpy.where(points <= centre, (points - left) / (centre - left),
                                  (right - points) / (right - centre))
            weights[(points <= left) | (points >= right)] = 0.0
            self._bands[number] = weights

    def rows(self, samples):
        """One row of 80 numbers for each hundredth of a second of `samples`
        (a numpy array of the sound)."""
        numpy = self.numpy
        if len(samples) < _FRAME:
            return numpy.zeros((0, _BANDS), numpy.float32)
        count = 1 + (len(samples) - _FRAME) // _SHIFT
        where = numpy.arange(_FRAME)[None, :] + _SHIFT * numpy.arange(count)[:, None]
        frames = samples[where].astype(numpy.float64)
        frames -= frames.mean(axis=1, keepdims=True)
        frames = numpy.concatenate([frames[:, :1] * (1 - 0.97),
                                    frames[:, 1:] - 0.97 * frames[:, :-1]], axis=1)
        frames *= self._window
        spectrum = numpy.fft.rfft(frames, _FFT, axis=1)
        power = spectrum.real ** 2 + spectrum.imag ** 2
        energies = power[:, : _FFT // 2] @ self._bands.T
        return numpy.log(numpy.maximum(energies, numpy.finfo(numpy.float32).eps)).astype(
            numpy.float32)


class Model:
    """The speaker model: sound in, a voiceprint out. Two threads, for the
    half second a message takes: the other cores are for whatever else the
    robot does (the watch's looks), and between two messages it uses none
    (its threads do not spin while they wait)."""

    def __init__(self, folder, threads=THREADS, session=None):
        import numpy

        self.numpy = numpy
        if session is None:
            import onnxruntime

            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = threads
            options.inter_op_num_threads = 1
            options.log_severity_level = 3
            options.add_session_config_entry("session.intra_op.allow_spinning", "0")
            session = onnxruntime.InferenceSession(
                str(Path(folder) / MODEL_FILE), options, providers=["CPUExecutionProvider"])
        self.session = session
        told = self.session.get_modelmeta().custom_metadata_map
        # The file says itself how it wants its sound: samples from -1 to 1
        # or as they are recorded, and each feature less its mean over time.
        self.scale = 32768.0 if str(told.get("normalize_samples", "1")) == "0" else 1.0
        self.centred = told.get("feature_normalize_type", "global-mean") == "global-mean"
        self.input = self.session.get_inputs()[0].name
        self.output = self.session.get_outputs()[0].name
        self.features = Features(numpy)

    def print_of(self, sound: bytes):
        """The voiceprint of 16-bit mono sound at 16 kHz: DIMENSIONS numbers
        at length one, as a list. None where there is too little sound."""
        numpy = self.numpy
        samples = numpy.frombuffer(sound[:len(sound) - len(sound) % 2], dtype="<i2")
        if len(samples) < MIN_SECONDS * RATE:
            return None
        most = int(MAX_SECONDS * RATE)
        if len(samples) > most:
            start = (len(samples) - most) // 2
            samples = samples[start:start + most]
        rows = self.features.rows(samples.astype(numpy.float32) / 32768.0 * self.scale)
        if self.centred:
            rows = rows - rows.mean(axis=0, keepdims=True)
        found = self.session.run([self.output], {self.input: rows[None].astype(numpy.float32)})
        return _unit(found[0][0].tolist())

_MODELS = {}
_MODELS_LOCK = threading.Lock()


def model(folder):
    """The model, loaded once in a program: (Model, ''), or (None, why) where
    it cannot be had."""
    from robot import recall

    key = str(Path(folder))
    with _MODELS_LOCK:
        if key in _MODELS:
            return _MODELS[key], ""
        problem = model_problem(folder)
        if not problem and recall.free_mb() < MIN_FREE_MB:
            problem = f"only {recall.free_mb():.0f} MB of memory are free"
        if problem:
            return None, problem
        try:
            _MODELS[key] = Model(folder)
        except Exception as error:  # a broken file, a library that will not load
            return None, f"the model could not be loaded: {' '.join(str(error).split())[:160]}"
        return _MODELS[key], ""


class Pending:
    """A voiceprint being made on a thread of its own, beside whatever else is
    done with the same sound (its words are fetched meanwhile)."""

    def __init__(self, folder, sound, model_of=model):
        self.vector = None
        self.why = ""
        self.took = 0.0
        self._done = threading.Event()
        threading.Thread(target=self._work, args=(folder, sound, model_of), name="voiceprint",
                         daemon=True).start()

    def _work(self, folder, sound, model_of):
        began = time.monotonic()
        try:
            found, why = model_of(folder)
            if found is None:
                self.why = why
                return
            self.vector = found.print_of(sound)
            if self.vector is None:
                self.why = TOO_LITTLE
        except Exception as error:
            self.why = " ".join(str(error).split())[:160] or type(error).__name__
        finally:
            self.took = time.monotonic() - began
            self._done.set()

    def result(self, timeout):
        """The voiceprint, or None: it could not be made (`why`), or is not
        made yet (`why` is then '')."""
        self._done.wait(timeout)
        return self.vector if self._done.is_set() else None


def warm(folder) -> None:
    """Load the model now, on a thread of its own, so that the first message
    does not wait for it (a second on a Pi 4)."""
    if switched_off():
        return
    threading.Thread(target=model, args=(folder,), name="voiceprint-warm", daemon=True).start()


# ---- the model's file ----------------------------------------------------------


def fetch(folder, say=print) -> bool:
    """Get the model's file into `folder`, checked against its length and its
    SHA-256. True when it is there."""
    import urllib.request

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, (where, length, digest) in MODEL_FILES.items():
        target = folder / name
        if target.is_file() and target.stat().st_size == length:
            say(f"{name}: already there")
            continue
        say(f"{name}: fetching {length:,} bytes...")
        part = target.with_name(name + ".part")
        try:
            with urllib.request.urlopen(MODEL_SOURCE + where, timeout=60) as source, \
                    open(part, "wb") as out:
                sha = hashlib.sha256()
                while True:
                    piece = source.read(1 << 16)
                    if not piece:
                        break
                    sha.update(piece)
                    out.write(piece)
        except OSError as error:
            say(f"{name}: could not be fetched ({error})")
            return False
        if part.stat().st_size != length or sha.hexdigest() != digest:
            say(f"{name}: what came is not the file expected "
                f"({part.stat().st_size:,} bytes, SHA-256 {sha.hexdigest()}). Left as {part}.")
            return False
        os.replace(part, target)
        say(f"{name}: done")
    return True


# ---- learning a voice -------------------------------------------------------------


def _words(text) -> list:
    return _WORD.findall(str(text).lower())


def alike(sentence, heard) -> float:
    """How much of a sentence is in what was heard: the share of its words."""
    wanted = _words(sentence)
    there = set(_words(heard))
    return sum(word in there for word in wanted) / len(wanted) if wanted else 0.0


class Listener:
    """Hears one thing said at a time through the robot's own ear, and keeps
    its sound for as long as it takes to make the voiceprint."""

    def __init__(self, transcribe=None):
        from robot import hearing

        self._transcribe = transcribe or hearing.transcribe
        self._sound = b""

    def _words_of(self, wav):
        from robot import hearing

        self._sound = wav[hearing.WAV_HEADER_BYTES:]
        return self._transcribe(wav)

    def hear(self, seconds=HEAR_SECONDS, ready=None):
        """(sound, words) of the next thing said, (b'', '') when nothing was
        said in time. `ready` is called once the ear listens: what is said
        before that is not heard. Raises RuntimeError where the ear cannot
        listen at all."""
        from robot import handsfree

        ear = handsfree.Ear(transcribe=self._words_of)
        if not ear.start():
            raise RuntimeError(ear.problem)
        told = False
        try:
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                if not told and ear.state in handsfree.LIT:
                    told = True
                    if ready is not None:
                        ready()
                words = ear.take()
                if words:
                    return self._sound, str(words)
                if ear.problem:
                    raise RuntimeError(ear.problem)
                time.sleep(0.05)
            return b"", ""
        finally:
            ear.stop()
            self._sound = b""


def _mean(vectors):
    return _unit([sum(column) / len(vectors) for column in zip(*vectors)])


def enrol(datadir, name, *, say=print, hear=None, model_of=model, sentences=SENTENCES,
          fetch_model=fetch) -> bool:
    """Learn somebody's voice: they read the sentences, one at a time, and the
    average of the voiceprints is kept under their name. True when it is."""
    from robot import hearing, single

    try:
        name = name_wanted(name)
    except ValueError as error:
        say(f"Not that name: {error}.")
        return False
    folder = folder_of(datadir)
    if switched_off():
        say(f"Voices are switched off here ({OFF_ENV}).")
        return False
    if hear is None:
        if not hearing.available():
            say(f"The robot cannot hear here: no microphone recorder, or {hearing.KEY_ENV} "
                "is not set.")
            return False
        hear = Listener().hear
    held = single.take_listening(datadir, "learning a voice")
    if held is None:
        who = single.listener(datadir)
        say(f"{single._who_listens(who)} is listening, and the microphone is one: say "
            "\"stop\" to it or wait until it has ended, then start this again.")
        return False
    try:
        if model_problem(folder).startswith("the model's file"):
            say("The voice model is fetched first, once (30 MB).")
            if not fetch_model(folder, say):
                return False
        found, why = model_of(folder)
        if found is None:
            say(f"No voice can be learnt here: {why}.")
            return False
        kept = read(folder)
        again = " again (what was kept of it is replaced)" if name in kept else ""
        say(f"Learning the voice of {name}{again}.")
        say(f"{len(sentences)} sentences follow. Read each one aloud in your usual voice, from "
            "where you usually talk to the robot, once \"Now:\" is shown (the green light is "
            "on then). Ctrl-C ends it and keeps nothing.")
        vectors, seconds = [], 0.0
        for number, sentence in enumerate(sentences, start=1):
            say(f"\n{number} of {len(sentences)}. Read:  {sentence}")
            for attempt in range(TRIES):
                sound, words = hear(ready=lambda: say("   Now:"))
                if not words:
                    say("   Nothing was heard." + ("" if attempt + 1 == TRIES else " Once more."))
                    continue
                if alike(sentence, words) < ALIKE_ENOUGH:
                    say(f"   That was not the sentence (heard: \"{words}\")."
                        + ("" if attempt + 1 == TRIES else " Once more."))
                    continue
                vector = found.print_of(sound)
                if vector is None:
                    say("   That was too short to go by."
                        + ("" if attempt + 1 == TRIES else " Once more."))
                    continue
                vectors.append(vector)
                seconds += len(sound) / (2 * RATE)
                say(f"   Heard, {len(sound) / (2 * RATE):.1f} s.")
                break
            else:
                say("   Left out.")
        if len(vectors) < ENOUGH_SENTENCES:
            say(f"\nOnly {len(vectors)} of the sentences were heard: too few to know a voice "
                "by. Nothing was kept.")
            return False
        learnt = _mean(vectors)
        # How alike the readings are to one another: each against the average
        # of the others. This is what this voice scores against itself here,
        # in this room and through this microphone.
        own = sorted(likeness(vector, _mean(vectors[:index] + vectors[index + 1:]))
                     for index, vector in enumerate(vectors))
        likely, possibly = thresholds()
        others = ranked(learnt, {other: entry["print"] for other, entry in kept.items()
                                 if other != name})
        kept[name] = {"print": [round(value, 6) for value in learnt],
                      "enrolled": time.strftime("%Y-%m-%d %H:%M"), "sentences": len(vectors),
                      "seconds": round(seconds, 1),
                      "alike": [round(own[0], 2), round(own[-1], 2)]}
        write(folder, kept)
        say(f"\nLearnt: the voice of {name}, from {len(vectors)} sentences ({seconds:.0f} s). "
            "No recording was kept.")
        say(f"The readings are {own[0]:.2f} to {own[-1]:.2f} alike to one another (1 is the "
            f"same). The robot takes a voice for somebody's from {likely:.2f} (\"likely\"), "
            f"and for possibly theirs from {possibly:.2f}.")
        if own[0] < likely:
            say("Some of them are below that: the robot will be unsure of this voice at times. "
                "Learning it again in a quieter room, or nearer the microphone, may help.")
        if others:
            near, score = others[0]
            say(f"The nearest other voice it knows is {near}'s, at {score:.2f}."
                + (" That is close: it may take one for the other."
                   if score >= possibly else ""))
        return True
    finally:
        held.release()


def listen(datadir, *, say=print, hear=None, model_of=model, rounds=None) -> bool:
    """Say something, and see whose voice the robot takes it for: the figures
    against every voice it knows. For trying it out, and for setting the two
    thresholds. Ctrl-C ends it."""
    from robot import hearing, single

    folder = folder_of(datadir)
    kept = prints(folder)
    if not kept:
        say("No voice is kept yet: python -m robot.voiceprint enrol NAME learns one.")
        return False
    if hear is None:
        if not hearing.available():
            say("The robot cannot hear here.")
            return False
        hear = Listener().hear
    held = single.take_listening(datadir, "trying the voices")
    if held is None:
        say(f"{single._who_listens(single.listener(datadir))} is listening: this can only "
            "listen when no conversation does.")
        return False
    try:
        found, why = model_of(folder)
        if found is None:
            say(f"No voice can be told here: {why}.")
            return False
        say("Say something (Ctrl-C ends this). Each thing said is held against every voice "
            "the robot knows.")
        person, count = "", 0
        while rounds is None or count < rounds:
            count += 1
            sound, words = hear(ready=lambda: say("Listening..."))
            if not words:
                say("  (nothing was heard)")
                continue
            vector = found.print_of(sound)
            if vector is None:
                say(f"  {len(sound) / (2 * RATE):.1f} s, \"{words}\": too short to go by")
                continue
            scores = ranked(vector, kept)
            who, match = judge(scores, person)
            person = who if match == MATCH_LIKELY else ""
            say(f"  {len(sound) / (2 * RATE):.1f} s, \"{words}\": "
                + ", ".join(f"{other} {score:.2f}" for other, score in scores)
                + f"  ->  {who}" + (f" ({match})" if match else ""))
        return True
    finally:
        held.release()


# ---- the command line ------------------------------------------------------------


def status_lines(folder) -> list:
    likely, possibly = thresholds()
    problem = model_problem(folder)
    lines = ["The model: " + (f"no, {problem}." if problem else "there.")]
    kept = read(folder)
    if kept:
        lines.append(f"{len(kept)} voice{'' if len(kept) == 1 else 's'} kept:")
        for name in sorted(kept, key=str.lower):
            entry = kept[name]
            alike_ = entry.get("alike")
            how = (f", its readings {alike_[0]:.2f} to {alike_[1]:.2f} alike"
                   if isinstance(alike_, list) and len(alike_) == 2 else "")
            lines.append(f"  {name}: learnt {entry.get('enrolled', 'at some time')} from "
                         f"{entry.get('sentences', '?')} sentences{how}")
    else:
        lines.append("No voice is kept: python -m robot.voiceprint enrol NAME learns one.")
    lines.append(f"A voice is taken for somebody's from a likeness of {likely:.2f} "
                 f"({LIKELY_ENV}), and for possibly theirs from {possibly:.2f} ({POSSIBLY_ENV}).")
    return lines


def main(argv=None) -> int:
    import argparse

    from robot.datastore import DataDir

    parser = argparse.ArgumentParser(
        prog="python -m robot.voiceprint",
        description="Whose voice: the voices the robot knows, and learning one.")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("status", help="whether the model is there, and whose voices are kept")
    actions.add_parser("fetch", help="get the model's file into the data folder, once")
    learn = actions.add_parser("enrol", help="learn a voice: the person reads five sentences")
    learn.add_argument("name")
    actions.add_parser("list", help="whose voices are kept")
    gone = actions.add_parser("forget", help="remove somebody's voice")
    gone.add_argument("name")
    actions.add_parser("listen", help="say something, and see whose voice it is taken for")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass
    try:
        from dotenv import load_dotenv

        load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    except ImportError:
        pass

    datadir = DataDir()
    folder = folder_of(datadir)
    if args.action == "fetch":
        return 0 if fetch(folder) else 1
    if args.action == "status":
        print("\n".join(status_lines(folder)))
        return 0
    if args.action == "list":
        kept = read(folder)
        for name in sorted(kept, key=str.lower):
            print(f"{name} (learnt {kept[name].get('enrolled', 'at some time')})")
        if not kept:
            print("No voice is kept.")
        return 0
    if args.action == "forget":
        kept = read(folder)
        wanted = " ".join(args.name.split()).lower()
        names = [name for name in kept if name.lower() == wanted]
        if not names:
            print(f"No voice is kept under '{args.name}'.")
            return 1
        for name in names:
            del kept[name]
        write(folder, kept)
        print(f"Forgotten: the voice of {', '.join(names)}.")
        return 0
    try:
        if args.action == "enrol":
            return 0 if enrol(datadir, args.name) else 1
        return 0 if listen(datadir) else 1
    except KeyboardInterrupt:
        print("\nEnded. Nothing more was kept.")
        return 130
    except RuntimeError as error:
        print(f"It could not listen: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
