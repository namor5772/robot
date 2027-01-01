"""Finding a passage of an earlier conversation: by word, and by meaning.

Every conversation is kept word for word in the data folder's `saved_chats`,
one .txt a run. A memory (robot/memory.py) holds what was worth keeping of
them. This module finds the rest: asked a question in plain words, it gives
back the few passages of earlier conversations that fit it best, each with
the name and the date of its conversation.

One index, a SQLite file in the data folder's `recall` folder, found in two
ways:

- By word. SQLite's own full-text index (FTS5, with word stems), which is part
  of Python: no package, and it works on every board.
- By meaning. A small sentence model (all-MiniLM-L6-v2, quantised: 23 MB)
  turns each passage, and the question, into 384 numbers; passages whose
  numbers lie nearest the question's are found whatever their words. It runs
  on onnxruntime with numpy, which requirements-yoloe.txt installs for the
  watch, and needs the model's two files in the `recall` folder, fetched once
  (`python -m robot.recall fetch`). Without them, or with little memory free,
  the search is by word alone, and says so.

The two lists are merged, so a passage that both ways find comes first.
Nothing leaves the machine: the model runs here, and the index is a file here.

This module imports the standard library only. numpy and onnxruntime are
imported by `Embedder` alone, when a passage or a question is turned into
numbers.

    python -m robot.recall status           what is indexed
    python -m robot.recall index            bring the index up to date
    python -m robot.recall search "words"   try a search (--for INSTRUCTION)
    python -m robot.recall fetch            get the model's two files, once
"""

import hashlib
import os
import re
import sqlite3
import sys
import time
import unicodedata
from array import array
from datetime import datetime
from pathlib import Path

FOLDER = "recall"            # in the data folder
INDEX_FILE = "index.sqlite"
MODEL_FILE = "model.onnx"
VOCAB_FILE = "vocab.txt"

# The model's files, as their publisher has them at one fixed state: where,
# how long, and the SHA-256 a download must have.
MODEL_SOURCE = ("https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/"
                "1110a243fdf4706b3f48f1d95db1a4f5529b4d41/")
MODEL_FILES = {
    MODEL_FILE: ("onnx/model_qint8_arm64.onnx", 23026053,
                 "4278337fd0ff3c68bfb6291042cad8ab363e1d9fbc43dcb499fe91c871902474"),
    VOCAB_FILE: ("vocab.txt", 231508,
                 "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3"),
}
DIMENSIONS = 384
MAX_PIECES = 256             # the model reads no more word pieces of a text
# Free memory (MB) below which the model is not loaded: the search is by word
# then. The model and its library take some 150 MB; a Pi 3 A+ has 415 in all.
MIN_FREE_MB = 400

# A passage is a few turns of a conversation: about this many words, so that
# it fits what the model reads and says one thing.
PASSAGE_WORDS = 110
OVERLAP_WORDS = 45           # a short last turn is said again at the next passage's start
RESULTS = 5                  # passages a search gives back, unless asked otherwise
MAX_RESULTS = 10
PER_CHAT = 2                 # of one conversation, at most
CANDIDATES = 40              # from each of the two ways, before they are merged
SHOWN_CHARS = 700            # of a passage's text in a result
# How long the program that indexes after a conversation may work. A long
# conversation is some thirty passages, seven seconds of one core on a Pi 4;
# the first indexing of everything is asked for by hand (`index`).
BACKGROUND_SECONDS = 300

_STAMP = re.compile(r"_(\d{4}-\d{2}-\d{2}_\d{6})(?:_\d+)*$")
_TURN = re.compile(r"^(you> |robot> |robot asks> )")
# Lines of a chat's .txt that nobody said: the heading, what the program notes
# (indented), a tool call, a warning, and the notes at a run's end.
_NOT_SAID = re.compile(
    r"^(=== |\s{2,}\S|\[tool: |warning: |error: |Remembering |This conversation will be "
    r"remembered|Stopped: |The program is about to power|\(stopped\)\s*$|\(the reply had no text\)"
    r"|\(press Ctrl-C again|--- )")
_HEARD = "(heard) "
_WORD = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")
# Words too common to find anything by. A question that has no others is
# looked for with them all the same.
_COMMON = frozenset(
    "a an and are as at be but by did do does for from had has have he her him his how i if in "
    "is it its me my of on or our she so that the their them then there they this to us was we "
    "were what when where which who why will with you your about tell said say".split())


class RecallUnavailable(Exception):
    """The saved chats cannot be searched here; the message says why."""


