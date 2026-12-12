"""Editing an image file: what the edit_image tool does (see tools.py).

A list of steps is applied to the file in one go, with Pillow, and the result
is written to a new file beside it unless the model asks for another name or
to replace a file. Nothing is shown to anyone: the tool answers in words (the
new file, its size, what each step did), and the model looks at the result
with view_image only if it wants to.

Pillow is not one of the program's two pinned packages. It is on the Pi for
the watch's YOLOE detector (requirements-yoloe.txt), and it is imported here
only when an edit runs, so the program starts as before; edit_image is
offered only where Pillow can be found (tools.py).

The rules:
- The original is kept unless `overwrite` is true. Without a `save_path` the
  result is `<stem>_edited<ext>` beside it (then `_edited_2`, `_3`, ...). A
  `save_path` that exists is refused unless `overwrite` is true.
- Every step is checked before the file is opened, and the whole list before
  anything is written, so a bad step leaves no file behind. A new file is
  opened for exclusive creation; a replaced one is written to a temporary
  file first and then moved over it, so a failed save leaves it whole.
- Rotation is clockwise. A multiple of 90 degrees is exact and turns the
  canvas with the picture; any other angle makes the canvas larger so that
  nothing is cut off. What fills the new corners follows from the picture
  as it is at that step, not from the kind of file it will be saved as:
  transparent where it has an alpha channel (or is still a palette picture),
  white otherwise. A kind of file that cannot hold transparency (JPEG, BMP)
  then has them white.
- What is clear in a picture stays clear where the kind of file can hold it:
  PNG, WebP and TIFF as it is, a GIF as its one clear palette entry (every
  pixel less than half solid). A TIFF and a WebP know an alpha channel and
  nothing else, so a picture that is clear by one transparent colour or
  palette entry is given one on its way into them. A JPEG and a BMP cannot
  hold anything clear: there the picture is laid on white, however it was
  clear.
- Grey pictures of 16 and 32 bits keep their depth where a step or a kind of
  file can hold it: a turn by any angle (a 16-bit one as a 32-bit copy,
  because Pillow's own turn spoils 16-bit pixels), a flip, a crop, a resize;
  grayscale and saturation, which have nothing to do on a grey picture; a
  TIFF, and 16 bits of it as a PNG (a picture of fractions is scaled into
  them, its white becoming 65535). A step that works on 8-bit pixels (the
  other adjustments, blur, auto contrast, text) and a kind of file that
  holds 8 bits get the picture scaled, its white becoming 255, and the
  step's note says so. Pillow's own conversion would cut it off to a white
  sheet. Auto contrast stretches the picture's own numbers, before they are
  made 8-bit. A 32-bit picture's white is that of its kind: 1.0 for
  fractions, 65535 for whole numbers. It does not depend on what a file
  holds, so a crop, a shrink or a turn cannot move it. A turn and a resize
  overshoot it, and what they make lighter than it is cut off at it, which
  keeps the picture within its kind. Only a picture whose values go beyond
  the white of its kind has the lightest value in it for a white, read once
  when the file is opened.
- A grey or an RGB picture that is clear by one transparent colour gets an
  alpha channel before a step that changes or resamples its pixels. A 16-bit
  grey picture can be clear by one grey level, and there is no 16-bit grey
  with an alpha channel: such a step makes it 8-bit grey with one, and so
  does a kind of file that holds 8 bits. A flip, a crop, a quarter turn and
  a PNG keep its 16 bits and its level; a TIFF keeps the 16 bits and has
  nowhere to put the level.
- Numbers (crop, resize, a text step's x / y and size) are pixels of the
  full-size image as it is at that step.
- A photo's EXIF orientation is applied first. The rest of its EXIF goes
  back into the new file without the orientation tag (or a viewer would turn
  the picture again) and without the stored width and height (wrong after a
  crop). Its colour profile goes back while the picture keeps its kind of
  colour (a grey result of a colour photo has none).
- Text is drawn on a transparent layer laid over the picture, so a colour
  with transparency blends. The default font is Pillow's own, which needs no
  fonts installed (the Pi has none); `font` takes the path of a font file.
"""

import math
import os
import tempfile
from pathlib import Path

OPERATIONS = ("rotate", "flip", "crop", "resize", "grayscale", "brightness", "contrast",
              "saturation", "sharpness", "blur", "auto_contrast", "text")

# What the result can be saved as, by extension.
SAVE_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".bmp": "BMP",
                ".gif": "GIF", ".webp": "WEBP", ".tif": "TIFF", ".tiff": "TIFF"}
# Which of those keep an EXIF block and a colour profile when Pillow writes them.
EXIF_FORMATS = ("JPEG", "PNG", "WEBP", "TIFF")
ICC_FORMATS = ("JPEG", "PNG", "WEBP", "TIFF")

