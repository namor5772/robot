"""The robot's two lights: LEDs that show what a conversation that listens is
doing. The listening light (green) is on while the robot really listens. The
busy light (red) is on while it works: on what it was told, on its reply, on
saying it.

Each is wired to a GPIO pin of the Pi through a transistor (see "Hands-free"
in the notes): the pin high lights it, low puts it out. The pin is set with
the Pi's own `pinctrl`, as the microphone and the speaker are used through
the Pi's own programs, so nothing is imported for it. Where there is no
`pinctrl` (a PC), or the environment names no pin, nothing happens.

The hands-free ear (robot.handsfree) is the only thing that switches the
listening light, and only an ear that has the microphone does. The busy light
is switched by the one conversation that listens: by the program that starts
it, from the moment the run has its place (main.lit_from_the_start), by the
run itself from there (robot.agent), and by its ear for the moment in which
what was said is turned into words.
"""

import os
import shutil
import subprocess

NO_PIN = ("none", "off", "no", "-")
# What a run is told, once, of a busy light that could not be switched.
BUSY_FAILED = "The busy light cannot be switched ({problem}). The run goes on without it."


class Light:
    """One LED. It is on the GPIO pin `gpio` unless the environment variable
    `env` names another GPIO number, or "none" for no light at all (the tests
    do that). pinctrl counts by GPIO number, not by the header's pins."""

    def __init__(self, gpio: str, env: str):
        self.gpio = gpio
        self.env = env
        self.broken = ""  # why it could not be switched; then it is not tried again

    def pin(self) -> str:
        """The GPIO number of the light, or "" for none."""
        given = os.environ.get(self.env, "").strip().lower()
        if not given:
            return self.gpio
        if given in NO_PIN or not given.isdigit():
            return ""
        return str(int(given))

    def switch(self, on: bool) -> str:
        """Light it or put it out. Returns why that could not be done, the first
        time only, else "". A light that cannot be switched never stops anything:
        after one failure it is left alone for the rest of the program."""
        number = self.pin()
        if not number or self.broken or shutil.which("pinctrl") is None:
            return ""
        try:
            done = subprocess.run(["pinctrl", "set", number, "op", "dh" if on else "dl"],
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  errors="replace", timeout=5)
        except (OSError, subprocess.TimeoutExpired) as error:
            self.broken = " ".join(str(error).split())[:200] or "no reason given"
            return self.broken
        if done.returncode != 0:
            said = " ".join((done.stderr or done.stdout).split())[:200]
            self.broken = said or f"pinctrl ended with code {done.returncode}"
            return self.broken
        return ""


# GPIO24 is the header's pin 18, and GPIO25 its pin 22.
LISTENING = Light("24", "ROBOT_LISTEN_LIGHT_PIN")
BUSY = Light("25", "ROBOT_BUSY_LIGHT_PIN")