# ---- a chat's text, in passages ---------------------------------------------


def chat_parts(stem: str) -> tuple:
    """(instruction, started) out of a chat's name: 'JustChat_2027-01-01_065733'
    is ('JustChat', datetime). The instruction is as the file name has it
    (chats.sanitize_filename); started is None where the name has no time."""
    found = _STAMP.search(stem)
    if not found:
        return stem, None
    try:
        started = datetime.strptime(found.group(1), "%Y-%m-%d_%H%M%S")
    except ValueError:
        started = None
    return stem[:found.start()], started


def turns(text: str) -> list:
    """What was said in a chat's .txt: (line number, who, words) for each
    message, in order. The first message is left out: it is the run's own
    task, the same in every run of an instruction. Lines of a reply that
    runs over several lines belong to it; what the program noted between
    the messages does not."""
    found, current, first = [], None, True
    for number, line in enumerate(text.splitlines(), start=1):
        label = _TURN.match(line)
        if label:
            who = "you" if label.group(1) == "you> " else "robot"
            words = line[label.end():].strip()
            if who == "you" and words.startswith(_HEARD.strip()):
                words = words[len(_HEARD.strip()):].strip()
            current = [number, who, words]
            if first and who == "you":
                first, current = False, None   # the task
                continue
            first = False
            found.append(current)
        elif _NOT_SAID.match(line):
            current = None
        elif current is not None and line.strip():
            current[2] = (current[2] + " " + line.strip()).strip()
    return [(number, who, words) for number, who, words in found if words]


def passages(text: str, words=PASSAGE_WORDS) -> list:
    """A chat's .txt as passages: (line number of its first message, text).
    Each is a few messages in a row, 'you: ...' and 'robot: ...', of about
    `words` words. A message far longer than that is cut into several."""
    pieces = []
    for number, who, said in turns(text):
        parts = said.split()
        if len(parts) <= 2 * words:
            pieces.append((number, who, said, len(parts)))
            continue
        for start in range(0, len(parts), words):
            part = parts[start:start + words]
            pieces.append((number, who, " ".join(part), len(part)))
    found, current, count = [], [], 0
    for piece in pieces:
        if current and count + piece[3] > words:
            found.append(current)
            last = current[-1]
            # A short last message is said again, so that an answer is not
            # parted from its question.
            current, count = ([last], last[3]) if last[3] <= OVERLAP_WORDS else ([], 0)
        current.append(piece)
        count += piece[3]
    if current and (not found or current != [found[-1][-1]]):
        found.append(current)
    return [(group[0][0], "\n".join(f"{who}: {said}" for _n, who, said, _c in group))
            for group in found]


# ---- the model's word pieces ------------------------------------------------


def _is_punctuation(char) -> bool:
    code = ord(char)
    if 33 <= code <= 47 or 58 <= code <= 64 or 91 <= code <= 96 or 123 <= code <= 126:
        return True
    return unicodedata.category(char).startswith("P")


def _is_cjk(code) -> bool:
    return (0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF
            or 0x20000 <= code <= 0x2A6DF or 0x2A700 <= code <= 0x2B73F
            or 0x2B740 <= code <= 0x2B81F or 0x2B820 <= code <= 0x2CEAF
            or 0xF900 <= code <= 0xFAFF or 0x2F800 <= code <= 0x2FA1F)


class WordPieces:
    """A text as the model's word pieces: what BERT's own tokenizer does for
    a model with small letters only, written out here so that no package is
    needed for it. `vocabulary` is the model's vocab.txt, a piece a line."""

    def __init__(self, vocabulary):
        self.ids = {piece: number for number, piece in enumerate(vocabulary)}
        self.unknown = self.ids["[UNK]"]
        self.first = self.ids["[CLS]"]
        self.last = self.ids["[SEP]"]

    @staticmethod
    def words(text: str) -> list:
        """Small letters, no accents, every punctuation mark a word of its own."""
        cleaned = []
        for char in text:
            code = ord(char)
            if code == 0 or code == 0xFFFD:
                continue
            if char in "\t\n\r" or unicodedata.category(char) == "Zs":
                cleaned.append(" ")
            elif unicodedata.category(char) in ("Cc", "Cf"):
                continue
            elif _is_cjk(code):
                cleaned.append(f" {char} ")
            else:
                cleaned.append(char)
        found = []
        for word in "".join(cleaned).split():
            word = "".join(char for char in unicodedata.normalize("NFD", word.lower())
                           if unicodedata.category(char) != "Mn")
            piece = ""
            for char in word:
                if _is_punctuation(char):
                    if piece:
                        found.append(piece)
                    found.append(char)
                    piece = ""
                else:
                    piece += char
            if piece:
                found.append(piece)
        return found

    def pieces(self, word: str) -> list:
        """One word as numbers: the longest piece that the vocabulary has,
        then the longest that continues it ('##...'), and so on. A word that
        cannot be made up this way is the one number for 'unknown'."""
        if len(word) > 100:
            return [self.unknown]
        found, start = [], 0
        while start < len(word):
            end = len(word)
            number = None
            while start < end:
                piece = ("##" if start else "") + word[start:end]
                number = self.ids.get(piece)
                if number is not None:
                    break
                end -= 1
            if number is None:
                return [self.unknown]
            found.append(number)
            start = end
        return found

    def encode(self, text: str, limit=MAX_PIECES) -> list:
        numbers = []
        for word in self.words(text):
            numbers.extend(self.pieces(word))
            if len(numbers) >= limit - 2:
                break
        return [self.first] + numbers[:limit - 2] + [self.last]


