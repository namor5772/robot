# Running and testing: the details

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- A race found that way on 2026-11-19, on Windows only (on the laptop):
  `test_without_answers_the_person_at_this_terminal_is_asked` failed once in
  a full run. On Windows a file that another process has open for reading
  can be neither replaced nor removed, and the two sides of a relay folder
  read each other's files all the time, so the stand-in child died in
  `relay.clear`. `relay._while_not_in_use` now tries again for up to two
  seconds on a `PermissionError`. Linux has no such rule; on the Pi the first
  try is the only one.
- Not found, on 2026-12-10, on the laptop: one full run of the 1,993 tests
  ended `FAILED (failures=1)`, and the eight full runs after it passed, one
  of them with 12 of the 16 cores kept busy, as did 20 runs of
  `test_handsfree` alone (its newest tests wait on threads) and the run on
  the Pi. Which test failed is not known: the command kept only the last
  four lines (`| Select-Object -Last 4`), and that drops the line of dots,
  which shows where the `F` fell, and the `FAIL:` block with its
  traceback. So keep a full run's whole output in a file (`*> FILE` in
  PowerShell, `> FILE 2>&1` in bash) and read the summary from there. The
  laptop's own speed varies a lot: the same suite took 58 to 186 s that
  evening, and the fastest run was the loaded one.
- The whole suite in parts that run side by side (2027-01-01). The test
  files do not depend on one another: each passes in a program of its own,
  and in another order than `discover`'s. Those that start a real tmux
  (`test_spawn`) name its socket by their own process.
  - One program for each file is no gain on the Pi: 114 s with three at a
    time, against 92 s for the suite in one, because every program loads
    Anthropic's library again (4 s there).
  - What helps is a few programs that each load the suite once, as
    `discover` does, and then take one file after another until none is
    left (a file each of them makes in a temp folder, with `O_EXCL`, says
    which are taken), the longest files first (`test_tui_terminal`,
    `test_spawn`, `test_watch`, `test_handsfree`). On the desktop eight of
    them: 26 s against 74. On the Pi 4 three: 46 s against 92, at 54
    degrees at the end. Not four there: the fourth core is for the watch's
    looks and whatever else runs.
  - Hold the number of tests run against the number `discover` finds, or a
    part that fell out goes unseen. A file that skips itself as it is
    loaded (`test_head_measure` without numpy) is one test of the loader's
    own, named for the file; asked for by name (`python -m unittest
    tests.test_head_measure`) it is an error instead.
  - The script was the session's own and is not in the repo.
- On the desktop the Bash tool does not work (see "The two PCs") and the
  PowerShell tool does its job. What was tried there on 2026-11-22, with
  PowerShell 7.7:
  - The unit tests, `ssh pi "..."` and the deploy are typed as they stand in
    `CLAUDE.md`.
  - PowerShell has no `<`. A script is fed to the Pi with `Get-Content -Raw
    script.sh | ssh pi "tr -d '\r' | bash -s"`, a Python one with `... | ssh
    pi "cd ~/robot && tr -d '\r' | .venv/bin/python -"`. The `tr` takes the
    carriage returns out: PowerShell ends what it pipes with one, and a file
    written on Windows can have one on every line.
  - The `tar` pipe further down works as it stands: Windows has a `tar`, and
    this PowerShell hands bytes from one program to the next unchanged. The
    files arrive as they are in the working tree. With git's `autocrlf` on,
    as it is there, `.py` files have CRLF line ends in the working tree,
    which Python on the Pi does not mind; `.sh`, `.conf` and `.sse` have LF
    through `.gitattributes`.
  - The tool refused one whole command before running it: a remote command
    quoted in it held an `rm -rf`, and the tool's safety check spoke of a
    local `Remove-Item`. Steps that remove something on the Pi go into the
    script that is fed over stdin.
  - The same check, the other way round (2026-12-25, twice): one call
    that held a real local `Remove-Item` of a scratch file AND an `ssh ...
    pi "... tr -d '\r' | ..."` line was refused whole, with "Remove-Item
    on system path ''\r'' is blocked". Nothing had run. A local delete
    and an ssh line with that `tr` go into two separate calls.
