#!/usr/bin/env bash
# Whose voice: the voices the robot knows, and learning one. A conversation
# that listens is then told whose voice each spoken message was taken for.
#
#   bash ~/robot/scripts/voiceprint.sh enrol NAME   learn somebody's voice: they
#                                                   read five sentences to the
#                                                   robot, half a minute in all
#   bash ~/robot/scripts/voiceprint.sh list         whose voices are kept
#   bash ~/robot/scripts/voiceprint.sh forget NAME  remove one
#   bash ~/robot/scripts/voiceprint.sh listen       say something, and see whose
#                                                   voice it is taken for, with
#                                                   the figures
#   bash ~/robot/scripts/voiceprint.sh status       whether the model is there
#   bash ~/robot/scripts/voiceprint.sh fetch        get the model's file (30 MB),
#                                                   once; "enrol" does it too
#
# What is kept is a list of numbers for each person, in the data folder's
# "voiceprints": never a recording, and nothing leaves the Pi. "enrol" and
# "listen" use the microphone, so no conversation may be listening meanwhile:
# say "stop" to it first (not "bye", which powers the Pi off).
set -euo pipefail

cd "$(dirname "$0")/.."
exec .venv/bin/python -m robot.voiceprint "$@"
