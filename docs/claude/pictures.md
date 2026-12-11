# Pictures

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- `view_image` (in `tools.py`, since 2026-11-20, at the owner's request) is
  the one way a picture reaches the model. Its result is not text but a list
  of two blocks: a line naming the file, and an `image` block with the
  file's bytes in base64. `Agent._run_tool` passes a list on as the
  `tool_result`'s content. The API takes that (checked on Haiku with SDK
  2.8.0; no beta header).
- The kind of picture is read from the file's first bytes, not from its
  name: JPEG, PNG, GIF, WebP. A file over `MAX_IMAGE_BYTES` (3.5 MB) is
  refused with the reason, because the API's limit is 5 MB after encoding.
  A path may be absolute, start with `~`, or be relative to the home
  folder, where the shell tool also starts. Nothing is resized: there is no
  image library on the Pi, and none is wanted (see "Conventions").
- A picture is billed by its pixels. A 1920 x 1080 photo was about 2,800
  input tokens on Haiku and on Sonnet 5.5. It stays in the history, so every
  later call of the run carries it (read from the cache).
- Three places must not treat it as text, and do not: the saved chat's
  `.json` keeps a note in its place (`chats._clean_result_content`, which
  was there already; the line naming the file is kept), `--debug` and
  `--dry-run` print only how long its data is (`api._without_image_data`),
  and the history's size estimate counts it as a picture inside a tool
  result too (`history.estimate_content_tokens`). The transcript `.txt`
  never held tool results.
- The tool's description is model-facing text: it says that this is how the
  robot sees, and never to describe an image it has not looked at.
- MyAgent attaches images to an instruction or a message. That is still not
  here: a picture gets in only as a file on the Pi that the model asks to
  see.
- When the owner asks to see a photo the Pi took, on a PC, run
  `.venv/Scripts/python.exe scripts/pi_photo.py` there (since 2026-11-22).
  It copies the Pi's newest photo to `~/RobotPhotos` on the PC and opens it
  in the PC's own viewer. `NAME.jpg` after it takes that photo instead,
  `--file F.jpg` one that is already on the PC, `--no-open` leaves the
  viewer shut.
  - Why a script and not a copy: a frame of the webcam's MJPG stream is a
    JPEG file without its Huffman tables (it has no `FF C4` segment). The
    stream's convention is that the standard tables are meant. The API and
    lenient decoders fill them in. Windows' decoder does not: the viewer
    opened and showed no picture, and GDI+ said "A generic error occurred".
  - So the script writes `NAME_viewable.jpg` beside the copy, with the
    standard tables (420 bytes) put in front of the picture data, and opens
    that. The picture data is not touched and the photo as it came is kept.
  - It will not put photos inside the checkout or inside a folder that
    OneDrive copies. It only reads from the Pi (`ssh` for the newest name,
    `scp` for the file).
  - Nothing was changed on the Pi, at the owner's word ("no stuff needed on
    the Pi"): the `take-photo` skill still saves frames as they come, so
    every photo needs this on Windows.
  - `tests/test_pi_photo.py` (21 tests, on every machine) gives it a
    stand-in for `ssh` and `scp`. No test decodes a picture: that was looked
    at by hand, on the desktop, with two photos.

## The webcam

Moved here from `CLAUDE.md`, "Conventions", on 2026-12-11.

