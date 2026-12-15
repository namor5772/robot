# The head

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

## Planned: a head that turns and nods

Planned by the owner on 2026-12-04, NOT built and nothing of it tried: no
part is wired, no setting of the Pi was changed, and nothing in the code
knows a servo. What follows is from the parts' documentation as
remembered and from what is known of the robot, to be checked when it is
built. What is suggested here was suggested by a session and is not the
owner's decision until the owner says so. It goes together with the
amplifier, built since 2026-12-15 (see "Sound", its section "The
amplifier on the GPIO pins and one speaker"), and the planned
battery (see "Target device", its section "Planned: running from a
battery").

- The parts, which the owner has: a "Mini Pan-Tilt Kit - Assembled with
  Micro Servos" (two small servos, one turning and one nodding), and
  Adafruit's "16-Channel 12-bit PWM/Servo Driver - I2C interface -
  PCA9685". The webcam is to sit on the kit, as the robot's head. The
  owner thought of the planned small speaker there as well.
- Why a driver board: a servo wants a pulse of an exact length 50 times a
  second, and Linux is bad at such timing. The PCA9685 makes the pulses
  itself and goes on making them after one command, so the Pi times
  nothing. I2C is a bus of two wires on which the Pi sends short commands
  to a chip by its address: this one answers at 0x40.
- The wiring. The board has two power inputs, one for its chip and one
  for the servos.

  | Driver | Goes to | What it is |
  |---|---|---|
  | VCC | Pi's pin 1 (3.3 V) | Power for the chip alone. 3.3 V, NOT 5 V: it sets the voltage of the two signal lines, and the Pi's pins are 3.3 V. |
  | GND | Pi's pin 9 (GND) | Ground |
  | SDA | Pi's pin 3 (GPIO2) | I2C data |
  | SCL | Pi's pin 5 (GPIO3) | I2C clock |
  | OE | not connected | The outputs are on when it is left alone |
  | V+ (the pin) | not connected | The servos' power comes in at the screw terminal |

  - The servos' power: the board's screw terminal, + and -, from a
    step-down module (below).
  - The servos: in channels 0 and 1. Brown or black to the GND row, red to
    V+, orange or yellow to the PWM row.
  - No clash with the amplifier: that has GPIO18, 19 and 21, this GPIO2
    and 3.
- The servos' power, from the owner's adjustable module (the XL4015 one,
  see the battery section): it suits. Servos of this kind take 4.8 to 6 V
  and up to about 0.7 A each when held, so 1.5 A at the worst for two.
  NEVER from the Pi's own 5 V: their peaks would bring the Pi down.
  - The module's input from the battery (or the bench supply), its output
    to the board's screw terminal.
  - Set up: with nothing on its output, the voltage to 5.0 V with a
    multimeter, and not above 6 V, the servos' limit; the current's screw
    to its highest; both then fixed with a drop of glue.
  - An electrolytic capacitor of 470 to 1,000 uF (10 V or more) in the
    place the board has for one: it takes up the servos' peaks.
  - On the bench supply, the first power-up with its limit at about
    0.5 A.
  - The same module can feed the amplifier too (about 2.3 A at the very
    worst). The risk: the servos' peaks as clicks or a buzz in the
    speaker. Begin with both on it and listen; if it is heard, the
    amplifier gets a module of its own.
- The head itself:
  - The kit is made for very light cameras. The webcam is about 100 g
    with its clip (as remembered, not weighed). The owner will take the
    clip off, sawing it off if need be, and weigh the webcam then.
  - What loads a servo is weight times the distance from its axis. Such
    servos manage about 1.6 to 1.8 kg cm at 5 V (a typical figure, not
    from the kit's sheet); for holding steadily with no hum, a third of
    that or less, about 0.5 kg cm. 80 g at 3 cm from the nodding servo's
    shaft are 0.24 kg cm, and 100 g at 4 cm are 0.4. So the servo's
    strength is probably not the limit: the thin plastic bracket and the
    balance are.
  - To measure: the webcam's weight without its cable on the scale, and
    the distance from the nodding servo's shaft to the middle of the
    webcam as mounted.
  - Taking the clip off: first see whether it comes off at its hinge (how
    it is fixed is not known here). Sawing: the clip's arm and not the
    housing, the cable's strain relief left whole, the lens covered. It
    cannot be undone: hold the webcam on the bracket with tape first, to
    see that it fits.
  - Mounting: the webcam over the nodding axis, as low and close as it
    goes (strong double-sided foam tape and a cable tie should do at this
    weight), the USB cable in a loose loop and fixed to the bracket near
    the webcam: it is stiff for what these servos can push.
  - The speaker: suggested for the robot's BODY, not the head. On the
    head it loads the nodding servo and sits a couple of centimetres from
    the webcam's microphone, which is what the robot hears through (see
    "Hearing").
  - The microphone will hear the servos. Hands-free listens to the room
    (see "Hands-free"), and a servo's whine right beside the microphone
    may be taken for something said. How the segmenter takes it was not
    looked into: to be tried once the head moves.
  - Each servo's safe range is found slowly. One driven against its stop
    is held: it gets hot and takes its highest current.
- Software, when it comes to it. No code was changed for this plan.
  - I2C is switched on in the Pi's settings (`dtparam=i2c_arm=on` in
    `config.txt`, or `raspi-config`): a setting of the Pi, the owner's.
    `i2cdetect -y 1` should then show `40`.
  - How the robot would move its head: the way that fits what there is
    is a skill that uses the shell tool, as `take-photo` does for the
    camera, with `i2cset` sending the few bytes. The other way is a tool
    in the code that uses the standard library only. Adafruit's Python
    library works and brings many packages with it, which this project
    avoids (see "Conventions").
- The order suggested:
  1. The driver wired to the Pi with no power for the servos, I2C on,
     and it answers at `40`.
  2. The module set up on the bench supply and connected to the screw
     terminal.
  3. One servo moved with nothing on it, and its safe range found.
  4. The webcam alone on the head: does the nodding servo hold it with
     no hum and no drift?
  5. Where the speaker goes, decided after hearing how loud the servos
     are at the microphone.
- When it is built: this section becomes what was done and measured, and
  the head is named in `CLAUDE.md` ("Conventions", which says today that
  no motor is wired into the code) and `README.md`.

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
  angle (the Brio 100 sees about 50 degrees across, so a pixel is a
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
    another (suggested GPIO27, pin 13). Those two are free of every other
    plan: I2C has GPIO2 and 3, the amplifier GPIO18, 19 and 21, the
    listening light GPIO24.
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
  No code was changed for this plan.
- The order suggested: the head built and holding the webcam first
  (above); then the sensor wired and read by hand with nothing moving;
  then where its beam falls in the picture; then the centring.
- When it is built: as for the head, this becomes what was done and
  measured, and the sensor is named in `CLAUDE.md` ("Conventions") and
  `README.md`.