# ---- by meaning: the model ---------------------------------------------------


def free_mb() -> float:
    """Memory that programs can still have, in MB; a large figure where that
    cannot be read (a PC)."""
    try:
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024
    except (OSError, ValueError, IndexError):
        pass
    return 1e9


def model_problem(folder) -> str:
    """Why passages cannot be found by meaning here, or '' when they can."""
    import importlib.util

    folder = Path(folder)
    missing = [name for name in MODEL_FILES if not (folder / name).is_file()]
    if missing:
        return (f"the model's files are not in {folder} ({', '.join(missing)}): "
                "python -m robot.recall fetch gets them")
    for package in ("numpy", "onnxruntime"):
        if importlib.util.find_spec(package) is None:
            return f"{package} is not installed (requirements-yoloe.txt has it)"
    return ""


class Embedder:
    """The sentence model: texts in, one row of DIMENSIONS numbers out for
    each, of length one, so that the product of two rows says how near their
    meanings are. One thread: a search is a single short text, and indexing
    must leave the other cores to whatever else the robot does."""

    def __init__(self, folder, threads=1):
        import numpy
        import onnxruntime

        folder = Path(folder)
        self.numpy = numpy
        self.pieces = WordPieces((folder / VOCAB_FILE).read_text(encoding="utf-8").splitlines())
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        self.session = onnxruntime.InferenceSession(
            str(folder / MODEL_FILE), options, providers=["CPUExecutionProvider"])
        self.inputs = [entry.name for entry in self.session.get_inputs()]

    def embed(self, texts) -> list:
        """A list of rows, each a list-like of DIMENSIONS floats (float32)."""
        numpy = self.numpy
        rows = []
        for text in texts:
            numbers = numpy.array([self.pieces.encode(text)], dtype=numpy.int64)
            mask = numpy.ones_like(numbers)
            feed = {"input_ids": numbers, "attention_mask": mask,
                    "token_type_ids": numpy.zeros_like(numbers)}
            out = self.session.run(None, {name: feed[name] for name in self.inputs})[0]
            row = out[0].mean(axis=0) if out.ndim == 3 else out[0]
            length = float(numpy.linalg.norm(row)) or 1.0
            rows.append((row / length).astype(numpy.float32))
        return rows


_EMBEDDER = {}


def embedder(folder):
    """The model, loaded once in a program; (None, why) where it cannot be had."""
    folder = Path(folder)
    key = str(folder)
    if key in _EMBEDDER:
        return _EMBEDDER[key], ""
    problem = model_problem(folder)
    if not problem and free_mb() < MIN_FREE_MB:
        problem = f"only {free_mb():.0f} MB of memory are free"
    if problem:
        return None, problem
    try:
        _EMBEDDER[key] = Embedder(folder)
    except Exception as error:  # a broken file, a library that will not load
        return None, f"the model could not be loaded: {' '.join(str(error).split())[:160]}"
    return _EMBEDDER[key], ""


def _blob(row) -> bytes:
    return array("f", [float(value) for value in row]).tobytes()


# ---- the index ----------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chats(
    id INTEGER PRIMARY KEY, stem TEXT UNIQUE NOT NULL, instruction TEXT NOT NULL,
    started TEXT NOT NULL, size INTEGER NOT NULL, mtime REAL NOT NULL);