- Attached since 2026-11-20: a Logitech Brio 100 webcam on the Pi's USB
  port: the data port of the Zero 2 W, from 2026-11-22 the one port of
  the 3 A+, and since 2026-12-07 one of the four of the Pi 4 (see "Target
  device"). As `config.txt` stands, its `dtoverlay=dwc2,dr_mode=host` is
  under `[cm5]` and applies to none of the three boards. The
  kernel's `uvcvideo` driver takes it as `/dev/video0` (`/dev/video1` is its
  metadata; the `/dev/video10` and up are the Pi's own codecs, not cameras),
  and its microphone as a USB sound card. It offers YUYV and MJPG up to
  1920 x 1080. Nothing in the repo takes photos: the robot does that with
  the shell tool, told how by its `take-photo` skill, and looks at the file
  with the `view_image` tool. A photo needs nothing
  installed, since an MJPG frame is a JPEG file as it comes:
  `v4l2-ctl -d /dev/video0
  --set-fmt-video=width=1920,height=1080,pixelformat=MJPG --stream-mmap
  --stream-skip=30 --stream-count=1 --stream-to=/tmp/photo.jpg` (the 30
  frames skipped give the camera a second to set its exposure). The user is
  in the `video` group. Photos are personal: never put one in the repo, and
  on a PC keep them out of folders that OneDrive copies (on the laptop
  Pictures is one; the first went to `RobotPhotos` in the user's home folder
  there). `scripts/pi_photo.py` fetches one to `~/RobotPhotos` on either PC
  and makes it viewable on Windows (see "Pictures"). The same goes for
  sound recordings from its microphone: `scripts/pi_sound.py` fetches one to
  `~/RobotSound` and plays it (see "Sound"). The microphone is also what
  the `microphone_listen` tool listens through (see "Hearing").

## Editing a picture

- `edit_image` (in `tools.py`, the work in `robot/image_edit.py`, since
  2026-12-11, at the owner's request) edits an image file on the Pi in one
  call: a list of steps, run in order. The steps: `rotate` (degrees
  clockwise), `flip` (horizontal or vertical), `crop`, `resize` (one side
  alone keeps the proportions), `grayscale`, `brightness`, `contrast`,
  `saturation`, `sharpness` (a factor, 1 = as it was), `blur` (a radius),
  `auto_contrast`, and `text` (a caption, label, date or watermark).
- It is blind, at the owner's word: the Pi shows no pictures, so the tool
  answers in words alone (the new file, its width and height, what each
  step did) and sends no picture back. The model can still look at the
  result with `view_image`, which sends the picture to the API, when an
  instruction asks it to. The description says nothing about showing.
- The original is kept: the result is `<name>_edited.<ext>` beside it
  (`_edited_2`, ... when taken), or `save_path`, whose extension picks the
  kind (`.jpg .png .webp .bmp .gif .tif`). A `save_path` that exists, or
  the original itself, is replaced only with `overwrite` true, through a
  temporary file moved over it. A new file is created exclusively. Paths
  are taken as `view_image` takes them: `~`, or relative to the home folder.
- Every step is checked before the file is opened, and all of them before
  anything is written: a bad step, or a crop or a text that falls outside
  the picture at its step, leaves no file behind, and the error ends with
  "Nothing was written."
- A multiple of 90 degrees is exact and turns the canvas with the picture;
  another angle makes the canvas larger and fills its new corners (the
  next point). Numbers (crop, resize, a text step's x / y and size) are
  pixels of the full-size picture as it is at that step.
- The new corners of a turn by an odd angle, as of 2026-12-12. What fills
  them follows from the picture as it is at that step, not from the kind
  of file it is saved as. Measured on saved files, a turn by 30 degrees,
  on the laptop with Pillow 13.0.0:
  - A picture without transparency (RGB, grey, 1-bit, CMYK): white, as
    PNG, JPEG, BMP, TIFF and WebP alike. A photo saved as PNG has white
    corners, not transparent ones.
  - A picture with an alpha channel (RGBA, grey with alpha): transparent
    as PNG, WebP, TIFF and, since later that day, GIF (see "A GIF keeps
    what is clear", below); white as JPEG and BMP, which cannot hold
    transparent corners.
  - A palette picture (a GIF, an 8-bit PNG) is made RGBA for the turn, so
    its corners are transparent as PNG, WebP, TIFF and GIF, and white as
    JPEG and BMP. When a step before the turn has made it RGB (a resize,
    an adjustment, text) or grey, they are white.
  Every line of this list was measured again after the change to GIF.
- Two things about those corners were wrong until 2026-12-12 and were put
  right at the owner's word, as in MyAgent's copy the same day. A CMYK
  picture's corners came out BLACK: `_corner_fill` gave it the three 255s
  that are white in RGB, which in CMYK mean full ink, and Pillow adds full
  black to them; a CMYK picture's white is no ink, `(0, 0, 0, 0)`. And the
  `degrees` field said "corners transparent, or white in a JPEG", which a
  photo saved as PNG does not get; it now says what the point above says,
  in words the owner was shown first.
- Found by the same measuring and left as it is, nobody having asked:
  - YCbCr and LAB pictures (a rare TIFF) get coloured corners, pink and
    orange, from the same three 255s (seen on pictures made in memory;
    `(255, 128, 128)` is white in both).
  - 16- and 32-bit grey pictures (Pillow's modes I;16, I and F) cannot be
    turned by an odd angle: Pillow refuses the fill ("color must be int or
    single-element tuple"; for F, "must be real number, not tuple") and
    nothing is written. A fill that fits would not be enough: Pillow's own
    bicubic turn of an I;16 picture that was 20000 throughout gave 65322
    at its centre, so the refusal is the better of the two.
  - A GIF with a transparent colour, saved as GIF again, lost all of its
    transparency after a step that makes it RGBA: a turn by an odd angle,
    a resize, an adjustment, text (2,000 clear pixels before, none after).
    A flip, a crop and a turn by 90 degrees kept them, and so did saving
    the result as PNG. `grayscale` keeps them as PNG, GIF and WebP, and
    loses them as TIFF. Put right later the same day: the next point.
  - A picture with clear pixels saved as BMP shows the colour that lay
    under them (a BMP has no transparency, and unlike a JPEG the picture
    is not laid on white). The new corners of a turn are white there only
    because the colour under them is white. Found on 2026-12-12 with the
    GIF change, and left.
- A GIF keeps what is clear, since 2026-12-12, at the owner's word, as in
  MyAgent's copy the same day. A result saved as GIF used to go through a
  plain `quantize()`, which drops the alpha: a GIF with a transparent
  colour came back solid after any step that had made it RGBA, and a PNG
  with an alpha channel saved as `.gif` lost its transparency too. A GIF
  knows clear and solid and nothing between, so now the picture gets up to
  255 colours and one more palette entry, the clear one, for every pixel
  that is less than half solid (`_gif_keeping_clear`, `GIF_CLEAR_UNDER`).
  A picture with nothing clear is written as before.
  - The clear entry comes straight after the picture's own colours. A
    fixed entry 255 was tried first and was wrong on a large picture:
    Pillow tidies the palette of a small GIF and writes a large one's as
    it is, and at 800 x 600 in two colours the file declared a colour
    table of 4 entries while naming entry 255 as the clear one. Pillow
    read that back; another program need not.
  - Handing the RGBA picture to Pillow's own GIF writer was tried too: it
    keeps the fully clear pixels and leaves a half-clear one solid.
  - What follows: the new corners of a turn are clear in a GIF as well
    (the list above), so a GIF without transparency, turned by 30 degrees
    and saved as GIF, has clear corners where it had white ones. The
    `degrees` field names GIF beside PNG, WebP and TIFF; its other words
    are as they were.
  - Measured after the change, on the laptop with Pillow 13.0.0, a GIF of
    2,000 clear pixels saved as GIF again: a flip, a crop and a turn by 90
    degrees 2,000, as before; brightness, auto contrast, text and
    grayscale 2,000; a blur of radius 2 1,997; a resize to half the size
    500; a turn by 30 degrees 24,111, the four corners and the patch. A
    PNG whose alpha channel holds 1,200 clear pixels, saved as `.gif`:
    1,200.
- A photo's EXIF orientation is applied first; the rest of its EXIF (date,
  camera) is written back without the orientation tag and without the
  stored width and height, and its colour profile while the picture keeps
  its kind of colour. The webcam's photos have neither; Pillow reads them
  as they come (the missing Huffman tables, above, are no trouble to it),
  and the file it writes is a complete JPEG, which Windows' viewer opens.
- Text: one of nine named positions (set in by `margin`, by default 3% of
  the shorter side) or `x` / `y`; `size` (by default 1/15 of the shorter
  side), `color` (names or hex, `#rrggbbaa` for transparency; white), an
  `outline` (black, `none` for none), a `background` box, `\n` for more
  lines. It is drawn on a transparent layer laid over the picture. The Pi
  has no fonts installed, so the default is Pillow's own (Aileron, Latin
  letters); `font` takes the path of a `.ttf` / `.otf` file.
- Pillow is not one of the two pinned packages: it is on the Pi for YOLOE
  (`requirements-yoloe.txt`, 13.0.0 on the Pi and both PCs that day).
  `image_edit.py` imports it only when an edit runs, and the tool is
  offered only where it can be found (`image_edit.pillow_present`). Not run
  alongside other tools (it writes). The watch's instruction blocks it
  (`watch.BLOCKED_TOOLS`); the `Watch` instruction already on the Pi was
  made before, from the older list, and was left as it is.
- A port of MyAgent's tool of the same day, with its rules; MyAgent's
  returns the edited picture to its model, this one does not.
- Compared with MyAgent's on 2026-12-11, on the laptop: the same schema
  (the four inputs, the twelve steps and their 22 fields, the same two
  required), the same saving rules, and the same pictures. Seven sets of
  steps (rotate by 90 and by 33, crop, flip, resize, the four adjustments,
  grey, blur, auto contrast, text by position and by x / y) were run
  through both modules on one made-up picture, saved as PNG and as JPEG:
  all fourteen results were the same pixel for pixel. The code itself was
  written again (three small helpers alone are the same), with comments of
  its own. What differs: MyAgent's sends the picture back and is one of its
  Desktop tools; the wording of the description; and a relative path,
  which MyAgent takes from the folder it was started in and this one from
  the home folder. Text is drawn with whatever font the machine has, so
  it can look different on the Pi.
- Why no picture comes back: sending it would add its tokens (up to about
  1,600 for a photo scaled down) to every edit, and they would stay in the
  conversation, while a rotate, a resize or an adjustment is known from
  the words alone. Where the result depends on the picture (a crop around
  something, text at x / y) the model has to choose to look with
  `view_image`. One sentence in the description saying so was put to the
  owner on 2026-12-11 and not decided: not added.
- Checked on the Pi on 2026-12-11 with `claude-haiku-5-5` (see `state.md`):
  one call with two steps, US$0.0024, the file right when read back. The
  tests pass there with deprecation warnings made errors (Pillow 13).
- `tests/test_image_edit.py` (49 tests; all but six skipped without
  Pillow): each step on real files, the corners of a turn by an odd angle
  read back from the saved file, what stays clear in a result saved as
  GIF (through each kind of step, from a PNG with an alpha channel, at
  the half-solid mark, and in a large picture, where the clear entry must
  be inside the file's colour table), the saving rules, the photo
  details, the text, the answer in words, the schema and what its
  `degrees` field says, and the lists that name the tool.