MAX_SOURCE_BYTES = 100 * 1024 * 1024  # a larger file is not opened
MAX_EDGE = 20_000  # the longest side a resize may make
MAX_OPERATIONS = 30
JPEG_QUALITY = 92
FACTOR_RANGE = (0.0, 10.0)  # brightness, contrast, saturation, sharpness; 1 = as it was
BLUR_RANGE = (0.1, 100.0)
MAX_TEXT_CHARS = 1000
TEXT_SIZE_RANGE = (4, 2000)
OUTLINE_RANGE = (0, 200)
# A text step's named places: (across, down).
TEXT_POSITIONS = {
    "top-left": ("left", "top"), "top": ("center", "top"), "top-right": ("right", "top"),
    "left": ("left", "middle"), "center": ("center", "middle"), "right": ("right", "middle"),
    "bottom-left": ("left", "bottom"), "bottom": ("center", "bottom"),
    "bottom-right": ("right", "bottom"),
}

_ORIENTATION = 0x0112
_EXIF_IFD = 0x8769
_STORED_SIZE = (0xA002, 0xA003)  # PixelXDimension, PixelYDimension


class EditError(ValueError):
    """What was wrong, in a sentence for the model. Nothing has been written."""


def pillow_present() -> bool:
    """Whether Pillow can be imported here, without importing it."""
    import importlib.util

    return importlib.util.find_spec("PIL") is not None


def _resolve(path_text: str) -> Path:
    """A path as the other tools take it: '~' expanded, and a relative path
    taken from the home folder, where the shell tool starts."""
    path = Path(path_text.strip()).expanduser()
    return path if path.is_absolute() else Path.home() / path


# --- checking the steps -------------------------------------------------------

def _number(step, key, index):
    value = step.get(key)
    if value is None or value == "":
        raise EditError(f"step {index} ({step.get('op')}): '{key}' is required.")
    if isinstance(value, bool):
        raise EditError(f"step {index} ({step.get('op')}): '{key}' must be a number.")
    try:
        return float(value)
    except (TypeError, ValueError):
        raise EditError(f"step {index} ({step.get('op')}): '{key}' must be a number, "
                        f"not {value!r}.") from None


def _whole(step, key, index, required=True):
    if not required and step.get(key) in (None, ""):
        return None
    value = _number(step, key, index)
    if value != int(value):
        raise EditError(f"step {index} ({step.get('op')}): '{key}' must be a whole "
                        f"number of pixels, not {value:g}.")
    return int(value)


def _in_range(value, bounds, what, index, op):
    low, high = bounds
    if not low <= value <= high:
        raise EditError(f"step {index} ({op}): '{what}' must be {low:g} to {high:g} "
                        f"(got {value:g}).")


def parse_operations(operations) -> list:
    """The model's steps, checked, each reduced to what its op uses.
    Raises EditError."""
    if not isinstance(operations, list) or not operations:
        raise EditError("'operations' must be a non-empty list of steps, for example "
                        "[{\"op\": \"rotate\", \"degrees\": 90}].")
    if len(operations) > MAX_OPERATIONS:
        raise EditError(f"at most {MAX_OPERATIONS} steps in one call "
                        f"({len(operations)} given).")
    steps = []
    for index, step in enumerate(operations, 1):
        if not isinstance(step, dict):
            raise EditError(f"step {index} must be an object with an 'op', not {step!r}.")
        op = str(step.get("op") or "").strip().lower()
        if op not in OPERATIONS:
            raise EditError(f"step {index}: unknown op {step.get('op')!r}; the ops are "
                            f"{', '.join(OPERATIONS)}.")
        step = dict(step, op=op)
        if op == "rotate":
            steps.append({"op": op, "degrees": _number(step, "degrees", index)})
        elif op == "flip":
            direction = str(step.get("direction") or "").strip().lower()
            if direction not in ("horizontal", "vertical"):
                raise EditError(f"step {index} (flip): 'direction' must be 'horizontal' "
                                "(left and right swapped) or 'vertical' (upside down).")
            steps.append({"op": op, "direction": direction})
        elif op == "crop":
            box = [_whole(step, key, index) for key in ("left", "top", "right", "bottom")]
            if box[0] < 0 or box[1] < 0 or box[2] <= box[0] or box[3] <= box[1]:
                raise EditError(f"step {index} (crop): need 0 <= left < right and "
                                f"0 <= top < bottom (got {box}).")
            steps.append({"op": op, "box": tuple(box)})
        elif op == "resize":
            width = _whole(step, "width", index, required=False)
            height = _whole(step, "height", index, required=False)
            if width is None and height is None:
                raise EditError(f"step {index} (resize): give 'width', 'height' or both "
                                "(one alone keeps the proportions).")
            for name, value in (("width", width), ("height", height)):
                if value is not None:
                    _in_range(value, (1, MAX_EDGE), name, index, op)
            steps.append({"op": op, "width": width, "height": height})
        elif op in ("brightness", "contrast", "saturation", "sharpness"):
            factor = _number(step, "factor", index)
            _in_range(factor, FACTOR_RANGE, "factor", index, op)
            steps.append({"op": op, "factor": factor})
        elif op == "blur":
            radius = _number(step, "radius", index)
            _in_range(radius, BLUR_RANGE, "radius", index, op)
            steps.append({"op": op, "radius": radius})
        elif op == "text":
            steps.append(_parse_text(step, index))
        else:  # grayscale, auto_contrast
            steps.append({"op": op})
    return steps


