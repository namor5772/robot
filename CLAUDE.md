# CLAUDE.md

This repo is the Anthropic-API agent "brain" of a small robot: a terminal
port of the owner's MyAgent harness (see "Where it comes from"). It is
developed on the owner's two Windows PCs and runs on a Raspberry Pi. It
has two faces: the line-by-line chat (`python -m robot.main`) and a
windowed interface drawn with curses (`python -m robot.tui`). The robot
sees (a webcam, `view_image`), hears speech and talks (`microphone_listen`
and `speak`, through xAI's speech services), can listen hands-free,
remembers from one run to the next, looks things up in its earlier
conversations (`search_chats`), and turns the head its webcam sits on
(`move_head`). In a hands-free conversation it is told whose voice a
message was taken for and how it was spoken (`<heard .../>`). A watch looks through the camera, starts a conversation
with whoever comes into view and turns the head to them. The robot can
start with the Pi, and can run an instruction in an interface nobody
watches (`ui.sh --headless`).

## Where the rest is

This file holds what every session needs: the rules, the workflow and the
layout. The detail and the history of each topic are in `docs/claude/`:
what was measured, what was tried and how, what failed and why, and the
owner's decisions. Read a topic's file BEFORE working on that topic. A
reference such as (see "Hearing") names a section, and this list says
which file has it.

- `hardware.md`: "Target device" in full: the three boards, temperature
  and throttling, the supply's voltage, the swap, the SD card, its backup
  image and how a card is copied and enlarged, the Pi's own screen and
  keyboard (and a console that shows `[exited]`). "The header's pins". At
  its end a planned change, running from a battery (not built).
- `testing.md`: "Running and testing: the details": the suite in parts
  side by side (a third to a half of the time), the three kinds of
  test of the windowed interface and how to drive it by hand, PowerShell
  on the desktop, detached jobs on the Pi, `pgrep -f` over ssh, a scratch
  copy for unfinished work, a race on Windows. "More about checks" (which
  part of the sound a check uses, timing a start, a copy of one of the
  Pi's units, waiting for the owner's run to end). "Behind the rules":
  what happened behind the rules of "Running and testing".
- `state.md`: "State on 2026-11-18" and "State on 2026-11-28": the
  instructions and the skills on the Pi, the test count, and a point for
  each day of work.
- `wifi.md`: "Getting back on the Wi-Fi": NetworkManager, the
  `robot-wifi` service, the saved networks, power saving, the Pi's clock.
- `terminal.md`: "The scripts by name", "When the SSH connection drops",
  "Terminal answers that reach the prompt": tmux, `chat.sh` and `ui.sh`,
  which sessions there are on which tmux and where systemd keeps a tmux
  server, `escape-time`.
- `agent.md`: "How the agent works": "A run", "The system prompt",
  "Tools" (and "Web fetch"), "Input, output and Ctrl-C", "The request",
  "Cost, chats, records", "Meta tools and child runs" (the memory rule
  for child runs, and a child's window, `show_window`).
- `interface.md`: "The windowed interface": "A run and the screen", "The
  screen and the keys", "The windows", "Starting by itself" (the
  autostart, and how to tell which code a running interface has), "A
  headless interface", "Several screens, several interfaces".
- `memory.md`: "Memory": the files, waking and falling asleep, named
  memories, the Memories window, `manage_memories`, a diary entry's one
  heading, a memory's two budgets, and how a session corrects a memory's
  text at the owner's word.
- `recall.md`: "Finding earlier conversations": `robot/recall.py`, the
  search of the saved chats by word and by meaning, its small model and
  its index, `search_chats`, the trial's figures, and what of
  Anthropic's own was looked at and not taken.
- `prompts.md`: "System prompts": an instruction's own system prompt, the
  files, the System Prompts window, `manage_system_prompts`.
- `pictures.md`: "Pictures" (`view_image`, `scripts/pi_photo.py`), "The
  webcam", "Editing a picture".
- `hearing.md`: "Hearing": `microphone_listen`, xAI's speech to text.
- `speaking.md`: "Speaking": `speak`, `voice_settings`, xAI's text to
  speech.
- `sound.md`: "Sound": recording and playing files, the `record-sound`
  and `play-sound` skills, `scripts/pi_sound.py`, the amplifier and its
  speaker, the silence service, the volume.
- `handsfree.md`: "Hands-free": the segmenter, the ear (and how it starts
  a recorder again), the spoken goodbye and the power-off, the replies
  the program says, "The listening light", "The busy light".
- `voices.md`: "Voices": the line in front of a spoken message that says
  whose voice it was taken for and how it was spoken (`voicetag.py`), the
  pace, pauses and loudness behind it (`manner.py`), the speaker model and
  the voices kept (`voiceprint.py`, `voiceprint.sh`), what was measured,
  and what was not built.
- `head.md`: "The head": the servos and their board, the wiring and the
  power, `robot/head.py`, `scripts/head.sh`, the tuning of both servos
  through the webcam's own pictures ("Fixed to the base, and tuned
  again": the method and the figures), "The measuring program". "Owed on
  the Pi" there comes first. At its end a planned change, a laser
  distance sensor on the head (not built).
- `watch.md`: "The watch": `watch.sh` and its timer, the API's
  instruction `Watch`, "Looking with YOLOE", "Every ten seconds", "Every
  twenty seconds", "The camera's turn" (on a Pi 3 a photo ends the
  microphone's recording), "The head follows", "The conversation with
  whoever comes into view" (one at a time, the unit of its own it runs
  in, and how the watch ends it), "What the first two days cost".