- The windowed interface has three kinds of test:
  - `tests/test_tui_*.py` except `_terminal` run everywhere, the PCs
    included, on a screen that lives in memory (`tests/tui_fakes.py`:
    `FakeScreen`, and `AppCase` with `drive(...)`). A test is a script of key
    names, `typed("text")`, `Check(function)` to look at the screen so far and
    `Until(function)` to wait for the thread that runs the agent. One call of
    `drive` is one whole session: when the script runs out, every open window
    is gone, so a second call starts again at the main window.
  - `tests/test_tui_terminal.py` starts the real program on a pseudo-terminal
    and sends it real bytes. It needs curses, so it runs on the Pi only (8
    tests, about 30 s) and is skipped on Windows. It gives the program an
    empty API key, with which nothing can be sent.
  - `tests/test_launchers.py` runs `chat.sh` and `ui.sh` with a stand-in for
    tmux that only writes down how it was called: which socket, which
    session, which program with which arguments. Nothing is started. bash
    scripts for the Pi, so it is skipped on Windows too (19 tests).
    `tests/test_autostart.py` and `tests/test_headless_ui.py` use the same
    stand-in (`LauncherCase`) for `ui.sh --start` and `ui.sh --headless`;
    the stand-in answers every `has-session` alike, so "which name is
    free" cannot be told apart there and is tried on the Pi.
  - By hand on the Pi, in a tmux of the check's own (see "The owner uses
    the Pi while work goes on" in `CLAUDE.md`: never the owner's
    `robot-ui`). `ui.sh` takes another socket from the environment:
    `ROBOT_SOCKET=zz-ui ROBOT_TMUX_DETACHED=1 bash scripts/ui.sh`. The
    session in it is still called `robot-ui`. Then `tmux -L zz-ui send-keys
    -t robot-ui F4` (keys by name: `F2`, `Enter`, `Escape`, `M-s` for Alt+S,
    `C-c`), `send-keys -t robot-ui -l -- 'text'` to type, `tmux -L zz-ui
    capture-pane -p -t robot-ui` to read the screen (`-e` keeps the colour
    codes), and `tmux -L zz-ui resize-window -t robot-ui -x 72 -y 24` for
    another window size. Leave a fifth of a second after Escape before the
    next key, or the two are read as Alt+key. Wait for `Waiting for your
    message` in the bottom line before typing a reply. A paid check is cheap
    on an instruction set to `claude-haiku-5-5`. A check that starts no run
    can have a data folder of its own (`ROBOT_DATA_DIR`, exported before the
    tmux server starts). To act as a person at a terminal (joining, Ctrl-B
    keys), run the launcher under `pty.fork()` and write the keys to it.
    Mind the memory: every interface started is another 80 MB or so beside
    whatever the owner has open.
- A job on the Pi that outlasts an ssh command (the card test of 2026-11-19
  took 50 minutes) is started detached, `setsid nohup python3 -u /tmp/x.py >
  /tmp/x.log 2>&1 < /dev/null &`, and ends its log with a line that says so
  (`FINISHED: ...`). A background loop on the PC asks once a minute
  whether that line is there. The job then survives a dropped connection and
  a PC that sleeps. Rehearse such a job small first, and once with a
  fault put in on purpose: a check that cannot fail proves nothing.
- `pgrep -f name` run over ssh also finds the shell that ssh started for the
  command, because the name is in that shell's own command line. Write the
  pattern so that it does not match itself: `pgrep -f 'zz-cardful[l]'`.
  With `pkill -f` the same mistake ends the command itself, silently: on
  2026-12-10 `pkill -f cal_prepare.py` killed the ssh command's shell and
  printed nothing. The bracket helps only if the plain name is nowhere
  else in that command: `pkill -f '[c]al_score'` still killed its shell,
  whose command went on with `f=cal_score`. Stop a job in an ssh command
  of its own, and start the next one in another.
- A command such as `cd X && setsid nohup job > log 2>&1 < /dev/null &`
  puts the whole `&&` list in the background, and that subshell keeps
  ssh's output open until the job ends: the ssh command does not return.
  Write `cd X; setsid nohup ... &`, so that only the job is in the
  background.
- To try unfinished work on the Pi without touching the checkout, copy the
  working tree to a scratch folder and run it there with the checkout's
  Python: `tar -cf - --exclude=.venv --exclude=.git . | ssh pi "mkdir -p
  /tmp/robot-try && tar -xf - -C /tmp/robot-try"`, then `cd /tmp/robot-try &&
  ~/robot/.venv/bin/python -m unittest ...`. Give it `ROBOT_DATA_DIR` of its
  own. It finds no `.env` there, so it cannot make paid calls. The suite
  skips more tests there than the checkout does: the launcher tests that
  start the real program (two of `InsideTmux`, and the six of `ui.sh
  --headless`) need `.venv/bin/python` in the folder they are run from,
  and the copy has none (their reason says so with `-v`). `ln -s
  ~/robot/.venv /tmp/robot-try/.venv` gives it one, and then nothing is
  skipped that the checkout runs. Remove the copy afterwards.
  - This is the place for code that Windows cannot run, BEFORE it is
    pushed (see `CLAUDE.md`, "Running and testing"). A run in the copy
    that has no key ends in `error` at once, which is itself a path worth
    seeing: it showed that a headless interface closes after a failed run.
  - With Git Bash the script for the Pi comes from a file: `ssh pi "bash
    -s ARG" < script.sh`, or `... .venv/bin/python -" < script.py`. Not a
    heredoc typed into the Bash tool (see `CLAUDE.md`).