def _colour(step, key, index, default=None):
    """An RGBA colour from a name or hex (#rgb, #rrggbb, #rrggbbaa); None when
    it is absent with no default, or 'none'."""
    from PIL import ImageColor

    raw = step.get(key)
    if raw in (None, ""):
        raw = default
    if raw is None or str(raw).strip().lower() in ("none", "transparent"):
        return None
    try:
        rgb = ImageColor.getrgb(str(raw).strip())
    except (ValueError, AttributeError):
        raise EditError(f"step {index} (text): '{key}' {raw!r} is not a colour; use a name "
                        "(white, black, yellow) or hex (#ff8800, or #ff880080 for half "
                        "transparent).") from None
    return tuple(rgb) + ((255,) if len(rgb) == 3 else ())


def load_font(spec: str, size: int):
    """Pillow's own font when `spec` is empty, else the font file it names
    (a path, '~' and the home folder as for other paths, or a file name
    Pillow finds among the system's fonts). Raises EditError."""
    from PIL import ImageFont

    if not spec:
        return ImageFont.load_default(size=size)
    candidates = [str(_resolve(spec)), spec]
    if "." not in os.path.basename(spec):
        candidates += [spec + ".ttf", spec + ".otf", spec + ".ttc"]
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise EditError(f"font {spec!r} was not found; give the path of a .ttf or .otf file, "
                    "or leave 'font' out for the built-in font.")


def _parse_text(step, index):
    text = step.get("text")
    if not isinstance(text, str) or not text.strip():
        raise EditError(f"step {index} (text): 'text' must be the words to draw "
                        "(\\n starts a new line).")
    text = text.replace("\r\n", "\n")
    if len(text) > MAX_TEXT_CHARS:
        raise EditError(f"step {index} (text): at most {MAX_TEXT_CHARS} characters "
                        f"({len(text)} given).")
    position = str(step.get("position") or "").strip().lower().replace("_", "-")
    position = {"centre": "center", "middle": "center"}.get(position, position)
    has_xy = step.get("x") not in (None, "") or step.get("y") not in (None, "")
    if position and has_xy:
        raise EditError(f"step {index} (text): give 'position' or 'x' and 'y', not both.")
    x = y = None
    if has_xy:
        x, y = _whole(step, "x", index), _whole(step, "y", index)
    elif not position:
        raise EditError(f"step {index} (text): give 'position' (one of "
                        f"{', '.join(TEXT_POSITIONS)}) or 'x' and 'y'.")
    elif position not in TEXT_POSITIONS:
        raise EditError(f"step {index} (text): unknown position {step.get('position')!r}; "
                        f"the positions are {', '.join(TEXT_POSITIONS)}.")
    size = _whole(step, "size", index, required=False)
    if size is not None:
        _in_range(size, TEXT_SIZE_RANGE, "size", index, "text")
    margin = _whole(step, "margin", index, required=False)
    if margin is not None and margin < 0:
        raise EditError(f"step {index} (text): 'margin' cannot be negative.")
    outline_width = _whole(step, "outline_width", index, required=False)
    if outline_width is not None:
        _in_range(outline_width, OUTLINE_RANGE, "outline_width", index, "text")
    font = str(step.get("font") or "").strip()
    if font:
        load_font(font, 12)  # a font that will not load stops the edit before it starts
    return {"op": "text", "text": text, "position": position or None, "x": x, "y": y,
            "size": size, "margin": margin,
            "color": _colour(step, "color", index, "white"),
            "outline": _colour(step, "outline", index, "black"),
            "outline_width": outline_width,
            "background": _colour(step, "background", index),
            "font": font}


# --- applying them ------------------------------------------------------------

def _corner_fill(im, white=None):
    """What a rotation by an odd angle fills the new corners with:
    transparent where the picture can be, white where it cannot. White is
    given in the picture's own kind of colour:
    - A CMYK picture counts ink, so its white is no ink at all; the three
      255s that are white in RGB mean full ink there, and Pillow adds full
      black to them.
    - In LAB and in YCbCr white is full lightness with nothing on the two
      colour axes; the three 255s are orange in the one and pink in the
      other.
    - In a grey picture of 16 or 32 bits it is that picture's white (see
      white_of), which `white` carries when it has been read already."""
    if im.mode == "RGBA":
        return (255, 255, 255, 0)
    if im.mode in ("LA", "PA"):
        return (255, 0)
    if im.mode == "L":
        return 255
    if im.mode == "1":
        return 1
    if im.mode == "CMYK":
        return (0, 0, 0, 0)
    if im.mode in ("LAB", "YCbCr"):
        return (255, 128, 128)
    if is_deep_grey(im):
        return white_of(im) if white is None else white
    return (255, 255, 255)


def _has_alpha(im) -> bool:
    """Whether the picture has an alpha channel. Asking for an "A" in the
    mode's name is not the same: "LAB" has one and no alpha channel."""
    return im.mode in ("RGBA", "LA", "PA")


def is_deep_grey(im) -> bool:
    """A grey picture of more than 8 bits: of 16 (I;16, in either byte
    order) or of 32 (I for whole numbers, F for fractions)."""
    return im.mode in ("I", "F") or im.mode.startswith("I;16")