- `layout.md`: "Layout": what each module and each script is.
- `origin.md`: "Where it comes from": which of MyAgent's files became
  which module, what was left out on purpose.
- `pcs.md`: "The two PCs: the details": how a PC was set up for the Pi,
  working a session from the other PC, why Git Bash does not work on the
  desktop, a push from the desktop that is refused at the first try.
- `docs/rgb-led-plan.md` (not in `docs/claude/`): a plan for an RGB LED on
  the header's pins, wiring and code, saved for the owner (not built).
- `docs/speech-tagging-research.md` (not in `docs/claude/` either): the
  research of 2027-01-02 on telling who speaks and how, from xAI, other
  services or the Pi itself, with its sources. Saved for the owner; what
  was built from it is in `voices.md`.

Keeping it that way:

- What is new about a topic (a measurement, a check and its cost, a
  decision of the owner's) goes into that topic's file, in the same commit
  as the change. A new topic gets a file of its own and a line in the list
  above.
- This file gets a line only for a rule that every session must know
  without having looked anything up: something that must not be done, or
  that must always be done. What happened, and when, goes into the
  topic's file: a date stands here only where a rule or a decision needs
  it. Keep this file under 40,000 characters.
- An answer to a question of the owner's (will this part do, how does
  that work) stays in the conversation: nothing is written here or in a
  topic's file, committed or deployed for it, unless the owner asks (the
  owner's word, 2026-12-28: "keep questions like these discussion
  only"). A change the owner asks for is noted as above.
