"""The robot's tests."""

import os

# A conversation ended by voice powers the Pi off (robot.power). No test may
# ever do that to the machine it runs on, the Pi least of all: here the
# command is replaced, for every test, by one that does nothing.
os.environ["ROBOT_POWEROFF_COMMAND"] = "true"

# Nor may a test switch the Pi's two lights (robot.light): no pin for either.
os.environ["ROBOT_LISTEN_LIGHT_PIN"] = "none"
os.environ["ROBOT_BUSY_LIGHT_PIN"] = "none"

# Nor may a test move the head (robot.head): no bus. The tests of the head put
# a stand-in where the bus is; nothing ever opens the Pi's real /dev/i2c-1, and
# no run under test is offered the head's tools because a real head is there.
os.environ["ROBOT_HEAD_BUS"] = "none"

# Nor does a test say that the head is at rest (robot.head): on the Pi that
# file is the real watch's too, whose looks would leave the head alone for it.
# A test that needs the file names one of its own.
os.environ["ROBOT_HEAD_REST_FILE"] = "none"

# Nor does a test tell whose voice something is (robot.voiceprint): on the Pi
# that would load the speaker model and read the voices its owner has had the
# robot learn. The tests of it put stand-ins where the model and the folder are.
os.environ["ROBOT_VOICEPRINTS"] = "none"

# Nor does a test take part in the turns of the webcam's camera and microphone
# (robot.turns): on the Pi a real watch asks for the camera several times a
# minute, and an ear under test must not close its stand-in microphone for it.
os.environ["ROBOT_CAMERA_TURN_FILE"] = "none"
