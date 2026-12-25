"""YOLOE on the Pi (robot/yoloe.py): its settings, what keeps it from looking,
the picture as the model takes it, reading the model's answer, and the command
line. onnxruntime is a stand-in throughout: no model file is in the repo, and
none is needed here. The export script's copying to the Pi is here too."""

import importlib.util
import io
import os
import tempfile
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from robot import yoloe

REPO = Path(__file__).resolve().parent.parent
HAVE_PICTURES = all(importlib.util.find_spec(name) for name in ("numpy", "PIL"))
needs_pictures = unittest.skipUnless(
    HAVE_PICTURES, "needs numpy and Pillow: pip install -r requirements-yoloe.txt")

GREY = 114 / 255


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        patch = mock.patch.dict(os.environ, {yoloe.MODEL_ENV: "", yoloe.CONFIDENCE_ENV: ""})
        patch.start()
        self.addCleanup(patch.stop)


class TheSettings(Folder):
    def test_the_model_is_in_the_data_folder_unless_another_is_named(self):
        with mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.folder)}):
            self.assertEqual(yoloe.model_path(), self.folder / "yoloe" / "person.onnx")
        named = self.folder / "other.onnx"
        with mock.patch.dict(os.environ, {yoloe.MODEL_ENV: f" {named} "}):
            self.assertEqual(yoloe.model_path(), named)

    def test_the_score_a_person_counts_from(self):
        self.assertEqual(yoloe.confidence(), yoloe.DEFAULT_CONFIDENCE)
        with mock.patch.dict(os.environ, {yoloe.CONFIDENCE_ENV: " 0.3 "}):
            self.assertEqual(yoloe.confidence(), 0.3)
        for wrong in ("high", "0", "1", "1.5", "-0.2"):
            with mock.patch.dict(os.environ, {yoloe.CONFIDENCE_ENV: wrong}):
                self.assertEqual(yoloe.confidence(), yoloe.DEFAULT_CONFIDENCE, wrong)

    def test_the_classes_named_person(self):
        self.assertEqual(yoloe.person_classes("{0: 'person'}"), {0})
        self.assertEqual(yoloe.person_classes("{0: 'dog', 1: ' Person '}"), {1})
        self.assertEqual(yoloe.person_classes("{0: 'dog'}"), set())
        # The export's model has the one class: a list that cannot be read is that.
        for unreadable in ("", "nonsense", "[1, 2]", "{0: 'person'"):
            self.assertEqual(yoloe.person_classes(unreadable), {0}, unreadable)


class WhatKeepsItFromLooking(Folder):
    def test_a_package_that_is_not_installed(self):
        with mock.patch.object(yoloe.importlib.util, "find_spec",
                               lambda name: None if name == "onnxruntime" else object()):
            told = yoloe.problem(self.folder / "person.onnx")
        self.assertTrue(told.startswith("not installed: onnxruntime"), told)
        self.assertIn("requirements-yoloe.txt", told)

    def test_no_model(self):
        with mock.patch.object(yoloe.importlib.util, "find_spec", return_value=object()):
            told = yoloe.problem(self.folder / "person.onnx")
        self.assertEqual(told, f"no model at {self.folder / 'person.onnx'} "
                               "(scripts/yoloe_export.py makes it, on a PC)")

    def test_nothing(self):
        model = self.folder / "person.onnx"
        model.write_bytes(b"onnx")
        with mock.patch.object(yoloe.importlib.util, "find_spec", return_value=object()):
            self.assertEqual(yoloe.problem(model), "")