# The white of each kind of 32-bit grey picture: fractions run from 0 to 1,
# and whole numbers are taken for 16-bit numbers kept in a wider type.
WHITE_OF_KIND = {"F": 1.0, "I": 65535}


def white_of(im):
    """The value that is white in a grey picture of 16 or 32 bits. In 16
    bits it is 65535.

    A 32-bit picture has the white of its kind (WHITE_OF_KIND) wherever its
    values fit: 1.0 for fractions that go no higher than 1, and 65535 for
    whole numbers that go no higher than that, so that the same numbers look
    the same in 16 and in 32 bits. That white does not depend on what a file
    holds, so a crop, a shrink or a turn cannot move it.

    A picture whose values go beyond the white of its kind has no white but
    the lightest value in it: cut off at 1.0 or at 65535 it would be a white
    sheet. For such a picture the white is read once, when the file is
    opened, and carried through the steps, because a turn or a resize
    overshoots it; and a crop that leaves the lightest part out still moves
    it for whoever reads the result next.

    In short: the white of its kind, or the lightest value where that is
    lighter."""
    if im.mode.startswith("I;16"):
        return 65535
    return max(WHITE_OF_KIND[im.mode], im.getextrema()[1])


def _clear_level(im):
    """The grey level that is clear in a grey picture of 16 or 32 bits (a
    16-bit PNG can name one), as a number of that picture, or None."""
    level = im.info.get("transparency")
    if is_deep_grey(im) and isinstance(level, int) and not isinstance(level, bool):
        return level
    return None


def grey8(im, white=None, stretch=False):
    """A grey picture of 16 or 32 bits as one of 8 bits, scaled so that its
    white becomes 255. Pillow's own conversion does not scale: it cuts every
    value over 255 off at white, which turns such a picture into a white
    sheet. A 16-bit picture goes by way of a 32-bit copy, as in a turn.

    With `stretch` the darkest value in the picture becomes 0 and the
    lightest 255, whatever its white is: what auto contrast asks for, worked
    out on the picture's own numbers before they are made 8-bit. Stretched
    afterwards, a picture that uses a small part of its range is left with
    the few grey levels it was squeezed into first. A picture of one value
    throughout has nothing to stretch and is scaled by its white.

    A picture that is clear by one grey level comes back with an alpha
    channel (mode LA), clear where its pixels had that level. The level is a
    16-bit number and means nothing on 8-bit pixels: left with the picture
    it matches none of them, and written into a PNG it names another grey
    as clear. So it is looked for here, before the scaling, and is not
    passed on."""
    from PIL import Image, ImageMath

    if white is None:
        white = white_of(im)
    level = _clear_level(im)
    wide = im.convert("I") if im.mode.startswith("I;16") else im
    darkest, lightest = wide.getextrema() if stretch else (0, 0)
    if lightest > darkest:
        # Half is added because Pillow cuts the fraction off and does not round.
        step = 255.0 / (lightest - darkest)
        out = wide.point(lambda value: value * step + (0.5 - darkest * step)).convert("L")
    elif white <= 0:
        out = Image.new("L", im.size, 0)
    else:
        out = wide.point(lambda value: value * (255.0 / white)).convert("L")
    out.info.pop("transparency", None)
    if level is not None:
        solid = ImageMath.lambda_eval(
            lambda args: args["notequal"](args["im"], level) * 255, im=wide)
        out.putalpha(solid.convert("L"))
    return out


def _grey16(im, white=None):
    """A grey picture of 32-bit fractions as one of 16 bits, scaled so that
    its white becomes 65535: what a PNG is given, which holds whole numbers
    of up to 16 bits and no fractions (Pillow will not write mode F as PNG).
    A picture of whole numbers keeps its numbers there and is not scaled.
    Half is added before Pillow cuts the fraction off, which rounds it, and
    the way is by 32 bits: taken straight to 16, every pixel comes out
    255."""
    from PIL import Image

    if white is None:
        white = white_of(im)
    if white <= 0:
        return Image.new("I;16", im.size, 0)
    scaled = im.point(lambda value: value * (65535.0 / white) + 0.5)
    return scaled.convert("I").convert("I;16")


def _held_at_white(im, white):
    """A 32-bit grey picture with nothing in it lighter than its white, for
    after a step that overshoots (a turn by an odd angle, a resize).
    Pictures of 8 and 16 bits are cut off at their white by their own type.
    A 32-bit one keeps the overshoot, and as its white is the lightest value
    in it, a file saved with the overshoot has a lighter white for whoever
    reads it next and looks darker to them. What a step makes darker than
    the picture was stays, as it does in any picture.

    The cut also keeps a picture within its kind (see white_of). One that
    reaches 65535, or 1.0, overshoots it in a turn; saved like that, the
    file would lie beyond the white of its kind, where the white is the
    lightest value again and can move."""
    if white is None or im.mode not in ("I", "F"):
        return im
    from PIL import ImageMath

    top = int(white) if im.mode == "I" else float(white)
    held = ImageMath.lambda_eval(lambda args: args["min"](args["im"], top), im=im)
    held.info = dict(im.info)
    return held