- These files are in the public repo like everything else (see "The GitHub
  repo is public").

## Target device

Everything that was measured, and the history of the boards, is in
`docs/claude/hardware.md`.

- Raspberry Pi 4 Model B: 4 GB RAM (about 3,800 MB usable, and 2 GB of
  compressed swap), 4 cores at up to 1.8 GHz. 64-bit Raspberry Pi OS Lite
  (Trixie), Python 3.13.5, no tkinter.
- The owner moves the SD card from board to board, so look which board
  answers (`cat /proc/device-tree/model`). A dated measurement in the
  notes was made on the board of its day: the Zero 2 W before the evening
  of 2026-11-22, the 3 Model A+ from then to 2026-12-07 and again from
  2026-12-17 to 2026-12-24 (16:58), the Pi 4 otherwise.
- The 3 A+ has 415 MB usable: memory is to be minded there, in every
  check that starts a program. It needs `dwc_otg.fiq_fsm_mask=0x3` on its
  boot line (`cmdline.txt`; the card in use has it since 2026-12-17, a
  card made from an older image does not), or the webcam stops answering
  and leaves the USB within minutes of the watch's photos; a webcam gone
  from `lsusb` there comes back with a restart of the Pi (see "The
  camera's turn").
- Hostname `robot.local`, user `grobliro` with passwordless sudo, repo
  checkout at `~/robot`, virtual environment `~/robot/.venv` (created
  with `--system-site-packages`).
- API keys: `~/robot/.env` (`ANTHROPIC_API_KEY=...`, and
  `XAI_API_KEY=...` for hearing and speaking). Never commit it; `.env` is
  in `.gitignore`.
- The program's data: `~/robot-data` (outside the checkout on purpose).
- `/tmp` is a RAM disk. Importing the Anthropic SDK takes about 4 s (10
  on the 3 A+) and one process uses about 77 MB.
- The Pi keeps no log across restarts (the journal is in memory), and it
  has no clock of its own: after a start it goes on from the time it went
  down until a network gives it the time (half a minute where the network
  is there, as long as it takes where not). What is written until then is
  dated as if the Pi had never been off (`docs/claude/wifi.md`).
- Power: the owner's bench supply at 5.1 V feeds the Pi through the
  header, plus on pin 2 and minus on pin 9; the Pi's own power socket is
  empty. What comes in there passes none of the Pi's input protection.
  After a start or a load, read `vcgencmd get_throttled`: bits 0 and 16
  are under-voltage, now and since the start. Bit 16 has come on in the
  first seconds of some starts; four busy cores did not bring it on, nor
  did a move of the servos after those seconds. Why is not known.
- The settings of the Pi itself (its networks, power saving, USB, sound
  levels, security) are the owner's: not changed unasked. The speaker's
  level is one (a software volume, `amixer -c MAX98357A sget Speaker`):
  the robot sets it with `voice_settings` when the owner asks it to, and
  a check that has to change it puts back what was.

### What is attached

The code knows four devices beyond the Pi itself. It reaches the first
three only through the Pi's own programs; the head's board is the one
piece it reaches itself. No other motor, no sensor and no other camera
is wired into the code: ask before assuming any hardware that is not
listed here.

- A Logitech Brio 100 webcam on a USB port, `/dev/video0`, which sits on
  the head. Its microphone is the sound card NAMED `B100` (`arecord`, in
  `hearing.py`). The watch and the head's measuring program take their
  own photos (`v4l2-ctl`); a run has no tool for that: the robot takes a
  photo with the shell tool, told how by its `take-photo` skill, and
  looks at the file with `view_image`.
- One speaker on an I2S amplifier on the GPIO pins (GPIO18, 19, 21): the
  sound card `MAX98357A`, the only playback device (`aplay`, in
  `speaking.py`). All sound goes through ALSA's `default`, a `dmix` (so
  sounds mix) into which the service `robot-amp-silence` plays silence
  all the time (so no sound starts with a click). A check plays through
  `default` too: `plughw:CARD=MAX98357A` is always busy.
- Two LEDs (`pinctrl`, in `light.py`). The listening light, green, on
  GPIO24, is switched by the hands-free ear alone. The busy light, red,
  on GPIO25 (pin 22), is on while the one conversation that listens
  works, from its start to its end except while it waits: that run and
  the ear of its waits switch it, and nothing else may (the owner's word,
  2026-12-28: "RED ONLY while the Agent (JustChat) is processing a
  prompt"). Its start is the moment it has its place, before the API
  library is loaded (the owner's word, 2026-12-29: "the moment JustChat
  (or whatever instruction) starts running"; `main.lit_from_the_start`).
  `pinctrl` counts by GPIO: its 22 is not the header's pin 22.
- The head: two servos, pan and tilt, on a PCA9685 board (I2C, address
  0x40), which `head.py` reaches itself through the kernel's
  `/dev/i2c-1`. The board is wired and both servos are tuned, so every
  run on the Pi is offered `move_head` and `head_position`. A servo's
  move turns what the webcam, and the watch, see.

Neither sound device is named in the code: each is the first device its
program lists, unless the `.env` names one (on the Pi,
`ROBOT_SPEAKER_DEVICE=default`).

## The two PCs

- The repo is checked out on two Windows PCs of the owner's, a laptop and
  a desktop, and the work goes the same way on both. This file is the same
  on both, so look which PC a session is on: the desktop's key,
  `~/.ssh/id_ed25519.pub`, ends in `robot-desktop`. "The laptop" and "the
  desktop" here mean that PC and not the other; what holds on both says "a
  PC" or "Windows".
- Start every piece of work with `git pull --ff-only`: the other PC may
  have pushed since. End it with a push: what is not pushed is on one PC
  only. What a session on the other PC must know belongs in this file or
  in `docs/claude/`, not in Claude's own notes alone.
- Each PC has a key of its own that the Pi accepts, `pi` and `pi-local`
  in its `~/.ssh/config`, and a `.venv` in the checkout for the unit
  tests (Python 3.12 on the laptop; 3.13.5 on the desktop, as on the Pi).
  A key in the Pi's `~/.ssh/authorized_keys` decides who gets into the
  Pi: one is added only when the owner asks, and the owner does the
  adding.
- Git Bash does not work on the desktop, and so neither does the Bash
  tool: its tries end in `dofork: ... exit code 0xC0000142`, or in an exit
  code and nothing else. `git` itself works, and PowerShell does
  everything else (its forms are in `docs/claude/testing.md`, in the point
  "On the desktop"). The cause, as far as it was looked into, is a
  security setting of that PC (`docs/claude/pcs.md`): not to be changed
  unasked.

## Reaching the Pi

- `ssh pi` (no password), from either PC. For scripted commands add `-o
  BatchMode=yes -o ConnectTimeout=15`: a session's command can neither
  type a password nor answer a question, and with these two a login that
  is not set up fails at once instead of waiting.
- `pi` holds the Pi's IP address, which the router of its network gives
  out. It changes when the Pi moves to another network or the SD card to
  another board, and `ssh pi` then times out. Use `ssh pi-local` (the same
  Pi as `robot.local`, from PowerShell only; it fails now and then, and
  retrying usually works), read the new address with `hostname -I`, and
  update `HostName` under `Host pi` in that PC's `~/.ssh/config`. The
  addresses are not written down in the repo.
- When `ssh pi` times out AND `pi-local` says "Could not resolve hostname"
  twice over, the Pi is off (a spoken "bye", "shut down" or "power off"
  does that) or
  on a network the PC is not on. Nothing a session does brings it back:
  say so, finish what needs no Pi, and name what is still owed there.

## Workflow

1. `git pull --ff-only`, then develop on the PC and run the tests (see
   "Running and testing").
2. Commit and push to GitHub (`origin`, branch `main`). The PCs' remotes
   are HTTPS; the Pi's remote is SSH.
3. Deploy: `ssh pi "bash ~/robot/scripts/deploy.sh"`. Before it, `git -C
   ~/robot status` on the Pi: the Pi only receives code through `git pull
   --ff-only`, which refuses a checkout with local edits, and the robot
   can make one with its shell.
4. Check on the Pi, and show the user the output.

That is the pattern for every change: tests, commit, push, deploy, check
on the Pi, show the user the output. The user does not want to be asked
to test things.

- Never edit files on the Pi directly: every change goes through git.
  `~/robot-data` is the program's own data, not code: the program and its
  checks may write there.
- Keep README.md and this file up to date when features or scripts are
  added.
- The robot is run with `ssh -t pi "bash ~/robot/scripts/chat.sh"` (the
  chat) or `ssh -t pi "bash ~/robot/scripts/ui.sh"` (the windowed
  interface), both inside tmux. At the Pi's own prompt the owner types
  `chat.sh` and `ui.sh` by name (see "The scripts by name"); a command
  given to ssh keeps the full form. A check starts neither on the owner's
  sockets (see "The owner uses the Pi while work goes on").

## The GitHub repo is public

- Everything committed is world-readable, including this file, commit
  messages and test fixtures. Never commit secrets, and do not add new
  personal, account or network details to committed files.
- An audit on 2026-11-15 found no secrets in any commit, and only the
  owner has write access. The owner reviewed the findings and chose to
  keep the setup as it is. Do not change access, keys or security
  settings unasked.
- Code adapted from MyAgent gets freshly written comments. MyAgent's own
  comments carry personal and incident details that must not be copied
  here.

## Running and testing

The details, and what happened behind these rules, are in
`docs/claude/testing.md`.

### The unit tests

- No network and no cost. On a PC (Git Bash or PowerShell):
  `.venv/Scripts/python.exe -m unittest discover -s tests -t .`
  and on the Pi: `.venv/bin/python -m unittest discover -s tests -t .`
  Run both: the Pi has real process groups, curses and bash, and its
  Python (3.13.5) is not the laptop's (3.12).
- Tests write only into temp folders, never into the repo or
  `~/robot-data`.
- What Windows cannot run (bash, tmux, curses, `/proc`) has its tests
  skipped there, so green tests on a PC say nothing about it. Try such
  code on the Pi in a scratch copy BEFORE pushing it (how is in
  `testing.md`). When the Pi cannot be reached, the commit and the notes
  say that it is untried.
- `tests/__init__.py` sets seven variables for every test:
  `ROBOT_POWEROFF_COMMAND=true` (no test can switch off the machine it
  runs on: leave that line alone), `ROBOT_LISTEN_LIGHT_PIN=none` and
  `ROBOT_BUSY_LIGHT_PIN=none` (no test sets a GPIO pin),
  `ROBOT_CAMERA_TURN_FILE=none` (no ear under test closes its microphone
  for the real watch's photo), `ROBOT_HEAD_BUS=none` (no test opens the
  I2C bus or moves a servo), `ROBOT_HEAD_REST_FILE=none` (no test has
  the real watch leave the head alone) and `ROBOT_VOICEPRINTS=none` (no
  test loads the speaker model or reads the voices kept). A script that imports from
  `tests` gets them too, and one that is to try a light must undo that
  light's after the import.
- Some tests start real processes (`test_spawn`, `test_costs`). If a test
  fails once and then passes, find the race instead of rerunning until
  green. Keep a run's whole output in a file, or the failure cannot be
  named.

### Paid checks

- Both PCs DO have an `ANTHROPIC_API_KEY` in their environment. So
  `python -m robot.main` on a PC makes real, billed calls. Paid checks
  are done on the Pi; on a PC use the unit tests or `--dry-run`, and set
  `ROBOT_DATA_DIR` to a temp folder so nothing lands in `~/robot-data`
  there.
- A paid check on the Pi without a terminal: pipe lines in.
  `ssh pi "cd ~/robot && printf 'first\nsecond\n' | .venv/bin/python -m robot.main --model claude-haiku-5-5"`
  Piped lines are echoed, and the end of input ends the conversation.
  `--model claude-haiku-5-5` keeps checks cheap (a whole chat for well
  under a cent); the default Opus chat costs about 7 cents to start.
- The instruction of a paid check blocks the tools it has no use for
  (`blocked_tools`: `speak`, `microphone_listen`, `voice_settings`,
  `move_head`, and the shell where it is not needed), and its text says
  "use no tools" where none is meant. On the Pi a run is offered them all
  otherwise, and a check's child run, told to "count aloud", has spoken
  through the speakers unplanned.
- A paid check of a run with memory on writes into the owner's memory,
  and one that has the robot `set` its voice changes the owner's voice:
  give such a check a data folder of its own (`ROBOT_DATA_DIR`), or look
  first and put back what was. A check of a conversation with Hands-free
  on always gets a data folder of its own: in the owner's it would hold
  the lock of the one conversation that listens, and keep the owner's
  conversations from starting. It also switches the busy light, as every
  such conversation does: it names `ROBOT_BUSY_LIGHT_PIN=none`, or a free
  pin, unless the light is what it tries.
- Paid checks that need saved instructions or skills name them `ZZ ...`
  and `zz-...` and remove them afterwards; their chats and cost-log lines
  stay. How, and the scratch `HOME` for a check whose shell commands must
  not touch the owner's folders, is in `testing.md` under "More about
  checks", with the fake client of the unit tests, `--dry-run` and
  `--debug`, and how to check that two runs share the prompt cache.

### The owner uses the Pi while work goes on

- A chat may be open in tmux on the socket `robot`, and the windowed
  interface on `robot-ui` (further interfaces, headless ones and the
  windows of child runs are sessions on that socket too). A check must
  NEVER use those two sockets: no `kill-server`, no `send-keys`, and
  neither `chat.sh` nor `ui.sh` with their own socket, because a second
  start joins whatever is running there and the keys that follow are
  typed into the owner's session.
- So a check that needs a real terminal (Ctrl-C, prompts) runs in a tmux
  of its own. `chat.sh` takes the socket and the session from the
  environment: `ROBOT_SOCKET=zz-chat ROBOT_SESSION=zz-chat
  ROBOT_TMUX_DETACHED=1 bash scripts/chat.sh ...`, then `tmux -L zz-chat
  send-keys -t zz-chat -l -- 'text'`, `send-keys -t zz-chat Enter`,
  `send-keys -t zz-chat C-c`, and `tmux -L zz-chat capture-pane -p -t
  zz-chat` to read the screen. Wait for the last line to be `you>` before
  typing. End with `tmux -L zz-chat kill-server`. `ui.sh` takes
  `ROBOT_SOCKET` the same way, and a run that may open a child's window
  outside tmux gets `ROBOT_CHILD_SOCKET`: without it the window's session
  goes onto the owner's `robot-ui`.
- A check that uses the speakers or the microphone must STOP when
  `~/robot-data/runs` is not empty, not just show it: a run of the owner's
  is in progress then, and the check would play into it or be heard by
  it.
- The webcam is one device, and the owner's runs use it too: a check that
  records or takes a photo can collide with a run that does the same. An
  empty `~/robot-data/runs` at the start of a check says nothing about
  the minute after. Say beforehand that the camera and the microphone are
  about to be used, keep such a check to seconds, and when one fails look
  at the times of the newest files in `~/robot-photos`, `~/robot-sound`
  and `~/robot-data/saved_chats` before blaming the hardware.
- With the watch on (`bash scripts/watch.sh status`) a look takes a photo
  every twenty seconds with YOLOE (each minute with the API's paid runs),
  whatever else runs, and speaks when the microphone and the speakers are
  free. A look of YOLOE's also TURNS THE HEAD: to a person it sees, and
  back to its home (pan 0, tilt 25 up, the owner's word of 2026-12-27
  and again of 2026-12-29: "always") after a minute of nobody, or at
  once at the first look after a start of the Pi that sees nobody. While
  somebody is in view there are THREE looks in each twenty seconds, at
  about 0, 7 and 13 s. So a check that uses the camera or the speakers
  keeps clear of the first 5 s of each twenty, and one that moves the
  head or uses the camera has little room while somebody is there. The
  looks read their settings from
  `~/robot/.env` (there `ROBOT_WATCH_FOLLOW=no` leaves the head alone and
  `ROBOT_WATCH_QUICK=1` keeps one look in each twenty seconds): a check
  cannot switch that off for itself, and switching the watch off is the
  owner's to do or to ask for.
- A conversation the watch starts runs in a unit of its own in the
  owner's own systemd, `robot-chat-watch-HHMMSS.scope` (`systemctl
  --user`): it outlasts the look that starts it, and `robot-watch.service`
  is `inactive (dead)` between looks by design. A check stops no such
  unit, and one that calls the real `watch.start_chat` gives
  `watch.CHAT_SESSION` another word first: an interface named
  `watch-HHMMSS` is one the owner's watch takes for its own, and ends.
- With autostart on (`bash scripts/autostart.sh status`), every restart
  of the Pi starts a paid run of the owner's that listens to the room and
  may speak. A piece of work that has to restart the Pi for another
  reason switches it off first and on again after, and says so.
- An interface that was open before a deploy keeps the old code until it
  has been quit and started again. Asked to restart one for new code,
  look first at when it started (`ps -o lstart=`) and at whether any code
  file is newer (`find robot scripts -newermt "that time"`): it may have
  the code already (see "Starting by itself").

### Servos, the power-off, heat and the network

- A check moves no servo unasked. `head.sh check` and `head_position`
  move nothing; every other command of `head.sh`, and `move_head`, turns
  a head the owner may have their hands on, with a cable that can catch,
  and turns the camera the watch looks through. A limp servo's first move
  is a whole move at full speed, however short the pulse is on: three
  pulses do it. The head is measured through its own webcam with
  `scripts/head_measure.py` (see "The measuring program"): of its
  commands `burst`, `hold`, `step`, `walk`, `to` and `tour` move a servo.
- A conversation ended by a SPOKEN "bye", "shut down" or "power off"
  powers the Pi off, and a Pi that is off stays off until somebody takes
  its power away and gives it back: `ssh pi` then times out, and so does a
  deploy, and what was pushed meanwhile reaches the Pi with the next
  deploy after it is back. So a check on the Pi in which anything says one
  of the three to a hands-free run (the speakers included) exports
  `ROBOT_POWEROFF_COMMAND` with a harmless command BEFORE it starts the
  program or its tmux server, for example `touch /tmp/zz-poweroff-asked`.
  The real `sudo poweroff` is not for a session to try.
- That spoken word TURNS THE HEAD as well: the run takes it to its home
  before the goodbye and leaves `/tmp/robot-head-at-rest`, for which the
  watch's looks leave the head alone for two minutes (`head.rest`). A
  check's own data folder has no calibration of the head, so such a check
  moves nothing unless the head's two files were copied there; one that
  does removes the file at its end (`head.end_rest()`).
- Four busy cores take the Pi past 80 degrees in minutes, and under a
  load that lasts programs crash, the owner's among them (one did with
  two cores busy, at 75 degrees). Keep checks that load the processor to
  a minute or two.
- A check that takes the Pi off the network runs detached, puts the Wi-Fi
  back at its end whatever happened, and does not start while a run is in
  progress (see "Getting back on the Wi-Fi").

### Tools and their pitfalls

- To run a script on the Pi without writing a file there, feed it over
  stdin: `ssh pi "cd ~/robot && .venv/bin/python -" < script.py` or `bash
  -s`. An `ssh` command inside such a script needs `-n`. That is Git
  Bash's way; PowerShell's is in `testing.md`, in the point "On the
  desktop".
- Use the Write and Edit tools for file content, scripts included: on the
  laptop, long heredocs with quotes passed to the Bash tool break, and
  backslashes in them are rewritten. A script for the Pi is written to
  the scratch folder and fed over stdin (the point above).
- The Write and Edit tools turn a `\uXXXX` in the text they are given
  into the character itself. To keep a source file plain ASCII, spell
  such a character as `chr(0x2500)`.
- A commit message with double quotes in it does not survive `git commit
  -m` in PowerShell 5.1 on the laptop: git says "pathspec ... did not
  match" and commits nothing. Write the message to a file in the scratch
  folder and use `git commit -F FILE`.
- The deploy that first brings a new step to `deploy.sh` does not run it:
  deploy twice.

## Layout

What each module and each script is, file by file, is in
`docs/claude/layout.md`. What must be known without it:

- `requirements.txt`: `anthropic==2.8.0`, `python-dotenv==1.2.4`. Pinned on
  purpose (the reasons are in `docs/claude/layout.md`).
- `requirements-yoloe.txt` is for the watch's detector, and the head's
  measuring program uses its numpy and Pillow. The search of the saved
  chats uses its numpy and onnxruntime to find by meaning, and finds by
  word without them; the speaker model (`voiceprint.py`) uses the same
  two. Without it a PC skips 30 tests and
  `tests/test_head_measure.py` whole: the laptop's `.venv` has it, the
  desktop's goes without, at the owner's word (2026-12-10). Do not
  install it there unasked.
- `RandomCommands.txt` in the checkout is the owner's own notes file, not
  part of the program: it is in `.gitignore` and is left alone.

## How the agent works: the standing rules

How it works is in `docs/claude/agent.md` and the files of the single
topics (see "Where the rest is"). What follows are the owner's decisions
and the rules that a change must not break. Each is explained in its
topic's file.

- A run is one `Agent` with `RunSettings`, from an entry of
  `agent_instructions.json`. Its system prompt and tool list are built once
  (`Agent._freeze_run`) and do not change during the run: the prompt cache
  and the model's saved reasoning are tied to them. What differs from run
  to run (the "About this run" paragraph, the memory) travels in a second
  system block with no cache marker. Nothing else dynamic goes into the
  system prompt.
- `api.build_request` is the one place a request is shaped, and `api.py`
  the only module that imports `anthropic`. No temperature anywhere.
- The wording of the system prompt (`robot/prompts.py`) was approved by the
  owner: show any proposed change before implementing it. Its first
  paragraph is the owner's own text, kept as given, spelling and line
  breaks included. The same goes for the memory's block and the keeper's
  prompt in `robot/memory.py`, for the sentence a hands-free
  conversation is told (`prompts.HANDS_FREE_RUN`), and for the paragraph
  about the line in front of a spoken message (`prompts.VOICE_LINE`) with
  that line's own form. Tool descriptions are model-facing text too: treat
  changes with care.
- The line about a voice (`<heard .../>`, see "Voices") describes and
  guesses. It names no feeling, and a voice match guards nothing: tie
  neither the power-off nor a tool nor what the robot may say to it
  unasked, and add nothing that names feelings unasked (the owner chose
  two of the plan's three steps, 2027-01-02). Voiceprints are personal:
  in the data folder only, and no tool has the robot learn one.
- The shell tool has NO guardrails by the owner's explicit choice
  (2026-11-15): no confirmation, no allowlist, no blocked commands. Do not
  add any unasked.
- An empty reply is an answer everywhere: it ends a conversation. Do not
  bring back the skipping of empty lines unasked.
- A conversation ended by a SPOKEN "bye", "shut down" or "power off"
  (`agent.POWER_OFF_WORDS`), and only those, powers the Pi off, with no
  question asked, at the owner's request (see "Hands-free"). Hands-free
  hears whoever speaks. The one exception, also
  the owner's: an interface started with `--no-power-off`. The watch does
  not start its conversation that way, at the owner's word: a spoken
  "bye" there powers the Pi off too. Before its goodbye the head goes to
  its home, and no look turns it again before the power is gone (the
  owner's word, 2026-12-29; `Agent._rest_head`).
- `manage_memories` has no `delete` and no `roll_back`, at the owner's
  word. Do not add the two actions unasked.
- `search_chats` finds the earlier chats of the run's own instruction and
  of no other, also where two instructions share a memory: the owner's
  word of 2027-01-01 ("each Instruction to have its own 'search space'",
  `recall.search_space`). Do not widen it unasked.
- An instruction's named system prompt replaces the WHOLE built-in prompt,
  as in MyAgent, at the owner's word (2026-11-30). The built-in prompt is
  not a file: neither the window nor `manage_system_prompts` can change or
  delete it, and a run without a named prompt is sent what it always was.
- Only one run of the watch's conversation instruction (`JustChat`) is
  under way at a time, and only one conversation listens (Convo and
  Hands-free), whoever starts them: the owner's word of 2026-12-27.
  Each holds a lock from start to end (`robot/single.py`), a second one
  does not begin, and the watch asks first. Do not take that out
  unasked (see "The watch").
- The watch ends its conversation by telling it that nobody is there
  (SIGUSR1, `watch.end_chat(gently=True)`): it is remembered then and
  there and closes by itself, and one that is only finishing is left to
  finish for five minutes. The owner's word of 2027-01-01. A program
  that is closed (SIGTERM, Quit, a hang-up, `watch.sh off`) still
  remembers at its next start. Do not have a look close its
  conversation again unasked.
- Not built, and not to be built unasked: a key that dictates a reply
  (MyAgent's Mike button), and a mouse at the Pi's own screen.
- No model that looks for a head, a face or glasses is to be made or
  wired in unasked: the owner's word of 2026-12-25. YOLOE on the Pi
  looks for "person", and the face is judged from that box (see "The head
  follows").
- In the windowed interface the focus is never left on START: a stray
  Enter must not start a run that costs money. The runs that start
  without START are the one `--start` asks for and the one of a headless
  interface (`--headless`, see "A headless interface").
- A headless interface (`ui.sh --headless`) is an interface of its own
  every time (`h1`, `h2`, ...), never joins one that is running, and
  writes no state file.
- `curses` is imported in `robot/tui/screen.py` only, inside
  `CursesScreen`. Anywhere else, the tests on Windows stop importing.
- The agent keeps the main thread (its Ctrl-C handling works through
  signals); the interface's screen has a thread of its own.
- Child runs are limited by free memory and by `spawn.MAX_CHILDREN` (8, for
  the whole tree), the owner's figure. A child is always headless and
  always its parent's own process: `show_window` only shows what it
  writes. Do not have tmux start the child.
- `hearing.py`, `handsfree.py`, `light.py`, `turns.py`, `head.py`,
  `speaking.py`, `manner.py` and `voicetag.py` use the standard library
  only, and `head.py` imports `fcntl` only where it opens the bus (as
  `curses`, above).
- xAI's costs are stated in the tools' results and are not in the cost
  log, which is for Anthropic's calls.
- Every pulse of a move in `head.py` is held inside that servo's tuned
  limits, the target and each step on the way (`move()`), and everything
  written inside 500 to 2,500 microseconds (`Board.set_pulse`). What is
  read from the chip or a file never decides that, and a change writes to
  the chip through `move()` and `set_pulse` only. The ways past a servo's
  own limits are `head.sh tune`, `head.sh pulse --wide` and, at the
  owner's word (2026-12-26), a session's measuring program
  (`scripts/head_measure.py`), on purpose, for finding them: no tool has
  any of them. `move_head` and `head_position` are offered only where the
  board answers and `pan` or `tilt` has been tuned and saved. The watch
  turns the head by the same rule and the same `move()`
  (`watch.follow`), and asks a listening robot for its microphone first
  (`robot.turns`). The run of a spoken "bye" takes it home by that rule
  and that `move()` too (`head.rest`).

## Where it comes from

The program is a terminal port of MyAgent, the owner's tkinter agent app,
in the folder `Claude_Python_Testbed` next to this one on both PCs. Which
of MyAgent's files became which module, what was left out on purpose and
which file formats match is in `docs/claude/origin.md`.

- When Anthropic releases a model, update `robot/models.py`: `FALLBACK_MODELS`,
  `MAX_OUTPUT_TOKENS`, the capability rules if the family behaves differently,
  and `PRICING` (plus `FAST_PRICING` and `LONG_CONTEXT_PRICING` where they
  apply). A model with no price row is warned about at run start and its runs
  are not written to the cost log. MyAgent and SelfBot hold the other two
  copies of these tables.

## Conventions

- Shell scripts and tmux config keep LF line endings.
- Keep dependencies light: the program was built for boards with 512 MB
  RAM and should still run on one, and nothing that needs compiling on
  the Pi. The program itself uses the standard library plus the two
  pinned packages; Pillow, where it is installed (with
  `requirements-yoloe.txt`), is imported by `yoloe.py` and
  `image_edit.py` alone, when they run, and numpy and onnxruntime by
  `yoloe.py`, by `recall.py`'s `Embedder` and by `voiceprint.py`'s
  `Model` alone. A model's file is no package: it is fetched once into
  the data folder, never committed.
- For any Anthropic API change, load the `claude-api` skill first; model IDs
  and request shapes change often. Test what the API accepts with a paid check
  on Haiku before relying on it.
- Photos, sound recordings and voiceprints are personal: never put one in
  the repo, and on a PC keep them out of folders that OneDrive copies (on the
  laptop Pictures is one). Two scripts run on a PC, not on the Pi:
  `scripts/pi_photo.py` fetches a photo to `~/RobotPhotos`, and
  `scripts/pi_sound.py` a recording to `~/RobotSound`, and plays it.
- Which pin of the Pi's header has what is in `hardware.md` ("The
  header's pins") and drawn in `docs/header-pins.svg`, which the README
  shows and the owner wires from. A pin that is taken, freed, or wired at
  last changes the picture, that table and the README in the same commit.
  The picture is seen from above with the SD card's end up, pin 1 at the
  top left: never mirror or turn it.
