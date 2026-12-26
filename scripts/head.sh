#!/usr/bin/env bash
# The head: the two servos that turn and tilt the webcam, on the PCA9685 board
# (I2C). This is how they are tried and tuned by hand. A servo is named (pan,
# tilt) or given as the number of its channel on the board, 0 to 15.
#
#   bash ~/robot/scripts/head.sh check           is the board there, and where
#                                                does each servo stand
#   bash ~/robot/scripts/head.sh pulse 0 1500    a raw pulse in microseconds to
#                                                channel 0 (1000 to 2000; --wide
#                                                for 500 to 2500)
#   bash ~/robot/scripts/head.sh to pan 30       to 30 degrees
#   bash ~/robot/scripts/head.sh by 1 -10        channel 1, ten degrees back
#                                                from where it stands
#   bash ~/robot/scripts/head.sh centre          every servo to 0 degrees
#   bash ~/robot/scripts/head.sh home            the head to where it waits when
#                                                nobody is in view: pan 0, tilt 25
#                                                up (ROBOT_HEAD_HOME=PAN,TILT in
#                                                ~/robot/.env: another place)
#   bash ~/robot/scripts/head.sh sweep pan       to one limit, the other, and
#                                                the centre, slowly
#   bash ~/robot/scripts/head.sh release         stop holding: the servos go limp
#   bash ~/robot/scripts/head.sh tune pan        find a servo's centre, limits
#                                                and scale by hand, and save them
#   bash ~/robot/scripts/head.sh off             every output off, the chip asleep
#
# Moves take --speed N, degrees a second (60 unless said). A servo that has not
# been tuned is given 1000 to 2000 microseconds only, and about ten
# microseconds are taken for a degree. Once pan or tilt has been tuned and
# saved, the robot's runs are offered the tools move_head and head_position.
set -euo pipefail

cd "$(dirname "$0")/.."
exec .venv/bin/python -m robot.head "$@"
