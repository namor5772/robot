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
  1920 x 1080. A run has no tool that takes photos: the robot does that
  with the shell tool, told how by its `take-photo` skill, and looks at
  the file with the `view_image` tool. (Until 2026-12-27 this said that
  nothing in the repo takes photos. The watch has taken its own since
  2026-12-08, and the head's measuring program does too, both with
  `v4l2-ctl`.) A photo needs nothing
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
- Since 2026-12-25 the webcam sits on the head's pan-tilt mount: what a
  photo shows depends on where the head points, and a photo taken while
  the head moves is blurred (see "The head").
- How wide it sees: 51.6 degrees from left to right. That is what
  Logitech's 58 degrees across the diagonal comes to for a 16:9 picture,
  and what the camera's own frames bore out on 2026-12-26, to within a
  degree, from how the picture turns about its middle when the head
  pans with the camera looking up (see "The head", "Fixed to the base,
  and tuned again", "The camera's width of view, put right"). The
  1920-pixel picture has a focal length of 1,986 pixels, and its height
  spans 30.4 degrees. For a day it was taken to be 55.4, from frames
  made at level on 2026-12-25: things near the camera slide across the
  picture further than the head turns, the lens being in front of the
  head's axes, and that count came out too wide.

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
    `(255, 128, 128)` is white in both). Put right later the same day:
    see "The three that had been left", below.
  - 16- and 32-bit grey pictures (Pillow's modes I;16, I and F) cannot be
    turned by an odd angle: Pillow refuses the fill ("color must be int or
    single-element tuple"; for F, "must be real number, not tuple") and
    nothing is written. A fill that fits would not be enough: Pillow's own
    bicubic turn of an I;16 picture that was 20000 throughout gave 65322
    at its centre, so the refusal is the better of the two. Put right
    later the same day, by turning a 32-bit copy: below.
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
    GIF change, and left; put right later the same day: below.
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
- The three that had been left, put right on 2026-12-12 at the owner's
  word, as in MyAgent's copy the same day. Each was measured again first,
  on files, in this repo's own `.venv` (Pillow 13.0.0).
  - What is clear lies on white in a BMP. A BMP has no transparency, and
    the picture was not laid on white as a JPEG is: the colour under the
    clear pixels showed. The measuring also found two holes in the JPEG's
    own rule: a grey or an RGB picture whose transparency is a transparent
    COLOUR, not an alpha channel, kept that colour in a JPEG too. One test
    now serves both kinds of file (`_can_be_clear`: an alpha channel, or a
    `transparency` in the picture's info), and one helper lays the picture
    on white (`_laid_on_white`). A palette picture with nothing clear is
    still a palette BMP, a grey one still grey. A JPEG of a grey picture
    with a transparent grey level is RGB now, as one with an alpha channel
    always was.
  - LAB and YCbCr corners are white: `(255, 128, 128)` in both, full
    lightness with nothing on the two colour axes. A LAB TIFF and a YCbCr
    TIFF both go through the whole tool here. Pillow 12.1.1, which
    MyAgent's venv has, cannot read back the YCbCr TIFF it wrote, so the
    test for it is skipped there with the reason; 13.0.0 opens one as
    YCbCr. A JPEG opens as RGB in both.
  - Grey pictures of 16 and 32 bits turn by any angle. The refusal came
    from the fill, the three 255s. For 16 bits a fill that fits is not
    enough (above), so a 32-bit copy is turned and brought back to the
    mode the picture had, which cuts values off at 65535. Not by way of
    plain `I;16`: a big-endian picture (`I;16B`, as a TIFF from such a
    machine opens) came out of that as 255. Its corners are the white of
    16 bits, 65535. The 32-bit modes, I and F, have no white of their own:
    their corners get the lightest value in the picture. That choice was
    Claude's and has not been looked at by the owner. (Replaced later the
    same day, at the owner's word, by the white of the picture's kind:
    "The white of a 32-bit picture", further down.)
  - Measured after the change: a 16-bit PNG, a 16-bit TIFF and a
    big-endian 16-bit TIFF of 20000 throughout, turned by 30 degrees, are
    20000 in the middle and 65535 in the corners, in their own mode; a
    32-bit integer and a 32-bit float TIFF keep their middle (20000, 0.25)
    and have their lightest value (60000, 0.75) in the corners. Five
    pictures, each clear in its own way (an alpha channel, grey with
    alpha, a palette colour, a grey level, an RGB colour), are white where
    they were clear, as BMP and as JPEG.
- Found by that last measuring and left, nobody having asked. The first
  is the largest thing the tool gets wrong. (All four were put right
  later the same day, at the owner's word: the point after this one.)
  - A grey picture of 16 or 32 bits is turned WHITE by every step that
    makes it 8-bit: `grayscale`, the four adjustments, `blur`,
    `auto_contrast` and `text`; and by saving it as JPEG, BMP, WebP or
    GIF. (A float picture between 0 and 1 turns black.) Pillow cuts the
    values off where it should scale them: 20000 of 65535 becomes 255.
    Only the steps that keep the mode (a flip, a crop, a resize, a turn)
    and a TIFF result (a PNG too, for 16 bits) keep the picture.
  - On Windows, `overwrite` of an uncompressed grey TIFF fails ("Access is
    denied"; nothing is replaced and the temporary file is removed):
    measured for 8-bit and 16-bit grey, while an RGB and a float TIFF were
    replaced. The cause was probed under Pillow 12.1.1, in MyAgent's
    venv: Pillow maps such a file into memory and keeps it mapped while
    the name of the opened picture is bound, closed or not, and
    `edit_file` still held that name when it moved the result over the
    original. Under 13.0.0 only the failure was measured here, and the
    same remedy ends it. The Pi is not affected: `overwrite` of a 16-bit
    TIFF replaced the file there.
  - LAB has more wrong with it than its corners: `grayscale` raises, a PNG
    result raises ("cannot write mode LAB as PNG"; the same for YCbCr),
    and an adjustment gives the picture an alpha channel, because
    `"A" in im.mode` is true of "LAB".
  - A grey PNG's transparent grey level is dropped by an adjustment
    (measured for brightness: nothing is clear in the result). And Pillow
    13 will not write a 32-bit integer picture as PNG, where 12.1.1 wrote
    16 bits.
- What that last measuring found, put right on 2026-12-12 at the owner's
  word, as in MyAgent's copy the same day.
  - A grey picture of 16 or 32 bits is scaled to 8 bits and never cut
    off. `grey8` scales it so that its white becomes 255 (a 16-bit one by
    way of a 32-bit copy, in both byte orders). The steps that work on
    8-bit pixels (brightness, contrast, sharpness, blur, auto contrast,
    text) make the picture 8-bit grey and say so in their note:
    "brightness x1.1 (the 16-bit picture was made 8-bit for this)". The
    kinds of file that hold 8 bits (JPEG, BMP, GIF, WebP) get the scaled
    picture. `grayscale` and `saturation` have nothing to do on a grey
    picture and leave it and its depth alone ("grayscale: nothing to do,
    the picture is grey already"). A TIFF keeps the depth and a PNG 16
    bits; a picture of 32-bit whole numbers is written as a 16-bit PNG,
    cut off at 65535, which Pillow 13 will not do by itself.
  - The white of a 32-bit picture is read once. It has none of its own,
    so it is the lightest value in it (the choice recorded above), read
    when the file is opened and handed to the steps and to the save. A
    turn or a resize overshoots that value (60000 became 71177): read
    again afterwards, the white would have moved and the whole picture
    darkened. Claude's choice as well, not looked at by the owner. (Since
    later that day this holds only for a picture whose values go beyond
    the white of its kind: "The white of a 32-bit picture", further
    down.)
  - `overwrite` of a grey TIFF works on Windows: `edit_file` lets go of
    the opened picture's name before the steps.
  - LAB: `_has_alpha` names the three modes that have an alpha channel,
    in place of `"A" in im.mode` in four places. `grayscale` goes by way
    of RGB, an adjustment and text make the picture RGB with no alpha
    channel, and a PNG or WebP result is made RGB, a YCbCr picture's too.
  - A transparent colour stays clear. The list named brightness dropping
    a grey PNG's transparent grey level. Measured, auto contrast and text
    dropped it too, and a resize, a turn by an odd angle and a blur
    smeared it, in a grey and in an RGB PNG alike, so the change was made
    wider than the list: before any step that changes or resamples the
    pixels such a picture gets an alpha channel in place of the colour
    (`_alpha_in_place_of_key`), and the result is grey with alpha, or
    RGBA. A flip, a crop and a turn by 90 degrees keep the colour itself.
  - The figures, which the tests hold: a 16-bit PNG of 20000 with a
    square of 60000 is 77 and 233 after such a step and in such a file; a
    32-bit picture of 20000 and 60000 (or 0.25 and 0.75) is 85 and 255,
    also after a turn by 30 degrees; a LAB TIFF is grey 74; the two PNGs
    clear by a colour keep all 1,200 clear pixels through brightness,
    auto contrast and text, the block's area through a resize and a blur,
    and get clear corners from a turn.
  - Left, measured, and never on a list. (All three were put right later
    the same day, at the owner's word: the point after this one.) A
    picture of 32-bit fractions
    cannot be saved as PNG (Pillow's "cannot write mode F as PNG"); a TIFF
    holds it. The white of a 32-bit picture is read once per call: a file
    that a turn or a resize has gone through holds the overshoot, so a
    later call on it reads a lighter white. Turned by 30 degrees and then
    brightened in one call, a picture of 20000 and 60000 is 85 in the
    middle and 255 in the corner; brightened in a second call on the
    turned file, it is 74 and 223. And a 16-bit grey PNG whose
    transparency is a transparent grey level loses it in a step that
    needs 8 bits (nothing is clear afterwards): the level stays in 16-bit
    terms on the 8-bit picture. A flip keeps it.
- The three that were left, put right on 2026-12-12 at the owner's word
  ("fix the remaining left items in both repos"), as in MyAgent's copy the
  same day.
  - A picture of 32-bit fractions can be saved as PNG. A PNG holds whole
    numbers of up to 16 bits, so the picture is scaled, its white becoming
    65535 (`_grey16`): 0.25 and 0.75 are 21845 and 65535 in the file. A
    picture with nothing above zero in it is black. One of 32-bit whole
    numbers keeps its numbers there, as before, and is not scaled. That
    the fractions are scaled by the picture's white, as they are for the
    kinds of file that hold 8 bits, is Claude's choice and has not been
    looked at by the owner.
  - A turn by an odd angle and a resize leave nothing in a 32-bit picture
    that is lighter than its white (`_held_at_white`). Both overshoot, and
    the file kept the overshoot: a picture of 20000 and 60000 held 66512
    after a turn by 30 degrees and 69410 after a resize to one and a half
    times its size. Its white being the lightest value in it, whoever read
    the file next found a lighter white and a darker picture (76 and 230
    for 85 and 255). Now the file holds 60000 at most, and a second call
    on it gives the first call's figures. What a step makes darker than
    the picture was is left in, as in any picture: Claude's choice too.
  - A 16-bit grey PNG that is clear by one grey level stays clear. Pillow
    has no 16-bit grey with an alpha channel, and the level is a 16-bit
    number: `grey8` now looks for it before it scales, and gives back
    8-bit grey with an alpha channel (mode LA), clear where the pixels
    had the level. Measured, the same fault showed in more places than
    the list had named, and the change covers them. The kinds of file
    that hold 8 bits: a JPEG and a BMP showed the level's grey (194)
    where they lay a picture on white, and a GIF and a WebP were solid.
    And a resize and a turn by an odd angle, which smeared the clear
    block (1,924 of 2,700 pixels still clear after the one, 1,000 of
    1,200 after the other): those two steps now make such a picture 8-bit
    as well and say so in their note, because nothing else keeps its
    clear part whole. That choice, the clear part before the depth, is
    Claude's and has not been looked at by the owner. A flip, a crop, a
    turn by 90 degrees and a PNG keep the 16 bits and the level. A TIFF
    keeps the 16 bits and has nowhere to put the level: left as it is.
  - Found beside them by the same measuring, and put right with them. A
    picture that is clear by one transparent colour or palette entry, and
    saved with no step that had given it an alpha channel, was solid as a
    TIFF (a grey PNG, an RGB PNG, a GIF) and, the RGB one, as a WebP. Both
    kinds of file hold an alpha channel and nothing else that is clear,
    so such a picture is given one on its way into them
    (`_alpha_for_what_is_clear`). And an RGB PNG with a transparent
    colour could not be saved as a GIF at all: Pillow's GIF writer failed
    on it ("unsupported operand type(s) for &: 'tuple' and 'int'") and
    nothing was written.
  - The figures, which the tests hold: all 1,200 clear pixels of the
    16-bit picture after brightness, contrast, sharpness, auto contrast
    and text, and in a GIF and a WebP; white under them in a JPEG and a
    BMP; a quarter of them, 300, less than half solid after a resize to
    half the size; clear corners after a turn. All 1,200 of a grey and of
    an RGB PNG as TIFF, WebP and GIF.
  - No description changed, and no note got new words: the two steps use
    the words the 8-bit steps already had.
  - What this does not end. (Ended later the same day at the owner's
    word: the next point.) The overshoot is gone, but the white of a
    32-bit picture is still the lightest value its FILE holds, and a crop
    or a shrink can move that. Measured afterwards on a picture of 20000
    with a lighter part of 60000 (and the same with 0.25 and 0.75): with
    the lighter part cropped away, one call that also saves as JPEG gives
    85, and a second call on the saved TIFF gives 254, a white sheet; a
    dot of 2 x 2 pixels shrunk to a quarter of the size leaves 27645 as
    the lightest value, and the second call gives 184 for 85. A crop that
    keeps part of the lighter square gives 85 both ways. It follows from
    the rule that such a picture's white is its lightest value, and only
    another rule would end it (one that does not depend on what the file
    holds): not built, the owner's to decide.
- The white of a 32-bit picture, changed on 2026-12-12 at the owner's
  word. Asked whether to change the rule so that a crop can no longer
  move it, the owner said yes. As in MyAgent's copy the same day.
  - `white_of` gives a 32-bit grey picture the white of its kind
    (`WHITE_OF_KIND`): 1.0 for fractions that go no higher than 1, and
    65535 for whole numbers that go no higher than that, so that the same
    numbers look the same in 16 and in 32 bits. It does not depend on
    what a file holds, so no step can move it. Until then every 32-bit
    picture's white was the lightest value in it; that stays only for a
    picture whose values go beyond the white of its kind.
  - Every reader of the white goes through `white_of`, so that function
    is the whole change. `_held_at_white` has a second task: it keeps a
    picture within its kind. One that reaches 65535 or 1.0 overshoots it
    in a turn, and saved like that the file would lie beyond the white of
    its kind.
  - Measured before and after, "one call" being a call that also saves
    an 8-bit picture and "second call" one that does so on the result
    saved as a TIFF. A picture of 20000 and 60000 with the lighter part
    cropped away: 85 and then 254 before, 77 and 77 after. A dot of 2 x 2
    pixels shrunk to a quarter of the size: 85 and 184 before, 77 and 77
    after. A turn by 30 degrees and a resize: the same in both calls,
    before and after. With 0.25 and 0.75 the figure after is 63.
  - What follows from the rule and changes how such pictures look. 20000
    and 60000 are 77 and 233, as in a 16-bit picture (they were 85 and
    255); 0.25 and 0.75 are 63 and 191. The new corners of a turn by an
    odd angle are 65535 or 1.0. A picture of fractions saved as PNG is
    scaled by 1.0: 0.25 and 0.75 are 16384 and 49151. And a picture that
    uses a small part of the range of its kind looks dark, as a 16-bit
    one always did: 1000 and 4000 in 32 bits are 3 and 15 (they were 63
    and 255), 0.01 and 0.04 are 2 and 10, and a mask of 0 and 1 is black.
  - Auto contrast stretches a grey picture of 16 or 32 bits on its own
    numbers. Nobody asked for this; it was done because the new rule
    would otherwise have spoiled the tool's own way of making a dark
    picture visible. `auto_contrast` made the picture 8-bit first and
    stretched it afterwards: a ramp of 256 values from 1000 to 4060,
    squeezed into 13 grey levels on the way, stayed at 13. A 32-bit
    picture had escaped that under the old rule (194 levels), a 16-bit
    one never had. `grey8` with `stretch` takes the darkest value to 0
    and the lightest to 255 before the picture is 8-bit: 256 levels for
    that ramp in 32 bits and in 16 bits of both byte orders, and a mask
    of 0 and 1 comes out black and white. The note is the one it had.
  - What this does not end, a choice of Claude's that the owner has not
    looked at. A picture whose values go beyond the white of its kind
    (fractions over 1, whole numbers over 65535) keeps the lightest value
    in it for a white: cut off at 1.0 or at 65535 it would be a white
    sheet. For such a picture a crop can still move the white, and can
    carry the picture across the line: 20000 with a part of 200000 is 25
    in one call, and with that part cropped away the result holds nothing
    over 65535 and is 77 in a second call (0.25 with a part of 5.0: 12,
    then 63). No rule read from the pixels can end that, because a crop
    can cross any line drawn through the values. Only a white written
    into the file would. Not built; a test holds the figures, so that
    changing it is a decision.
  - No description changed, and no note's wording.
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
- `tests/test_image_edit.py` (85 tests; all but six skipped without
  Pillow): each step on real files, the corners of a turn by an odd angle
  read back from the saved file (a LAB and a YCbCr TIFF among them), what
  lies on white in a BMP and in a JPEG, grey pictures of 16 and 32 bits
  (turned by an odd angle, scaled where 8 bits are needed, their depth
  kept where it can be, the white of 32 bits not moved by a crop, a
  shrink, a turn or a resize, a picture at the white of its kind kept
  within it, one beyond it holding nothing lighter and its white still
  moved by a crop, the same numbers looking the same in 16 and in 32
  bits, small numbers dark and auto contrast on the picture's own
  numbers, fractions as a 16-bit PNG),
  `overwrite` on a grey TIFF, a LAB picture's grayscale, adjustments and
  PNG result, a PNG that is clear by a transparent colour (through the
  steps, and as TIFF, WebP and GIF with no such step; a GIF's clear entry
  as TIFF), a 16-bit grey PNG that is clear by one grey level (the steps
  that need 8 bits, a resize, a turn and a blur, the kinds of file that
  hold 8 bits, what keeps its 16 bits and its level, a TIFF), what stays
  clear in a result saved as
  GIF (through each kind of step, from a PNG with an alpha channel, at
  the half-solid mark, and in a large picture, where the clear entry must
  be inside the file's colour table), the saving rules, the photo
  details, the text, the answer in words, the schema and what its
  `degrees` field says, and the lists that name the tool.
