"""Looking for a person with YOLOE, on the Pi itself.

The watch can look this way in place of asking a model through Anthropic's
API: ROBOT_WATCH_DETECTOR=yoloe (see watch.py). YOLOE-26 is Ultralytics'
open-vocabulary detector. scripts/yoloe_export.py makes, on a PC, an ONNX file
of it that looks for one thing, "person"; this module runs that file with
onnxruntime. No PyTorch, no Ultralytics, no network and no cost.

    python -m robot.yoloe PHOTO              PERSON or NOBODY and the best score,
                                             and for a person where they are
    python -m robot.yoloe PHOTO --details    every person found, and the times

numpy, Pillow and onnxruntime (requirements-yoloe.txt) are imported here
only, and only when a photo is looked at: nothing else in the program needs
them, and the rest of it starts as fast as before.
"""

import argparse
import ast
import importlib.util
import os
import sys
import time
from pathlib import Path
from typing import NamedTuple

MODEL_ENV = "ROBOT_WATCH_YOLOE_MODEL"  # the ONNX file, in place of the data folder's
CONFIDENCE_ENV = "ROBOT_WATCH_YOLOE_CONFIDENCE"  # a person at this score or above counts
MODEL_FOLDER, MODEL_NAME = "yoloe", "person.onnx"  # in the data folder
# Chosen on 2026-12-10 against the API's own verdicts on 44 of the robot's
# photos (see "Looking with YOLOE" in docs/claude/watch.md): with size s, a
# person the API saw scored 0.41 or more, and 0.21 or more in a second pass
# over the same photos scaled down differently; an empty room 0.07 or less.
DEFAULT_CONFIDENCE = 0.2
FLOOR = 0.05  # the lowest score --details lists, as the yoloe app does
GREY = 114  # the colour Ultralytics pads a picture with
# Two of the Pi 4's four cores: measured on 2026-12-10, size s took 1.9 s
# against 1.5 s with four, and less processor time in all (3.0 s against
# 3.7). The Pi has no cooling to speak of: four busy cores for minutes took
# it to 83 degrees, where programs crashed.
THREADS = 2
# What a look needs: (the module, the package it comes in).
PACKAGES = (("numpy", "numpy"), ("PIL", "Pillow"), ("onnxruntime", "onnxruntime"))


class Found(NamedTuple):
    """What one photo held."""

    best: float  # the highest score of a person, whether it counts or not
    people: list  # (score, (x1, y1, x2, y2) in the photo's pixels) at FLOOR or above, best first
    load_seconds: float  # reading the model
    run_seconds: float  # the photo through it
    size: tuple = (0, 0)  # the photo's (width, height) in pixels; (0, 0) where not known


def model_path() -> Path:
    given = os.environ.get(MODEL_ENV, "").strip()
    if given:
        return Path(given).expanduser()
    from robot.datastore import DataDir

    return DataDir().root / MODEL_FOLDER / MODEL_NAME


def confidence() -> float:
    """The score from which a person counts. A value that is no number
    between 0 and 1 is taken as not given."""
    try:
        value = float(os.environ.get(CONFIDENCE_ENV, "").strip())
    except ValueError:
        return DEFAULT_CONFIDENCE
    return value if 0 < value < 1 else DEFAULT_CONFIDENCE


def problem(model=None) -> str:
    """What keeps YOLOE from looking, '' when nothing does. Imports nothing."""
    missing = [package for module, package in PACKAGES if importlib.util.find_spec(module) is None]
    if missing:
        return (f"not installed: {', '.join(missing)} "
                "(.venv/bin/python -m pip install -r requirements-yoloe.txt)")
    model = Path(model) if model else model_path()
    if not model.is_file():
        return f"no model at {model} (scripts/yoloe_export.py makes it, on a PC)"
    return ""


def letterbox(image, height: int, width: int):
    """The photo as the model takes it, as Ultralytics' LetterBox makes it:
    scaled to fit (height, width) whole, centred, the rest grey. Returns
    (the array: 1 x 3 x height x width, RGB from 0 to 1; the scale; (left, top),
    where the photo begins)."""
    import numpy
    from PIL import Image

    image = image.convert("RGB")
    scale = min(height / image.height, width / image.width)
    size = (max(round(image.width * scale), 1), max(round(image.height * scale), 1))
    if size != image.size:
        image = image.resize(size, Image.BILINEAR)
    left = round((width - size[0]) / 2 - 0.1)
    top = round((height - size[1]) / 2 - 0.1)
    canvas = Image.new("RGB", (width, height), (GREY, GREY, GREY))
    canvas.paste(image, (left, top))
    array = numpy.asarray(canvas, dtype=numpy.float32) / 255.0
    return array.transpose(2, 0, 1)[None], scale, (left, top)


def person_classes(names: str) -> set:
    """The class numbers named "person" in the model's list of names, as
    Ultralytics writes it into the file ("{0: 'person'}"). The export makes a
    model of that one class, so a list that cannot be read means class 0."""
    try:
        table = ast.literal_eval(names or "")
    except (ValueError, SyntaxError):
        return {0}
    if not isinstance(table, dict):
        return {0}
    return {int(number) for number, name in table.items() if str(name).strip().lower() == "person"}