CREATE TABLE IF NOT EXISTS passages(
    id INTEGER PRIMARY KEY, chat INTEGER NOT NULL, line INTEGER NOT NULL,
    text TEXT NOT NULL, vector BLOB);
CREATE INDEX IF NOT EXISTS passages_chat ON passages(chat);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(text, tokenize='porter unicode61');
CREATE TABLE IF NOT EXISTS facts(name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def damaged(error) -> bool:
    """Whether SQLite says that the index's file is no longer one: a power
    cut in the middle of a write to the card can leave that. By its error's
    number (11 is a damaged file, 26 a file that is no database; what is
    above the lowest eight bits says where), and by its words where the
    error has no number."""
    if not isinstance(error, sqlite3.DatabaseError):
        return False
    number = getattr(error, "sqlite_errorcode", None)
    if number is not None:
        return number & 0xFF in (11, 26)
    text = str(error).lower()
    return "malformed" in text or "not a database" in text


class Index:
    """The index of one data folder's saved chats."""

    def __init__(self, datadir, path=None):
        self.chats_dir = Path(datadir.chats_dir)
        self.folder = Path(datadir.root) / FOLDER
        self.path = Path(path) if path else self.folder / INDEX_FILE
        self._db = None

    # -- the file --

    def _open(self):
        db = sqlite3.connect(str(self.path), timeout=30)
        try:
            # Two programs may write (a search, and the one that indexes after
            # a conversation): with the log beside the file neither waits for
            # the other to have read. NORMAL: the card is not asked to confirm
            # every small write. A power cut can then cost the last of them,
            # which the next look at the chats makes up for.
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.executescript(_SCHEMA)
        except BaseException:
            db.close()
            raise
        return db

    def db(self):
        if self._db is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            try:
                try:
                    self._db = self._open()
                except sqlite3.Error as error:
                    if not damaged(error):
                        raise
                    # Everything in the index was made from the chats, and is
                    # made from them again.
                    self.start_anew()
                    self._db = self._open()
            except sqlite3.Error as error:
                raise RecallUnavailable(
                    f"the index could not be made ({' '.join(str(error).split())[:120]})") from None
        return self._db

    def close(self):
        if self._db is not None:
            self._db.close()
            self._db = None

    def start_anew(self):
        """Put a damaged index aside (one is kept, as `index.sqlite.damaged`):
        the next use makes a new one from the chats."""
        self.close()
        for ending in ("", "-wal", "-shm"):
            path = Path(str(self.path) + ending)
            try:
                if ending:
                    path.unlink()
                else:
                    os.replace(path, str(path) + ".damaged")
            except OSError:
                pass

    # -- keeping it up to date --

    def refresh(self, skip=()) -> dict:
        """Take in the chats that are new or have changed, and drop those
        that are gone. `skip` are names of chats to leave out: the one of
        the run that is asking. Passages come in without their numbers;
        `embed` gives them those. Returns what it did, in counts."""
        db = self.db()
        known = {stem: (number, size, mtime) for number, stem, size, mtime in
                 db.execute("SELECT id, stem, size, mtime FROM chats")}
        seen, done = set(), {"new": 0, "changed": 0, "gone": 0, "passages": 0}
        try:
            files = sorted(self.chats_dir.glob("*.txt"))
        except OSError:
            files = []
        for path in files:
            stem = path.name[:-4]
            if stem in skip:
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            seen.add(stem)
            before = known.get(stem)
            if before and before[1] == stat.st_size and abs(before[2] - stat.st_mtime) < 0.001:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            instruction, started = chat_parts(stem)
            if before:
                self._forget(before[0])
                done["changed"] += 1
            else:
                done["new"] += 1
            when = (started or datetime.fromtimestamp(stat.st_mtime)).strftime("%Y-%m-%d %H:%M:%S")
            chat = db.execute(
                "INSERT INTO chats(stem, instruction, started, size, mtime) VALUES(?,?,?,?,?)",
                (stem, instruction, when, stat.st_size, stat.st_mtime)).lastrowid
            for line, passage in passages(text):
                number = db.execute("INSERT INTO passages(chat, line, text) VALUES(?,?,?)",
                                    (chat, line, passage)).lastrowid
                db.execute("INSERT INTO words(rowid, text) VALUES(?,?)", (number, passage))
                done["passages"] += 1
        for stem, (number, _size, _mtime) in known.items():
            if stem not in seen and stem not in skip:
                self._forget(number)
                done["gone"] += 1
        db.commit()
        return done

    def _forget(self, chat):
        db = self.db()
        db.execute("DELETE FROM words WHERE rowid IN (SELECT id FROM passages WHERE chat=?)",
                   (chat,))
        db.execute("DELETE FROM passages WHERE chat=?", (chat,))
        db.execute("DELETE FROM chats WHERE id=?", (chat,))

    def embed(self, model, seconds=None, pause=None, instructions=None) -> int:
        """Give the passages that have none their numbers, the newest chats
        first, for `seconds` at most. `pause()` is called between passages:
        where it returns true the work stops there. `instructions` are the
        names whose chats' passages are meant, None for all. Returns how many
        it did; what is left is done by a later call."""
        db = self.db()
        self._one_model()
        scope, values = self._of(instructions)
        began, done = time.monotonic(), 0
        while True:
            rows = db.execute(
                "SELECT passages.id, passages.text FROM passages JOIN chats ON chats.id = chat "
                f"WHERE vector IS NULL{scope} ORDER BY chats.started DESC, passages.id LIMIT 16",
                values).fetchall()
            if not rows:
                break
            for number, text in rows:
                numbers = _blob(model.embed([text])[0])
                # Written one by one: the file is another program's to write
                # between two of them (a search while this one works through
                # a long conversation, or the other way round).
                db.execute("UPDATE passages SET vector=? WHERE id=?", (numbers, number))
                db.commit()
                done += 1
                if (seconds is not None and time.monotonic() - began >= seconds) or (
                        pause is not None and pause()):
                    return done
        return done

    def _one_model(self) -> bool:
        """Numbers can only be put beside numbers of the same model. The index
        notes which model made its own (by that file's SHA-256); where the
        program has come to use another, they are dropped here, and `embed`
        makes them anew. True where they were dropped."""
        db = self.db()
        ours = MODEL_FILES[MODEL_FILE][2]
        noted = db.execute("SELECT value FROM facts WHERE name='model'").fetchone()
        if noted is not None and noted[0] == ours:
            return False
        if noted is not None:
            db.execute("UPDATE passages SET vector=NULL")
        db.execute("INSERT OR REPLACE INTO facts(name, value) VALUES('model', ?)", (ours,))
        db.commit()
        return noted is not None

    @staticmethod
    def _of(instructions) -> tuple:
        """The end of a WHERE that keeps to the chats of these instructions,
        and its values. None is every chat, and an empty list is none."""
        if instructions is None:
            return "", []
        names = sorted(set(instructions))
        return f" AND chats.instruction IN ({','.join('?' * len(names))})", names

    def without_numbers(self, instructions=None) -> int:
        """How many passages have no numbers yet: those of the chats of
        `instructions`, or of all where that is None."""
        scope, values = self._of(instructions)
        count, = self.db().execute(
            "SELECT COUNT(*) FROM passages JOIN chats ON chats.id = passages.chat "
            f"WHERE vector IS NULL{scope}", values).fetchone()
        return count

    # -- what is in it --

    def status(self) -> dict:
        db = self.db()
        chats, = db.execute("SELECT COUNT(*) FROM chats").fetchone()
        total, with_numbers = db.execute(
            "SELECT COUNT(*), COUNT(vector) FROM passages").fetchone()
        by = db.execute("SELECT instruction, COUNT(*) FROM chats GROUP BY instruction "
                        "ORDER BY COUNT(*) DESC").fetchall()
        return {"chats": chats, "passages": total, "with_numbers": with_numbers,
                "by_instruction": by,
                "bytes": self.path.stat().st_size if self.path.exists() else 0}

    # -- finding --

    def search(self, query, instructions=None, limit=RESULTS, after=None, before=None,
               model=None, exclude=()) -> list:
        """The passages that fit `query` best, the best first: dicts with
        chat, started, line and text. `instructions` are the names (as file
        names have them) whose chats may be found, None for all. `after` and
        `before` are 'YYYY-MM-DD' days, both included. `exclude` are names
        of chats that are not to be found: the one the question comes from,
        which another program may have taken in meanwhile."""
        db = self.db()
        scope, values = self._of(instructions)
        left_out = sorted(set(exclude))
        if left_out:
            scope += f" AND chats.stem NOT IN ({','.join('?' * len(left_out))})"
            values = values + left_out
        if after:
            scope += " AND chats.started >= ?"
            values = values + [f"{after} 00:00:00"]
        if before:
            scope += " AND chats.started <= ?"
            values = values + [f"{before} 23:59:59"]

        ranked = {}  # passage id -> its merged score

        def merge(numbers):
            # Reciprocal ranks: a passage near the top of either list scores
            # well, one that both lists have scores best.
            for place, number in enumerate(numbers):
                ranked[number] = ranked.get(number, 0.0) + 1.0 / (60 + place)

        asked = word_query(query)
        if asked:
            try:
                merge([number for number, in db.execute(
                    "SELECT passages.id FROM words JOIN passages ON passages.id = words.rowid "
                    "JOIN chats ON chats.id = passages.chat "
                    f"WHERE words MATCH ?{scope} ORDER BY words.rank LIMIT ?",
                    [asked] + values + [CANDIDATES])])
            except sqlite3.Error as error:
                if damaged(error):
                    raise  # for the caller to make the index anew
                # A question the word index cannot read: by meaning alone.
        if model is not None and str(query).strip() and not self._one_model():
            numpy = model.numpy
            asked_numbers = numpy.asarray(model.embed([str(query)])[0], dtype=numpy.float32)
            # Only rows as long as the question's can be put beside it.
            rows = [row for row in db.execute(
                "SELECT passages.id, passages.vector FROM passages "
                f"JOIN chats ON chats.id = passages.chat WHERE vector IS NOT NULL{scope}",
                values) if len(row[1]) == asked_numbers.nbytes]
            if rows:
                matrix = numpy.frombuffer(b"".join(row[1] for row in rows),
                                          dtype=numpy.float32).reshape(len(rows), -1)
                scores = matrix @ asked_numbers
                best = numpy.argsort(-scores, kind="stable")[:CANDIDATES]
                merge([rows[int(place)][0] for place in best])

        found, per_chat = [], {}
        for number in sorted(ranked, key=lambda n: -ranked[n]):
            row = db.execute(
                "SELECT chats.stem, chats.started, passages.line, passages.text FROM passages "
                "JOIN chats ON chats.id = passages.chat WHERE passages.id=?", (number,)).fetchone()
            if row is None:
                continue
            per_chat[row[0]] = per_chat.get(row[0], 0) + 1
            if per_chat[row[0]] > PER_CHAT:
                continue
            found.append({"chat": row[0], "started": row[1], "line": row[2], "text": row[3]})
            if len(found) >= limit:
                break
        return found


def word_query(query) -> str:
    """A question as the word index takes it: its words, any of them, each
    in quotes. The commonest words are left out unless there are no others."""
    words = [word.lower() for word in _WORD.findall(str(query or ""))]
    kept = [word for word in words if word not in _COMMON and len(word) > 1] or words
    seen = []
    for word in kept:
        word = word.replace("'", "")
        if word and word not in seen:
            seen.append(word)
    return " OR ".join(f'"{word}"' for word in seen[:24])


# ---- the tool ------------------------------------------------------------------

# How long a search may spend giving new passages their numbers before it
# answers. What is left is done after the conversation (index_in_background),
# or by a later search.
SEARCH_CATCH_UP = 2.0

SEARCH_CHATS_TOOL = {
    "name": "search_chats",
    "description": (
        "Find passages of your earlier conversations. Every conversation you have had is "
        "kept word for word, and this looks through them for what fits a question, by its "
        "words and by its meaning. It gives back a few short passages, each with the name "
        "and the date of its conversation. Use it when you are asked about something from "
        "an earlier conversation that your memory does not hold, or when a detail has to be "
        "right: what exactly was said, and when. Ask in plain words, as you would ask a "
        "person: \"the name of the neighbour's dog\", \"what we said about the garden shed "
        "in December\". Only conversations held with this memory are looked through, and "
        "not the one you are in. It costs nothing and takes about a second."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "What to look for, in plain words",
            },
            "after": {
                "type": "string",
                "description": "Only conversations from this day on, as YYYY-MM-DD",
            },
            "before": {
                "type": "string",
                "description": "Only conversations up to and including this day, as YYYY-MM-DD",
            },
            "limit": {
                "type": "integer",
                "description": f"How many passages: 1 to {MAX_RESULTS}, {RESULTS} when left out",
            },
        },
        "required": ["query"],
    },
}

