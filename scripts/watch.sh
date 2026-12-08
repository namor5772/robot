#!/usr/bin/env bash
# The watch: the robot looks through its camera once a minute and says a
# sentence when what it sees changes ("Hello unidentified person" when
# somebody is there, "I see nobody" when nobody is).
#
#   bash ~/robot/scripts/watch.sh on       from now on, and after every restart
#   bash ~/robot/scripts/watch.sh off      not any more
#   bash ~/robot/scripts/watch.sh status   which of the two, and the last look
#   bash ~/robot/scripts/watch.sh look     one look now (what the timer runs)
#
# Each look is a short paid run of the instruction "Watch", which "on" makes
# the first time. A look stands back while any other run is in progress, and
# while the watch is on the Pi does not start the interface by itself.
set -euo pipefail

cd "$(dirname "$0")/.."
exec .venv/bin/python -m robot.watch "$@"