def people_in(rows, classes: set, scale: float, offset: tuple, size: tuple) -> tuple:
    """(the best score of a person, the people at FLOOR or above) out of the
    rows of the model's first output. A row is x1, y1, x2, y2, score, class
    and the mask's numbers, in the pixels of the letterboxed picture: the
    head without NMS (YOLO26's) has given at most one row per object."""
    best, people = 0.0, []
    left, top = offset
    width, height = size
    for row in rows:
        if int(round(float(row[5]))) not in classes:
            continue
        score = float(row[4])
        best = max(best, score)
        if score < FLOOR:
            continue
        x1, y1, x2, y2 = (float(row[0]) - left) / scale, (float(row[1]) - top) / scale, \
            (float(row[2]) - left) / scale, (float(row[3]) - top) / scale
        box = (max(0, round(x1)), max(0, round(y1)), min(width, round(x2)), min(height, round(y2)))
        people.append((score, box))
    people.sort(key=lambda item: -item[0])
    return best, people


def find_people(photo, model=None, threads: int = THREADS) -> Found:
    """Run the model on one photo. Raises OSError for a photo or a model that
    cannot be read, ValueError for a model that is not one of the export's."""
    import onnxruntime
    from PIL import Image

    model = Path(model) if model else model_path()
    started = time.perf_counter()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.log_severity_level = 3  # errors only: a warning is no answer
    try:
        session = onnxruntime.InferenceSession(str(model), options,
                                               providers=["CPUExecutionProvider"])
    except Exception as error:  # onnxruntime's own kinds of error
        raise OSError(f"the model could not be read: {error}") from None
    meta = session.get_modelmeta().custom_metadata_map
    if str(meta.get("end2end", "")).lower() != "true":
        raise ValueError("the model has no head without NMS: make it with "
                         "scripts/yoloe_export.py")
    given = session.get_inputs()[0]
    height, width = given.shape[2:4]
    if not (isinstance(height, int) and isinstance(width, int)):
        raise ValueError("the model takes pictures of any size: make it with "
                         "scripts/yoloe_export.py")
    loaded = time.perf_counter()
    with Image.open(photo) as image:
        image.load()
        picture, scale, offset = letterbox(image, height, width)
        size = image.size
    first = session.get_outputs()[0].name
    output = session.run([first], {given.name: picture})[0]
    if output.ndim != 3 or output.shape[2] < 6:
        raise ValueError(f"the model's answer has the shape {tuple(output.shape)}, "
                         "not (1, boxes, 6 or more)")
    best, people = people_in(output[0], person_classes(meta.get("names", "")), scale,
                             offset, size)
    return Found(best, people, loaded - started, time.perf_counter() - loaded, size)


def answer(found: Found, minimum: float) -> str:
    """The one line the watch reads: the word and the best score. For a
    person it goes on with where the best one is in the photo and how large
    the photo is ("PERSON (YOLOE 0.87) at 212,40 to 420,360 of 640x360"):
    that is what the head turns to (watch.follow)."""
    word = "PERSON" if found.best >= minimum else "NOBODY"
    line = f"{word} (YOLOE {found.best:.2f})"
    width, height = found.size
    if word == "PERSON" and found.people and width > 0 and height > 0:
        x1, y1, x2, y2 = found.people[0][1]
        line += f" at {x1},{y1} to {x2},{y2} of {width}x{height}"
    return line


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m robot.yoloe",
        description="Is there a person in the photo? YOLOE on this machine answers "
                    "PERSON or NOBODY.")
    parser.add_argument("photo", type=Path)
    parser.add_argument("--model", type=Path, help=f"the ONNX file (default: {MODEL_ENV}, "
                        f"else {MODEL_FOLDER}/{MODEL_NAME} in the data folder)")
    parser.add_argument("--confidence", type=float,
                        help=f"a person counts from this score (default: {CONFIDENCE_ENV}, "
                             f"else {DEFAULT_CONFIDENCE})")
    parser.add_argument("--threads", type=int, default=THREADS,
                        help="processor cores to use (default: %(default)s)")
    parser.add_argument("--details", action="store_true",
                        help="also list every person found and the times")
    args = parser.parse_args(argv)
    minimum = args.confidence if args.confidence is not None else confidence()
    trouble = problem(args.model)
    if trouble:
        print(trouble, file=sys.stderr)
        return 1
    if hasattr(os, "nice"):
        os.nice(10)  # a look is background work: a conversation goes first
    try:
        found = find_people(args.photo, args.model, max(1, args.threads))
    except (OSError, ValueError) as error:
        print(" ".join(str(error).split())[:300], file=sys.stderr)
        return 1
    if args.details:
        for score, (x1, y1, x2, y2) in found.people:
            print(f"person {score:.2f} at {x1},{y1} to {x2},{y2}")
        print(f"model read in {found.load_seconds:.2f} s, photo looked at in "
              f"{found.run_seconds:.2f} s; a person counts from {minimum:.2f}")
    print(answer(found, minimum))
    return 0


if __name__ == "__main__":
    sys.exit(main())
