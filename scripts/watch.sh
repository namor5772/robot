#!/usr/bin/env bash
# The watch: the robot looks through its camera every twenty seconds with YOLOE
# (once a minute with the API). When somebody has come into view it starts a
# conversation with them (the instruction JustChat, listening). When nobody
# has been seen for a minute (three with the API) it ends that conversation
# and says "I see nobody so I'll stop listening"; somebody who ended the
# conversation themselves hears nothing when they leave. In the conversation
# a spoken "bye", "shut down" or "power off" powers the Pi off.
#
#   bash ~/robot/scripts/watch.sh on       from now on, and after every restart
#   bash ~/robot/scripts/watch.sh off      not any more
#   bash ~/robot/scripts/watch.sh status   which of the two, and the last look
#   bash ~/robot/scripts/watch.sh show     join the conversation it has started
#                                          (Ctrl-B then D leaves it running)
#   bash ~/robot/scripts/watch.sh look     one look now (the timer runs "tick"
#                                          every twenty seconds: a look when due)
#
# Each look is a short paid run of the instruction "Watch", which "on" makes
# the first time; with ROBOT_WATCH_DETECTOR=yoloe in ~/robot/.env it is YOLOE
# on the Pi itself instead, at no cost (its model: scripts/yoloe_export.py,
# on a PC). It looks whatever else is running, but starts no
# conversation and says no sentence while the microphone or the speakers are
# in use. ROBOT_WATCH_CHAT in ~/robot/.env names another instruction for the
# conversation; set but empty, there is none, and the watch says "Let us have
# a chat" when somebody comes into view. Only one such conversation runs at a
# time, whoever started it: the watch starts none beside one that is running,
# nor beside any other conversation that listens.
#
# With YOLOE and a head whose servos are tuned, each look also turns the head:
# to the face of the person it sees (ROBOT_WATCH_AIM=middle: to the middle of
# them), and back to its home when nobody has been seen for a minute: straight
# ahead and 25 degrees up (ROBOT_HEAD_HOME=PAN,TILT: another place). After a
# start of the Pi the first look that sees nobody takes it there at once.
# While somebody is in view there are three looks in each twenty seconds
# (ROBOT_WATCH_QUICK=1: one, as when nobody is there).
# ROBOT_WATCH_FOLLOW=no in ~/robot/.env leaves the head alone.
set -euo pipefail

cd "$(dirname "$0")/.."
exec .venv/bin/python -m robot.watch "$@"