@needs_pictures
class ThePictureTheModelTakes(unittest.TestCase):
    """letterbox: as Ultralytics' LetterBox, which the model was trained with."""

    def picture(self, width, height, colour=(255, 0, 0)):
        from PIL import Image

        return Image.new("RGB", (width, height), colour)

    def test_a_photo_of_the_watchs_size_is_only_padded(self):
        array, scale, offset = yoloe.letterbox(self.picture(640, 360), 384, 640)
        self.assertEqual(array.shape, (1, 3, 384, 640))
        self.assertEqual(str(array.dtype), "float32")
        self.assertEqual((scale, offset), (1.0, (0, 12)))
        red, green = array[0, 0], array[0, 1]
        self.assertAlmostEqual(float(red[11, 0]), GREY, places=6)  # the grey above
        self.assertEqual(float(red[12, 0]), 1.0)  # the photo, RGB from 0 to 1
        self.assertEqual(float(green[12, 0]), 0.0)
        self.assertEqual(float(red[371, 639]), 1.0)
        self.assertAlmostEqual(float(red[372, 639]), GREY, places=6)  # and below

    def test_a_larger_photo_is_scaled_down_to_fit(self):
        _, scale, offset = yoloe.letterbox(self.picture(1280, 720), 384, 640)
        self.assertEqual((scale, offset), (0.5, (0, 12)))

    def test_a_photo_standing_up_is_centred_across(self):
        array, scale, offset = yoloe.letterbox(self.picture(360, 640), 384, 640)
        self.assertEqual((scale, offset), (0.6, (212, 0)))
        self.assertAlmostEqual(float(array[0, 0, 0, 211]), GREY, places=6)
        self.assertEqual(float(array[0, 0, 0, 212]), 1.0)

    def test_padding_that_does_not_halve_goes_as_ultralytics_puts_it(self):
        # 29 rows of grey: 14 above, 15 below (round(14.5 - 0.1), round(14.5 + 0.1)).
        array, _, offset = yoloe.letterbox(self.picture(640, 355), 384, 640)
        self.assertEqual(offset, (0, 14))
        self.assertAlmostEqual(float(array[0, 0, 13, 0]), GREY, places=6)
        self.assertEqual(float(array[0, 0, 14, 0]), 1.0)
        self.assertEqual(float(array[0, 0, 368, 0]), 1.0)
        self.assertAlmostEqual(float(array[0, 0, 369, 0]), GREY, places=6)

    def test_a_grey_photo_comes_out_as_rgb(self):
        from PIL import Image

        array, _, _ = yoloe.letterbox(Image.new("L", (640, 360), 255), 384, 640)
        self.assertEqual(array.shape, (1, 3, 384, 640))


class TheModelsAnswer(unittest.TestCase):
    """people_in and answer. A row: x1, y1, x2, y2, score, class, then the
    mask's numbers, in the letterboxed picture's pixels."""

    def row(self, x1, y1, x2, y2, score, number=0):
        return [x1, y1, x2, y2, score, float(number)] + [0.5] * 32

    def test_the_people_in_the_photos_own_pixels_best_first(self):
        rows = [self.row(100, 112, 300, 372, 0.62), self.row(10, 20, 30, 40, 0.91),
                self.row(0, 0, 10, 10, 0.03)]
        best, people = yoloe.people_in(rows, {0}, 0.5, (0, 12), (1280, 720))
        self.assertEqual(best, 0.91)
        self.assertEqual(people, [(0.91, (20, 16, 60, 56)), (0.62, (200, 200, 600, 720))])

    def test_below_the_floor_counts_for_the_best_score_only(self):
        best, people = yoloe.people_in([self.row(0, 12, 10, 20, 0.04)], {0}, 1.0, (0, 12),
                                       (640, 360))
        self.assertEqual((best, people), (0.04, []))

    def test_another_class_is_no_person(self):
        best, people = yoloe.people_in([self.row(0, 12, 10, 20, 0.95, number=1)], {0}, 1.0,
                                       (0, 12), (640, 360))
        self.assertEqual((best, people), (0.0, []))

    def test_a_box_stays_inside_the_photo(self):
        _, people = yoloe.people_in([self.row(-5, 0, 700, 390, 0.8)], {0}, 1.0, (0, 12),
                                    (640, 360))
        self.assertEqual(people, [(0.8, (0, 0, 640, 360))])

    def test_the_line_the_watch_reads(self):
        def found(best):
            return yoloe.Found(best, [], 0.1, 0.5)

        self.assertEqual(yoloe.answer(found(0.873), 0.4), "PERSON (YOLOE 0.87)")
        self.assertEqual(yoloe.answer(found(0.4), 0.4), "PERSON (YOLOE 0.40)")
        self.assertEqual(yoloe.answer(found(0.399), 0.4), "NOBODY (YOLOE 0.40)")
        self.assertEqual(yoloe.answer(found(0.0), 0.4), "NOBODY (YOLOE 0.00)")

    def test_for_a_person_the_line_says_where_the_best_one_is_and_how_large_the_photo(self):
        people = [(0.87, (212, 40, 420, 360)), (0.31, (0, 0, 90, 200))]
        seen = yoloe.Found(0.87, people, 0.1, 0.5, (640, 360))
        self.assertEqual(yoloe.answer(seen, 0.2),
                         "PERSON (YOLOE 0.87) at 212,40 to 420,360 of 640x360")
        # Nobody is nowhere, whatever was found below the score that counts.
        self.assertEqual(yoloe.answer(seen, 0.9), "NOBODY (YOLOE 0.87)")
        # A photo whose size is not known says no place: nothing can be told from it.
        self.assertEqual(yoloe.answer(yoloe.Found(0.87, people, 0.1, 0.5), 0.2),
                         "PERSON (YOLOE 0.87)")
        self.assertEqual(yoloe.answer(yoloe.Found(0.87, [], 0.1, 0.5, (640, 360)), 0.2),
                         "PERSON (YOLOE 0.87)")


