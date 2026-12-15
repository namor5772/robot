"""The listening light: a green LED that is on while the robot really listens.

It is wired to a GPIO pin of the Pi through a transistor (see "Hands-free" in
the notes): the pin high lights it, low puts it out. The pin is set with the
Pi's own `pinctrl`, as the microphone and the speaker are used through the
Pi's own programs, so nothing is imported for it. Where there is no
`pinctrl` (a PC), or the environment names no pin, nothing happens.

The hands-free ear (robot.handsfree) is the only thing that switches it, and
only an ear that has the microphone does.
"""

import os
import shutil
import subprocess

# GPIO24, which is the header's pin 18 (pinctrl counts by GPIO number).
PIN = "24"
# Names another GPIO number, or "none" for no light at all (the tests do that).
PIN_ENV = "ROBOT_LISTEN_LIGHT_PIN"
NO_PIN = ("none", "off", "no", "-")

_broken = ""  # why the light could not be switched; then it is not tried again


def pin() -> str:
    """The GPIO number of the light, or "" for none."""
    given = os.environ.get(PIN_ENV, "").strip().lower()
    if not given:
        return PIN
    if given in NO_PIN or not given.isdigit():
        return ""
    return str(int(given))


def switch(on: bool) -> str:
    """Light it or put it out. Returns why that could not be done, the first
    time only, else "". A light that cannot be switched never stops anything:
    after one failure it is left alone for the rest of the program."""
    global _broken
    number = pin()
    if not number or _broken or shutil.which("pinctrl") is None:
        return ""
    try:
        done = subprocess.run(["pinctrl", "set", number, "op", "dh" if on else "dl"],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              errors="replace", timeout=5)
    except (OSError, subprocess.TimeoutExpired) as error:
        _broken = " ".join(str(error).split())[:200] or "no reason given"
        return _broken
    if done.returncode != 0:
        said = " ".join((done.stderr or done.stdout).split())[:200]
        _broken = said or f"pinctrl ended with code {done.returncode}"
        return _broken
    return ""
