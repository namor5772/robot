# RGB LED on the robot's Pi: wiring and Python code

A plan from 1 January 2027, saved at the owner's request. Nothing in it is
built or wired yet.

It works with four jumper leads. There are no extra parts to buy and nothing
to install.

## The board

- The board is taken to be Jaycar's XC4428. In
  [its datasheet](https://media.jaycar.com.au/product/resources/XC4428_datasheetMain_67853.pdf),
  V is the shared plus, so a colour lights when its pin goes low.
- Look at the board first: three tiny resistors should sit beside the LED
  (marked 331 in the datasheet's photo). If there are none, don't connect it.

## Wiring, with the Pi's power off

- V to pin 17 (3.3 V)
- R to pin 11 (GPIO17)
- G to pin 13 (GPIO27)
- B to pin 15 (GPIO22)
- Mind the two 17s: header pin 17 is the 3.3 V, and GPIO17 is header pin 11.
- The four pins are side by side in the row away from the Pi's edge, 6th to
  9th from the SD card's end.
- Go by the letters on the LED board, not their order. Use female-to-female
  leads. There is no ground wire.
- **Never put V on pin 2 or 4.** Those are 5 V, and the colour pins only take
  3.3 V.
- Nothing is on these four pins, by the notes. The Pi didn't answer on the
  day of this plan, so check them before switching anything.
- Pins 11 and 13 were also suggested for an ultrasonic distance sensor, which
  isn't bought (`docs/claude/head.md`). If both get built, the sensor goes on
  two other pins.
- If it's too dim on 3.3 V: V goes to the breadboard's 5 V rail, and each
  colour gets a transistor and a 2.2 kOhm resistor, like the robot's other
  two lights. A colour then lights when its pin goes high, so `dl` and `dh`
  change places in the code.

## Python code

A new file, `robot/rgb.py`. Like the code for the green and red lights
(`robot/light.py`), it sets the pins with `pinctrl`, which the Pi already has.

```python
PINS = {"red": "17", "green": "27", "blue": "22"}   # GPIO numbers, not header pins
COLOURS = {"off": [], "red": ["red"], "green": ["green"], "blue": ["blue"],
           "yellow": ["red", "green"], "cyan": ["green", "blue"],
           "magenta": ["red", "blue"], "white": ["red", "green", "blue"]}

def show(colour):
    for name, gpio in PINS.items():
        level = "dl" if name in COLOURS[colour] else "dh"   # low = lit
        subprocess.run(["pinctrl", "set", gpio, "op", level], check=True)
```

- To use it on the Pi: `.venv/bin/python -m robot.rgb red`, or `off`, or
  `test` to go through all the colours.
- A colour stays on until the next command, even after the program has ended.
- Not planned here: when the robot lights it, and in which colour.

## Still to decide

- In-between shades and fading as well? The suggestion is to start without
  them. They need a program that keeps running while the LED is lit, and they
  may flicker when the Pi is busy.

## To have it built

Tell Claude Code to start the plan in `docs/rgb-led-plan.md`. It then writes
the file with its tests, adds the pins to the README's picture, puts it on the
robot and runs `test`.
