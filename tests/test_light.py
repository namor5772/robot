"""The two lights: the command that switches one, and that a light which
cannot be switched stops nothing. No pin is ever set: `pinctrl` is a stand-in."""

import os
import subprocess
import unittest
from unittest import mock

from robot import light


def done(code=0, err=""):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout="", stderr=err)


class ThePin(unittest.TestCase):
    def pin(self, given, which=light.LISTENING):
        with mock.patch.dict(os.environ, {which.env: given}):
            return which.pin()

    def test_the_listening_light_is_gpio24_unless_the_environment_names_another(self):
        self.assertEqual(light.LISTENING.env, "ROBOT_LISTEN_LIGHT_PIN")
        self.assertEqual(self.pin(""), "24")
        self.assertEqual(self.pin("23"), "23")

    def test_the_busy_light_is_gpio25_unless_the_environment_names_another(self):
        self.assertEqual(light.BUSY.env, "ROBOT_BUSY_LIGHT_PIN")
        self.assertEqual(self.pin("", light.BUSY), "25")
        self.assertEqual(self.pin("16", light.BUSY), "16")

    def test_each_light_has_a_pin_and_a_name_of_its_own(self):
        self.assertNotEqual(light.LISTENING.gpio, light.BUSY.gpio)
        self.assertNotEqual(light.LISTENING.env, light.BUSY.env)
        # Naming another pin for one leaves the other where it was.
        with mock.patch.dict(os.environ, {light.LISTENING.env: "", light.BUSY.env: "16"}):
            self.assertEqual((light.LISTENING.pin(), light.BUSY.pin()), ("24", "16"))

    def test_the_environment_can_name_none(self):
        for which in (light.LISTENING, light.BUSY):
            for given in ("none", "off", "No", "x7"):
                self.assertEqual(self.pin(given, which), "", given)

    def test_the_tests_name_none(self):
        self.assertEqual(light.LISTENING.pin(), "")  # tests/__init__.py
        self.assertEqual(light.BUSY.pin(), "")


class Switching(unittest.TestCase):
    def setUp(self):
        for which in (light.LISTENING, light.BUSY):
            which.broken = ""
            self.addCleanup(setattr, which, "broken", "")
        for patch in (mock.patch.dict(os.environ, {light.LISTENING.env: "",
                                                   light.BUSY.env: ""}),
                      mock.patch.object(light.shutil, "which", return_value="/usr/bin/pinctrl")):
            patch.start()
            self.addCleanup(patch.stop)

    def test_on_sets_the_pin_high_and_off_low(self):
        with mock.patch.object(light.subprocess, "run", return_value=done()) as run:
            self.assertEqual(light.LISTENING.switch(True), "")
            self.assertEqual(light.LISTENING.switch(False), "")
        self.assertEqual([call.args[0] for call in run.call_args_list],
                         [["pinctrl", "set", "24", "op", "dh"],
                          ["pinctrl", "set", "24", "op", "dl"]])

    def test_the_busy_light_is_switched_on_its_own_pin(self):
        with mock.patch.object(light.subprocess, "run", return_value=done()) as run:
            self.assertEqual(light.BUSY.switch(True), "")
            self.assertEqual(light.BUSY.switch(False), "")
        self.assertEqual([call.args[0] for call in run.call_args_list],
                         [["pinctrl", "set", "25", "op", "dh"],
                          ["pinctrl", "set", "25", "op", "dl"]])

    def test_where_there_is_no_pinctrl_nothing_happens(self):
        with mock.patch.object(light.shutil, "which", return_value=None), \
                mock.patch.object(light.subprocess, "run") as run:
            self.assertEqual(light.LISTENING.switch(True), "")
            self.assertEqual(light.BUSY.switch(True), "")
        run.assert_not_called()

    def test_with_no_pin_nothing_happens(self):
        with mock.patch.dict(os.environ, {light.LISTENING.env: "none",
                                          light.BUSY.env: "none"}), \
                mock.patch.object(light.subprocess, "run") as run:
            self.assertEqual(light.LISTENING.switch(True), "")
            self.assertEqual(light.BUSY.switch(True), "")
        run.assert_not_called()

    def test_a_failure_is_said_once_and_the_light_is_then_left_alone(self):
        with mock.patch.object(light.subprocess, "run",
                               return_value=done(1, "  permission\n denied ")) as run:
            self.assertEqual(light.LISTENING.switch(True), "permission denied")
            self.assertEqual(light.LISTENING.switch(False), "")
        self.assertEqual(run.call_count, 1)

    def test_one_light_that_fails_does_not_stop_the_other(self):
        with mock.patch.object(light.subprocess, "run",
                               side_effect=[done(1, "no such pin"), done(), done()]) as run:
            self.assertEqual(light.BUSY.switch(True), "no such pin")
            self.assertEqual(light.BUSY.switch(False), "")
            self.assertEqual(light.LISTENING.switch(True), "")
            self.assertEqual(light.LISTENING.switch(False), "")
        self.assertEqual([call.args[0][2] for call in run.call_args_list], ["25", "24", "24"])

    def test_a_command_that_cannot_run_raises_nothing(self):
        for error in (OSError("no such file"), subprocess.TimeoutExpired("pinctrl", 5)):
            light.LISTENING.broken = ""
            with mock.patch.object(light.subprocess, "run", side_effect=error):
                self.assertTrue(light.LISTENING.switch(True))

    def test_a_failure_without_words_says_its_code(self):
        with mock.patch.object(light.subprocess, "run", return_value=done(2)):
            self.assertEqual(light.LISTENING.switch(True), "pinctrl ended with code 2")


if __name__ == "__main__":
    unittest.main()
