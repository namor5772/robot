"""Measure the head's two servos through the webcam that sits on them.

A servo says nothing of where it stands, and a Claude Code session has no eye
on the bench. But the camera is on the head, so the picture moves when the head
does: this takes frames, compares them, and says by how many degrees the camera
turned between them. It is how the head was tuned on 2026-12-25 and again on
2026-12-26 (docs/claude/head.md has both days), written three times over for
that and kept here since, at the owner's word, so that there is no fourth.

It runs on the Pi, from the checkout, with the Python of its virtual
environment. It needs numpy and Pillow, which requirements-yoloe.txt brings:

    cd ~/robot && .venv/bin/python scripts/head_measure.py COMMAND ... [, COMMAND ...]

Several commands on one line are separated by a comma that stands alone; they
share one opening of the camera. `help` lists the commands.

What moves nothing: help, selftest, status, ref, now, cmp, far, noise, rows,
mode, fov, save, clean. What moves a servo: burst, hold, step, walk, to, tour
(and release lets one go). A session moves no servo unasked (CLAUDE.md).

What it keeps to:

- Every pulse is written by robot.head: move() for a slow move, and
  Board.set_pulse and Board.release for a burst, the first move of a servo
  whose place is not known. Nothing is written past the 500 to 2500
  microseconds any servo is ever sent.
- burst, hold, step and walk have that whole range, PAST THE SERVO'S SAVED
  LIMITS, as `head.sh tune` and `head.sh pulse --wide` have it: they are for
  finding the limits. to and tour go by the saved figures and stay inside.
- A walk that meets something takes the servo back to its last full step, and
  whatever goes wrong in a walk, the servo is let go: it presses against
  nothing.
- It does not start while the watch is on: the watch takes photos with the same
  camera and turns the head by itself. Switching the watch off is the owner's.
- The frames it keeps are photos of the owner's room: they stay in the Pi's
  /tmp, which is memory, and `clean` removes them. None belongs in the repo.

How two frames are compared: by phase correlation, which tells how far what is
in the one lies from where it is in the other, to a fraction of a pixel. With
the camera's focal length that shift is the angle the camera turned. A camera
that looks up and pans shows the pan as a shift to the side and as a turn of
the picture about its middle, and the two together are the true turn, whatever
the things in view are and however near (`mode spin`, or a walk with `spin`).
"""

import io
import json
import math
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the checkout this file is in
from robot import head  # noqa: E402
from robot.datastore import DataDir  # noqa: E402

WORK_ENV = "ROBOT_HEAD_MEASURE_DIR"  # another folder for the frames and the log than this:
WORK = "/tmp/robot-head-measure"  # the Pi's /tmp is memory: nothing of it outlasts a restart
DEVICE = "/dev/video0"
STREAM = (1280, 720)  # what the camera is asked for; halved while it is decoded
W, H = 640, 360  # the frames that are compared
# Degrees the webcam sees from left to right: the figure robot.watch turns a
# place in a photo into an angle with (its VIEW_ACROSS; a test holds the two
# together). Found with this program on 2026-12-26, see docs/claude/head.md.
VIEW_ACROSS = 51.6
FOCAL = (W / 2) / math.tan(math.radians(VIEW_ACROSS / 2))  # in pixels of a frame
US = head.US_PER_COUNT  # one step of the chip, in microseconds
# What move() takes with the whole range: its lowest target is 500 us, and the
# chip's step under that (102, which is 497.8 us) is one too low for it.
MIN_COUNT, MAX_COUNT = head.MIN_COUNT + 1, head.MAX_COUNT
# How far a match must stand out to be believed: 100 to 200 for two frames of
# one view, 6 to 9 for frames that share nothing.
QMIN = 20.0
STILL_WAIT = 4.0  # seconds to wait for two frames in a row that agree: a head that stands still
SPEED = 30.0  # degrees a second for a walk's steps: half of what a move usually has
SHORT = 0.6  # a step that gives less than this part of the usual one is a short step
NOTHING = 0.15  # and one that gives less than this part has not moved at all
WATCH_FLAG = "watch_on"  # the watch's switch in the data folder (robot.watch.FLAG_NAME)
_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,30}")  # what a kept frame may be called


class MeasureError(RuntimeError):
    """What was asked cannot be done; the message says why."""


def say(*parts):
    print(*parts, flush=True)


