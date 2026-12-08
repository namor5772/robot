# The watch

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

Since 2026-12-08, at the owner's request: "an instruction (maybe auto
start) that is always on and all it does is take photos on a regular basis
and looks at what it sees". Their figures: a look every minute; "I see
nobody" when nobody is there and "Hello unidentified person" when somebody
is. The owner approved the plan below before it was built.

## What it is

- A timer on the Pi runs `python -m robot.watch look` once a minute. One
  look is three steps, and only the middle one is the model's:
  1. `robot/watch.py` takes the photo itself (`v4l2-ctl`, 1280 x 720 MJPG,
     the same command as the `take-photo` skill's at a smaller size) into
     ONE file, `/tmp/robot-watch/photo.jpg`, which the next look replaces.
     `/tmp` is memory on the Pi: a photo a minute wears nothing out and
     none is kept.
  2. It runs the instruction `Watch` as a headless chat (`python -m
     robot.main -l Watch --headless --no-activity --result-file ...
     --extra-file ...`; the extra text names the photo). The run looks at
     the photo with `view_image` and answers `PERSON` or `NOBODY`.
  3. When the answer differs from the last one, `watch.py` says the
     sentence that goes with it (`speaking.say`, the robot's voice) and
     writes the answer down (`watch_state.json` in the data folder).
- Why not one run that loops for ever: a run resends its whole history at
  every call and the photos stay in it, so each look would cost more than
  the one before; and a model that once ends its turn has stopped the
  watch, with nothing to start it again. A fresh run per look costs the
  same every time and a failed one does not touch the next.
- Why the model neither takes the photo nor speaks: each tool call is one
  more request. This way a look is two calls. And "only when it changes"
  is then a comparison in code, not something a model is trusted to keep
  to 1,440 times a day.
- Why `robot.main --headless` and not `ui.sh --headless` (which the plan
  had named): the look has to wait for the answer, stop a run that hangs
  and read its result. The headless chat does that as one child process;
  a headless interface is a detached tmux session on the owner's socket.

## The switch

- `bash ~/robot/scripts/watch.sh on | off | status | look` (`watch.sh` is
  755 in git and only calls `python -m robot.watch`).
- `on` makes the instruction `Watch` and the system prompt `Watch` where
  they are missing (`setup`), forgets what was seen last (so the first
  look speaks), sets the file `watch_on` in the data folder and enables
  and starts `robot-watch.timer`. The timer stays enabled across restarts:
  the watch is on until `off`.
- `deploy.sh` (`install_watch_timer`) only WRITES `robot-watch.service`
  (`Type=oneshot`, the owner as `User`, `TimeoutStartSec=150`) and
  `robot-watch.timer` (`OnCalendar=*:*:00`). It never enables, starts or
  stops them: a deploy must not begin paid runs or end a watch that is on.
- No two looks at once: systemd starts no second run of a oneshot service
  that is still going.
- `Watch`, as made: `claude-haiku-5-5`, thinking off, single task, no
  Meta, no memory, every tool blocked but `view_image`, every skill there
  is named as disabled (an entry that names none gets all the enabled
  ones, and their text would be sent with every look). Its system prompt
  replaces the built-in one. Both are the owner's once made: `on` never
  writes them again, and they can be changed in the editor and the System
  Prompts window. The two sentences are `watch.SENTENCES`, in code.

## What it stands back for

- A look does nothing while another run is in progress (a record in
  `runs/` whose program is alive, `watch.other_runs`): that run may be
  listening and would hear the sentence, and it uses the same camera. It
  checks again before speaking; a sentence held back that way is said at
  the first look that is free, since the state is only written once the
  sentence was spoken.
- While the watch is on, `autostart.sh boot` starts nothing ("the watch is
  on (watch.sh): the interface is not started"). The owner agreed to that
  with the plan: the hands-free run the Pi otherwise comes up with would
  stop every look, and would hear the watch. An interface started by hand
  works as ever, and the watch waits while its run lasts.
- A spoken "bye" still powers the Pi off. With the watch on, the next
  start brings the watch and no interface.

## What it leaves behind

- The cost log gets a line per look, 1,440 a day. They stay.
- Saved chats: the watch removes its own, all but those of the newest 60
  looks (`prune_chats`, by the exact name `Watch_DATE_TIME`). Without that
  it is 2,880 files a day in `saved_chats`.
- Each look prints one line, which the timer's service puts in the
  journal (`journalctl -u robot-watch`; in memory, gone at a restart), and
  `status` shows the last one.
- A look that failed (no photo, no network, no clear answer, speech that
  could not be made) ends with exit code 1 and changes nothing: the next
  minute tries again.

## What was measured, on the Pi 4 on 2026-12-08

- One look takes 8 to 11 seconds, about 4 of them the SDK loading.
- A 1280 x 720 photo is 1,323 tokens, a 640 x 360 one 426. The rest of a
  look: 894 tokens of system prompt and tool (read from the cache when
  the last look was under five minutes ago, as it always is), 70 tokens
  out.
- So a look is about 0.022 cents at 1280 x 720 (0.011 at 640 x 360), and
  a day of 1,440 looks about 31 cents (15). The owner was told both; 1280
  x 720 is the default, for a person at the far side of a room, and
  `ROBOT_WATCH_SIZE=640x360` in the service would halve it.
- xAI is paid only for a sentence that is spoken, a fraction of a cent.

## The first minutes, live

- After the deploy, `watch.sh on` at 11:26 made the instruction and the
  prompt in the owner's data folder and started the timer. The journal:
  11:27:10 `nobody: said 'I see nobody'`, 11:28:12 `person: said 'Hello
  unidentified person'` (somebody had come into view), 11:29:09 `person,
  as before` and no sound. Each look began on the minute and ended 9 to
  12 seconds later, 5.3 s of processor time. Cost-log lines: 0.0003 for
  the first (it wrote the prompt to the cache), 0.0002 after.
- No session saw or heard the room: that a sentence was audible is the
  owner's to say.

## Not known

- The model's answer on a person on a television or in a picture on the
  wall. The prompt says such a person does not count.
- A dark room: the prompt says NOBODY.