class FakeSession:
    """onnxruntime.InferenceSession, for the export's kind of model."""

    meta = {"names": "{0: 'person'}", "end2end": "True", "imgsz": "[384, 640]"}
    shape = [1, 3, 384, 640]
    output = None
    fails = None

    def __init__(self, path, options=None, providers=None):
        if self.fails:
            raise self.fails
        self.path, self.options, self.providers = path, options, providers
        self.fed = None
        FakeSession.made.append(self)

    def get_modelmeta(self):
        return types.SimpleNamespace(custom_metadata_map=dict(self.meta))

    def get_inputs(self):
        return [types.SimpleNamespace(name="images", shape=list(self.shape))]

    def get_outputs(self):
        return [types.SimpleNamespace(name="output0")]

    def run(self, names, feeds):
        self.fed = (names, feeds)
        return [self.output]


@needs_pictures
class FindingPeople(Folder):
    def setUp(self):
        super().setUp()
        import numpy
        from PIL import Image

        self.numpy = numpy
        FakeSession.made = []
        self.photo = self.folder / "photo.jpg"
        Image.new("RGB", (640, 360), (40, 40, 40)).save(self.photo)
        self.model = self.folder / "person.onnx"
        self.model.write_bytes(b"onnx")
        fake = types.SimpleNamespace(SessionOptions=types.SimpleNamespace,
                                     InferenceSession=FakeSession)
        patch = mock.patch.dict("sys.modules", {"onnxruntime": fake})
        patch.start()
        self.addCleanup(patch.stop)

    def answer_with(self, *rows):
        output = self.numpy.zeros((1, 100, 38), dtype=self.numpy.float32)
        for number, row in enumerate(rows):
            output[0, number, :6] = row
        return output

    def test_the_photo_goes_in_at_the_models_size_and_people_come_out(self):
        with mock.patch.object(FakeSession, "output",
                               self.answer_with([10, 22, 110, 222, 0.83, 0])):
            found = yoloe.find_people(self.photo, self.model, threads=2)
        self.assertEqual(found.best, self.numpy.float32(0.83).item())
        self.assertEqual(found.people, [(found.best, (10, 10, 110, 210))])
        self.assertEqual(found.size, (640, 360))
        self.assertEqual(yoloe.answer(found, 0.2),
                         "PERSON (YOLOE 0.83) at 10,10 to 110,210 of 640x360")
        session = FakeSession.made[0]
        self.assertEqual(session.path, str(self.model))
        self.assertEqual(session.options.intra_op_num_threads, 2)
        self.assertEqual(session.providers, ["CPUExecutionProvider"])
        names, feeds = session.fed
        self.assertEqual(names, ["output0"])
        self.assertEqual(feeds["images"].shape, (1, 3, 384, 640))
        self.assertGreaterEqual(found.load_seconds, 0)

    def test_a_model_with_a_head_that_needs_nms_is_refused(self):
        with mock.patch.object(FakeSession, "meta", {"end2end": "False"}):
            with self.assertRaisesRegex(ValueError, "no head without NMS"):
                yoloe.find_people(self.photo, self.model)

    def test_a_model_of_any_picture_size_is_refused(self):
        with mock.patch.object(FakeSession, "shape", ["batch", 3, "height", "width"]):
            with self.assertRaisesRegex(ValueError, "pictures of any size"):
                yoloe.find_people(self.photo, self.model)

    def test_a_model_that_cannot_be_read(self):
        with mock.patch.object(FakeSession, "fails", RuntimeError("[ONNXRuntimeError] bad")):
            with self.assertRaisesRegex(OSError, "the model could not be read"):
                yoloe.find_people(self.photo, self.model)

    def test_an_answer_of_another_shape(self):
        with mock.patch.object(FakeSession, "output", self.numpy.zeros((1, 5))):
            with self.assertRaisesRegex(ValueError, r"the shape \(1, 5\)"):
                yoloe.find_people(self.photo, self.model)

    def test_a_photo_that_is_no_picture(self):
        self.photo.write_bytes(b"not a picture")
        with mock.patch.object(FakeSession, "output", self.answer_with()):
            with self.assertRaises(OSError):
                yoloe.find_people(self.photo, self.model)


