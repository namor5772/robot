# CLAUDE.md

This repo is the Anthropic-API agent "brain" for a small robot. It is developed
on the owner's two Windows PCs, a laptop and a desktop (see "The two PCs"), and
runs on a Raspberry Pi. The program is a terminal port of the owner's MyAgent
harness (see "Where it comes from"). It has two faces: the line-by-line chat
(`python -m robot.main`) and a windowed interface drawn with curses (`python -m
robot.tui`, see "The windowed interface"). It sees (a webcam and `view_image`),
hears speech and talks (`microphone_listen` and `speak`, through xAI's speech
services), can listen hands-free and start with the Pi, remembers from one run
to the next (see "Memory"), and can run an instruction in an interface nobody
watches (`ui.sh --headless`). It turns the head its webcam sits on
(`head.py`, `move_head`): the servo board is wired since 2026-12-24 and
both servos are tuned since 2026-12-25 (anew on 2026-12-26, the kit
fixed to the base), so every run that starts is offered the two head
tools (see "The head"). Since 2026-12-25 the watch also turns the head
by itself, to whoever its looks see (see "The watch").

## Where the rest is

This file holds only what every session needs: the rules, the workflow and
the layout. The history and the detail of each topic are in `docs/claude/`.
A reference such as (see "Hearing") names a section: the list below says
which file has it.

Read the file BEFORE working on its topic. It holds what was measured, what
was tried and how, what failed and why, and the owner's decisions.

- `docs/claude/hardware.md`: "Target device" in full. The move from the Pi
  Zero 2 W to the 3 A+ and on to the Pi 4, temperature and throttling, the
  swap, the SD card,
  its backup image and how a card is copied and enlarged. "The header's
  pins": which pin of the 40-pin header has what, and the picture of it
  (`docs/header-pins.svg`, in the README). At its end, a planned change:
  running from a battery (not built).
- `docs/claude/testing.md`: the rest of "Running and testing". The three
  kinds of test of the windowed interface and how to drive it by hand in a
  tmux of the check's own, PowerShell on the desktop, detached jobs on the
  Pi, trying unfinished work in a scratch copy, a race on Windows.
- `docs/claude/state.md`: "State on 2026-11-18". The instructions and the
  skills on the Pi and how each was made, the test count, and what
  changed on which day, up to "State on 2026-11-28" at its end, which
  also has a point for each day of work since.
- `docs/claude/wifi.md`: "Getting back on the Wi-Fi". NetworkManager, the
  `robot-wifi` service, the saved networks, power saving, the Pi's clock.
