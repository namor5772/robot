# The head

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

## A head that turns and nods

Planned by the owner on 2026-12-04. On 2026-12-21 the owner asked for it
to be built: the driver board controlled from the Pi and the two servos on
it, "powering them from the same source ie. My Benchtop Power supply at
5.1V as is used to power the Pi and the amplifier, if that is feasible",
"some Python scripts to test that the servos move correctly. eg. move servo
1 by x degrees", and "ultimately ... enable the AI to control the servos
through a new set of tools (part of the robot program)", with "a plan for
this design and the appropriate python code".

What was done that day is the plan below and the code: `robot/head.py`,
`scripts/head.sh`, the tools `move_head` and `head_position`, and 125
tests. Nothing of it had met the hardware then. The Pi could not be reached
from the laptop that day (`ssh pi` was refused at the address the laptop
has for it, so something else has that address now, and `pi-local` did
not resolve at three tries). The code is on the Pi since 2026-12-23,
deployed from the desktop, and its tests pass there (next section). I2C
is on since 2026-12-24, switched on at the owner's word (the section
after that): the bus opened, and no servo board answered on it that
morning. That afternoon the owner's photo of the bench showed why, and
more: pins 1, 3 and 5 were empty, and pin 9, this plan's ground, has the
bench supply's lead (the section "The Pi 4 again, and pin 9 taken"). A
second photo that day, of the servo board itself, showed its pins on it
and the capacitor's place empty (the section "The servo board seen, and
its capacitor"). In the evening the owner soldered and wired the board,
and at 21:45 it answered: the code's first meeting with the chip, and
the read works (the section "The board wired, and its first answer").
At 22:01 the pan servo, plugged into channel 0, was sent its first four
moves at the owner's word. On the morning of 2026-12-25 the owner had
both servos plugged in and the webcam on the head, and asked for them to
be calibrated and tested. BOTH SERVOS ARE TUNED since 08:46 that
morning, by a session, through the webcam's own pictures: so every run
that starts since then is offered `move_head` and `head_position`, and
on Haiku the robot turned its head when asked (the section "Tuned
through the camera, 2026-12-25"). The same tests worked the tape under
the kit loose; the owner pressed it down again and will fix the kit more
firmly later: "Owed on the Pi" has it first. Since that afternoon the
head also moves by itself: the watch's looks turn it to the face of
whoever they see, with YOLOE on the Pi and no model asked, which is all
in "The watch", "The head follows" (`docs/claude/watch.md`). On
2026-12-26 the owner had fixed the kit to the base and asked for both
servos to be calibrated again, carefully. BOTH ARE TUNED ANEW since that
afternoon, in two goes (the section "Fixed to the base, and tuned again,
2026-12-26"). At noon tilt: from the level view the owner set it goes 72
degrees down and 75 up, with nothing in its way. Pan could not be tuned
then: the owner's straight ahead lay about 13 degrees beyond the end of
its range, a limp head having been turned by hand past where a pulse
reaches. The owner took the head off the pan servo's shaft and put it on
again turned, and since 15:15 pan's 0 is the owner's straight ahead,
with 85 degrees to the right and 86 to the left. The head settled by
about a degree in its first half hour on the shaft and has held since.
What is left is for the owner's eyes: tilting all the way down with pan
at either end (first in "Owed on the Pi"). The same day put the camera's
width of view right: 51.6 degrees, not 55.4, so every angle counted
before that day is about 8 per cent too large. That evening, at the
owner's word, tilt got a second scale (it is quicker above level than
below: 9.3 us a degree up, 10.5 down) and the program that had measured
all this went into the repo: `scripts/head_measure.py` ("The measuring
program"). On 2026-12-27 the owner chose where the head waits while it
has nobody to look at, its home: straight ahead and 25 degrees up, not
level ("The code", the point on `home`; "The watch", "The head
follows"). The angles are counted as before: tilt's 0 is still level.
On 2026-12-29 the owner had the head go to that home before a spoken
word powers the Pi off ("The code", "At rest before a power-off"), and
asked for the base to be 0 and 25 "always ..., even after
reboot/restart": the Pi's `.env`, which had named 0 and 20, names no
home since, and the watch's first look after a start of the Pi puts the
head there ("The watch", "The head follows", the point of that day).
What a session suggests here is not the owner's decision until the owner
says so.

### On the Pi on 2026-12-23

At the owner's word ("deploy to the pi"), from the desktop, where `ssh pi`
answered at once. The first three points of what was owed, in their order:

- Before the deploy. The board that answered was the 3 A+ (`Raspberry Pi
  3 Model A Plus Rev 1.1`, up for 36 minutes), its checkout clean and at
  the commit before the head's, no run in progress, autostart off, the
  watch on.
- The deploy, 20 s. It was started in the gap between two of the watch's
  looks, which begin at seconds 0, 20 and 40 and take about 8 s on that
  board, so that no look started while git was replacing the files.
- The unit tests: all 2,329 pass on the 3 A+ (4 skipped, 120 s; 43.5
  degrees before and 49.4 after, `get_throttled` `0x0`), as on the desktop
  (171 skipped). The three tests of the bus that need a posix machine
  (its file, its lock) ran for the first time and pass. The fourth skip
  is new and meant: `test_a_pc_has_no_bus` is for Windows alone.
- Read, with nothing changed:
  - No `/dev/i2c-*`. `/boot/firmware/config.txt` has `#dtparam=i2c_arm=on`
    on its line 6, commented out as it comes: I2C is off. `lsmod` lists
    `i2c_bcm2835` and no `i2c_dev`.
  - The user is in the group `i2c` already (`id`), so nothing is to be
    done for that.
  - `i2c-tools` is not installed (`which i2cdetect` finds nothing). The
    code needs none of it.
  - `pinctrl get 2,3,4,18,19,20,21,24`: all eight are as the picture of
    the header has them, pin 38 among them (see "Target device", "The
    header's pins", which has the reading).
- `bash ~/robot/scripts/head.sh check`, which moves nothing, as the first
  run of the command line on the Pi: "Not done: there is no /dev/i2c-1:
  I2C is not switched on on this Pi ('sudo raspi-config nonint do_i2c 0'
  switches it on).", exit code 1. That is the sentence
  `test_a_pi_with_i2c_off_is_told_how_to_switch_it_on` holds it to, now
  seen from the real board.
- The data folder has neither `head_calibration.json` nor
  `head_position.json`: no servo is tuned, so no run is offered the two
  tools, and the deploy changed no run of the owner's.

### I2C switched on, 2026-12-24

At the owner's word ("switch i2c on on the pi"), from the desktop, at
06:32. It is the answer to the last of what was asked of the owner on
2026-12-21: who switches it on.

- Before, read: the 3 A+ still, up for nine hours, its checkout clean and
  level with GitHub, no run in progress, autostart off, the watch on.
  `sudo raspi-config nonint get_i2c` said 1, which is off.
- What `sudo raspi-config nonint do_i2c 0` does was read first, in the
  Pi's own `/usr/bin/raspi-config` (the function `do_i2c`, package
  version 20261026+2). Five things, each seen afterwards:
  - `/boot/firmware/config.txt`, line 6: `#dtparam=i2c_arm=on` lost its
    `#`. That keeps I2C on after a restart.
  - `/etc/modules` got the line `i2c-dev`: the module that makes the
    bus's device files is loaded at every start. The file is read still:
    `/etc/modules-load.d/modules.conf` is a link to it.
  - `/etc/modprobe.d/raspi-blacklist.conf` was made, empty. The tool
    makes sure of the file so as to take an old entry out of it, and
    there was none.
  - `dtparam i2c_arm=on`: the bus switched on in the running kernel. No
    restart, as step 3 of the order of building had it from memory. The
    kernel's log has one line for it, its warning that memory is lost
    should the overlay be taken away again, which nothing does.
  - `modprobe i2c-dev`: the device files, at once.
- After, read: `get_i2c` says 0. `/dev/i2c-1` is there (`root`, group
  `i2c`, `crw-rw----`; the user is in that group). So is `/dev/i2c-2`,
  which is not on the header: the kernel's other adapter
  (`i2c@7e805000`; as remembered, the HDMI socket's own), listed now
  because the module lists every adapter. `pinctrl get 2,3`: both `a0`,
  `SDA1` and `SCL1`, both high. The sound card, the silence service and
  the webcam were as before, the watch went on looking, 41.9 degrees,
  `get_throttled` `0x0`.
- NOT tried: a restart. That I2C comes up by itself at the next start
  rests on the two lines written to `config.txt` and `/etc/modules`,
  which is the tool's own way.
- `bash ~/robot/scripts/head.sh check`, which moves nothing, two minutes
  later: "Not done: the servo board does not answer at 0x40 on I2C bus 1
  (Input/output error). Check its four wires (VCC to 3.3 V, GND, SDA,
  SCL); 'i2cdetect -y 1' should show 40.", exit code 1. So the bus opens
  and no chip is heard on it: the board has no wires yet, or no power, or
  a wire is wrong. Which of them no session can see. The hint at its end
  names a program that is not on the Pi (`i2c-tools`): `head.sh check`
  is the test.
- The lock on the real `/dev/i2c-1` holds between two programs, as on an
  ordinary file, which was one of the points of "What is not known until
  it is tried". One program opened the bus and kept it for 4 s. A
  second, asked not to wait, was refused at once ("another program has
  the head and is still using it"); asked to wait, it had the bus as
  soon as the first let it go, 4.0 s on. No byte went onto the wires for
  this: opening the file, locking it and naming the address send nothing.
- For the owner's runs nothing changes: no servo is tuned, so
  `head.available()` is false and no run is offered the two tools.
- It is a setting of the SD card that was in the 3 A+ that morning.
  Another card, or one made from an image older than that, has I2C off,
  and `head.sh check` says so there.
- Off again, should the owner ask for it: `sudo raspi-config nonint
  do_i2c 1`. As read in the same function and not tried: it writes
  `dtparam=i2c_arm=off` and leaves `i2c-dev` in `/etc/modules`.

### The Pi 4 again, and pin 9 taken, 2026-12-24

- The card went from the 3 A+ into the Pi 4 at 16:58 (see "Target
  device"). I2C is a setting of the card, so it is on there, and it came
  up by itself at that start, which the morning had left untried:
  `/dev/i2c-1` is there and `pinctrl get 2,3` says `SDA1` and `SCL1`. The
  Pi 4 lists `/dev/i2c-20` and `/dev/i2c-21` beside it, where the 3 A+
  had `/dev/i2c-2`: its other adapters, none of them on the header. The
  code opens bus 1 by its number.
- `head.sh check`, which moves nothing, at 17:11: the board does not
  answer at 0x40, as in the morning.
- The owner's photo of that afternoon shows the header from above (see
  "Target device", "The header's pins"). Pins 1, 3, 5 and 7 have nothing
  on them: the board is not wired yet. And pin 9, where this plan had the
  board's ground, has the bench supply's minus lead: the supply feeds the
  Pi through the header's pins 2 and 9.
- So the board's ground goes to another ground pin. Pin 14 stands in its
  place from that day, here, in the picture and in the README: a
  session's suggestion, and any free ground does as well (14, 20, 25,
  30, 34, 39). Nothing else of the plan changes. The owner was told in
  the reply of that day.
- For "The servos' power": the leads that feed the Pi are two thin
  jumper leads with hook clips, clipped to the bench supply's own leads
  where those end, taped to the breadboard's edge. The servo board's pair
  of wires starts there or at the supply's terminals, as planned: not at
  the Pi's pins and not at the breadboard's rails, which pin 4 feeds.

### The servo board seen, and its capacitor, 2026-12-24

That evening the owner sent a photo of the servo board, taken from above,
and asked: "What capacitor do I solder in the c2 spot". Read from the
photo, enlarged. Nothing was done on the Pi for it.

- It is Adafruit's board, by its print: "adafruit!", "16 x 12-bit PWM",
  "PCA9685". On it are the 6-pin header at the control end, all four
  blocks of servo pins and the screw terminal. Whether they are soldered
  cannot be seen from above; the owner wrote later that evening that all
  the headers are soldered on. The second row of six holes, at the other
  end (for a further board in a chain), is empty, and so is C2.
- All six address jumpers, A0 to A5, are open: each is two bare pads with
  nothing across them. So the address is 0x40, the one the code asks.
- The print at the screw terminal: "V+" at its end nearer the power
  transistor (the black part with the metal tab, "POWER" printed beside
  it), "GND" at its end nearer the address jumpers.
- The print between the blocks of servo pins names their three rows:
  "GND" at the board's edge, "V+" in the middle, "PWM" nearest the chip.
- C2, the capacitor's place, is between that transistor and the control
  end. It is a printed circle of about 8 mm with two holes about 3.7 mm
  apart, measured in the photo against the board's width of 25.4 mm:
  the place of a can 8 mm across with legs 3.5 mm apart.
- The board marks the PLUS: a small "+" beside the hole nearest the
  transistor. The other hole, the one nearer the control end, is the
  minus. The gold dot inside the circle is no hole (as remembered: a mark
  for the machine that placed the parts).
- The answer given: an electrolytic capacitor of 470 uF for 16 V. 10 V or
  more does, and so does anything up to 1,000 uF, as "The parts" has it.
  Adafruit's start is 100 uF a servo, 200 uF for the two, and 470 uF is
  the next common size with room to spare. Its longer leg is the plus and
  goes in the hole marked "+"; the stripe on the can is the minus.
- As remembered, and not looked up that day: a capacitor of 470 uF for
  16 V is commonly 8 mm across and 11.5 mm high with legs 3.5 mm apart,
  which is this place exactly. One of 1,000 uF for 16 V is commonly
  10 mm across with legs 5 mm apart: it goes in with its legs bent in a
  little and stands over the circle's edge.
- The board works without the capacitor: none comes with it, and
  Adafruit's guide says, as remembered, that one may or may not be
  needed. The owner was told so, should none be in the drawer.

### The board wired, and its first answer, 2026-12-24

Later that evening the owner wrote: "I have soldered all the headers onto
the servo driver board. Tell me exctly how to wire it up!" The reply gave
the plan's wiring in five steps, with two things added:

- Step 1, new: before any wire goes on, three pairs touched with a
  multimeter on its beep setting, none of which may beep: V+ and VCC, V+
  and GND, VCC and GND. V+ and VCC are neighbours on the 6-pin header,
  and a bridge of solder between them puts the servos' 5 V onto the Pi's
  3.3 V pin. The README's step 1 has it since that day.
- Step 2, the four wires of "The wiring", with where each pin is: VCC to
  pin 1, SDA to 3, SCL to 5, GND to 14.
- Step 3, the screw terminal's pair to the bench supply.
- Step 4, the first switch-on with no servo in, the Pi's power either of
  the two ways of "The servos' power", and 5.1 V to be measured between
  the V+ and the GND rows.
- Step 5, the servos, not before the board has answered. New in it: red
  is the middle wire of a servo's plug and V+ the middle row, so a plug
  put on the wrong way round keeps its power where it belongs; ground
  and signal change places, and the servo does not move. Reasoned from
  the plug, not tried.

The owner answered "done 4". Then, from the desktop, reading only:

- The Pi 4, started at 21:42:51 and asked at 21:45:53: `get_throttled`
  `0x0`, no line about voltage in the kernel's log, 37.0 degrees. The
  afternoon's start had `0x50000` (see "Target device"). Which of the
  two ways feeds the Pi was not said, and it cannot be read on the Pi.
- One run was in progress, and was not looked into: a check of the bus
  uses neither the camera nor the sound. The checkout was clean.
- `/dev/i2c-1`, `-20` and `-21`; `pinctrl get 2,3`: `a0`, pulled up,
  high, `SDA1` and `SCL1`.
- `bash ~/robot/scripts/head.sh check`, exit code 0, in full:

      The servo board answers at 0x40 on I2C bus 1.
      It was asleep (MODE1 0x11, prescaler 30), as it is after power-up or `off`.
      It is awake and makes 50 pulses a second (prescaler 121); a pulse is set in steps of 4.88 us. It had to be set up for that: every output is off.
      Read-back test on channel 15, its output off throughout: what was written came back.
      pan (channel 0): nothing sent since the board was set up, so where it stands is not known [not tuned: 10 us a degree assumed, only 1000 to 2000 us allowed]
      tilt (channel 1): nothing sent since the board was set up, so where it stands is not known [not tuned: 10 us a degree assumed, only 1000 to 2000 us allowed]

- What it settles:
  - The code has met the chip, and the read works as it was written
    blind: a register named in one message and read in the next, with no
    repeated start between them.
  - The chip is as its data sheet says: MODE1 11h and the prescaler 30
    after power-up, and it took the prescaler 121 while asleep.
  - SDA and SCL are on pins 3 and 5, and the chip has power and a ground
    in common with the Pi.
- What it does not settle: that VCC is on pin 1 and GND on pin 14 (the
  owner's word, and the reply's table), the pair at the screw terminal
  and what was measured between the rows (no figure was given), and
  whether the capacitor is in.
- The chip is left awake, at 50 pulses a second, with every output off:
  a servo plugged in now gets no pulse and stays limp until a command
  sends one.
- No servo is tuned (the data folder has neither `head_calibration.json`
  nor `head_position.json`), so no run is offered the two tools.

The pan servo's first moves, the same evening. The reply after the check
told the owner to plug the pan servo into channel 0, to stand the kit
free and hold its base, and to say when it was in: the first move would
then be sent. The owner wrote "pan servo is in".

- Sent from the desktop at 22:01:11, 1.5 s apart: `head.sh pulse 0
  1500`, `by 0 10`, `by 0 -20`, `by 0 10`. Each ended with exit code 0
  and the chip's own account: 1498 us held, then 1596, 1396 and 1493 us,
  held. A count is 4.88 us and each `by` starts from the count the chip
  has, so moves that add up to nothing ended 5 us from where they began.
- `get_throttled` said `0x0` before and after, the kernel's log has no
  line about voltage, 42.8 degrees.
- NOT seen or heard by a session: whether the servo turned. The
  microphone was to listen for it (ten seconds, the file removed
  afterwards) and was left alone, because a run was in progress: the
  rule of `CLAUDE.md`. The owner was at the bench and saw it; the reply
  said so plainly.
- The servo was left held at 1493 us, and `head_position.json` is in the
  data folder since the first of the four.
- The owner then wrote "will complete tomorrow". A `head.sh release 0`,
  to leave the servo let go for the night as it had been found, could
  not be sent: at 22:11 the Pi no longer answered (`ssh pi` timed out
  twice, `pi-local` did not resolve twice), so it was off or off the
  network. With the bench supply off nothing is held. Had the Pi alone
  been shut down with its power left on, the servo may have stayed held
  (see "What is not known until it is tried", the head after a spoken
  "bye"): the owner was told, and that switching the supply off ends it.
- Where the power was off, the next start finds the chip asleep and the
  servo's place only remembered (1493 us, from the position file).
- Tuning is the owner's, typed at the Pi's prompt: `head.sh tune pan`.
  The reply gave the lines to type (see "Tuning a servo") and said what
  the first `save` changes: every run that starts after it is offered
  the two tools, the watch's conversations included (the fourth point of
  "Asked of the owner").

### Tuned through the camera, 2026-12-25

Every angle in this section was counted with a view 55.4 degrees across.
The camera sees 51.6 (the next section, "The camera's width of view, put
right"), so each is about 8 per cent too large, and the figures saved
that day are not the ones saved now. The section stands as it was
written.

The owner, that morning: "I have plugged in both servos, can we now do
some calibrations and tests on both pan and tilt?" While a session
worked on it they added, in this order: "the pan tilt kit is attached
with two way trape to the robot base, but is free to move"; "I have
adjusted the servos so the webcam is pointing forward"; "had the servo
1(tilt?) wired the wrong way. fixed and restarted robot"; and, after
declining one move while they were at the head, "I have set the webcam
to point straight aheadcontinue caliobrating/testing sertvo movement
etc." So the webcam was on the platform already (step 9 of "The order of
building" before steps 5 to 7), and the owner had set by hand, with the
servos limp, where straight ahead is.

What the day began with:

- The Pi 4 started at 07:30:40. The board answered and had been asleep:
  its power had been off overnight. Nothing was saved. The position file
  held `{"0": 497.8}`, written at 22:08:41 on 2026-12-24: after the
  session's four moves the owner had taken the pan servo to the shortest
  pulse there is, in `head.sh tune` or with `pulse --wide`, and had saved
  nothing.
- `head.sh check` said of pan "where it stands is not known" all the
  same. A fault in the code, put right that day: see "The code", the
  point on the two ends of the range.
- A script that was to send both servos their first moves stopped before
  it sent one. `hearing.find_microphone()` gives a pair (the device, a
  name to show), and the script handed the pair to `arecord`. The same
  script had not got that far on 2026-12-24, when a run was in progress.
- The owner restarted the Pi twice in that hour (it started at 07:54:09
  and at 08:06:03), the first time after turning the tilt servo's plug
  round. `/tmp` is a RAM disk: the reference frame was lost and put back
  from the PC's copy.

How a session tunes a servo it cannot see. A servo says nothing of where
it stands, and a session has no eye on the bench. But the camera is on
the head, so the picture moves when the head does:

- A frame is taken with the head as the owner set it: the forward view.
  A frame is the photo command of "Pictures" (1920 by 1080, 20 frames
  skipped), made small (640 by 360) and grey.
- Two frames are compared by phase correlation (numpy's FFT, which the
  watch's detector had brought to the Pi): how far what is in the middle
  of the one lies from the middle of the other, to a fraction of a
  pixel. First the whole frames, then a part of each, the two parts as
  far from their frames' middles as each other on opposite sides. The
  angle between them is `atan(a / f) + atan(b / f)`, with `a` and `b`
  the two parts' distances from the middle and `f` the focal length in
  pixels: exact for a camera that turns about itself. What is in the
  picture moves left when the camera turns right, and down when it looks
  up. How far a match stands out of the noise says whether to believe
  it: 80 to 140 for frames of the same things, under 8 for frames that
  share nothing (a white ceiling, or a step too large).
- One step can be followed up to about 15 degrees sideways and 10 up or
  down. A longer way is walked in steps and added up.
- A frame is taken clear of the watch's look (not in seconds 0 to 5.5 or
  after 16.7 of each twenty). Neither the microphone nor the speakers
  are used. The frames stayed in `/tmp` on the Pi and were removed, as
  were the copies a session had looked at on the PC.
- The program that did it (about 450 lines: `ref`, `frame`, `inch`,
  `go`, `walk`, `to`, `fov`) was a check's own, fed over stdin, and is
  not in the repo. This section is what there is of it.

The first move with a camera on the head. A servo whose place is not
known goes to its first pulse as fast as it can (see "The code"), and
here that would have swung the webcam and its cable. So the first pulse
was given in bursts: the pulse on, a short wait, the output off again
(`Board.set_pulse`, `Board.release`), a frame after each.

- A burst of 0.03 s moved nothing on pan, and one of 0.04 s nothing on
  tilt. A servo wants a few pulses before it acts.
- 0.05 s took the tilt servo to its place in one hop of about 19
  degrees. So a burst does not make a slow first move: it makes one hop.
- Pan had been set by hand within 5 degrees of 1,500 us, and jumped
  those 5 degrees when it was held. Tilt had been 19 degrees from it.
- The owner set the forward view twice. The second frame, of 08:12, is
  the one everything is counted from; it is 2 degrees higher than the
  first, of 07:59.

The camera's width of view, which every angle here hangs on:

- Logitech gives the Brio 100 "58 degrees" across the diagonal (looked
  up that day: the maker's answer on a shop's page, and two listings).
  Over a 16:9 picture that is 51.6 degrees from left to right.
- The frames themselves say more. A camera that turns about itself moves
  the sides of its picture further than the middle, and by how much
  tells the focal length. Measured in strips 128 pixels wide across each
  pair of frames of the pan sweeps, about 8 degrees apart: 31 pairs gave
  548 to 714 pixels on the 640-pixel frame, the middle one 610, which is
  55.4 degrees across. Each pair alone is weak (things at different
  distances shift by different amounts, because the camera does not sit
  on the pan axis), and the middle of 31 is steady: 610 from the first
  20 and 610 from the other 11.
- 55.4 degrees is what the angles are counted with. With Logitech's
  figure every angle here would be 8 per cent smaller. (The walks ran
  with Logitech's figure and their angles were converted afterwards; the
  tests ran with 55.4.) Not settled by anything measured with a ruler:
  "A judged angle is enough", as "Tuning a servo" has it, and the robot
  corrects by looking.

What was found, each walk at 30 degrees a second by the program's
untuned figure:

| | Pan (channel 0) | Tilt (channel 1) |
|---|---|---|
| A longer pulse turns it | to the left | up |
| The owner's forward view | 1,430 us | 1,688 us |
| The shortest pulse tried | 522 us: 83 degrees right, still following | about 1,480 us: something stops it, 19 degrees down |
| The longest pulse tried | 2,479 us: 94 degrees left, still following | 2,479 us: 77 degrees up, still following |
| Microseconds a degree | 11.0 over the whole way; 11.2 to 12.5 near the middle | 10.3 from the centre to the top; 11.0 up to 30 degrees |
| Back at the same pulse | within 1.3 degrees, by which way it came | within 0.3 degrees |

- Neither servo is even along its way: equal steps of the pulse gave 7.3
  to 11.1 degrees on pan, and more at tilt's top than at its middle. One
  figure for the scale is a middle course. Pan's is the line of least
  squares through the centre over its whole way; tilt's is that of its
  lower 30 degrees, where it will mostly be used.
- Pan follows over the whole range a servo is ever sent, 178 degrees,
  and meets no stop in it. Its ends were set a little inside the
  shortest pulse there is, which the code then mishandled (see "The
  code").
- Tilt's lower stop: walking down in steps of 49 us, the step to 1,454
  us gave 1.8 degrees in place of 4 and the next gave nothing. What is
  in its way was not seen: the camera does not see itself. For some
  seconds the servo was held against it, at 1,454 and 1,405 us, before
  it was taken back; the walk's rule was made stricter for that (a step
  under seven tenths of the usual one ends it, and it goes back to the
  last full step). The limit is 1,513 us, 30 us inside the stop.
- The pan axis is not quite upright: a sweep of 178 degrees took the
  view 4.6 degrees up, so it leans by 2 to 3 degrees. Not a fault of a
  servo: the base or the kit is not quite level.
- The supply: `get_throttled` said `0x0` at every reading, and the
  kernel's log has no line about voltage. What the servos draw was not
  read: a session does not see the supply's display.

Saved at 08:45, by the program itself: the figures were typed into
`head.sh tune pan` and `head.sh tune tilt` through a pipe, a line for
each mark (`1430`, `centre`, `522.2`, `limit`, `angle 79.4`, `2479`,
`limit`, `hold on`, `save`), so each number was a slow move and the
save a sweep of the whole range. `head_calibration.json` as first saved:

    pan:  channel 0, centre 1429.8 us, -11.432 us a degree, 522.2 to 2479.0 us, held
    tilt: channel 1, centre 1688.5 us, +10.995 us a degree, 1512.8 to 2479.0 us, held

`head.sh check` said of them: pan -92 to +79 degrees, tilt -16 to +72.
The two centres were moved at 10:49 the same morning, after the owner had
set straight ahead by hand once more (below, "Straight ahead set again"):
what the file holds now is there.

The tests, each move by `head.sh to` at the usual 60 degrees a second
and measured as above:

- Pan asked for 15, 30, 45, 60, 75 and 79 degrees: seen at 14.0, 29.5,
  45.2, 62.2, 77.6 and 82.2. Asked for -15 to -90 in the same steps and
  -92 (starting 1.5 degrees left of forward): seen at -14.8, -28.9,
  -43.8, -59.5, -75.4, -93.1 and -95.5 from forward. Within 3.5 degrees
  everywhere.
- Tilt asked for 8 to 72 degrees in steps of 8: seen at 8.1, 16.0, 24.4,
  32.4, 41.5, 49.3, 58.4, 67.6 and 77.5. Asked for -8 and -16: seen at
  -7.8 and -15.8. Within half a degree up to 32, and 5 degrees over at
  the top.
- Back at 0 after its whole way: pan 1.5 degrees left of the forward
  view, from either end; tilt within 0.1. While tilt moves, pan (held)
  wanders by up to 2 degrees: its gears' play, the cable, or both.
- With pan at its right end and at its left end, tilt went down to its
  limit and back in full steps: the stop is not nearer there. Upward it
  followed to the top at the left end, and to 36 degrees at the right
  end, above which the camera sees a bare wall and nothing can be told.
- Held against let go, through the webcam's microphone with no run in
  progress, three seconds each: the two servos held make the room 5.2
  dB louder at the microphone than let go, and none of it is in the low
  hum (see "What is not known until it is tried").
- `ZZ head check` on Haiku, 09:07, $0.0004, the first request with the
  tools in it that the API was ever sent: offered `move_head` and
  `head_position` alone and asked to, the robot called `move_head` with
  pan 15 and tilt 10, then `head_position`, then `move_head` with 0 and
  0, and said "The head now points straight ahead and level (pan 0,
  tilt 0)."
- What the two tools weigh: 568 tokens. The first call's cache write of
  two runs on Haiku that differed in nothing else, one offered
  `get_current_datetime` alone (1,045) and one that and the head's two
  (1,613). The estimate had been 400. All four runs of the two checks
  cost $0.0008, and their instructions were taken out again.

Something slipped, and it was not a servo: the tape under the kit. Seen
in the same tests:

- At 08:50, back at 0 and 0, the view was 0.2 degrees from the forward
  view in height. Then tilt went through its whole way twice more, at
  pan's two ends. At 08:54, back at 0 and 0, the view sat 4.7 degrees
  LOWER, and steps of 8 degrees came out as 6.3 to 7.5.
- Let go at 08:58, the view did not move: nothing was pulling a servo
  off its place. Four minutes later it was the same, and held again the
  same (4.4 degrees low, steps of 6.4 to 7.2 for 8): not a servo that
  drifts as it warms and comes back.
- At 09:09, after the paid check's small moves, the view at 0 and 0 was
  4.5 degrees LEFT of the forward view and 3.4 low.
- So the camera no longer pointed where it did at the same pulses, and
  it went on changing. Which joint gave could not be seen from a
  session: the webcam on the platform, the kit on its tape, a servo's
  horn, or the robot's base turning on the desk (the forward view is a
  view of the room). The owner was told to look, and no move was sent
  after 09:09 until they had.
- What it was, in the owner's words: "tape holding base became a little
  loose, set it tighter now. will have to make a more permanent
  attachment later". The tape under the kit.
- With the tape pressed down again, at 09:21, the view at 0 and 0 was
  about 11 degrees to the RIGHT of the morning's forward view and about
  4 lower. Told by eye from where the same things stand in one frame
  against the morning's (the reference frames had been removed by then),
  so to a degree or so. The kit sits turned on its tape, unless the base
  has turned on the desk. Nothing was tuned again for it: the fixing is
  to be made anew, and the figures saved are the servos' own.
- A gentle test of the tighter tape, 09:22 to 09:23: pan to 45 degrees,
  to -45 and back, then tilt to 30, to -10 and back, all of it twice, at
  the usual speed. Back at 0 and 0 the view was 1.1 to 1.5 degrees left
  of where it began and within 0.6 in height, each of the four times:
  what the servos do by themselves (above), and nothing that grows. It
  holds in such use.
- What worked the tape loose were tilt's whole way at pan's two ends and
  the sweeps before them. `move_head` can ask for the same: the limits
  saved are the whole range. Narrower limits until the kit is fixed
  firmly (`head.sh tune`, a number, `limit`, `save`) were offered to the
  owner, who said no the same morning: "ignore naqrrowing the limits".
  The limits stay the whole range.

Tilt's lower limit, looked at by the owner:

- At 10:27, asked to ("could you tilt the camera down slowly from its
  current (straight ahead position) down to its safe limit then back to
  the start"): `head.sh to tilt -16 --speed 5`, three seconds there, and
  `to tilt 0 --speed 5`. Five degrees a second is the slowest the
  program has. "Worked well, Are you sure it cant go down any further?"
- Not sure, was the answer: the stop had been found once, through the
  camera, before the tape was pressed down. At the owner's "go, I'm
  watching" tilt was walked down again in steps of 24 us. It told
  nothing: with the owner in the picture one pair of frames matched
  badly (16 degrees sideways, standing out by 9.0 where a true match
  stands out by 60 to 140), the walk believed it, took the next full
  step for a short one and went back to 1,513 us. The walk was made
  sturdier for it (a match must stand out by 25 to decide anything, a
  frame is taken again up to three times, and a tuned servo is judged
  along its own way by its saved figure), and was not run again:
- The owner had looked meanwhile: "confirmed also that teh 16% down
  seems correct and is just a physical limitation of the setup!" So the
  limit stays where it is, 1,513 us, and what stops tilt is the setup
  itself. The limit is a place and not an angle: it reads as 16 or as
  18 degrees down by where the centre is.

Straight ahead set again, 10:37 to 10:51. The owner: "I restarted the
pi again and "centered" the webcam. (ie. looking straight ahead)". With
the power off the servos are limp, and the head was turned by hand.

- A servo says nothing of where it stands, so the program knew nothing
  of it: `head.sh check` still gave tilt's last pulse as 1,513 us, 16
  degrees down, where the walk had left it. The next move of anything,
  the robot's own tool included, would have begun there: tilt would
  have dropped those 16 degrees at once, and then gone on slowly. That
  is the point noticed on 2026-12-24 in "Tuning a servo", met for real.
- So, in this order. A frame of the view as set by hand, before
  anything moved. Then each servo held at its saved centre by one burst
  of 0.05 s at that pulse (`Board.set_pulse`, a wait, `Board.release`),
  after which the chip knows the place and `head.sh pulse` holds it
  without a step: tilt hopped 2.4 degrees down, pan 2.4 to the left.
  The saved centres were that near to what the owner had set: 2.6
  degrees left of it and 2.5 below.
- The centres were then moved onto the view. Each new one was come to
  from both sides: tilt at 1,712.9 us stood 0.56 and 0.21 degrees high,
  pan at 1,400.6 us 0.23 and 0.51 to the left. One step of the chip's
  less for each puts the middle of that play on the view.
- Saved at 10:49 by `head.sh tune`, a number, `centre`, `save`: the
  limits and the scale stay as they were saved. The file since then:

      pan:  channel 0, centre 1395.7 us, -11.432 us a degree, 522.2 to 2479.0 us, held
      tilt: channel 1, centre 1708.0 us, +10.995 us a degree, 1512.8 to 2479.0 us, held

  `head.sh check`: pan -95 to +76 degrees, tilt -18 to +70. The same
  places as before, counted from a centre 3 degrees to the right and 2
  higher.
- Checked: at 0 and 0 the view is 0.55 degrees right of the hand-set
  view and 0.19 above it (twice, nine seconds apart). After pan to 20
  and back, tilt to 10, to -10 and back, it was within 0.8.
- What the morning's tests found of the two ends was counted from the
  first centre: from this one pan's ends lie about 81 degrees right and
  97 left, and tilt's top about 76 up.
- Left: both servos held at 0 and 0. `head.sh release` lets them go.

What the owner was told of it: a head turned by hand while its servos
are limp is not where the program thinks it is, and goes back to its
last place at the next move. Straight ahead is changed by turning the
kit on the base while the servos hold 0 and 0, or by a session matching
the centres to a hand-set view as here. The program has no command for
the second: the matching needs the camera, and the check that did it is
not in the repo.

What the first `save` changed, as step 8 of "The order of building"
says: every run that starts after 08:45 on 2026-12-25 is offered the two
tools, the watch's conversations in `JustChat` included. The owner was
told again, with the fourth point of "Asked of the owner".

### Fixed to the base, and tuned again, 2026-12-26

The owner, at noon: "I have "fixed" the pan and tilt servo setup for the
webcam (head). Pan servo is set to 0 tilt to 1. The webcam is set to
base position , ie pointing forward at horizon. Could you callibrate the
servos carefully. I am sure that you should be able to tilt more than
45deg down?" And before it: "I assume watch is "switched" off at the
moment". So the kit is fixed to the base, which was first in "Owed on
the Pi"; "0" and "1" were taken for the board's channels. How it is
fixed, and what else was changed on the head, no session has seen. It
was done from the desktop, through the camera as on 2026-12-25, in an
hour and a half of moves.

What was there before anything moved:

- The Pi 4, started at 11:53, `get_throttled` `0x0` (as at every reading
  of the day, 44 to 49 degrees). The watch off, autostart off, no run in
  progress, no tmux of the owner's.
- The board asleep: its power had been off, so both servos were limp and
  the head stood as the owner's hand had left it.
- `head_calibration.json` had been written that morning at 10:28. No
  session's notes have it, and the shell's history on the Pi ends on
  2026-12-24, so how it was made is not known:

      pan:  channel 0, centre 1639.7 us, -11.0 us a degree, 541.7 to 2479.0 us, let go
      tilt: channel 1, centre 2444.9 us, -10.0 us a degree, 1708.0 to 2498.6 us, held

  `head.sh check` read that as pan -76 to +100 degrees and tilt -5 to
  +74: a head that can look 5 degrees down. The position file, of 10:36,
  had both servos at those centres. That pan is let go after a move is
  from that file and is kept: the owner's setting.

The first moves, and what a burst really is. As on 2026-12-25, a frame
of the hand-set view came first, and each servo was then given the pulse
it was last sent, in a burst (`Board.set_pulse`, a wait,
`Board.release`), with a frame after it.

- Pan at 1,639.7 us for 0.05 s: nothing moved. For 0.06 s: the view was
  another one altogether, and a second such burst moved nothing more.
  Walked back slowly, the hand-set view came into sight about 114
  degrees away. One burst had carried pan all that way.
- The chip takes a change at the end of a pulse's period (see "The
  code"), so a burst of 0.05 s is two pulses or three, as it falls, and
  one of 0.06 s is three. Two are ignored. Three are enough for the
  servo to take the signal, and it then goes on with the move for some
  tenths of a second after the pulses have stopped. So a burst is no
  small move and no slow one: it is nothing, or most of the move at full
  speed. The 19 degrees of 2026-12-25 ("one hop") were all the way there
  was to go that day.
- For tilt the pulse was therefore chosen near where it was thought to
  stand: the longest, 2,498.6 us, beside the 2,444.9 of the morning's
  file. It did not stand there. The first burst took the camera from
  level to about 50 degrees down and the second nearly to the bottom;
  held there, it went 2.5 degrees further, to 72 degrees down.
- What follows from it: a head that was turned by hand while limp makes
  one fast move before anything is known of it, and how far cannot be
  told beforehand. The pulse for that move must be one the servo can
  reach with nothing in its way. And the files say nothing of where a
  limp head stands: here both were wrong, pan by 114 degrees and tilt by
  about 70.

What was found, in true degrees (counted with 51.6 degrees across: below):

| | Pan (channel 0) | Tilt (channel 1) |
|---|---|---|
| A longer pulse turns it | to the left, as before | DOWN: the other way from 2026-12-25 |
| The view the owner set by hand | about 13 degrees beyond the shortest pulse: out of reach | 1,694 us coming up to it, 1,719 us coming down |
| The shortest pulse tried | 503 us, still following | 1,000 us: 75 degrees up, still following, and not taken further |
| The longest pulse tried | 2,494 us, still following | 2,499 us: 72 degrees down, still following |
| Its way | 177 degrees for 503 to 2,499 us | 147 degrees for 1,000 to 2,499 us |
| Microseconds a degree | 11.35 over the whole way: 10.9 in its short third, 12.0 in the middle, 11.3 in the long one | 9.4 above level, 11.0 below (10.3 in the first 30 degrees down) |
| The same pulse from the other side | about 2 degrees apart | 2.6 degrees apart near level, 1 near the bottom |

- Tilt, which was the owner's question: yes. The stop of 2026-12-25, 19
  degrees down, is gone, and nothing was met anywhere between 1,000 and
  2,499 us, walked up and down three times in steps of 49 and 24 us with
  pan at its short end, where the camera looks out over the edge of the
  bench at the room and then the floor. At the bottom it looks almost
  straight down at the floor. Upward it was not taken past 1,000 us,
  which is 75 degrees up and looks at the ceiling: further was of no use
  and was not tried, so what stops it there is not known.
- Tilt's two sides are not alike: equal steps of the pulse give 17 per
  cent more above level than below. One figure for both is a middle
  course (below).
- Tilt's play is new: 0.3 degrees on 2026-12-25, 2.6 near level now. A
  guess, not looked into: the webcam sits balanced over the axis as it
  is mounted now, so nothing takes up the play of the gears; tilted well
  down, its weight does, and the play is 1 degree.
- Pan follows over the whole range of pulses, 177 degrees, the cable
  with it, at level and with the camera looking up. But all of that way
  lies to the LEFT of where the owner set straight ahead: at its
  shortest pulse the camera still points 13 degrees left of that view
  (seen in one frame against the other, a clean match). The head was
  turned to straight ahead by hand, and the servo's shaft went with it
  to the end of its travel and past the last pulse it can be sent.
- So pan cannot be given the owner's straight ahead as its 0, by any
  figure in a file. The head must come off the pan servo's shaft and go
  on again turned: with pan standing in the middle of its range, by
  about 104 degrees clockwise seen from above. The owner's to do, and
  done that afternoon (below).
- The pan axis and the camera: with tilt at the level view the camera
  looks about 1 degree above the plane pan turns in, and a sweep of pan
  lifts the view by 1 degree in 70 (the camera sits turned a little
  about its own axis). Nothing to put right.

The camera's width of view, put right. The three ways of counting one
sweep of pan with the camera tilted up 30 degrees disagreed by 10 to 25
per cent, and the figure they all hung on was the 55.4 degrees of
2026-12-25, which that day's notes called unsettled.

- What needs no such figure: the turn of the picture about its own
  middle. A camera tilted up by E that pans by D shows the pan as a
  shift to the side of D cos E, which is counted from pixels with the
  focal length, and as a turn of the picture of D sin E, which is counted
  from pixels alone: how much further down a part to the right of the
  middle has moved than one to the left, over the distance between them.
- Two sweeps of the same span of pan at two tilts: D is the same in
  both, and D squared is the shift squared plus the turn squared in
  each, which gives the focal length. The sweeps: tilt at 1,425 us (28
  degrees up) in steps of 24 us, 78 steps, of which one could not be
  matched and nine gave no turn (sky and clouds through a window); and
  tilt at 1,000 us (73.5 degrees up, a plain ceiling with one hatch in
  it) in steps of 49 us, all 39 matched.
- By spans of pan: 50.9 degrees across (541.7 to 1,127.3 us), 49.6
  (1,127.3 to 1,664.1), 50.3 (both together), 52.8 (2,103.3 to 2,444.9,
  the window, weak). And a third way, the tilt between the two sweeps as
  walked against the difference of the two elevations: 51.7, 50.8, 51.3
  and 53.2 for the same spans. So 49.6 to 53.2, and 51 in the middle.
- Logitech's "58 degrees" across the diagonal comes to 51.6 across (see
  "Tuned through the camera"). That is what is taken from now on: the
  maker's figure, borne out to within a degree. On the 640-pixel frame
  the focal length is 662 pixels (1,986 on the 1,920-pixel photo), and
  the picture's height spans 30.4 degrees.
- Why 55.4 was too wide: it came from frames taken at level. The lens
  sits some centimetres in front of both axes, so a turn also carries it
  sideways, and things near the camera slide across the picture further
  than the turn alone would take them. Measured here against the true
  turn: at level the picture's shift overstates pan's by 4 to 6 per cent
  where the camera looks into the room, and by 11 or 12 where it looks
  along the bench at things 30 to 50 cm away. A count made at level is
  only as good as the things in view are far.
- In the code: `watch.VIEW_ACROSS`, 51.6 since that day (it was 55.4 for
  a day), with which the watch's following turns a place in a photo into
  an angle. The servos' figures are in the same degrees, so the two fit.
  One test holds it to Logitech's diagonal.
- Also seen: the stream the measuring uses (1,280 by 720, halved) shows
  what a full-size photo shows, to one part in a thousand. The watch's
  own 640 by 360 photo differs from both by 0.65 per cent in scale: of
  no account.

Saved at noon, by the program's own `save_servo` (a script handed it
the figures; nothing was typed into `tune`, so no sweep was made for
it). These stood until the afternoon; what the file holds now is
further down, in "The head put on again, and pan tuned":

    pan:  channel 0, centre 1512.8 us, -11.34 us a degree, 541.7 to 1512.8 us, let go
    tilt: channel 1, centre 1722.7 us, -10.11 us a degree, 1000.4 to 2498.6 us, held

`head.sh check`: pan +0 to +86 degrees, tilt -77 to +71.

- Tilt's centre is the owner's level view, as near as the servo places
  it: coming to 0 from above the view is 0.8 degrees above the hand-set
  one, from below 1.8 under it. One step of the chip less (1,717.8) gave
  +1.75 and -0.80, three times each, after moves of 5, 20 and 40
  degrees: the servo's own step there is about a degree.
- Tilt's scale is the line of least squares through the centre over its
  whole way. By it the limits read 77 down and 71 up; the camera sees 72
  down and 75 up.
- Tilt's limits are the two ends of what was walked.
- Pan's scale is its whole way looking up, in true degrees. Its limits
  are those of the morning's file, 541.7 and 2,479.0 us, and its centre
  the middle of them, 1,512.8 us: where it must stand when the head is
  put on again, so that straight ahead has as much room to the left as
  to the right, 85 degrees each.
- FOR NOW PAN HAS ONLY THE HALF FROM ITS CENTRE TO THE SHORT END, the
  half that points towards the owner's straight ahead. The other half
  turns the head towards the robot's own back, where tilting down could
  not be followed (below). It is opened again when the head has been put
  on anew: `head.sh tune pan`, `2479`, `limit`, `save`.

The tests of the saved figures, each move by the program's own `to` at
the usual 60 degrees a second:

- Pan, the camera 70 degrees up, asked for 10 to 80 in tens and 85: seen
  at 9.7, 18.7, 28.2, 38.6, 48.7, 58.7, 69.6, 79.5 and 84.7. On the way
  back it runs behind, by up to 3.3 degrees (asked 25, seen 21.7), and
  at 0 it stands 1.7 degrees from where it began. It is let go after
  every move.
- Tilt in fives, up: asked 10, 20, 30, 40, 50, 60, 70, seen 7.8, 18.2,
  29.5, 41.1, 52.7, 62.6, 73.6. The first 2.4 degrees are the play,
  taken up at the turn; the rest is the quicker upper side.
- Tilt in fives, down: asked 10, 20, 30, 40, 50, 60, 70, 78, seen 10.2,
  20.1, 29.6, 39.1, 48.7, 57.5, 66.9, 74.4. Back at 0 from the bottom
  the view is 2.7 degrees under the one it left, the play again.
- So: an angle is right to within 2 degrees for pan on the way out and
  3.5 on the way back, and for tilt to within 1 degree down to 40, and 4
  at either end, plus the play.

Not proven: tilt's way down with pan turned away from the short end.

- With pan in the middle of its range (the robot's left, over the
  bench) the camera followed tilt to 29 degrees down. Below that it sees
  the bare top of the bench and a cable right in front of the lens, out
  of focus: nothing to match.
- With pan at its long end (towards the robot's own back) it followed to
  27 degrees down, and then looks into the robot's own breadboard a few
  centimetres off, a blur.
- In both places the walk went back up by itself and was not sent
  further blind. A servo that meets something is held against it with
  all its force, and here that something would be the robot's wiring:
  the leads that feed the Pi among it.
- So tilt's 72 degrees down are proven where the head looks out over the
  edge of the bench, and nowhere else. Whether the webcam clears what is
  under it elsewhere is for the owner's eyes, or for a walk with the
  owner watching, as on 2026-12-25 ("go, I'm watching").

The program that measured, written again that day (about 800 lines, a
check's own, fed over stdin). It is in the repo since that evening, at
the owner's word: `scripts/head_measure.py` (the section "The measuring
program", further down). What it had that the one of 2026-12-25 did not:

- The webcam as a stream that stays open (`v4l2-ctl --stream-mmap
  --stream-to=-`, MJPG at 1,280 by 720, read by a thread that keeps the
  newest whole frame; Pillow's `draft` halves it while decoding). A
  frame then costs a fifth of a second, and a head counts as standing
  still when two frames in a row agree to 0.15 of a pixel.
- How far a match stands out: its peak over the spread of everything
  else. 100 to 200 for two frames of one view, 6 to 9 for frames that
  share nothing; 20 was the bar.
- The turn of the picture (above), and for turns of several degrees a
  step the picture is turned back by trial first, whole degrees and then
  quarters, before the two frames are matched.
- Two frames too far apart to match whole: a strip at one side of the
  one against the strip as far to the other side of the other, for every
  distance. It saw the hand-set view coming 40 degrees ahead.
- Its commands: `ref`, `now`, `cmp`, `far`, `burst`, `hold`, `release`,
  `step`, `walk` (to a pulse in steps; with a frame to look for; over
  ground known to be free), `to` and `tour` (the saved figures, asked
  against seen), `save`, `fov`, `selftest` (made-up pictures, shifted
  and turned by known amounts, which came back to a hundredth of a
  degree before any servo moved).
- The walk's rule, a step under six tenths of the usual one ends it,
  holds for steps of 49 us. With steps of 24 us and less it cried stop
  three times where nothing was: such steps are no larger than the
  servos' own play, and come out at anything from nothing to double.
- Every move went through `move()` with the whole range any servo is
  sent, as `tune` has it, or through `Board.set_pulse` and `release` for
  the bursts. Whatever went wrong in a walk, the servo was let go.
- The frames stayed in the Pi's `/tmp` and were removed, as were the
  copies a session had looked at on the PC.

Left at about 13:35: both servos at 0 and 0, pan let go and tilt held;
the watch off and autostart off, as found. What the owner was told: all
of the above in short; that with these figures pan's 0 points to the
robot's left until the head has been put on again, so the watch is
better left off till then; and how to put it on again: with pan standing
at its 0, the middle of its range, the head is taken off the pan servo's
shaft, turned to straight ahead, and pressed on again without the shaft
being turned.

The head put on again, and pan tuned, the same afternoon. At 14:00 the
owner wrote: "I have reseated the head, continue calibrating pan". The
Pi had stayed on: the chip was awake, tilt still held at its 0, and pan
let go with the chip's count at 1,512.8 us. The watch off, autostart
off, no run in progress.

- The frame of straight ahead as the owner had set it showed the view of
  noon again, and somebody sitting in a chair in the middle of it. A
  person who shifts between two frames spoils a match (2026-12-25), so
  the measuring program was given a strip to match in: the top 96 rows
  of the picture, the bookshelves above the person's head, which are
  also far away. A known shift to the side comes back exactly from the
  strip alone. What a strip does to the other figures: it follows no
  more than a degree or two up or down, and a turn of the camera to the
  side shows in it as a turn of the picture as well, 0.2 degrees for
  each degree of pan, because the strip lies above the picture's middle.
  For a quarter of an hour that looked like a head rocking on its shaft.
- Pan's first move: a burst at 1,512.8 us moved nothing, a second turned
  the head by 2 degrees. The head had been pressed on with the shaft
  within the servo's own play of the middle of its range.
- Straight ahead as the owner set it, in steps of 24 us: the view
  matches at 1,512 us coming from the left and at 1,490 us coming from
  the right, 2.3 degrees of play between the two. The middle, 1,498.2
  us, is the centre.
- The whole range again, in steps of 49 us with the stop rule on: to the
  right end (541.7 us), where the head had never pointed, and to the
  left end (2,479.0 us), in even steps. Nothing holds it, the cable
  included. At the right end the camera looks across the owner's
  computer desk, at the left end at the shelves over the bench.
- The stop rule cried stop three times in one stretch, 1,322 to 1,420
  us, about 13 degrees right of straight ahead: 2.3 degrees where 4.3
  is usual. Walked over four times, twice each way, that stretch gave
  25.7 to 26.0 degrees every time, the short step in another place each
  time and a long one after it (2.5, then 6.4). Pan sticks for a step
  and catches up on the next, most of all in the slow middle of its
  range, where straight ahead now lies. The rule since: one short step
  is noted and the walk goes on; it ends on a step that gives next to
  nothing or goes the wrong way, or on two short ones in a row. And the
  usual step is the saved figure until three steps of a walk say better.

The head settled after it was put on, once. Against the frame taken
before anything moved (14:05):

- At once, when pan took hold: 0.3 degrees lower, the picture turned by
  0.4. By 14:28, with tilt not moved: 0.8 lower.
- By 14:40, after pan's first swings with the camera tilted up: tilt's 0
  stood 1.4 degrees under that frame reached from above and 3.75 reached
  from below, and the picture was turned by 0.9. Tilt's play accounts
  for 2.4 of the 3.75: the frame of 14:05 had the camera at the top of
  its play, where handling leaves it.
- From then on nothing. Over half an hour and some 80 moves at the usual
  speed (six sweeps of pan from end to end, six swings of tilt through
  120 degrees, pan swung to both ends with the camera 35 and 70 degrees
  up, three times) the same position reached the same way came back
  within 0.7 degrees in height and 0.1 in turn.
- Where it gave is not known. One sweep of pan at level puts the camera
  1.2 degrees under the plane pan turns in, coming to tilt's 0 from
  below; by noon's figures that would be 0.9. So tilt's own joint is as
  it was, to within a third of a degree, and what gave lies under it:
  how the pan servo's shaft stands, with the head on it, the kit on the
  base or the base on the bench. The owner was told.
- Tilt's centre was moved up for it, from 1,722.7 to 1,708.0 us. At 0
  the view is then 0.9 degrees above the owner's frame coming from above
  and 1.8 under it coming from below, three times each, after moves of
  5, 20 and 40 degrees.

Saved that afternoon, again by `save_servo` (tilt got its second scale
that evening: what the file holds now is further down, in "A second
scale for tilt"):

    pan:  channel 0, centre 1498.2 us, -11.34 us a degree, 541.7 to 2479.0 us, let go
    tilt: channel 1, centre 1708.0 us, -10.11 us a degree, 1000.4 to 2498.6 us, held

`head.sh check`: pan -86 to +84 degrees, tilt -78 to +70. As the camera
sees it: pan 86 degrees left to 85 right of the owner's straight ahead,
tilt 72 down to 75 up.

The tests of that afternoon, each move by the program's own `to`:

- Pan's 0 against the owner's frame, come to from 5, 20 and 40 degrees
  on each side: between 0.2 degrees left of it and 1.0 right. (Pan is
  let go after a move. Its play by slow steps is 2.3 degrees; after a
  move at the usual speed it lands nearer than that.)
- Pan to the left, the camera 35 degrees up, in true degrees: asked 10
  to 80 in tens and 86, seen 9.1, 18.0, 27.3, 36.7, 46.2, 55.8, 67.0,
  77.2 and 84.5; back at 0 to within 0.1.
- Pan to the right could be followed so to 40 only (seen 7.6, 18.5,
  28.3, 38.4): beyond it, and with the camera 70 degrees up from 30 on,
  the camera sees a bare wall and ceiling there. At level, where the
  picture's shift runs some per cent over the true turn: asked 10 to 80
  and 84, seen 11.5, 20.9, 30.5, 40.5, 51.1, 60.9, 72.0, 83.4 and 87.7.
- By noon's sweep with the camera looking up, which gives the true turn
  for every pulse: the one figure is right at both ends, and between
  them pan falls short of what is asked by up to 2 degrees on the right
  (asked 30, 28.0) and 3 on the left (asked 50, 47.2). The servo is
  slowest in the middle of its range, which is where 0 now is.
- Tilt's way down with pan turned, in steps of 49 us with the stop rule
  on: at 40 degrees right and at 40 left, all the way to 2,498.6 us and
  back (73 and 72 degrees down). At the right end (84) the camera could
  follow to 26 degrees down, at the left end (86) to 35: below that it
  sees the plain top of the table under the head, and at the left end a
  loop of cable in front of the lens, and the walk went back up by
  itself. The robot's breadboard, which lay under the head's far left
  at noon, is out of pan's reach since the head was put on again.
- So tilt's 72 degrees down are proven from 40 degrees left to 40 right,
  and with pan at its two ends they are for the owner's eyes: first in
  "Owed on the Pi".

Left at about 15:15: both servos at 0 and 0, pan let go and tilt held;
the watch off and autostart off, as found; the frames removed from the
Pi and from the PC, the one with the person in it among them. What the
owner was told: the figures; that the head settled once and has held
since; that tilting all the way down with pan at either end is for
their eyes; and that the watch can be switched on again, which is
theirs to do.

A second scale for tilt, that evening. The owner asked for the watch to
be switched on, stopped that before anything had been done, and wrote:
"keep the measuring program in the repo and a second tilt scale". Both
were built (see "The code", the second figure for a degree, and "The
measuring program"), tried on the Pi in a scratch copy, pushed and
deployed, and the scale was then found on the head with the program from
the repo, the watch still off:

- Saved by the program's `save`, which moves nothing: tilt 9.3 us a
  degree above level and 10.5 below, in place of the one 10.11. WHAT THE
  FILE HOLDS NOW:

      pan:  channel 0, centre 1498.2 us, -11.34 us a degree, 541.7 to 2479.0 us, let go
      tilt: channel 1, centre 1708.0 us, -9.3 us a degree above 0 and -10.5 below, 1000.4 to 2498.6 us, held

  `head.sh check`: pan -86 to +84 degrees, tilt -75 to +76.
- The test, by the program's own `to` in fives, with pan 13 degrees left
  (noon's view): going up from 0, asked 5 to 75, seen within 0.9 degrees
  every time (75.7 for 75); going down from 0, asked 5 to 75, within 1.3
  (73.7 for 75). With the one figure the same asks had been up to 3.6
  off at the top and 3.7 at the bottom.
- 10.7 below level was tried first: right at the bottom (73.2 for 73)
  and up to 1.8 ahead in the middle of that side, which is itself not
  even (about 10.0 near level, 10.7 at its end). 10.5 halves that.
- What no figure mends is the play. Come to from the other side the view
  lags by 2.5 to 3 degrees all the way (asked 30 down on the way back
  up: 34 seen), and 0 itself is that far apart from above and from
  below. So an angle is right to within about 1.5 degrees where tilt
  comes to it from 0, and to that and the play where it comes back to it
  from further out.
- By these figures the limits read 76 up and 75 down. Counted from the
  middle of the play the camera sees 75 up and 72 down, as at noon.
- Left: both servos at 0 and 0, pan let go and tilt held; the frames
  removed with the program's `clean`; the watch off, as the owner had
  left it when they stopped its switching on. It was switched on at
  16:17, when the owner asked again, and the head has followed since
  (see "The watch", "The head follows").

### Owed on the Pi

In this order. Done and off the list: `head.sh check` with the board
wired (2026-12-24), the tools' weight and the paid check on Haiku
(2026-12-25), the firmer fixing of the kit to the base, which the owner
made by 2026-12-26, and the tuning of both servos for the head as it is
fixed and put on now (2026-12-26, the section above).

1. For the owner's eyes: whether the webcam clears the table top when
   tilt goes all the way down with pan at either end of its range. The
   camera could follow there to 26 degrees down (right end) and 35 (left
   end) and was not driven further blind; from 40 degrees left to 40
   right it is proven to the bottom. `head.sh to pan 84`, then `head.sh
   to tilt -75 --speed 5`, shows it at the slowest the program goes,
   and Ctrl-C stops the move where it is; the same with `to pan -86`.
   Should it touch: `head.sh tune tilt`, a pulse short of that place as
   a number, `limit`, `save`.
2. Whether the head has done settling. It gave about a degree in height
   and in turn in its first half hour on the shaft (the section above)
   and nothing in the half hour after. A session can tell through the
   camera, as on that day: a frame at 0 and 0 come to from below, moves
   away and back, a second frame.
3. `head.sh check` after the Pi has been restarted with the board's
   power left on: whether it says "It was asleep" tells what a spoken
   "bye" leaves the servos doing (see "What is not known until it is
   tried"). The four restarts of 2026-12-25 were with the power off.
4. What the servos draw, from the supply's display: never read.
5. A head that stands ELSEWHERE than at its home when the first look of
   a start sees nobody: whether it is then seen to go there. The look
   itself has been seen at a real start, on 2026-12-30 (see "The
   watch", "The head follows", the point of 2026-12-29): the owner had
   said "bye" at 16:31, started the Pi again at about 18:01, and the
   first look, 21 s after the kernel, said `nobody: nothing said, no
   conversation was running (YOLOE 0.13); the head to its home after the
   start: pan +0, tilt +25`. But the head stood at its home already, as
   after every spoken word that powers the Pi off, so nothing can have
   turned. It stands elsewhere after a start only where the power went
   without such a word.

Off the list on 2026-12-25 as well: what stops tilt on its way down.
The owner looked: "just a physical limitation of the setup".

Any move a session sends is at the owner's word: the owner is at the
bench with their hands near it, and a check moves no servo unasked (see
`CLAUDE.md`, "Running and testing").

### Asked of the owner, not yet answered

Gathered on 2026-12-22, when the owner asked for the plan to be saved "for
the next converation so that i can see itt". Each was put to the owner in
a reply of 2026-12-21. An answer goes to its own place in these notes and
comes off this list. There were six: who switches I2C on was answered on
2026-12-24 (see "I2C switched on, 2026-12-24"), and how the bench supply
feeds the Pi was seen in the owner's photo the same day: through the
header's pins 2 and 9, not by the Pi's power socket (see "The Pi 4
again, and pin 9 taken"). A seventh, of 2026-12-24, whether pin 14 suits
for the board's ground with pin 9 taken, was answered by the wiring that
evening: the owner wired by the reply's table, which has pin 14.

1. What the bench supply can give at the most. About 4 A is the worst
   case with the servos on it (see "The servos' power, from the bench
   supply").
2. The wording of the two tools' descriptions, shown to the owner for
   approval (see "The code"). The defaults were listed with it: pan
   positive to the robot's right and tilt positive up, 60 degrees a
   second, 1,000 to 2,000 us for a servo that is not tuned.
3. Whether a spoken "bye" should let the servos go before the Pi powers
   off. Not built (see "What is not known until it is tried").
4. Which saved instructions should block `move_head` and `head_position`.
   No longer a question for later: both servos are tuned since
   2026-12-25, so the watch's `JustChat`, the autostart's run and every
   other run that starts are offered them now; `Zero state chat` and
   `Watch` block neither. Put to the owner again that day.

Where the owner sees the plan: the README's "Turning the head" has it in
short (the wiring, the servos' power, the order of building) and names
this file for the whole of it; "The header's pins" there has the picture.

### The parts

The owner has both. What is said of them here was read on 2026-12-21 from
Adafruit's pages and from NXP's data sheet of the chip (rev. 4, 16 April
2015), unless it says "as remembered".

- "Mini Pan-Tilt Kit - Assembled with Micro Servos" (Adafruit 1967): two
  micro servos "SG-90 or SG-92 type", one turning the whole (pan), one
  nodding the platform (tilt). It pans "roughly 180" degrees and tilts
  "around 150". 37 g; the platform on top is 38 by 36 mm; it stands 67 mm
  high; its base is 37 by 33 mm with holes 30 by 26 mm apart. No load is
  stated for it.
- The servo, by the page the kit's page points to (Adafruit 169, TowerPro
  SG92R): 4.8 V nominal, 3 to 6 V; 2.5 kg cm (at which voltage is not
  said); 0.1 s for 60 degrees at 4.8 V; 9 g. Its pulse: "1.5ms pulse is
  middle", about 2 ms all the way to the right and about 1 ms all the way
  to the left, with the warning that 1 to 2 ms "may not give you a full
  180 degrees": 0.75 to 2.25 ms may, and "if you go too far you could
  break your servo". Neither page states a current. As remembered for
  servos of this kind: about 10 mA at rest, 0.1 to 0.25 A moving, up to
  about 0.7 A held against a load or a stop.
- "16-Channel 12-bit PWM/Servo Driver - I2C interface - PCA9685" (Adafruit
  815):
  - It comes with its pins loose: four pieces of 3x4 header for the servo
    plugs, the 2-pin screw terminal, and a 6-pin header for the control
    pins. They are soldered on first.
  - VCC is the chip's own power and sets the voltage of its signals: "3 -
    5V max". V+ is the servos' power, "5-6VDC", and "is not used at all by
    the chip". The page warns that VCC joined to V+ can damage the board.
  - The screw terminal has "reverse polarity protection". Of the V+ pin
    in the control header the pages do not say so.
  - 220 Ohm in series with every output; 10 kOhm pull-ups on SDA and SCL
    to VCC; OE pulled low on the board, so the outputs are on when it is
    left alone.
  - A place for an electrolytic capacitor on V+: "n * 100uF where n is the
    number of servos" as a start. None comes with the board. The place is
    marked C2; its size, and which of its holes is the plus, are in "The
    servo board seen, and its capacitor".
  - Its address is 0x40 as it comes; six solder jumpers change it.
- Why a driver board: a servo wants a pulse of an exact length 50 times a
  second, and Linux is bad at such timing. The PCA9685 makes the pulses
  itself and goes on making them after one command, so the Pi times
  nothing. I2C is a bus of two wires on which the Pi sends short commands
  to a chip by its address.
- Still to get, if not in the drawer: an electrolytic capacitor of 470 to
  1,000 uF for 10 V or more (a can 8 mm across with legs 3.5 mm apart is
  what C2 is drawn for), four jumper leads with female ends, and wire
  of 22 AWG or thicker for the servos' power.

### The wiring

All of it with the Pi off and the bench supply off.

| Driver | Goes to | What it is |
|---|---|---|
| VCC | Pi's pin 1 (3.3 V) | Power for the chip alone. 3.3 V, NOT 5 V: it sets the voltage of the two signal lines, and the Pi's pins are 3.3 V. |
| GND | Pi's pin 14 (GND) | Ground for the signals. The plan had pin 9 until 2026-12-24, when the bench supply's lead was seen on it |
| SDA | Pi's pin 3 (GPIO2) | I2C data |
| SCL | Pi's pin 5 (GPIO3) | I2C clock |
| OE | not connected | The outputs are on when it is left alone |
| V+ (the pin beside VCC) | not connected | The servos' power comes in at the screw terminal |
| The screw terminal, + and - | The bench supply's own two terminals, by a pair of wires of its own | The servos' power (next section) |

- Pins 1, 3, 5 and 14 were free in the owner's photo of 2026-12-24 and
  have the board's four wires since that evening (see "The board wired,
  and its first answer"). What every other pin has is in "Target
  device", "The header's pins", and drawn in `docs/header-pins.svg` (in
  the README), which the owner asked for on 2026-12-21: the four of this
  table were its rings, and are full discs since the commit that says so
  here (class `head plan` to `head`).
- Where they are: the header's odd pins are the row away from the board's
  edge. Counted from the SD card's end, pin 1 is the first of that row, 3
  the second and 5 the third; the fourth, pin 7, stays empty, and the
  fifth, pin 9, has the bench supply's ground lead. Pin 14 is in the
  other row, the one at the edge: its seventh from the SD card's end,
  between the amplifier's wire on pin 12 and the free pin 16.
  Pin 1 is right beside the two 5V pins (2 and 4, in the other row), and
  pin 2 has the supply's 5.1 V coming in. VCC
  on one of those by mistake pulls the two signal lines above what the
  Pi's pins take: count twice.
- The servos: pan (the lower one, which turns everything) in channel 0,
  tilt in channel 1. Each channel is three pins, named on the board: PWM,
  V+ and GND. Brown or black to GND, red to V+, orange or yellow to PWM.
  GND is the row at the board's edge, V+ the middle one and PWM the one
  nearest the chip: so the print between the blocks has it in the
  owner's photo of 2026-12-24.
- The capacitor in its place on the board, C2. The board marks the PLUS,
  not the minus: the capacitor's longer leg goes in the hole with the
  small "+" beside it, the one nearest the power transistor (the black
  part with the metal tab), and the stripe on the can, its minus, is
  then at the other hole (seen in the owner's photo of 2026-12-24). The
  wrong way round it fails, and can burst.
- No clash with what is there: the amplifier has GPIO18, 19 and 21 (and
  its driver GPIO4), the light GPIO24, this GPIO2 and 3.

### The servos' power, from the bench supply

The owner's question, answered: yes, from the same supply at 5.1 V. Not
by the same wires.

- 5.1 V suits the servos (3 to 6 V) and the board (5 to 6 V on V+).
- NOT from the Pi's 5V pins, and not from the breadboard rail or the leads
  that feed the Pi. Those pins are a tap on the wire from the supply (see
  "Target device"): a servo's current would then run through the thin
  leads and the contacts the Pi is fed by, and every start of a servo
  would pull the Pi's voltage down. The Pi fed through its header has none
  of its input protection, and it warns of under-voltage at about 4.63 V,
  less than half a volt under the supply. Adafruit's guide says the same
  of any Pi: an outside supply for the servos, "to avoid problems caused
  by voltage drops on the Pi's 5V line".
- So the servo board gets a pair of wires of its OWN, from the supply's
  two terminals (or from the very point where its leads end) to the screw
  terminal: 22 AWG or thicker, and short. What a servo draws then loses
  voltage along its own pair only, and the supply holds its terminals at
  5.1 V for everything else.
- One ground. The supply's minus is it; the screw terminal's minus carries
  the servos' current back there. The GND wire from the board to pin 14
  stays in as well: without it the two signal lines have nothing to be
  measured against.
- The supply's current limit. A bench supply that reaches its limit lowers
  its voltage, and the Pi then fails as if its software were at fault (see
  "Target device"). The limit must cover everything at its worst at once:
  a Pi 4 with the webcam 1.5 to 2 A (the 3 A+ about half), the amplifier
  up to 0.8 A, two servos against their stops about 1.5 A. About 4 A. What
  is really drawn is far less, 1 to 1.5 A.
  - A supply that gives 5 A: its limit at 4 A or more.
  - One that gives 3 A does for everyday use and is at its edge at the
    worst. Watch whether its limit light comes on as a servo starts.
  - What the owner's supply gives is not in these notes.
- The first time the servos get power. The plan of 2026-12-04 had the
  supply's limit at 0.5 A for that. On a supply that feeds the Pi as well
  that cannot be done: the limit that protects new wiring starves the Pi.
  Two ways:
  - Suggested: for the first tries the Pi on its own power adapter (the
    Pi 4's is USB-C, the 3 A+'s micro-USB), and
    the bench supply for the servo board ALONE, 5.1 V, limited to about
    1 A. A mistake in the wiring then costs nothing, and the supply's
    display shows what the servos alone take, at rest, moving and held:
    the first measurements for these notes. The two grounds meet through
    the wire to pin 14. NEVER the adapter and the bench supply on the Pi's
    5 V together: only one of them feeds the Pi.
  - Or the one supply for everything from the start, with a fuse of 2 A
    in the servo board's plus wire.
- Before a servo is plugged in: 5.1 V measured between the V+ row and the
  GND row, the right way round.
- The capacitor takes up the servos' peaks.
- The amplifier shares the supply. Listen for a buzz or clicks in the
  speaker while a servo moves. If it is heard: a larger capacitor at the
  amplifier first, a supply of the servos' own second.
- After every first try, `vcgencmd get_throttled`: bits 0 and 16 are
  under-voltage, now and since the start.
- When the board first gets power the chip is asleep with every output
  off: nothing moves until the first command. What a spoken "bye" does to
  a head that is being held is NOT known: see "What is not known until it
  is tried".
- With the battery, later: the servos on a 5 V module of the second kind
  (see "Target device", "What goes where"). The owner's XL4015 module is
  of no use between a 5.1 V supply and the servos: it needs some volts
  more at its input than it gives.

### The order of building

Each step has a sign that it worked. Nothing moves before step 5.

1. Solder: the 6-pin header, the screw terminal, one 3x4 header (channels
   0 to 3) at least, the capacitor. DONE by the owner on 2026-12-24: all
   the headers, in their words; the capacitor was not mentioned. After
   it, since that day: the three checks for bridges of solder (see "The
   board wired, and its first answer").
2. Pi off. The four wires of the table: VCC, GND, SDA, SCL. No servo
   power, no servo. DONE on 2026-12-24, the screw terminal's pair in the
   same sitting, as the reply of that evening had it.
3. Pi on (with autostart on, that starts the owner's run: see "Starting by
   itself"). I2C switched on, once for each SD card: `sudo raspi-config
   nonint do_i2c 0`. It writes `dtparam=i2c_arm=on` into `config.txt` and
   loads the driver at once, with no restart. A setting of the Pi: a
   session does it when the owner says so. DONE on 2026-12-24 for the
   card in the 3 A+ (see "I2C switched on, 2026-12-24"). Of the two signs
   that follow, the second was seen on 2026-12-24 at 21:45:
   - `i2cdetect -y 1` (if `i2c-tools` is there: on 2026-12-23 it was not,
     and nothing here needs it) then shows `40`, and `70`
     as well. The `70` is the same chip: a second address every PCA9685
     answers until it is told not to (its data sheet: "LED All Call",
     E0h, "enabled" at power-up). It is not a second device.
   - `bash ~/robot/scripts/head.sh check` says that the board answers and
     that "what was written came back". So it did.
4. The servos' power as in the section above, no servo in yet: 5.1 V
   between the rows. `head.sh check` again, and `get_throttled`. The
   owner's "done 4" of 2026-12-24 covers it; the figure was not given.
   `check` passed and `get_throttled` said `0x0` after it.
5. Pan in channel 0, the kit standing free with nothing on it. `head.sh
   pulse 0 1500`: it jumps to about its middle, at full speed, this once.
   Then `head.sh by 0 10`, `by 0 -20`: small moves, slowly. Then `head.sh
   tune pan` (see "Tuning a servo"). The jump and three small moves were
   sent on 2026-12-24 at 22:01. DONE on 2026-12-25, another way: the
   webcam was on the platform by then (step 9), so a session tuned both
   servos through its pictures (see "Tuned through the camera").
6. Tilt in channel 1: the same, `head.sh tune tilt`. DONE on 2026-12-25,
   with step 5. Its plug had been on the wrong way round and the owner
   turned it.
7. `head.sh sweep pan`, `head.sh sweep tilt`: the whole range, slowly.
   Look, listen, and read the supply's display. DONE on 2026-12-25 as
   far as a session can: the whole range of each, measured through the
   camera and heard through the microphone. The supply's display was
   not read.
8. From the first `save` of pan or tilt on, every run that STARTS is
   offered `move_head` and `head_position` (a run that is open keeps the
   list it has). That includes the autostart's run and the watch's
   conversations: an instruction that should not have them blocks them.
   So it is since 08:45 on 2026-12-25.
9. The webcam on the platform, the supply's limit raised. Then the limits
   again (`tune`), because the cable now pulls; and whether tilt holds it.
   The owner had it on by the morning of 2026-12-25, and the kit on the
   robot's base with double-sided tape. The limits were found with it on.
   The tape worked loose in the tests and was pressed down again: first
   in "Owed on the Pi".
10. One supply for all, as the owner asked.

### The code

Written on 2026-12-21. On the Pi since 2026-12-23, where its tests pass.
`check` found no bus to open that day and, with I2C on, a bus and no
board on the morning of 2026-12-24 (see "On the Pi on 2026-12-23" and
"I2C switched on, 2026-12-24"). That evening the wired board answered it,
and the read-back test passed (see "The board wired, and its first
answer"). The owner chose tools in the
program over the plan's first suggestion, a skill with `i2cset`.

- `robot/head.py`, standard library only. One file, three users: the
  command line, the two tools, the tests.
- The bus: the kernel's `/dev/i2c-1`, opened as a file. `fcntl.ioctl(fd,
  0x0703, 0x40)` says which chip the file talks to; a write is the
  register's number and then the bytes; a read is the register's number in
  one message and the bytes in the next. `fcntl` is imported where the bus
  is opened and nowhere else, so the file imports on Windows (the
  treatment `curses` gets).
  - Why not `i2cset`, as the light uses `pinctrl`: a smooth move is a new
    position with every pulse, 50 a second, and a program started for each
    is neither fast nor even. `i2c-tools` is not on the Pi either (looked
    for on 2026-12-23); this way needs nothing installed.
  - Why not Adafruit's library: it brings Blinka and a dozen packages (see
    "Conventions").
  - The file is locked (`flock`) for as long as it is open, and a caller
    waits up to 30 s for it. So two runs cannot move the head against each
    other, and nothing of theirs comes between naming a register and
    reading it. `tune` opens the bus for each step, never across a prompt.
    Tried on the real `/dev/i2c-1` on 2026-12-24: the lock holds between
    two programs.
  - The data sheet's own read uses a repeated start between the two
    messages. This code ends the first message and starts another, as
    Adafruit's Arduino library did for years (as remembered). `head.sh
    check` proves it on the real chip: see the read-back test below. It
    did, on 2026-12-24.
  - `ROBOT_HEAD_BUS` names another bus, or `none` for no head;
    `ROBOT_HEAD_ADDRESS` another address.
- The chip, from the data sheet:
  - Registers: MODE1 00h, MODE2 01h, four for each channel from 06h (ON
    low, ON high, OFF low, OFF high), the same four for all channels at
    FAh, the prescaler at FEh.
  - After power-up it sleeps (MODE1 11h), every output off (bit 4 of OFF
    high, "full OFF"), the prescaler 30: 200 pulses a second.
  - The prescaler is `round(25 MHz / (4096 * rate)) - 1`: 121 for 50 a
    second. It "can only be set when the SLEEP bit ... is set". After
    waking, the clock needs up to 500 microseconds.
  - A period has 4,096 steps, so a pulse is set in steps of 4.88 us: about
    half a degree for these servos. Nothing finer can be asked.
  - A change is taken "at the end of the LOW cycle": a new pulse never
    cuts the one being sent, so a servo does not twitch at a step.
  - The clock is "25 MHz typical", and as remembered it can be some
    percent off. A pulse is then that much longer or shorter than the
    figure written. Tuning by hand takes that in: the figures it saves are
    those this chip was given.
- `Board.wake()` does nothing to a chip that is awake at 50 a second with
  auto-increment on, so a servo that is held goes on being held from one
  command to the next. Any other chip is set up: asleep, every output off
  and every count 0, the prescaler, awake, 5 ms. One that was awake at
  another setting has its outputs stopped first, while still awake.
- A pulse: ON at 0, OFF at the count. `Board.set_pulse` refuses anything
  outside 500 to 2,500 us whatever a file says. `Board.release` sets "full
  OFF" and keeps the count: the servo is let go, and the chip still knows
  where it was sent.
- Where a servo stands is read from the chip. A count of 0, or one that is
  no servo's pulse, is "not known". Then the last pulse sent, which
  `move()` writes to `head_position.json` in the data folder, is what is
  gone by: after the Pi was off the servo is probably still there.
- SAFETY IS IN WHAT IS WRITTEN, never in what is read. `move()` refuses a
  target outside the servo's own limits before it writes anything, holds
  every step on the way inside them, and `set_pulse` holds everything
  inside the hard range. The reading only decides whether a move can
  start gently and what is reported. Should the chip read wrongly, moves
  jump; they do not leave their limits.
  - A servo can stand outside its limits: `tune` and `pulse --wide` have
    the whole hard range on purpose, for finding the limits, and leave it
    where they stopped. The chip, or the position file after the power
    was off, then says so truthfully. A move begins at the limit and
    never sends the servo back out to where it was said to be. The first
    version of `move()` checked the target only and stepped from that
    place: found by a review the same day, before anything was pushed,
    and put right with three tests.
  - Those two commands are the only ways past a servo's limits, and no
    tool has either.
  - The two ends of the range, put right on 2026-12-25. Asked for 500 us
    the chip makes its step 102, which is 497.8 us, and that figure is
    what the position file and the calibration file then hold. The chip
    was read by its steps, and the files by the figure against 500: so
    a servo left at its shortest pulse was "not known" once the power
    had been off (seen that morning, after the owner had taken pan there
    the evening before), and a servo whose limit was marked there would
    have been saved by `tune` with "Saved in ..." and then left out as
    an entry that makes no sense whenever the file was read. Now one
    rule everywhere (`_pulse`): a pulse is one a servo may be sent where
    the step it lands on is, as in `Board.set_pulse`. Nothing that is
    written changed. Three tests, each of which failed before.
- The read-back test in `head.sh check` (`Board.read_back`): a count
  written to a channel that no servo of the file uses, its output off
  throughout, read again, and what was there put back. "What was written
  came back", or "READ-BACK FAILED" with both sets of bytes. It is the
  first thing to look at on the real chip, and the piece most likely to be
  wrong written blind. On 2026-12-24 the real chip gave "what was written
  came back".
- A move (`move()`): every servo of it arrives together; from a known
  place in steps of one pulse (a fiftieth of a second), slowly at both
  ends, 60 degrees a second on average unless `--speed` says otherwise;
  then 0.3 s for the servo to arrive. A servo whose place is not known
  cannot be stepped: it is sent its target at once and goes as fast as it
  can. That is the very first move, and one after the position file was
  lost.
  - Ctrl-C and STOP end a move where it is: the chip holds the last step,
    and that is what is remembered.
- A servo's figures (`Servo`): its channel, the pulse at 0 degrees, the
  microseconds that make a degree (negative where a longer pulse turns it
  the other way), the shortest and the longest pulse it may be sent, and
  whether it is held after a move or let go. `head_calibration.json` in
  the data folder holds them by name, written by `tune`. An entry that
  makes no sense is left out; a file that cannot be read is not written
  over.
  - A servo that is not tuned is assumed: 1,500 us is 0 degrees, 10 us a
    degree, and only 1,000 to 2,000 us, the range every hobby servo takes.
    `pan` is then channel 0 and `tilt` channel 1.
  - A second figure for a degree, since 2026-12-26, at the owner's word
    ("a second tilt scale"): `us_per_degree_below`, the microseconds that
    make a degree for the angles below 0, `us_per_degree` then being for
    those above. The tilt servo is 17 per cent quicker above level than
    below, and with one figure for both an angle asked for was 4 degrees
    off at either end. A servo saved with one figure has it for both
    sides, and its entry in the file is as it always was. The second
    figure has the first one's sign (a servo does not turn about at its
    centre); one that has not, or is no number a servo can have, makes
    the whole entry one that makes no sense. The limits are pulses and
    none of this touches them: no figure for a degree decides what is
    written. A move is timed by its degrees on whichever side they lie,
    and the limits a tool states are counted each with its side's
    figure. 11 tests.
- The command line, `scripts/head.sh` (755 in git) or `python -m
  robot.head`: `check`, `pulse SERVO US [--wide]`, `to SERVO DEGREES`, `by
  SERVO DEGREES`, `centre [SERVO ...]`, `home` (since 2026-12-27: the
  head to where it waits, see `home` below), `sweep SERVO [--times N]`,
  `release [SERVO ...]`, `tune SERVO [--channel N]`, `off`. A servo is a
  name or the number of its channel, 0 to 15: the owner's "move servo 1 by
  x degrees" is `head.sh by 1 20`. `--wide` lets `pulse` go from 500 to
  2,500 us, past a servo's limits: for finding them.
- The tools, in `robot/tools.py`, neither of them parallel-safe:
  - `move_head`: `pan`, `tilt` (degrees, one or both) and `relative`. Pan
    is positive to the robot's own right, which is the right-hand side of
    its photos; tilt positive is up. Past a limit it goes as far as it can
    and says so. The result: "The head has moved. The head points: pan 30
    (30 degrees right), tilt -10 (10 degrees down). Limits: pan -85 to 80,
    tilt -40 to 60."
  - `head_position`: the same sentence without a move.
  - Offered (`head.available`) only where all of this holds: a POSIX
    system, `/dev/i2c-1` there, `pan` or `tilt` tuned and saved, and the
    board answering. The last is asked without waiting for the bus: where
    another program has it, the board is there. So a card moved to a board
    without the head offers no head, and nothing changes for any run
    until the owner has tuned a servo.
  - The wording of the two descriptions was written with the feature and
    shown to the owner afterwards, as `conversation_cost`'s was. Nothing
    was added to the system prompt.
  - Their weight in a request: 568 tokens, measured on Haiku on
    2026-12-25 (see "Tuned through the camera"). The estimate had been
    400.
  - `editor.TOOL_NAMES` and `watch.BLOCKED_TOOLS` have both. The saved
    instructions `Zero state chat` and `Watch` on the Pi do not block
    them: as with `web_fetch`, that is for the owner to ask for.
- For a program that turns the head by what its camera sees, since
  2026-12-25, when the owner asked for the watch's looks to follow a
  person (see "The watch", "The head follows", for the whole of it):
  - `aim_at(pan, tilt, right, up)`: where the head must point to look
    straight at what the camera now sees `right` degrees to the right of
    its picture's middle and `up` degrees above it. The geometry of a pan
    axis that stands upright with the tilt axis across it. Level, pan
    turns by `right`; looking 40 degrees up it must turn 13 for 10.
  - `pointing(wait)`: `{"pan": degrees, "tilt": degrees}`, None for a
    servo nothing was sent to. It moves nothing.
  - `look_towards(right, up, speed, wait)`: `aim_at` and the move, as far
    as the limits let it. A servo nothing was sent to is taken to stand
    at 0, and goes there at once, as in any first move.
  - The head's home, since 2026-12-27: where it waits while it has
    nobody to look at. The owner's word that day: "could you make the
    "base"/initial/default position for the pan and tilt to be 25
    degrees up (NOT straight ahead)". Until then the watch took it back
    to 0 and 0 (`look_ahead`), a session's choice.
    - `DEFAULT_HOME`: pan 0, tilt 25. Counted like every angle here, pan
      from straight ahead and tilt from level. NOT done: moving tilt's 0
      up by 25 degrees. `aim_at` needs tilt from level, the tools tell
      the model that 0 is level, and the saved figures are as they were.
    - `ROBOT_HEAD_HOME=PAN,TILT` in `~/robot/.env` names another home (a
      comma or a blank between the two; a session's addition, so that
      the owner can try another angle without a deploy). One that is not
      two angles is left out, and `home_problem()` says what is wrong
      with it, in `watch.sh status` and after `head.sh home`.
    - On the Pi no line names one since 2026-12-29, 11:52: the home
      there is `DEFAULT_HOME`, at the owner's word of that day ("make
      sure that the "base" head positioning is always 0 deg on rotation
      and +25deg on tilting", "even after reboot/restart"). From that
      morning, or before, to then the Pi's `.env` had
      `ROBOT_HEAD_HOME=0,20`, which no session had put there. Since the
      same day the watch also puts the head at its home after a start
      of the Pi, at its first look that sees nobody. Both are in "The
      watch", "The head follows", the point of that day. The setting
      itself stays, at the owner's word of that afternoon: "ok leave
      the setting in so that way I can adjust the "base" angles in the
      future If I want to!" Do not take it out unasked.
    - `home_asked()`: the place as asked for. `home()`: as the tuned
      servos can reach it, each held inside its limits; it moves nothing
      and needs no bus. The watch compares where the head points with
      that, so a home past a limit does not have it try again at every
      look.
    - `look_home(speed, wait)`: each tuned servo whose place is known,
      to its home. The watch's way back.
    - `head.sh home` (`go_home`): the same place by hand, for pan and
      tilt whether their place is known or not, tuned or as they are
      assumed. `head.sh centre` is still 0 and 0, which tuning needs.
    - `in_words()`: "pan 0, tilt 25 up", for the status.
    - Tilt comes to its home from above more often than from below (it
      has been following somebody who stands), and then stands 2.5 to 3
      degrees higher than asked: its play.
    - 11 tests (162 in the file): 6 of the command, 5 more of what the
      watch uses. `HeadCase` gives every test an empty `ROBOT_HEAD_HOME`:
      `head.main` reads the checkout's `.env`, where the owner may have
      named a home of their own, and a variable that is set, even to
      nothing, is not written over by that file.
  - All through `move()`, so every pulse is inside the servo's limits.
    `wait` is how long to wait for a bus another program has: the watch
    gives it 2 s and then leaves the head for the next look.
  - After the power was off they go on from where a servo was last sent,
    as every move does: a head turned by hand meanwhile goes back there
    first (see "Tuning a servo").
- At rest before a power-off, since 2026-12-29, at the owner's word:
  "Could you make the head return to the base position of rotate 0 and
  tilt +20 deg when I say the "bye" or "power off"? commands are given
  (and also not keep following me), and of course before the Pi loses
  power?"
  - How it was read. The spoken words that power the Pi off were "bye"
    and "shut down" (`agent.POWER_OFF_WORDS`); "power off" was no word of
    the program's, and none was added with this: the owner was told, and
    had it made the third later that morning (see "Hands-free"). The base
    position is the head's home, which the Pi's `.env` names as `0,20`
    (see "The watch", "The head follows"): the head goes to
    `home_asked()`, whatever that is then, and the program's own
    `DEFAULT_HOME` is still 0 and 25. (Since 11:52 that day the Pi's
    `.env` names none, at the owner's word, so the head rests at 0 and
    25; what is quoted of the trials below, "tilt 20 up", was before
    that.)
  - What happens, as the person sees it: they say "bye"; the head turns
    to its home at once; the robot says its goodbye, remembers the
    conversation and logs its cost, with the head still; the Pi powers
    off. No look of the watch's turns the head again in between.
  - `head.rest(speed, wait)`: it writes a file that says the head is at
    rest, then goes home as `look_home` does (each tuned servo whose
    place is known, through `move()`). `at_rest()` says whether the file
    is there and new; `end_rest()` removes it; `rest_file()` is where it
    is.
  - The file: `robot-head-at-rest` in the temp folder, which on the Pi is
    a disk in memory, so it is gone with the power and the head follows
    again after the next start. It counts for `REST_SECONDS`, 120, from
    when it was last written, like the file of the camera's turn
    (`robot/turns.py`): where the power-off does not come (its command
    failed), the looks turn the head again two minutes later. A file
    from a time yet to come does not count either (the Pi's clock was
    set meanwhile). `ROBOT_HEAD_REST_FILE` names another file, or `none`
    for no file at all, which `tests/__init__.py` sets: on the Pi the
    real file is the real watch's too.
  - `look_towards` turns nothing while the head is at rest, and returns
    `{}`. It asks with the bus in hand, not before: the bus is one
    program's at a time, so a `rest()` that was waiting for a look's move
    has written its file by then, and one that comes after the question
    waits for the turn to end and then takes the head home. No turn can
    come after the move home. `look_home`, the two tools and the command
    line are not held back.
  - The run asks twice (`Agent._rest_head`). First as the word is taken,
    before the call for the goodbye: from there the head no longer
    follows. And once more when the run has been wound down, right
    before `power.power_off`: the file is new again for the seconds the
    system takes to stop, and a head that was turned meanwhile (the
    remembering took more than two minutes) comes back. At home already,
    the second is one pulse for each servo and 0.3 s. It waits 5 s for
    the bus (`agent.HEAD_REST_WAIT`: a look's move is some three at the
    most) and not the 30 of a move by hand, so that a bus that is not
    given up does not hold the goodbye back.
  - Whatever goes wrong stops nothing. No head (`head.available()`:
    asked each time): nothing is done and nothing said. A head that
    cannot be moved: "warning: The head could not be taken to its home:
    ..." and the goodbye and the power-off go on. On success the record
    gets one line, an activity line like "Conversation ended.": "The
    head is at its home (pan 0, tilt 20 up) and stays there: the Pi is
    about to be powered off."
  - The watch: `follow` returns `; the head stays: it is at rest before a
    power-off` for a look that would have turned the head, to a person
    or back to its home, and asks no robot for its microphone (see "The
    watch", "The head follows").
  - Only before a power-off: a spoken "bye" or "shut down" (and "power
    off", since later that day) where the Pi
    may be powered off. A spoken "stop", "quit" or "exit", a typed end
    word and an interface started with `--no-power-off` leave the head
    following.
  - Decided by the session, and the owner's to overrule (told in the
    reply of that day): the head goes home BEFORE the goodbye is said,
    which the owner's "when I say" was taken to mean, so the goodbye
    starts later by the length of the move (half a second for 15
    degrees, under two for the whole of pan); at the usual 60 degrees a
    second, not the watch's 30; two minutes for the file; and that the
    record gets a line at all.
  - Not done: a line in `head.sh check` or `watch.sh status` that says
    the head is at rest (a look's line does); ending the rest when the
    power-off command fails (it ends by itself). By hand the rest is
    ended with `rm /tmp/robot-head-at-rest`.
  - Not known: whether the servos are still held once the Pi has halted
    (the chip keeps sending its last pulses for as long as it has its
    3.3 V, and the servos have the bench supply's 5 V either way).
    Nothing was tried with the real power-off, which is not a session's
    to run.
  - For a check: a conversation in a data folder of its own has no
    calibration of the head, so `head.available()` is false there and a
    heard "bye" moves nothing and writes no file. One that is to try
    this copies `head_calibration.json` and `head_position.json` into
    its folder, ends the rest when it is done (`head.end_rest()`), and
    writes where the head then stands into the owner's
    `head_position.json` (`head.remember`, with the pulses the chip
    has): its own moves were noted in its own folder, and after a
    power-off the owner's file is all there is to go by.
  - Tests: 15 in `tests/test_head.py` (`AtRest`, on the stand-in chip),
    5 more in `TheHeadFollows` (`tests/test_watch.py`), 12 in
    `tests/test_handsfree.py` (`TheHeadBeforeAPowerOff`, with stand-ins
    for `head.available` and `head.rest`: the order of the two moves,
    the goodbye and the power-off; the other end words; no head; a head
    that fails). 23 faults put into a scratch copy on purpose, one at a
    time, were each noticed. 2,601 tests on the desktop (193 skipped)
    and 2,637 in a scratch copy on the Pi 4 (4 skipped, 90 s).
  - Tried on the Pi 4 from that scratch copy before the push, with the
    real head and NO sound, no run of the owner's in progress: a script
    fed over stdin, one conversation on Haiku ($0.0011, two calls), the
    word handed over as heard by a console of the script's own (no ear,
    no microphone), `speaking.say` a stand-in, a command that writes the
    time down for the power-off, the lights without a pin, and a data
    folder of its own with copies of the head's two files. The head
    stood at its home, so the script turned it 15 degrees to the right
    as the word was handed over, for there to be something to take
    home. Then, by the script's clock: "Bye." at 2.00 s; `head.rest`
    from "pan 15 right, tilt 20 up" to "pan 0, tilt 20 up" in 0.56 s,
    the file there; the line in the record; the goodbye ("... I am
    powering off now ...") handed to the stand-in at 3.26 s;
    "Conversation ended.", "The program is about to power the Pi off:
    you said bye.", the cost; `head.rest` again, from home to home in
    0.32 s; "Powering the Pi off now: you said bye."; the stand-in run
    at 3.6 s. Then `watch.follow` of that code, given a person 17
    degrees to the right: `; the head stays: it is at rest before a
    power-off`, and the head had not moved. The rest was ended and the
    script's folder removed.
  - Deployed at 09:35 (`1dc4889`), and tried once more from the
    checkout at 09:42, against the REAL watch (its timer, its own
    process), nobody being in view. The conversation went as before
    (0.56 s to its home at the word, 0.31 s at the second call, the
    stand-in run at 09:42:35). Then the script turned the head 12
    degrees to the right by hand, which is not held back, left the rest
    standing for 65 s and ended it. The watch's lines:
    - 09:42:43 `nobody, as before (YOLOE 0.13); the head stays: it is at
      rest before a power-off`: a minute of nobody and a head that is
      not at home, which it would have taken back.
    - 09:43:04 `person: started the chat 'JustChat' (YOLOE 0.23); the
      head stays: it is at rest before a power-off`: somebody seen, the
      conversation started as ever, the head not turned to them.
    - The head still pointed "pan 12 right, tilt 20 up" at 09:43:41,
      when the rest was ended.
    - 09:44:27 `nobody: said 'I see nobody so I'll stop listening'
      (YOLOE 0.01); the head back to pan +0, tilt +20; ended the chat:
      nobody for 1 min`, and 09:44:45 `person: started the chat
      'JustChat' (YOLOE 0.24); the head turned to pan -1, tilt +25`: the
      looks turn the head again once the rest is over.
    - So a look still starts its conversation while the head is at
      rest. In a real power-off that needs somebody to come into view in
      the seconds in which the system stops, and the conversation then
      goes down with it. Not changed: it was not asked for.
    - Whether the "person" of 09:43:04 was somebody passing or
      something the camera sees 12 degrees to the right of its home is
      not known: the photo of a look that sees somebody is not kept. The
      look of 09:44:45 saw the same from the home itself, at 0.24.
    - The trial waited for that: its first try, at about 09:37, stopped
      itself, because the watch had started `JustChat` for the owner
      half a minute after the deploy (the first conversation with the
      new code). It was waited out, reading only, until the watch ended
      it at 09:41. Two conversations on Haiku in all, $0.0022, in the
      trials' own cost logs, which went with their folders.
- Tests: `tests/test_head.py`, 177 since the head's rest (2026-12-29),
  162 since the head's home (2026-12-27),
  151 since the second figure for a degree
  (2026-12-26), 140 since the following was added on
  2026-12-25 (128 that morning, 125 before), with a
  stand-in chip that behaves as
  the data sheet says (the prescaler refused while awake, auto-increment,
  the registers for all channels). `tests/__init__.py` sets
  `ROBOT_HEAD_BUS=none`: no test opens the real bus, and no run under test
  is offered the two tools on a Pi that has a head. 2,310 tests passed on
  the laptop (81 skipped) when it was written. Four tests of the Instruction Editor's tools
  window look at its last rows after End or a letter now: the list is two
  rows longer and they were below the fold.
- Not built: a speed for `move_head`; nodding and shaking the head as one
  call; turning by a place in a photo as a tool of the model's (below).
  The watch does turn by a place in a photo since 2026-12-25, with no
  model in it: `look_towards`, above.

### Tuning a servo

`head.sh tune pan` asks for lines and moves the servo as they are typed.
It has the whole range any servo is sent, 500 to 2,500 us: the limits are
what it is there to find.

| Typed | What it does |
|---|---|
| `+N`, `-N` | A longer or a shorter pulse by N microseconds, at most 200; `+` or `-` alone is 10 |
| `N` | To the pulse N, slowly |
| `centre` | It now looks straight ahead: 0 degrees |
| `limit` | It must go no further this way |
| `angle D` | It now stands D degrees from the centre. Given once on each side of the centre, each side gets its own scale |
| `hold on`, `hold off` | After a move it is held, or let go |
| `release` | Let it go now |
| `show`, `save`, `quit` | What is marked; write it; leave |

- The order: nudge to straight ahead, `centre`. Nudge one way until just
  before it strains or the cable pulls, a step or two back, `limit`. The
  other way, `limit`. Then to a place whose angle can be judged, and
  `angle`: for pan, square to the right is `angle 90`; for tilt, the
  platform level and facing up is `angle 90`. `save`.
- `angle` gives the sign as well as the scale: pan is positive to the
  robot's own right, tilt positive up, whichever way the servo is mounted.
  A judged angle is enough: the robot corrects by looking.
- `save` wants all four: the centre, both limits, an angle.
- Two scales, since 2026-12-26 (see "The code", the second figure for a
  degree): an `angle` marked above 0 and one marked below 0 give each
  side its own, and `show` then says both ("scale: -9.40 us a degree up,
  -10.80 down"). Marked on one side only, the one figure is for both, as
  it always was. A servo saved with one figure starts with it for both:
  the next `angle`, on whichever side, takes its place, and one on the
  other side after that makes it two. A servo saved with two keeps the
  side that is not marked. Two angles that have the servo turn opposite
  ways are not saved.
- A servo against its stop hums and takes its highest current. Back off at
  once; the limit goes a little before that.
- Noticed while reading the code on 2026-12-24, and not changed: `tune`
  warns of a jump only where nothing at all is known of the servo's
  place. Where the place is the one remembered from before the power was
  off, it says nothing, and the first nudge sends about that pulse at
  once: a servo that was turned by hand meanwhile jumps back there. The
  same holds for the first `move()` after the power was off. The owner
  was told to keep clear at the first nudge of the next day. It came up
  for real on 2026-12-25: the owner turned the limp head by hand to
  straight ahead, and the program still had tilt 16 degrees down (see
  "Tuned through the camera", "Straight ahead set again", for what was
  done about it that once).
- It takes its lines from a pipe as well as from the keys, and ends at
  the end of them: so figures found another way can be given to it, and
  it is still the program that writes the file. Done so on 2026-12-25,
  when the centre, the limits and the scale of both servos had been
  found through the camera (see "Tuned through the camera"). A servo
  that is tuned starts from its saved marks: to change one limit, a
  number, `limit` and `save` are enough.
- The owner can set straight ahead without typing a pulse: with the
  servos held at 0 and 0, the camera is seated on the platform so that
  it looks straight ahead. And the other way round, as on 2026-12-25:
  with the servos limp the head is turned by hand to straight ahead, and
  a session finds the pulses that give that view.
- The other way round has a limit, met on 2026-12-26: a limp head can be
  turned by hand to where no pulse takes it. The pan servo's shaft turns
  a little further than the range of pulses reaches, and straight ahead
  was set 13 degrees past its end. No figure in a file mends that: the
  head is taken off the shaft and put on again turned (see "Fixed to the
  base, and tuned again"). Seating the head with the servos held at 0
  and 0 cannot go wrong that way.

### The measuring program

`scripts/head_measure.py`, in the repo since the evening of 2026-12-26,
at the owner's word: "keep the measuring program in the repo". Until then
it had been written three times, on 2026-12-25 and twice over on
2026-12-26, each time as a check's own script fed over stdin. It is a
session's tool, and the owner's where they care for it: no run of the
robot's uses it and no tool of the model's reaches it.

- It runs on the Pi, from the checkout: `cd ~/robot && .venv/bin/python
  scripts/head_measure.py COMMAND ... [, COMMAND ...]`. A comma that
  stands alone separates the commands of one line, which share one
  opening of the camera. `help` lists them; the file's own first lines
  say what it is and what it keeps to.
- It needs numpy and Pillow, which are on the Pi for YOLOE
  (`requirements-yoloe.txt`). It is not part of the program: nothing in
  `robot/` imports it, and of the program it imports `robot.head` and
  where the data folder is.
- What moves nothing: `help`, `selftest`, `status`, `ref`, `now`, `cmp`,
  `far`, `noise`, `rows`, `mode`, `fov`, `save`, `clean`. What moves a
  servo: `burst`, `hold`, `step`, `walk`, `to`, `tour` (and `release`
  lets one go). The first four of those have the whole range any servo
  is sent, past the servo's saved limits, as `tune` and `pulse --wide`
  have: the third way past them, and like those two for finding them
  (`CLAUDE.md` names all three). Every pulse still goes through
  `move()`, or `Board.set_pulse` and `release` for a burst, and nothing
  is written outside 500 to 2,500 us.
- It refuses to use the camera or a servo while the watch is on, and
  says why: the watch takes photos with the same camera and turns the
  head by itself. It does not look whether a run is in progress: that is
  the session's to look at first, as before any check with the camera
  (`CLAUDE.md`, "Running and testing").
- Its frames and its log are in `/tmp/robot-head-measure` on the Pi,
  which is memory. `clean` removes them. A kept frame is a photo of the
  owner's room: `NAME.jpg` there is for a session to look at (`scp`),
  and no copy stays on a PC afterwards.
- A walk's rule for a stop, the strip of rows to match in, the turn of
  the picture and what a burst does are as "Fixed to the base, and tuned
  again, 2026-12-26" found them; the file says each where it does it.
- What its tests brought out: the turn of the picture as read from its
  two sides leans with how much fine detail the picture has (1.01 for a
  true 1.00 on a picture with detail four pixels across, 0.90 on one
  twice as smooth). The turn found by turning the picture back until it
  fits (`mode spin`, a walk with `spin`) does not lean, and pan's true
  degrees of 2026-12-26 were counted with that. The sweep with the
  camera 28 degrees up, which went into the camera's width of view, was
  read from the two sides: its share of that figure may be a few per
  cent off, inside the degree the figure is given to.
- `tests/test_head_measure.py`, 37 tests: the arithmetic on made-up
  pictures (a shift, a turn, a strip, two frames far apart), the frames
  of a stream cut anywhere, and the walks, bursts, tours and saves with
  a stand-in camera that shows where the stand-in chip of the head's
  tests has the two servos: a place a servo cannot pass, a step that
  sticks, two short steps in a row, a view with nothing in it, the watch
  on. They need numpy and Pillow: the desktop, which has neither, skips
  the file whole (one skip). So they were tried on the Pi in a scratch
  copy before the push, where the first run found a walk's summary
  dividing by nothing when the view had never moved.

### What is not known until it is tried

- Known since 2026-12-24, both halves of what was the first point here:
  the read works as written (the read-back test on the real chip, that
  evening), and the lock on `/dev/i2c-1` behaves as on an ordinary file
  (see "I2C switched on, 2026-12-24").
- The servos at the microphone. A held servo under load hums. Hands-free
  has the microphone open only while the robot waits, so a move is not
  heard; a hum while it waits may be taken for something said. `hold off`
  for that servo is the first thing to try.
  - Measured on 2026-12-25, both servos held at 0 and 0 with the webcam
    on: the room is 5.2 dB louder at the webcam's microphone than with
    both let go (three seconds each, the middle level of each tenth of a
    second, nobody speaking). None of it is in the low hum: it is the
    higher buzz of a servo holding. Whether the hands-free ear takes it
    for speech was not tried: that needs a run of the owner's.
- Whether tilt, let go, holds the webcam or sinks. It holds: let go on
  2026-12-25 with the webcam on, the view was the same four minutes
  later, and the owner's hand-set head had stayed put for an hour
  before that.
- The head after a spoken "bye". The chip lives on the Pi's 3.3 V pin and
  goes on sending its pulses for as long as it has power. Raspberry Pi's
  documentation (read on 2026-12-21) does not say whether that pin stays
  up once the Pi has powered itself off. What it does say: a Pi 4 as it
  comes has `WAKE_ON_GPIO=1` and `POWER_OFF_ON_HALT=0` in its bootloader's
  settings, and only with the second at 1 and the first at 0 does a halt
  "switch off all PMIC outputs". So on a Pi 4 the pin very probably stays
  up; a Pi 3 has no such switch at all (as remembered).
  - If it stays up: after "bye" the servos stay HELD, humming and drawing
    their current, until the bench supply is switched off. And after a
    restart of the Pi with its power left on, the chip still has
    everything: `wake()` leaves it alone and the head's place is known.
  - If it goes: the servos go limp, and the chip starts afresh.
  - Which it is shows the first time: `head.sh check` after a restart
    says "It was asleep", or does not. On 2026-12-24 it said so after
    the power had been off altogether, which is not this case.
  - Whether the power-off should let the servos go first is the owner's
    to decide. Not built: `power.py` knows nothing of the head.
- A halted Pi 4 wakes when GPIO3 is pulled low (the documentation's
  "wake-up if GPIO3 is pulled low"), and GPIO3 is SCL, pin 5. The servo
  board only listens on that wire, so it should never do that. A wire of
  the bus touched to ground while the Pi is halted with its power on
  would: wire with the supply off.
- The watch looks where the head points. A head turned away from the
  person shows the watch nobody, and after a minute it ends the
  conversation; somebody heard within the minute still counts as there
  (see "The watch"). A photo taken while the head moves is blurred.
- A buzz in the speaker from the shared supply.
- What the servos draw: read from the supply's display at step 5. Not
  read on 2026-12-25: a session does not see the display.
  `get_throttled` stayed at `0x0` through every sweep that day.
- The camera's angle of view, for turning by a place in a photo. Known
  since 2026-12-26: 51.6 degrees across, which is what Logitech's "58
  degrees" across the diagonal comes to, borne out to within a degree by
  the turn of the picture in two sweeps of pan (see "Fixed to the base,
  and tuned again", "The camera's width of view, put right"). The 55.4
  of 2026-12-25 was too wide. On the 1920-pixel picture the focal length
  is 1,986 pixels, so something seen x pixels right of the middle is
  `atan(x / 1986)` to the right. To bring something nearer than a metre
  or so to the middle the head has to turn a little less than that, the
  lens being some centimetres in front of the axes.
- How well the head comes back to a place. As it is mounted since
  2026-12-26: pan within about 2 degrees and tilt within 2.6 near level,
  by which way each came (1.3 and 0.3 on 2026-12-25, in the mounting of
  that day). Tilt's own step near level is about a degree. Finer than
  that cannot be asked of these servos. Within its play the camera also
  shifts by itself: tilt held at one pulse and not moved, the view sank
  0.5 degrees in a quarter of an hour of slow pan steps and rose 0.6 in
  six fast sweeps.
- Whether the head has done settling on its shaft and base (see "Fixed
  to the base, and tuned again", "The head settled after it was put on,
  once"): a degree in the first half hour, nothing in the next.
- What a burst does to a servo whose place is not known. Known since
  2026-12-26: two pulses, nothing; three, and it goes on with the move
  at full speed after they have stopped, 114 degrees on one burst (see
  "Fixed to the base, and tuned again").
- What stops tilt above 75 degrees up, and whether the webcam clears
  the table top when it tilts all the way down with pan at either end of
  its range (first in "Owed on the Pi"). From 40 degrees left to 40
  right the way down is proven.

### The head itself

From the plan of 2026-12-04, as it was, with the parts' figures put right.
Built by the owner by the morning of 2026-12-25: the webcam is on the
platform and the kit on the robot's base, "attached with two way trape
... but is free to move". How the webcam is fixed to the platform, what
it weighs and whether its clip came off are not in these notes: the
owner did it and a session has not seen it. The tape under the kit
worked loose once under the hardest moves of that day, and by 2026-12-26
the owner had fixed the kit to the base. What the camera showed of the
head as it is fixed now is in "Fixed to the base, and tuned again": tilt
nods 72 degrees down and 75 up from the owner's level view, with nothing
in its way where it was walked, and pan turns 85 degrees to the right
and 86 to the left of the owner's straight ahead, since the head was
taken off the pan servo's shaft that afternoon and put on again turned.

- The kit is made for very light cameras. The webcam is about 100 g with
  its clip (as remembered, not weighed). The owner will take the clip off,
  sawing it off if need be, and weigh the webcam then.
- What loads a servo is weight times the distance from its axis. The
  SG92R is given as 2.5 kg cm; for holding steadily with no hum, a third
  of that or less. 80 g at 3 cm from the nodding servo's shaft are
  0.24 kg cm, and 100 g at 4 cm are 0.4. So the servo's strength is
  probably not the limit: the thin plastic bracket and the balance are.
- To measure: the webcam's weight without its cable on the scale, and the
  distance from the nodding servo's shaft to the middle of the webcam as
  mounted.
- Taking the clip off: first see whether it comes off at its hinge (how it
  is fixed is not known here). Sawing: the clip's arm and not the housing,
  the cable's strain relief left whole, the lens covered. It cannot be
  undone: hold the webcam on the bracket with tape first, to see that it
  fits.
- Mounting: the webcam over the nodding axis, as low and close as it goes
  (strong double-sided foam tape and a cable tie should do at this
  weight), the USB cable in a loose loop and fixed to the bracket near the
  webcam: it is stiff for what these servos can push.
- The speaker: suggested for the robot's BODY, not the head. On the head
  it loads the nodding servo and sits a couple of centimetres from the
  webcam's microphone, which is what the robot hears through (see
  "Hearing").
- When it is built: this section becomes what was done and measured, and
  `README.md`'s table of the robot as it stands gets the head.

## Planned: a laser on the head that measures distance

Planned by the owner on 2026-12-09 ("Add to plan"), NOT built, no part
bought and nothing tried. It is an extension of the head above and needs
that built first. The figures are from the parts' data sheets as a
session remembered them, to be checked against the sheets before
anything is bought.

- How it came about. The owner asked whether two webcams could be used
  at once (yes: a second is `/dev/video2`, both in MJPG; the names can
  swap between restarts, so `/dev/v4l/by-path/`, and the first
  microphone listed may then be the wrong one, see `ROBOT_MIC_DEVICE`)
  and whether the AI could tell distances from the two photos. Told
  that the distance would have to be worked out by a program (OpenCV,
  a calibration with a checkerboard, a rigid mount; a model cannot
  measure a shift of pixels by eye) and that a laser sensor is simpler
  and more exact for one direction, the owner chose that: "a laser
  distance measurer together with the 2 servo webcam pivot mechanism
  that could centre images ... on the object to which distance is to
  be measured". Two webcams for stereo are not planned.
- The idea: the sensor sits on the head beside the webcam and looks
  where it looks. The robot takes a photo, the model says where the
  object is in the frame, the servos turn the head by the matching
  angle (the Brio 100 sees 51.6 degrees across, known since
  2026-12-26, so a pixel is a
  known part of a degree), a second photo checks, and after two or
  three rounds the sensor is read.
- The choice that matters is how narrow the sensor's beam is.

  | Sensor | Range | Beam | Spot at 2 m |
  |---|---|---|---|
  | VL53L1X (the common small chip) | to about 4 m | about 15 to 27 degrees | 50 to 90 cm |
  | TF-Luna (a small lidar module) | to about 8 m | about 2 degrees | about 7 cm |

  The chip measures whatever fills its wide cone: aimed at a cup it
  reports the table or the wall. For the distance to ONE object the
  narrow kind is wanted. Suggested by the session: the TF-Luna kind.
  Not decided by the owner, nothing bought.
- Where a TF-Luna is sold in Australia, from a web search on 2026-12-10
  (the shops' pages were not opened; prices and stock to be checked):
  Core Electronics, a Waveshare one at $44.95 and a Seeed Studio one at
  about $43 (the same shop as the Pololu module of the battery plan, so
  one order); Little Bird Electronics in Sydney at $46.75 and about $8
  postage; Amazon.com.au and eBay (mostly sent from China). Core's DFRobot
  SEN0340 listing is discontinued. Told to the owner: it talks UART as it
  comes and I2C only when its pin 5 is on GND as it powers up (as
  remembered: check the manual that comes with it), and its 6-wire cable
  should be in the listing.
- An HC-SR04 ultrasonic sensor in its place, asked about by the owner on
  2026-12-10 and added to the plan at the owner's word. What was told,
  from memory of the part and of Raspberry Pi OS, not tried:
  - Four pins and no I2C: VCC to 5 V (about 15 mA), GND, Trig to a GPIO
    (suggested GPIO17, pin 11; the Pi's 3.3 V triggers it), and Echo to
    another (suggested GPIO27, pin 13). Those two were free of every other
    plan: I2C has GPIO2 and 3, the amplifier GPIO18, 19 and 21, the
    listening light GPIO24. Since 2027-01-01 a plan for an RGB LED names
    them too (`docs/rgb-led-plan.md`, not built): with both built, this
    sensor goes on two others.
  - Echo gives 5 V and the Pi's pins take 3.3 V at most: it goes through
    a divider, Echo to 1 kOhm to the GPIO, and from the GPIO 2 kOhm to
    GND. Wired straight, it can damage the pin. The HC-SR04P (a 3.3 V
    version) needs no divider when it runs on 3.3 V: the listing says
    which one it is.
  - The reading: Echo stays high for the sound's trip there and back,
    about 58 microseconds per centimetre, which Linux cannot time
    reliably from a program (a fraction of a millisecond late is
    centimetres). The kernel has a driver for it: a `hc-sr04` overlay in
    `config.txt` (as remembered, `dtoverlay=hc-sr04,trig-gpio=17,
    echo-gpio=27`: check `/boot/firmware/overlays/README`), and the
    distance in millimetres in a file under `/sys/bus/iio/devices/`.
    That fits how the code knows its hardware (through the Pi's own
    programs, no third-party library). A setting of the Pi, the owner's,
    with a restart after.
  - What differs from the TF-Luna: $3 to $5 in place of about $45; a cone
    of about 15 degrees as sold and wider in practice (a spot of 50 cm or
    more at 2 m, against about 7 cm); 2 cm to about 4 m; soft things
    (clothes, curtains, people) swallow the sound and slanted surfaces
    send it away; the speed of sound goes with the temperature. Its
    40 kHz is far above what the webcam's microphone records.
  - What it means for this plan: with so wide a cone, centring the head
    on one object means little, since the nearest thing in the cone is
    what is measured. The aiming below is for a narrow beam.
  - Where it is the better part: on the body for driving, once there are
    wheels, where a wide cone sees whatever is in the way. Two or three
    across the front cost less than one TF-Luna.
  - Suggested by the session: the TF-Luna on the head for the distance to
    a chosen object, HC-SR04s later on the body against obstacles. Not
    decided by the owner, nothing bought.
- Wiring: both kinds speak I2C and can share the two wires of the servo
  driver (GPIO2 and 3) at another address (the driver is 0x40; the
  VL53L1X answers at 0x29, the TF-Luna at 0x10 once it is set to I2C,
  as remembered). The VL53L1X runs on 3.3 V. The TF-Luna wants 5 V and
  about 70 mA, with signals of 3.3 V: its power from where is to be
  decided with the rest of the head's power, not assumed from the Pi's
  pin.
- On the head: a few grams, nothing to the nodding servo beside the
  webcam. Fixed so that it cannot shift against the webcam: the aiming
  below depends on it.
- Aiming. The light is infrared: it cannot be seen, and the webcam
  very likely filters it out. So where the beam falls in the picture
  is found once: the head is turned across a sharp edge (a door frame
  against a far wall), the reading jumps, and the pixel of the edge at
  that moment is the beam's. It will be near the middle and not on it,
  the sensor being beside the lens, and the offset counts for more the
  nearer the object is.
- What to expect:
  - A servo of this kind places to about a degree, which is about
    3.5 cm sideways at 2 m. Enough for a cup or larger; small or far
    things will be hit and miss.
  - Each round of centring is a photo and a call to the model. For a
    target that a program can find (a face, a coloured thing) the
    centring could be a script and the model be asked for the result
    only. Not decided.
  - More turning of the head is more servo noise at the microphone,
    the question the head's own plan leaves open.
- Software, when it comes to it: as for the servos, a skill that uses
  the shell tool and sends the few bytes over I2C fits what there is;
  the other way is a tool in the code with the standard library only.
  No code was changed for this plan. (Since 2026-12-21 the servos have
  code of their own, `robot/head.py`, which opens the bus itself: a
  sensor on the same two wires could go the same way, at its own
  address. And a place in a photo could then become an angle in
  `move_head`, once the camera's angle of view has been measured. It
  was, on 2026-12-25: see "What is not known until it is tried".)
- The order suggested: the head built and holding the webcam first
  (above); then the sensor wired and read by hand with nothing moving;
  then where its beam falls in the picture; then the centring.
- When it is built: as for the head, this becomes what was done and
  measured, and the sensor is named in `CLAUDE.md` ("Target device",
  "What is attached") and `README.md`.