_DAY = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


def searched_instructions(datadir, run_settings) -> list:
    """Whose chats a run may find: those of the instructions that use its
    memory, its own among them, as their names stand in file names. No other
    memory's: the default of the plan the owner had built, and not a rule
    they gave."""
    from robot import memory
    from robot.chats import new_chat_name

    names = set(memory.users(datadir, getattr(run_settings, "memory_name", "") or memory.SHARED))
    # The run's own, also where its instruction is not saved with this memory
    # (a chat without an instruction: its files are named as new_chat_name
    # names them).
    names.add(getattr(run_settings, "name", "") or "")
    return sorted({chat_parts(new_chat_name(name))[0] for name in names})


def search_tool(datadir, run_settings, params, current="") -> str:
    """The search_chats tool. `current` is the name of the calling run's own
    chat, which is not searched: the run has it in front of it."""
    if not getattr(run_settings, "memory", False):
        return ("Error: this run has no memory, and only the conversations of a memory can "
                "be searched.")
    query = params.get("query")
    if not isinstance(query, str) or not query.strip():
        return "Error: 'query' must say what to look for."
    days = {}
    for key in ("after", "before"):
        value = params.get(key)
        if value in (None, ""):
            continue
        if not isinstance(value, str) or not _DAY.match(value.strip()):
            return f"Error: '{key}' must be a day as YYYY-MM-DD."
        days[key] = value.strip()
    limit = params.get("limit", RESULTS)
    if isinstance(limit, bool) or not isinstance(limit, int):
        return "Error: 'limit' must be a whole number."
    limit = max(1, min(limit, MAX_RESULTS))

    index = Index(datadir)
    own = {current} if current else ()
    names = searched_instructions(datadir, run_settings)
    try:
        for attempt in (1, 2):
            try:
                index.refresh(skip=own)
                model, why = embedder(index.folder)
                if model is not None:
                    # Only those that this search looks through.
                    index.embed(model, seconds=SEARCH_CATCH_UP, instructions=names)
                found = index.search(query, instructions=names, limit=limit, model=model,
                                     exclude=own, **days)
                left = index.without_numbers(names)
                break
            except sqlite3.Error as error:
                if attempt == 2 or not damaged(error):
                    return f"Error: the search failed ({' '.join(str(error).split())[:160]})."
                index.start_anew()  # and once more, from the chats themselves
    except RecallUnavailable as error:
        return f"Error: the earlier conversations cannot be searched here: {error}."
    finally:
        index.close()
    notes = []
    if model is None:
        notes.append(f"Looked for by its words only, not by its meaning: {why}.")
    elif left:
        notes.append(f"{left} passage{'s' if left != 1 else ''} of these conversations could be "
                     "found by their words only: they have not been taken in by meaning yet.")
    where = ", ".join(f"'{name}'" for name in names)
    if not found:
        return "\n".join([f"Nothing was found for that in the conversations of {where}."] + notes)
    lines = [f"{len(found)} passage{'s' if len(found) != 1 else ''} from earlier conversations "
             f"of {where}, the best fit first. Each conversation is whole in "
             f"{index.chats_dir / 'NAME.txt'}.", "", shown(found)]
    if notes:
        lines += [""] + notes
    return "\n".join(lines)


