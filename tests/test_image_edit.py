"""The edit_image tool and robot/image_edit.py: an image file edited in one
call, with Pillow, the answer in words. Skipped where Pillow is missing (it
comes with requirements-yoloe.txt), as the YOLOE tests are."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robot import image_edit, tools, watch
from robot.tui import editor

HAVE_PILLOW = importlib.util.find_spec("PIL") is not None
if HAVE_PILLOW:
    from PIL import Image, ImageCms, features

BLUE = (0, 0, 255)
RED = (200, 0, 0)


def near(pixel, colour, tolerance=40):
    return all(abs(a - b) <= tolerance for a, b in zip(pixel[:3], colour))


class TheTool(unittest.TestCase):
    def definition(self):
        return next(t for t in tools.ALL_TOOLS if t.definition["name"] == "edit_image")

    def test_offered_where_pillow_is_and_not_alongside_others(self):
        tool = self.definition()
        self.assertFalse(tool.parallel_safe)  # it writes
        self.assertEqual(tool.is_available(), HAVE_PILLOW)
        with mock.patch("importlib.util.find_spec", return_value=None):
            self.assertFalse(tool.is_available())

    def test_it_follows_view_image(self):
        names = [t.definition["name"] for t in tools.ALL_TOOLS]
        self.assertEqual(names.index("edit_image"), names.index("view_image") + 1)

    def test_the_schema(self):
        schema = self.definition().definition["input_schema"]
        self.assertEqual(schema["required"], ["path", "operations"])
        fields = schema["properties"]["operations"]["items"]["properties"]
        self.assertEqual(tuple(fields["op"]["enum"]), image_edit.OPERATIONS)
        self.assertEqual(set(fields["position"]["enum"]), set(image_edit.TEXT_POSITIONS))
        for field in fields.values():
            self.assertIsInstance(field["type"], str)  # one type each, no unions

    def test_the_description_promises_words_not_a_picture(self):
        text = self.definition().definition["description"]
        self.assertIn("The result is text", text)
        for word in ("display", "show", "screen", "preview"):
            self.assertNotIn(word, text.lower())

    def test_the_rotate_field_says_what_the_new_corners_are(self):
        fields = self.definition().definition["input_schema"]["properties"]["operations"]
        text = fields["items"]["properties"]["degrees"]["description"]
        self.assertNotIn("corners transparent, or white in a JPEG", text)
        self.assertIn("white in a picture without transparency", text)
        self.assertIn("alpha channel", text)
        self.assertIn("TIFF or GIF", text)  # a GIF holds clear corners as well

    def test_an_instruction_can_block_it_and_the_watch_does(self):
        self.assertIn("edit_image", editor.TOOL_NAMES)
        self.assertNotIn("edit_image", editor.META_TOOL_NAMES)
        self.assertIn("edit_image", watch.BLOCKED_TOOLS)
        self.assertNotIn("view_image", watch.BLOCKED_TOOLS)


@unittest.skipUnless(HAVE_PILLOW, "Pillow is not installed")
class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.picture("wide.png")

    def picture(self, name, size=(400, 200), kind="PNG"):
        """Red, with a blue square in its top-left corner."""
        im = Image.new("RGB", size, RED)
        im.paste(BLUE, (0, 0, 50, 50))
        path = self.folder / name
        im.save(path, format=kind)
        return path

    def edit(self, steps, **options):
        return image_edit.edit_file(str(self.source), steps, **options)

    def opened(self, path):
        im = Image.open(path)
        self.addCleanup(im.close)
        return im

    def files(self):
        return sorted(p.name for p in self.folder.iterdir())


class Steps(Case):
    def test_rotate_90_is_clockwise_and_turns_the_canvas(self):
        out = self.opened(self.edit([{"op": "rotate", "degrees": 90}])["path"])
        self.assertEqual(out.size, (200, 400))
        self.assertTrue(near(out.getpixel((190, 10)), BLUE))  # top-left went top-right

    def test_minus_90_and_270_turn_the_other_way(self):
        for degrees in (-90, 270):
            out = self.opened(self.edit([{"op": "rotate", "degrees": degrees}])["path"])
            self.assertTrue(near(out.getpixel((10, 390)), BLUE))  # bottom-left

    def test_another_angle_grows_the_canvas_and_a_whole_turn_does_nothing(self):
        width, height = self.edit([{"op": "rotate", "degrees": 30}])["size"]
        self.assertTrue(width > 400 and height > 200)
        done = self.edit([{"op": "rotate", "degrees": 360}])
        self.assertEqual(done["size"], (400, 200))
        self.assertIn("nothing to do", done["notes"][0])

    def test_flip(self):
        out = self.opened(self.edit([{"op": "flip", "direction": "horizontal"}])["path"])
        self.assertTrue(near(out.getpixel((390, 10)), BLUE))
        out = self.opened(self.edit([{"op": "flip", "direction": "vertical"}])["path"])
        self.assertTrue(near(out.getpixel((10, 190)), BLUE))

    def test_crop_and_a_crop_outside_writes_nothing(self):
        out = self.opened(self.edit([{"op": "crop", "left": 0, "top": 0, "right": 50,
                                      "bottom": 50}])["path"])
        self.assertEqual(out.size, (50, 50))
        before = self.files()
        with self.assertRaises(image_edit.EditError) as caught:
            self.edit([{"op": "crop", "left": 0, "top": 0, "right": 500, "bottom": 10}])
        self.assertIn("400x200", str(caught.exception))
        self.assertEqual(self.files(), before)

    def test_numbers_are_of_the_picture_as_it_is_at_that_step(self):
        done = self.edit([{"op": "rotate", "degrees": 90},
                          {"op": "crop", "left": 0, "top": 0, "right": 200, "bottom": 300}])
        self.assertEqual(done["size"], (200, 300))

    def test_resize_keeps_the_proportions_with_one_side(self):
        self.assertEqual(self.edit([{"op": "resize", "width": 100}])["size"], (100, 50))
        self.assertEqual(self.edit([{"op": "resize", "height": 100}])["size"], (200, 100))
        self.assertEqual(self.edit([{"op": "resize", "width": 30, "height": 70}])["size"],
                         (30, 70))

    def test_the_adjustments(self):
        done = self.edit([{"op": "brightness", "factor": 1.5}, {"op": "contrast", "factor": 0.8},
                          {"op": "saturation", "factor": 0}, {"op": "sharpness", "factor": 2},
                          {"op": "blur", "radius": 2}, {"op": "auto_contrast"},
                          {"op": "grayscale"}])
        self.assertEqual(len(done["notes"]), 7)
        self.assertEqual(self.opened(done["path"]).mode, "L")

    def test_a_transparent_picture_stays_transparent(self):
        self.source = self.folder / "clear.png"
        Image.new("RGBA", (40, 40), (10, 200, 10, 0)).save(self.source)
        out = self.opened(self.edit([{"op": "brightness", "factor": 1.2},
                                     {"op": "rotate", "degrees": 45}])["path"])
        self.assertEqual(out.mode, "RGBA")
        self.assertEqual(out.getpixel((0, 0))[3], 0)


class Corners(Case):
    """What a turn by an odd angle fills the new corners with, read back from
    the file that was saved."""

    TURN = [{"op": "rotate", "degrees": 30}]

    def corner(self, picture, name, save_as=None):
        """Save `picture` as `name` (once), turn it by 30 degrees, into
        `save_as` when given, and say what the top-left corner of the result
        is: (its mode, "white", "clear" or the pixel)."""
        self.source = self.folder / name
        if not self.source.exists():
            picture.save(self.source)
        options = {"save_path": str(self.folder / save_as)} if save_as else {}
        out = self.opened(self.edit(self.TURN, **options)["path"])
        red, green, blue, alpha = out.convert("RGBA").getpixel((0, 0))
        if alpha == 0:
            return out.mode, "clear"
        return out.mode, "white" if min(red, green, blue) >= 245 else (red, green, blue, alpha)

    def test_a_cmyk_picture_gets_white_corners_not_black_ones(self):
        ink = (0, 255, 255, 0)  # red, as amounts of ink
        steps = image_edit.parse_operations(self.TURN)
        turned, _ = image_edit.apply_operations(Image.new("CMYK", (200, 100), ink), steps)
        self.assertEqual(turned.getpixel((0, 0)), (0, 0, 0, 0))  # no ink: the white of the paper
        self.assertEqual(turned.getpixel((turned.width // 2, turned.height // 2)), ink)
        printed = Image.new("CMYK", (200, 100), ink)
        self.assertEqual(self.corner(printed, "print.tif"), ("CMYK", "white"))
        kept = self.opened(self.folder / "print_edited.tif")
        self.assertEqual(kept.getpixel((0, 0)), (0, 0, 0, 0))  # a TIFF keeps it to the digit
        self.assertEqual(self.corner(printed, "print.jpg"), ("CMYK", "white"))
        self.assertEqual(self.corner(printed, "print.jpg", save_as="print.png"), ("RGB", "white"))

    def test_lab_and_ycbcr_corners_are_white_in_their_own_kind_of_colour(self):
        # White there is full lightness and nothing on the two colour axes.
        steps = image_edit.parse_operations(self.TURN)
        for mode in ("LAB", "YCbCr"):
            with self.subTest(mode=mode):
                turned, _ = image_edit.apply_operations(
                    Image.new(mode, (200, 100), (80, 128, 128)), steps)
                self.assertEqual(turned.mode, mode)
                self.assertEqual(turned.getpixel((0, 0)), (255, 128, 128))
                self.assertTrue(near(turned.convert("RGB").getpixel((0, 0)), (255, 255, 255), 3))

    def test_a_lab_tiff_gets_white_corners(self):
        self.assertEqual(self.corner(Image.new("LAB", (200, 100), (80, 128, 128)), "lab.tif"),
                         ("LAB", "white"))

    def test_a_ycbcr_tiff_gets_white_corners_where_pillow_reads_one(self):
        path = self.folder / "ycc.tif"
        Image.new("YCbCr", (200, 100), (80, 128, 128)).save(path)
        try:
            with Image.open(path) as probe:
                probe.load()
                mode = probe.mode
        except OSError as error:
            self.skipTest(f"this Pillow does not read back a YCbCr TIFF it wrote ({error})")
        if mode != "YCbCr":
            self.skipTest(f"this Pillow opens a YCbCr TIFF as {mode}")
        self.assertEqual(self.corner(None, "ycc.tif"), ("YCbCr", "white"))

    def test_without_transparency_the_corners_are_white_in_every_kind_of_file(self):
        red = Image.new("RGB", (200, 100), RED)
        cases = [("photo.png", red), ("photo.jpg", red), ("photo.bmp", red), ("photo.tif", red),
                 ("grey.png", Image.new("L", (200, 100), 80)),
                 ("bit.png", Image.new("1", (200, 100), 0))]
        if features.check("webp"):
            cases.append(("photo.webp", red))
        for name, picture in cases:
            with self.subTest(name=name):
                self.assertEqual(self.corner(picture, name)[1], "white")
        # A photo saved as PNG does not turn transparent there.
        self.assertEqual(self.corner(red, "photo.jpg", save_as="photo_as.png"), ("RGB", "white"))

    def test_an_alpha_channel_gives_clear_corners_where_the_file_can_hold_them(self):
        clear = Image.new("RGBA", (200, 100), RED + (255,))
        self.assertEqual(self.corner(clear, "logo.png"), ("RGBA", "clear"))
        self.assertEqual(self.corner(clear, "logo.tif"), ("RGBA", "clear"))
        self.assertEqual(self.corner(Image.new("LA", (200, 100), (80, 255)), "grey.png"),
                         ("LA", "clear"))
        if features.check("webp"):
            self.assertEqual(self.corner(clear, "logo.png", save_as="logo.webp"),
                             ("RGBA", "clear"))
        # A GIF holds them in its one clear palette entry (see GifTransparency).
        self.assertEqual(self.corner(clear, "logo.png", save_as="logo.gif"), ("P", "clear"))
        for name in ("flat.jpg", "flat.bmp"):  # neither of the two can
            with self.subTest(name=name):
                self.assertEqual(self.corner(clear, "logo.png", save_as=name)[1], "white")

    def test_a_palette_picture_may_get_clear_corners(self):
        palette = Image.new("RGB", (200, 100), RED).quantize(8)
        # Turned while it is still a palette picture it is made RGBA first, so
        # its corners are clear, as a PNG and as a GIF...
        self.assertEqual(self.corner(palette, "art.png"), ("RGBA", "clear"))
        self.assertEqual(self.corner(palette, "art.gif"), ("P", "clear"))
        # ...and a step before the turn that made it RGB leaves the corners white.
        self.source = self.folder / "art.png"
        out = self.opened(self.edit([{"op": "resize", "width": 100}] + self.TURN)["path"])
        self.assertEqual(out.mode, "RGB")
        self.assertTrue(near(out.getpixel((0, 0)), (255, 255, 255), 5))


class GifTransparency(Case):
    """A result saved as GIF keeps what was clear in the picture. A GIF knows
    clear and solid and nothing between: one palette entry is the clear one,
    for every pixel that is less than half solid."""

    def setUp(self):
        super().setUp()
        # Red, the 50 x 40 pixels at its bottom right in the GIF's transparent colour.
        im = Image.new("RGB", (200, 100), RED)
        im.paste(BLUE, (150, 60, 200, 100))
        im = im.quantize(8)
        self.source = self.folder / "logo.gif"
        im.save(self.source, transparency=im.getpixel((190, 90)))

    def clear(self, path):
        """How many pixels of the file are fully clear."""
        return self.opened(path).convert("RGBA").getchannel("A").tobytes().count(0)

    def with_alpha(self, name, size, blocks):
        """A red PNG with an alpha channel and the given (box, colour) blocks;
        it becomes the source."""
        im = Image.new("RGBA", size, RED + (255,))
        for box, colour in blocks:
            im.paste(colour, box)
        self.source = self.folder / name
        im.save(self.source)

    def test_steps_that_make_it_rgba_keep_every_clear_pixel(self):
        self.assertEqual(self.clear(self.source), 2000)
        for name, steps in (("brightness", [{"op": "brightness", "factor": 1.2}]),
                            ("text", [{"op": "text", "text": "Hi", "position": "top-left"}])):
            with self.subTest(step=name):
                done = self.edit(steps)
                self.assertEqual(done["format"], "GIF")
                self.assertEqual(self.clear(done["path"]), 2000)

    def test_a_resize_and_a_turn_keep_the_clear_patch(self):
        count = self.clear(self.edit([{"op": "resize", "width": 100}])["path"])
        self.assertTrue(450 <= count <= 550, count)
        done = self.edit([{"op": "rotate", "degrees": 30}])
        turned = self.opened(done["path"]).convert("RGBA")
        self.assertEqual(turned.getpixel((0, 0))[3], 0)  # a new corner
        self.assertEqual(turned.getpixel((162, 157))[3], 0)  # the middle of the patch, turned
        self.assertTrue(near(turned.getpixel((112, 94)), RED, 5))  # the picture itself
        count = self.clear(done["path"])  # four corners, about 22,100, and the patch
        self.assertTrue(23500 <= count <= 25000, count)

    def test_steps_that_leave_it_a_palette_picture_keep_them_as_they_always_did(self):
        for steps in ([{"op": "flip", "direction": "horizontal"}],
                      [{"op": "rotate", "degrees": 90}],
                      [{"op": "crop", "left": 100, "top": 0, "right": 200, "bottom": 100}]):
            with self.subTest(op=steps[0]["op"]):
                self.assertEqual(self.clear(self.edit(steps)["path"]), 2000)

    def test_a_png_with_an_alpha_channel_saved_as_gif(self):
        self.with_alpha("clear.png", (200, 100), [((0, 0, 40, 30), (0, 0, 0, 0))])
        done = self.edit([{"op": "flip", "direction": "horizontal"}],
                         save_path=str(self.folder / "clear.gif"))
        self.assertEqual(self.clear(done["path"]), 1200)
        out = self.opened(done["path"]).convert("RGBA")
        self.assertEqual(out.getpixel((190, 10))[3], 0)  # the block, flipped across
        self.assertEqual(out.getpixel((5, 90)), RED + (255,))

    def test_less_than_half_solid_is_clear_and_the_rest_solid(self):
        self.with_alpha("soft.png", (40, 10), [((0, 0, 10, 10), BLUE + (127,)),
                                               ((10, 0, 20, 10), BLUE + (128,))])
        done = self.edit([{"op": "flip", "direction": "vertical"}],
                         save_path=str(self.folder / "soft.gif"))
        out = self.opened(done["path"]).convert("RGBA")
        self.assertEqual(out.getpixel((5, 5))[3], 0)  # alpha 127
        self.assertEqual(out.getpixel((15, 5)), BLUE + (255,))  # alpha 128
        self.assertEqual(self.clear(done["path"]), 100)

    def test_a_picture_with_nothing_clear_gets_no_clear_entry(self):
        self.source = self.picture("solid.png")
        done = self.edit([{"op": "brightness", "factor": 1.1}],
                         save_path=str(self.folder / "solid.gif"))
        self.assertNotIn("transparency", self.opened(done["path"]).info)
        self.with_alpha("channel.png", (20, 20), [])  # an alpha channel, solid everywhere
        done = self.edit([{"op": "brightness", "factor": 1.1}],
                         save_path=str(self.folder / "channel.gif"))
        self.assertNotIn("transparency", self.opened(done["path"]).info)
        self.assertEqual(self.clear(done["path"]), 0)

    def test_a_large_picture_has_its_clear_entry_inside_the_colour_table(self):
        # Pillow tidies the palette of a small GIF and writes a large one's as
        # it is: an entry far beyond the few colours in use would be outside
        # the colour table the file declares.
        self.with_alpha("big.png", (800, 600), [((0, 0, 200, 150), (0, 0, 0, 0))])
        done = self.edit([{"op": "flip", "direction": "vertical"}],
                         save_path=str(self.folder / "big.gif"))
        self.assertEqual(self.clear(done["path"]), 30000)
        data = done["path"].read_bytes()
        entries = 2 ** ((data[10] & 7) + 1)  # the size of the global colour table
        control = data.find(b"\x21\xf9\x04")  # the block that names the clear entry
        self.assertTrue(data[control + 3] & 1)
        self.assertLess(data[control + 6], entries)


class OnWhite(Case):
    """A picture with clear pixels, saved as a kind of file that has no
    transparency (JPEG, BMP), lies on white, however it is clear: by an alpha
    channel, or by a transparent colour of a palette, a grey or an RGB
    picture."""

    BLOCK = (160, 70, 200, 100)  # 40 x 30, at the bottom right

    def clear_pictures(self):
        """(what makes it clear, path): five PNGs with the block clear."""
        rgba = Image.new("RGBA", (200, 100), RED + (255,))
        rgba.paste((0, 0, 255, 0), self.BLOCK)
        palette = Image.new("RGB", (200, 100), RED)
        palette.paste(BLUE, self.BLOCK)
        palette = palette.quantize(8)
        grey = Image.new("L", (200, 100), 80)
        grey.paste(30, self.BLOCK)
        keyed = Image.new("RGB", (200, 100), RED)
        keyed.paste(BLUE, self.BLOCK)
        made = [("an alpha channel", rgba, {}),
                ("grey with alpha", rgba.convert("LA"), {}),
                ("a palette colour", palette, {"transparency": palette.getpixel((180, 90))}),
                ("a grey level", grey, {"transparency": 30}),
                ("an RGB colour", keyed, {"transparency": BLUE})]
        pictures = []
        for number, (what, im, how) in enumerate(made):
            path = self.folder / f"clear{number}.png"
            im.save(path, **how)
            pictures.append((what, path))
        return pictures

    def test_what_was_clear_is_white_in_a_bmp_and_in_a_jpeg(self):
        for what, path in self.clear_pictures():
            for ending in (".bmp", ".jpg"):
                with self.subTest(clear_by=what, saved_as=ending):
                    self.source = path
                    done = self.edit([{"op": "flip", "direction": "horizontal"}],
                                     save_path=str(path.with_suffix(ending)))
                    rgb = self.opened(done["path"]).convert("RGB")
                    block = rgb.getpixel((20, 85))  # flipped across to the bottom left
                    self.assertTrue(near(block, (255, 255, 255), 12), block)
                    self.assertFalse(near(rgb.getpixel((180, 20)), (255, 255, 255), 60))

    def test_a_picture_with_nothing_clear_is_saved_as_it_always_was(self):
        pictures = {"palette": Image.new("RGB", (40, 20), RED).quantize(8),
                    "grey": Image.new("L", (40, 20), 80),
                    "rgb": Image.new("RGB", (40, 20), RED)}
        for name, ending, mode in (("palette", ".bmp", "P"), ("grey", ".bmp", "L"),
                                   ("grey", ".jpg", "L"), ("rgb", ".bmp", "RGB")):
            with self.subTest(picture=name, saved_as=ending):
                self.source = self.folder / f"{name}.png"
                pictures[name].save(self.source)
                done = self.edit([{"op": "flip", "direction": "vertical"}],
                                 save_path=str(self.folder / f"{name}_out{ending}"))
                self.assertEqual(self.opened(done["path"]).mode, mode)


class DeepGrey(Case):
    """Grey pictures of 16 and 32 bits turn by any angle and keep their
    depth. Pillow's own turn spoils 16-bit pixels, so a 32-bit copy is turned
    and brought back."""

    def setUp(self):
        # Pillow maps a grey TIFF into memory, and on Windows a mapped file
        # cannot be removed while a failed test still holds its picture. This
        # class has a folder of its own, whose clean-up may fail quietly.
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def deep(self, name, mode, times=1, light=None, dot=False):
        """A grey picture of 20000 (0.25 as a float) with a lighter square of
        50 x 50 at the top left, of 60000 (0.75) or of `light`, or a dot of
        2 x 2 in its place; it becomes the source. `times` multiplies both
        values, which takes a 32-bit picture beyond the white of its kind.
        Made in a 32-bit mode and converted, because pasting a number into a
        16-bit picture writes another number."""
        base, lighter = (0.25, 0.75) if mode == "F" else (20000, 60000)
        if light is not None:
            lighter = light
        im = Image.new("F" if mode == "F" else "I", (200, 100), base * times)
        im.paste(lighter * times, (10, 10, 12, 12) if dot else (0, 0, 50, 50))
        if mode not in ("F", "I"):
            im = im.convert(mode)
        self.source = self.folder / name
        im.save(self.source)

    def turned(self):
        out = self.opened(self.edit([{"op": "rotate", "degrees": 30}])["path"])
        return out.mode, out.size, out.getpixel((112, 94)), out.getpixel((0, 0))

    def test_16_bits_turn_with_the_pixels_right_and_white_corners(self):
        for name, mode in (("scan.png", "I;16"), ("scan.tif", "I;16"), ("scan_be.tif", "I;16B")):
            with self.subTest(name=name):
                self.deep(name, mode)
                self.assertEqual(self.opened(self.source).mode, mode)
                # The middle to the digit, and the corner the white of 16 bits.
                self.assertEqual(self.turned(), (mode, (224, 188), 20000, 65535))

    def test_32_bits_turn_and_the_corners_take_the_white_of_their_kind(self):
        # 65535 for whole numbers and 1.0 for fractions; before the owner's
        # word on it, the lightest value in the picture.
        for name, mode, middle, white in (("depth.tif", "I", 20000, 65535),
                                          ("field.tif", "F", 0.25, 1.0)):
            with self.subTest(name=name):
                self.deep(name, mode)
                self.assertEqual(self.turned(), (mode, (224, 188), middle, white))

    def test_a_right_angle_is_still_exact(self):
        for name, mode, value in (("scan.png", "I;16", 60000), ("field.tif", "F", 0.75)):
            with self.subTest(name=name):
                self.deep(name, mode)
                out = self.opened(self.edit([{"op": "rotate", "degrees": 90}])["path"])
                self.assertEqual((out.mode, out.size), (mode, (100, 200)))
                self.assertEqual(out.getpixel((90, 10)), value)  # the square, at the top right

    # Where 8 bits are needed the picture is scaled, its white becoming 255.
    # Pillow's own way cuts every value over 255 off at white: a 16-bit
    # picture came out of each of these as a white sheet.

    def values(self, path):
        """(mode, the flat middle, where the lighter square is) of a saved
        file; the two as 8-bit grey unless the file is deep grey itself."""
        out = self.opened(path)
        w, h = out.size
        deep = out.mode in ("L", "I", "F") or out.mode.startswith("I;16")
        grey = out if deep else out.convert("L")
        return out.mode, grey.getpixel((w // 2, h // 2)), grey.getpixel((10, 10))

    def test_a_step_that_needs_8_bits_scales_the_picture_and_says_so(self):
        # The same numbers look the same in 16 and in 32 bits. A quarter and
        # three quarters of the white of fractions are 63 and 191.
        pictures = (("scan.png", "I;16", 77, 233), ("scan_be.tif", "I;16B", 77, 233),
                    ("depth.tif", "I", 77, 233), ("field.tif", "F", 63, 191))
        steps = ({"op": "brightness", "factor": 1}, {"op": "contrast", "factor": 1},
                 {"op": "sharpness", "factor": 1}, {"op": "blur", "radius": 0.5},
                 {"op": "text", "text": "x", "position": "bottom-right"})
        for name, mode, middle, square in pictures:
            self.deep(name, mode)
            for step in steps:
                with self.subTest(picture=name, step=step["op"]):
                    done = self.edit([step])
                    got = self.values(done["path"])
                    self.assertEqual(got[0], "L")
                    self.assertAlmostEqual(got[1], middle, delta=1)
                    self.assertAlmostEqual(got[2], square, delta=2)
                    self.assertIn("made 8-bit", done["notes"][0])

    def test_auto_contrast_stretches_what_was_scaled(self):
        self.deep("scan.png", "I;16")
        mode, middle, square = self.values(self.edit([{"op": "auto_contrast"}])["path"])
        self.assertEqual((mode, middle), ("L", 0))
        self.assertGreaterEqual(square, 254)

    def test_grayscale_and_saturation_leave_a_grey_picture_and_its_depth_alone(self):
        self.deep("scan.png", "I;16")
        for step in ({"op": "grayscale"}, {"op": "saturation", "factor": 0.5}):
            with self.subTest(op=step["op"]):
                done = self.edit([step])
                self.assertEqual(self.values(done["path"]), ("I;16", 20000, 60000))
                self.assertIn("nothing to do", done["notes"][0])

    def test_an_8_bit_kind_of_file_gets_the_picture_scaled(self):
        flip = [{"op": "flip", "direction": "vertical"}]  # the middle stays where it is
        self.deep("scan.png", "I;16")
        names = ["scan.jpg", "scan.bmp", "scan.gif"]
        if features.check("webp"):
            names.append("scan.webp")
        for name in names:
            with self.subTest(name=name):
                done = self.edit(flip, save_path=str(self.folder / name))
                self.assertAlmostEqual(self.values(done["path"])[1], 77, delta=3)
        self.deep("depth.tif", "I")
        done = self.edit(flip, save_path=str(self.folder / "depth.jpg"))
        self.assertAlmostEqual(self.values(done["path"])[1], 77, delta=3)

    def test_32_bit_whole_numbers_are_saved_as_a_16_bit_png(self):
        # Pillow 13 will not write its mode I as PNG; this module makes it 16-bit.
        self.deep("depth.tif", "I")
        done = self.edit([{"op": "flip", "direction": "horizontal"}],
                         save_path=str(self.folder / "depth.png"))
        out = self.opened(done["path"])
        self.assertEqual((out.mode, out.getpixel((100, 50)), out.getpixel((190, 10))),
                         ("I;16", 20000, 60000))

    def test_beyond_the_white_of_its_kind_the_white_of_32_bits_is_the_lightest_value(self):
        # Whole numbers over 65535 and fractions over 1 have no other white:
        # cut off at the white of their kind they would be a white sheet. It
        # is read once. A turn overshoots the lightest value, and read again
        # after it the white would have moved and the picture darkened.
        for name, mode in (("depth.tif", "I"), ("field.tif", "F")):
            with self.subTest(name=name):
                self.deep(name, mode, times=10)  # 200000 and 600000, 2.5 and 7.5
                out = self.opened(self.edit([{"op": "rotate", "degrees": 30},
                                             {"op": "brightness", "factor": 1}])["path"])
                self.assertEqual((out.mode, out.getpixel((0, 0))), ("L", 255))
                self.assertAlmostEqual(out.getpixel((112, 94)), 85, delta=1)
                out = self.opened(self.edit([{"op": "rotate", "degrees": 30}],
                                            save_path=str(self.folder / (name + ".jpg")))["path"])
                self.assertGreaterEqual(out.getpixel((0, 0)), 250)
                self.assertAlmostEqual(out.getpixel((112, 94)), 85, delta=3)

    # A turn and a resize overshoot the lightest value in a picture. What a
    # step makes lighter than the white of a 32-bit picture is cut off at it.

    STEPS_THAT_OVERSHOOT = ({"op": "rotate", "degrees": 30}, {"op": "resize", "width": 300},
                            {"op": "resize", "width": 150})

    def test_a_turn_and_a_resize_keep_a_32_bit_picture_within_its_kind(self):
        # A picture that reaches the white of its kind would be saved lying
        # beyond it, where the white is the lightest value again and can
        # move.
        for name, mode, white in (("depth.tif", "I", 65535), ("field.tif", "F", 1.0)):
            self.deep(name, mode, light=white)
            for step in self.STEPS_THAT_OVERSHOOT:
                with self.subTest(name=name, step=step):
                    out = self.opened(self.edit([step])["path"])
                    self.assertEqual((out.mode, out.getextrema()[1]), (mode, white))

    def test_beyond_its_kind_a_turn_and_a_resize_leave_nothing_lighter_than_the_lightest(self):
        # The file kept the overshoot, and whoever read it next found a
        # lighter white in it.
        for name, mode, lightest in (("depth.tif", "I", 600000), ("field.tif", "F", 7.5)):
            self.deep(name, mode, times=10)
            for step in self.STEPS_THAT_OVERSHOOT:
                with self.subTest(name=name, step=step):
                    out = self.opened(self.edit([step])["path"])
                    self.assertEqual((out.mode, out.getextrema()[1]), (mode, lightest))

    def two_ways(self, steps, at):
        """The grey at `at` after `steps` and a step that needs 8 bits in one
        call, and after a second call on what `steps` alone saved as a TIFF."""
        look = [{"op": "brightness", "factor": 1}]
        stem = str(self.source.with_suffix(""))
        one = self.edit(steps + look, save_path=stem + "_one.png")
        kept = self.edit(steps, save_path=stem + "_kept.tif")
        self.source = Path(kept["path"])
        two = self.edit(look, save_path=stem + "_two.png")
        return self.opened(one["path"]).getpixel(at), self.opened(two["path"]).getpixel(at)

    CROP_THE_LIGHTER_PART_AWAY = [{"op": "crop", "left": 100, "top": 0, "right": 200,
                                   "bottom": 100}]

    def test_a_crop_a_shrink_a_turn_and_a_resize_cannot_move_the_white_of_32_bits(self):
        # While the white was the lightest value in the FILE, a crop that
        # left the lightest part out made the result a white sheet for
        # whoever read it next (254 where the call that cropped it gave 85),
        # and shrinking a small light detail lightened it (184). The white of
        # the picture's kind cannot move.
        cases = (("crop", self.CROP_THE_LIGHTER_PART_AWAY, (50, 50)),
                 ("shrink", [{"op": "resize", "width": 50}], (40, 20)),
                 ("turn", [{"op": "rotate", "degrees": 30}], (112, 94)),
                 ("resize", [{"op": "resize", "width": 300}], (150, 75)))
        for name, mode, grey in (("depth.tif", "I", 77), ("field.tif", "F", 63)):
            for label, steps, at in cases:
                with self.subTest(picture=name, step=label):
                    self.deep(f"{label}_{name}", mode, dot=(label == "shrink"))
                    self.assertEqual(self.two_ways(steps, at), (grey, grey))

    def test_beyond_its_kind_a_crop_can_still_move_the_white_of_32_bits(self):
        # Left as it is, and held here so that changing it is a decision.
        # Such a picture's white is the lightest value in its file, and with
        # the part beyond its kind cropped away the result is a picture of
        # its kind. Only a white written into the file would hold it.
        for name, mode, first, second in (("depth.tif", "I", 25, 77), ("field.tif", "F", 21, 63)):
            with self.subTest(picture=name):
                self.deep(name, mode, light=(200000 if mode == "I" else 3.0))
                self.assertEqual(self.two_ways(self.CROP_THE_LIGHTER_PART_AWAY, (50, 50)),
                                 (first, second))

    def test_the_same_numbers_look_the_same_in_16_and_in_32_bits(self):
        seen = []
        for name, mode in (("scan.png", "I;16"), ("depth.tif", "I")):
            self.deep(name, mode)
            seen.append(self.values(self.edit([{"op": "brightness", "factor": 1}])["path"]))
        self.assertEqual(seen, [("L", 77, 233), ("L", 77, 233)])

    def levels(self, path):
        data = self.opened(path).convert("L").tobytes()
        return len(set(data)), min(data), max(data)

    def test_small_numbers_are_dark_and_auto_contrast_stretches_them_at_full_depth(self):
        # A picture that uses a small part of the range of its kind looks
        # dark, as a 16-bit one always did. Auto contrast is how to see it,
        # and it used to stretch the picture after making it 8-bit: a ramp of
        # 256 values, 1000 to 4060, came out in 13 grey levels. It stretches
        # the picture's own numbers now.
        for name, mode in (("ramp32.tif", "I"), ("ramp16.png", "I;16"), ("ramp16be.tif", "I;16B")):
            with self.subTest(picture=name):
                ramp = Image.new("I", (256, 20))
                ramp.putdata([1000 + x * 12 for _ in range(20) for x in range(256)])
                self.source = self.folder / name
                (ramp if mode == "I" else ramp.convert(mode)).save(self.source)
                dark = self.edit([{"op": "brightness", "factor": 1}],
                                 save_path=str(self.source) + ".dark.png")
                self.assertEqual(self.levels(dark["path"]), (13, 3, 15))
                done = self.edit([{"op": "auto_contrast"}],
                                 save_path=str(self.source) + ".auto.png")
                self.assertEqual(self.levels(done["path"]), (256, 0, 255))
                self.assertIn("made 8-bit", done["notes"][0])
        # A mask of 0 and 1 is black as it is, and black and white after it.
        mask = Image.new("I", (40, 20), 0)
        mask.paste(1, (0, 0, 20, 20))
        self.source = self.folder / "mask.tif"
        mask.save(self.source)
        done = self.edit([{"op": "auto_contrast"}], save_path=str(self.source) + ".png")
        self.assertEqual(self.levels(done["path"]), (2, 0, 255))

    def test_32_bit_fractions_are_saved_as_a_16_bit_png_scaled(self):
        # Pillow will not write its mode F as PNG, and a PNG holds no
        # fractions: the picture is scaled, its white becoming 65535. That
        # is 1.0 in a picture of fractions up to 1, and the lightest value
        # in one that goes beyond.
        for times, quarter, three_quarters in ((1, 16384, 49151), (10, 21845, 65535)):
            with self.subTest(times=times):
                self.deep(f"field{times}.tif", "F", times=times)
                done = self.edit([{"op": "flip", "direction": "horizontal"}],
                                 save_path=str(self.folder / f"field{times}.png"))
                out = self.opened(done["path"])
                self.assertEqual((out.mode, out.getpixel((100, 50)), out.getpixel((190, 10))),
                                 ("I;16", quarter, three_quarters))
        # With nothing above zero in it, the picture is black.
        self.source = self.folder / "dark.tif"
        Image.new("F", (20, 10), -1.5).save(self.source)
        done = self.edit([{"op": "flip", "direction": "horizontal"}],
                         save_path=str(self.folder / "dark.png"))
        out = self.opened(done["path"])
        self.assertEqual((out.mode, out.getextrema()), ("I;16", (0, 0)))


class ReplaceTiff(Case):
    """`overwrite` on a grey TIFF that is not compressed. Pillow maps such a
    file into memory and keeps it mapped for as long as the name of the
    opened picture is bound, and on Windows a mapped file cannot be replaced.
    (On the Pi it always could.)"""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    @staticmethod
    def what(path):
        with Image.open(path) as im:  # a name of its own, gone when this returns
            return im.mode, im.size

    def test_overwrite_replaces_an_8_bit_and_a_16_bit_grey_tiff(self):
        for name, im in (("grey8.tif", Image.new("L", (60, 40), 80)),
                         ("grey16.tif", Image.new("I", (60, 40), 20000).convert("I;16"))):
            with self.subTest(name=name):
                self.source = self.folder / name
                im.save(self.source)
                done = self.edit([{"op": "rotate", "degrees": 90}], overwrite=True)
                self.assertTrue(done["replaced"])
                self.assertEqual(self.what(self.source), (im.mode, (40, 60)))
        self.assertEqual(self.files(), ["grey16.tif", "grey8.tif"])


class Lab(Case):
    """A LAB picture, beyond its corners. `"A" in mode` was the module's test
    for an alpha channel, and "LAB" has an A in it."""

    def setUp(self):
        super().setUp()
        self.source = self.folder / "lab.tif"
        Image.new("LAB", (200, 100), (80, 128, 128)).save(self.source)

    def what(self, path):
        out = self.opened(path)
        return out.mode, out.convert("RGB").getpixel((100, 50))

    def test_grayscale_makes_it_grey(self):
        mode, grey = self.what(self.edit([{"op": "grayscale"}])["path"])
        self.assertEqual(mode, "L")
        self.assertTrue(near(grey, (74, 74, 74), 3), grey)

    def test_an_adjustment_and_text_give_it_no_alpha_channel(self):
        for step in ({"op": "brightness", "factor": 1},
                     {"op": "text", "text": "x", "position": "bottom-right"}):
            with self.subTest(op=step["op"]):
                mode, grey = self.what(self.edit([step])["path"])
                self.assertEqual(mode, "RGB")
                self.assertTrue(near(grey, (74, 74, 74), 3), grey)

    def test_it_can_be_saved_as_png_and_as_webp(self):
        names = ["lab.png"] + (["lab.webp"] if features.check("webp") else [])
        for name in names:
            with self.subTest(name=name):
                done = self.edit([{"op": "flip", "direction": "vertical"}],
                                 save_path=str(self.folder / name))
                mode, grey = self.what(done["path"])
                self.assertEqual(mode, "RGB")
                self.assertTrue(near(grey, (74, 74, 74), 3), grey)


class KeyedTransparency(Case):
    """A grey or an RGB PNG that is clear by a transparent COLOUR and has no
    alpha channel. A step that changes the pixels lost the colour, and one
    that resamples them smeared it; the picture now gets an alpha channel
    before such a step."""

    BLOCK = (160, 70, 200, 100)  # 1,200 pixels, at the bottom right

    def setUp(self):
        super().setUp()
        grey = Image.new("L", (200, 100), 80)
        grey.paste(30, self.BLOCK)
        grey.save(self.folder / "grey.png", transparency=30)
        rgb = Image.new("RGB", (200, 100), RED)
        rgb.paste(BLUE, self.BLOCK)
        rgb.save(self.folder / "rgb.png", transparency=BLUE)

    def after(self, name, step):
        """(mode, fully clear pixels, alpha at the top left, pixels less than
        half solid) of the picture `name` after `step`."""
        self.source = self.folder / name
        out = self.opened(self.edit([step])["path"])
        alpha = out.convert("RGBA").getchannel("A")
        data = alpha.tobytes()
        return (out.mode, data.count(0), alpha.getpixel((0, 0)),
                sum(1 for value in data if value < 128))

    def test_a_step_that_changes_the_pixels_keeps_every_clear_pixel(self):
        for name in ("grey.png", "rgb.png"):
            for step in ({"op": "brightness", "factor": 1.2}, {"op": "auto_contrast"},
                         {"op": "text", "text": "Hi", "position": "top-left"}):
                with self.subTest(picture=name, step=step["op"]):
                    mode, clear, _, _ = self.after(name, step)
                    self.assertIn(mode, ("LA", "RGBA"))
                    self.assertEqual(clear, 1200)

    def test_a_resize_a_turn_and_a_blur_keep_the_clear_block_whole(self):
        # With an alpha channel the block keeps its area and gets a soft edge.
        for name in ("grey.png", "rgb.png"):
            with self.subTest(picture=name, step="resize"):
                mode, _, _, block = self.after(name, {"op": "resize", "width": 100})
                self.assertIn(mode, ("LA", "RGBA"))
                self.assertEqual(block, 300)  # a quarter of the 1,200
            with self.subTest(picture=name, step="rotate"):
                _, clear, corner, _ = self.after(name, {"op": "rotate", "degrees": 30})
                self.assertEqual(corner, 0)  # a new corner is clear as well
                self.assertGreater(clear, 22100 + 1000)  # the four corners and the block
            with self.subTest(picture=name, step="blur"):
                mode, _, _, block = self.after(name, {"op": "blur", "radius": 2})
                self.assertIn(mode, ("LA", "RGBA"))
                self.assertTrue(1150 <= block <= 1250, block)

    def test_a_step_that_leaves_the_pixels_alone_keeps_the_colour_itself(self):
        for name, mode in (("grey.png", "L"), ("rgb.png", "RGB")):
            for step in ({"op": "flip", "direction": "horizontal"},
                         {"op": "rotate", "degrees": 90}):
                with self.subTest(picture=name, step=step["op"]):
                    self.assertEqual(self.after(name, step)[:2], (mode, 1200))

    # A TIFF and a WebP hold an alpha channel and nothing else that is clear,
    # and Pillow's GIF writer fails on an RGB picture's transparent colour.
    # Saved with no step that had given it an alpha channel, the picture was
    # solid as a TIFF (the RGB one as a WebP as well), and the RGB one could
    # not be saved as a GIF at all.

    @staticmethod
    def clear(path):
        with Image.open(path) as out:
            return out.convert("RGBA").getchannel("A").tobytes().count(0)

    def test_saved_as_tiff_webp_or_gif_with_no_such_step_it_stays_clear(self):
        flip = [{"op": "flip", "direction": "vertical"}]
        kinds = ["tif", "gif"] + (["webp"] if features.check("webp") else [])
        for name in ("grey.png", "rgb.png"):
            self.source = self.folder / name
            for kind in kinds:
                with self.subTest(picture=name, saved_as=kind):
                    done = self.edit(flip, save_path=str(self.folder / f"{name}.{kind}"))
                    self.assertEqual(self.clear(done["path"]), 1200)

    def test_a_palette_pictures_clear_entry_is_an_alpha_channel_in_a_tiff(self):
        flip = [{"op": "flip", "direction": "vertical"}]
        pal = Image.new("RGB", (200, 100), RED)
        pal.paste(BLUE, self.BLOCK)
        pal = pal.quantize(8)
        self.source = self.folder / "pal.gif"
        pal.save(self.source, transparency=pal.getpixel((180, 90)))
        done = self.edit(flip, save_path=str(self.folder / "pal.tif"))
        self.assertEqual(self.clear(done["path"]), 1200)
        # One with nothing clear in it is the palette TIFF it always was.
        self.source = self.folder / "solid.gif"
        pal.save(self.source)
        done = self.edit(flip, save_path=str(self.folder / "solid.tif"))
        with Image.open(done["path"]) as out:
            mode = out.mode
        self.assertEqual(mode, "P")


class DeepKey(Case):
    """A 16-bit grey PNG that is clear by one grey LEVEL. There is no 16-bit
    grey with an alpha channel, and the level is a 16-bit number: scaled to 8
    bits, the picture kept it, and it matched no pixel. After a step that
    needs 8 bits nothing was clear, nor in a GIF or a WebP; a JPEG and a BMP
    showed the level's grey; a resize and a turn smeared the clear block. The
    picture now becomes 8-bit grey with an alpha channel wherever its pixels
    are changed or resampled, and in the kinds of file that hold 8 bits."""

    BLOCK = (160, 70, 200, 100)  # 1,200 pixels, at the bottom right
    LEVEL = 50000

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # see DeepGrey
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        im = Image.new("I", (200, 100), 20000)  # made in 32 bits, as in DeepGrey
        im.paste(60000, (0, 0, 50, 50))
        im.paste(self.LEVEL, self.BLOCK)
        self.source = self.folder / "scan.png"
        im.convert("I;16").save(self.source, transparency=self.LEVEL)

    def after(self, step, save_as=None):
        """(mode, fully clear pixels, alpha at the top left, pixels less than
        half solid, the step's note) of the picture after `step`."""
        options = {"save_path": str(self.folder / save_as)} if save_as else {}
        done = self.edit([step], **options)
        out = self.opened(done["path"])
        alpha = out.convert("RGBA").getchannel("A")
        data = alpha.tobytes()
        return (out.mode, data.count(0), alpha.getpixel((0, 0)),
                sum(1 for value in data if value < 128), done["notes"][0])

    def test_the_picture_is_16_bit_and_clear_by_its_level(self):
        opened = self.opened(self.source)
        self.assertEqual((opened.mode, opened.info.get("transparency")), ("I;16", self.LEVEL))

    def test_a_step_that_needs_8_bits_keeps_every_clear_pixel(self):
        for step in ({"op": "brightness", "factor": 1.2}, {"op": "contrast", "factor": 1.1},
                     {"op": "sharpness", "factor": 2}, {"op": "auto_contrast"},
                     {"op": "text", "text": "Hi", "position": "top-right"}):
            with self.subTest(step=step["op"]):
                mode, clear, _, _, note = self.after(step)
                self.assertIn(mode, ("LA", "RGBA"))
                self.assertEqual(clear, 1200)
                self.assertIn("made 8-bit", note)

    def test_a_resize_a_turn_and_a_blur_keep_the_clear_block_whole(self):
        # Kept as a level, the block shrank to its middle: 1,000 of its 1,200
        # pixels were clear after a turn.
        mode, _, _, block, note = self.after({"op": "resize", "width": 100})
        self.assertEqual((mode, block), ("LA", 300))  # a quarter of the 1,200
        self.assertIn("made 8-bit", note)
        mode, clear, corner, _, note = self.after({"op": "rotate", "degrees": 30})
        self.assertEqual((mode, corner), ("LA", 0))  # a new corner is clear as well
        self.assertGreater(clear, 22100 + 1000)  # the four corners and the block
        self.assertIn("made 8-bit", note)
        mode, _, _, block, _ = self.after({"op": "blur", "radius": 2})
        self.assertIn(mode, ("LA", "RGBA"))
        self.assertTrue(1150 <= block <= 1250, block)

    def test_an_8_bit_kind_of_file_lays_it_on_white_or_keeps_it_clear(self):
        flip = {"op": "flip", "direction": "horizontal"}  # the block goes to the bottom left
        for kind in ("jpg", "bmp"):
            with self.subTest(saved_as=kind):
                done = self.edit([flip], save_path=str(self.folder / ("scan." + kind)))
                grey = self.opened(done["path"]).convert("L")
                self.assertGreaterEqual(grey.getpixel((20, 85)), 250)  # it was 194
                self.assertAlmostEqual(grey.getpixel((100, 50)), 77, delta=3)  # 20000 of 65535
        for kind in ["gif"] + (["webp"] if features.check("webp") else []):
            with self.subTest(saved_as=kind):
                self.assertEqual(self.after(flip, "scan." + kind)[1], 1200)

    def test_a_step_that_leaves_the_pixels_alone_keeps_16_bits_and_the_level(self):
        for step, block in (({"op": "flip", "direction": "horizontal"}, (0, 70, 40, 100)),
                            ({"op": "rotate", "degrees": 90}, (0, 160, 30, 200)),
                            ({"op": "crop", "left": 100, "top": 50, "right": 200, "bottom": 100},
                             (60, 20, 100, 50))):
            with self.subTest(step=step["op"]):
                out = self.opened(self.edit([step])["path"])
                self.assertEqual((out.mode, out.info.get("transparency")), ("I;16", self.LEVEL))
                self.assertEqual(out.crop(block).getextrema(), (self.LEVEL, self.LEVEL))

    def test_a_tiff_keeps_the_16_bits_and_has_nowhere_to_put_the_level(self):
        # Left as it is: a TIFF knows no clear grey level, and Pillow no
        # 16-bit grey with an alpha channel.
        done = self.edit([{"op": "flip", "direction": "horizontal"}],
                         save_path=str(self.folder / "scan.tif"))
        out = self.opened(done["path"])
        self.assertEqual((out.mode, out.info.get("transparency")), ("I;16", None))
        self.assertEqual(out.getpixel((20, 85)), self.LEVEL)


class BadSteps(Case):
    def test_each_is_a_sentence_and_nothing_is_written(self):
        cases = [
            ([], "non-empty"),
            ("rotate", "non-empty"),
            ([{"op": "spin"}], "unknown op"),
            (["rotate"], "must be an object"),
            ([{"op": "rotate"}], "'degrees' is required"),
            ([{"op": "rotate", "degrees": "a lot"}], "must be a number"),
            ([{"op": "flip", "direction": "sideways"}], "direction"),
            ([{"op": "crop", "left": 10, "top": 0, "right": 5, "bottom": 9}], "left < right"),
            ([{"op": "crop", "left": 0.5, "top": 0, "right": 5, "bottom": 9}], "whole number"),
            ([{"op": "resize"}], "give 'width'"),
            ([{"op": "resize", "width": 0}], "1 to"),
            ([{"op": "brightness", "factor": 11}], "0 to 10"),
            ([{"op": "blur", "radius": 0}], "0.1 to 100"),
            ([{"op": "grayscale"}] * (image_edit.MAX_OPERATIONS + 1), "at most"),
        ]
        before = self.files()
        for steps, words in cases:
            with self.subTest(steps=str(steps)[:60]):
                with self.assertRaises(image_edit.EditError) as caught:
                    self.edit(steps)
                self.assertIn(words, str(caught.exception))
        self.assertEqual(self.files(), before)

    def test_op_names_in_any_case(self):
        self.assertEqual(image_edit.parse_operations([{"op": "GrayScale"}]),
                         [{"op": "grayscale"}])


class Saving(Case):
    def test_beside_the_original_numbered_and_the_original_kept(self):
        original = self.source.read_bytes()
        first = self.edit([{"op": "grayscale"}])
        second = self.edit([{"op": "grayscale"}])
        self.assertEqual(first["path"].name, "wide_edited.png")
        self.assertEqual(second["path"].name, "wide_edited_2.png")
        self.assertEqual(self.source.read_bytes(), original)

    def test_a_taken_save_path_needs_overwrite(self):
        taken = self.picture("taken.png", size=(10, 10))
        with self.assertRaises(image_edit.EditError) as caught:
            self.edit([{"op": "grayscale"}], save_path=str(taken))
        self.assertIn("already exists", str(caught.exception))
        done = self.edit([{"op": "grayscale"}], save_path=str(taken), overwrite=True)
        self.assertTrue(done["replaced"])
        self.assertEqual(self.opened(taken).size, (400, 200))

    def test_overwrite_alone_replaces_the_original_and_leaves_no_temporary_file(self):
        self.edit([{"op": "rotate", "degrees": 90}], overwrite=True)
        self.assertEqual(self.opened(self.source).size, (200, 400))
        self.assertEqual(self.files(), ["wide.png"])

    def test_the_extension_decides_the_kind(self):
        self.assertEqual(self.edit([{"op": "grayscale"}],
                                   save_path=str(self.folder / "out.jpg"))["format"], "JPEG")
        self.assertEqual(self.edit([{"op": "grayscale"}],
                                   save_path=str(self.folder / "bare"))["path"].name, "bare.png")
        for bad in ("out.xyz", "no_such_folder/x.png"):
            with self.assertRaises(image_edit.EditError):
                self.edit([{"op": "grayscale"}], save_path=str(self.folder / bad))

    def test_paths_relative_to_the_home_folder(self):
        with mock.patch.object(Path, "home", return_value=self.folder):
            done = image_edit.edit_file("wide.png", [{"op": "grayscale"}],
                                        save_path="relative.png")
        self.assertEqual(done["path"], self.folder / "relative.png")

    def test_transparent_to_jpeg_lies_on_white(self):
        self.source = self.folder / "clear.png"
        Image.new("RGBA", (20, 20), (0, 0, 0, 0)).save(self.source)
        done = self.edit([{"op": "flip", "direction": "vertical"}],
                         save_path=str(self.folder / "clear.jpg"))
        self.assertTrue(near(self.opened(done["path"]).getpixel((10, 10)), (255, 255, 255), 5))

    def test_a_webcam_style_jpeg(self):
        self.source = self.picture("photo.jpg", size=(640, 360), kind="JPEG")
        done = self.edit([{"op": "resize", "width": 320}])
        self.assertEqual(done["size"], (320, 180))

    def test_not_an_image_and_no_file(self):
        (self.folder / "bad.png").write_text("not an image")
        for path, words in ((self.folder / "bad.png", "could not read"),
                            (self.folder / "none.png", "no file"),
                            (self.folder, "is a folder")):
            with self.assertRaises(image_edit.EditError) as caught:
                image_edit.edit_file(str(path), [{"op": "grayscale"}])
            self.assertIn(words, str(caught.exception))
        with self.assertRaises(image_edit.EditError):
            image_edit.edit_file("", [{"op": "grayscale"}])

    def test_several_frames_are_refused(self):
        self.source = self.folder / "moving.gif"
        frames = [Image.new("RGB", (10, 10), colour) for colour in (RED, BLUE, (0, 200, 0))]
        frames[0].save(self.source, save_all=True, append_images=frames[1:])
        with self.assertRaises(image_edit.EditError) as caught:
            self.edit([{"op": "grayscale"}])
        self.assertIn("3 frames", str(caught.exception))


class PhotoDetails(Case):
    def phone_photo(self):
        im = Image.new("RGB", (400, 200), RED)
        im.paste(BLUE, (0, 0, 50, 50))
        exif = Image.Exif()
        exif[0x0112] = 6  # to be turned 90 degrees clockwise when shown
        exif[0x010F] = "TestCam"
        inner = exif.get_ifd(0x8769)
        inner[0x9003] = "2026:12:11 09:00:00"
        inner[0xA002], inner[0xA003] = 400, 200
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        self.source = self.folder / "phone.jpg"
        im.save(self.source, format="JPEG", exif=exif.tobytes(), icc_profile=profile)
        return profile

    def test_orientation_applied_the_rest_kept(self):
        profile = self.phone_photo()
        done = self.edit([{"op": "crop", "left": 0, "top": 0, "right": 100, "bottom": 100}])
        self.assertIn("orientation", done["notes"][0])
        out = self.opened(done["path"])
        exif = out.getexif()
        self.assertIn(exif.get(0x0112, 1), (None, 1))
        self.assertEqual(exif.get(0x010F), "TestCam")
        inner = exif.get_ifd(0x8769)
        self.assertEqual(inner.get(0x9003), "2026:12:11 09:00:00")
        self.assertNotIn(0xA002, inner)
        self.assertEqual(out.info.get("icc_profile"), profile)

    def test_a_grey_result_has_no_colour_profile(self):
        self.phone_photo()
        out = self.opened(self.edit([{"op": "grayscale"}])["path"])
        self.assertNotIn("icc_profile", out.info)
        self.assertEqual(out.getexif().get(0x010F), "TestCam")


class Text(Case):
    def setUp(self):
        super().setUp()
        self.source = self.folder / "black.png"
        Image.new("RGB", (600, 400), (0, 0, 0)).save(self.source)

    def ink(self, steps):
        done = self.edit(steps)
        out = self.opened(done["path"])
        return done, out, out.convert("L").point(lambda v: 255 if v > 20 else 0).getbbox()

    def test_named_positions(self):
        expected = {"top-left": lambda b: b[0] < 60 and b[1] < 60,
                    "top-right": lambda b: b[2] > 540 and b[1] < 60,
                    "bottom-left": lambda b: b[0] < 60 and b[3] > 340,
                    "bottom-right": lambda b: b[2] > 540 and b[3] > 340,
                    "center": lambda b: abs((b[0] + b[2]) / 2 - 300) < 6
                    and abs((b[1] + b[3]) / 2 - 200) < 6}
        for position, fits in expected.items():
            with self.subTest(position=position):
                _, _, box = self.ink([{"op": "text", "text": "Hello", "position": position,
                                       "outline": "none"}])
                self.assertTrue(fits(box), box)

    def test_x_and_y(self):
        _, _, box = self.ink([{"op": "text", "text": "Hello", "x": 250, "y": 150,
                               "outline": "none"}])
        self.assertTrue(0 <= box[0] - 250 <= 5 and 0 <= box[1] - 150 <= 3, box)

    def test_the_defaults(self):
        done, out, _ = self.ink([{"op": "text", "text": "HHHH", "position": "center"}])
        self.assertIn("size 27", done["notes"][0])  # 400 / 15
        self.assertIn((255, 255, 255), {c for _, c in out.getcolors(1_000_000)})

    def test_half_transparent_and_a_band(self):
        _, out, _ = self.ink([{"op": "text", "text": "IIII", "position": "center",
                               "size": 120, "color": "#ffffff80", "outline": "none"}])
        brightest = max(v for _, v in out.convert("L").getcolors(1_000_000))
        self.assertTrue(110 <= brightest <= 145, brightest)
        _, out, box = self.ink([{"op": "text", "text": "Hi", "position": "top-left",
                                 "background": "red", "outline": "none", "size": 40}])
        self.assertEqual(out.getpixel((box[0] + 1, box[1] + 1)), (255, 0, 0))

    def test_outside_refused_partly_outside_said(self):
        before = self.files()
        with self.assertRaises(image_edit.EditError) as caught:
            self.edit([{"op": "text", "text": "gone", "x": 900, "y": 10}])
        self.assertIn("wholly outside", str(caught.exception))
        self.assertEqual(self.files(), before)
        done, _, _ = self.ink([{"op": "text", "text": "cut off here", "x": 560, "y": 10}])
        self.assertIn("PARTLY OUTSIDE", done["notes"][0])

    def test_lines_and_a_grey_picture(self):
        done, _, _ = self.ink([{"op": "text", "text": "one\nthree three",
                                "position": "center"}])
        self.assertNotIn(".0x", done["notes"][0])
        self.source = self.folder / "grey.png"
        Image.new("L", (100, 100), 0).save(self.source)
        out = self.opened(self.edit([{"op": "text", "text": "A", "x": 10, "y": 10,
                                      "color": "red"}])["path"])
        self.assertEqual(out.mode, "L")

    def test_bad_text_steps(self):
        cases = [
            ({"op": "text", "position": "top"}, "'text' must be"),
            ({"op": "text", "text": "a"}, "give 'position'"),
            ({"op": "text", "text": "a", "position": "top", "x": 1, "y": 1}, "not both"),
            ({"op": "text", "text": "a", "x": 1}, "'y' is required"),
            ({"op": "text", "text": "a", "position": "upper"}, "unknown position"),
            ({"op": "text", "text": "a", "position": "top", "color": "blurple"}, "not a colour"),
            ({"op": "text", "text": "a", "position": "top", "font": "no_such_font_xyz"},
             "was not found"),
            ({"op": "text", "text": "a", "position": "top", "size": 3}, "'size' must be"),
            ({"op": "text", "text": "a", "position": "top", "margin": -1}, "negative"),
        ]
        before = self.files()
        for step, words in cases:
            with self.subTest(step=str(step)[:60]):
                with self.assertRaises(image_edit.EditError) as caught:
                    self.edit([step])
                self.assertIn(words, str(caught.exception))
        self.assertEqual(self.files(), before)

    def test_a_font_by_path(self):
        fonts = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
                 Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
        font = next((f for f in fonts if f.is_file()), None)
        if font is None:
            self.skipTest("no font file on this machine (the Pi has none)")
        done, _, _ = self.ink([{"op": "text", "text": "Font", "position": "center",
                                "font": str(font)}])
        self.assertIn("text 'Font'", done["notes"][0])


class TheAnswer(Case):
    def test_words_only_naming_the_file_its_size_and_the_steps(self):
        answer = tools.edit_image({"path": str(self.source),
                                   "operations": [{"op": "rotate", "degrees": 90}]})
        self.assertIsInstance(answer, str)
        self.assertIn(str(self.folder / "wide_edited.png"), answer)
        self.assertIn("200x400 pixels", answer)
        self.assertIn("the original was 400x200", answer)
        self.assertIn("rotated 90 degrees clockwise", answer)
        self.assertIn("The original file is unchanged.", answer)

    def test_an_error_says_nothing_was_written(self):
        with self.assertRaises(ValueError) as caught:
            tools.edit_image({"path": str(self.source), "operations": [{"op": "spin"}]})
        self.assertIn("Nothing was written.", str(caught.exception))
        self.assertIs(type(caught.exception), ValueError)


if __name__ == "__main__":
    unittest.main()