- A check that waits for a process with `tail --pid`, or looks whether one
  "is still there", is fooled by a process that has ended and was not
  waited for by its parent: it stays in the kernel's list until then. A
  check that starts a `sleep` to stand in for a child must `wait` for it.
- Watching a screen from a check: `tmux -L zz-ui capture-pane -p -t
  SESSION:` in a loop, keeping the last capture that was not empty, shows
  what an interface had on it just before it closed (used for the
  headless interface on 2026-11-28). `tmux show-environment -g` shows what
  a tmux server was started with, and `list-clients -F '#{session_name}'`
  which session a watcher is on.
- Two runs of one instruction started by a script in the same second are
  a real case now that headless starts exist: that is how the shared
  saved-chat name was found (see "Cost, chats, records").

## More about checks

Moved here from `CLAUDE.md`, "Running and testing", on 2026-12-11.

- `tests/fakes.py` has a fake client that scripts the model's replies
  (`FakeClient`, `reply`, `tool_use`, ...), a piped console and a terminal
  console. `tests/test_wire.py` drives the real SDK over a mock network with
  recorded replies in `tests/fixtures/*.sse`; `tests/record_fixtures.py`
  re-records them (paid, a few cents; it scrubs signatures and ids).
- `--dry-run` prints the exact first request; `--debug` prints every request.
- Paid checks that need saved instructions or skills create them in
  `~/robot-data` with names starting `ZZ ` (instructions) and `zz-` (skills),
  through a small script fed over stdin that uses `robot.instructions` and
  `robot.skills`, and remove them afterwards. The chats and cost-log lines of
  those checks are left in place: they are a true record of what was spent.
- A paid check whose shell commands must not touch the owner's folders (a
  recording, a photo, a file to play) runs the real program with `HOME` set
  to a scratch folder and `ROBOT_DATA_DIR` to the real data folder. The key
  is still found (`.env` is looked for beside the code, not in the home
  folder), the real skills and instructions are used, and the chat and its
  cost are recorded as for any run. Only the `~` of the shell tool leads
  elsewhere: `~/robot-sound` and `~/robot-photos` are then the scratch
  folder's. Done on 2026-11-23 for the `play-sound` skill (see "Sound").
