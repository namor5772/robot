# The head

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

## Planned: a head that turns and nods

Planned by the owner on 2026-12-04, NOT built and nothing of it tried: no
part is wired, no setting of the Pi was changed, and nothing in the code
knows a servo. What follows is from the parts' documentation as
remembered and from what is known of the robot, to be checked when it is
built. What is suggested here was suggested by a session and is not the
owner's decision until the owner says so. It goes together with the
planned amplifier (see "Sound", its section "Planned") and the planned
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