# ---- after a conversation --------------------------------------------------------


def _lock(folder):
    """The lock of the one program that indexes in the background, or None
    where another has it. Something true that is no file where there are no
    such locks (Windows): nothing is held back there."""
    try:
        import fcntl
    except ImportError:
        return True
    Path(folder).mkdir(parents=True, exist_ok=True)
    handle = open(Path(folder) / "indexing.lock", "a+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def index_in_background(datadir) -> bool:
    """Start a program of its own that brings the index up to date and ends:
    one core, at the lowest priority, so that nothing waits for it. Called
    when a conversation is over. True when one was started. Nothing is
    started where the model's files are not there: the words of new chats are
    taken in by the next search at no cost, and there is nothing else to do."""
    import subprocess

    folder = Path(datadir.root) / FOLDER
    if model_problem(folder):
        return False
    environment = dict(os.environ)
    environment["ROBOT_DATA_DIR"] = str(datadir.root)
    try:
        subprocess.Popen(
            [sys.executable, "-m", "robot.recall", "index", "--background"],
            cwd=str(Path(__file__).resolve().parent.parent), env=environment,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
    except OSError:
        return False
    return True


# ---- the model's files ---------------------------------------------------------


def fetch(folder, say=print) -> bool:
    """Get the model's files into `folder`, each checked against its length
    and, where one is given, its SHA-256. True when both are there."""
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
        if part.stat().st_size != length or (digest and sha.hexdigest() != digest):
            say(f"{name}: what came is not the file expected "
                f"({part.stat().st_size:,} bytes, SHA-256 {sha.hexdigest()}). Left as {part}.")
            return False
        os.replace(part, target)
        say(f"{name}: done (SHA-256 {sha.hexdigest()})")
    return True


# ---- the command line -----------------------------------------------------------


def _when(started) -> str:
    try:
        moment = datetime.strptime(started, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return str(started)
    return f"{moment.strftime('%A')} {moment.day} {moment.strftime('%B %Y, %H:%M')}"


def shown(found) -> str:
    """The passages of a search as text: for the tool, and the command line."""
    lines = []
    for place, entry in enumerate(found, start=1):
        text = entry["text"]
        if len(text) > SHOWN_CHARS:
            text = text[:SHOWN_CHARS].rsplit(" ", 1)[0] + " ..."
        lines.append(f"{place}. {entry['chat']} ({_when(entry['started'])}), from line "
                     f"{entry['line']}:")
        lines.extend("   " + line for line in text.splitlines())
        lines.append("")
    return "\n".join(lines).rstrip()


def main(argv=None) -> int:
    import argparse

    from robot.datastore import DataDir

    parser = argparse.ArgumentParser(
        prog="python -m robot.recall",
        description="Look something up in the saved chats, by word and by meaning.")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("status", help="what is indexed, and whether the model is there")
    index = actions.add_parser("index", help="bring the index up to date")
    index.add_argument("--seconds", type=float, help="give passages their numbers for this "
                                                     "long at most (the rest later)")
    index.add_argument("--words-only", action="store_true", help="leave the model out")
    index.add_argument("--background", action="store_true",
                       help="as a conversation starts it when it is over: at the lowest "
                            "priority, saying nothing, and not beside another one")
    search = actions.add_parser("search", help="find passages")
    search.add_argument("query")
    search.add_argument("--for", dest="instruction", action="append",
                        help="only chats of this instruction (may be given more than once)")
    search.add_argument("--limit", type=int, default=RESULTS)
    search.add_argument("--words-only", action="store_true", help="leave the model out")
    actions.add_parser("fetch", help="get the model's two files into the data folder, once")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass

    datadir = DataDir()
    index = Index(datadir)
    if args.action == "fetch":
        return 0 if fetch(index.folder) else 1
    try:
        if args.action == "status":
            told = index.status()
            print(f"{told['chats']} chats, {told['passages']} passages "
                  f"({told['with_numbers']} with their numbers), "
                  f"{told['bytes'] / 1e6:.1f} MB in {index.path}")
            for name, count in told["by_instruction"]:
                print(f"  {count:5d}  {name}")
            problem = model_problem(index.folder)
            print("By meaning: " + (f"no, {problem}." if problem else "yes, the model is there."))
            return 0
        if args.action == "index" and args.background:
            if hasattr(os, "nice"):
                try:
                    os.nice(19)
                except OSError:
                    pass
            held = _lock(index.folder)
            if held is None:
                return 0  # another one is at it
            for attempt in (1, 2):
                try:
                    index.refresh()
                    model, _why = embedder(index.folder)
                    if model is not None:
                        index.embed(model, seconds=args.seconds or BACKGROUND_SECONDS)
                    break
                except sqlite3.Error as error:
                    if attempt == 2 or not damaged(error):
                        return 1
                    index.start_anew()
            return 0
        model, why = (None, "left out") if args.words_only else embedder(index.folder)
        if args.action == "index":
            began = time.monotonic()
            done = index.refresh()
            print(f"{done['new']} new, {done['changed']} changed, {done['gone']} gone: "
                  f"{done['passages']} passages taken in, {time.monotonic() - began:.1f} s")
            if model is None:
                print(f"No numbers given to passages: {why}.")
            else:
                began = time.monotonic()
                count = index.embed(model, seconds=args.seconds)
                left = index.status()
                print(f"{count} passages given their numbers in {time.monotonic() - began:.1f} s; "
                      f"{left['passages'] - left['with_numbers']} still without")
            return 0
        index.refresh()
        names = None
        if args.instruction:
            from robot.chats import sanitize_filename

            names = [sanitize_filename(" ".join(name.split())) for name in args.instruction]
        found = index.search(args.query, instructions=names, model=model,
                             limit=max(1, min(args.limit, MAX_RESULTS)))
        print(shown(found) or "Nothing found.")
        if model is None and not args.words_only:
            print(f"\n(By word only: {why}.)")
        return 0
    except RecallUnavailable as error:
        print(f"The saved chats cannot be searched here: {error}.")
        return 1
    finally:
        index.close()


if __name__ == "__main__":
    raise SystemExit(main())