def _alpha_in_place_of_key(im):
    """A grey or an RGB picture can be clear by one transparent COLOUR
    instead of an alpha channel. A step that changes the pixels loses that
    colour and one that resamples them smears it, so before such a step the
    picture is given an alpha channel in its place."""
    if im.mode in ("L", "RGB") and "transparency" in im.info:
        return im.convert("LA" if im.mode == "L" else "RGBA")
    return im


def _alpha_for_what_is_clear(im):
    """A picture that is clear by one transparent colour or palette entry,
    with an alpha channel in its place. A TIFF and a WebP hold nothing else
    that is clear: written as it is, such a picture is solid there."""
    if im.mode == "P" and "transparency" in im.info:
        return im.convert("RGBA")
    return _alpha_in_place_of_key(im)


def _made_8_bit(im) -> str:
    """What the note of a step ends with when the step had to make a grey
    picture of 16 or 32 bits into one of 8."""
    bits = "16" if im.mode.startswith("I;16") else "32"
    return f" (the {bits}-bit picture was made 8-bit for this)"


def _keeping_alpha(im, change):
    """Apply `change` to the colour of an RGBA picture and keep its alpha."""
    if im.mode != "RGBA":
        return change(im)
    alpha = im.getchannel("A")
    out = change(im.convert("RGB"))
    out.putalpha(alpha)
    return out