- A check that runs a conversation with Hands-free on gets a data folder of
  its own (`ROBOT_DATA_DIR`). Since 2026-12-27 such a run says in its
  in-progress record that it listens, and the watch, which reads the records
  of the owner's data folder, then starts no conversation for whoever comes
  into view and uses their arrival up (see "The watch", "The conversation
  with whoever comes into view"). With `XAI_API_KEY` set to nothing for the
  check, such a run neither opens the microphone nor speaks, and still says
  that it listens: that is how the record was tried on the Pi that day.
  Since later that day it also holds the lock of the one conversation that
  listens (`robot/single.py`), so in the owner's data folder it would keep
  the owner's own conversations, the watch's `JustChat` among them, from
  starting at all. The locks are per data folder, like the records.
- A check of `search_chats` in a real run (2027-01-01; see "Finding
  earlier conversations") has a data folder of its own: made-up chats in
  its `saved_chats`, named after the instruction that runs (its search
  space is its name), the model's two files copied into its `recall`, and
  a memory that is empty, or the run answers from that. Nothing of the
  owner's conversations is then read, sent or printed.
- To check that two runs share the prompt cache, start them within five
  minutes of each other: the second one's first `call 1:` line should show a
  large `cache_read` and a small `cache_write`.
- Which part of the sound a check of a listening conversation uses is
  chosen by three variables, exported before its tmux server starts
  (2026-12-29). `XAI_API_KEY` set to nothing: neither microphone nor
  speaker, and nothing said. `ROBOT_MIC_DEVICE` naming a device that is
  not there (`zz-none`): the reply is said through the speaker and no
  microphone is opened (the recorder ends at once, and the screen says
  that it is trying again). `ROBOT_SPEAKER_DEVICE=null`: the microphone
  is really opened and what is said goes to ALSA's `null`, unheard. The
  rules for the speakers and the microphone in `CLAUDE.md` hold for the
  last two.
- A check that times a start reads three things (2026-12-29; see
  "Hands-free", "The busy light", the last point): the pin of a light,
  with `pinctrl get` every 20 ms or so, on GPIO23, which has nothing on
  it, named as the busy light (`ROBOT_BUSY_LIGHT_PIN=23`) and put back
  to `ip pd` after; the time of the lock file in the check's `locks`,
  which is written in the moment the lock is taken; and the program's
  own start, field 22 of `/proc/PID/stat`. A robot that speaks is one
  process named `aplay`: the silence service's player has another name.
- A copy of one of the Pi's units for a check goes into
  `/run/systemd/system` (gone at a restart), with a `daemon-reload` after
  it is written and after it is removed (2026-12-29; see "The watch",
  "In a unit of its own"). The keys reach it through
  `EnvironmentFile=~/robot/.env`. By systemd's own rule what that file
  sets wins over the unit's `Environment=` lines (as remembered of its
  manual, not tried), so the check's own values for names the file has
  too were set by what the unit ran (`os.environ` in its script).
  `journalctl -u NAME --since TIME -o cat` is what systemd said of it.
- What a saved chat holds of a tool call: the `.txt` the call as one
  line, the `.json` the call and what came back (2026-12-29). So what a
  command of the robot's own printed is in the `.json` alone.
- Something that may only be done while no run of the owner's is in
  progress, when one is: a loop on the PC that asks the Pi every 20
  seconds and does it at the first answer without a run, started in the
  background, with an end of its own (so the robot's memory was written
  on 2026-12-29: see "Memory", "A second correction by a session"). Not
  a job left on the Pi: what it does is then done unseen if the session
  has ended, and `/tmp` there does not outlast a restart.

## Behind the rules

Moved here from `CLAUDE.md`, "Running and testing", on 2026-12-27, when
that file was cut down to the rules themselves. What happened, and when,
behind each of them. The rules are there; nothing here is a rule.

- What a paid check costs: a whole chat on `claude-haiku-5-5` is well
  under a cent. The default Opus chat costs about 7 cents to start (about
  14,000 tokens written to the cache with Meta on, measured on
  2026-11-28, see "State on 2026-11-28"; `web_fetch` added about 500 on
  2026-12-12).
- The tools a check's instruction blocks: on 2026-11-28 a check's child,
  told to "count aloud", spoke through the speakers unplanned (see "Meta
  tools and child runs"). `move_head` is on the list since 2026-12-25,
  the day from which every run is offered it.
- Code that Windows cannot run, tried on the Pi before the push: the
  first `show_window` went out untried on 2026-11-27, the Pi not being
  reachable, and failed on the Pi's tmux the next morning (see "Meta
  tools and child runs").
- The power-off: the real `sudo poweroff` ends the session's own access
  to the Pi, and the Pi stays off until the owner gives it power again.
  Then `ssh pi` times out, and so does a deploy: what was pushed
  meanwhile reaches the Pi with the next deploy after it is back (as on
  2026-11-25, when a docs commit waited that way).
- The owner's two tmux sockets: on 2026-11-18 a check that used
  `robot-ui` was running when the owner opened the interface: they were
  joined to the check's session, and it closed under them four seconds
  later. Eight seconds earlier, the check's `kill-server` would have
  ended a session of theirs.
- The webcam as one device: on 2026-11-22 a test's recording started in
  the second in which a run of the owner's was taking a photo: `arecord`
  said "Unable to install hw params" and the kernel `usb_set_interface
  failed (-71)`. The run's photo was unharmed, the kernel reset the
  webcam at its next use, and 24 further tries with nothing else going on
  all worked.
- The watch and the head: a look of YOLOE's turns the head since
  2026-12-25, and the home it goes back to, pan 0 and tilt 25 up, is the
  owner's word of 2026-12-27 (see "The watch", "The head follows").
- A limp servo's first move: on 2026-12-26 a burst of three pulses was a
  whole move at full speed (see "The head", "Fixed to the base, and tuned
  again, 2026-12-26").
- Heat: four of the owner's looks crashed during a check on 2026-12-10,
  one of them with two cores busy at 75 degrees (see "Target device").
- A race: one of the tests that start real processes (`test_spawn`,
  `test_costs`) was timing-dependent on a busy Pi and was fixed on
  2026-11-16. Running the suite with all four cores loaded brought that
  one out.
- Heredocs: on the laptop, long heredocs with quotes passed to the Bash
  tool have broken several times, and backslashes in them are rewritten
  (a `\x11` in a heredoc reached the file as the control character
  itself). It broke again on 2026-11-28, on a Python heredoc with quotes
  in it.
- A commit message with double quotes in it, given to `git commit -m` in
  PowerShell 5.1 on the laptop (2026-11-26): the quotes are dropped on
  the way to git, which then takes the words for file names ("pathspec
  ... did not match") and commits nothing.
- An edit in the Pi's checkout, which a deploy's pull refuses: the robot
  can make one with its shell, and `JustChat` did, at the owner's word,
  on 2026-12-10 (see "The watch", "Every ten seconds").
