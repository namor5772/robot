"""The picture of the Pi's header (docs/header-pins.svg), which is kept by
hand: that whoever changes it leaves all forty pins in their places and under
Raspberry Pi's own names, and that the pins the code itself uses are drawn as
taken. What is wired to a pin cannot be tested: that is in the notes."""

import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from robot import head, light

PICTURE = Path(__file__).resolve().parent.parent / "docs" / "header-pins.svg"
SVG = "{http://www.w3.org/2000/svg}"

# Pin 1 to pin 40 as Raspberry Pi's documentation names them ("40-pin GPIO
# header", "Pin functions", read on 2026-12-21), its GPn written GPIOn.
NAMES = """
    3V3    5V      GPIO2  5V      GPIO3  GND     GPIO4  GPIO14  GND    GPIO15
    GPIO17 GPIO18  GPIO27 GND     GPIO22 GPIO23  3V3    GPIO24  GPIO10 GND
    GPIO9  GPIO25  GPIO11 GPIO8   GND    GPIO7   GPIO0  GPIO1   GPIO5  GND
    GPIO6  GPIO12  GPIO13 GND     GPIO19 GPIO16  GPIO26 GPIO20  GND    GPIO21
""".split()
OWNERS = {"amp", "light", "head", "feed", "held", "free"}  # who has a pin
SURE = {"plan", "unsure"}  # how sure, where it is not wired


class Pin:
    """One <g class="pin ..."> of the picture, as a reader of the file sees it."""

    def __init__(self, group):
        self.classes = set(group.get("class").split())
        self.number = int(group.get("data-pin"))
        self.name = group.get("data-name")
        self.row = float(re.fullmatch(r"translate\(0,([\d.]+)\)",
                                      group.get("transform")).group(1))
        self.texts = {}
        for text in group.iter(SVG + "text"):
            self.texts[text.get("class").split()[0]] = "".join(text.itertext())
        self.pad, = (part for part in group if part.get("class") == "pad")
        self.square = self.pad.tag == SVG + "rect"
        self.column = (float(self.pad.get("x")) + float(self.pad.get("width")) / 2
                       if self.square else float(self.pad.get("cx")))
        self.band = any(part.get("class") == "band" for part in group)
        self.chip = any(part.get("class") == "chip" for part in group)
        self.owner = self.classes & OWNERS


class TheHeaderPicture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ET.parse(PICTURE).getroot()
        cls.pins = [Pin(group) for group in cls.root.iter(SVG + "g")
                    if "pin" in group.get("class", "").split()]
        cls.by_number = {pin.number: pin for pin in cls.pins}
        cls.by_name = {}
        for pin in cls.pins:
            cls.by_name.setdefault(pin.name, []).append(pin)

    def test_the_names_here_are_the_headers(self):
        self.assertEqual(len(NAMES), 40)
        self.assertEqual([number for number, name in enumerate(NAMES, 1) if name == "5V"],
                         [2, 4])
        self.assertEqual([number for number, name in enumerate(NAMES, 1) if name == "3V3"],
                         [1, 17])
        self.assertEqual([number for number, name in enumerate(NAMES, 1) if name == "GND"],
                         [6, 9, 14, 20, 25, 30, 34, 39])
        self.assertEqual(len({name for name in NAMES if name.startswith("GPIO")}), 28)

    def test_all_forty_pins_are_there_once_under_raspberry_pis_names(self):
        self.assertEqual(sorted(pin.number for pin in self.pins), list(range(1, 41)))
        for pin in self.pins:
            self.assertEqual(pin.name, NAMES[pin.number - 1], f"pin {pin.number}")

    def test_each_pin_shows_its_own_number_and_name(self):
        for pin in self.pins:
            self.assertEqual(pin.texts["num"], str(pin.number))
            self.assertEqual(pin.texts["name"], pin.name, f"pin {pin.number}")

    def test_odd_pins_are_the_left_column_and_pin_1_is_at_the_top(self):
        left, = {pin.column for pin in self.pins if pin.number % 2}
        right, = {pin.column for pin in self.pins if not pin.number % 2}
        self.assertLess(left, right)
        for pin in self.pins:
            self.assertEqual("odd" in pin.classes, pin.number % 2 == 1, f"pin {pin.number}")
            self.assertEqual("even" in pin.classes, pin.number % 2 == 0, f"pin {pin.number}")
        rows = [self.by_number[number].row for number in range(1, 41)]
        self.assertEqual(rows[0::2], rows[1::2])  # a pair shares its row
        self.assertEqual(rows[0::2], sorted(set(rows)))  # and each pair is one further down
        steps = {round(below - above, 3) for above, below in zip(rows[0::2], rows[2::2])}
        self.assertEqual(len(steps), 1, "the pairs are not evenly spaced")

    def test_pin_1_alone_has_the_square_pad(self):
        self.assertEqual([pin.number for pin in self.pins if pin.square], [1])

    def test_it_says_which_end_is_which(self):
        placed = {"".join(text.itertext()): float(text.get("y"))
                  for text in self.root.iter(SVG + "text") if text.get("y")}
        self.assertLess(placed["SD CARD'S END"], self.by_number[1].row)
        self.assertGreater(placed["USB PORTS' END"], self.by_number[40].row)

    def test_every_pin_has_one_owner_and_a_taken_one_says_what_is_on_it(self):
        for pin in self.pins:
            self.assertEqual(len(pin.owner), 1, f"pin {pin.number}: {sorted(pin.classes)}")
            self.assertLessEqual(pin.classes - OWNERS - {"pin", "odd", "even"}, SURE,
                                 f"pin {pin.number}: {sorted(pin.classes)}")
            taken = pin.owner != {"free"}
            self.assertEqual(pin.band, taken, f"pin {pin.number}: the band behind its words")
            if taken:
                self.assertTrue(pin.texts.get("use", "").strip(), f"pin {pin.number}")
            else:
                self.assertFalse(pin.classes & SURE, f"pin {pin.number}")

    def test_the_5_volt_pins_and_no_others_wear_the_red_chip(self):
        self.assertEqual(sorted(pin.number for pin in self.pins if pin.chip), [2, 4])

    def test_the_pins_the_code_uses_are_drawn_as_theirs(self):
        # The two lights: robot.light counts by GPIO number.
        for which, word in ((light.LISTENING, "Listening light"), (light.BUSY, "Busy light")):
            lit, = self.by_name[f"GPIO{which.gpio}"]
            self.assertEqual(lit.owner, {"light"}, word)
            self.assertIn(word, lit.texts["use"])
        # The head: I2C bus 1 is GPIO2 (SDA) and GPIO3 (SCL) on this header.
        self.assertEqual(head.DEFAULT_BUS, 1)
        for name, word in (("GPIO2", "SDA"), ("GPIO3", "SCL")):
            wire, = self.by_name[name]
            self.assertEqual(wire.owner, {"head"}, name)
            self.assertIn(word, wire.texts["use"])

    def test_the_readme_shows_it(self):
        readme = (PICTURE.parent.parent / "README.md").read_text(encoding="utf-8")
        self.assertIn("](docs/header-pins.svg)", readme)


if __name__ == "__main__":
    unittest.main()