def apply_operations(im, steps, white=None):
    """Apply checked steps to a Pillow image. Returns (image, notes), a short
    note per step. Raises EditError for a step the picture cannot take.
    `white` is the white of a grey picture of 16 or 32 bits; it is read from
    the picture here when it is not given."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    enhancers = {"brightness": ImageEnhance.Brightness, "contrast": ImageEnhance.Contrast,
                 "saturation": ImageEnhance.Color, "sharpness": ImageEnhance.Sharpness}
    if white is None and is_deep_grey(im):
        white = white_of(im)
    notes = []
    for index, step in enumerate(steps, 1):
        op = step["op"]
        made_8_bit = ""
        if op in ("blur", "auto_contrast") or op in enhancers:  # these work on 8-bit pixels
            if is_deep_grey(im):
                if op == "saturation":  # a grey picture: no colour to change, no depth to lose
                    notes.append("saturation: nothing to do, a grey picture has no colour")
                    continue
                made_8_bit = _made_8_bit(im)
                im = grey8(im, white, stretch=(op == "auto_contrast"))
            im = _alpha_in_place_of_key(im)
            if im.mode not in ("RGB", "RGBA", "L"):
                im = im.convert("RGBA" if _has_alpha(im) or "transparency" in im.info
                                else "RGB")
        if op == "rotate":
            # Clockwise for the model; Pillow turns the other way.
            turn = (-step["degrees"]) % 360
            exact = {90: Image.Transpose.ROTATE_90, 180: Image.Transpose.ROTATE_180,
                     270: Image.Transpose.ROTATE_270}
            if turn == 0:
                notes.append("rotate by a whole turn: nothing to do")
                continue
            if turn in exact:
                im = im.transpose(exact[turn])
            else:
                if im.mode == "P":
                    im = im.convert("RGBA")
                if _clear_level(im) is not None:
                    # The turn would smear the one clear grey level, and 16
                    # bits have no alpha channel: 8-bit grey with one, as for
                    # a step that works on 8-bit pixels.
                    made_8_bit = _made_8_bit(im)
                    im = grey8(im, white)
                im = _alpha_in_place_of_key(im)
                fill = _corner_fill(im, white)
                if im.mode.startswith("I;16"):
                    # Pillow's own turn spoils 16-bit pixels, so a 32-bit copy
                    # is turned and brought back to the mode the picture had,
                    # which cuts values off at 65535. Not by way of plain
                    # I;16: a big-endian picture comes out of that as 255.
                    depth = im.mode
                    im = im.convert("I").rotate(turn, resample=Image.BICUBIC, expand=True,
                                                fillcolor=fill).convert(depth)
                else:
                    im = _held_at_white(
                        im.rotate(turn, resample=Image.BICUBIC, expand=True, fillcolor=fill),
                        white)
            way = "clockwise" if step["degrees"] > 0 else "anticlockwise"
            notes.append(f"rotated {abs(step['degrees']):g} degrees {way}, "
                         f"now {im.size[0]}x{im.size[1]}{made_8_bit}")
        elif op == "flip":
            if step["direction"] == "horizontal":
                im = ImageOps.mirror(im)
                notes.append("flipped horizontally (left and right swapped)")
            else:
                im = ImageOps.flip(im)
                notes.append("flipped vertically (upside down)")
        elif op == "crop":
            left, top, right, bottom = step["box"]
            w, h = im.size
            if right > w or bottom > h:
                raise EditError(f"step {index} (crop): the box {list(step['box'])} reaches "
                                f"outside the image, which is {w}x{h} pixels at that step.")
            im = im.crop((left, top, right, bottom))
            notes.append(f"cropped to {right - left}x{bottom - top}, from x={left}, y={top}")
        elif op == "resize":
            w, h = im.size
            width, height = step["width"], step["height"]
            if width is None:
                width = max(1, round(w * height / h))
            elif height is None:
                height = max(1, round(h * width / w))
            if max(width, height) > MAX_EDGE:
                raise EditError(f"step {index} (resize): {width}x{height} is over the "
                                f"{MAX_EDGE:,}-pixel limit.")
            if im.mode == "P":
                im = im.convert("RGBA" if "transparency" in im.info else "RGB")
            if _clear_level(im) is not None:  # as in a turn: the level would be smeared
                made_8_bit = _made_8_bit(im)
                im = grey8(im, white)
            im = _alpha_in_place_of_key(im)
            im = _held_at_white(im.resize((width, height), Image.LANCZOS), white)
            notes.append(f"resized from {w}x{h} to {width}x{height}{made_8_bit}")
        elif op == "grayscale":
            if is_deep_grey(im):  # grey as it is: its depth is left alone
                notes.append("grayscale: nothing to do, the picture is grey already")
                continue
            if im.mode == "LAB":  # Pillow gets from LAB to grey only by way of RGB
                im = im.convert("RGB")
            im = im.convert("LA" if _has_alpha(im) else "L")
            notes.append("made grey")
        elif op in enhancers:
            factor = step["factor"]
            im = _keeping_alpha(im, lambda picture: enhancers[op](picture).enhance(factor))
            notes.append(f"{op} x{factor:g}{made_8_bit}")
        elif op == "blur":
            im = im.filter(ImageFilter.GaussianBlur(step["radius"]))
            notes.append(f"blurred, radius {step['radius']:g}{made_8_bit}")
        elif op == "auto_contrast":
            im = _keeping_alpha(im, ImageOps.autocontrast)
            notes.append(f"auto contrast{made_8_bit}")
        elif op == "text":
            im, note = draw_text(im, step, index, white)
            notes.append(note)
    return im, notes


def draw_text(im, step, index, white=None):
    """Draw a checked text step. Returns (image, note). The picture keeps its
    mode: a grey one gets grey text, a transparent one keeps its clear parts.
    A grey picture of 16 or 32 bits is made 8-bit for it, scaled by `white`,
    and one that is clear by a transparent colour gets an alpha channel."""
    from PIL import Image, ImageDraw

    made_8_bit = ""
    if is_deep_grey(im):
        made_8_bit = _made_8_bit(im)
        im = grey8(im, white)
    im = _alpha_in_place_of_key(im)
    w, h = im.size
    short = min(w, h)
    size = step["size"] or max(12, round(short / 15))
    font = load_font(step["font"], size)
    outline = step["outline"]
    if outline is None:
        stroke = 0
    elif step["outline_width"] is not None:
        stroke = step["outline_width"]
    else:
        stroke = max(1, round(size / 18))
    across, down = TEXT_POSITIONS.get(step["position"] or "", ("left", "top"))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    style = {"font": font, "stroke_width": stroke, "align": across}
    # Measured lines can come back in fractions of a pixel: round outwards.
    x0, y0, x1, y1 = draw.multiline_textbbox((0, 0), step["text"], **style)
    x0, y0, x1, y1 = math.floor(x0), math.floor(y0), math.ceil(x1), math.ceil(y1)
    text_w, text_h = x1 - x0, y1 - y0
    pad = max(2, round(size / 4)) if step["background"] else 0
    if step["position"]:
        margin = step["margin"] if step["margin"] is not None else round(short * 0.03)
        edge = margin + pad
        left = {"left": edge, "center": (w - text_w) // 2, "right": w - edge - text_w}[across]
        top = {"top": edge, "middle": (h - text_h) // 2, "bottom": h - edge - text_h}[down]
    else:
        left, top = step["x"], step["y"]
    box = (left - pad, top - pad, left + text_w + pad, top + text_h + pad)
    if box[2] <= 0 or box[3] <= 0 or box[0] >= w or box[1] >= h:
        raise EditError(f"step {index} (text): the text ({text_w}x{text_h} pixels at size "
                        f"{size}) would lie wholly outside the image, which is {w}x{h} "
                        "pixels at that step.")
    if step["background"]:
        draw.rectangle(box, fill=step["background"])
    draw.multiline_text((left - x0, top - y0), step["text"], fill=step["color"],
                        stroke_fill=outline, **style)
    mode = im.mode
    out = Image.alpha_composite(im.convert("RGBA"), layer)
    if mode in ("RGB", "L", "LA"):
        out = out.convert(mode)
    elif mode != "RGBA":
        out = out.convert("RGBA" if _has_alpha(im) or "transparency" in im.info else "RGB")
    shown = step["text"].replace("\n", " / ")
    if len(shown) > 40:
        shown = shown[:37] + "..."
    where = step["position"] or f"x={left}, y={top}"
    note = f"text {shown!r} at {where}, size {size}, {text_w}x{text_h} pixels"
    if box[0] < 0 or box[1] < 0 or box[2] > w or box[3] > h:
        note += ", PARTLY OUTSIDE the picture and cut off there"
    return out, note + made_8_bit


# --- where the result goes ---------------------------------------------------------

def _free_name(path: Path) -> Path:
    candidate = path.with_name(f"{path.stem}_edited{path.suffix}")
    number = 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}_edited_{number}{path.suffix}")
        number += 1
    return candidate


def output_path(source: Path, save_path: str, overwrite: bool):
    """(where the result goes, whether that replaces a file). Raises EditError."""
    if save_path:
        target = _resolve(save_path)
        if not target.suffix:
            target = target.with_name(target.name + source.suffix)
        if target.is_dir():
            raise EditError(f"save_path {target} is a folder; give a file name.")
        if target.exists():
            if not overwrite:
                raise EditError(f"{target} already exists; pass overwrite true to replace "
                                "it, or give another save_path.")
            return target, True
        if not target.parent.is_dir():
            raise EditError(f"the folder {target.parent} does not exist.")
        return target, False
    if overwrite:
        return source, True
    return _free_name(source), False


def save_format(target: Path) -> str:
    kind = SAVE_FORMATS.get(target.suffix.lower())
    if not kind:
        raise EditError(f"cannot save as {target.suffix or 'a file without an extension'}; "
                        f"use one of {', '.join(sorted(SAVE_FORMATS))}.")
    return kind


def _colour_kind(mode: str) -> str:
    if mode in ("1", "L", "LA", "I", "F") or mode.startswith("I;16"):
        return "grey"
    return "cmyk" if mode == "CMYK" else "rgb"


def kept_metadata(im):
    """(EXIF bytes or None, colour profile or None, the picture's kind of
    colour), read after the orientation has been applied."""
    exif_bytes = None
    try:
        exif = im.getexif()
        exif.pop(_ORIENTATION, None)
        try:
            inner = exif.get_ifd(_EXIF_IFD)
            for tag in _STORED_SIZE:
                inner.pop(tag, None)
        except Exception:  # an odd block is written back as it is
            pass
        if len(exif):
            exif_bytes = exif.tobytes()
    except Exception:  # an unreadable block is left out, not a failure
        exif_bytes = None
    return exif_bytes, im.info.get("icc_profile"), _colour_kind(im.mode)


GIF_CLEAR_UNDER = 128  # in a GIF, an alpha below this is clear and the rest is solid


def _gif_keeping_clear(im):
    """A picture with an alpha channel as the palette picture a GIF holds,
    with what was clear in it still clear. A GIF knows clear and solid and
    nothing between: the picture gets up to 255 colours, and one more
    palette entry stands for every pixel that is less than half solid. A
    picture with nothing clear in it becomes an ordinary GIF.

    The clear entry comes straight after the picture's own colours. Pillow
    tidies the palette of a small GIF and writes a large one's as it is, so
    an entry far beyond the colours in use would be outside the colour table
    that the file declares."""
    rgba = im.convert("RGBA")
    clear = rgba.getchannel("A").point(lambda alpha: 255 if alpha < GIF_CLEAR_UNDER else 0)
    out = rgba.convert("RGB").quantize(colors=255)
    if clear.getbbox():
        palette = out.getpalette()
        entry = len(palette) // 3
        out.putpalette(palette + [255, 255, 255])
        out.paste(entry, mask=clear)
        out.info["transparency"] = entry
    return out


def _can_be_clear(im) -> bool:
    """Whether the picture can have clear pixels: an alpha channel, or a
    transparent colour named in its info (of a palette, a grey or an RGB
    picture)."""
    return _has_alpha(im) or "transparency" in im.info


def _laid_on_white(im):
    """The picture on a white ground, for a kind of file without
    transparency, where a clear pixel would show the colour under it."""
    from PIL import Image

    rgba = im.convert("RGBA")
    white = Image.new("RGB", rgba.size, (255, 255, 255))
    white.paste(rgba, mask=rgba.getchannel("A"))
    return white


def _storable(im, kind, white=None):
    """The picture in a mode `kind` can hold. JPEG and BMP have no
    transparency, so a picture that can have clear pixels is laid on white;
    a GIF has one clear palette entry (see _gif_keeping_clear).

    A grey picture of 16 or 32 bits keeps its depth as a TIFF, and 16 bits
    of it as a PNG: one of 32-bit whole numbers is cut off at 65535 there
    (Pillow 13 will not write its mode I as PNG at all), and one of
    fractions is scaled (see _grey16). The kinds of file that hold 8 bits
    get it scaled, `white` being its white (see grey8); what comes back is
    an 8-bit picture like any other, with an alpha channel if a grey level
    was clear in it, and the rules below apply to it.

    A TIFF and a WebP hold an alpha channel and nothing else that is clear
    (see _alpha_for_what_is_clear)."""
    if is_deep_grey(im):
        if kind == "PNG" and im.mode == "I":
            return im.convert("I;16")
        if kind == "PNG" and im.mode == "F":
            return _grey16(im, white)
        if kind not in ("JPEG", "BMP", "GIF", "WEBP"):
            return im
        im = grey8(im, white)
    if kind in ("TIFF", "WEBP"):
        im = _alpha_for_what_is_clear(im)
    if kind == "JPEG":
        if _can_be_clear(im):
            return _laid_on_white(im)
        if im.mode not in ("RGB", "L", "CMYK"):
            return im.convert("RGB")
    elif kind == "BMP":
        if _can_be_clear(im):
            return _laid_on_white(im)
        if im.mode not in ("RGB", "L", "1", "P"):
            return im.convert("RGB")
    elif kind == "GIF" and im.mode not in ("P", "L", "1"):
        # An RGB picture can be clear by one colour, and Pillow's GIF writer
        # fails on that: it gets an alpha channel first, like any other.
        im = _alpha_in_place_of_key(im)
        return _gif_keeping_clear(im) if _has_alpha(im) else im.convert("RGB").quantize()
    elif im.mode in ("CMYK", "LAB", "YCbCr") and kind in ("PNG", "WEBP"):
        return im.convert("RGB")  # neither kind of file holds these kinds of colour
    return im


def write_image(im, target: Path, kind: str, replaces: bool, metadata=None, white=None) -> int:
    """Write the picture; returns its size in bytes. `white` is the white of
    a grey picture of 16 or 32 bits."""
    im = _storable(im, kind, white)
    options = {"quality": JPEG_QUALITY} if kind in ("JPEG", "WEBP") else {}
    if metadata:
        exif_bytes, profile, colour = metadata
        if exif_bytes and kind in EXIF_FORMATS:
            options["exif"] = exif_bytes
        if profile and kind in ICC_FORMATS and _colour_kind(im.mode) == colour:
            options["icc_profile"] = profile
    if replaces:
        handle, temporary = tempfile.mkstemp(prefix=".edit_image_", suffix=target.suffix,
                                             dir=target.parent)
        try:
            with os.fdopen(handle, "wb") as out:
                im.save(out, format=kind, **options)
            os.replace(temporary, target)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
    else:
        try:
            with open(target, "xb") as out:
                im.save(out, format=kind, **options)
        except FileExistsError:
            raise EditError(f"{target} appeared while the edit was running; nothing was "
                            "overwritten.") from None
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    return target.stat().st_size


def edit_file(path_text, operations, save_path="", overwrite=False) -> dict:
    """The whole edit. Returns {"path", "format", "size", "source_size",
    "bytes", "notes", "replaced"}; raises EditError, with nothing written."""
    if not isinstance(path_text, str) or not path_text.strip():
        raise EditError("'path' must be the path of an image file.")
    source = _resolve(path_text)
    if source.is_dir():
        raise EditError(f"{source} is a folder, not an image file.")
    if not source.is_file():
        raise EditError(f"there is no file at {source}")
    if source.stat().st_size > MAX_SOURCE_BYTES:
        raise EditError(f"{source} is over {MAX_SOURCE_BYTES // (1024 * 1024)} MB.")
    if not pillow_present():
        raise EditError("Pillow is not installed here, so images cannot be edited.")
    steps = parse_operations(operations)
    target, replaces = output_path(source, str(save_path or "").strip(), bool(overwrite))
    kind = save_format(target)
    from PIL import Image, ImageOps

    try:
        with Image.open(source) as opened:
            frames = getattr(opened, "n_frames", 1)
            if frames > 1:
                raise EditError(f"{source.name} has {frames} frames (an animation or a "
                                "multi-page file); only single pictures are edited.")
            opened.load()
            source_size = opened.size
            try:
                turned = opened.getexif().get(_ORIENTATION, 1) not in (None, 1)
            except Exception:
                turned = False
            im = ImageOps.exif_transpose(opened)
            metadata = kept_metadata(im)
    except EditError:
        raise
    except Exception as error:
        raise EditError(f"could not read {source} as an image ({error}).") from None
    # Pillow maps a grey file that is not compressed into memory, and keeps it
    # mapped for as long as the name `opened` is bound, closed or not. Windows
    # will not replace a mapped file, so `overwrite` failed there on such a
    # TIFF. `im` is a copy that holds its own pixels.
    del opened
    # The white of a grey picture of 16 or 32 bits, read before a step can
    # overshoot it.
    white = white_of(im) if is_deep_grey(im) else None
    im, notes = apply_operations(im, steps, white)
    # What goes back into the file is only what kept_metadata chose.
    im.info.pop("exif", None)
    im.info.pop("icc_profile", None)
    written = write_image(im, target, kind, replaces, metadata, white)
    if turned:
        notes.insert(0, "the photo's orientation tag applied first")
    return {"path": target, "format": kind, "size": im.size, "source_size": source_size,
            "bytes": written, "notes": notes, "replaced": replaces}


def describe(done: dict) -> str:
    """The tool's answer: the new file, its size and what each step did."""
    width, height = done["size"]
    source_w, source_h = done["source_size"]
    verb = "Replaced" if done["replaced"] else "Saved"
    text = (f"{verb} {done['path']}: {done['format']}, {width}x{height} pixels (the "
            f"original was {source_w}x{source_h}), {done['bytes']:,} bytes. Steps: "
            + "; ".join(done["notes"]) + ".")
    if not done["replaced"]:
        text += " The original file is unchanged."
    return text
