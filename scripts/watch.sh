#!/usr/bin/env bash
# The watch: the robot looks through its camera once a minute. When somebody
# has come into view it starts a conversation with them, and when nobody is
# there any more it says "I see nobody so I'll stop listening".
#
#   bash ~/robot/scripts/watch.sh on       from now on, and after every restart
#   bash ~/robot/scripts/watch.sh off      not any more
#   bash ~/robot/scripts/watch.sh status   which of the two, and the last look
#   bash ~/robot/scripts/watch.sh show     join the conversation it has started
#   bash ~/robot/scripts/watch.sh look     one look now (what the timer runs)
#
# Each look is a short paid run of the instruction "Watch", which "on" makes
# the first time. It looks whatever else is running; a sentence waits while
# the microphone or the speakers are in use.
set -euo pipefail

cd "$(dirname "$0")/.."
exec .venv/bin/python -m robot.watch "$@"