- `docs/claude/terminal.md`: "The scripts by name" (the Pi's search path),
  "When the SSH connection drops" and "Terminal answers that reach the
  prompt". tmux, `chat.sh` and `ui.sh`, which sessions there are on which
  tmux, `escape-time`.
- `docs/claude/agent.md`: "How the agent works". "A run", "The system
  prompt", "Tools", "Input, output and Ctrl-C", "The request", "Cost,
  chats, records", "Meta tools and child runs" (the memory rule for child
  runs, and a child's window, `show_window`).
- `docs/claude/pictures.md`: "Pictures". `view_image`, and
  `scripts/pi_photo.py`.
- `docs/claude/hearing.md`: "Hearing". `microphone_listen` and xAI's speech
  to text.
- `docs/claude/handsfree.md`: "Hands-free". The segmenter, the ear (and
  how it starts a recorder again), the spoken goodbye and the power-off,
  the replies the program says. At its end, the listening light (a green
  LED on GPIO24, the code since 2026-12-15, the LED wired by the owner).
- `docs/claude/memory.md`: "Memory". The files, waking and falling asleep,
  named memories, the Memories window, `manage_memories`, the one
  heading a diary entry has, and the two budgets of a memory's text.
- `docs/claude/prompts.md`: "System prompts". An instruction's own system
  prompt: the files, the System Prompts window, `manage_system_prompts`.
- `docs/claude/speaking.md`: "Speaking". `speak`, `voice_settings` and
  xAI's text to speech.
- `docs/claude/sound.md`: "Sound". Recording and playing files, the
  `record-sound` and `play-sound` skills, the speakers,
  `scripts/pi_sound.py`, and the I2S amplifier on the GPIO pins and its
  one speaker (built 2026-12-15): its clicks and crackle, the silence
  service, the volume.
- `docs/claude/head.md`: "The head". The webcam on a pan-tilt kit, two
  servos and their driver board on I2C. The plan of 2026-12-21 (the
  wiring, the servos' power from the bench supply, the order of building)
  and the code written for it that day (`robot/head.py`,
  `scripts/head.sh`, the tools `move_head` and `head_position`), which
  is on the Pi since 2026-12-23. Both servos are tuned by a session,
  through the webcam's own pictures: on 2026-12-25, and anew on
  2026-12-26 with the kit fixed to the base ("Fixed to the base, and
  tuned again": the method, the figures, the camera's width of view put
  right, what a burst does, a head turned by hand past pan's reach and
  put on its shaft again, how it settled), with `scripts/head_measure.py`
  ("The measuring program"). "Owed on the Pi" there comes first. At its
  end,
  a planned change: a laser distance sensor on the head, aimed by
  centring the object in the picture (not built).
- `docs/claude/watch.md`: "The watch". A look through the camera every
  twenty seconds (YOLOE, on the Pi itself) or every minute (the API's
  instruction `Watch`), and the conversation it starts with whoever comes
  into view: `watch.sh`, its timer, "Looking with YOLOE", "Every ten
  seconds", "Every twenty seconds", what a look costs. "The camera's turn": on a
  Pi 3 a photo ends the microphone's recording, so the look and the ear
  take turns; and why that board still loses the webcam until it is
  restarted. "The head follows": YOLOE's looks turn the head to whoever
  they see (2026-12-25). "What the first two days cost": the looks and
  the conversations, part by part.
- `docs/claude/interface.md`: "The windowed interface". "A run and the
  screen", "The screen and the keys", "The windows", "Starting by itself"
  (the autostart, and how to tell which code a running interface has),
  "A headless interface" (`ui.sh --headless`), "Several screens, several
  interfaces".
- `docs/claude/layout.md`: "Layout". What each module and each script is.
- `docs/claude/origin.md`: "Where it comes from". MyAgent, which of its
  files became which module, what was left out on purpose.
- `docs/claude/pcs.md`: more on "The two PCs". Working a session from the
  other PC, and why Git Bash does not work on the desktop.

Keeping it that way:

- What is new about a topic (a measurement, a check and its cost, a
  decision of the owner's) goes into that topic's file, in the same commit
  as the change. A new topic gets a file of its own and a line in the list
  above.
- This file gets a line only for a rule that every session must know
  without having looked anything up: something that must not be done, or
  that must always be done. Keep it under 40,000 characters.
- These files are in the public repo like everything else (see "The GitHub
  repo is public").

## Target device

The full section, with everything that was measured, is in
`docs/claude/hardware.md`.

- Raspberry Pi 4 Model B since 2026-12-07: 4 GB RAM (about 3,800 MB usable,
  and 2 GB of compressed swap), 4 cores at up to 1.8 GHz. Before it a
  Raspberry Pi 3 Model A+ (512 MB) from the evening of 2026-11-22, and until
  then a Raspberry Pi Zero 2 W; the owner moved the SD card (32 GB) from
  board to board. What is dated before 2026-12-07 was measured on the 3 A+,
  and before 2026-11-22 on the Zero 2 W.
- From 2026-12-17 the owner had a backup card in the 3 A+ again, to try
  it, and on 2026-12-24 (16:58) put that card into the Pi 4: what is
  dated in between was measured on the 3 A+. Look which board answers
  (`cat /proc/device-tree/model`). The 3 A+ has 415 MB usable (memory is
  to be minded there, in every check that starts a program) and
  needs `dwc_otg.fiq_fsm_mask=0x3` on its boot line (`cmdline.txt`, there
  since 2026-12-17), or the webcam stops answering and leaves the USB within
  minutes of the watch's photos; a webcam gone from `lsusb` there comes
  back with a restart of the Pi (see "The watch", "The camera's turn").
- Power: the owner's bench supply at 5.1 V feeds the Pi through the
  header, plus on pin 2 and minus on pin 9, by two thin leads with hook
  clips; the Pi's own power socket is empty (seen in the owner's photo
  of 2026-12-24). What comes in there passes none of the Pi's input
  protection. After a start or a load, read `vcgencmd get_throttled`:
  bits 0 and 16 are under-voltage, now and since the start. Bit 16 was
  set once that day, in the first seconds after the power came on; four
  busy cores did not bring it back. On 2026-12-25 it was set at one start
  of five, the same way, and by no move of the head's servos.
- The board has four USB ports: the webcam is in one (a keyboard was in
  another until 2026-12-17). The webcam's microphone is the sound card NAMED `B100`. Since
  2026-12-15 the sound comes from one speaker on an I2S amplifier on the
  GPIO pins (GPIO18, 19, 21), the sound card `MAX98357A` and the only
  playback device; the headphone socket is switched off in `config.txt`
  (see "Sound").
- 64-bit Raspberry Pi OS Lite (Trixie), Python 3.13.5, no tkinter
- Hostname `robot.local`, user `grobliro`, repo checkout at `~/robot`
- Virtual environment: `~/robot/.venv` (created with `--system-site-packages`)
- API keys: `~/robot/.env` (`ANTHROPIC_API_KEY=...`, and since 2026-11-23
  `XAI_API_KEY=...` for hearing and speaking). Never commit it; `.env` is
  in `.gitignore`.
- The program's data: `~/robot-data` (outside the checkout on purpose).
- Passwordless sudo is enabled for `grobliro`.
- `/tmp` is a RAM disk. Importing the Anthropic SDK takes about 4 s (10 on
  the 3 A+) and one process uses about 77 MB. Memory no longer limits the
  Pi as it did on the 3 A+, where it had to be minded in every check that
  started a program. The code is unchanged: it still counts the free
  memory before a child run.
- The Pi keeps no log across restarts (the journal is in memory), and it has
  no clock of its own: started with no network, it carries an old date
  until a network gives it the time.
- The Pi can have a screen and a keyboard attached (on 2026-12-24 it had
  neither): a text console (tty1)
  of 240 columns by 67 rows, in UTF-8, with no mouse service. The
  autostart's interface is on console 8; once it has ended that console
  shows `[exited]` and takes no keys, and Alt+F1 (or `sudo chvt 1` over
  ssh) shows the prompt on console 1.
- The settings of the Pi itself (its networks, power saving, USB, sound
  levels, security) are the owner's: not changed unasked.

## The two PCs

- The repo is checked out on two Windows PCs of the owner's: a laptop, where
  all the work up to 2026-11-20 was done, and since 2026-11-22 a desktop. The
  work goes the same way on both: tests, commit, push, deploy, check on the
  Pi.
- This file is the same on both, so it cannot say which PC a session is on.
  Look: the desktop's key, `~/.ssh/id_ed25519.pub`, ends in `robot-desktop`.
  Where this file says "the laptop" or "the desktop" it means that PC and not
  the other; what holds on both says "a PC" or "Windows".
- Start every piece of work with `git pull --ff-only`: the other PC may have
  pushed since. End it with a push. What is not pushed is on one PC only.
  That goes for Claude's own notes as well (its memory folder is kept per
  PC): what both PCs must know belongs in this file.
- What a PC needs for this repo, and both have:
  - A key of its own that the Pi accepts, and `pi` and `pi-local` in its
    `~/.ssh/config` (see "Reaching the Pi"). The Pi's
    `~/.ssh/authorized_keys` holds two keys, one per PC; the desktop's is
    marked `robot-desktop`. A key there decides who gets into the Pi: one is
    added only when the owner asks, and the owner does the adding. The
    desktop's was made and added on 2026-11-22.
  - `.venv` in the checkout, for the unit tests. The desktop's was made with
    `py -3.13 -m venv .venv` and `.venv/Scripts/python.exe -m pip install -r
    requirements.txt`; it has Python 3.13.5, as the Pi has, and the laptop's
    has 3.12.
- What differs: Git Bash does not work on the desktop, and so neither does
  the Bash tool. Its tries end in `dofork: child -1 - forked process ...
  died unexpectedly, ... exit code 0xC0000142`, or in an exit code and
  nothing else: Git Bash cannot start a second process there. `git` itself
  works, and PowerShell does everything else (see "Running and testing").
  The reason, as far as it was looked into, is a security setting of that
  PC (see `docs/claude/pcs.md`): not to be changed unasked.

## Reaching the Pi

- `ssh pi` (no password), from either PC. Each has a `pi` entry in its own
  `~/.ssh/config`: the Pi's IP address as `HostName`, `User grobliro`, and
  `HostKeyAlias robot.local`, which has ssh look the Pi's host key up under
  that name whatever the address is. On the laptop it works from both
  PowerShell and Git Bash; the desktop has PowerShell only.
- That address is given out by the router of the network the Pi is on (DHCP).
  It can change there, and on another network it is a different one. A PC's
  entry holds the address the Pi had when the entry was last put right, so
  after the Pi has moved to another network (as on 2026-11-22, see "Getting
  back on the Wi-Fi") `ssh pi` times out on a PC not used since. The same
  happens when the SD card moves to another board, as on the evening of
  that day: the router goes by the radio's own address, which belongs to
  the board, and gives the Pi another one. The addresses are not written
  down here.
- If `ssh pi` times out, use `ssh pi-local` (same Pi via `robot.local`,
  PowerShell only), read the new address with `hostname -I`, and update
  `HostName` under `Host pi` on that PC.
- `pi-local` uses mDNS, which Git Bash's ssh cannot resolve and which fails
  intermittently from PowerShell; retrying usually works.
- When `ssh pi` times out AND `pi-local` says "Could not resolve hostname"
  twice over, the Pi is off (a spoken "bye" or "shut down" does that) or
  on a network the PC is not on. Nothing a session does brings it back:
  say so, finish what needs no Pi, and name what is still owed there. So
  it was on the evening of 2026-11-27; the next morning the Pi answered at
  its old address.
- For scripted commands add `-o BatchMode=yes -o ConnectTimeout=15`. A
  session's command can neither type a password nor answer a question: with
  these two, a login that is not set up fails at once instead of waiting.
- A PC is set up for this once, as the desktop was on 2026-11-22: a key
  (`ssh-keygen -t ed25519`), the two entries in `~/.ssh/config`, and the
  Pi's host keys in `~/.ssh/known_hosts` under the name `robot.local`,
  copied from the lines of the address at which the owner had accepted
  them. Then the owner adds the public key on the Pi; until then every
  login from that PC's sessions is refused.

## Workflow

1. Develop here on Windows, on either PC, after a `git pull --ff-only` (see
   "The two PCs"). Run the tests (below).
2. Commit and push to GitHub (`origin`, branch `main`). The PCs' remotes are
   HTTPS; the Pi's remote is SSH.
3. Deploy: `ssh pi "bash ~/robot/scripts/deploy.sh"`
4. Run on the Pi: `ssh -t pi "bash ~/robot/scripts/chat.sh"` for the chat, or
   `ssh -t pi "bash ~/robot/scripts/ui.sh"` for the windowed interface (both
   inside tmux). At the Pi's own prompt the owner types `chat.sh` and
   `ui.sh` by name (see "The scripts by name"); a command given to ssh
   keeps the full form.

Never edit files on the Pi directly. Every change goes through git; the Pi only
receives code via `git pull --ff-only`, which refuses to run if its checkout
has local edits. The robot can make one with its shell (JustChat did, at the
owner's word, on 2026-12-10): before a deploy, `git -C ~/robot status`. `~/robot-data` is the program's own data, not code: the
program and its checks may write there.

Keep README.md and this file up to date when features or scripts are added.
The pattern for every change: tests, commit, push, deploy, check on the Pi,
show the user the output. The user does not want to be asked to test things.

## The GitHub repo is public

- Everything committed is world-readable, including this file, commit
  messages and test fixtures. Never commit secrets, and do not add new
  personal, account or network details to committed files.
- An audit on 2026-11-15 found no secrets in any commit, and only the owner has
  write access. The user reviewed the findings and chose to keep the setup as
  it is. Do not change access, keys or security settings unasked.
- Code adapted from MyAgent gets freshly written comments. MyAgent's own
  comments carry personal and incident details that must not be copied here.

## Running and testing

- Unit tests, no network and no cost, on a PC (Git Bash or PowerShell):
  `.venv/Scripts/python.exe -m unittest discover -s tests -t .`
  and on the Pi: `.venv/bin/python -m unittest discover -s tests -t .`
  Run both: the Pi has real process groups, curses and bash, and its Python
  (3.13.5) is not the laptop's (3.12).
- Tests write only into temp folders, never into the repo or `~/robot-data`.
- Both PCs DO have an `ANTHROPIC_API_KEY` in their environment. So
  `python -m robot.main` on a PC makes real, billed calls. Paid checks
  are done on the Pi; on a PC use the unit tests or `--dry-run`, and set
  `ROBOT_DATA_DIR` to a temp folder so nothing lands in `~/robot-data` there.
- A paid check on the Pi without a terminal: pipe lines in.
  `ssh pi "cd ~/robot && printf 'first\nsecond\n' | .venv/bin/python -m robot.main --model claude-haiku-5-5"`
  Piped lines are echoed, and the end of input ends the conversation.
  `--model claude-haiku-5-5` keeps checks cheap (a whole chat for well under a
  cent); the default Opus chat costs about 7 cents to start (about 14,000
  tokens written to the cache with Meta on, measured on 2026-11-28;
  `web_fetch` added about 500 on 2026-12-12).
- The instruction of a paid check blocks the tools it has no use for
  (`blocked_tools`: `speak`, `microphone_listen`, `voice_settings`,
  `move_head`, which every run is offered since 2026-12-25, and the shell
  where it is not needed), and its text says
  "use no tools" where none is meant. On 2026-11-28 a check's child, told
  to "count aloud", spoke through the speakers unplanned.
- A check moves no servo unasked. `head.sh check` and `head_position`
  move nothing; every other command of `head.sh`, and `move_head`, turns
  a head the owner may have their hands on, with a cable that can catch,
  and turns the camera the watch looks through (see "The head"). A limp
  servo's first move is a whole move at full speed, however short the
  pulse is on: three pulses do it (2026-12-26). The head is measured
  through its own webcam with `scripts/head_measure.py` ("The head",
  "The measuring program"): of its commands `burst`, `hold`, `step`,
  `walk`, `to` and `tour` move a servo.
- What Windows cannot run (bash, tmux, curses, `/proc`) has its tests
  skipped there, so green tests on a PC say nothing about it. Try such
  code on the Pi in a scratch copy BEFORE pushing it (see "Running and
  testing: the details"). When the Pi cannot be reached, the commit and
  the notes say that it is untried. The first `show_window` went out that
  way on 2026-11-27 and failed on the Pi's tmux the next morning.
- A conversation ended by a SPOKEN "bye" or "shut down" powers the Pi off
  (see "Hands-free"), and a Pi that is off stays off until somebody takes
  its power away and gives it back. So:
  - `tests/__init__.py` sets `ROBOT_POWEROFF_COMMAND=true` for every test:
    no test can switch off the machine it runs on. Leave that line alone.
    Beside it, `ROBOT_LISTEN_LIGHT_PIN=none`: no test sets a GPIO pin. A
    script that imports from `tests` gets that too, and must undo it after
    the import to try the light. And `ROBOT_CAMERA_TURN_FILE=none`: no
    ear under test closes its microphone for the real watch's photo. And
    `ROBOT_HEAD_BUS=none`: no test opens the I2C bus or moves a servo.
  - A check on the Pi in which anything says "bye" or "shut down" to a
    hands-free run (the speakers included) exports
    `ROBOT_POWEROFF_COMMAND` with a harmless command BEFORE it starts the
    program or its tmux server, for example `touch /tmp/zz-poweroff-asked`.
  - The real `sudo poweroff` is not for a session to try: it ends the
    session's own access to the Pi, and the Pi stays off until the owner
    gives it power again. Then `ssh pi` times out, and so does a deploy:
    what was pushed meanwhile reaches the Pi with the next deploy after it
    is back (as on 2026-11-25, when a docs commit waited that way).
- With the watch on (`bash scripts/watch.sh status`, see "The watch") a
  look takes a photo every twenty seconds with YOLOE (each minute with the
  API's paid runs), whatever else runs, and speaks when the microphone
  and the speakers are free. A check that uses the camera or the speakers
  keeps clear of the first 5 s of each twenty; switching the watch off is the
  owner's to do or to ask for. Since 2026-12-25 a look of YOLOE's also
  TURNS THE HEAD: to a person it sees, and back to its home after a
  minute of nobody: pan 0, tilt 25 up, the owner's word of 2026-12-27
  ("The watch", "The head follows"). While somebody is
  in view there are THREE looks in each twenty seconds, at about 0, 7
  and 13 s. So the head moves by itself, and a check that moves it or
  uses the camera has little room while somebody is there. The looks
  read `~/robot/.env` (`ROBOT_WATCH_FOLLOW=no`, `ROBOT_WATCH_QUICK=1`):
  a check cannot switch that off for itself.
- Four busy cores take the Pi past 80 degrees in minutes, and under a
  load that lasts programs crash: four of the owner's looks did during a
  check on 2026-12-10, one with two cores at 75 degrees (see "Target
  device"). Keep checks that load the processor to a minute or two.
- With autostart on (`bash scripts/autostart.sh status`, see "Starting by
  itself"), every restart of the Pi starts a paid run of the owner's that
  listens to the room and may speak. A piece of work that has to restart
  the Pi for another reason switches it off first and on again after, and
  says so.
- The owner uses the Pi while work goes on. A chat may be open in tmux on the
  socket `robot`, and the windowed interface on `robot-ui` (further
  interfaces, headless ones and the windows of child runs are sessions on
  that socket too). A check must
  NEVER use those two sockets: no `kill-server`, no `send-keys`, and neither
  `chat.sh` nor `ui.sh` with their own socket, because a second start joins
  whatever is running there and the keys that follow are typed into the
  owner's session. On 2026-11-18 a check that used `robot-ui` was running when
  the owner opened the interface: they were joined to the check's session,
  and it closed under them four seconds later. Eight seconds earlier, the
  check's `kill-server` would have ended a session of theirs.
- So a check that needs a real terminal (Ctrl-C, prompts) runs in a tmux of
  its own. `chat.sh` takes the socket and the session from the environment:
  `ROBOT_SOCKET=zz-chat ROBOT_SESSION=zz-chat ROBOT_TMUX_DETACHED=1 bash
  scripts/chat.sh ...`, then `tmux -L zz-chat send-keys -t zz-chat -l --
  'text'`, `send-keys -t zz-chat Enter`, `send-keys -t zz-chat C-c`, and
  `tmux -L zz-chat capture-pane -p -t zz-chat` to read the screen. Wait for
  the last line to be `you>` before typing. End with `tmux -L zz-chat
  kill-server`. `ui.sh` takes `ROBOT_SOCKET` the same way, and a run that
  may open a child's window outside tmux gets `ROBOT_CHILD_SOCKET`:
  without it the window's session goes onto the owner's `robot-ui`.
- The webcam is one device, and the owner's runs use it too. A check that
  records or takes a photo can collide with a run that does the same. On
  2026-11-22 a test's recording started in the second in which a run of the
  owner's was taking a photo: `arecord` said "Unable to install hw params"
  and the kernel `usb_set_interface failed (-71)`. The run's photo was
  unharmed, the kernel reset the webcam at its next use, and 24 further
  tries with nothing else going on all worked. An empty `~/robot-data/runs`
  at the start of a check says nothing about the minute after: say
  beforehand that the camera and the microphone are about to be used, keep
  such a check to seconds, and when one fails look at the times of the
  newest files in `~/robot-photos`, `~/robot-sound` and
  `~/robot-data/saved_chats` before blaming the hardware.
- To run a script on the Pi without writing a file there, feed it over stdin:
  `ssh pi "cd ~/robot && .venv/bin/python -" < script.py` or `bash -s`. An
  `ssh` command inside such a script needs `-n`. That is Git Bash's way;
  PowerShell's is in `docs/claude/testing.md`, in the point "On the desktop".
- Paid checks that need saved instructions or skills name them `ZZ ...`
  and `zz-...` and remove them afterwards; their chats and cost-log lines
  stay. How, and the scratch `HOME` for a check whose shell commands must
  not touch the owner's folders, is in `docs/claude/testing.md`, under
  "More about checks", with the fake client of the unit tests, `--dry-run`
  and `--debug`, and how to check that two runs share the prompt cache.
- Some tests start real processes (`test_spawn`, `test_costs`). One such test
  was timing-dependent on a busy Pi and was fixed on 2026-11-16; if a test
  fails once and then passes, find the race instead of rerunning until green
  (running the suite with all four cores loaded brought that one out). Keep
  a run's whole output, or the failure cannot be named
  (`docs/claude/testing.md`).
- On the laptop, long heredocs with quotes passed to the Bash tool have
  broken several times, and backslashes in them are rewritten (a `\x11` in a
  heredoc reached the file as the control character itself). Use the Write
  and Edit tools for file content, scripts included. A script for the Pi
  is written to the scratch folder and fed with `<` (it broke again on
  2026-11-28, on a Python heredoc with quotes in it).
- A commit message with double quotes in it does not survive `git commit
  -m` in PowerShell 5.1 on the laptop: the quotes are dropped on the way
  to git, which then takes the words for file names ("pathspec ... did not
  match") and commits nothing (2026-11-26). Write the message to a file in
  the scratch folder and use `git commit -F FILE`.
- The Write and Edit tools turn a `\uXXXX` in the text they are given into
  the character itself. To keep a source file plain ASCII, spell such a
  character as `chr(0x2500)`.
- A check that uses the speakers or the microphone must STOP when
  `~/robot-data/runs` is not empty, not just show it: a run of the owner's
  is in progress then, and the check would play into it or be heard by it.
- A paid check of a run with memory on writes into the owner's memory, and
  one that has the robot `set` its voice changes the owner's voice: give
  such a check a data folder of its own (`ROBOT_DATA_DIR`), or look first
  and put back what was.
- A check that takes the Pi off the network runs detached, puts the Wi-Fi
  back at its end whatever happened, and does not start while a run is in
  progress (see "Getting back on the Wi-Fi").
- An interface that was open before a deploy keeps the old code until it
  has been quit and started again. Asked to restart one for new code,
  look first at when it started (`ps -o lstart=`) and at whether any
  code file is newer (`find robot scripts -newermt "that time"`): it may
  have the code already (see "Starting by itself"). The deploy that
  first brings a new step to `deploy.sh` does not run it: deploy twice.
- More in `docs/claude/testing.md`: the three kinds of test of the windowed
  interface and how to drive it by hand, PowerShell on the desktop (how a
  script is fed to the Pi there), a job on the Pi that outlasts an ssh
  command, `pgrep -f` over ssh, and trying unfinished work on the Pi in a
  scratch copy.

## Layout

What each module and each script is, file by file, is in
`docs/claude/layout.md`. What must be known without it:

- `requirements.txt`: `anthropic==2.8.0`, `python-dotenv==1.2.4`. Pinned on
  purpose (the reasons are in `docs/claude/layout.md`).
- `requirements-yoloe.txt` is for the watch's detector, and the head's
  measuring program uses its numpy and Pillow. Without it a PC skips 11
  tests and `tests/test_head_measure.py` whole: the laptop's `.venv` has
  it, the desktop's goes without, at the owner's word (2026-12-10). Do
  not install it there unasked.
- `RandomCommands.txt` in the checkout is the owner's own notes file, not
  part of the program: it is in `.gitignore` and is left alone.
- `scripts/pi_photo.py` and `scripts/pi_sound.py` run on a PC, not on the
  Pi.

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
  prompt in `robot/memory.py`, and for the sentence a hands-free
  conversation is told (`prompts.HANDS_FREE_RUN`, see "Hands-free"). Tool descriptions are model-facing text
  too: treat changes with care.
- The shell tool has NO guardrails by the owner's explicit choice
  (2026-11-15): no confirmation, no allowlist, no blocked commands. Do not
  add any unasked.
- An empty reply is an answer everywhere: it ends a conversation. Do not
  bring back the skipping of empty lines unasked.
- A conversation ended by a SPOKEN "bye" or "shut down" (since
  2026-12-10), and only those, powers the Pi off, with no question asked,
  at the owner's request (see "Hands-free"). Hands-free hears whoever
  speaks. The one exception, also the owner's: an interface started with
  `--no-power-off`. The watch started its conversation that way for a
  day; since 2026-12-09 it does not, at the owner's word, and a spoken
  "bye" there powers the Pi off too (see "The watch").
- `manage_memories` has no `delete` and no `roll_back`, at the owner's
  word. Do not add the two actions unasked.
- An instruction's named system prompt replaces the WHOLE built-in prompt,
  as in MyAgent, at the owner's word (2026-11-30). The built-in prompt is
  not a file: neither the window nor `manage_system_prompts` can change or
  delete it, and a run without a named prompt is sent what it always was.
- Only one run of the watch's conversation instruction (`JustChat`) is
  under way at a time, whoever starts it: the owner's word of
  2026-12-27. Each holds a lock from start to end (`robot/single.py`), a
  second one does not begin, and the watch asks first; nor does the
  watch start one beside any other conversation that listens. Do not
  take that out unasked (see "The watch").
- Not built, and not to be built unasked: a key that dictates a reply
  (MyAgent's Mike button), and a mouse at the Pi's own screen.
- In the windowed interface the focus is never left on START: a stray
  Enter must not start a run that costs money. The runs that start
  without START are the one `--start` asks for and the one of a headless
  interface (`--headless`, see "A headless interface").
- `curses` is imported in `robot/tui/screen.py` only, inside
  `CursesScreen`. Anywhere else, the tests on Windows stop importing.
- The agent keeps the main thread (its Ctrl-C handling works through
  signals); the interface's screen has a thread of its own.
- Child runs are limited by free memory and by `spawn.MAX_CHILDREN` (8, for
  the whole tree), the owner's figure. A child is always headless and
  always its parent's own process: `show_window` only shows what it
  writes. Do not have tmux start the child.
- A headless interface (`ui.sh --headless`) is an interface of its own
  every time (`h1`, `h2`, ...), never joins one that is running, and
  writes no state file.
- `hearing.py`, `handsfree.py`, `light.py`, `turns.py`, `head.py` and
  `speaking.py` use the standard library only, and `head.py` imports
  `fcntl` only where it opens the bus (as `curses`, above). xAI's costs are stated in the tools' results and are not in the
  cost log, which is for Anthropic's calls.
- Every pulse of a move in `head.py` is held inside that servo's tuned
  limits, the target and each step on the way (`move()`), and everything
  written inside 500 to 2,500 microseconds (`Board.set_pulse`). What is
  read from the chip or a file never decides that. The ways past a
  servo's own limits are `head.sh tune`, `head.sh pulse --wide` and,
  since 2026-12-26 at the owner's word, a session's measuring program
  (`scripts/head_measure.py`), on purpose, for finding them: no tool has
  any of them. A change writes to the chip through `move()` and
  `set_pulse` only. `move_head` and
  `head_position` are offered only where the board answers and `pan` or
  `tilt` has been tuned and saved (see "The head"). The watch turns the
  head by the same rule and the same `move()` (`watch.follow`), and asks
  a listening robot for its microphone first (`robot.turns`).
- No model that looks for a head, a face or glasses is to be made or
  wired in unasked: the owner's word of 2026-12-25. YOLOE on the Pi
  looks for "person", and the face is judged from that box ("The watch",
  "The head follows").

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
- Keep dependencies light: the program was built for boards with 512 MB RAM
  and should still run on one, and nothing that needs compiling on the Pi. The program itself uses the standard library plus the two pinned packages;
  Pillow, where it is installed (with `requirements-yoloe.txt`), is imported
  by `yoloe.py` and `image_edit.py` alone, when they run.
- For any Anthropic API change, load the `claude-api` skill first; model IDs
  and request shapes change often. Test what the API accepts with a paid check
  on Haiku before relying on it.
- The code knows three pieces of hardware beyond the Pi itself, all
  only through the Pi's own programs: a microphone (`arecord`, in
  `hearing.py`), speakers (`aplay`, in `speaking.py`) and, since
  2026-12-15, the listening light (`pinctrl` on GPIO24, in `light.py`,
  switched by the hands-free ear alone; see "Hands-free"). Neither sound
  device is named in the code: each is the first device its program
  lists, unless the `.env` names one (on the Pi,
  `ROBOT_SPEAKER_DEVICE=default` since 2026-12-15). A fourth is in the
  code since 2026-12-21: the head's two servos on
  a PCA9685 board (I2C, address 0x40), the one piece the code reaches
  itself, through the kernel's `/dev/i2c-1`, and not through a program
  of the Pi's (`head.py`). The board is wired since 2026-12-24 and both
  servos are tuned since 2026-12-25 (see "The head"). No other
  motor, no sensor and no camera is wired into the code. Ask before
  assuming any hardware that is not listed here.
- Which pin of the Pi's header has what is in "Target device" ("The
  header's pins") and drawn in `docs/header-pins.svg`, which the README
  shows and the owner wires from. A pin that is taken, freed, or wired at
  last changes the picture, that table and the README in the same commit.
  The picture is seen from above with the SD card's end up, pin 1 at the
  top left: never mirror or turn it.
- Attached since 2026-11-20: a Logitech Brio 100 webcam on one of the Pi's
  USB ports, `/dev/video0`; its microphone is a USB sound card. Since
  2026-12-25 it sits on the head: a servo's move turns what it, and the
  watch, see. Its
  driver, its formats and the command that takes a photo are in
  `docs/claude/pictures.md`, under "The webcam". Nothing in the repo takes
  photos: the robot does that with the shell tool, told how by its
  `take-photo` skill, and looks at the file with the `view_image` tool.
  Photos are personal: never put one in the repo, and on a PC keep them
  out of folders that OneDrive copies (on the laptop Pictures is one).
  `scripts/pi_photo.py` fetches one to `~/RobotPhotos` on either PC (see
  "Pictures"). The same goes for sound recordings from its microphone:
  `scripts/pi_sound.py` fetches one to `~/RobotSound` and plays it (see
  "Sound"). The microphone is also what the `microphone_listen` tool
  listens through (see "Hearing").
- Attached since 2026-12-15: one 4 Ohm 3 W speaker on an Adafruit
  MAX98357A I2S amplifier, wired to the GPIO pins and powered by the Pi
  (see "Sound"). From 2026-11-22 to then: USB-powered stereo speakers on
  the headphone socket. The robot plays files through the speaker with the
  shell tool, told how by its `play-sound` skill, and talks through it
  with the `speak` tool (see "Speaking"). All sound goes through ALSA's
  `default` (a `dmix`, the Pi's `/etc/asound.conf`), into which the service
  `robot-amp-silence` plays silence all the time, so that no sound starts
  with a click; sounds mix. A check plays through `default`:
  `plughw:CARD=MAX98357A` is always busy now. Its level is a software
  volume, `amixer -c MAX98357A sget Speaker`, which the robot sets with
  `voice_settings` when the owner asks it to (see "Speaking"): a setting
  of the Pi, which a session does not change unasked. A check that has to
  change it puts back what was.
