"""The robot's tests."""

import os

# A conversation ended by voice powers the Pi off (robot.power). No test may
# ever do that to the machine it runs on, the Pi least of all: here the
# command is replaced, for every test, by one that does nothing.
os.environ["ROBOT_POWEROFF_COMMAND"] = "true"

# Nor may a test switch the Pi's listening light (robot.light): no pin.
os.environ["ROBOT_LISTEN_LIGHT_PIN"] = "none"

# Nor does a test take part in the turns of the webcam's camera and microphone
# (robot.turns): on the Pi a real watch asks for the camera several times a
# minute, and an ear under test must not close its stand-in microphone for it.
os.environ["ROBOT_CAMERA_TURN_FILE"] = "none"
