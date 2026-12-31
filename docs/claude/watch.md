# The watch

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

Since 2026-12-08, at the owner's request: "an instruction (maybe auto
start) that is always on and all it does is take photos on a regular basis
and looks at what it sees". Their figures: a look every minute; "I see
nobody" when nobody is there and "Hello unidentified person" when somebody
is. The owner approved the plan below before it was built.

## What it is

- Since 2026-12-25 the looks do one thing more, where the robot has a
  head and YOLOE looks: they turn the head to the face of whoever they
  see, three looks in each twenty seconds while somebody is there, and
  back to its home after a minute of nobody: straight ahead and 25
  degrees up since 2026-12-27, the owner's word (level until then). All
  of it is in "The head follows", further down; the rest of these notes
  is as it was.
- The sentence for somebody in view is "Let us have a chat" since the
  evening of 2026-12-08, at the owner's word; until then it was "Hello
  unidentified person", which is what the records of that day further
  down quote. Both are `watch.SENTENCES`.
- Since 2026-12-09 the watch does NOT say its sentence to somebody for
  whom it starts a conversation, at the owner's word ("this is
  unnecessary since the JustChat chat when started does the same
  thing"). On a change to person the look writes the state down and
  starts the conversation, with no speech of its own; its line reads
  `person: started the chat 'JustChat'` (or `person: no chat: ...`,
  `person: the chat is still running`, and since 2026-12-27 `person: no
  chat: 'JustChat' is already running, started by somebody else` and
  `person: no chat: 'Zero state chat' is listening (process 1234)`). While another run has the
  microphone or the speakers it still holds back: `person, no chat yet:
  the microphone in use`, and the first look that finds them free
  starts it. "Let us have a chat" is said only when there is no
  conversation to start (`ROBOT_WATCH_CHAT` set but empty). Tried on
  the Pi after the deploy with one real look (`python -m robot.watch
  look`) on a data folder, a tmux and a Haiku chat of the check's own,
  the owner in view: `person: started the chat 'ZZ Chat'`, no `aplay`
  ran in those seconds, the chat had the microphone, and `end_chat()`
  closed it. What these
  notes say elsewhere of a greeting that comes before the conversation
  is how it was until then.