def work() -> Path:
    """The folder of the frames and the log, made when it is first wanted."""
    folder = Path(os.environ.get(WORK_ENV) or WORK)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def log(kind, **fields):
    """One line of the log: every figure a command found, for working on later."""
    fields.update(kind=kind, at=time.strftime("%H:%M:%S"), focal=round(FOCAL, 1))
    with (work() / "log.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps(fields) + "\n")


def board_health() -> str:
    """The Pi's word on its voltage and its warmth, where it gives one."""
    words = []
    for what in ("get_throttled", "measure_temp"):
        try:
            words.append(subprocess.run(["vcgencmd", what], capture_output=True, text=True,
                                        timeout=5).stdout.strip())
        except (OSError, subprocess.SubprocessError):
            words.append(f"{what}: no answer")
    return ", ".join(words)


# ---- The pictures -----------------------------------------------------------

class Frame:
    """A grey picture of W by H in floats, and its transform once it is wanted."""

    def __init__(self, img):
        self.img = img
        self._spec = None
        self._band = None
        self._band_rows = None

    @property
    def spec(self):
        if self._spec is None:
            self._spec = spectrum(self.img)
        return self._spec


def decode(data) -> "np.ndarray":
    """A JPEG frame of the camera's as a grey picture of W by H."""
    picture = Image.open(io.BytesIO(data))
    picture.draft("L", (W, H))  # a JPEG can be decoded at half its size, which is cheap
    picture = picture.convert("L")
    if picture.size != (W, H):
        picture = picture.resize((W, H), Image.LANCZOS)
    return np.asarray(picture, dtype=np.float32)


def _kept_name(name: str) -> str:
    if not _NAME.fullmatch(name):
        raise MeasureError(f"'{name}' is no name for a kept frame: small letters, digits, - "
                           "and _")
    return name


def keep(name: str, frame: Frame) -> None:
    """Keep a frame under a name: as numbers to compare later, and as a JPEG
    to look at."""
    grey = np.clip(frame.img + 0.5, 0, 255).astype(np.uint8)
    np.save(work() / f"{_kept_name(name)}.npy", grey)
    Image.fromarray(grey).save(work() / f"{name}.jpg", quality=80)


def kept(name: str) -> Frame:
    path = work() / f"{_kept_name(name)}.npy"
    if not path.exists():
        raise MeasureError(f"no frame was kept as '{name}' (ref {name} keeps one)")
    return Frame(np.load(path).astype(np.float32))


class Frames:
    """Whole JPEG frames out of the bytes of an MJPG stream, as they come. A
    frame begins where a JPEG begins and runs to where the next one does, so
    each is known to be whole once its successor has begun."""

    MARK = b"\xff\xd8\xff"

    def __init__(self):
        self.buffer = bytearray()

    def feed(self, chunk: bytes) -> list:
        """Take more bytes of the stream; the frames they completed."""
        self.buffer += chunk
        whole = []
        while True:
            first = self.buffer.find(self.MARK)
            if first < 0:
                del self.buffer[:max(0, len(self.buffer) - 2)]  # a mark may be half here
                return whole
            following = self.buffer.find(self.MARK, first + 3)
            if following < 0:
                del self.buffer[:first]
                return whole
            whole.append(bytes(self.buffer[first:following]))
            del self.buffer[:following]


class Camera:
    """The webcam as a stream that stays open: v4l2-ctl writes its MJPG frames
    into a pipe, and a thread keeps the newest whole one. A frame then costs a
    fifth of a second, where a photo taken for itself costs over a second."""

    def __init__(self, width=STREAM[0], height=STREAM[1]):
        self.cond = threading.Condition()
        self.seq = 0
        self.data = None
        self.dead = None
        self.errors_path = work() / "v4l2.err"
        self.errors = self.errors_path.open("wb")
        try:
            self.proc = subprocess.Popen(
                ["v4l2-ctl", "-d", DEVICE,
                 f"--set-fmt-video=width={width},height={height},pixelformat=MJPG",
                 "--stream-mmap", "--stream-to=-"],
                stdout=subprocess.PIPE, stderr=self.errors)
        except OSError as error:
            self.errors.close()
            raise MeasureError(f"v4l2-ctl could not be started: {error}") from None
        threading.Thread(target=self._pump, daemon=True).start()
        try:
            self.fresh(36, timeout=12)  # a good second for the exposure to settle
        except BaseException:
            self.close()
            raise

    def _pump(self):
        frames, fd = Frames(), self.proc.stdout.fileno()
        while True:
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                with self.cond:
                    self.dead = "the camera's stream ended"
                    self.cond.notify_all()
                return
            for frame in frames.feed(chunk):
                with self.cond:
                    self.seq += 1
                    self.data = frame
                    self.cond.notify_all()

    def fresh(self, skip=3, timeout=6.0):
        """The picture of a frame that began after this was asked: the
        `skip`th whole frame from now."""
        with self.cond:
            wanted = self.seq + skip
            end = time.monotonic() + timeout
            while self.seq < wanted:
                if self.dead:
                    raise MeasureError(f"{self.dead}: {self._said()}")
                left = end - time.monotonic()
                if left <= 0:
                    raise MeasureError(f"the camera sends no frames: {self._said()}")
                self.cond.wait(left)
            data = self.data
        return decode(data)

    def _said(self) -> str:
        try:
            said = self.errors_path.read_text(errors="replace")[-400:].strip()
        except OSError:
            said = ""
        return said or "v4l2-ctl said nothing (is another program using the camera?)"

    def close(self):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.errors.close()


def open_camera() -> Camera:
    """The camera, opened. The tests put a stand-in here."""
    return Camera()


_weights = {}


def weights(shape):
    """The window laid over a picture before its transform, so that its edges
    count for nothing, and the band of frequencies a match is looked for in:
    not the slow ones (light that changes across the picture) and not the
    fastest (noise)."""
    if shape not in _weights:
        h, w = shape
        window = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
        fy = np.fft.fftfreq(h)[:, None]
        fx = np.fft.rfftfreq(w)[None, :]
        r2 = fx * fx + fy * fy
        band = np.exp(-r2 / (2 * 0.12 ** 2)) * (1 - np.exp(-r2 / (2 * 0.008 ** 2)))
        _weights[shape] = (window, band.astype(np.float32))
    return _weights[shape]


def spectrum(img):
    window, _ = weights(img.shape)
    return np.fft.rfft2((img - img.mean()) * window)


def _between(before, peak, after) -> float:
    """Where the top of a peak lies between its two neighbours, -0.5 to 0.5."""
    if min(before, peak, after) > 0:
        before, peak, after = math.log(before), math.log(peak), math.log(after)
    bend = before - 2 * peak + after
    if bend >= 0:
        return 0.0
    return min(max(0.5 * (before - after) / bend, -0.5), 0.5)


def pcorr(spec_a, spec_b, shape):
    """Phase correlation: (dx, dy, quality). What is at x, y in a is at x + dx,
    y + dy in b. The quality is how far the match stands out of everything
    else, in units of that everything's spread."""
    _, band = weights(shape)
    cross = spec_b * np.conj(spec_a)
    size = np.abs(cross)
    cross = cross / np.maximum(size, 1e-9 * float(size.max()) + 1e-30)
    surface = np.fft.irfft2(cross * band, s=shape)
    h, w = shape
    py, px = np.unravel_index(int(np.argmax(surface)), surface.shape)
    peak = float(surface[py, px])
    quality = (peak - float(surface.mean())) / (float(surface.std()) + 1e-12)
    dy = py + _between(float(surface[(py - 1) % h, px]), peak, float(surface[(py + 1) % h, px]))
    dx = px + _between(float(surface[py, (px - 1) % w]), peak, float(surface[py, (px + 1) % w]))
    if dy > h / 2:
        dy -= h
    if dx > w / 2:
        dx -= w
    return dx, dy, quality


# The rows of a frame that are matched: all of them, unless `rows` says
# otherwise. And what a frame is measured with: measure(), or measure_spin()
# where the picture also turns about its middle.
ROWS = [0, H]
MEASURE = []


def reset() -> None:
    """Every setting as the program starts with it."""
    ROWS[:] = [0, H]
    MEASURE[:] = [measure]


def band(frame: Frame) -> Frame:
    """The rows of a frame that are matched, as a Frame of their own: all of
    it, or a strip of it where something in the rest of the picture moves. On
    2026-12-26 somebody sat in a chair in the middle of the view, and the top
    96 rows, bookshelves above their head, were matched alone.

    What a strip does to the figures: it follows no more than a degree or two
    up or down, and a turn of the camera to the side shows in it as a turn of
    the picture as well (0.2 degrees for each degree of pan in the top 96
    rows), because the strip lies above the picture's middle."""
    rows = tuple(ROWS)
    if rows == (0, H):
        return frame
    if frame._band_rows != rows:
        frame._band = Frame(np.ascontiguousarray(frame.img[rows[0]:rows[1]]))
        frame._band_rows = rows
    return frame._band


def measure(a: Frame, b: Frame) -> dict:
    """How the camera turned between frame a and frame b: degrees to the right
    and degrees up, and how far the picture turned about its middle. First the
    whole frames. Then a part of each, the two parts as far from the middle as
    each other on opposite sides: the angle between them is exact for a camera
    that turns about itself, where the shift of the whole is not."""
    a, b = band(a), band(b)
    h = a.img.shape[0]
    dx, dy, q = pcorr(a.spec, b.spec, (h, W))
    seen = {"dx": dx, "dy": dy, "q": q, "q2": 0.0, "fine": False, "ok": q >= QMIN}
    cx = (W - 1) / 2
    mid = (h - 1) / 2  # the middle row of what is matched
    cy = (H - 1) / 2 - ROWS[0]  # the row the camera looks along, counted in it
    xa, xb = -dx / 2, dx / 2
    ya, yb = mid - dy / 2 - cy, mid + dy / 2 - cy
    if seen["ok"]:
        ww = int(min(W - abs(dx) - 16, 448)) // 16 * 16
        wh = int(min(h - abs(dy) - 16, 288)) // 16 * 16
        if ww >= 128 and wh >= 64:
            ax0 = int(round(cx - dx / 2 - (ww - 1) / 2))
            ay0 = int(round(mid - dy / 2 - (wh - 1) / 2))
            bx0, by0 = ax0 + int(round(dx)), ay0 + int(round(dy))
            inside = (min(ax0, ay0, bx0, by0) >= 0 and max(ax0, bx0) + ww <= W
                      and max(ay0, by0) + wh <= h)
            if inside:
                part_a = a.img[ay0:ay0 + wh, ax0:ax0 + ww]
                part_b = b.img[by0:by0 + wh, bx0:bx0 + ww]
                ex, ey, q2 = pcorr(spectrum(part_a), spectrum(part_b), (wh, ww))
                seen["q2"] = q2
                if q2 >= QMIN and abs(ex) < 4 and abs(ey) < 4:
                    xa = ax0 + (ww - 1) / 2 - cx
                    xb = bx0 + (ww - 1) / 2 + ex - cx
                    ya = ay0 + (wh - 1) / 2 - cy
                    yb = by0 + (wh - 1) / 2 + ey - cy
                    seen["fine"] = True
    # What moves to the left in the picture, the camera turned right of; what
    # moves down, it turned up from.
    seen["right"] = math.degrees(math.atan(xa / FOCAL) - math.atan(xb / FOCAL))
    seen["up"] = math.degrees(math.atan(yb / FOCAL) - math.atan(ya / FOCAL))
    seen.update(xa=xa, xb=xb, ya=ya, yb=yb)
    seen["roll"] = turned_about(a, b, dx, dy) if seen["ok"] else None
    return seen


def turned_about(a: Frame, b: Frame, dx: float, dy: float):
    """How far the picture turned about its own middle between a and b, in
    degrees, clockwise as it is seen: a part to the left of the middle and one
    to the right, and how much further down the right one moved, over the
    distance between them. None where it cannot be told. It is counted from
    pixels alone, with no focal length in it. `a` and `b` are what measure()
    matched: frames, or strips of them.

    Good to a few per cent for a turn of up to a degree or so, and by how much
    fine detail the picture has: 1.01 for a true 1.00 on a picture with detail
    four pixels across, 0.90 on one twice as smooth, where the edge of the part
    itself, which does not turn, weighs more. measure_spin() has no such lean:
    it turns the picture back until it fits."""
    h = a.img.shape[0]
    cx, cy = (W - 1) / 2, (h - 1) / 2
    half, ww = 144, 192
    wh = int(min(h - abs(dy) - 16, 288)) // 16 * 16
    if abs(dx) > 150 or wh < 64:
        return None
    ay0 = int(round(cy - dy / 2 - (wh - 1) / 2))
    by0 = ay0 + int(round(dy))
    moved = []
    for side in (-1, 1):
        ax0 = int(round(cx - dx / 2 + side * half - (ww - 1) / 2))
        bx0 = ax0 + int(round(dx))
        if min(ax0, bx0, ay0, by0) < 0 or max(ax0, bx0) + ww > W or max(ay0, by0) + wh > h:
            return None
        ex, ey, q = pcorr(spectrum(a.img[ay0:ay0 + wh, ax0:ax0 + ww]),
                          spectrum(b.img[by0:by0 + wh, bx0:bx0 + ww]), (wh, ww))
        if q < QMIN:
            return None
        moved.append((ex, ey))
    (exl, eyl), (exr, eyr) = moved
    return math.degrees(math.atan2(eyr - eyl, 2 * half + exr - exl))


SPIN_CROP = (slice(28, 332), slice(80, 560))  # the part of a frame that a turn leaves whole


def turned_back(frame: Frame, degrees: float) -> Frame:
    """The frame with its picture turned counter-clockwise about its middle."""
    picture = Image.fromarray(frame.img).rotate(degrees, resample=Image.BICUBIC)
    return Frame(np.asarray(picture, dtype=np.float32))


def measure_spin(a: Frame, b: Frame, reach: int = 13) -> dict:
    """As measure(), for frames between which the picture also turned about
    its middle by up to `reach` degrees, as it does when the camera looks up
    and pans: b is turned back by every whole degree and then by quarters, the
    turn that fits best is taken, and measure() tells the rest. Always on
    whole frames: a strip has too little of a turned picture in it."""
    part_a = spectrum(np.ascontiguousarray(a.img[SPIN_CROP]))
    shape = part_a.shape[0], (part_a.shape[1] - 1) * 2

    def fits(degrees):
        back = b if degrees == 0 else turned_back(b, degrees)
        return pcorr(part_a, spectrum(np.ascontiguousarray(back.img[SPIN_CROP])), shape)[2]

    scores = {float(whole): fits(whole) for whole in range(-reach, reach + 1)}
    whole = max(scores, key=scores.get)
    near = {whole + part: fits(whole + part) for part in (-0.5, -0.25, 0.25, 0.5)}
    near[whole] = scores[whole]
    best = max(near, key=near.get)
    lower, upper = near.get(best - 0.25), near.get(best + 0.25)
    if lower is not None and upper is not None:
        bend = lower - 2 * near[best] + upper
        if bend < 0:
            best += 0.25 * 0.5 * (lower - upper) / bend
    rows, ROWS[:] = list(ROWS), [0, H]
    try:
        seen = measure(a, turned_back(b, best) if best else b)
    finally:
        ROWS[:] = rows
    left = seen["roll"]  # what the two sides still show, where both can be told
    seen["spin"], seen["roll_from"] = best, "fit" if left is None else "sides"
    if seen["ok"]:
        seen["roll"] = best + (left or 0.0)
    return seen


MEASURE.append(measure)


def far_apart(a: Frame, b: Frame) -> list:
    """Two frames too far apart for their whole pictures to match: a part at
    one side of a against the part as far to the other side of b, for every
    distance from the middle. The matches found, best first: (quality, degrees
    b is to the right of a, degrees up, pixels from the middle). It sees a
    view coming from 40 degrees away."""
    found = []
    a, b = band(a), band(b)
    h = a.img.shape[0]
    edge = min(36, h // 8)
    cx = (W - 1) / 2
    for off in range(80, 257, 8):
        ww = min(2 * (W // 2 - off), 224) // 16 * 16
        for side in (-1, 1):  # where the part of a lies: left (-1) or right (+1) of its middle
            ax0 = int(round(cx + side * off - (ww - 1) / 2))
            bx0 = int(round(cx - side * off - (ww - 1) / 2))
            part_a = a.img[edge:h - edge, ax0:ax0 + ww]
            part_b = b.img[edge:h - edge, bx0:bx0 + ww]
            ex, ey, q = pcorr(spectrum(part_a), spectrum(part_b), (h - 2 * edge, ww))
            if q >= QMIN and abs(ex) < ww / 4:
                xa = ax0 + (ww - 1) / 2 - cx
                xb = bx0 + (ww - 1) / 2 + ex - cx
                right = math.degrees(math.atan(xa / FOCAL) - math.atan(xb / FOCAL))
                up = math.degrees(2 * math.atan(ey / 2 / FOCAL))
                found.append((q, right, up, off))
    return sorted(found, reverse=True)


def told(seen: dict) -> str:
    """What a measurement found, in a line."""
    if not seen["ok"]:
        return f"NO MATCH (stands out by {seen['q']:.1f})"
    roll = "" if seen.get("roll") is None else f"  roll {seen['roll']:+6.2f}"
    return (f"right {seen['right']:+7.2f}  up {seen['up']:+7.2f}{roll}  "
            f"(q {seen['q']:.0f}/{seen['q2']:.0f}{'' if seen['fine'] else ' coarse'})")


def grab(cam, timeout: float = None):
    """A frame of a head that stands still: two in a row that agree to 0.15 of
    a pixel. The two laid over each other, and whether they agreed in time."""
    before = Frame(cam.fresh(3))
    end = time.monotonic() + (STILL_WAIT if timeout is None else timeout)
    while True:
        now = Frame(cam.fresh(2))
        dx, dy, q = pcorr(band(before).spec, band(now).spec, band(now).img.shape)
        if abs(dx) < 0.15 and abs(dy) < 0.15 and q >= QMIN:
            return Frame((before.img + now.img) / 2), True
        if time.monotonic() > end:
            return now, False
        before = now


def seen_between(cam, before: Frame, how=None, tries: int = 3):
    """A new frame and what it shows against `before`; taken again, up to
    three times, where nothing can be told."""
    how = how or MEASURE[0]
    for _ in range(tries):
        now, still = grab(cam)
        seen = how(before, now)
        if seen["ok"]:
            break
    seen["still"] = still
    return now, seen


# ---- The servos -------------------------------------------------------------

def wide(name: str) -> "head.Servo":
    """The servo with the whole range any servo is sent, and held after a
    move: as `head.sh tune` and `pulse --wide` have it, for finding its
    limits."""
    return replace(head.find_servo(name), min_us=head.HARD_MIN_US, max_us=head.HARD_MAX_US,
                   hold=True)


def along(name: str, seen: dict) -> float:
    """The part of what was seen that the servo's own move makes."""
    return seen["right"] if name == head.PAN else seen["up"]


def watch_is_on() -> bool:
    try:
        return (DataDir().root / WATCH_FLAG).exists()
    except OSError:
        return False


def cmd_status(camera):
    """The chip, and where each servo stands. Moves nothing."""
    with head.open_bus() as bus:
        board = head.Board(bus)
        mode1, prescale = board.state()
        say(f"chip: MODE1 {mode1:#04x}, prescaler {prescale}"
            + (" (asleep)" if mode1 & head.SLEEP else " (awake)"))
        board.wake()
        servos = list(head.saved_servos().values()) or [head.find_servo(head.PAN),
                                                        head.find_servo(head.TILT)]
        for servo in servos:
            say(" ", head.describe(servo, *head.where(board, servo)))
    say("the watch is ON: this program leaves the camera and the servos alone until it is off"
        if watch_is_on() else "the watch is off")


def cmd_ref(camera, name):
    """ref NAME: keep a frame of the view as it is now."""
    frame, still = grab(camera())
    keep(name, frame)
    say(f"kept as {name}" + ("" if still else " (the picture was NOT still)")
        + f"; mean grey {frame.img.mean():.0f}, contrast {frame.img.std():.0f}")


def cmd_now(camera, name):
    """now NAME: the view as it is now against a kept frame."""
    frame, still = grab(camera())
    seen = MEASURE[0](kept(name), frame)
    say(f"the view against {name}: {told(seen)}" + ("" if still else " (NOT still)"))
    log("now", ref=name, **seen)


def cmd_cmp(camera, first, second):
    """cmp A B: kept frame B against kept frame A."""
    say(f"{second} against {first}: {told(MEASURE[0](kept(first), kept(second)))}")


def cmd_far(camera, first, second):
    """far A B: where two kept frames overlap that are too far apart to match whole."""
    found = far_apart(kept(first), kept(second))
    if not found:
        say(f"{second} against {first}: no part of the one is found in the other")
    for q, right, up, off in found[:6]:
        say(f"{second} against {first}: right {right:+.1f}, up {up:+.1f} "
            f"(stands out by {q:.0f}, parts {off} px from the middle)")


def cmd_noise(camera, name):
    """noise NAME: how far a match stands out for frames that share nothing
    (the kept frame against itself upside down)."""
    frame = kept(name)
    seen = measure(frame, Frame(frame.img[::-1, ::-1].copy()))
    say(f"{name} against itself upside down: stands out by {seen['q']:.1f}")


def cmd_rows(camera, top, bottom):
    """rows TOP BOTTOM: the rows of a frame that the commands after this one
    match (`rows 0 96` is the top strip, `rows 0 360` all of it again)."""
    try:
        top, bottom = int(top), int(bottom)
    except ValueError:
        raise MeasureError("rows takes two whole numbers") from None
    if not (0 <= top < bottom <= H and bottom - top >= 80):
        raise MeasureError(f"rows: a strip of at least 80 rows inside 0 to {H}")
    ROWS[:] = [top, bottom]
    say(f"matching rows {top} to {bottom} of {H}")


def cmd_mode(camera, which):
    """mode plain | spin: what the commands after this one measure with.
    `spin` where the picture also turns about its middle: pan, with the camera
    looking up."""
    if which not in ("plain", "spin"):
        raise MeasureError("mode is plain or spin")
    MEASURE[:] = [measure_spin if which == "spin" else measure]
    say(f"measuring {which}")


def cmd_burst(camera, name, us, seconds="0.06"):
    """burst SERVO US [SECONDS]: the pulse on for a moment and off again, the
    first move of a servo whose place is not known. NOT a small move: the chip
    takes a change at the end of a pulse's period, so 0.05 s is two pulses or
    three and 0.06 s is three; two are ignored, and after three the servo goes
    on with the move at full speed when the pulses have stopped (114 degrees
    on one burst, 2026-12-26). Give it a pulse the servo can reach with
    nothing in its way."""
    cam = camera()
    servo = wide(name)
    before, _ = grab(cam)
    with head.open_bus() as bus:
        board = head.ready_board(bus)
        made = board.set_pulse(servo.channel, _number(us, "a pulse in microseconds"))
        time.sleep(_number(seconds, "seconds"))
        board.release(servo.channel)
    head.remember({servo.channel: made})
    time.sleep(0.4)
    now, seen = seen_between(cam, before)
    say(f"burst of {float(seconds):.2f} s at {made:.1f} us on {name}: {told(seen)}")
    log("burst", servo=name, us=made, seconds=float(seconds), **seen)


def cmd_hold(camera, name):
    """hold SERVO: send again, and go on sending, the pulse the chip has for
    the servo. After bursts that no longer move it, it stands there already."""
    cam = camera()
    servo = wide(name)
    before, _ = grab(cam)
    with head.open_bus() as bus:
        board = head.ready_board(bus)
        us, held = board.pulse(servo.channel)
        if us is None:
            raise MeasureError(f"the chip has no pulse for {name}: burst first")
        made = board.set_pulse(servo.channel, us)
    head.remember({servo.channel: made})
    time.sleep(0.5)
    now, seen = seen_between(cam, before)
    say(f"{name} held at {made:.1f} us (it was {'held' if held else 'let go'}): {told(seen)}")
    log("hold", servo=name, us=made, **seen)


def cmd_release(camera, *names):
    """release [SERVO ...]: stop holding the servos named, or both."""
    with head.open_bus() as bus:
        board = head.ready_board(bus)
        for name in names or (head.PAN, head.TILT):
            servo = wide(name)
            board.release(servo.channel)
            say(" ", head.describe(servo, *head.where(board, servo)))


def _number(text, what: str) -> float:
    try:
        return float(text)
    except (TypeError, ValueError):
        raise MeasureError(f"'{text}' is not {what}") from None


def cmd_walk(camera, name, target_us, step_us="48.8", speed=str(SPEED), seek="-", check="stop"):
    """walk SERVO US [STEP_US] [SPEED] [FRAME|-] [stop|free|spin]: from where
    the servo is held to the pulse US in equal steps, a frame after each, with
    the whole range any servo is sent.

    stop (as it comes): the walk ends where the view no longer follows the
    pulses, and the servo goes back to its last full step. These servos stick
    for a step and catch up on the next, so one short step is only noted; the
    walk ends on a step that gives next to nothing or goes the wrong way, or
    on two short ones in a row. It also ends, and goes back, where two frames
    share nothing to tell from (BLIND). Steps of 49 us are what the rule is
    made for: steps of 24 us and less are no larger than the servos' own play.

    free: over a way already walked and found free. No step ends the walk, and
    one that cannot be told is left out of the sums.

    spin: free, and measured with the picture's turn (see mode).

    With FRAME, a kept frame, the walk also ends where the view is that
    frame's again, and says on the way when it comes into sight."""
    cam = camera()
    servo = wide(name)
    speed = _number(speed, "a speed in degrees a second")
    if check not in ("stop", "free", "spin"):
        raise MeasureError("a walk is stop, free or spin")
    sought = kept(seek) if seek not in ("", "-") else None
    free = check != "stop"
    how = measure_spin if check == "spin" else MEASURE[0]
    missed = 0
    with head.open_bus() as bus:
        board = head.ready_board(bus)
        us, held = board.pulse(servo.channel)
        if us is None or not held:
            raise MeasureError(f"{name} is not held at a pulse the chip knows: burst and hold "
                               "it first")
        count = round(us / US)
        target = min(max(round(_number(target_us, "a pulse in microseconds") / US), MIN_COUNT),
                     MAX_COUNT)
        size = max(1, round(abs(_number(step_us, "a step in microseconds")) / US))
        way = 1 if target > count else -1
        start_us = count * US
        before, _ = grab(cam)
        earlier, earlier_seen = None, None
        full, full_sign, total, first, ended = [], 0, [0.0, 0.0], True, "arrived"
        last_off, short_now = None, False
        rolled, whole, rolls_missed = 0.0, 0.0, 0
        say(f"walk {name} from {start_us:.1f} to {target * US:.1f} us in steps of "
            f"{size * US:.1f} us at {speed:g} deg/s")
        try:
            while count != target:
                nxt = count + way * min(size, abs(target - count))
                part = abs(nxt - count) / size
                # The usual step: the saved figure, until three steps of this
                # walk say better.
                usual = (statistics.median(full) if len(full) >= 3
                         else size * US / abs(servo.scale_for(servo.degrees_of(nxt * US)))) * part
                head.move(board, {servo: nxt * US}, speed)
                now, seen = seen_between(cam, before, how)
                if not seen["ok"] and free:
                    say(f"  {nxt * US:7.1f} us  {told(seen)}: left out")
                    log("step_missed", servo=name, frm=count * US, to=nxt * US)
                    missed += 1
                    earlier, before, count, first = None, now, nxt, False
                    continue
                if not seen["ok"]:
                    head.move(board, {servo: count * US}, speed)
                    ended = (f"BLIND at {nxt * US:.1f} us: nothing to tell from "
                             f"(stands out by {seen['q']:.1f}); back at {count * US:.1f}")
                    keep(f"blind_{name}", now)
                    break
                turned = along(name, seen)
                bar = NOTHING if first else SHORT
                was_short, short_now = short_now, False
                if not free and (abs(turned) < bar * usual
                                 or (full and turned * full_sign < 0)):
                    again, seen2 = seen_between(cam, before, how)
                    turned2 = along(name, seen2)
                    short_now = seen2["ok"] and (abs(turned2) < bar * usual
                                                 or (full and turned2 * full_sign < 0))
                    ends = short_now and (was_short or abs(turned2) < NOTHING * usual
                                          or (full and turned2 * full_sign < 0))
                    if short_now and not ends:
                        say(f"  {nxt * US:7.1f} us  a short step ({turned2:+.2f} where "
                            f"{usual:.2f} is usual): noted, the walk goes on")
                    if ends:
                        keep(f"stop_{name}", again)
                        head.move(board, {servo: count * US}, speed)
                        back, seen3 = seen_between(cam, before, how)
                        ended = (f"STOP: the step {count * US:.1f} -> {nxt * US:.1f} us gave "
                                 f"{turned2:+.2f} deg where {usual:.2f} is usual; back at "
                                 f"{count * US:.1f} us, the view {told(seen3)} from there")
                        log("stop", servo=name, last_full=count * US, tried=nxt * US,
                            turned=turned2, usual=usual)
                        break
                    if seen2["ok"]:
                        now, seen, turned = again, seen2, turned2
                check_said = ""
                if earlier is not None and how is measure:
                    # The same two steps in one: what the chain of them should add up to.
                    both = measure(earlier, now)
                    if both["ok"]:
                        gap = along(name, both) - along(name, earlier_seen) - turned
                        check_said = f"  chk {gap:+.2f}"
                total[0] += seen["right"]
                total[1] += seen["up"]
                if seen["roll"] is None:
                    rolls_missed += 1
                    whole += abs(seen["right"])
                else:
                    rolled += seen["roll"]
                    whole += math.hypot(seen["right"], seen["roll"])
                if not first or abs(turned) > 0.8 * usual:
                    if not full:
                        full_sign = 1 if turned > 0 else -1
                    full.append(abs(turned) / part)
                say(f"  {nxt * US:7.1f} us  {told(seen)}  sum right {total[0]:+7.2f} "
                    f"up {total[1]:+7.2f}{check_said}{'' if seen['still'] else '  NOT STILL'}")
                log("step", servo=name, frm=count * US, to=nxt * US, first=first,
                    sum_right=total[0], sum_up=total[1], **seen)
                earlier, earlier_seen = before, seen
                before, count, first = now, nxt, False
                if sought is not None:
                    direct = measure(sought, now)
                    if direct["ok"]:
                        off = along(name, direct)
                        say(f"           against {seek}: {told(direct)}")
                        log("against", servo=name, us=count * US, ref=seek, **direct)
                        if abs(off) < 0.5 * abs(turned) or (last_off is not None
                                                             and off * last_off < 0):
                            ended = f"FOUND {seek}: the view against it is {told(direct)}"
                            break
                        last_off = off
                    else:
                        sight = far_apart(sought, now)
                        if sight:
                            say(f"           {seek} in sight: this view is right "
                                f"{sight[0][1]:+.1f}, up {sight[0][2]:+.1f} of it "
                                f"(stands out by {sight[0][0]:.0f})")
        except BaseException:
            board.release(servo.channel)  # whatever went wrong, press against nothing
            say(f"  {name} let go after an error")
            raise
        us_now, _ = board.pulse(servo.channel)
        say(f"walk ended ({ended}): {name} at {us_now:.1f} us; from {start_us:.1f} us the view "
            f"turned right {total[0]:+.2f}, up {total[1]:+.2f}"
            + (f"; {missed} steps could not be told and are left out" if missed else ""))
        if full:
            mean = statistics.mean(full)
            scale = f"{size * US / mean:.2f} us a degree" if mean else "the view did not move"
            say(f"  full steps: {len(full)}, {mean:.2f} deg each on average ({scale}), from "
                f"{min(full):.2f} to {max(full):.2f}")
        if name == head.PAN and total[0]:
            say(f"  the picture turned about its middle by {rolled:+.2f} in all "
                f"({rolls_missed} steps not told): the camera looks "
                f"{math.degrees(math.atan(rolled / total[0])):+.1f} deg above the plane pan turns "
                f"in, and pan itself turned {whole:.2f} deg")
        log("walk", servo=name, frm=start_us, to=us_now, sum_right=total[0], sum_up=total[1],
            ended=ended)


def cmd_step(camera, name, delta_us, speed=str(SPEED)):
    """step SERVO US [SPEED]: one slow step of so many microseconds from where
    the servo is held (-24.4 for a shorter pulse)."""
    with head.open_bus() as bus:
        us, _ = head.ready_board(bus).pulse(wide(name).channel)
    if us is None:
        raise MeasureError(f"the chip has no pulse for {name}: burst first")
    delta = _number(delta_us, "a step in microseconds")
    cmd_walk(camera, name, str(us + delta), str(abs(delta)), speed)


def cmd_to(camera, name, angle, speed=str(head.DEFAULT_SPEED)):
    """to SERVO DEGREES [SPEED]: the program's own `to`, the servo as it is
    saved, to an angle inside its limits."""
    for line in head.turn(name, _number(angle, "an angle in degrees"), False,
                          _number(speed, "a speed in degrees a second")):
        say(" ", line)


def cmd_tour(camera, name, *angles):
    """tour SERVO DEGREES ...: the servo as it is saved, sent to each angle in
    turn with the program's own `to`, and what was asked against what the
    camera saw. Steps of 10 degrees for pan and 5 for tilt can be followed.
    For pan in true degrees: the camera tilted up first, and `mode spin`."""
    cam = camera()
    asked = [_number(angle, "an angle in degrees") for angle in angles]
    before, _ = grab(cam)
    with head.open_bus() as bus:
        board = head.ready_board(bus)
        servo = head.find_servo(name)
        us = head.where(board, servo)[0]
    if us is None:
        raise MeasureError(f"where {name} stands is not known: send it somewhere first")
    was = servo.degrees_of(us)
    total = [0.0, 0.0]
    say(f"tour of {name}, from {was:+.1f} degrees by its saved figures")
    for angle in asked:
        lines = head.turn(name, angle)
        time.sleep(0.2)
        now, seen = seen_between(cam, before)
        if not seen["ok"]:
            say(f"  asked {angle:+6.1f}: {told(seen)}; the tour ends")
            break
        if MEASURE[0] is measure_spin and name == head.PAN and seen.get("roll") is not None:
            # Looking up, a pan is a shift and a turn of the picture together.
            lead = seen["roll"] if abs(seen["roll"]) > abs(seen["right"]) else seen["right"]
            total[0] += math.copysign(math.hypot(seen["right"], seen["roll"]), lead)
        else:
            total[0] += seen["right"]
        total[1] += seen["up"]
        seen_at = was + (total[0] if name == head.PAN else total[1])
        say(f"  asked {angle:+6.1f}  seen {seen_at:+7.2f}  (off {seen_at - angle:+5.2f})"
            f"  other axis {total[1] if name == head.PAN else total[0]:+5.2f}  {lines[0]}")
        log("tour", servo=name, asked=angle, seen=seen_at, **seen)
        before = now


def cmd_save(camera, name, centre, scale, low, high, below=None):
    """save SERVO CENTRE_US US_PER_DEGREE MIN_US MAX_US [US_PER_DEGREE_BELOW]:
    write a servo's figures with the program's own save_servo. Its channel,
    and whether it is held after a move, stay as they are saved. The last
    figure, where it is given, is the scale for the angles below 0. Moves
    nothing (`head.sh tune` moves the servo to every figure typed into it)."""
    old = head.find_servo(name)
    entry = {"channel": old.channel, "centre_us": _number(centre, "a pulse"),
             "us_per_degree": _number(scale, "a scale"), "min_us": _number(low, "a pulse"),
             "max_us": _number(high, "a pulse"), "hold": old.hold}
    if below is not None:
        entry["us_per_degree_below"] = _number(below, "a scale")
    new = head._servo_from(old.name, entry)  # as the program reads an entry of its file
    if new is None:
        raise MeasureError(f"not figures the program would read: {entry}")
    head.save_servo(new)
    lowest, highest = new.limits()
    second = ("" if new.us_per_degree_below is None
              else f" ({new.us_per_degree_below:+.3f} below 0)")
    say(f"saved {name}: channel {new.channel}, centre {new.centre_us:.1f} us, "
        f"{new.us_per_degree:+.3f} us a degree{second}, {new.min_us:.1f} to {new.max_us:.1f} "
        f"us, {'held' if new.hold else 'let go'} after a move; {lowest:+.1f} to {highest:+.1f} "
        "degrees")


def cmd_fov(camera):
    """Whether the stream's picture shows as much as a full-size photo does,
    and as the watch's small one: a difference in scale shows as the two sides
    of the picture shifting apart. First in an invocation: it takes two photos
    for themselves before the stream is opened."""
    shots = {}
    for width, height in ((1920, 1080), (640, 360)):
        path = work() / f"single_{width}.jpg"
        subprocess.run(
            ["v4l2-ctl", "-d", DEVICE,
             f"--set-fmt-video=width={width},height={height},pixelformat=MJPG",
             "--stream-mmap", "--stream-skip=30", "--stream-count=1", f"--stream-to={path}"],
            check=True, capture_output=True, timeout=30)
        shots[width] = Frame(decode(path.read_bytes()))
        path.unlink()
    stream, _ = grab(camera())
    for width, shot in shots.items():
        whole = measure(shot, stream)
        sides = {}
        for label, x0, y0, ww, wh in (("left", 32, 52, 256, 256), ("right", 352, 52, 256, 256),
                                      ("top", 192, 0, 256, 160), ("bottom", 192, 200, 256, 160)):
            sides[label] = pcorr(spectrum(shot.img[y0:y0 + wh, x0:x0 + ww]),
                                 spectrum(stream.img[y0:y0 + wh, x0:x0 + ww]), (wh, ww))
        across = 1 + (sides["right"][0] - sides["left"][0]) / 320
        down = 1 + (sides["bottom"][1] - sides["top"][1]) / 200
        say(f"the stream against a single {width}-wide photo: shift {whole['dx']:+.2f}, "
            f"{whole['dy']:+.2f} px (q {whole['q']:.0f}); scale across {across:.4f}, "
            f"down {down:.4f}; sides q "
            + " ".join(f"{label} {q:.0f}" for label, (_, _, q) in sides.items()))


def made_up(height: int, width: int, seed: int = 7, detail: float = 0.02) -> "np.ndarray":
    """A picture of nothing: noise made smooth. What the self-test and the
    tests cut their frames from. `detail` is how fine it is, in cycles a
    pixel: 0.02 has detail eight pixels across and 0.04 four, which is nearer
    to what a frame of the camera has."""
    noise = np.random.default_rng(seed).standard_normal((height, width)).astype(np.float32)
    fy = np.fft.fftfreq(height)[:, None]
    fx = np.fft.rfftfreq(width)[None, :]
    smooth = np.fft.irfft2(np.fft.rfft2(noise) * np.exp(-(fx * fx + fy * fy) / (2 * detail ** 2)),
                           s=noise.shape)
    return ((smooth - smooth.min()) / (smooth.max() - smooth.min()) * 255).astype(np.float32)


def cmd_selftest(camera):
    """The arithmetic on made-up pictures, with no camera and no servo: a
    known shift and a known turn must come back, with their signs."""
    big = made_up(2 * H + 520, 2 * W + 520)

    def cut(dx2, dy2):
        y0, x0 = 260 - dy2, 260 - dx2
        return Frame(np.ascontiguousarray(big[y0:y0 + 2 * H:2, x0:x0 + 2 * W:2]))

    a = cut(0, 0)
    for dx2, dy2 in ((0, 0), (-74, 22), (75, -21), (-161, 0), (0, 121), (240, 0)):
        seen = measure(a, cut(dx2, dy2))
        want_right = math.degrees(2 * math.atan(-dx2 / 4 / FOCAL))
        want_up = math.degrees(2 * math.atan(dy2 / 4 / FOCAL))
        say(f"  shifted by {dx2 / 2:+6.1f}, {dy2 / 2:+6.1f} px: found {seen['dx']:+7.2f}, "
            f"{seen['dy']:+7.2f}; {told(seen)}; wanted right {want_right:+.2f} up {want_up:+.2f}")
    for angle, dx2 in ((1.0, 0), (-0.5, 0), (2.0, -60), (1.2, 90)):
        turned = turned_back(cut(dx2, 0), -angle)  # clockwise, as it is seen
        say(f"  turned by {angle:+.1f} clockwise and shifted by {dx2 / 2:+.0f} px: "
            f"{told(measure(a, turned))}")
    for angle, dx2, dy2 in ((3.3, 0, 0), (-5.6, 20, -8), (7.8, -30, 10), (0.4, 0, 0)):
        turned = turned_back(cut(dx2, dy2), -angle)
        say(f"  spin: turned by {angle:+.1f} clockwise, shifted by {dx2 / 2:+.0f}, "
            f"{dy2 / 2:+.0f} px: {told(measure_spin(a, turned))}")
    other = Frame(np.ascontiguousarray(a.img[::-1, ::-1]))
    say(f"  against a picture that shares nothing: stands out by "
        f"{pcorr(a.spec, other.spec, (H, W))[2]:.1f}")
    say(f"  focal length {FOCAL:.1f} px, a step of the chip {US:.2f} us")


def cmd_clean(camera):
    """Remove the frames and the log: the folder this program keeps them in."""
    folder = Path(os.environ.get(WORK_ENV) or WORK)
    if folder.is_dir():
        count = sum(1 for _ in folder.iterdir())
        shutil.rmtree(folder)
        say(f"removed {folder} and the {count} files in it")
    else:
        say(f"there is no {folder}")


def cmd_help(camera):
    """The commands, each with what it takes."""
    for name, fn in COMMANDS.items():
        first = " ".join((fn.__doc__ or "").split("\n\n")[0].split()).split(". ")[0]
        say(f"  {name:9s} {first.rstrip('.')}.")
    say("Several on one line: a comma that stands alone between them. More on each is in "
        "the file itself.")


COMMANDS = {name[4:]: fn for name, fn in list(globals().items()) if name.startswith("cmd_")}
# What takes photos or moves a servo: not while the watch is on.
USES_THE_HEAD = ("ref", "now", "burst", "hold", "release", "step", "walk", "to", "tour", "fov")


def _ended(signum, _frame):
    raise SystemExit(f"ended by signal {signum}")


def run(argv) -> int:
    """Do the commands of one line, with one opening of the camera. 0 where
    all of them were done."""
    reset()
    commands, words = [], []
    for word in list(argv) + [","]:
        if word == ",":
            if words:
                commands.append(words)
            words = []
        else:
            words.append(word)
    if not commands:
        commands = [["help"]]
    for words in commands:
        if words[0] not in COMMANDS:
            say(f"Not done: '{words[0]}' is none of the commands: "
                f"{', '.join(COMMANDS)}.")
            return 1
    if watch_is_on() and any(words[0] in USES_THE_HEAD for words in commands):
        say("Not done: the watch is on. It takes photos with this camera and turns the head "
            "by itself, several times a minute. Switching it off is the owner's to do or to "
            "ask for (watch.sh off).")
        return 1
    cam = []

    def camera():
        if not cam:
            cam.append(open_camera())
        return cam[0]

    moving = any(words[0] in USES_THE_HEAD for words in commands)
    if moving:
        say("before:", board_health())
    try:
        for words in commands:
            say("== " + " ".join(words))
            try:
                COMMANDS[words[0]](camera, *words[1:])
            except TypeError as error:
                if "cmd_" not in str(error):
                    raise
                takes = " ".join((COMMANDS[words[0]].__doc__ or "").split()).rstrip(".")
                raise MeasureError(f"{words[0]} was not given what it takes: {takes}") from None
    except (MeasureError, head.HeadError) as error:
        say(f"Not done: {error}.")
        return 1
    finally:
        if cam:
            cam[0].close()
        if moving:
            say("after:", board_health())
    return 0


def main(argv=None) -> int:
    # Ended from outside (the ssh connection gone, a kill), a walk must still
    # come to its `except` and let the servo go.
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _ended)
    return run(sys.argv[1:] if argv is None else argv)


if __name__ == "__main__":
    sys.exit(main())