class TheCommandLine(Folder):
    def setUp(self):
        super().setUp()
        # main lowers its own priority (os.nice): not the test runner's, for
        # good. Windows has no os.nice, and main does without it there.
        for target, name, stand_in in ((yoloe, "problem", lambda model=None: ""),
                                       (yoloe.os, "nice", lambda increment: 0)):
            patch = mock.patch.object(target, name, stand_in, create=True)
            patch.start()
            self.addCleanup(patch.stop)
        self.found = yoloe.Found(0.87, [(0.87, (1, 2, 30, 40)), (0.12, (5, 6, 7, 8))], 0.25, 1.5)

    def run_it(self, *words, found=None, fails=None):
        def find(photo, model=None, threads=yoloe.THREADS):
            self.asked = (photo, model, threads)
            if fails:
                raise fails
            return found or self.found

        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(yoloe, "find_people", find), redirect_stdout(out), \
                redirect_stderr(err):
            code = yoloe.main(["photo.jpg", *words])
        return code, out.getvalue(), err.getvalue()

    def test_one_line_the_word_and_the_best_score(self):
        self.assertEqual(self.run_it(), (0, "PERSON (YOLOE 0.87)\n", ""))
        self.assertEqual(self.asked, (Path("photo.jpg"), None, yoloe.THREADS))

    def test_the_line_says_where_the_person_is_when_the_photos_size_is_known(self):
        found = self.found._replace(size=(640, 360))
        self.assertEqual(self.run_it(found=found),
                         (0, "PERSON (YOLOE 0.87) at 1,2 to 30,40 of 640x360\n", ""))

    def test_the_score_to_count_from_can_be_given(self):
        self.assertEqual(self.run_it("--confidence", "0.9")[1], "NOBODY (YOLOE 0.87)\n")
        with mock.patch.dict(os.environ, {yoloe.CONFIDENCE_ENV: "0.95"}):
            self.assertEqual(self.run_it()[1], "NOBODY (YOLOE 0.87)\n")

    def test_details_list_the_people_and_the_times_before_the_line(self):
        code, said, _ = self.run_it("--details", "--threads", "2")
        lines = said.splitlines()
        self.assertEqual(lines[0], "person 0.87 at 1,2 to 30,40")
        self.assertEqual(lines[1], "person 0.12 at 5,6 to 7,8")
        self.assertIn("model read in 0.25 s, photo looked at in 1.50 s", lines[2])
        self.assertEqual(lines[-1], "PERSON (YOLOE 0.87)")
        self.assertEqual(self.asked[2], 2)

    def test_what_is_missing_is_said_and_nothing_is_looked_at(self):
        self.asked = None
        with mock.patch.object(yoloe, "problem", lambda model=None: "no model at /x (...)"):
            code, said, err = self.run_it()
        self.assertEqual((code, said, err), (1, "", "no model at /x (...)\n"))
        self.assertIsNone(self.asked)

    def test_a_failure_is_one_line_on_stderr(self):
        code, said, err = self.run_it(fails=OSError("cannot identify\n image file"))
        self.assertEqual((code, said, err), (1, "", "cannot identify image file\n"))


_spec = importlib.util.spec_from_file_location("yoloe_export",
                                               REPO / "scripts" / "yoloe_export.py")
yoloe_export = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(yoloe_export)


class TheExportScript(unittest.TestCase):
    """What needs no Ultralytics: the copying to the Pi and the defaults."""

    def test_the_file_is_copied_under_another_name_then_renamed(self):
        calls = []
        yoloe_export.copy_to_pi(Path("made.onnx"), "pi",
                                run=lambda words: calls.append(words) or (0, ""), say=len)
        self.assertEqual([call[0] for call in calls], ["ssh", "scp", "ssh"])
        self.assertEqual(calls[0][-1], "mkdir -p robot-data/yoloe")
        self.assertEqual(calls[1][-2:], ["made.onnx", "pi:robot-data/yoloe/person.onnx.part"])
        self.assertEqual(calls[2][-1],
                         "mv -f robot-data/yoloe/person.onnx.part robot-data/yoloe/person.onnx")
        for call in calls:
            self.assertIn("BatchMode=yes", call)

    def test_a_copy_that_failed_stops_there(self):
        calls = []

        def run(words):
            calls.append(words)
            return (1, "lost connection") if words[0] == "scp" else (0, "")

        with self.assertRaisesRegex(RuntimeError, "scp failed: lost connection"):
            yoloe_export.copy_to_pi(Path("made.onnx"), "pi", run=run, say=len)
        self.assertEqual(len(calls), 2)  # never renamed: the old file stays whole

    def test_the_defaults(self):
        options = yoloe_export.build_parser().parse_args([])
        self.assertEqual(options.size, yoloe_export.DEFAULT_SIZE)
        self.assertEqual(options.models, REPO.parent / "yoloe" / "models")
        self.assertTrue(options.copy)
        self.assertEqual(yoloe_export.IMAGE_SIZE, (384, 640))


if __name__ == "__main__":
    unittest.main()
