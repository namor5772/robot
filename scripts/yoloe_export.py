"""Make the model the watch looks with when it uses YOLOE, and put it on the Pi.

Run on a PC, from the checkout, with a Python that has Ultralytics: the one of
the yoloe project, which is checked out next to this one.

    ..\\yoloe\\.venv\\Scripts\\python.exe scripts\\yoloe_export.py              size s, to the Pi
    ..\\yoloe\\.venv\\Scripts\\python.exe scripts\\yoloe_export.py --size m     another size
    ..\\yoloe\\.venv\\Scripts\\python.exe scripts\\yoloe_export.py --no-copy    only make the file

YOLOE-26 is told to look for one thing, "person" (a single prompt: prompts
compete, and a second one would take some of the people), and the result is
exported as an ONNX file with that prompt built in. So the Pi needs neither
PyTorch nor Ultralytics nor the text encoder, only onnxruntime (see
requirements-yoloe.txt): it runs the file with robot/yoloe.py.

The export keeps YOLO26's head without NMS (nms=False): its answer is the
best boxes and their scores, the same scores the yoloe app shows, and no NMS
is needed afterwards. The picture size is 384 x 640 (height x width), the
shape of the watch's 16:9 photos, which saves a third of the work of 640 x 640.
The branch that draws the outlines of what was found (the masks: output1) is
cut out of the file afterwards. The watch needs only the boxes and their
scores, and onnxruntime works out every output of a file whichever one it is
asked for: measured on the laptop, the boxes came out the same to the bit, in
two thirds of the time.

The file goes to ~/robot-data/yoloe/person.onnx on the Pi, under a temporary
name first and then renamed, so a look never reads half a file. Model files
are not committed: the repo is public, and the weights are Ultralytics' under
AGPL-3.0.
"""

import argparse
import contextlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
YOLOE_MODELS = REPO.parent / "yoloe" / "models"  # the yoloe project's downloads
SIZES = ("n", "s", "m", "l", "x")
# s: on 2026-12-10 it agreed with the API's verdicts as well as m did, at less
# than half the work; l, the yoloe app's choice, did worst on this camera
# (see "Looking with YOLOE" in docs/claude/watch.md).
DEFAULT_SIZE = "s"
PROMPT = "person"
IMAGE_SIZE = (384, 640)  # height, width: a 16:9 photo with little padding
MAX_DETECTIONS = 100
ON_PI = "robot-data/yoloe/person.onnx"  # in the home folder of the Pi's user
SSH_OPTIONS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]


def export(size: str, models: Path, out: Path, say=print) -> Path:
    """Export YOLOE-26 of that size, with the prompt "person", to an ONNX file
    in `out`. Returns its path."""
    from ultralytics import YOLOE

    weights = f"yoloe-26{size}-seg.pt"
    models.mkdir(parents=True, exist_ok=True)
    # Ultralytics looks for (and downloads) weights and the text encoder in
    # the current folder: the yoloe project's models/ has them already.
    with contextlib.chdir(models):
        if not Path(weights).exists():
            say(f"{weights} is not in {models}: Ultralytics downloads it there")
        model = YOLOE(weights)
        model.set_classes([PROMPT], model.get_text_pe([PROMPT]))
    out.mkdir(parents=True, exist_ok=True)
    # The export is written beside the file the model came from: point that
    # at `out`, so nothing is written into the yoloe project.
    model.model.pt_path = str(out / f"yoloe-26{size}-{PROMPT}.pt")
    made = Path(model.export(format="onnx", imgsz=list(IMAGE_SIZE), nms=False,
                             max_det=MAX_DETECTIONS, simplify=True, dynamic=False,
                             batch=1, device="cpu"))
    boxes_only(made)
    return made


def boxes_only(onnx_file: Path) -> None:
    """Cut the masks' branch (output1) out of the file, in place. What is
    left gives output0 exactly as before; the export's notes (the names, the
    picture size, end2end) are kept."""
    import onnx
    import onnx.utils

    whole = onnx.load(str(onnx_file))
    cut = onnx_file.with_name(onnx_file.stem + "-boxes.onnx")
    onnx.utils.extract_model(str(onnx_file), str(cut), ["images"], ["output0"])
    pruned = onnx.load(str(cut))
    del pruned.metadata_props[:]  # extract_model leaves them out; put the export's back
    for prop in whole.metadata_props:
        pruned.metadata_props.add(key=prop.key, value=prop.value)
    onnx.save(pruned, str(onnx_file))
    cut.unlink()


def check(onnx_file: Path, say=print) -> None:
    """Load the file as the Pi will, and say what goes in and what comes out."""
    import onnxruntime

    session = onnxruntime.InferenceSession(str(onnx_file), providers=["CPUExecutionProvider"])
    for item in session.get_inputs():
        say(f"  in:  {item.name} {item.shape} {item.type}")
    for item in session.get_outputs():
        say(f"  out: {item.name} {item.shape} {item.type}")
    meta = session.get_modelmeta().custom_metadata_map
    say(f"  names {meta.get('names')}, imgsz {meta.get('imgsz')}, end2end {meta.get('end2end')}")


def run_program(arguments):
    done = subprocess.run(arguments, capture_output=True, text=True)
    return done.returncode, (done.stdout + done.stderr).strip()


def copy_to_pi(onnx_file: Path, host: str, run=run_program, say=print) -> None:
    """Put the file on the Pi as ~/robot-data/yoloe/person.onnx: copied under
    another name, then renamed, which replaces the old one in one step."""
    folder = ON_PI.rsplit("/", 1)[0]
    partial = ON_PI + ".part"
    for arguments in (["ssh", *SSH_OPTIONS, host, f"mkdir -p {folder}"],
                      ["scp", *SSH_OPTIONS, str(onnx_file), f"{host}:{partial}"],
                      ["ssh", *SSH_OPTIONS, host, f"mv -f {partial} {ON_PI}"]):
        code, said = run(arguments)
        if code != 0:
            raise RuntimeError(f"{arguments[0]} failed: {said or 'no message'}")
    say(f"on the Pi: ~/{ON_PI}")


def build_parser():
    parser = argparse.ArgumentParser(
        description="Export YOLOE-26 with the prompt 'person' to ONNX and copy it to the Pi.")
    parser.add_argument("--size", choices=SIZES, default=DEFAULT_SIZE,
                        help="n, s, m, l or x (default: %(default)s)")
    parser.add_argument("--models", type=Path, default=YOLOE_MODELS,
                        help="where the .pt files and the text encoder are (default: %(default)s)")
    parser.add_argument("--out", type=Path,
                        help="keep the ONNX file in this folder (default: a temporary one)")
    parser.add_argument("--host", default="pi", help="the ssh name of the Pi")
    parser.add_argument("--no-copy", dest="copy", action="store_false",
                        help="only make the file (needs --out to keep it)")
    return parser


def main(arguments=None):
    options = build_parser().parse_args(arguments)
    out = options.out or Path(tempfile.mkdtemp(prefix="yoloe-export-"))
    try:
        made = export(options.size, options.models.resolve(), out.resolve())
        print(f"made: {made} ({made.stat().st_size / 1e6:.1f} MB)")
        check(made)
        if options.copy:
            copy_to_pi(made, options.host)
    except (RuntimeError, OSError, ImportError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    finally:
        if options.out is None:
            shutil.rmtree(out, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
