"""The listening light: the command that switches it, and that a light which
cannot be switched stops nothing. No pin is ever set: `pinctrl` is a stand-in."""

import os
import subprocess
import unittest
from unittest import mock

from robot import light


def done(code=0, err=""):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout="", stderr=err)


class ThePin(unittest.TestCase):
    def pin(self, given):
        with mock.patch.dict(os.environ, {light.PIN_ENV: given}):
            return light.pin()

    def test_it_is_gpio24_unless_the_environment_names_another(self):
        self.assertEqual(self.pin(""), "24")
        self.assertEqual(self.pin("25"), "25")

    def test_the_environment_can_name_none(self):
        for given in ("none", "off", "No", "x7"):
            self.assertEqual(self.pin(given), "", given)

    def test_the_tests_name_none(self):
        self.assertEqual(light.pin(), "")  # tests/__init__.py


class Switching(unittest.TestCase):
    def setUp(self):
        light._broken = ""
        self.addCleanup(setattr, light, "_broken", "")
        for patch in (mock.patch.dict(os.environ, {light.PIN_ENV: ""}),
                      mock.patch.object(light.shutil, "which", return_value="/usr/bin/pinctrl")):
            patch.start()
            self.addCleanup(patch.stop)

    def test_on_sets_the_pin_high_and_off_low(self):
        with mock.patch.object(light.subprocess, "run", return_value=done()) as run:
            self.assertEqual(light.switch(True), "")
            self.assertEqual(light.switch(False), "")
        self.assertEqual([call.args[0] for call in run.call_args_list],
                         [["pinctrl", "set", "24", "op", "dh"],
                          ["pinctrl", "set", "24", "op", "dl"]])

    def test_where_there_is_no_pinctrl_nothing_happens(self):
        with mock.patch.object(light.shutil, "which", return_value=None), \
                mock.patch.object(light.subprocess, "run") as run:
            self.assertEqual(light.switch(True), "")
        run.assert_not_called()

    def test_with_no_pin_nothing_happens(self):
        with mock.patch.dict(os.environ, {light.PIN_ENV: "none"}), \
                mock.patch.object(light.subprocess, "run") as run:
            self.assertEqual(light.switch(True), "")
        run.assert_not_called()

    def test_a_failure_is_said_once_and_the_light_is_then_left_alone(self):
        with mock.patch.object(light.subprocess, "run",
                               return_value=done(1, "  permission\n denied ")) as run:
            self.assertEqual(light.switch(True), "permission denied")
            self.assertEqual(light.switch(False), "")
        self.assertEqual(run.call_count, 1)

    def test_a_command_that_cannot_run_raises_nothing(self):
        for error in (OSError("no such file"), subprocess.TimeoutExpired("pinctrl", 5)):
            light._broken = ""
            with mock.patch.object(light.subprocess, "run", side_effect=error):
                self.assertTrue(light.switch(True))

    def test_a_failure_without_words_says_its_code(self):
        with mock.patch.object(light.subprocess, "run", return_value=done(2)):
            self.assertEqual(light.switch(True), "pinctrl ended with code 2")


if __name__ == "__main__":
    unittest.main()