- Since later on 2026-12-09 the sentence for nobody is said only where
  there is listening to stop, at the owner's word: told that it is also
  said when they had ended the conversation themselves and then left,
  they answered that it is "obviously superfluous since YOU stopped the
  conversation. Do that omission ONLY in that case!" The rule in
  `look`, for a change to nobody with a conversation configured:
  - a conversation of the watch's is running (seen gone while the robot
    was busy with a reply, the sound free): said, as before, until
    2026-12-21. Since then it is NOT said there, at the owner's word
    ("Do that fix"): the conversation goes on and listens again, with
    the listening light on, for up to a minute after a sentence that
    says it will stop. The line reads `nobody, not said yet: the chat
    still runs`, and the state is not written, so the look that ends
    the conversation says the sentence (the next point). Somebody who
    is back before that, or ends the conversation themselves, hears
    nothing of it. Found by reading: the owner had asked about a light
    that stayed on after the sentence, which turned out not to have
    happened ("I think i was mistaken"), and was told of this case;
  - the watch itself has ended one for nobody and not yet said so (the
    note `chat_ended.txt` beside the photo, written when `end_chat`
    worked, removed when the sentence is said or a person is seen
    again): said, as before, at the first look with the sound free;
  - neither: nothing is said. The state is written at once and the
    line reads `nobody: nothing said, no conversation was running`. It
    does not wait for the sound to be free: there is nothing to say.
  - since 2026-12-10, also nothing when a conversation still runs but the
    person has ended it (an end word, or the empty reply) and it only
    says goodbye or is being remembered: `nobody: nothing said, the
    conversation was ending` (see "Every ten seconds").
  Seen live after the deploy, twice, for the case where it is still
  said: `08:37:11 nobody: said 'I see nobody so I'll stop listening';
  ended the chat: nobody for 3 min`, and the same at 08:44:11. Ended
  and said in ONE look: the conversation lets go of the microphone
  within the second of its signal, so the look that ends it finds the
  sound free. (The notes above, of 2026-12-08, have the sentence come
  a look later; the unit tests' stand-in keeps the microphone "in use"
  for that look, which is why they show it so.) The silent case had
  not come up by then: the owner was told so. Nor by 09:05, after
  the owner's own test (08:59: started with no sentence of the
  watch's, three calls for two spoken messages, ended with "Stop"):
  they were still in view. It came at 09:10:10, the owner having left
  with no conversation running: `nobody: nothing said, no conversation
  was running`, and the owner heard nothing ("I think a silent leave
  just happened").
  That last case is also the first look after `watch.sh on` or a
  restart that sees nobody, and a look that misses somebody who has no
  conversation. With no conversation configured (`ROBOT_WATCH_CHAT`
  empty) both sentences are said as they always were.
- The sentence for nobody is "I see nobody so I'll stop listening" since
  2026-12-09, at the owner's word; until then it was "I see nobody",
  which is what these notes quote elsewhere. When it is said is the
  rule above: only where there is listening to stop. Not after a
  conversation the person ended themselves, and not at the first look
  after `watch.sh on` or a restart that sees nobody (the note
  `chat_ended.txt` is in `/tmp`, which a restart empties). Until later
  on 2026-12-09 it was said at every change to nobody. The
  program removes only the SAME sentence's older sound files, so the
  old sentence's file stayed in `watch_speech/`, unused; a session
  removed it that day at the owner's word.

- A timer on the Pi runs `python -m robot.watch look` once a minute (since
  2026-12-10 `tick` every ten seconds, see "Every ten seconds", and since
  2026-12-11 every twenty, see "Every twenty seconds"). One
  look is three steps, and only the middle one is the model's:
  1. `robot/watch.py` takes the photo itself (`v4l2-ctl`, MJPG, the same
     command as the `take-photo` skill's at a smaller size: 1280 x 720 at
     first, 640 x 360 since 2026-12-09) into ONE file,
     `/tmp/robot-watch/photo.jpg`, which the next look replaces. `/tmp` is
     memory on the Pi: a photo a minute, or every twenty seconds since
     2026-12-11, wears nothing out and none is kept.
  2. It runs the instruction `Watch` as a headless chat (`python -m
     robot.main -l Watch --headless --no-activity --result-file ...
     --extra-file ...`; the extra text names the photo). The run looks at
     the photo with `view_image` and answers `PERSON` or `NOBODY`.
  3. When the answer differs from the last one, `watch.py` says the
     sentence that goes with it (`speaking.say`, the robot's voice) and
     writes the answer down (`watch_state.json` in the data folder).
  Since 2026-12-10 step 2 can be YOLOE on the Pi itself instead, with no
  model and no API (`ROBOT_WATCH_DETECTOR=yoloe`, see "Looking with
  YOLOE" below). Steps 1 and 3 are the same code for both.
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
  `robot-watch.timer` (`OnCalendar=*:*:00`; since 2026-12-10
  `*:*:00,10,20,30,40,50`, see "Every ten seconds", and since 2026-12-11
  `*:*:00,20,40`, see "Every twenty seconds"). It never enables, starts or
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
  The `Watch` instruction on the Pi was made before `edit_image` and
  `web_fetch` joined the blocked list. `web_fetch` was blocked in it at
  the owner's word on 2026-12-12; `edit_image` is still not (see "Web
  fetch" in `agent.md`).

## Looking with YOLOE

Since 2026-12-10, at the owner's request: "Using results from the yoloe
repo, I would like you to implement the watch run using yoloe for person
detection replacing the current Anthropic API use for person detection.
The API version just returns two results PERSON or NOBODY, so the yoloe
version should "slot-right in" with the outputs. Could you implement a
flag which would enable the choice of the watch version system wide."

- The flag: `ROBOT_WATCH_DETECTOR` in `~/robot/.env`, which every look
  reads, and `watch.sh status` too. `yoloe` has the looks use YOLOE on
  the Pi itself; `api`, or no such line, the instruction `Watch` as
  before. Only the middle step of a look changes: `watch.look` gets the
  detector's function from `watch.asker` (`ask_the_model` or
  `ask_yoloe`, which take the same arguments), and the photo before it
  and everything after the answer are the same code. A value that is
  neither word fails every look with a line that says so, and so does a
  YOLOE that cannot look (`yoloe.problem`: a package or the model
  missing). Both before the photo is taken, and never by turning to the
  paid detector in its place.
- YOLOE's answer is a line, as the model's is: `PERSON (YOLOE 0.87)` or
  `NOBODY (YOLOE 0.02)`. The word is for `watch.verdict`; the best score
  of a person goes at the end of the look's line (`_aside`): `nobody, as
  before (YOLOE 0.01)`. The model's one-word answer adds nothing there.
- What runs: `python -m robot.yoloe PHOTO`, in a process of its own
  (`watch.ask_yoloe`, stopped after 60 s, as the model's run is after
  75), niced to 10, on two cores. `robot/yoloe.py` letterboxes the photo
  into 384 x 640 as Ultralytics' `LetterBox` does (a 640 x 360 photo is
  only padded, 12 grey rows above and below), runs the ONNX file with
  onnxruntime, and takes the best score among the rows of its answer.
  The model's input is fixed at 384 x 640 (read from the file), so a
  larger photo (`ROBOT_WATCH_SIZE=1280x720`) is scaled down to 640 x 360
  first: it gains YOLOE nothing, costs the scaling, and a scaled picture
  scored some people far lower in the calibration's first pass (below).
  With YOLOE the default size is the one to keep.
  numpy, Pillow and onnxruntime (`requirements-yoloe.txt`, binary wheels,
  which exist for the Pi's Python 3.13 on aarch64) are imported there
  alone, and only when a photo is looked at. `deploy.sh` installs them
  (165 MB in a venv); the deploy that brings that step does not run it,
  so deploy twice.
- The model: `~/robot-data/yoloe/person.onnx` (`ROBOT_WATCH_YOLOE_MODEL`
  names another file). Made on a PC by `scripts/yoloe_export.py`, with
  the Python of the yoloe project next to the checkout (Ultralytics
  8.4.231, PyTorch 2.15; that venv was given `onnx`, `onnxslim` and
  `onnxruntime` for it, which Ultralytics installs by itself at a first
  export anyway), from the weights in that project's `models/`:
  - YOLOE-26 of size s, given the one prompt "person": prompts compete,
    as the yoloe project found, and "person" alone finds everybody.
  - Exported with `nms=False`: YOLO26's head without NMS gives at most
    one row per object, best first: x1, y1, x2, y2, score, class and 32
    numbers for the mask. Without it (`nms` left at its default) the
    export gives the raw head, which needs NMS afterwards.
  - Then cut down to `output0` (`onnx.utils.extract_model`, with the
    export's notes put back): onnxruntime works out every output of a
    file whichever one it is asked for, and without the masks' branch
    the same boxes came out, to the bit, in about two thirds of the time
    (on the laptop: s 70 to 45 ms, m 221 to 133, l 257 to 171).
  - 39 MB. The text encoder (MobileCLIP, 254 MB) and PyTorch stay on the
    PC: the prompt is built into the file.
- Where it comes from: the yoloe project (the folder `yoloe` next to this
  one on the laptop, a Tkinter app that runs YOLOE-26 through Ultralytics
  and PyTorch). Taken from it: its findings (the one prompt; the models
  and their times) and its venv, which makes the file. Not its code: the
  letterbox and the reading of the answer are written afresh here.
- Checked against Ultralytics on the laptop: for a lossless 640 x 360
  picture `robot/yoloe.py` gave Ultralytics' own scores and boxes, to the
  pixel, at all four sizes. A picture that has to be scaled differs a
  little (Pillow's bilinear smooths; OpenCV's does not).
- The webcam's MJPG frames have no Huffman tables (see "Pictures").
  Pillow on the Pi reads them as they are.
- The times on the Pi 4, one process per photo as a look runs it, on the
  watch's photo of that minute (nobody in it, every size said NOBODY at
  0.00 to 0.02):

  | Size | File | Model read | The photo | Whole, 4 cores | Processor | Whole, 2 cores | Processor |
  |---|---|---|---|---|---|---|---|
  | n | 10 MB | 0.17 s | 0.29 s | 1.0 s | 2.0 s | 1.1 s | 1.6 s |
  | s | 39 MB | 0.28 s | 0.72 s | 1.5 s | 3.7 s | 1.9 s | 3.0 s |
  | m | 85 MB | 0.44 s | 1.91 s | 2.9 s | 8.4 s | 3.9 s | 6.7 s |
  | l | 103 MB | 0.56 s | 2.34 s | 3.5 s | 10.2 s | 5.0 s | 8.6 s |

  "The photo" is with four cores (with two: s 1.07 s, m 2.93, l 3.84).
  A look of the API took 9.5 s, 5.4 s of processor time.
- The size and the score a person counts from were chosen against the
  API's own verdicts. The 83 photos in `~/robot-photos` (taken by the
  `take-photo` skill since 2026-11-20, 1920 x 1080) were scaled to 640 x
  360 and saved as JPEG, as the camera gives a look its photo. Each was
  judged by the instruction `Watch` as a look runs it (a paid check, about
  1 cent; 5 runs failed, see the heat below) and scored by each size of
  YOLOE, 49 of them before that check was stopped. Of the 44 with both:
  30 PERSON and 14 NOBODY by the API.

  | Size | Lowest score of a person the API saw | Highest score where it saw nobody |
  |---|---|---|
  | n | about 0.2 | 0.07 |
  | s | 0.41 | 0.35 (the next 0.03) |
  | m | 0.51 | 0.28 (the next 0.06) |
  | l | 0.12 | 0.71 |

  - A first pass over the same photos, scaled down in memory and not
    saved as JPEG, gave some people far lower scores (one photo 0.45
    against 0.92, though the two inputs differed by 1.7 of 255 on
    average): for some scenes YOLOE's score is that sensitive. There the
    people the API saw scored 0.21 or more (s and m), and empty rooms
    0.07 or less in both passes.
  - So: size s, and a person counts from 0.20 (`yoloe.DEFAULT_CONFIDENCE`;
    `ROBOT_WATCH_YOLOE_CONFIDENCE` in `.env` sets another). At 0.20, s and
    m agreed with the API on every photo but one, in both passes, and m
    takes twice the processor time. l, the yoloe app's choice, did worst
    on this camera: it missed a person the API saw (0.12), and scored the
    one disagreement 0.71. n missed people.
  - The one disagreement: a photo taken at 23:07 on 2026-11-24, NOBODY
    to the API and 0.35 to s (0.28 m, 0.71 l). Not looked at, being of
    the owner's room: whether it shows a person on a screen or in a
    picture, whom the API's prompt says not to count, or a person the
    API missed, is not known.
- What YOLOE cannot do that the model was told to: leave out a person in
  a picture on a wall or on a screen. It finds what it was asked for, a
  "person"; whether a hand alone at the edge of the picture scores high
  enough was not seen.
- The heat. The check's first minutes ran four cores flat out: 83
  degrees, and in those minutes three of the owner's looks and five of
  the check's API runs failed (corrupted code, a segmentation fault).
  Then, on two cores with pauses above 76 degrees, one more look failed,
  at about 75. All four were the day's only failed looks (see "Target
  device"). A look with YOLOE is no such load: about 3 s of processor
  time a minute, on two cores, against the 5.4 s of one core that the
  API's look took.
- What it saves: the API's looks, about 15 cents a day (see "What the
  first two days cost"), and their traffic, some 80 MB up and 20 MB down
  a day: the photo no longer leaves the Pi. A look with YOLOE leaves no
  line in the cost log and no saved chat; `prune_chats` still runs, and
  the newest 60 of the API's looks' chats stay.
- Live on the Pi since 14:28:33 on 2026-12-10, when the line
  `ROBOT_WATCH_DETECTOR=yoloe` went into its `.env` (there was none; the
  file kept its mode 600). The deploy before it installed the packages
  (the second deploy, as said above), and the export script put the
  model there in one run from the laptop. The first three looks:
  `14:29:05 nobody, as before (YOLOE 0.01)`, the same at 14:30:05
  (0.01) and 14:31:05 (0.02). Each ended 5 s after the minute (the
  API's 8 to 9 s) and took 3.6 s of processor time in all, the photo
  included (systemd's `Consumed`; the API's 5.4 s), at 51 degrees.
  The installed program gave PERSON to three of the calibration's photos
  that the API had called PERSON (0.92, 0.54, 0.63) and NOBODY (0.00) to
  two it had called NOBODY. The owner was told, and that
  `ROBOT_WATCH_DETECTOR=api` (or removing the line) brings the API's
  looks back at the next minute. The first change to a person live:
  `14:42:05 nobody, as before (YOLOE 0.00)`, then `14:43:05 person:
  started the chat 'JustChat' (YOLOE 0.83)`, the owner having come into
  view (they asked a minute later whether the watch ran on YOLOE). No
  look had failed since the switch.

## Every ten seconds

Since the afternoon of 2026-12-10, at the owner's choice. They asked for
the conversation to end after one minute in place of three, "since the
photo gap is now 10sec not 1min!". It was not: the timer still ticked once
a minute, and YOLOE had only made a look quicker. Told so, and offered
looks every ten seconds with the end at one minute, the end at one minute
with a look a minute (two misses in a row), or no change, they chose the
first.

- The owner had the robot start on it themselves: at 15:52:14 their
  `JustChat` conversation, which has the shell (with no guardrails, by
  their choice), edited `scripts/deploy.sh` in the Pi's checkout (the
  timer's `Description` and `OnCalendar=*:*:00,10,20,30,40,50`) and wrote
  the timer unit from it ("JustChat changed it, I asked it to"). The looks
  went to every ten seconds at once. Nothing else changed: the end was
  still three minutes, and the API's looks would have gone to six a
  minute. The edit was in no commit, and a deploy whose pull changes
  `deploy.sh` refuses while the checkout has such an edit. The session
  committed the same timer, word for word, so that the unit on the Pi
  needed no change, and put the file back (`git checkout`) before the
  deploy, the commit in its place.
- The timer ticks every ten seconds and runs `python -m robot.watch
  tick`. `watch.due` says whether a tick is a look: every tick with YOLOE;
  with the API only the first of each minute, since each of its looks is
  a paid call, so going back to the API costs what it did. A tick that is
  no look prints nothing and leaves `last.txt` alone. A wrong
  `ROBOT_WATCH_DETECTOR` fails once a minute, not at every tick. `watch.sh
  look`, by hand, looks at once whatever the second. A look that takes
  longer than ten seconds makes systemd skip the next tick (a oneshot
  service that is still running is not started again).
- The end: `END_CHAT_AFTER` is 60 s with YOLOE and 180 with the API (the
  owner's three minutes stand where the looks are a minute apart). The
  count starts at the first look that misses the person, and the
  conversation ends at the look a minute later, the seventh in a row
  without them: 60 to 70 s after they left. The moment of a look wanders
  by a second or two (the timer's `AccuracySec=1s`, the look's own time),
  so one that falls up to 3 s short counts (`END_SLACK`); without that, a
  look at 59.6 s would have left the end to the next one. The look's line
  says `nobody for 1 min` (the minutes rounded, at least one).
- An arrival is seen within ten seconds: a look ends about 4 s after its
  tick.
- Seen at 17:17 that day: the owner said "Stop" (the transcript's last
  heard line) and left, and the first look without them, within ten
  seconds, found the conversation still finishing (its goodbye, its
  remembering), counted it as running, and said "I see nobody so I'll stop
  listening": the sentence the owner had asked to be left out after a
  conversation they ended themselves (see "What it is"). With a look a
  minute the conversation had mostly finished by the first look that
  missed them. Told so, the owner said "make it stay quiet then".
- Since then a run says in its in-progress record (`runs/agent_run_<pid>.json`,
  the process of the conversation's interface) that the person has ended
  it: `ending`, written the moment an end word or the empty reply comes,
  before the goodbye call, and kept by every later write
  (`Agent._ended_by_person`). A reply of None (STOP, the watch's own
  signal, nobody there) does not count. (Since 2027-01-01 the watch's
  own word does: told that nobody is there, a conversation writes
  `ending` too, and is from then on one that is only finishing. See
  "The conversation with whoever comes into view", "What the watch
  ends is remembered then and there".) `watch.chat_ending` is true when
  every conversation of the watch's that runs says so; a record that
  cannot be read, or does not, is one that still listens. A look that
  sees nobody then writes the state and says nothing: `nobody: nothing
  said, the conversation was ending`. Until 2027-01-01 one that was
  still finishing a minute later was ended as any other; since then it
  is left to finish, for five minutes at most (see "The conversation
  with whoever comes into view", the point "One that is being
  remembered is left to finish"). Ended then, it owes no sentence (no
  `chat_ended.txt`). That the record is named after the process the
  watch finds was seen on the Pi (a conversation's `robot.tui` 11996,
  its `agent_run_11996.json`); the whole of it was not seen live, since
  it needs the owner to say "stop" and leave.
- Seen on the Pi from 15:52 to 16:06 that day, with a conversation of the
  watch's listening from 15:50: 82 looks and none failed (three were
  `nobody, not said yet: the microphone in use`, the owner out of view for
  half a minute); 56.4 degrees; the camera in use 2 to 3 s of every 10
  (`fuser /dev/video0` once a second: a `v4l2-ctl` each time); the
  conversation heard 8 messages, and its microphone, the webcam's on the
  same USB device, had no trouble. A look takes 3.6 s of processor time:
  the looks keep about a third of one core busy on average. Then the owner
  restarted the Pi (16:10): the timer came back on the ten seconds, and
  the first look, finding the owner in view (0.91), started a
  conversation, as a restart does (see "The conversation with whoever
  comes into view").
- A recording that starts while a photo is being taken: the
  conversation's ear starts `arecord` at every wait for the person, and a
  photo now takes 2 to 3 s of every 10. On the 3 A+ such a start once
  failed ("Unable to install hw params", see "Behind the rules" in
  `docs/claude/testing.md`). Until later that day a failed recorder left
  a headless conversation deaf for the rest of the wait, which nobody
  ends by typing. Since then, at the
  owner's word, the ear starts it again after 3 s, up to five times in a
  row (see "A recorder that ends by itself" in `docs/claude/handsfree.md`).
  Tried on the Pi 4 the same day: five recorders started in the middle of
  the watch's photo all worked (nine in nine with the earlier tries).
- The journal: six lines of the watch a minute in place of one, and
  systemd's own about each start. It is held in memory (`/run`, 760 MB,
  journald's defaults; 11.6 MB in use that afternoon), so its older lines
  go sooner than they did.

## Every twenty seconds

Since 2026-12-11, at the owner's word: "change the watch gap from 10s to
20s with all appropriate adjustments". No reason was given. What "Every
ten seconds" says still holds, with these figures in place of its own:

- The timer: `OnCalendar=*:*:00,20,40`, and its `Description` says twenty
  seconds. `watch.TICK` is 20. `due` is as it was: every tick with YOLOE;
  with the API the tick in a minute's first 20 seconds, which is still one
  a minute (a wrong `ROBOT_WATCH_DETECTOR` fails once a minute as before).
  A look that takes longer than twenty seconds makes systemd skip the
  next tick.
- The end was NOT changed: `END_CHAT_AFTER` is still 60 s with YOLOE, the
  owner's minute of 2026-12-10, and 60 is three ticks. The count starts
  at the first look that misses the person and the conversation ends at
  the look a minute later, the fourth in a row without them (it was the
  seventh): 60 to 80 s after they left, where it was 60 to 70.
  `END_SLACK` is as it was.
- An arrival is seen within twenty seconds, and the look ends about 4 s
  after its tick. Somebody who has said "stop" and stays away is missed
  by a look within twenty seconds, which is when a new arrival can count.
- Three looks a minute in place of six: half the processor time (a look
  takes 3.6 s of it, so about a sixth of one core on average), half the
  journal's lines, the camera in use 2 to 3 s of every 20, and half the
  chances that a recorder starts in the middle of a photo, or that a look
  finds a conversation the person has ended still finishing.
- A check that uses the camera or the speakers keeps clear of the first
  5 s of each twenty (`CLAUDE.md`).
- The deploy wrote the timer unit anew and reloaded systemd; a timer that
  runs takes the new times from the reload (see the day's point in
  `docs/claude/state.md` for what was seen on the Pi).

## Heard is there, and the photos of the misses

Since 2026-12-16, at the owner's word ("do both, count speech as presence
and keep the photos"), after they asked why a conversation had ended with
"I see nobody so I'll stop listening" while they were looking at the
camera.

- What the journal showed of it (the conversation `JustChat_2026-12-16_114330`,
  on Haiku): started at 11:43:24 (YOLOE 0.65), then person at 0.35, 0.87,
  0.71 and 0.50, then four looks in a row at 0.00 to 0.01 from 11:45:04,
  and the end at 11:46:06, "nobody for 1 min". Its transcript has the
  owner talking all that time (the volume set to 40, 45 and 40, "count
  again", "and again", "thank you"). So no score near the 0.20 at which a
  person counts: YOLOE found nothing like a person in those four photos,
  and the threshold would not have helped. Why was not found: the watch
  kept only its newest photo. The guesses given to the owner: out of the
  frame (leaning to the speaker while trying the volume, or so near that
  only part of a face showed), or a dark, backlit or blurred photo. Every
  look had its photo with no error.
- Presence by ear: each spoken message a conversation hears (a reply that
  `Console.last_reply_heard` marks, not one typed, and not an end word,
  which ends it anyway) is written into its in-progress record at once,
  `heard` ("%Y-%m-%d %H:%M:%S", local time; `Agent._heard_now`, beside
  `ending`). `watch.chat_heard` reads the newest of the watch's running
  conversations. A look that sees nobody, with a conversation running that
  is not ending and has heard the person within `END_CHAT_AFTER` (less
  `END_SLACK`), does nothing else: no end, no sentence, the state left as
  it was, and the line `nobody, but heard 12 s ago: the chat goes on
  (YOLOE 0.01)`. The count of looks without the person (`nobody_since.txt`)
  goes on meanwhile, so the end comes at the first look that is a minute
  past both the first miss and the last message heard.
- The time is when the transcript came back, a few seconds after the
  person stopped speaking, and only messages count: sound the segmenter
  threw away as no speech does not. A television or radio that the ear
  turns into words would keep a conversation going (hands-free hears
  whoever speaks, as ever); seen or heard, a minute of neither ends it.
- The photos: a look that sees nobody while a conversation of the
  watch's runs copies its photo into `missed/` beside the photo
  (`/tmp/robot-watch/missed/`, the folder mode 700), named by the time and
  YOLOE's score (`2026-12-16_114504_YOLOE-0.01.jpg`), the newest 30 kept
  (`KEEP_MISSES`, ten minutes of misses). Those heard as there are kept
  too: they are the misses. Photos are personal (`CLAUDE.md`): they stay
  on the Pi, in memory, gone at a restart. A session looks at one only
  when the owner asks it to.
- What the first kept photos showed (the owner asked for them, the same
  day): the camera tipped up at the ceiling, from 12:21:04 (YOLOE 0.04,
  the look before at 0.65) until the owner put it right at about 12:31;
  the next look, 12:31:44, saw them at 0.72 and started a conversation.
  The same kind of drop, from 0.50 to 0.01 with the owner talking, had
  ended the morning's conversation. A camera that tips, or is knocked, is
  the first thing to look for when the scores fall from about 0.5 to
  under 0.1 with somebody sitting still.

## The camera's turn

Since 2026-12-17, at the owner's word ("ok do 1 now"), for the Pi 3 A+
the owner was trying that day.

In short, as it stood that evening: the turns were built in the morning
and made it better. The cure came in the afternoon and is a setting of the
Pi, `dwc_otg.fiq_fsm_mask=0x3` on its boot line (the last point but one
below). With it the webcam does both at once, and the watch takes no turns:
the code for them stays, for a `dwc_otg` board without that setting.

- What it cures. The microphone is the webcam's own. On the 3 A+ (and the
  Zero 2 W: the USB controller `dwc_otg`) a photo taken while the
  microphone records can end the recording: `usb_set_interface failed
  (-71)` in the kernel's log in the seconds of a look, then a reset of
  the webcam, and the ear's warning "the microphone stopped ... and was
  opened again". After enough of them the webcam left the bus ("USB
  disconnect", twice that morning) until it was plugged in again or the
  Pi restarted, and the ear gave up ("tried 5 times"). The Pi 4's
  controller (`xhci_hcd`) does both at once and never showed it.
- A lighter photo is no cure. Measured that morning, a 10 s recording as
  the ear makes it with one MJPG photo 2 s in: 640x360 at 30 frames a
  second broke 3 of 4 recordings, the same at 5 a second 1 of 4, 320x240
  at 30 none of 3, 160x120 at 5 a second 2 of 3.
- How the turns go. `robot/turns.py` (new, standard library only) is one
  small file between the two programs, `robot-camera-wanted` in the temp
  folder (`ROBOT_CAMERA_TURN_FILE` names another, or `none`).
  - The look: `watch.camera_turn` writes the file (`turns.ask`), waits
    `TURN_SETTLE` (0.3 s, for an ear that was just opening its
    microphone), then waits up to `TURN_WAIT` (4 s) until no `arecord`
    runs (`watch.recording`, from `/proc`). Then the photo, and
    `turns.done` removes the file whatever came of it. A recorder that
    went on means no photo: the look's line is "no look: the microphone
    was in use and was not given up for the photo", it counts as a look
    that worked, and the state and the count of looks without anybody
    stay as they were.
  - The ear (`handsfree.Ear`) looks for the file between two tenths of a
    second. When it is there and nobody is speaking (`segmenter.hearing`
    is false) it ends its recorder, is in the new state `camera` (the
    light out; the bottom line says "A moment: the camera is taking a
    photo..."), waits until the file is gone, and starts a recorder at
    once, with no pause and no try counted. In the middle of what
    somebody says it does not: the look then waits its 4 s and is
    skipped, and a person who is heard is there anyway (see "Heard is
    there"). An ear that starts while the file is there opens nothing
    until it is gone, and `_reopen` waits the same way.
    `hearing.record` (the `microphone_listen` tool) waits up to 10 s for
    the file to go before it starts, but a recording of its that runs
    is not ended: the look is skipped.
  - A file left behind by a look that died stops counting after
    `turns.STALE` (30 s), so nothing is deaf for long because of it.
- Where. Only where it is needed: `watch.turns_needed` reads the driver
  of the USB controller the camera is on from `/sys`
  (`camera_controller`: `dwc_otg` on the 3 A+) and says yes for
  `dwc_otg` and `dwc2`; `ROBOT_WATCH_TURNS=yes` or `no` in the `.env`
  overrules it. The Pi 4 answers `xhci_hcd` by the code's reading of its
  path, which has not been seen on a Pi 4 since: the board was not
  there. With no webcam plugged in the answer is none, and no turns.
  `watch.sh status` has a line for it where turns are taken.
- What it costs: the robot hears nothing for about 2.8 s of every
  twenty, the photo (1.4 s, with 0.3 s before it) and the second a
  microphone takes to settle. The light is out for that time.
- Tried on the 3 A+ in a scratch copy before the push, no run in
  progress: a real ear on the real microphone for two minutes (its
  transcriber a stand-in, nothing sent), twelve photos, six of the
  deployed watch's (which did not ask yet: the trial wrote the file for
  them, from half a second before each look until its photo was there,
  2.4 s) and six the new way between them (`camera_turn` and
  `take_photo`: the microphone closed 0.31 s after the wish, the photo
  1.36 s, the ear listening again 1.15 s after it). No recorder ended by
  itself, no note, no problem, and no `-71` in the kernel's log; its one
  line was a reset as the ear first opened the microphone, before any
  photo.
- After the deploy, beside the real watch (which now asked by itself),
  the same ear: the turns were taken, but about one in five of the
  microphone's openings after a photo was refused (`3:1:
  usb_set_interface failed (-71)`, "Unable to install hw params"), and
  the ear's own next try 3 s later worked, after a "reset high-speed USB
  device". 4 of 12 turns, then 1 of 12; and with the wish kept for 0.5 s
  or 1.0 s after the photo, tried from a script, 1 of 12 and 3 of 12: a
  pause after the photo is no cure, and none is in the code. So the turns
  take the breaks from most looks (3 of 4 recordings) to about one in
  five, and none of them in mid-speech, but they do not end them.
- NOT cured by the turns: the webcam left the bus on the 3 A+, seven times that day
  (09:29, 10:31, 11:50, 12:39, 13:03, 13:27, 13:39), each time until the
  Pi was restarted. A restart alone brings it back (`sudo systemctl
  reboot`, five times by the session, autostart off, nothing running);
  unbinding and binding the root hub (`usb1`) does not. `vcgencmd
  get_throttled` was 0x0 throughout. What the afternoon's trials showed
  of it (the owner: "try 1 to 3"), all with no run in progress:
  - What goes wrong first is that the webcam stops answering: `-71` at
    the microphone's opening (`3:1: usb_set_interface failed`) or at the
    camera's ("Failed to set UVC probe control : -71", the photo's
    "VIDIOC_STREAMON returned -1 (Input/output error)"). It stays so
    until the webcam is reset: six openings in a row were refused, and
    every look for five minutes.
  - `power/control` of the device is `auto` with 2,000 ms: it sleeps
    after two idle seconds and is woken by a reset of its port ("reset
    high-speed USB device", after "Indeed it is in host mode hprt0 =
    00001101" and "00001501"). That reset is what heals a webcam that has
    stopped answering, and why the ear's next try 3 s later works. It is
    also what loses it: now and then the port stays in reset ("hprt0 =
    00001501" over and over for four seconds), then "USB disconnect" and
    "attempt power cycle".
  - 1, keeping it awake (`echo on` into `power/control`, by hand): worse.
    Nothing resets it then, so the first refusal stays: the ear gave up
    after its five tries and every photo failed until the setting was put
    back. A reset (`sudo usbreset 046d:094c`) puts `control` back to
    `auto`, since uvcvideo allows the sleep again when it is bound;
    `autosuspend_delay_ms` = -1 survives a reset and keeps it awake.
  - A reset of a webcam that answers is safe: about 140 of them by
    `usbreset`, a second apart, and it was never lost (0.9 s each; the
    microphone opened from 0.0 to 0.12 s after one, a photo at once). A
    reset of one that has stopped answering is not: by hand one healed it
    (the next look worked), and one, run by an ear at its first refusal
    after the webcam had refused photos for five minutes, lost it.
  - 2, a second try at once: of no use without a reset in between (the
    six refusals in a row), and with one it is the gamble above. An ear
    and a watch that reset the webcam themselves when it refuses
    (`ROBOT_WEBCAM_RESET_COMMAND`), with a udev rule from `deploy.sh`
    that keeps USB devices on a `dwc_otg` controller awake, were written
    and passed their tests (2,205 on the desktop and in a scratch copy on
    the Pi), and were NOT committed: the first live trial was the reset
    that lost the webcam, and left asleep the webcam gets the same reset
    at its next use anyway.
  - Both conversations the watch started in those hours (13:14 and
    13:19, each under two minutes, the webcam kept awake) left the webcam
    refusing photos soon after they ended.
  - It needs no microphone at all. With the settings as they come
    (`auto`), the watch alone and nothing else, the webcam was lost at
    13:39, two minutes after a restart: four looks, each begun with the
    reset that wakes it, and the fifth reset failed ("VIDIOC_REQBUFS
    returned -1 (No such device)"). Kept awake from the start of the next
    restart (`autosuspend_delay_ms` = -1 at 31 s), again the watch alone
    for ten minutes: four looks worked, then 28 in a row failed
    ("VIDIOC_STREAMON ... Input/output error", 56 lines with `-71`), the
    webcam still on the bus. The delay put back to 2,000, the next look
    began with a reset and worked. So about one photo in five leaves the
    webcam not answering, whatever else goes on; the microphone's
    refusals after a photo (8 to 20 in 100) are the same thing seen from
    the other side. Asleep between looks, it is reset before each photo,
    which hides this until one of those resets fails. The turns do not
    touch it: they only keep a photo out of a recording that runs.
  - 3, what was left then: the options of the `dwc_otg` driver that take
    the fast interrupt's part in high-speed streams away
    (`dwc_otg.fiq_fsm_mask=0x3` in `cmdline.txt`; it was 15, with
    `fiq_enable` and `fiq_fsm_enable` on, and none of the three can be
    changed while the Pi runs), tried next, below; and, not tried, the
    other driver for the controller (`dtoverlay=dwc2,dr_mode=host` in
    `config.txt`), a powered hub between the board and the webcam, the
    watch off on this board, or the Pi 4, which never showed any of it.
- THE CURE: `dwc_otg.fiq_fsm_mask=0x3` on the Pi's boot line, at the
  owner's word ("yes try boot option", about 14:00). A setting of the Pi,
  on the SD card: at the end of the one line of
  `/boot/firmware/cmdline.txt`, the line as it was kept beside it as
  `cmdline.txt.before-fiq`; in force from the restart at 14:06
  (`/sys/module/dwc_otg/parameters/fiq_fsm_mask` reads 3). To undo: take
  the words off the line and restart.
  - What it is: bit 2 of that mask is the part the driver's fast
    interrupt takes in high-speed streams, which a webcam's picture and
    sound are (the kernel's code tests `fiq_fsm_mask & (1 << 2)` for it);
    0x3 leaves it off and keeps bits 0 and 1, for slower devices behind a
    hub. The card may go back into the Pi 4: its USB sockets are on
    another controller, which the option does not touch.
  - Measured after it, the webcam kept awake so that no reset on waking
    could hide anything, clear of the watch's own photo, no run in
    progress: 46 photos one after another, none failed (before: four,
    then none worked); 10 recordings of 10 s with a photo 2 s in, all
    whole (before: 3 of 4 ended); 20 openings of the microphone right
    after a photo, all opened (before: 8 to 20 in 100 refused). No `-71`,
    no reset and no disconnect in the kernel's log.
  - Then, with the sleep setting as it comes, a real ear (its
    transcriber a stand-in) for 200 s with 20 photos taken straight
    through its listening, no camera asked for: none failed, its recorder
    never ended, no note, no kernel line. And before those trials, by
    chance, a conversation the watch had started with the owner at 14:09,
    six minutes, twelve things heard, about fifteen turns for a photo: no
    warning in the chat and no kernel line either.
  - With it the Pi's log showed one "reset high-speed USB device" in the
    first 25 minutes after the restart, where every look had begun with
    one: the webcam still sleeps (its `runtime_suspended_time` grows) and
    now wakes without a reset.
  - So the watch takes no turns there any more: `watch.turns_needed` asks
    `fiq_streams` on a `dwc_otg` controller, which reads that mask (a
    mask that cannot be read counts as the driver's own, 15). `dwc2`
    still means turns, untried as it is, and `ROBOT_WATCH_TURNS` still
    overrules both. The ear's part is unchanged: it gives the microphone
    up whenever a look asks, and no look asks.
  - Not known: how it holds over days. A card made from an image older
    than 2026-12-17 14:00 has no such line, and the watch takes turns
    again there by itself, with what is above.
- Tests: `tests/__init__.py` sets `ROBOT_CAMERA_TURN_FILE=none`, so that
  an ear under test on the Pi does not close its stand-in microphone for
  the real watch's photo, and a look under test waits for nobody's
  recorder. `tests/test_turns.py` (32) has the file, the controller and
  the mask read from stand-in paths, the look that asks, waits and is
  skipped, and the ear that gives the microphone up, not in mid-speech,
  and opens it again.

## The head follows

Since 2026-12-25, at the owner's word, on the day both servos were tuned:
"I assume this just needs to use the current YOLO etc but no explicit
Anthropic API's. Whenever the camera takes a photo (every 20sec) if it
identifies a person, I would like the pan and tilt servos to move the
head/webcam) so that the centre of the person is in the YOLO photo. (ie.
the webcam follows the person around)". No model is asked: a look of
YOLOE's, some arithmetic, and `robot/head.py`.

- YOLOE's line says where. `answer` in `yoloe.py` goes on, for a person,
  with the best one's box and the photo's size: `PERSON (YOLOE 0.87) at
  212,40 to 420,360 of 640x360`. `Found` carries the photo's size for it.
  Nothing reads that line but the watch (`verdict` takes its word,
  `_aside` its score), and the model's one word says no place.
- `watch.person_at` makes of it the angles of the box's middle from the
  photo's middle, to the right and up: `atan(pixels / focal)`, the focal
  length from the photo's width and the 51.6 degrees the webcam sees
  across (`VIEW_ACROSS`: Logitech's figure, borne out on 2026-12-26; it
  was 55.4 for the first day, which was too wide: "The head", "Fixed to
  the base, and tuned again"). That is 662.0 pixels for the watch's 640
  x 360. The servos' saved figures are in the same degrees since that
  day, so a turn lands where the look saw the person, less a few per
  cent for somebody within a metre (the lens sits in front of the
  head's axes). It holds for a photo as wide as the camera sees, which
  its 16:9 sizes are; a 4:3 size (`ROBOT_WATCH_SIZE`) was not looked at.
- `watch.follow`, called by `look` once the answer is clear and before
  anything is said or started, so that a conversation begins with the
  camera on the person:
  - A person whose middle is 3 degrees or more from the photo's middle
    (`FOLLOW_DEAD`): `head.look_towards(right, up)`. Nearer than that
    they are in the middle. Pan alone comes back to a place within 1.3
    degrees, and a head that twitches at every look is worse than one
    that is 2 degrees off.
  - Nobody for as long as ends a conversation (a minute with YOLOE, less
    its 3 s of slack; the same count, `_nobody_for`): `head.look_home()`,
    where the head points 3 degrees or more away from its home. A head
    left looking to one side does not see who comes in from the other,
    and the watch would greet nobody. That it goes back at all was a
    session's choice, told to the owner, who had asked for the following
    alone. WHERE it goes back to is the owner's since 2026-12-27:
    straight ahead and 25 degrees up, where it had been 0 and 0 (the
    point of that day, below).
  - Slowly: 30 degrees a second (`FOLLOW_SPEED`), half the usual. The kit
    sits on tape (see "The head").
  - The best-scored person where there are several.
  - What of them comes to the middle: their face, since the afternoon of
    the same day (next point). As first built and as first asked ("the
    centre of the person"), it was the middle of the box, which for
    somebody whose legs the desk hides is about their chest:
    `ROBOT_WATCH_AIM=middle` in `.env` brings that back.
  - Only YOLOE's looks: the model's answer says no place. Only where
    `head.available()`: a tuned servo and a board that answers. And not
    with `ROBOT_WATCH_FOLLOW=no` (or `off`, `0`, `false`) in
    `~/robot/.env`, which every look reads.
  - It never costs a look. Whatever goes wrong with the head is a few
    words at the end of the look's line.
- The face. The owner, asked what would better the following (a shorter
  gap between looks, the face in place of the body's middle, a larger
  picture): "Try Aiming at the face".
  - No model here finds a face, and none could be made that day: a
    model that does (YOLOE given "face" or "head" for its one prompt, or
    one of Ultralytics' pose models, which give the nose, the eyes and
    the shoulders) is exported with the yoloe project's Python, which is
    on the laptop and not on the desktop (`scripts/yoloe_export.py`).
    Not looked into: whether such a model does better here.
  - So the face is JUDGED from the box YOLOE gives of the whole person
    (`watch.person_at`, `aim_point`): from side to side the box's
    middle; from the top, a quarter of the box's width down. The
    reasoning: a head is about half as high as the shoulders are wide,
    and a box is about as wide as the shoulders whether somebody sits
    behind the desk or stands across the room, while its height differs
    by three times. Arms held out widen the box, so never lower than a
    fifth of its height (`FACE_BELOW_TOP`).
  - A box that begins within 2 pixels of the photo's top is cut off
    there: the head is at the edge or above it, and the edge itself is
    looked at (15 degrees up for the watch's photo; 16 by the first
    day's figure). The next look then has more of them.
  - What it does not know: a head that is not the top of the box (an arm
    raised, somebody lying down), and somebody seen from the side, whose
    head is forward of their body's middle.
  - 7 tests (`TheFaceIsAimedAt`). The tests of the following itself run
    with `ROBOT_WATCH_AIM=middle`, which is plain to count.
  - The owner asked that afternoon whether YOLOE on the Pi looks for a
    head (no: for "person", and the face is judged from the box), how a
    file for another word gets onto the Pi (made on a PC, then copied),
    and how well a file for "head" or for "glasses" would do. They were
    told that neither has been tried here, that a part of a person and
    a small thing are both harder for such a model than a person is,
    and that a face detector or a pose model is made for the job. Their
    decision: "thanks, I will leave the code on the Pi/robot alone". So
    no such model is to be made or wired in unasked.
- Shorter gaps while somebody is in view. The owner, of the same three
  things, an hour later: "Try shorter gaps between looks".
  - The timer was NOT changed: it ticks every twenty seconds, the
    owner's choice of 2026-12-11, and an empty room is looked at as
    often as before. A tick whose look sees a person goes on looking in
    the same process (`watch.tick_looks`, which `main` runs for `tick`):
    three looks in each twenty seconds, at the tick and a third and two
    thirds of the way to the next, so one about every seven seconds.
  - Why three and not more: a look takes about four seconds (the photo,
    YOLOE in a process of its own), and about five and a half with a
    turn of the head. A look that could not end half a second before
    the next tick is not begun (`LOOK_ROOM`), because systemd skips a
    tick that finds the last one still running, and the gap would then
    be forty seconds. A fourth look would begin 15 s after the tick and
    could not end in time.
  - Why not a quicker timer: every tick is a Python started and a line
    or more in the journal, whether or not anybody is there (see "Every
    ten seconds"). And why not one process that keeps the camera and the
    model: the webcam is one device, and a run's own photo would find it
    taken.
  - For how long: while a look has seen a person within the last twenty
    seconds (`QUICK_GRACE`; each look that sees one writes the time into
    `person_seen.txt` beside the photo). So somebody who steps out of
    the photo and back is found again within seven seconds, not twenty,
    and half a minute after they have gone the looks are twenty seconds
    apart again.
  - Only where it is of use and costs nothing: YOLOE's looks (the API's
    are paid, and stay one a minute), a head that is tuned and answers,
    and the following not switched off. Without a head the watch is as
    it was.
  - `ROBOT_WATCH_QUICK` in `.env`: 1 (every twenty seconds, as before),
    2 (every ten) or 3 (the default). `watch.sh look`, by hand, is one
    look as ever. A look that fails ends a tick's looks.
  - Each look prints its own line as it is made, so the journal has
    three a tick while somebody is there, and `last.txt` the newest.
  - What it costs while somebody is in view: three times the processor
    time (about half of one core), the camera in use about a third of
    the time (a run's own photo collides with a look's more often), and
    the microphone given up for a turn of the head up to three times in
    twenty seconds, for a person who keeps moving.
  - 14 tests (`TheQuickLooks`), with a stand-in clock.
  - Seen live from 13:34, the owner in view (deployed at 13:32, the
    Pi's suite 2,383 tests): `13:34:45 person: started the chat
    'JustChat' (YOLOE 0.90); the head turned to pan +12, tilt +16`,
    then looks at 13:34:51, :58, 13:35:03, :11 and :16, and so on: 5 to
    9 seconds apart, three to a tick, for three minutes, about half of
    them turning the head. After the owner had gone (last seen at
    13:37:16) the looks went on at :23, :30 and :36, were twenty
    seconds apart again from 13:37:43, and at 13:38:26 `the head back
    to pan +0, tilt +0`. 49 to 51 degrees, and no line about voltage.
  - What had looked like the head tilting too far up was not. At
    13:37:10 it went to tilt +48, and the next look, six seconds later,
    saw the person at 0.93 and turned nothing: the judged face was
    within 3 degrees of the middle there. Somebody standing at the desk
    has their face that high, and the looks that then saw nobody were
    them walking away. The earlier guess that the judged face might lie
    above the real one (the point on what was seen live, below) has
    nothing for it since.
  - Whether a servo is heard as speech was looked into, because two
    conversations in a row ended with a heard "Stop" while the head was
    moving. It is the owner's way of ending them: 16 of that day's 28
    conversations of the watch ended with a heard "Stop", 13 of them
    before a look had ever turned the head.
- The microphone. The webcam is on the head and its microphone right
  beside the servos, and a hands-free conversation of the watch's own is
  usually listening when a look comes. So the move takes the microphone's
  turn, with what "The camera's turn" built for a Pi 3's photos: `follow`
  calls `camera_turn(needed=lambda: True)`, which writes the file; the
  ear closes its microphone if nobody is speaking (the listening light
  goes out); the head moves; `turns.done()` removes the file and the ear
  opens the microphone again. While somebody speaks the ear keeps it, the
  turn is given up after 4 s, and the head stays: `the head stays: the
  microphone is in use`. The file is asked for only when the head is
  really going to move. A move is under a second and a half, and an ear
  looks at nothing for its first second after reopening.
- In `head.py` (see "The code" in "The head"): `aim_at`, `pointing`,
  `look_towards`, and for the way back `home` and `look_home`
  (`look_ahead` until 2026-12-27). `aim_at` is the geometry of a pan axis
  with a tilt axis across it: looking up or down, pan has to turn further
  for the same place in the picture (40 degrees up, 13 degrees of pan for
  10 in the picture).
- The look's line ends with what was done: `person: started the chat
  'JustChat' (YOLOE 0.87); the head turned to pan +18, tilt +0`, or `...;
  the head back to pan +0, tilt +25` (`tilt +0` until 2026-12-27).
  `watch.sh status` says that the head follows and where its home is, or
  that the looks leave it alone.
- Tests: in `tests/test_watch.py` 20 of the following (`TheHeadFollows`,
  with a stand-in for `robot.head`; 17 until the home of 2026-12-27),
  the 7 of the face and the 14 of the quick looks (both above); 17 in
  `tests/test_head.py` (`ForAProgramThatLooks`,
  on the stand-in chip; 12 until that day), 2 in `tests/test_yoloe.py`. The watch's other
  tests have no head (`ROBOT_HEAD_BUS=none`) and are as they were.
- Tried on the Pi on 2026-12-25 before it was pushed, in a scratch copy
  (`/tmp/robot-try`): the three test files (297 tests, the detector's
  among them, which the desktop skips), the real detector on the watch's
  own last photo, and `watch.follow` on the real head with a made-up line
  for a person 15 degrees right and 5 up. The head went there in 1.1 s
  (`the head turned to pan +15, tilt +5`) and the camera saw it turn 14.9
  and 4.6 degrees. With a made-up minute of nobody it went back, to
  within 0.3 degrees of where it had been. The file that asks for the
  microphone was gone after each.
- Deployed at 11:36 the same day. The Pi's whole suite passed (2,361
  tests, 4 skipped), `watch.sh status` has the line about the head, and
  the looks of the next four minutes, all of which saw nobody, left the
  head at straight ahead. NOT SEEN by a session by then, for want of
  somebody in the camera's view: a real person followed from look to
  look, and a move beside an ear that is listening (the microphone given
  up and opened again, and whether a conversation notices). The owner
  was told what a look's line shows of both.
- Seen live after that, in the journal, the owner being in the photo:
  - The owner restarted the Pi at 12:48. The first look of that start
    saw them (0.91): `started the chat 'JustChat'`, and `the head turned
    to pan +7, tilt +6`. The first real person followed, the middle of
    them still the aim. (That line carries 11:56:48: the Pi has no clock
    of its own, and the look came before the network had given it the
    time.) Fourteen looks in a row then saw them (0.79 to 0.90) and
    turned nothing: once in the middle, somebody who sits still stays
    inside the 3 degrees.
  - 12:58:06, nobody for a minute and not heard either: `the head back
    to pan +0, tilt +0`, and the chat was ended. The look before it had
    found `the microphone in use`: the move was made beside a
    conversation that was listening, with the microphone's turn.
  - With the face as the aim, deployed at 12:57 (the Pi's suite: 2,368
    tests, 4 skipped): 13:02:25 `person: started the chat 'JustChat'
    (YOLOE 0.92); the head turned to pan +16, tilt +16`; 13:02:46 `to
    pan +22, tilt +22`; 13:03:04 `to pan +39, tilt +24`; 13:03:23
    nothing, the face in the middle; three looks that saw nobody (0.11
    to 0.13) while the conversation heard them (`nobody, but heard 9 s
    ago: the chat goes on`); 13:04:45 `the head turned to pan +15, tilt
    +24`. Three moves while a conversation listened, and it went on
    hearing the person after each.
  - The first of those, tilt +16, is the rule for a box cut off at the
    photo's top (16.4 degrees): somebody near enough to fill its height.
  - What the three looks without anybody show: somebody who steps out
    of the photo between two looks is not followed, because nobody is
    seen. The head stays until they are in the photo again, or goes
    back after a minute. Not built: turning to where they went.
  - Whether the middle of the photo is then on their face, no session
    has seen: none looked at a photo with a person in it. The owner's
    to say.
  - More of the same minutes: 13:05:48 `the head stays: the microphone
    is in use` (somebody was speaking: the turn refused, live); 13:06:05
    `to pan +38, tilt +36`; 13:06:25 `to pan +8, tilt +48`; then three
    looks that saw nobody (0.00 to 0.01); 13:07:44 `to pan -9, tilt
    +37`. Two of the photos kept of those misses were looked at (and the
    copies removed): at tilt +48 the ceiling and the top of a wall, at
    pan +39 a part of the room with nobody in it. Either the owner had
    stood close (a face 85 cm above the camera at 75 cm is 48 degrees
    up) and then stepped away, or the judged face lay above the real
    one: the photos of the looks that saw them are not kept, so it
    cannot be told from here.
  - A fault of the following's own, found in that folder and put right
    the same hour: the kept photo of a miss took the head's note into
    its name (`..._YOLOE-0.04-the-head-back-to-pan-0-tilt-0.jpg`). It is
    named by the score alone again; one test.
  - The Pi's low-voltage flag was set at that 12:48 start, in the
    seconds in which the first look turned the head, and no move since
    brought another line (see "Target device", the point on the
    voltage).
- On 2026-12-26 the head was calibrated anew, the kit having been fixed
  to the base (see "The head", "Fixed to the base, and tuned again").
  For two hours at midday pan's 0 stood to the robot's left, until the
  owner had put the head onto the pan servo's shaft again; the watch was
  off all that day, as the owner had left it. Since 15:15 pan's 0 is the
  owner's straight ahead, with 85 degrees to the right and 86 to the
  left, and tilt's 0 their level view, with 72 degrees down and 75 up,
  and the watch can follow to all of it. That evening tilt got a scale
  for each side of level (9.3 us a degree up, 10.5 down). The watch was
  switched on again at 16:17, at the owner's word ("switch the watch
  on"). Its first look saw them (YOLOE 0.92), started `JustChat` and
  turned the head to pan -6, tilt +3; of the five looks after it, five
  to nine seconds apart, two turned it again (to pan -1, tilt +4, and
  to pan -4, tilt +8) and three found the face within 3 degrees of the
  middle and turned nothing. Whether the second and third turns were
  the person moving or the first turn landing wide, three looks do not
  tell: the pictures of looks that see somebody are not kept.
- On 2026-12-27 the owner chose the head's home. Asked the evening
  before how often the following works, they had been told that after a
  minute of nobody the head "turns back to straight ahead", and wrote:
  "could you make the "base"/initial/default position for the pan and
  tilt to be 25 degrees up (NOT straight ahead)".
  - Read as: where the head waits is pan 0, tilt 25 up. The angles are
    counted as before and nothing was saved anew for a servo (see "The
    head", "The code", the point on the head's home, for why tilt's 0
    was not moved up instead).
  - `follow` compares where the head points with `head.home()` and goes
    there with `head.look_home()`. So a head that stands level is no
    longer at home: the first look after a minute of nobody takes it up.
  - `ROBOT_HEAD_HOME=PAN,TILT` in `~/robot/.env` names another home,
    which every look reads. `watch.sh status` names the home in use:
    `... and back to its home (pan 0, tilt 25 up) once nobody has been
    seen for 1 minute (ROBOT_WATCH_FOLLOW=no in ~/robot/.env: the looks
    leave it alone; ROBOT_HEAD_HOME=PAN,TILT: another home)`, and adds a
    `note:` for a setting that is not two angles.
  - What the camera sees from there, by the figures of 2026-12-26: the
    watch's photo is 51.6 degrees across and 30.4 high, so at home it
    shows what lies from about 10 to 40 degrees above the camera's own
    height. Somebody whose head is lower than 10 degrees up (sitting
    across the room, or a child) is not in that photo, and the watch
    does not see them until they come nearer or stand up. The owner was
    told so with the change.
  - "Initial": nothing moves the head when the Pi starts or the watch is
    switched on. It is where it was left, and the looks take it home
    after their first minute of nobody, where its place is known and 3
    degrees or more from there. Not built: a move at the start. (Built
    on 2026-12-29, for the start of the Pi: the point of that day,
    below.)
  - Three tests more in `TheHeadFollows` (20): a level head is not at
    home, a home of the owner's own, and a servo whose place is not
    known.
  - Deployed at 09:34 (the Pi's suite: 2,446 tests, 4 skipped), the
    watch on and, as it happened, nobody in view: the owner had left at
    09:30, and at 09:31:07 the old code had taken the head `back to pan
    +0, tilt +0`. The first look with the new code, at 09:34:46, found
    that level head not at home: `nobody, as before (YOLOE 0.00); the
    head back to pan +0, tilt +25`. The look after it, at 09:35:04,
    turned nothing. At 09:35:26 the owner came back and was seen from
    there: `person: started the chat 'JustChat' (YOLOE 0.40); the head
    turned to pan -29, tilt +37`, then `to pan -56, tilt +33` and on. No
    session moved the head for any of it, and no line about voltage.
  - Where the looks had the head all that morning while the owner was
    in view: 56 to 75 degrees to the robot's left and 28 to 37 up. So
    the owner was told that a home can have a pan of its own as well
    (`ROBOT_HEAD_HOME=-65,30` would wait looking there). Theirs to say.
- Seen in the journal on 2026-12-29, by the way (a session was reading
  the two lights' pins: "Hands-free", "The busy light"), and NOT looked
  into: the head turning to and fro, look after look. The owner was in
  view during a `JustChat`, and fourteen looks in a row turned the head.
  The first three took it up and to the left (07:47:46 `to pan -21, tilt
  +33`, then `-37, +47`, then `-46, +55`). The eleven after them, 5 to 9
  seconds apart, went `pan -30`, `-48`, `-30`, `-49`, `-31`, `-49`,
  `-30`, `-49`, `-31`, `-49`, `-31`, with the tilt at 54 to 56 all the
  while, until a look at 07:49:17 saw nobody.
  - What it may be: the person stepping to and fro in time with the
    looks (eleven in step is a lot), or a turn that goes about twice as
    far as it should at that tilt. The figures fit the second: 18 or 19
    degrees each way, around a middle of some 40 degrees left. At 54
    degrees up `aim_at` turns pan 1.7 times what the picture shows, and
    somebody that high above the camera is near it. No photo of a look
    that sees somebody is kept, so it cannot be told from the journal.
  - What it costs a conversation: every such move takes the
    microphone's turn. In those minutes the listening light was on for
    under three seconds at a time (27.6 to 30.4 s past 07:48, then from
    32.6), with the microphone closed for 1.2 to 1.3 s around each look.
  - The owner was told. Nothing was changed.
- Read on the Pi the same morning: `ROBOT_HEAD_HOME=0,20` is in its
  `.env`, so the home there is 20 degrees up, not the 25 of 2026-12-27
  (`watch.sh status` says `pan 0, tilt 20 up`, and the looks `the head
  back to pan +0, tilt +20`). No session put it there. The owner calls
  it "the base position of rotate 0 and tilt +20 deg". (Until 11:52
  that day, when the line was taken out at the owner's word: the point
  after the next.)
- A head at rest is left alone, since 2026-12-29, at the owner's word
  (see "The head", "The code", "At rest before a power-off"). A
  conversation that was ended with a spoken "bye" or "shut down" takes
  the head to its home before its goodbye, and the looks go on until the
  system stops them: some fifteen seconds of goodbye, remembering and
  shutting down, in which a look or two would have turned the head to
  the person again.
  - `follow` asks `head.at_rest()` once it knows that it would turn the
    head (a person 3 degrees or more from the middle, or a minute of
    nobody with the head away from home), and then does nothing and
    says `; the head stays: it is at rest before a power-off` at the end
    of the look's line. It asks no robot for its microphone for that. A
    look that had nothing to turn says nothing of it.
  - The head itself refuses the turn as well (`head.look_towards`, with
    the bus in hand): a look that had asked before the file was there,
    and was waiting for the microphone or the bus, turns nothing either,
    and says the same.
  - Everything else of a look is as it was: the photo, the sentence, the
    conversation it starts or ends. The file counts for two minutes and
    is gone with the power, so after the next start, or where the
    power-off did not come, the looks turn the head again.
  - 5 tests more in `TheHeadFollows` (25).
  - Seen in the journal that morning, in a trial with a stand-in for the
    power-off: `nobody, as before (YOLOE 0.13); the head stays: it is at
    rest before a power-off`, then `person: started the chat 'JustChat'
    (YOLOE 0.23); the head stays: it is at rest before a power-off`,
    and, the rest ended, `...; the head back to pan +0, tilt +20` and
    `...; the head turned to pan -1, tilt +25` (the whole of it is in
    "The head", the same point).
- The base is pan 0 and tilt 25 for good, and the head is put there after
  a start of the Pi: since noon on 2026-12-29, at the owner's word. "make
  sure that the "base" head positioning is always 0 deg on rotation and
  +25deg on tilting", and a minute later, having restarted the Pi
  meanwhile (it came up at 11:36): "even after reboot/restart".
  - What was found. The program's own home was 0 and 25 all along
    (`head.DEFAULT_HOME`), and the line `ROBOT_HEAD_HOME=0,20` in the
    Pi's `.env` named another (the point above). So the looks took the
    head `back to pan +0, tilt +20`, and so had the spoken word before
    that restart. And after the start nothing set the head: it lay where
    that word had left it, limp, through four looks that saw nobody
    (remembered at its home, so `follow` sent nothing), until a look saw
    the owner at 11:38:05, 104 s after the start, and turned it to them.
  - How it was read: as two things. The base is to be 0 and 25 wherever
    one is used (the watch's way back, the rest before a power-off,
    `head.sh home`). And after a start the head is to BE there, which
    the setting alone does not do. The second is the session's reading,
    and the owner was told so.
  - The setting. The line was taken out of the Pi's `.env` at 11:52:15
    (`sed -i '/^ROBOT_HEAD_HOME=/d'`: 299 bytes before, 278 after, the
    mode still 600). Nothing else on the Pi names a home: not the
    shell's start files, not `/etc/environment`, not the timer's unit.
    So the home there is the program's own. The next look, at 11:52:24:
    `nobody, as before (YOLOE 0.02); the head back to pan +0, tilt +25`,
    and `head.sh check` then: `tilt (channel 1): 1474 us, +25.2 degrees,
    held`, pan at `+0.0 degrees, let go`. `watch.sh status` says `(pan
    0, tilt 25 up)`.
  - `ROBOT_HEAD_HOME` itself stays in the program, at the owner's word.
    Told that a line put back into `.env` names another home again, and
    having asked why they should want the setting gone (so that nothing
    but a change to the program could alter the base; against that,
    another angle would then need a deploy), the owner said that
    afternoon: "ok leave the setting in so that way I can adjust the
    "base" angles in the future If I want to!" So "always" means the
    base as it stands, 0 and 25, until the owner names another. Do not
    take the setting out unasked.
  - After a start (`watch.follow`). A note beside the photo,
    `head_placed.txt` (`watch.PLACED_NOTE`), says that a look has set
    the head since the Pi started: turned it to somebody, or taken it
    home. It holds that start's name (`boot_id`, as the state does), and
    on the Pi the folder is memory, so every start begins without it.
    While it is missing:
    - The first look that sees nobody, before any look has seen a person
      (no `person_seen.txt`), takes the head home AT ONCE, without the
      minute: there is nobody whom a look could have missed. Its line
      ends `; the head to its home after the start: pan +0, tilt +25`.
    - The first time the head is taken home, at once or after a minute
      of nobody, it is sent there even where it is remembered to stand
      there already (the 3 degrees do not count). With the power off the
      servos were limp, the head may have been turned by hand, and only
      a pulse puts it where it belongs. `head.look_home` sends each
      tuned servo whose place is known; one that was turned meanwhile
      goes there as fast as it can, as in any first move after the power
      was off (see "The head", "Tuning a servo").
    - A look that sees a person turns the head to them as ever, and that
      sets it too. Somebody found in the middle of the photo has nothing
      turned for them: the note stays missing, their minute is kept
      (somebody has been seen), and the way home after it sends the
      head whatever is remembered.
    - Nothing known of any servo (no `head_position.json`): nothing is
      sent, and no robot is asked for its microphone. The microphone in
      use, the bus taken, the head at rest: not dealt with then, and the
      next look tries again.
    - Only where the looks turn the head at all: YOLOE, a head that
      answers, no `ROBOT_WATCH_FOLLOW=no`. With the watch off nothing
      moves at a start, as before, so `watch.sh off` and that line still
      mean a head that nobody turns.
  - When: the first look of the start of 11:36 that day ended 33 s after
    the kernel had started (the timer was up after 10 s). With this the
    head would have been sent to its home by that look; as it was, the
    first pulse it got was the turn to the owner, 104 s after the start.
  - `watch.sh status` has a line more where the head follows: "After a
    start of the Pi the first look that sees nobody takes the head to
    its home at once."
  - Decided by the session, and the owner's to overrule (told in the
    reply of that day): that a start moves the head at all (on
    2026-12-27 a move at the start was noted as not built); that the
    watch does it, and no service of its own; and that the head is sent
    home although it is remembered there. (That the setting stays was
    the session's choice too, until the owner made it theirs: above.)
  - Not done: a move at a start with the watch off, or with the API's
    looks, which turn no head.
  - Tests: 10 in `TheHeadAfterAStart` (`tests/test_watch.py`, 184 in the
    file); `TheHeadFollows` gets the note in its `setUp`, so that its 25
    tests are of a head that has been set. 14 faults put into a scratch
    copy on purpose, one at a time: 13 were noticed at once, and the
    fourteenth (the words of a look's line for a turn to a person, where
    `follow` is asked with no look before it) after a test was added for
    it. 2,619 tests on the desktop (193 skipped) and 2,655 in a scratch
    copy on the Pi 4 (4 skipped, 90 s, 52.5 to 58.9 degrees).
  - Tried on the Pi 4 from that scratch copy before the push, on the
    real head, with no run in progress and nobody in view, between two
    looks of the real watch: `follow` asked as the first look after a
    start would ask it (a folder of the trial's own, no note in it), the
    head standing at its home. `'; the head to its home after the
    start: pan +0, tilt +25'` in 0.67 s, both servos where they were
    (`tilt (channel 1): 1474 us, +25.2 degrees, held`, pan `+0.0
    degrees, let go`), the note written with the start's name; asked
    again as the look after it, and as one after five minutes of nobody:
    nothing, twice. Nothing was seen to move, and nothing was meant to:
    no camera, no microphone, no sound.
  - Deployed at 12:29 (`41c5ecd`), in the gap after a look, with no run
    in progress and nobody in view. The 574 tests of the watch, the
    head, hands-free, the power-off and the end words pass in the
    checkout (1 skipped), and the scratch copy is gone.
    - The first look with the new code, 12:30:04: `nobody, as before
      (YOLOE 0.00); the head back to pan +0, tilt +25`. No look of this
      start had written the note (the code that writes it was seconds
      old), somebody had been seen since the start, and nobody for
      seven minutes: the way home after the minute, sent although the
      head was remembered there. The two looks after it turned nothing,
      and `head_placed.txt` held the start's name.
    - Then as a start leaves the folder: the note and `person_seen.txt`
      were removed at 12:33:47, right after a look. The real watch's
      next look, 12:34:04: `nobody, as before (YOLOE 0.00); the head to
      its home after the start: pan +0, tilt +25`; `head.sh check`
      after it: tilt `1474 us, +25.2 degrees, held`, pan `+0.0 degrees,
      let go`; the note there again. The look after that, 12:34:23:
      `nobody, as before (YOLOE 0.00)`.
    - `watch.sh status` on the Pi names the home as `(pan 0, tilt 25
      up)` and has the line about a start under it.
  - A real power-off and a real start, the owner's, the same hour.
    Shortly before 12:42 the owner said "power off" to a conversation
    the watch had started at 12:41:30. Its record: "The head is at its
    home (pan 0, tilt 25 up) and stays there: the Pi is about to be
    powered off.", and at 12:42:07 "Powering the Pi off now: you said
    power off." (A session, which had not been told, found the Pi not
    answering from then on: "State on 2026-11-28", that day's point.)
    The owner started the Pi again at 13:12:44. The first look of that
    start ended 21 s after the kernel had started and saw the owner:
    `person: started the chat 'JustChat' (YOLOE 0.60); the head turned
    to pan -9, tilt +31`, from the home it had been left at, and that
    turn wrote the note. Its line is stamped 12:42:28: the Pi's clock
    went on from when it had gone down until the network set it. The
    owner ended that conversation and left the view at 13:14:24
    (`nobody: nothing said, no conversation was running`), and a minute
    later, at 13:15:26: `nobody, as before (YOLOE 0.01); the head back
    to pan +0, tilt +25`. `get_throttled` after that start: `0x0`.
  - Still not seen that day: a real start with NOBODY in view, which is
    the one that takes the head home at once (seen only with the
    watch's folder made as a start leaves it), and a head that stands
    elsewhere when that look comes: in both trials it stood at its home,
    so the pulses were sent and nothing turned. The move itself is
    `head.look_home`, the one that took the head from 20 to 25 at
    11:52:24 and back from following at 13:15:26.
  - The first of the two was seen on 2026-12-30. The owner said "bye" to
    a conversation at 16:31 (its record: "The head is at its home (pan
    0, tilt 25 up) and stays there: the Pi is about to be powered off.",
    "Powering the Pi off now: you said bye."), and started the Pi again
    at about 18:01. The first look of that start, 21 s after the kernel:
    `nobody: nothing said, no conversation was running (YOLOE 0.13); the
    head to its home after the start: pan +0, tilt +25`. It is stamped
    16:31:47: the clock went on from the power-off until the network set
    it at 18:01:55. Six seconds after that the next look saw the owner
    and started their conversation. The second is still not seen: the
    head stood at its home, where the "bye" had sent it. "Owed on the
    Pi" in "The head" has what is left.
  - `vcgencmd get_throttled` read `0x50000` all through that hour (bits
    16 and 18: under-voltage and throttling at some time since the start
    of 11:36), before the trial and after it. Nothing was read right
    after that start, so when in it they came on is not known.
- What follows from it for a session: with the watch on, the head moves
  by itself whenever somebody is in view. A check that moves the head, or
  measures through the camera, has it turned under it every twenty
  seconds; the timer's looks read `~/robot/.env`, so a check cannot
  switch that off for itself (`CLAUDE.md`, "Running and testing"). And
  for the owner: `watch.sh off`, or the line in `.env`, before putting
  their hands on the head.

## What it waits for

- It looks every minute (every twenty seconds with YOLOE since 2026-12-11)
  whatever else is running. Only the sentence
  waits: while a recorder or a player runs (`watch.sound_in_use`, a
  process named `arecord` or `aplay` in `/proc`) it is held back, and the
  journal says `person, not said yet: the microphone in use`. A robot
  that listens would take the sentence for something said to it.
- A held sentence is said at the first look that finds the sound free,
  since the state is only written once the sentence was spoken. If what
  is seen has gone back by then, nothing is said at all.
- Beside a hands-free run that means: the watch is silent for as long as
  the robot waits for speech, which is most of the time. Its sentence
  comes at a look that falls while the robot is working on a reply, or
  after the run has ended. The owner was told so. (Since 2026-12-21 the
  sentence for nobody is no longer said while the watch's own
  conversation runs: see the rule in `look`, at the top.)
- The first version (the same morning) did no look at all while any run
  was in progress, and `autostart.sh boot` started no interface while the
  watch was on. The owner asked whether that was needed, was given the
  three choices and chose this one ("Do 1"). Autostart is as it was
  before the watch: the Pi comes up with the interface AND the watch.
- The camera and the microphone are one USB device (see the collision of
  2026-11-22 in `docs/claude/testing.md`, "Behind the rules"). Tried on
  the Pi 4 before the change, with nothing else running: a photo in the
  middle of a recording, and a
  recording begun in the middle of a photo, three times each. All twelve
  files were whole and the kernel said nothing. A look's photo takes two
  seconds; should one ever collide with a run's own photo, the look fails
  and the next look tries again (the next minute with the API's looks, the
  next tick with YOLOE's), and the run's photo may fail too. A recorder
  of a hands-free run that fails that way is started again since
  2026-12-10 (see "A recorder that ends by itself" in
  `docs/claude/handsfree.md`).
- Not tried: two players at once on the speakers. The watch does not
  start its own while one runs; a `speak` of a run that begins in the
  second or two the watch is talking has not been seen. Since 2026-12-15
  two plays on the amplifier mix (ALSA's `dmix`, see "Sound"), so such a
  `speak` would be heard over it rather than refused. The silence player
  that runs all the time there is called `amp-silence`, not `aplay`, so
  the watch does not take it for a sound in use.

## The conversation with whoever comes into view

- Since the afternoon of 2026-12-08, at the owner's word: "go ahead ...,
  use the JustChat instruction, and do not let bye power the Pi off".
  When a look has seen a person where the last answer was nobody, and the
  greeting HAS BEEN SAID, the watch starts the owner's instruction
  `JustChat` as a conversation that listens:
  `ui.sh -l JustChat --headless --session watch --hands-free
  --no-power-off` (`watch.start_chat`). `watch.sh show` joins it.
- That was the first version. As it stands since 2026-12-09 (each change
  is in a point below): no greeting of the watch's before it, a name of
  its own for every start, and no `--no-power-off`, so the command is
  `ui.sh -l JustChat --headless --session watch-HHMMSS --hands-free`,
  with the system's `LANG` added where the timer's service has none.
- Why `show` and not `ui.sh --session watch`, which the owner was first
  told: with no conversation running, that command STARTS an ordinary
  interface named `watch`. The owner did so at 20:19 that evening ("shows
  the watch gui but not running"). Such an interface is no conversation,
  yet `ui.sh` then refuses the watch's next start under that name, the
  status said "running now", and `end_chat` would have sent its signal
  to the owner's own interface after three minutes of nobody. Since
  then: a conversation of the watch's is a `robot.tui` with `--session
  watch` AND `--headless` (`chat_programs`, which `chat_running` now
  goes by), so one opened by hand is neither counted nor ended; and
  `watch.sh show` (`show_chat`) attaches only when a conversation runs
  and otherwise says that there is none. An interface opened by hand
  under the name still blocks the next start until it is quit: the
  look's line then says `no chat: ui.sh: that interface is already
  running, ...`.
- It happened again the same evening: an interface named `watch` opened
  by hand at 20:31 was left running, detached and idle, and at 21:45 the
  owner heard the greeting and nothing more ("Nothing happened after I
  heard Let us have a chat"). The look's line said the `no chat: ...`
  above. The session closed that interface (nobody attached, no run in
  progress) and re-armed the watch with `watch.sh on`. What that showed:
  - SIGTERM does NOT close an interface that has no run: it only sets
    the run's stop flag. `end_chat` relies on a run being in progress,
    which a conversation of the watch's always has.
  - Killed outright, the interface leaves `chat.sh --inside-tmux`
    waiting for Enter and the session with it, still blocking the name;
    ending that script closes the session.
  - A look that greets while the name is blocked has used up the
    arrival: the person must leave and come back, or `watch.sh on` is
    given again, which forgets what was seen last.
  - Then, with the name free: 21:50:11 `person: said 'Let us have a
    chat'; started the chat 'JustChat'`, and twenty seconds later the
    interface showed "Listening" with an `arecord` of its own.
- Since later that evening, at the owner's word ("Build the lasting
  fix"), it cannot be blocked that way: every start has a name of its
  own with the time in it, `--session watch-HHMMSS` (`start_chat`; 12
  characters, the most `ui.sh` takes). Nobody can have opened that
  name beforehand, and it is not used a second time.
  - A conversation of the watch's is now a `robot.tui` with
    `--headless` AND a `--session` of `watch-` and six digits
    (`chat_sessions`, process number -> name, read from `/proc`; the
    bare `watch` still counts, for one started before the change).
    `watch.sh show` joins the interface of the name it finds there.
  - Why not the first free `h1`, `h2`, ... with the name written to a
    file, as was first proposed: such a name is used again. After the
    conversation has ended by itself, a headless run of the owner's
    can take the same `h1`, the file would still say `h1`, and the
    watch would end the owner's run after three minutes of nobody.
  - `ui.sh`'s refusal was also what kept a second conversation from
    starting beside the first. That is now the look's own doing: with
    one running, a greeting's line ends `; the chat is still running`
    and nothing is started. (It takes somebody who leaves and is back
    within the three minutes (the one minute with YOLOE, since
    2026-12-10), with the sound free at both looks.)
  - Tried on the Pi before it was pushed, in a scratch copy with a
    tmux (`zz-ui`) and a data folder of its own, on a Haiku
    instruction `ZZ Chat`: an interface opened by hand as `--session
    watch` and left idle; `start_chat` beside it said `started the
    chat`, `chat_sessions()` gave `{66738: 'watch-215721'}`, the
    microphone was in use; `end_chat()` closed it within ten seconds
    with its cost-log line written, and the interface opened by hand
    was still there, untouched.
  - What the lines above say of the name `watch` (the refusal, the
    `no chat: ...` line, `=robot-ui-watch`) is how it was until then.
- The two options are new in `robot.tui` and are for any start of the
  interface: `--hands-free` ticks the box for that start whatever was
  remembered (a headless interface otherwise always starts with it off),
  and `--no-power-off` makes a spoken "bye" an ordinary end
  (`Agent(may_power_off=False)`: the goodbye asked for is the ordinary
  one, and `power.power_off` is not called). The chat program
  (`robot.main`) has neither. The rule in `CLAUDE.md` stands for every
  other conversation.
- One chat per arrival. It starts on the change from nobody to person
  only, so a person who stays, or who ends the chat and stays, gets no
  second one; and a look that finds a conversation of the watch's
  still running starts no other (`start_chat` is not called: "the chat
  is still running"). Until the evening of 2026-12-08 it was `ui.sh`
  that refused, by the name `watch`. Since 2026-12-27 the same goes for
  a run of that instruction which the watch did not start: the point on
  one at a time, below.
  After they have left (the watch has said "I see nobody") and come
  back, they are greeted again and a new chat starts.
- What follows from that, as the owner was told on 2026-12-09 when they
  asked what a "stop" does while they stay in view: the conversation
  ends, the looks say `person, as before`, and nothing listens until
  they have been away for one look (the 180 seconds, 60 with YOLOE,
  only end a running conversation) or `watch.sh on` is given again,
  which forgets what was seen last. And one look that fails to make out
  a person who has not moved counts as their leaving, then at the next
  look a new conversation starts. As told that day the missed look said
  the nobody sentence and the next one greeted; since later that day the
  missed look says nothing (no conversation was running) and the new
  conversation greets by itself. With YOLOE there are three looks a minute
  in place of one (six on 2026-12-10), so as many chances for such a miss; how often
  one comes was not counted.
- A restart of the Pi counts as an arrival, since 2026-12-09. Until
  then it did not: `watch_state.json` is on the card and outlasts a
  restart, so the owner, who restarted the Pi at 06:04 that morning and
  sat in view, was `person, as before` at every look, was not greeted
  and got no conversation ("the Pi has not woken up to start a
  conversation"). A session had told them the day before that the
  first look after a restart speaks, which was wrong: only `watch.sh
  on` forgot the state. Now the state carries the kernel's boot id
  (`/proc/sys/kernel/random/boot_id`, `watch.boot_id`), and
  `read_state` gives nothing for a state written in another start of
  the Pi, or with no id in it. So the first look after a restart says
  what it sees, and starts the conversation when that is a person.
  Deployed at 06:10; the next look: `06:11:11 person: said 'Let us
  have a chat'; started the chat 'JustChat'`, as `watch-061110`, with
  an `arecord` of its own and, for the first time, no
  `--no-power-off`. Where there is no such file (Windows) the id is
  empty and the state counts as before.
- A greeting that is held back (the microphone in use: another run is
  listening) starts no chat either. So beside a hands-free run of the
  owner's, such as the one autostart brings up, the watch neither speaks
  nor starts anything: there is one microphone. THAT WAS ONLY HALF TRUE
  until 2026-12-27: it held while that run's recorder or player was
  running at the moment of the look, and a look that fell while the run
  was busy with a reply found the sound free and started a conversation
  beside it (the point on one at a time, below).
- One at a time, whoever starts it, since 2026-12-27. The owner, told
  the day before that a look which misses them can start a conversation
  by itself: "I want to make sure only one JustChat conversation is
  running at a time, so do not want another JustChat to start while one
  is already under way. Confirm that is the case or if not ensure it
  does not happen and tell me how you will do it!"
  - What could be confirmed: beside a conversation of ITS OWN the watch
    starts no other. While one runs, a look that misses the person does
    not count as their leaving (`nobody, but heard ...`, `not said yet:
    ...`: the state stays `person`), and where the state did change (the
    person had ended it and left, and is back while it is still being
    remembered) the look holds back: `the chat is still running`. That
    line had no test until this day.
  - What could not: a run of `JustChat` that the watch did not start.
    `chat_running` knows the watch's own programs only (`--headless` and
    `--session watch-HHMMSS`), by design, so that it never ends an
    interface of the owner's. Beside a `JustChat` started with START, by
    `chat.sh` or by autostart, all that held the watch back was the sound
    being in use at the moment of its look. And nothing at all held the
    interface or autostart back from starting `JustChat` while the
    watch's was running.
  - It had happened. The cost log has 253 runs of `JustChat` from
    2026-12-08 to that morning, each with its start (the chat's name)
    and its end (the line's time). Two pairs were under way at once:
    `JustChat_2026-12-15_083608` and `..._083812`, for 13 s, and
    `JustChat_2026-12-25_074748` and `..._074813`, for 51 s. In the
    first pair the earlier run had heard three messages and ended 13 s
    after the later one began (which then heard nothing in its two and
    three quarter minutes); in the second the earlier one heard nothing
    and was gone after 76 s, while the later one heard one message and
    ran six and a half minutes. Only the shape of the four saved chats
    was read for this (their headers, and how many lines of each kind),
    nothing of what was said. Who started which is not on record: the
    journal of those days is gone, and these notes do not say whether
    autostart was on then (it was off on 2026-12-09, 2026-12-23 and
    2026-12-24). The code allows two of the watch's own at once in no
    way that was found, and explains both pairs alike: one run was the
    watch's and the other was not, in either order. The name of the
    second pair's earlier chat may carry a clock not yet set, as a look
    just after a start of the Pi does.
  - Built: a lock, `robot/single.py`. Every run of the instruction the
    watch starts (`watch.chat_instruction()`: `JustChat`, or what
    `ROBOT_WATCH_CHAT` names; none where that is set but empty) takes it
    at its start and holds it until the run has ended, the goodbye and
    the remembering included. The lock is the kernel's: `flock` on
    `~/robot-data/locks/JustChat_<8 hex>.lock`, taken without waiting.
    A second run finds it held and does not start.
  - Why a lock and not a look at what is running: the look at `/proc`
    and at the in-progress records (which name the instruction) is two
    steps, and at a start of the Pi the watch's first look and
    autostart's interface come within seconds of each other; a record is
    first written when a run's first call has been paid for, and an
    interface started with `--start` has no instruction on its command
    line. The lock is one step, so of two programs that start in the
    same moment one has it. And it belongs to the program: the kernel
    takes it back when the program ends, however it ends, so nothing is
    left to clear away after a crash or a power cut, and no process
    number is mistaken for another's.
  - Who takes it (`single.take`): `robot.main`, which is the chat and
    every child run, just before the `Agent` is made; and the
    interface's `Runner._run_instruction`, which is START, `--start`
    and a headless run. Refused, the run does not begin: `error:
    'JustChat' is already running (process 10398, since 2026-12-27
    10:00:05), and only one conversation of it runs at a time: this one
    was not started.` and then whose it is (`It is the watch's
    conversation: `watch.sh show` joins it.`, or `The watch did not
    start that one: it runs in an interface or a chat that somebody
    opened.`), and `It is ending: try again in a moment.` where its
    record says so. Exit code 2 from the chat, with the reason in a
    waiting parent's result file; `error` as the outcome of the
    interface's run. A dry run takes no lock.
  - Who asks (`single.taken`, a shared lock tried and given back at
    once): `watch.look` before `start_chat`, after its own
    `chat_running`: `person: no chat: 'JustChat' is already running,
    started by somebody else`. The arrival is used up, as it is beside a
    chat of the watch's own: the state is written, and the next
    conversation is for whoever comes after a look has seen nobody. And
    `headless_check` (`--can-start`), so that `ui.sh --headless` says
    the reason on the terminal and makes no interface. `watch.sh status`
    says `... started for them, but not now: one is running that
    somebody else started, and only one runs at a time.`
  - The order in `look` is as it was: the sound in use comes first
    (`person, no chat yet: the microphone in use`, nothing written
    down), and the lock is asked only at the look that would have
    started a conversation. So nothing changes for a run of another
    instruction that listens.
  - A run that finds the lock held asks five more times, a tenth of a
    second apart (`TRIES`, `PAUSE`), before it believes it: a look that
    only asks holds it for an instant.
  - What it does not do. A lock that cannot be had (no `fcntl`: Windows;
    the folder cannot be made) lets the run start, with a warning in the
    second case: a robot that cannot talk is worse than two. A
    conversation that was running when this was deployed holds no lock
    until it has ended (the watch still knows its own by their
    programs). And it is about this ONE instruction: beside a listening
    run of another instruction (`Zero state chat`, hands-free) the watch
    still started `JustChat` at the first look that found the sound
    free. The owner was told, and had that closed the same day: the next
    point.
  - The lock is not handed on to what a run starts (recorders, players,
    shell commands, child runs): Python opens files so, and a test holds
    it to that, since a program that outlived its run with the lock in
    hand would keep every later conversation from starting.
  - Tests: `tests/test_single.py`, 19 (11 of them with the real lock,
    two programs and a `kill -9` among them, which a PC skips); 5 more
    in `TheConversation` here, 6 in `tests/test_main.py` (`OneAtATime`),
    6 in `tests/test_tui_app.py` (`OneAtATime`), 1 in
    `tests/test_headless_ui.py`.
  - Tried on the Pi before it was pushed, in a scratch copy with a data
    folder, a tmux name and an instruction of the check's own (`ZZ
    Chat`, named as the watch's by `ROBOT_WATCH_CHAT`), no start among
    them that could have run: with nothing running `--can-start` said
    yes; with another program holding the lock it said the line above
    and exit 2, `ui.sh --headless` said the same and made no tmux
    session, `robot.main` ended with the error and told the result
    file, another instruction was not held back, `single.taken` said
    True and named the holder; the holder killed with `kill -9`, it said
    False at once and `--can-start` said yes again. The whole suite
    there: 2,483 tests (4 skipped).
  - Deployed at 10:39 (the Pi's suite: 2,483 tests, 4 skipped), nobody
    in view and no conversation running. Then, with the deployed code:
    - The first real one: `10:48:46 person: started the chat 'JustChat'
      (YOLOE 0.70); the head turned to pan -29, tilt +37`. Its program
      (19979) wrote itself into `JustChat_241af560.lock` in that
      second. The conversation heard the owner once, replied twice and
      had ended by 10:49:13; `10:49:30 nobody: nothing said, no
      conversation was running`, and the lock was free.
    - A paid check on Haiku at 10:49, silent ($0.0001, one call): an
      instruction of the check's own, `ZZ One`, every tool blocked,
      named as the watch's by `ROBOT_WATCH_CHAT` for the check alone,
      and started as the watch starts its conversation but for
      `--hands-free`, in a tmux of the check's own (`ui.sh -l "ZZ One"
      --headless --session zz1`). Its program had the lock
      (`ZZ_One_2417e8e8.lock`: `{"pid": 20077, "since": "2026-12-27
      10:49:17"}`), `JustChat`'s lock was not taken by it, and a second
      start was refused three ways, each with exit 2: `--can-start`,
      `ui.sh --headless` (which made no session) and `robot.main`. Ended
      with SIGTERM, as the watch ends its own: the lock was free at once
      and `--can-start` said yes. The instruction and its lock file were
      removed; its cost-log line and its chat stay.
    - NOT seen live: a look of the watch's held back by somebody else's
      run of `JustChat` (`no chat: 'JustChat' is already running,
      started by somebody else`), and START refused in an interface of
      the owner's. Both are in the tests, and the second is what the
      paid check did through the same program.
  - How to see it without starting anything: `cd ~/robot &&
    .venv/bin/python -m robot.tui --headless --can-start -l JustChat`
    only asks. While a `JustChat` runs it prints the line and ends with
    exit 2; otherwise a note about Convo and exit 0. `cat
    ~/robot-data/locks/JustChat_*.lock` names the program that took the
    lock last, which holds it only while it runs.
- Beside any conversation that listens, since later on 2026-12-27. Told
  that the lock is about `JustChat` alone and that beside a listening
  run of another instruction the watch could still start one, the owner
  wrote: "make the watch hold back beside any listening conversation
  too".
  - What was wrong: all the watch knew of somebody else's conversation
    was the sound in use at the moment of its look (`sound_in_use`: a
    recorder or a player among the processes). A conversation that
    listens has its microphone closed while the robot works on a reply,
    some seconds at every turn, and a look that fell there started
    `JustChat` beside it.
  - A conversation that listens now says so itself, in the record every
    run keeps while it runs (`runs/agent_run_<pid>.json`, which the
    watch already reads for `ending` and `heard`): `"listening": true`
    (`costs.progress_write`, `agent.Agent._listens`). That is Convo on
    and Hands-free on, as the box stands at each write. A single task
    does not count whatever the box says: it opens the microphone only
    if it asks something, and then the sound in use is what the watch
    goes by.
  - The record is there from the run's FIRST MOMENT since that day
    (`Agent.run` writes it once its chat files are made, before any
    call), where it used to be written first when the first call had
    been paid for. A conversation's first reply is seconds away, and
    those are seconds in which no recorder runs either. A record that
    cost nothing leaves no line when its run dies (`_unfinished_line`),
    so nothing changes in the cost log.
  - `watch.listening_elsewhere(runs_dir)`: the first record that says
    `listening`, whose program is not one of the watch's own
    conversations (`chat_programs`), is there (`costs.process_is_robot`,
    which reads `/proc`), and was written in this start of the Pi (the
    boot id, where both are known). `{"instruction": ..., "pid": ...}`,
    or `{}`. Ending or not, such a conversation is under way until its
    record is gone, the goodbye and the remembering included.
  - `look` asks it at a change to person, where a conversation would be
    started, BEFORE it asks whether the sound is in use: `person: no
    chat: 'Zero state chat' is listening (process 1234)`. The state is
    written: the arrival is used up, as it is beside a chat of the
    watch's own, and the next conversation is for whoever comes after a
    look has seen nobody.
  - Why before the sound, and why used up. Most looks find that
    conversation's microphone open. Had the sound been asked first, the
    arrival would have waited (`no chat yet: the microphone in use`,
    nothing written), been used up only by a look that happened to fall
    while the robot was busy with a reply, and otherwise started
    `JustChat` the moment the other conversation had ended, for somebody
    who had just ended one. With the watch's own conversation a "stop"
    while the person stays means quiet until they have been away
    (2026-12-09); this is the same.
  - It is asked for a run of `JustChat` that somebody else started as
    well, where that one listens: its line is then this one. The line of
    the lock (`'JustChat' is already running, started by somebody else`)
    is what a typed `JustChat` of somebody else's gets.
  - `watch.sh status`: `... started for them, but not now: 'Zero state
    chat' is listening (process 1234), and the watch starts none beside
    a conversation that listens.`
  - What it does not do, and the owner was told:
    - The other way round. With the watch's `JustChat` running, a
      listening run of another instruction that somebody starts (or
      autostart brings up) still started: the request was for the watch
      to hold back, and a second `JustChat` was all the lock refused.
      The owner had that closed within the hour: the point after this
      one.
    - The watch's sentences. Where the watch owes "I see nobody so I'll
      stop listening" (it has ended a conversation of its own) it still
      says it at the first look that finds the sound free, whoever
      listens then. Not seen on the Pi's settings, where a conversation
      takes the place of the greeting.
    - The Hands-free box ticked or cleared while a run goes shows in
      the record at its next write (after the next call, or the next
      message heard), not at once. In between, the sound in use is what
      the watch goes by, as it always did.
  - For a session's checks: a conversation with Hands-free on, run in
    the owner's own data folder, keeps the watch from starting the
    owner's conversation while it runs, and uses up the arrival of
    whoever comes into view meanwhile. Give such a check a data folder
    of its own (`ROBOT_DATA_DIR`), which is another `runs` folder.
  - Tests: 6 in `TheConversation` and 4 in `StartingAndEndingIt` here, 6
    in `tests/test_handsfree.py` (`AConversationThatListensSaysSo`), 2
    in `tests/test_agent.py` (the record at a run's first moment, and
    none left by a run that cannot begin), 1 in `tests/test_costs.py`.
    Two older tests that count a run's writes of its record have one
    write more, the first.
  - Tried on the Pi before it was pushed, in a scratch copy with a data
    folder of its own, against the real `/proc` and the real boot id: a
    record that says it listens, under the number of a program whose
    command line names `robot.main`, was found (`{'instruction': 'ZZ
    Listen', 'pid': 21752}`); the same record saying that it does not
    listen, or carrying another start's boot id, was not; nor was it
    once its program had been killed, nor a record under the number of
    a program that is not the robot. The whole suite there: 2,502 tests
    (4 skipped).
  - Deployed at 11:18 (the Pi's suite: 2,502 tests, 4 skipped), nobody
    in view. Then a paid check on Haiku with the deployed code: a
    conversation of the check's own, `ZZ Listen`, started as the watch
    starts its own (`ui.sh -l "ZZ Listen" --headless --session zz2
    --hands-free`), in a tmux and a DATA FOLDER of the check's own, so
    that the owner's watch could not see it, and with `XAI_API_KEY` set
    to nothing, so that it neither opened the microphone nor spoke (no
    recorder and no player ran on the Pi).
    - Its record as soon as it was there: `calls 0, cost 0.0, listening
      True`; after its reply: `calls 1, listening True`.
    - `watch.listening_elsewhere()`: `{'instruction': 'ZZ Listen',
      'pid': 26768}`.
    - `watch.look` itself, in that data folder, with a stand-in for the
      photo and for the detector's answer, `ROBOT_WATCH_FOLLOW=no` (the
      head left alone), `ROBOT_CAMERA_TURN_FILE=none` and the start of a
      conversation only named: `person: no chat: 'ZZ Listen' is
      listening (process 26768) (YOLOE 0.90)`, with the sound free and
      with the microphone said to be in use alike.
    - The conversation ended with SIGTERM: no record left, `{}`, and the
      same two looks again: `person: (the check stops here: it would
      start 'JustChat')` with the sound free, and `person, no chat yet:
      the microphone in use` with it in use. The wait for a sound that
      is nobody's conversation is as it was.
    - The check ran twice: the first time its own look could not import
      the program (a script file in `/tmp` does not have the checkout on
      its path; fed over stdin it has). Both runs' cost-log lines were
      appended to the owner's log, which is the ledger of what was spent
      ($0.0001 and less than that); nothing else of the check is left.
    - NOT seen live: a look of the owner's own watch held back by a
      listening conversation in the owner's data folder. Nobody was in
      view, and a session does not start a listening conversation there
      (the point above).
- Only one conversation listens at a time, since about noon on
  2026-12-27. Told that the watch's holding back left the other way
  round open (a listening conversation started beside the watch's
  `JustChat`), the owner wrote: "refuse a second listening conversation
  too".
  - A second lock in `robot/single.py`, `locks/listening.lock`, the
    same kind as `JustChat`'s (the point on one at a time, above, for
    why a lock). A conversation that listens (Convo on, and Hands-free
    on as it starts) takes it at its start and holds it to its end, the
    goodbye and the remembering included. A second one finds it held and
    does not start, whatever the two instructions and whoever started
    them: the watch, START, `--start`, a headless run, the chat.
  - `single.begin(datadir, name, listens)` is what a run's start asks
    now (`robot.main`, the interface's `Runner`): the instruction's lock
    first (`take`), then the one for listening (`take_listening`). It
    gives a `Run` that holds both, or the reason. A run refused for
    listening gives its instruction's lock up again, so a `JustChat`
    that may not listen does not keep a typed one from starting.
  - Refused: `'JustChat' is already listening (process 19979, since
    2026-12-27 10:48:46), and only one conversation listens at a time:
    this one was not started. It is the watch's conversation: `watch.sh
    show` joins it. Without Hands-free it can start: it is then typed.`
    The holder writes its instruction's name into the lock file with
    its process and the time (`listener`), which is where the name
    comes from.
  - Typed, any conversation starts beside one that listens, and so does
    a single task whatever its Hands-free box says: neither is a
    conversation that listens.
  - The Hands-free box ticked while a run goes. A run's `Run` is handed
    to its console for the run (`console.ear_gate = held.listen`), and
    `Console._open_ear` asks it before the microphone is opened for a
    wait: a run that has the lock listens; one that has not tries for it
    once (one try, so that a wait is not held up) and has it from then
    to its end; while another conversation has it, no ear is opened and
    the person is told once: `Hands-free is not listening: 'JustChat' is
    listening already (process 19979), and only one conversation listens
    at a time. Type instead.` The next wait asks again. So a single task
    that asks something with the box ticked takes the lock for the rest
    of its run as well.
  - `--can-start` asks too (`headless_check(..., hands_free)`), for a
    conversation asked for with `--hands-free`: that is how the watch's
    own start is refused before an interface is made, should its look
    not have held back already.
  - The watch asks the lock first and the records after
    (`watch.listening_now`): whoever has the lock and is not one of its
    own conversations keeps it back, with the line of the point above;
    the records are for a conversation that holds no lock (one begun
    before this was deployed, or where a lock could not be had).
  - What follows for the owner, and they were told. While the watch's
    `JustChat` listens, another conversation that listens is refused:
    "stop" to `JustChat` first (or `watch.sh show`, which joins it), or
    start the other one typed. With autostart on, whichever of the
    watch's conversation and the interface's comes first is the one
    that listens; the other does not start.
  - What it does not do. A box cleared while a run goes leaves that run
    the lock to its end. The watch's own sentence ("I see nobody so
    I'll stop listening") is not held back by it (the point above). A
    conversation that was running when this was deployed holds no lock.
    And where there is no such lock (Windows, or a file that cannot be
    made) nothing is refused.
  - For a session's checks: a conversation with Hands-free on in the
    owner's data folder now also keeps the owner's own conversations
    from starting while it runs. A data folder of its own, as above.
  - Tests: `tests/test_single.py` 36 in all (17 more; 7 of the new ones
    with the real lock, two programs in either order and a `kill -9`
    among them); 4 more in `tests/test_main.py` and 5 in
    `tests/test_tui_app.py` (`OneAtATime`), 1 in
    `tests/test_headless_ui.py`, 2 in `tests/test_handsfree.py`
    (`AtTheChatsPrompt`: the console's question before the microphone
    is opened), 3 in `TheConversation` here.
  - Tried on the Pi before it was pushed, in a scratch copy with a data
    folder, instructions and a tmux of the check's own, no start among
    them that could have run. With another program holding the lock as
    a run of `ZZ First` would: `--can-start -l "ZZ Second" --hands-free`
    said the line and exit 2, `ui.sh --headless --hands-free` the same
    and made no session, and the chat at a terminal of its own
    (`robot.main -l "ZZ Second" --hands-free` in a tmux) ended with the
    error and exit 2. Typed, and a single task with `--hands-free`, were
    not held back. `watch.listening_now` named the holder. The holder
    killed with `kill -9`: nobody listened, and the start was free. The
    whole suite there: 2,534 tests (4 skipped).
  - Deployed at 11:50 (the Pi's suite: 2,534 tests, 4 skipped; 2,498 on
    the desktop, 192 skipped), nobody in view. Then a paid check on
    Haiku with the deployed code, silent and deaf like the one of the
    point above (a data folder and a tmux of its own, `XAI_API_KEY` set
    to nothing; two runs, $0.0001 and less, their lines appended to the
    owner's cost log):
    - `ZZ First` started listening (`ui.sh -l "ZZ First" --headless
      --session zz3 --hands-free`): `listening.lock` held `{"pid":
      33276, "since": "2026-12-27 11:54:12", "instruction": "ZZ
      First"}`.
    - `ZZ Second` started the same way: `'ZZ First' is already listening
      (process 33276, since 2026-12-27 11:54:12), and only one
      conversation listens at a time: this one was not started. ...`,
      exit 2, and no interface made.
    - `ZZ Second` started typed: it ran beside the first (process
      33323). Its Hands-free box ticked while it waited (`tmux send-keys
      M-h` into the check's own interface): its screen showed `[x]
      Hands-free` and `warning: Hands-free is not listening: 'ZZ First'
      is listening already (process ...`, and the lock stayed the
      first's.
    - `ZZ First` ended with SIGTERM: nobody listened. The box of `ZZ
      Second` cleared and ticked again: the lock was its own
      (`'instruction': 'ZZ Second', 'pid': 33323`), and `ZZ First`,
      asked for listening again, was the one refused.
    - Both ended: nobody listening, no record left.
    - NOT seen live: START refused in an interface on the owner's own
      screen, and the owner's own conversations in either order. The
      first is what the headless starts did through the same program.
- The watch ends the chat when the looks have seen nobody for 180
  seconds (60 with YOLOE since 2026-12-10, see "Every ten seconds";
  `END_CHAT_AFTER`; the time of the first such look is in
  `nobody_since.txt` beside the photo, and one look that sees the person
  again starts the count anew). It sends SIGTERM to the interface's
  program (`chat_programs`: `-m robot.tui` with `--headless` and
  `--session watch-HHMMSS` (or the bare `watch` of before), read
  from `/proc`, not the launcher script whose command line has the same
  words). The run is wound down, its cost logged and its chat saved, and
  the interface closes. `watch.sh off` ends it the same way. (SIGTERM
  from a look until 2027-01-01. Since then a look tells it that nobody
  is there, SIGUSR1, and it is remembered before it closes: the last
  two points of this section. `watch.sh off` still sends SIGTERM.)
- Since 2026-12-09 a spoken "bye" in this conversation powers the Pi
  off, as in every other one that listens. The owner's word, once told
  that with autostart off the watch is the only thing that starts with
  the Pi: "make the word bye have the same shutting down effect it used
  to have previously". `start_chat` no longer gives `--no-power-off`;
  the option itself stays in `robot.tui` for any start by hand. What
  these notes say above and below of a "bye" that powers nothing off
  (`ui.sh ... --no-power-off`, the trial with "Bye." through the
  speakers) is how it was on 2026-12-08. A conversation that was
  running when this was deployed keeps the old way until it ends.
  Not tried live by a session: a real power-off ends the session's
  access to the Pi. The command is one word shorter; the power-off
  after a spoken "bye" is the code of "Hands-free", unchanged. Since
  2026-12-10 a spoken "shut down" does the same, here as everywhere (see
  "Hands-free").
- Silence does not end it, and that is the owner's word (2026-12-08,
  offered an end after some minutes without a reply): "No, leave as is.
  I want it to be ready to listen to me for as long as i am at my
  desk!" The conversation listens with no time limit while somebody is
  in view. Do not add a limit unasked.
- `KillMode=process` in `robot-watch.service`: the interface is started
  by a look and must outlast it. systemd then notes "Unit process ...
  remains running after unit stopped" in the journal, once per start.
  That was how it stood until 2026-12-29, and "once per start" was a
  line for each program at each LOOK, with "Found left-over process"
  lines before them. Since that evening the conversation is started in
  a unit of its own and is no longer among the look's processes: the
  point "In a unit of its own" at the end of this section. The setting
  stays, for a start that cannot have such a unit.
- Another instruction: `ROBOT_WATCH_CHAT` in the service's environment
  (set but empty: no conversation). Not set on the Pi.
- Tried on the Pi before it was pushed, in a scratch copy with a tmux
  (`zz-ui`) and a data folder of its own, on a Haiku instruction `ZZ
  Chat`, with the power-off command replaced:
  - Started: top row `Robot watch | ZZ Chat | ...`, bottom line
    "Listening: speak, or type your message  Headless: closes when the
    run ends", and `sound_in_use()` said "the microphone".
  - The speakers said "Bye." (`speaking.say`): the screen showed `you>
    (heard) Bye`, then `robot> Goodbye, ..., I'm ending our conversation
    now. Until we meet again, ...`, the interface closed, and no
    power-off had been asked for.
  - Started again and ended with `end_chat()`: the interface closed
    within seconds, the cost-log line and the saved chat were there,
    `runs/` was empty.
  - Started from a transient systemd service with the unit's settings
    (`systemd-run -p Type=oneshot -p KillMode=process`, the keys through
    `EnvironmentFile`): the service ended, the interface went on and
    listened (an `arecord` of its own), and `end_chat()` closed it.
- A real arrival, the timer's look finding a person and starting
  `JustChat` itself, came that same afternoon, at 15:58 and at 17:24
  (see "State on 2026-11-28" in `docs/claude/state.md`, which has what
  the two conversations cost).
- In a unit of its own, since the evening of 2026-12-29.
  - How it came up. The owner pasted a text into the session, cut off at
    the right edge of a terminal: "Prompt for Claude Code: robot-watch
    leaves processes behind". The robot had written it, in the
    conversation `JustChat_2026-12-29_183635`, into
    `~/robot/docs/claude/robot-watch-cleanup-prompt.md` on the Pi (an
    untracked file in the checkout, with a copy in `~/Desktop`; both
    left where they are). The owner had asked it "Why is the head not
    following me?", it read `journalctl -u robot-watch.service`, took
    the service for one that keeps stopping, then for one that cannot
    clear up after itself, and was asked to write a prompt. What the
    text asked for: that everything a tick started be stopped when the
    tick or the service exits (by running the chat outside the
    service's control group, or by a stop that kills the tmux session);
    that the microphone be checked before recording; that leftover
    recorders be cleared away; a test; and no change to the chat's
    behaviour or to the head's following.
  - What was true. A look is one run of a oneshot service, and the
    conversation it starts stays in that service's control group
    (`KillMode=process` keeps it alive). systemd counts it as the run's
    leftovers: at the end of every look "Unit process N (tmux: server)
    remains running after unit stopped", one line each for the tmux
    server, `chat.sh`, the program and whatever recorder or player runs
    at that moment, and at the start of every look "Found left-over
    process N ... in control group while starting unit. Ignoring." with
    "This usually indicates unclean termination of a previous run, or
    service implementation deficiencies." after each. Read on the Pi 4
    at 18:57, twenty minutes after a start: 206 and 209 such lines among
    the 1,031 of the service's journal. The journal is in memory.
  - What was not. Nothing was left behind: with no conversation running
    there was no recorder, no player, no program of the robot and no
    tmux server, and every one of the 85 runs of the service had ended
    "Deactivated successfully". The text's "leftover arecord keeps the
    microphone busy (Device or resource busy)" is in no record of that
    day: not in the journal of that start and not in the interface's
    log, and in the chat only in the text the robot wrote. (The owner
    was first told "in no record on the Pi", which was too much: of the
    822 saved chats four show a busy microphone, of 2026-11-24, 12-08,
    12-13 and 12-17, the last two with "and was opened again"; none
    since.) Where the robot had it from came out later that evening, in
    its memory: an entry of 2026-12-26, when it had read the same lines
    of systemd's and taken the recorder in them for one left behind. Its
    own check that day, `pgrep -a arecord`, listed nothing. The recorder
    in systemd's lines was the conversation's own ear. And the head had
    followed: a look turns it only when the face
    is more than 3 degrees off the middle (`FOLLOW_DEAD`), so most looks
    say nothing of it; five said `the head stays: the microphone is in
    use`; and from 18:42:50 to 18:43:24 four looks saw nobody (`nobody,
    but heard 7 s ago: the chat goes on`), the owner having stepped out
    of the camera's view, until 18:43:45 found them at pan -54. That
    was when they asked.
  - What was NOT done, and the owner told. Stopping what a tick started
    when the tick ends: the conversation must outlast its look, so that
    is the one thing the text asked for that would have ended the
    chat's behaviour it also said to keep. `KillMode=control-group`,
    for the same reason. A check of the microphone before recording:
    only one conversation listens (`robot/single.py`), and a look holds
    back while the sound is in use. Clearing recorders away: the ear
    ends its own at every wait's end, and none was left.
  - What was built: the text's other way, "run the chat outside the
    service's cgroup". `start_chat` runs the launcher through
    `systemd-run --user --scope --quiet --collect
    --unit=robot-chat-watch-HHMMSS -p TimeoutStopSec=20 -- /bin/sh -c
    '...' sh bash scripts/ui.sh ...` (`watch.in_own_unit`). A scope, not
    a service: the launcher stays the look's own child, so its output
    and its exit code are read as ever and its user, folder and
    environment are the look's; only the place where systemd keeps it,
    and what it starts, is another: the user's own systemd
    (`user@1000.service`), `app.slice`. The scope lasts as long as
    anything in it does and is gone with the tmux server.
  - The shell in between says `robot-watch: in a unit of its own` and
    then becomes the launcher (`exec "$@"`). `_launch` goes by that
    line: with it, the launcher ran in its unit, and what it said and
    how it ended are passed on (a refusal is a refusal, a launcher that
    hangs is not started again); without it the unit could not be made,
    nothing of the launcher has run, and it is run as the look's own
    child, the way it was. The look's line then says so: `started the
    chat 'JustChat', without a unit of its own (Failed to connect to
    user scope bus via local transport: No such file or directory)`.
  - When there is such a unit (`watch.unit_runtime`): `systemd-run` is
    there, the user's runtime folder is (`/run/user/1000`: their systemd
    runs), and the user lingers (a file of their name in
    `/var/lib/systemd/linger`). Lingering is asked for because a user's
    systemd that ends with their last login would take the conversation
    with it; `grobliro` lingers on the Pi (who set that is not in these
    notes). A line `ROBOT_WATCH_OWN_UNIT=no` in `~/robot/.env` starts
    the conversation the old way, and says nothing of it in the line.
  - `XDG_RUNTIME_DIR` is how `systemd-run` finds the user's systemd. A
    look's service has none, so it is named for that one command, and
    the shell takes it out again before the launcher: the conversation
    has the environment it always had. Nothing runs as root, and
    nothing of the Pi's units changed: `deploy.sh` writes the same two
    files.
  - What it changes for whoever looks. `systemctl status
    robot-watch.service` and its journal have the looks alone.
    `systemctl --user status 'robot-chat-*'` shows the conversation with
    everything in it (the tmux server, `chat.sh`, the program, its
    recorder or player), and `systemctl --user stop
    robot-chat-watch-HHMMSS.scope` ends all of that at once: SIGTERM to
    each, and the kill after 20 seconds for what is still there. The
    watch itself ends a conversation as it always did (`end_chat`,
    SIGTERM to the program; SIGUSR1 since 2027-01-01, the last point of
    this section). A unit that will not stop holds a shutdown
    of the Pi up for those 20 seconds at the most.
  - What it does not do. A tmux server that is already running on the
    socket takes the new session, wherever it lives: with the owner's
    interface open, the conversation is that server's child, in the
    owner's login, as before, and its own unit is empty and gone at
    once. And the other way round: an interface the owner opens while a
    conversation runs is a session of the conversation's server, and
    lives in the conversation's unit until it is quit.
  - Tests: `AUnitOfItsOwn` in `tests/test_watch.py` (16: the command
    and its environment, a refusal in the unit, the mark read past, the
    three ways back to the old start and the line's words, a launcher
    that hangs, and when there is a unit at all), and one more in
    `StartingAndEndingIt`, whose tests are held to the old start. No
    test reaches systemd: `unit_runtime` or `subprocess.run` is a
    stand-in in each. Eighteen faults were put into a scratch copy on
    purpose, one at a time: each was noticed. 2,657 tests on the desktop
    (193 skipped), 2,693 in a scratch copy on the Pi 4 (4 skipped).
  - Tried on the Pi before the push, three times: a copy of the watch's
    unit, word for word but for what it runs (`zz-watch.service` in
    `/run/systemd/system`, the keys through `EnvironmentFile`), whose
    first start calls the real `start_chat` and whose later starts do
    nothing, as looks that find the person still there. A conversation
    of the check's own on Haiku, in a data folder and a tmux of its own,
    named `zzw-HHMMSS` (not a name the owner's watch takes for its own),
    its speech played to ALSA's `null`, the lights none, the power-off a
    stand-in. In the first two the microphone was really opened, for the
    seconds of one wait.

    | | The code as deployed | The change | The change, no user's systemd to be found |
    |---|---|---|---|
    | The look's line | `started the chat 'ZZ Unit'` | the same | `..., without a unit of its own (Failed to connect to user scope bus ...)` |
    | "remains running" after the first start | 3 | 0 | 3 |
    | "Found left-over process" at the next start, the conversation listening | 4 (the recorder among them) | 0 | 3 (no recorder: no speech key) |
    | `systemctl status` of the service | its `CGroup` lists the four | no `CGroup` at all | lists the three |
    | Where the programs are | `/system.slice/zz-watch.service` | `.../user@1000.service/app.slice/robot-chat-zzw-192008.scope` | as deployed |
    | The service told to stop meanwhile | the conversation goes on | the same | the same |
    | Ended as the watch ends one | no program, no recorder, no tmux server, the group empty | the same, and the unit gone | as deployed |
    | A start after that | clean | clean | clean |

    Under a cent together; the lines of the three conversations were
    appended to the owner's cost log. `runs` was empty before each (the
    check stops otherwise), the watch on, nobody in view. Cleared away
    after each: the unit's file and a `daemon-reload`, the tmux server,
    the folder.
  - For a check that calls the real `start_chat`: it makes a unit in the
    owner's own systemd, and a conversation whose interface is named
    `watch-HHMMSS` is one the owner's watch takes for its own
    (`chat_sessions` reads the processes): it would hold back for it,
    and end it after a minute of nobody. Give `watch.CHAT_SESSION`
    another word for the check.
  - Deployed at 19:38 (`360d68c`), with no run in progress and nobody in
    view. In the checkout: the 297 tests of the watch, the locks, the
    launchers, the headless interface and autostart pass, and
    `watch.unit_runtime`, asked with the environment a look's service
    has, says `('/run/user/1000', '')`. The trial once more with the
    deployed code, without sound (no speech key): the look's line
    `started the chat 'ZZ Unit'`, neither of systemd's lines, the
    conversation's three programs in `robot-chat-zzw-194001.scope`,
    going on when the service was told to stop, and nothing left when
    it was ended. What the unit adds to a start: 0.02 to 0.05 s
    (`systemd-run` around a command that does nothing, five times). The
    scratch copy is gone.
  - Seen with the owner's own watch that evening. Nobody came into view
    for an hour after the deploy. At 20:45:45: `person: started the chat
    'JustChat' (YOLOE 0.85); the head turned to pan -22, tilt +38`, with
    no word of a missing unit. Read at 20:56, ten minutes into that
    conversation (20 calls, listening, the green light on): the unit
    `robot-chat-watch-204545.scope` under `user@1000.service`,
    `app.slice`, holding the tmux server, `chat.sh`, the program and its
    `arecord`; `systemctl status robot-watch.service` with the look of
    that moment alone in its `CGroup` (`robot.watch tick` and
    `robot.yoloe`); and the service's journal since the deploy, 279
    lines of the looks by then, with neither of systemd's two, where the
    code before had written some ten at every look of a conversation.
  - And after a start of the Pi, on 2026-12-30 (the owner's "bye" at
    16:31, the Pi on again at about 18:01): the user's own systemd was
    up before the first look, and the conversation the second look
    started, at 18:02:01, some 40 s after the start, has its unit
    (`robot-chat-watch-180200.scope`: the tmux server, `chat.sh`, the
    program, its `arecord`). Read at 18:05, the conversation at its
    eighth call: the journal of that start with 34 lines of the looks
    and neither of systemd's, and `robot-watch.service` `inactive
    (dead)` with no `CGroup`.
  - The robot's memory had what it told the owner that evening, that
    the chat "is left running in its group" and that this was the fault
    to fix, and since 2026-12-26 that the watch's service "leaves
    arecord running when it stops". The owner, told of it: "Correct the
    memory". Done at 20:57:52, between two of the owner's conversations:
    see "Memory", "A second correction by a session". The robot's text
    for Claude Code is still where the robot put it, in the Pi's
    checkout and in `~/Desktop`.
- One that is being remembered is left to finish (2027-01-01, at the
  owner's word: "I recommend letting the remembering finish before the
  watch closes the conversation; plan it", the session's own sentence
  given back, and after the plan "implement/finish all the plans you
  gave").
  - What was so. `look` ended its conversation once nobody had been
    seen or heard for a minute (three with the API's looks), whatever
    it was doing. One the person has ended themselves is only finishing
    by then (its goodbye, its remembering: `chat_ending`), and the
    SIGTERM of `end_chat` stopped the call that was under way, which
    was paid for and left nothing. Found by reading, on the day the
    memory's budgets were doubled: a shortening takes about a minute
    and a half at those, longer than the watch's minute (see "Memory",
    "The budgets doubled a third time").
  - Shown on the Pi before anything was changed, with the code as
    deployed: a headless interface of the check's own, started under a
    pseudo-terminal from a script fed over stdin (no tmux, so no socket
    of the owner's), in a data folder of its own, named `zzw-123456`,
    the speech key set to nothing, an instruction on Haiku with every
    tool blocked and memory on. Typed: one sentence, then "stop". At
    the line "Remembering this conversation..." the script sent
    SIGTERM: "warning: The conversation was not put into memory: it was
    stopped. The next start tries again.", the program gone a second
    later, the run noted for a later start, the memory empty. The same
    signal to one that waits for a reply: "Conversation ended." and
    "This conversation will be remembered at the next start", as the
    notes have it; its start had first remembered the one before. Half
    a cent, in the check's own cost log, removed with its folder.
  - Since then `look` sends a conversation that is finishing no signal:
    its headless interface closes by itself when the run is over. That
    covers the goodbye before a power-off as well. It has
    `FINISH_GRACE`, 300 s, counted from the first look that finds it
    finishing (`finishing_since.txt` beside the photo, kept as
    `nobody_since.txt` is). One that has not finished by then is taken
    for stuck and ended as before, since it holds the place of the one
    conversation that listens: `; ended the chat: still finishing after
    5 min`, and no sentence owed.
  - Somebody who comes into view while it finishes: `person, no chat
    yet: the last one is still finishing`, with the state NOT written,
    so the first look after it has gone starts theirs. Until then the
    line was `person: the chat is still running` and the arrival was
    used up: they had to leave and come again.
  - `tests/test_watch.py`, 204 tests (3 more: left to finish at the
    minute, the five minutes counted from when it was found finishing
    and not from when the camera lost them, back while it finishes; and
    three changed with them). All of it is in `look`, which the tests
    drive with stand-ins on every machine.
- What the watch ends is remembered then and there (2027-01-01, the
  second step of the same plan: the session's addition, marked as one
  in the plan, which the owner let stand).
  - What was so. `end_chat` closed the program: SIGTERM, "the way STOP
    and Quit would". A program that is being closed sends nothing more,
    so the conversation ended with "This conversation will be remembered
    at the next start", and the next conversation did that first, before
    its greeting: some five seconds, and about a minute when a
    shortening of the memory was due (seen on 2026-12-27; a minute and a
    half at the budgets of 2027-01-01). The call's cost went on the next
    run's line.
  - Since then a look tells its conversation that nobody is there:
    SIGUSR1 (`watch.GONE_SIGNAL`, `end_chat(gently=True)`).
    `console.Interrupts` turns it into `gone`: what is running is
    abandoned as on Ctrl-C (a reply, a sentence being spoken, a tool),
    and `Console.ask` gives None from then on, so the conversation ends
    where it waits for its next message. `Agent._next_convo_message`
    writes `ending` into the run's record at once, "nobody was there any
    more" (`agent.GONE`), and the run is wound down as after any
    conversation: "Conversation ended.", "Remembering this
    conversation...", "Remembered, by ...", a shortening when one is
    due, its cost on its own line, its chat saved. The headless
    interface then closes by itself. No goodbye: nobody is there to
    hear one. It is no stop: `interrupts.stop` stays clear.
  - Only a program that takes the word is sent it. Without a handler
    SIGUSR1 ends a program on the spot, with nothing wound down, and an
    interface that was started before this was deployed has none. So
    `watch.catches` asks the kernel first (`SigCgt` in
    `/proc/PID/status`, one bit a signal), and any other program gets
    SIGTERM, as before.
  - From that look on it is a conversation that is finishing, which the
    looks leave alone (the point above), for the same five minutes. A
    note beside the photo, `chat_asked.txt`, says that it was told: one
    that still listens at a later look did not take the word and is
    closed with SIGTERM (`; ended the chat plainly, as it went on:
    nobody for 1 min`). The note goes when no conversation runs.
  - The word abandons nothing once a conversation is over
    (`Interrupts.over`, set by `Agent._ended_by_person` and at the
    start of `_end_run`, cleared when a run begins): a person who says
    "stop" in the moment the look sends it has their conversation
    remembered all the same.
  - What stays: a stop is still a stop. Quit, a hang-up, SIGTERM and
    `watch.sh off` close the program, and it is remembered at the next
    start. Told that nobody is there and then closed, the stop holds.
    The sentence "I see nobody so I'll stop listening" is said when it
    was before; the conversation may still be being remembered then.
    The busy light is on for that remembering, as after any
    conversation that ends (see "Hands-free", "The busy light").
  - One more arrival that was used up. A person seen again after the
    watch had ended their conversation and before it could say so (the
    note `chat_ended.txt` still there) was `person, as before`, with no
    conversation, until they left and came again: nothing had been
    written down of their going. Now that look writes it down, and
    their return is an arrival: `person: started the chat 'JustChat'`,
    or `person, no chat yet: the last one is still finishing` and the
    start at the first look after it has gone.
  - Tests, on every machine: `test_watch` 210 (the word and what
    follows it in `look`, one that does not take it, the five minutes,
    back while it is remembered, what the kernel says of a program,
    which signal `end_chat` sends), `test_console` (the flag, a wait
    that ends with no reply, a conversation that is over, a handler for
    every signal), `test_memory` (told so while it waits and in the
    middle of a reply: remembered, with the record saying so during the
    call; a remembering under way is not cut; a stop after it still
    leaves it for the next start) and `test_tui_app` (the reply box,
    and the run after such a one). 2,677 tests on the desktop (193
    skipped), 17 more than after the first step.
  - Tried on the Pi before the push, in a scratch copy: 2,713 tests (4
    skipped). Then with real signals, by the script of the point above
    (a headless interface of its own under a pseudo-terminal, typed
    replies, Haiku, a data folder of its own, no sound), each case a
    conversation of two messages:

    | What it was sent | What its chat then said | Gone after |
    |---|---|---|
    | SIGUSR1 while it waited | "Conversation ended.", "Remembering this conversation...", "Remembered, by claude-sonnet-5-6" | 2.9 s |
    | SIGUSR1 two seconds into a long reply | "(stopped)", then the same three | 4.3 s |
    | SIGUSR1 as its remembering began, after a typed "stop" | "Remembered, by ...": not cut | 2.8 s |
    | SIGTERM while it waited | "This conversation will be remembered at the next start.", as ever | 1.0 s |
    | `watch.end_chat(gently=True)`, the real one, with `CHAT_SESSION` another word | the watch found it, "takes the word: True"; ended and remembered | 2.6 s |
    | The same call at an interface on the code as deployed | "takes the word: False": SIGTERM, "remembered at the next start" | 1.0 s |

    In each of the first three and the fifth the record said "nobody
    was there any more" (or the person's "stop") while the call was
    made, nothing was left noted for a later start, and the memory held
    what had been said. Three cents, in the check's own cost log.
  - Deployed at 09:47 (`fde2377`), with no run in progress and no
    interface running, so none was left on the code before. All 2,713
    tests pass in the checkout (4 skipped, 93 s). The trial once more
    with the deployed code, a cent: the watch's real call found the
    check's interface, "takes the word: True", and it was remembered
    and gone 2.9 s later; told so two seconds into a long reply,
    "(stopped)", remembered, gone after 3.6 s. The scratch copy is
    gone.
  - Not seen yet: a conversation of the owner's that the watch ends.
    Its chat's last lines will read "Conversation ended.", "Remembering
    this conversation...", "Remembered, by ...", where they read "This
    conversation will be remembered at the next start"; the look's
    line stays `; ended the chat: nobody for 1 min`; and the next
    conversation will begin without "Remembering an earlier
    conversation first...".

## The sentences as sound files

- Since the evening of 2026-12-08, at the owner's question ("can't it
  just play precreated wav files") and word ("Do it"): `watch._say` no
  longer has xAI make the sentence every time. Each sentence is made
  ONCE (`speaking.synthesize`, the voice and speed in use), kept as
  `~/robot-data/watch_speech/<hash of the text>_<voice>_<speed>.wav`,
  and played from that file from then on (`speaking.play`).
- The voice and the speed are in the file's name: after a change of
  either (`voice_settings`) the file is not there, the sentence is made
  anew once, and the same sentence's older file is removed. A file that
  is no sound file is made again.
- So xAI is needed for the first saying only. If it cannot be reached
  then, the sentence is not said and the next look tries again, as
  before; afterwards the watch speaks with no network to xAI at all.
- What it saves: about half a second per sentence (1.9 s the first time
  against 1.4 s from the file for "I see nobody", 2.5 against 2.0 for
  the greeting, playing included) and a fraction of a cent. The wait
  that is felt is the look itself, up to a minute and then about nine
  seconds, which this does not change. The owner was told so. (With
  YOLOE: up to twenty seconds since 2026-12-11, and then about four.)
- Tried on the Pi from a scratch copy with the real data folder, so the
  two files are there, in the voice in use that day.

## What it leaves behind

- With the API's looks the cost log gets a line per look, 1,440 a day.
  They stay. A look with YOLOE (see "Looking with YOLOE") writes none, and
  no saved chat; neither does a tick that is no look.
- Saved chats: the watch removes its own, all but those of the newest 60
  looks (`prune_chats`, by the exact name `Watch_DATE_TIME`). Without that
  it is 2,880 files a day in `saved_chats`.
- Each look prints one line, which the timer's service puts in the
  journal (`journalctl -u robot-watch`; in memory, gone at a restart), and
  `status` shows the last one (`last.txt` beside the photo). A tick that
  is no look prints nothing and leaves `last.txt` as it was. Since
  2026-12-25 a tick is up to three looks while somebody is in view, each
  with its line, and a line ends with what the head was turned to.
- Beside the photo, in `/tmp/robot-watch` (gone at a restart):
  `last.txt`; `nobody_since.txt`, the time of the first look of a run of
  looks that saw nobody (the count to the end of a conversation, and to
  the head's going back to its home); `person_seen.txt`, the time
  of the last look that saw a person (the looks stay quick for twenty
  seconds after it; and where it is missing, no look of this start has
  seen anybody); `head_placed.txt`, there once a look has set the head
  since the Pi started, with that start's name in it (see "The head
  follows", the point of 2026-12-29);
  `chat_ended.txt`, there while the watch has ended a conversation for
  nobody and not yet said its sentence; and with the API's looks the
  run's `extra.txt` and `result.json`.
- A look that failed (no photo, no network, no clear answer, speech that
  could not be made) ends with exit code 1 and changes nothing: the next
  look tries again (the next minute with the API's looks, the next tick
  with YOLOE's).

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
- Since 2026-12-09 the default is 640 x 360, at the owner's word ("halve
  the photo size to 640x360"), after the cost log's figures for the first
  day were put before them: 747 looks 15 cents, 8 runs of `JustChat` 84
  cents. `ROBOT_WATCH_SIZE=1280x720` in the service brings the larger
  one back. Where these notes say 1280 x 720 of a look, that is how it
  was until then.
- Where the two settings go: `ROBOT_WATCH_SIZE` and `ROBOT_WATCH_CHAT`
  are read by every look from `~/robot/.env` as well (`main` loads it
  before the look; checked on the Pi on 2026-12-09 with a file of the
  same form), so no change to the service is needed, and that is what
  the README names. `watch.sh status` at first did not load the file
  and named `JustChat` whatever was set there; since later that day
  `main` loads it for every action, at the owner's word. The README
  was reviewed against the code and the Pi that day, at the owner's
  word.
- From the cost log at 05:28 on 2026-12-09, as the owner was told: the
  first 25 looks at 640 x 360 cost 0.25 cents together (426 tokens of
  picture each; the log rounds a look to 0.0001 dollars), so a day is
  about 15 cents. The 1,050 looks at 1280 x 720 before them cost 21
  cents. The ten runs of `JustChat` of the two days cost 1.21 dollars:
  6.7 to 25 cents each, about 12 on average. (A session first gave
  "15 to 141 calls" here and told the owner so: wrong, that field of
  the cost log is the seconds the run worked. The calls are the field
  after the instruction's name.) The log
  does not say who started a run: some may have been the owner's by
  hand. The conversations, not the looks, are the larger part.
- What a long conversation is made of, read from the saved chat of the
  dearest so far (`JustChat` on Sonnet, 06:41 to 07:19 on 2026-12-09,
  64 cents; the owner asked why): 52 spoken messages and 112 calls,
  two per message, since the instruction has every reply said with
  `speak` and then given as text. By kind of token: 33 cents for
  reading the cache (3.3 million tokens: every call rereads the fixed
  part and the conversation so far, 19,300 tokens at the first call
  and 41,200 at the last), 17 cents for writing it (4.8 the first
  call, 6.9 one call after a pause of over five minutes, which wrote
  27,600 tokens anew), 10 cents of output, 3.5 cents for the goodbye
  and the remembering. About 1.2 cents a message. Nothing ran away:
  no noise taken for speech, no loop.
- From the cost log at 09:05 on 2026-12-09, as the owner was told,
  after the replies of a hands-free conversation became one call each
  (see "The program says the replies" in `docs/claude/handsfree.md`):
  the four runs of `JustChat` since then cost 6.0 to 7.0 cents, 6.6 on
  average, against 15 on average for the 17 before. All four were
  short (0 to 4 spoken messages), so that is nearly all the fixed
  cost of a start: 4.8 cents for the first call (19,000 tokens written
  to the cache) and about 0.7 for the remembering. A further reply is
  about a quarter of a cent early on. A long conversation has not been
  measured under the new code; the 64-cent one was estimated to the
  owner at about 40. Looks at 640 x 360: 240 for 2.4 cents. The day so
  far: 8.4 cents of looks, 1.99 dollars for 13 runs of `JustChat`.
  The start is now the larger part, and the watch pays it at every
  arrival; a smaller fixed part for `JustChat` (fewer tools, skills on
  demand) was offered to the owner and not asked for.
- xAI is paid only for a sentence that is spoken, a fraction of a cent.

## What the first two days cost

Read at about 05:45 on 2026-12-10, with the watch on since 11:26 on
2026-12-08, from the cost log, the saved chats, the journal since that
morning's start of the Pi, and free token counts (`count_tokens`). Put
before the owner the same morning; nothing was changed.

- Looks: 2,098, 34 cents in all. 1,050 at 1280 x 720 (until 05:03 on
  the 9th), 0.022 cents each; 1,044 at 640 x 360 since, 0.0107 cents
  each, 15.4 cents for a day of 1,440. Four had a cold cache (the first
  of all, two after the Pi had been off, and one cut off after its
  first call at 06:40 on the 9th, logged as `unfinished@call1`).
- A look at 640 x 360, in money: half is a cache WRITE of 426 tokens
  that nothing reads again (the photo, which is 302 tokens by
  `count_tokens`, with the first call's `view_image` call, written by
  the second call's cache marker), a third is the 70 tokens of output
  (mostly that `view_image` call), a sixth is reading the 894 tokens of
  prompt and tool twice. Where these notes say above that a 640 x 360
  photo is 426 tokens, that is the photo with the tool call. Of the
  894, the prompt is about 230 tokens and `view_image` (its definition
  and what the API adds for tools) about 590. A look in one call, the
  photo sent with the first message and no tool, counted 533 tokens of
  plain input (the prompt alone is under the 512 that Haiku 5.5 caches
  at least, and a cached photo is never read again). That would save
  about half of what a look costs, 7 cents a day, if the request has no
  cache marker (a third with the marker this program sets). Images in a
  first message are not in the program (see "Pictures").
- Conversations: 27 runs of `JustChat` from 15:58 on the 8th to 20:57 on
  the 9th, $3.39 (8 runs for 84 cents on the 8th, 19 for $2.55 on the
  9th): 91 % of what the watch cost. Nearly all began 13 to 25 seconds
  past a minute, when a look starts one. Twelve ended at a look's
  second (the watch ended them), the rest by the person or a stop of
  the Pi.
- Of the $3.39, $2.99 were the conversations' own calls and $0.39 the
  remembering (Sonnet). A conversation the watch ends is remembered at
  the next start with memory on (no call is made while the program is
  being closed), so that cost is on the NEXT run's line (so it was
  until 2027-01-01: since then the watch does not close it, and it is
  remembered at once, on its own line). `JustChat` has
  a memory of its own (`memory_name` JustChat), and the keeper writes it
  out whole each time: it grew from about 300 words to about 600 in the
  day before, with remembering at a cent to three and a half; at the
  budget of 6,000 words the output alone would be some 8 cents a
  conversation.
- The start is most of a short conversation: the first call writes
  19,000 to 25,600 tokens to the cache, 4.7 to 6.4 cents. What they are,
  counted on the 10th: the first message 59, `JustChat`'s system prompt
  5,170, the memory's block (memory, diary, the run's paragraph) 2,500,
  the 15 tools 7,708, and web search about 5,600 by difference
  (`count_tokens` refuses server tools; the first call of the 20:57
  conversation took 21,108 in all). Of the tools, `manage_instructions`
  1,549, `run_instruction` 928, `manage_skills` 766,
  `manage_system_prompts` 735 and `manage_memories` 610 (4,588
  together), `speak` 526, `run_shell_command` 410, the other eight
  1,898. Thinking adds nothing to the input.
- A start less than five minutes after the last call of the
  conversation before shares its cache: twice (20:27 on the 8th, 07:24
  on the 9th) the first call read 18,500 to 22,200 tokens and cost under
  a cent. A pause of over five minutes
  inside a conversation rewrote 25,800 to 28,300 tokens (6.5 to 7
  cents), three times in the 27.
- Under the one-call replies (the ten runs from 08:07 on the 9th): 81
  cents, 8.1 cents an arrival, 69 spoken messages, 1.2 cents a message
  with the start. The longest, 20:57 to 21:14, 34 spoken messages in 17
  minutes, cost 16.5 cents (the estimate above, for 52 messages, was
  about 40). Six of the 27 heard nothing or one thing (39 cents
  together).
- xAI, which is not in the cost log: those ten runs said 6,289
  characters, 9.4 cents at the program's figure ($15 a million
  characters), 12 % on top of their Anthropic cost. What was heard (69
  messages of a few seconds) is under a cent.
- The levers, as put before the owner (theirs to choose; none taken):
  `JustChat` on Haiku 5.5, a twentieth of Sonnet 5.5's price a token;
  `JustChat` without Meta and without web search, about 10,000 of the
  21,000 tokens of a start (2.5 cents each, and a tenth of a cent on
  every later call), a setting in the editor; a cache life of an hour
  for the fixed part (a write then costs twice the input price, not
  1.25 times): of the 19 arrivals of the 9th, 15 came 8 to 43 minutes
  after the one before and would have read it, about a fifth of that
  day's `JustChat` (a change to `api.py`, and to `costs.py`, which
  prices every write at 1.25 times). The looks are about a tenth of the
  whole.
- The machine: a look takes 9.5 s (8.2 to 10.1) and 5.4 s of processor
  time, mostly loading the SDK: 9 % of one core of the four. 50.6
  degrees and `get_throttled` 0x0 at 05:35, with a conversation
  running.
- The network, sampled from 05:51 to 05:55 on the 10th (the Wi-Fi's
  byte counters in the 30 s around each of four looks, against the 30 s
  after it): a look sends about 55 KB (the photo, 31.5 KB that minute,
  goes as base64 in the second request) and receives some 10 to 15 KB;
  between looks the Pi sent 300 bytes. So some 80 MB up and 20 MB down a
  day, about 3 GB a month, which counts where the data is paid for. The
  conversation running then sent 750 KB in one of its 30 s (not looked
  into: speech to xAI, most likely).
- Found on the way, not the watch's own: the cost log has four holes of
  112 or 113 NUL bytes, where the Pi stopped without a clean shutdown
  (22:14 on the 8th; 06:03, 06:17 and 18:19 on the 9th): the owner had
  pulled its power, as they said when asked. The line
  written just before, each time a look's, is lost. The one at 18:19
  stopped a conversation at its 16th call (logged later as
  `unfinished@call16`), and the Pi was then off for a while (the next
  look found the cache cold).
  The clean power-off at 22:04 on the 9th left no hole. And a temp file
  of a progress record, `agent_run_4759.json.rdlu4fxv.tmp`, has been in
  `runs/` since that look was cut off at 06:40:08 on the 9th: the
  clean-up at start-up takes only `agent_run_<pid>.json`, so `runs/` is
  not empty while it is there. A check that goes by an empty `runs/`
  looks at the names. Removed later that day at the owner's word, its
  process gone and the file from before the Pi's start; `runs/` was
  empty after it. Later that day, at the owner's word, the clean-up at
  start-up learnt to remove such a file once its process is gone (see
  "Cost, chats, records" in `docs/claude/agent.md`).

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
  wall. The prompt says such a person does not count. YOLOE has no such
  prompt and counts them, as far as it finds them.
- A dark room: the prompt says NOBODY.
- Of the head's following (2026-12-25):
  - Whether the place judged to be the face is the face. No session has
    looked at a photo with a person in it; the looks' own figures say
    only that the judged place comes to the middle and stays there.
  - A photo that is not 16:9 (`ROBOT_WATCH_SIZE`): the angles are counted
    from the photo's width and 51.6 degrees across.
  - How a model that looks for a head, a face or glasses would do here.
    None was made, and the owner decided against it for now.
  - A servo taken for speech by a robot that listens. No sign of it in
    the first hour; the ear's microphone is closed for each turn.
  - Days of it: the tape under the kit, the servos' wear, the Pi's
    warmth with somebody in view for hours (50 degrees after minutes).
