# State on 2026-11-18

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- The instruction library on the Pi holds `Default` (Opus, Medium, Convo on,
  Meta on) and `Zero state chat` (Opus, Medium, Convo on, Meta off, no text).
  The owner moved both from Low to Medium that evening, in the Instruction
  Editor.
- The Pi had two skills on that day, both made by the owner in chats, in
  `~/robot-data/skills`:
  - `robot-identity` (enabled, so its text is in every run's system prompt):
    the robot's name and one sentence on what it is. Since 2026-11-24 the
    name and the character are in the fixed prompt instead (see "The
    system prompt"), and the skill holds only how to reply (briefly, and
    aloud before typing) and that the voice can be changed.
  - `wifi-monitor` (on demand, fetched with `get_skill`): describes a Wi-Fi
    monitor the robot set up on 2026-11-18. That monitor is not part of this
    repo: a bash loop in `~/wifimon` that pings the gateway every 10 s, logs
    each change to `~/wifimon/wifi.log`, and starts at boot from the user's
    crontab.
- A third skill since 2026-11-20, `cpu-temp` (on demand), made at the owner's
  request to stand in for the removed `get_cpu_temperature` tool: it gives
  the model the one shell command that prints the CPU temperature the way
  the tool did ("45.1 degrees Celsius"), and says when to run it. It was
  created with a script fed over stdin that calls `manage_skills`. It was
  made enabled, and the owner had it set to on demand the same day: a
  reading now takes a `get_skill` call and then the shell command (three
  model calls in all, where the tool took two). It needs `run_shell_command`: an instruction
  that blocks that tool cannot read the temperature.
  - Its one sentence "for scale" gives the board's own figures. Since
    2026-11-23, at the owner's request, it says that the 3 A+ starts to
    slow down at 60 degrees, its clock dropping from 1.4 to 1.2 GHz
    (measured, see "Target device"), and further from 80, with 85 as the
    limit (the documentation). Until then it said 80, as on the Zero 2 W.
  - The change was one line, made through `manage_skills` with a script
    fed over stdin that left the rest as it was, and tried with a paid
    question on Haiku ("How hot are you right now, and is that hot for
    you?"): a reading of 45.1 degrees, "comfortably cool", and that the
    clock does not slow down until about 60.
- A fourth skill since 2026-11-20, `take-photo` (on demand), made the same
  way at the owner's request: one shell command that takes a 1920 x 1080
  photo with the webcam (see "The webcam") and saves it as
  `~/robot-photos/photo_<date>_<time>.jpg` on the Pi, printing "saved PATH"
  or "no photo". Its second step is the `view_image` tool (see "Pictures"),
  with the path the command printed: that is how the robot sees. The skill
  tells the model to describe only what it has looked at, and to take a new
  photo to see what is in front of it now. Its first version, from before
  that tool existed, said that the robot could not look at photos.
- The owner's instruction `WebcamTest` ("Take a photo and tell me what you
  see", Sonnet 5.5, with `take-photo` and `cpu-temp` enabled for its runs)
  was run on 2026-11-20: a photo, `view_image`, and a description that
  matched the picture, in three calls for $0.04.
- A fifth skill, `record-sound` (enabled, so its text is in every run's
  system prompt), was on the Pi on 2026-11-22: one shell command that
  records with the webcam's microphone (see "Sound") and saves
  `~/robot-sound/sound_<date>_<time>.wav` on the Pi, printing "saved PATH"
  with the length and size, or "no recording". It tells the model that it
  cannot listen to a recording, and never to describe or guess what one
  holds; since 2026-11-23 it sends the model to `microphone_listen` for
  speech (see "Hearing"). It also has two commands that take a photo and record in
  one go (see "Sound").
- A sixth skill since 2026-11-23, `play-sound` (on demand), made at the
  owner's request with a script fed over stdin that calls `manage_skills`:
  one shell command that plays a WAV file through the speakers on the
  headphone socket (see "Sound"), printing "played PATH in N seconds" or
  "nothing played" with the reason. It tells the model that it cannot hear
  what it plays, and that "played" only means that the sound was sent.
  - `WebcamTest` carries a skill list of its own, and a skill made after
    such a list was saved is off in that instruction's runs. So the skill
    was added to that list as enabled, through `manage_instructions`. That
    was not asked for in so many words: the owner was told.
  - The three other instructions with a list of their own were left alone.
    The skill is off in their runs, and by the code such a run says so in
    a warning at its start, as for any skill its list does not name.
- Because one skill is on demand, every run now also offers `get_skill`.
- The modes above are as each skill was made. The owner changes them in the
  Skills Manager: on 2026-11-24 `take-photo` was enabled, not on demand, and
  `robot-identity` went off and on again that day (see "The system
  prompt"). The next point says where to look.
- `.venv/bin/python -m robot.main --skills` and `--list` on the Pi show the
  current skills and instructions; check there instead of trusting this list.
- The figures of this point are of 2026-11-26; those of 2026-11-28 are at
  the end of this file.
- 1,645 tests pass (counted on 2026-11-26, on the laptop and on the Pi).
  On the Pi 2 are skipped, on Windows 67, among them the 16 of the
  autostart script (bash), the 7 of hands-free
  at the chat's prompt (they need `select`), the 13 of the Wi-Fi
  service (bash), the 8 real-terminal tests (they need curses), the 19
  launcher tests (they need bash) and 3 that build a real tree of child runs
  (they need the kernel's list of processes). `tests/test_spawn.py` starts real
  processes and is the slow one on the laptop, where starting and stopping a
  process takes a second or so: about a minute there, 12 s on the Pi (the
  Zero 2 W). The whole suite takes 35 s on the desktop, and on the Pi 80 s
  on the Zero 2 W and 70 s on the 3 A+.
- The windowed interface was added on this day. Its state is in
  `~/robot-data/tui_state.json`. The owner used it the same evening, over SSH
  from the laptop and at the Pi's own screen.
- On 2026-11-19 the Pi moved from its 16 GB card to a 32 GB one (see "Target
  device"), and the owner ran three interfaces at once at its own screen.
- On 2026-11-22 the Pi was put on another Wi-Fi network (see "Getting back on
  the Wi-Fi"), and the desktop became the second PC the repo is worked on
  from (see "The two PCs"). In the evening of that day the SD card went from
  the Pi Zero 2 W into a Raspberry Pi 3 Model A+ (see "Target device").
- Two tools use hardware since 2026-11-23: `microphone_listen` (the
  webcam's microphone, see "Hearing") and `speak` (the speakers, see
  "Speaking"). There is none for anything else. The one there was before,
  `get_cpu_temperature`, was removed on 2026-11-20 at the owner's request: the model reads the sensor
  with the shell tool when asked (`/sys/class/thermal/thermal_zone0/temp`,
  or `vcgencmd measure_temp`). An instruction that still has the name in its
  `blocked_tools` is unharmed: the Instruction Editor keeps a blocked name it
  does not know.

## State on 2026-11-28

Read from the Pi that morning, and from the code.

- The program: the chat (`robot.main`), the windowed interface
  (`robot.tui`) with its Instruction Editor, Skills Manager and Memories
  window, fourteen tools (nine ordinary ones and the five Meta tools),
  hands-free, the start with the Pi, memory with named memories, child
  runs with `show_window`, and since that day `ui.sh --headless`.
- Eight skills on the Pi (`--skills`): `robot-identity` enabled, and on
  demand `cpu-temp`, `play-sound`, `record-sound`, `share-price`,
  `take-photo`, `weather` and `wifi-monitor`. So against the list above:
  `record-sound` is on demand now and no longer in every prompt,
  `take-photo` is on demand again, and `share-price` and `weather` are
  the owner's own, made since, and not described in these notes.
- By the evening of the same day `--skills` said all eight were enabled:
  the owner sets the modes. `Default` then carried `skill_modes` of its
  own (`robot-identity` disabled, the other seven on demand) and was on
  `claude-sonnet-5-5` at Medium with Meta and Convo on and no memory, so
  a plain chat's prompt had the seven descriptions and no skill's full
  text: block 1 was 3,470 characters and block 2 was 279 (`--dry-run`).
  The token figures further down were measured that morning, with the
  modes as in the point above.
- Autostart is on. The first interface's `tui_state.json` names the
  owner's `HandsFreeChatAgent` with Hands-free ticked, so that is what a
  start of the Pi runs. `tui_state_2.json` and `tui_state_3.json` are
  there from the three interfaces of 2026-11-19.
- The data folder holds `agent_instructions.json`, the cost log (260
  lines), `autostart_on`, `memory`, `runs`, `saved_chats`, `skills`,
  `tmp`, `tui_errors.log`, the three state files and
  `voice_settings.json` (so a voice has been chosen). It also holds a
  `system_prompt_boilerplate.txt` that nothing in the program reads or
  writes: the owner's, left alone.
- The card: 29 GB, 3.0 GB used. tmux 3.5a, Python 3.13.5.
- The size of a request: the first call of a run on the Pi wrote 13,756
  tokens to the cache with Meta on (a plain instruction, the eight skills
  as above), 9,803 with Meta off, and 6,815 with Meta off and five tools
  blocked (the three sound tools, the shell and `view_image`). On Haiku
  5.5 those first calls cost 0.18, 0.13 and 0.09 cents; the first of them
  on Opus 5.5 is about 7 cents (the cache write alone, at $5 a million).
- 1,684 tests pass (2026-11-28, on the laptop and on the Pi). On the Pi 2
  are skipped (they need a file system that ignores capitals), on Windows
  75: besides those listed above, the 6 of `ui.sh --headless` (bash) and
  the 2 that open a child's window in a real tmux. The whole suite takes
  33 s on the laptop and 89 s on the Pi 3 A+ (70 s on 2026-11-23, with
  fewer tests). Counted by file with `grep -c "    def test_"`: the
  largest are `test_costs` (162), `test_skills` (152), `test_models`
  (120) and `test_tui_app` (103).
- What was done on 2026-11-27 and 2026-11-28, each in its topic's file:
  `show_window` for `run_instruction` ("Meta tools and child runs"), the
  scripts by name on the Pi ("The scripts by name"), `ui.sh --headless`
  ("A headless interface"), saved chats that no longer share a name
  ("Cost, chats, records"), and the README brought up to date: it has a
  section "Every way to start a run", and sections on the models, the
  costs, the files and the environment's settings.
- 2026-11-30: an instruction's own system prompt ("System prompts",
  `docs/claude/prompts.md`): named prompts in `~/robot-data/agent_prompts`,
  the editor's Prompt list, the System Prompts window (F7) and
  `manage_system_prompts`, the sixth Meta tool, and later that day a
  Prompts button on the main window. 1,788 tests on the laptop (75
  skipped) and on the Pi (2 skipped) that day, 90 of them in
  `test_system_prompts`. Checked live on the Pi; no prompt of the owner's
  exists yet, and no `agent_prompts` folder.
- The Pi could not be reached on the evening of 2026-11-27 (see "Reaching
  the Pi", and `docs/claude/pcs.md`) and answered again the next morning
  at its old address. Why is not known: nothing was looked at before it
  was back.
- 2026-12-06: a diary entry has one heading ("Memory",
  `docs/claude/memory.md`). The keeper's own heading is kept out of its
  entry, a diary that already holds such lines reads as one entry per
  conversation, and the keeper's prompt says that the heading is the
  program's. 1,804 tests on the laptop (75 skipped), 16 of them new in
  `test_memory`. The Pi could not be reached at first; that evening it
  was back: deployed, and the same 1,804 tests pass there (2 skipped).
  The four second headings in the Pi's diaries were then taken out by
  hand, at the owner's request (a backup is on the Pi). The Pi's
  interface was started again at 17:45 that evening, by hand over ssh,
  after the change had arrived, and has it since: the restart the owner
  then asked for was not needed (see "Starting by itself").
- 2026-12-06, later that evening: the two budgets of a memory doubled at
  the owner's request ("Memory"): the keeper is asked for under 6,000
  words, and a memory is cut at 80,000 characters. 1,810 tests on the
  laptop (75 skipped), 6 of them new in `test_memory`. Deployed the same
  evening: the same 1,810 pass on the Pi (2 skipped). The
  interface that was open there keeps the earlier budgets until it is
  started again.
- 2026-12-07: the goodbye after a spoken end word is the robot's own, at
  the owner's request ("Hands-free", `docs/claude/handsfree.md`): one more
  call in the conversation asks the model for it, and the two fixed
  sentences are what is said when that fails. 1,818 tests on the laptop
  (75 skipped), 8 of them new in `test_handsfree`. Tried on the Pi in a
  scratch copy with two paid checks, without sound, before it was pushed.
  Deployed that day: the same 1,818 pass on the Pi (2 skipped). No
  interface was open there, so the next one started has it.
- 2026-12-08: the Pi is a Raspberry Pi 4 Model B with 4 GB since the day
  before; the owner moved the card (see "Target device", where what was
  measured is). The notes and the README were brought up to it; no code
  changed. The 1,818 tests pass there in 63 s (2 skipped). The laptop's
  `pi` entry got the board's new address; the desktop's still has the
  old one. The Pi's `cpu-temp` skill got the Pi 4's figures the same day
  (80 degrees, not 60), and the speakers, the microphone and the camera
  were tried on the new board and work. Still of the 3 A+: every figure for the memory of one program.
- 2026-12-08, later: the watch, at the owner's request ("The watch",
  `docs/claude/watch.md`): a timer runs a look through the camera every
  minute, the instruction `Watch` answers PERSON or NOBODY, and a sentence
  is spoken when that changes. New: `robot/watch.py`, `scripts/watch.sh`,
  the timer in `deploy.sh`, and `autostart.sh boot` starts nothing while
  the watch is on. 1,861 tests on the laptop (79 skipped), 43 of them new
  in `test_watch`. Tried on the Pi in a scratch copy with paid looks
  before it was pushed. Deployed (twice, for the new step): the same
  1,861 pass on the Pi (2 skipped). The watch was switched on there at
  11:26 and LEFT ON, as the owner had asked for it. At the owner's word
  the Pi was restarted at 11:53 and the watch came back by itself.
- 2026-12-08, after that: the watch looks whatever else runs and only
  holds its sentence while the microphone or the speakers are in use, and
  autostart no longer stands back for it (the owner's choice, see "What
  it waits for" in `docs/claude/watch.md`).
- 2026-12-08, afternoon: the watch starts a conversation (`JustChat`)
  with whoever comes into view and ends it when they have gone, and in
  it a spoken "bye" does not power the Pi off; `robot.tui` has
  `--hands-free` and `--no-power-off` for that (see "The conversation
  with whoever comes into view" in `docs/claude/watch.md`). 1,881 tests
  on the laptop (78 skipped), 20 of them new. Tried on the Pi in a
  scratch copy first, a spoken "bye" through the speakers included.
  Deployed (twice, for the service's new line): the same 1,881 pass on
  the Pi (2 skipped). The watch is on; nobody had come into view by the
  time the session ended, so the first real arrival is still to come.
  It came at 15:58: greeted, `JustChat` started, ended by the watch at
  16:05 after three minutes of nobody (11.7 cents); and again at 17:24
  (9.5 cents). By 17:50 the 384 looks of the day had cost 8.4 cents.
- 2026-12-08, evening: the watch plays its two sentences from sound
  files it makes once (see "The sentences as sound files"). 1,886 tests
  on the laptop (78 skipped), 5 of them new. Later that evening the
  sentence for somebody in view became "Let us have a chat".
- 2026-12-08, late evening: an idle interface opened by hand as
  `--session watch` kept the watch's conversation from starting. Since
  then each conversation has a name of its own, `watch-HHMMSS` (see
  "The conversation with whoever comes into view"). 1,890 tests on the
  laptop (78 skipped), 2 of them new. Tried on the Pi in a scratch
  copy first. The owner's word on silence that evening: it does not end
  the conversation.
- 2026-12-09, early morning: the watch's photo is 640 x 360 by default
  (a look about 0.01 cents, 426 tokens of picture, seen in the cost
  log from 05:04), and its sentence for nobody is "I see nobody so
  I'll stop listening". Both at the owner's word, after the first
  day's costs were put before them (see "What was measured" in
  `docs/claude/watch.md`). The same 1,890 tests. Later that morning,
  also at the owner's word: a spoken "bye" in the watch's conversation
  powers the Pi off again, as in every other one. And a fix: after a
  restart of the Pi the watch's first look speaks and starts the
  conversation (what it had seen before the restart no longer counts).
  1,892 tests, 2 of them new. Then, at the owner's word, the watch no
  longer says "Let us have a chat" before a conversation it starts:
  the conversation greets by itself. 1,893 tests. The README was
  reviewed against the code and the Pi and brought up to date, mostly
  about the watch, and `watch.sh status` reads `.env` as a look does.
  1,894 tests on the laptop (78 skipped) and on the Pi (2 skipped).
  Last that morning: in a conversation that starts hands-free the
  program says the replies itself, one call for a reply in place of two
  (see "The program says the replies" in `docs/claude/handsfree.md`),
  and the owner's `JustChat` no longer asks for `speak`. 1,907 tests.
  Seen working in a conversation of the owner's at 08:07. Then: the
  watch says "I see nobody so I'll stop listening" only when it ends a
  conversation itself or one is still running, not after one the
  person ended. 1,912 tests.
- 2026-12-09, evening: the owner's `Zero state chat` (no tools, no
  skills) still knew the time. It had `memory` on, and the memory's
  block says "It is now ..." and carries the shared memory and diary
  (see "Memory"). A session switched its memory off on the Pi, through
  `robot.instructions`, at the owner's complaint ("it should be zero
  state and not know the time"); a dry run then showed no tools and
  only the "About this run" paragraph. Its earlier runs are still in
  the shared diary. No code changed.
- 2026-12-10: what the watch's first two days cost, read from the cost
  log, the saved chats and free token counts (see "What the first two
  days cost" in `docs/claude/watch.md`). No code changed.
- 2026-12-10, later: a spoken "shut down" powers the Pi off as a spoken
  "bye" does, at the owner's word (see "Hands-free"). 1,919 tests on the
  laptop (78 skipped) and on the Pi (2 skipped), 7 of them new. Tried on
  the Pi without sound: xAI's speech-to-text writes it "Shut down.".
- 2026-12-10, later still: the stray temp file in `runs/` was removed at
  the owner's word, and then, also at their word, the start-up clean-up
  removes such files itself once their run has gone (see "Cost, chats,
  records" in `docs/claude/agent.md`). 1,926 tests on the laptop (78
  skipped) and on the Pi (2 skipped), 7 of them new; tried on the Pi with
  real processes in a scratch folder.
- 2026-12-10, afternoon: the watch can look with YOLOE on the Pi itself
  in place of the API, at the owner's request, chosen for every look by
  `ROBOT_WATCH_DETECTOR` in `.env` (see "Looking with YOLOE" in
  `docs/claude/watch.md`): `robot/yoloe.py`, `scripts/yoloe_export.py`,
  `requirements-yoloe.txt`. Size s and a score of 0.20 were chosen
  against the API's verdicts on 44 of the robot's photos. 1,971 tests on
  the laptop (78 skipped) and on the Pi (2 skipped), 45 of them new; all
  of them also passed on the Pi in a scratch copy before the push. The
  check's sustained load made four of the owner's looks fail (see
  "Target device"). The Pi's watch looks with YOLOE since 14:28 that day:
  `ROBOT_WATCH_DETECTOR=yoloe` in its `.env`.
- 2026-12-10, late afternoon: with YOLOE the watch looks every ten seconds
  and ends its conversation once nobody has been seen for a minute, at the
  owner's choice; the API's looks stay at one a minute, with three (see
  "Every ten seconds" in `docs/claude/watch.md`). The robot's own
  `JustChat` had already put the timer on ten seconds, by editing
  `deploy.sh` in the Pi's checkout at the owner's word; the commit carries
  the same timer, and that edit was put back.
- 2026-12-10, evening: hands-free starts a recorder that ended by itself
  again, after 3 s and up to five times in a row, at the owner's word (see
  "A recorder that ends by itself" in `docs/claude/handsfree.md`). 1,985
  tests on the laptop (78 skipped) and on the Pi; tried on the Pi's real
  microphone (a killed recorder replaced in 3.3 s; five recorders started
  during the watch's photo, all working). Then, also at the owner's word, a
  microphone that cannot be opened as listening begins is tried again the
  same way; only a missing recorder program or key is not. 1,987 tests on
  the laptop (78 skipped) and on the Pi.
- 2026-12-10, evening, later: the watch stays quiet when somebody leaves a
  conversation they ended themselves that is still finishing (its goodbye,
  its remembering), at the owner's word: the run says so in its
  in-progress record, which the watch reads (see "Every ten seconds" in
  `docs/claude/watch.md`). 1,993 tests on the laptop (78 skipped) and on
  the Pi.
- 2026-12-10, night: the notes and the README gone over in detail at the
  owner's request ("update docs in detail") and brought up to the day's
  changes, mostly the looks every ten seconds. The README's watch section
  is "Watching: a look through the camera every ten seconds" (its two
  references follow), and it says what YOLOE's looks cost and leave
  (nothing: no call, no saved chat, no cost-log line), that a larger
  photo gains YOLOE nothing (it scales every photo to 640 x 360), the
  hands-free bottom line's fourth notice, and what `runs/` and
  `/tmp/robot-watch/` now hold. In the notes: the ear's overview and the
  light's plan know `reopening` (`handsfree.md`), how a conversation ends
  and when `ending` is written (`agent.md`), the current command of the
  watch's conversation and the minute's end where three minutes stood
  (`watch.md`), the heat of the looks every ten seconds (`hardware.md`),
  "shut down" beside "bye" (`interface.md`, `memory.md`), and the two
  index lines in `CLAUDE.md`. The docstrings of `robot/watch.py` say
  that the timer runs `tick`. No behaviour changed: the same 1,993 tests
  pass on the laptop (78 skipped) and, after the deploy, on the Pi (2
  skipped, 68 s, 57 to 61 degrees). One run on the laptop had a single
  failure that eight more runs did not repeat; which test it was is not
  known (see `docs/claude/testing.md`).
- 2026-12-11: with YOLOE the watch looks every twenty seconds in place of
  every ten, at the owner's word (see "Every twenty seconds" in
  `docs/claude/watch.md`). The end of its conversation stays at a minute
  of nobody: the fourth look in a row. Tried on the Pi in a scratch copy
  before the push (the watch's 103 tests). The deploy was run twice, the
  second writing the timer (`Setting up robot-watch.timer...`); the watch
  was on throughout and nothing was restarted by hand. Seen in the
  journal: looks at 05:40:35 and :45 by the old timer, one extra at
  05:40:56 as systemd took the new unit, then 05:41:05, :25, :45 and
  05:42:05, and `watch.sh status` says "every twenty seconds". The same
  1,993 tests pass on the laptop (78 skipped) and on the Pi.
- 2026-12-11: `edit_image`, at the owner's request: an image file edited
  in one call with Pillow (rotate, flip, crop, resize, grey, the four
  adjustments, blur, auto contrast, text), the original kept, the answer
  in words with no picture sent back (see "Editing a picture" in
  `pictures.md`). Offered where Pillow is, so on the Pi; the watch's
  instruction blocks it. 2,030 tests pass on the laptop (78 skipped)
  and, after the deploy, on the Pi (3 skipped: the usual two and the
  font-file test, the Pi having no fonts; 67 s, 55.5 degrees). A paid
  check on the Pi, in a scratch data folder and on a made-up picture in
  `/tmp` (both removed): `claude-haiku-5-5`, asked to turn a 640 x 360
  picture to portrait and caption it, made one call with both steps,
  named the corner the marked square had moved to from the geometry and
  said that it had not looked (US$0.0024); the file read back right. No
  interface was running, so none was restarted.
- 2026-12-11: `edit_image` compared with MyAgent's, on the laptop, with no
  change to the code: the same schema and the same pictures (fourteen
  edits, pixel for pixel), the differences being the picture MyAgent sends
  back, the description's wording and where a relative path starts (see
  "Editing a picture" in `pictures.md`). A sentence in the description
  pointing to `view_image` for crops and placed text is the owner's to
  decide; not added.
- 2026-12-12: `edit_image`, two faults in a turn by an odd angle put right
  at the owner's word, as in MyAgent's copy the same day (see "Editing a
  picture" in `pictures.md`). A CMYK picture's new corners came out black
  and are white now. And the `degrees` field, which promised "corners
  transparent, or white in a JPEG", says what a saved file gets: white
  without transparency, transparent with an alpha channel as PNG, WebP or
  TIFF, in words the owner was shown first. Measured in this repo's own
  `.venv` before the change (Pillow 13.0.0, where MyAgent's has 12.1.1):
  the same results in both. What the measuring also found, and nobody
  asked to change, is listed there. 2,035 tests pass on the laptop (78
  skipped), 5 of them new in `tests/test_image_edit.py`; the two for the
  faults failed before the change. After the deploy the same 2,035 pass
  on the Pi (3 skipped; 67 s, 57.4 degrees at the end), run as a detached
  job; its log and the tests' stale tmux socket were removed from `/tmp`
  afterwards. The tool itself, on the Pi, on a made-up CMYK picture in
  `/tmp` (removed again): a turn by 30 degrees wrote white corners, at no
  cost. The watch started a hands-free conversation in the minute of the
  deploy (07:56:45 by its session name), and the tests ran beside it: it
  was left alone, was still running when they had ended (seen at
  07:59:21), and keeps the code it loaded until it ends.
- 2026-12-12, later: a result saved as GIF keeps what is clear in the
  picture, at the owner's word, as in MyAgent's copy the same day (see "A
  GIF keeps what is clear" in "Editing a picture", `pictures.md`). One of
  the things the morning's measuring had found and left: a GIF with a
  transparent colour came back solid after a turn by an odd angle, a
  resize, an adjustment or text, and a PNG with an alpha channel saved as
  `.gif` lost its transparency. The picture now gets up to 255 colours
  and one more palette entry, the clear one, for every pixel less than
  half solid. So the new corners of a turn are clear in a GIF too, and
  the `degrees` field names GIF beside PNG, WebP and TIFF, its other
  words unchanged. 2,042 tests pass on the laptop (78 skipped), 7 of them
  new in `tests/test_image_edit.py`; eight tests failed before the change
  (five of the seven, the two corner tests whose GIF lines were turned
  round, and the one for the field's wording). On the Pi after the
  deploy, the watch had a hands-free conversation running (begun at
  08:30:45 by its session name), so only light checks were made beside
  it: the 49 tests of `tests/test_image_edit.py` (1 skipped, 1.7 s), and
  the tool itself on a made-up GIF of 2,000 clear pixels in `/tmp`
  (removed again), which kept 500 after a resize to half, 2,000 after a
  brightness step and 24,111 after a turn by 30 degrees, the laptop's
  figures. The whole suite waited for that conversation to end, which it
  had by the next look: the same 2,042 tests pass on the Pi (3 skipped;
  67.7 s, 56.4 degrees at the end), with no run in progress when they
  started or when they had ended. Their log and the tests' stale tmux
  socket were removed from `/tmp`; nothing was restarted.
- 2026-12-12, later still: the three things that measuring had found and
  left were put right at the owner's word, as in MyAgent's copy the same
  day (see "The three that had been left" in "Editing a picture",
  `pictures.md`). What is clear in a picture lies on white in a BMP, as
  in a JPEG, and in both now however it is clear (a grey or an RGB
  picture's transparent colour had shown in a JPEG too). LAB and YCbCr
  corners are white. Grey pictures of 16 and 32 bits turn by any angle, a
  16-bit one as a 32-bit copy; a 32-bit picture's corners get the lightest
  value in it, a choice of Claude's that the owner has not looked at. No
  description changed. What this measuring found and left is listed
  there, the largest of it that a grey picture of 16 or 32 bits is turned
  white by every step that makes it 8-bit. 2,050 tests pass on the laptop
  (78 skipped), 8 of them new in `tests/test_image_edit.py`; six tests
  failed before the change. On the Pi after the deploy, with no run in
  progress: the 57 tests of `tests/test_image_edit.py` (1 skipped, 1.8
  s), and the tool itself on made-up pictures in `/tmp` (removed again):
  a 16-bit PNG turned by 30 degrees was 20000 in the middle and 65535 in
  the corner, a clear block saved as BMP was white, and a LAB and a YCbCr
  TIFF had white corners. `overwrite` of a 16-bit TIFF, which fails on
  Windows, replaced the file on the Pi. Then the whole suite: the same
  2,050 tests pass there (3 skipped; 68.7 s, 56.0 degrees at the end).
  Its log and the tests' stale tmux socket were removed from `/tmp`;
  nothing was restarted.
- 2026-12-12, the day's last: what that measuring had found and left was
  put right at the owner's word, as in MyAgent's copy the same day (see
  "What that last measuring found" in "Editing a picture", `pictures.md`).
  A grey picture of 16 or 32 bits is scaled to 8 bits where a step or a
  kind of file needs them, and never cut off to a white sheet; `grayscale`
  and `saturation` leave it and its depth alone; the white of a 32-bit
  picture is read once, when the file is opened (Claude's choice, not
  looked at by the owner). `overwrite` of a grey TIFF works on Windows. A
  LAB picture's `grayscale` and PNG result work, and an adjustment gives
  it no alpha channel. A grey or an RGB PNG that is clear by a transparent
  colour stays clear through a step that changes or resamples its pixels,
  which is wider than the list had named. No description changed; the
  notes of the steps that make a picture 8-bit say so. Left: a picture of
  32-bit fractions as PNG. 2,063 tests pass on the laptop (78 skipped), 13
  of them new in `tests/test_image_edit.py`; twelve tests failed before
  the change. On the Pi after the deploy, with no run in progress: the 70
  tests of `tests/test_image_edit.py` (1 skipped, 2.2 s), and the tool
  itself on made-up pictures in `/tmp` (removed again), with the laptop's
  figures: a 16-bit PNG after `brightness` at 1 was 77 in the middle and
  233 in its lighter square, and its note said "(the 16-bit picture was
  made 8-bit for this)"; as JPEG it was 77; after `grayscale` it was
  still 16-bit and 20000; 32-bit whole numbers became a 16-bit PNG; a
  32-bit picture turned by 30 degrees and saved as JPEG was 85 in the
  middle and 255 in the corner; a grey PNG clear by a colour kept its
  1,200 clear pixels through `brightness`; a LAB TIFF made grey was 74.
  Then the whole suite: the same 2,063 tests pass there (3 skipped; 68.9
  s, 56.9 degrees at the end). Its log and the tests' stale tmux socket
  were removed from `/tmp`; nothing was restarted. Two limits measured on
  the laptop afterwards, and left, are in `pictures.md`: the white of a
  32-bit picture is read once per call, and a 16-bit grey PNG's
  transparent grey level is lost in a step that needs 8 bits.
- 2026-12-12, after that: the three things left were put right at the
  owner's word ("fix the remaining left items in both repos"), as in
  MyAgent's copy the same day (see "The three that were left" in "Editing
  a picture", `pictures.md`). A picture of 32-bit fractions is saved as a
  16-bit PNG, scaled so that its white is 65535. A turn and a resize
  leave nothing in a 32-bit picture lighter than its white, so a later
  call on the file finds the same white. A 16-bit grey PNG that is clear
  by one grey level stays clear, as 8-bit grey with an alpha channel:
  after a step that needs 8 bits, after a resize or a turn by an odd
  angle (which now make it 8-bit and say so), and in the kinds of file
  that hold 8 bits. Found beside them and put right as well: a picture
  clear by one colour or palette entry was solid as a TIFF, an RGB one as
  a WebP too, and an RGB one could not be saved as a GIF. Three choices
  in this are Claude's and have not been looked at by the owner: the
  fractions are scaled by the picture's white; only what is lighter than
  the white is cut off; and in a resize and a turn a 16-bit picture's
  clear part is kept before its depth. No description changed. 2,074
  tests pass on the laptop (78 skipped), 11 of them new in
  `tests/test_image_edit.py`; eight of the eleven failed before the
  change, and the 81 of that file pass with deprecation warnings made
  errors. On the Pi after the deploy, with no run in progress: those 81
  tests, deprecation warnings made errors there too (1 skipped, 2.8 s),
  and the tool itself on made-up pictures in `/tmp` (removed again), with
  the laptop's figures: a picture of fractions saved as PNG was 16-bit,
  21845 and 65535; a 32-bit picture turned by 30 degrees held 60000 (and
  0.75) at most, and a second call on the turned file gave 85 and 255; the
  16-bit PNG clear by one grey level kept its 1,200 clear pixels through
  `brightness` and `text`, was white under them as JPEG and BMP and clear
  as GIF and WebP, and its resize and its turn said "(the 16-bit picture
  was made 8-bit for this)"; a grey and an RGB PNG clear by a colour kept
  all 1,200 as TIFF, WebP and GIF. Then the whole suite: the same 2,074
  tests pass there (3 skipped; 68.7 s, 58.4 degrees at the end). Its log
  and the tests' stale tmux socket were removed from `/tmp`; nothing was
  restarted.
- 2026-12-12, the day's last: the white of a 32-bit picture was changed
  at the owner's word, as in MyAgent's copy the same day (see "The white
  of a 32-bit picture" in "Editing a picture", `pictures.md`). It is the
  white of the picture's kind, 1.0 for fractions and 65535 for whole
  numbers, and no longer the lightest value in the file, so a crop, a
  shrink, a turn or a resize cannot move it: a second call on the result
  gives what the first call gave (77 and 77, where a crop gave 85 and
  then 254). A picture that uses a small part of that range looks dark,
  as a 16-bit one does; `auto_contrast` now stretches a grey picture of
  16 or 32 bits on its own numbers (256 grey levels of a ramp where
  there were 13), which nobody asked for. A picture whose values go
  beyond the white of its kind keeps the old rule, and there a crop can
  still move the white: Claude's choice, not looked at by the owner. No
  description changed. 2,078 tests pass on the laptop (78 skipped), 4
  more than before in `tests/test_image_edit.py` (85); seven tests' held
  figures were changed by measurement, and against the code as it was
  the new ones fail as measured (a crop: 85 and then 254). On the Pi
  after the deploy, with no run in progress: those 85 tests with
  deprecation warnings made errors (1 skipped, 2.6 s), and the tool
  itself on made-up pictures in `/tmp` (removed again), with the laptop's
  figures: a crop that leaves the lighter part out, the shrink of a dot,
  a turn and a resize each gave 77 in one call and 77 in a second call
  on the result (63 and 63 for fractions); a picture at the white of its
  kind held 65535, and 1.0, at most after a turn and a resize; a picture
  beyond the white of its kind gave 25 and then 77 once the far part was
  cropped away, and 25 both times when some of it was kept; 1000 and
  4000 in 32 bits were shown as 3 and 15, a mask of 0 and 1 as black,
  and a ramp of 1000 to 4060 had 256 grey levels after `auto_contrast`;
  20000 and 60000 were 77 and 233 in 16 and in 32 bits alike. Then the
  whole suite: the same 2,078 tests pass there (3 skipped; 69.1 s, 57.9
  degrees at the end). Its log and the tests' stale tmux socket were
  removed from `/tmp`; nothing was restarted.
- 2026-12-12, later: `web_fetch` added at the owner's request ("add
  web_fetch to the robot like MyAgent has"), after a plan for a browser on
  the Pi had been weighed and dropped by the owner (see "Web fetch" in
  `agent.md`). Declared as MyAgent does, blocked by name on its own, sent by
  neither the memory keeper nor the watch's instruction as made from now
  on. 2,095 tests pass on the laptop (78 skipped), 17 more than before.
  Tried before pushing, in a scratch copy on the Pi (`/tmp/robot-try`, a
  data folder of its own, the shell, speech, hearing and both picture
  tools blocked): all 2,093 tests it had pass (3 skipped; 68.6 s, 58.9
  degrees at the end; the two tests of the fixture came after it);
  `tests/fixtures/fetch.sse` was recorded on Haiku 5.5; Haiku 4.5 fetched
  with the older tool and no beta header; and a
  two-turn conversation of the program on Haiku 5.5 fetched example.com
  and answered from it ("Example Domain"), its second call, which sent
  the fetched page back, was accepted, and the saved chat declares
  `web_fetch_20260209`. In that run Haiku 5.5 first called the tool with
  its address wrapped in `params`, got `invalid_tool_input`, and fetched
  from its own code in the same call: the model's slip, shown as
  `[tool: web_fetch]` and then `[tool: web_fetch: https://example.com]`.
  All the paid calls together cost under a cent. The scratch copy and its
  data folder were removed afterwards. On the Pi after the deploy
  (`88fcfa4`): all 2,095 tests pass in the checkout (3 skipped; 69.0 s,
  59.4 degrees at the end), and `--dry-run` of the Default chat on Haiku
  5.5, with a data folder of its own, lists `web_fetch` in its banner and
  declares `web_search_20260209` and `web_fetch_20260209` in its first
  request. No robot program was running, so none had old code to restart.
  Then, at the owner's word, `web_fetch` was blocked in the two saved
  instructions that blocked `web_search`, `Zero state chat` and `Watch`;
  nothing else in the instruction file changed.
- 2026-12-13: `TOOLS_REFERENCE.txt` written at the owner's request, in the
  layout of MyAgent's file of that name: all eighteen tools, each with its
  inputs, results, when it is offered, cost and limits (see "Tools" in
  `agent.md`). No code changed. A script checked it against
  `editor.TOOL_NAMES` and every schema. 2,095 tests pass on the laptop
  (78 skipped); the Pi's were not run again, as nothing they test moved.
  Found while writing it: `agent.md` named three parallel-safe tools and
  the code marks four (`view_image` too), put right; and the `meta`
  field's description in `manage_instructions` names four Meta tools
  where six are offered, told to the owner, who had the two missing names
  (`manage_memories`, `manage_system_prompts`) added the same day ("do the
  small fix"); nothing else in the description changed.
- 2026-12-15: the sound now comes from one speaker on an I2S amplifier
  (MAX98357A) on the GPIO pins, wired by the owner that morning, in place
  of the stereo speakers on the headphone socket (see "Sound", its section
  "The amplifier on the GPIO pins and one speaker"). All of it is settings
  of the Pi, made at the owner's request, none in the repo:
  `config.txt` (`dtoverlay=max98357a`, the socket and HDMI sound off), SD
  left unwired after SD on GPIO4 made speech crackle, `/etc/asound.conf`
  (a `dmix` and a `softvol`), the service `robot-amp-silence`, which plays
  silence all the time so that no sound starts with a click, and
  `ROBOT_SPEAKER_DEVICE=default` in the Pi's `.env`. The `play-sound`
  skill plays through `default` and says that sounds mix. After a restart
  that afternoon the Pi was off the network for half an hour, turned away
  by the router until the owner restarted it (see "Getting back on the
  Wi-Fi"); the silence service was not the cause. In the evening
  `voice_settings` got `volume`, at the owner's request (commit 5d2ab8a):
  the robot sets the softvol level and stores it for after a restart (see
  "Speaking"). 2,105 tests pass on the desktop (168 skipped) and in a
  scratch copy on the Pi (11 skipped); a paid chat on Haiku ($0.0023) set
  45, and the owner then had the robot set 40 and heard it. Asked for the
  speaking speed the same way, it already was (since 2026-11-24): nothing
  changed; the voice too.
- 2026-12-15, night: the listening light's code, at the owner's request,
  before they wire the LED (see "Hands-free", "The listening light"):
  `robot/light.py`, the ear's new state `opening`, the light on only in
  `listening` and `hearing`. With the real microphone on the Pi it came on
  1.16 to 1.24 s after a wait began, the moment the ear can hear. 2,120
  tests pass on the desktop (168 skipped) and on the Pi (11 skipped).
- 2026-12-16: the watch had ended a conversation while the owner sat
  talking to it, YOLOE scoring four photos in a row 0.00 to 0.01. At the
  owner's word, a person the conversation has heard speak within the
  minute is there whatever the camera saw, and the photos of the looks
  that miss somebody while a conversation runs are kept in
  `/tmp/robot-watch/missed/` (see "The watch", "Heard is there, and the
  photos of the misses"). The same day, answers only, nothing built:
  feeding the Pi 4 from a bench supply into its 5V pins (both taken, by
  the amplifier and the light: a shared 5 V point feeds pins 2 and 4,
  ground to the free pins 14 and 30) and the breadboard's rails for it.
  2,128 tests pass on the desktop (168 skipped) and on the Pi (3
  skipped). Deployed at about 12:09; the watch's next conversation
  (`watch-121044`, the owner in it) wrote `heard` into its record as they
  spoke (12:14:06, 12:16:01), and the looks saw them throughout (0.25 to
  0.88), so no miss was there yet to show the new line or a kept photo.
- 2026-12-17, early: the JustChat memory had grown to over 10,000 words,
  past the keeper's 6,000, and its remembering took about two minutes
  and $0.26 a conversation. At the owner's word it was condensed once, to
  5,153 words, by two one-off calls ($0.33; see "Memory", "A memory past
  its budget"). Then, with the wording shown first and approved, the
  keeper gives changes to the memory in place of writing it whole, the
  earlier way is the fallback when a change cannot be made, and a memory
  past 6,000 words is shortened by a call of its own (see "Memory", "The
  keeper gives changes"). 2,151 tests pass on the desktop (168 skipped).
- 2026-12-17, morning: the owner put a backup SD card into a Raspberry Pi
  3 Model A+ ("trying" it again; 415 MB usable, 414 MB of swap), the card
  an image of the day before. The router gave that board another address.
  The card's checkout was at b93dfe0 and its data as of 2026-12-16 at
  about 17:08: the JustChat memory was the long one again (9,250 words,
  50,787 characters), and the condensing of that morning and the
  conversations after 17:08 are not on it. At the owner's word it was
  condensed again at 09:01, no run in progress, this time by the
  program's own shortening call from a script fed over stdin (see
  "Memory", "A memory past its budget"): 4,140 words. Deployed to
  5c5330c; all 2,151 tests pass on the 3 A+ (3 skipped, 116 s). The board has one USB port, and the keyboard was in
  it at first: no webcam, so no microphone, and the watch, which is on,
  could take no photo ("Cannot open device /dev/video0"). By 08:51 the
  webcam was in the port instead and the watch saw a person. With the
  watch on, hands-free then warned again and again that the microphone
  had stopped, which the Pi 4 never did: on this board's `dwc_otg` a
  photo taken while the webcam's microphone records can end the
  recording (`usb_set_interface failed (-71)` in the kernel's log within
  the seconds of a look, then a reset of the webcam), and after enough of
  them the webcam leaves the bus ("USB disconnect", 09:29 and 10:31) and
  is back only once it is plugged in again or the Pi restarted. Measured
  from 10:26, a 10 s recording as the ear makes it with one MJPG photo 2 s
  in, in the gaps between the looks: 640x360 at 30 frames a second (the
  watch's own) broke 3 of 4 recordings, the same at 5 a second 1 of 4,
  320x240 at 30 none of 3, 160x120 at 5 a second 2 of 3. So a lighter
  photo does not cure it; a run of the watch's then began and ended the
  check. At the owner's word the look and the ear then take turns
  on such a board (`robot/turns.py`; see "The watch", "The camera's
  turn"): the look asks for the camera, a listening ear closes the
  microphone for the photo when nobody is speaking, and a look that is
  not given it is skipped. Tried live in a scratch copy: twelve photos in
  two minutes of listening, and no recorder ended. Deployed, beside the
  real watch, about one opening in five after a photo was still refused
  (the ear's next try worked), and at 11:50 the webcam left the bus with
  the watch alone and no recorder anywhere: the turns make it better and
  do not cure this board. 2,180 tests pass on the desktop (168 skipped)
  and in the scratch copy on the 3 A+ (11 skipped). In the afternoon, at
  the owner's word ("try 1 to 3"): the webcam stops answering now and
  then, a reset heals it, and a reset of a webcam that has stopped
  answering is also what loses it for good, seven times that day. Keeping
  it awake made it worse, a second try at once is of no use, and the
  code that resets it on purpose was written, tried and not committed
  (see "The watch", "The camera's turn"). It needs no microphone: with
  the watch alone about one photo in five leaves the webcam not
  answering, and with the settings as they come the webcam was lost two
  minutes after a restart. So on this board the watch itself is what
  loses the webcam, and with it the microphone. The session restarted
  the Pi five times to get the webcam back, and left no setting changed.
  Then the cure, at the owner's word ("yes try boot option"):
  `dwc_otg.fiq_fsm_mask=0x3` on the Pi's boot line, in force from the
  restart at 14:06. After it 46 photos in a row, 10 recordings with a
  photo in each and 20 openings of the microphone right after a photo
  all went through, a real ear listened through 20 photos, and a
  conversation of the owner's ran six minutes beside the watch with no
  warning; the kernel logged no error. The watch reads the driver's mask
  and takes no turns where that part is off (2,183 tests on the desktop,
  168 skipped, and on the Pi, 3 skipped). "Target device" has a point
  for the 3 A+ now.
- 2026-12-21: the owner wired the listening light and tried it (a green
  LED of 2.06 V, 150 Ohm, 2.2 kOhm to the transistor's base; see
  "Hands-free", "The listening light"). It blinked briefly after some
  spoken replies: the ear lit it again between handing the words over
  and being stopped. An ear that has handed words over now leaves it
  out. 2,184 tests pass on the desktop (168 skipped) and on the 3 A+ (3
  skipped), where the pin, read while an ear handed words over, stayed
  low until the stop. Later that day, at the owner's word: the watch no
  longer says "I see nobody so I'll stop listening" while its
  conversation still runs (seen gone mid-reply, the sound free); the
  look that ends the conversation says it (see "The watch"). 2,185
  tests pass on the desktop (168 skipped) and on the 3 A+ (3 skipped).
  Not seen live yet: it takes a look that misses the person while the
  robot is busy with a reply.
- 2026-12-21, later, on the laptop: the head. The owner asked for the
  servo driver and the pan-tilt kit to be built in ("a plan for this
  design and the appropriate python code"): scripts that try the servos,
  "ultimately" tools with which the AI moves them, and the servos fed
  from the bench supply at 5.1 V that feeds the Pi and the amplifier "if
  that is feasible". Written that day and NOT run on the Pi, which could
  not be reached (see "The head", "Owed on the Pi"): `robot/head.py` (the
  PCA9685 on `/dev/i2c-1` with the standard library alone, a servo's
  figures in `head_calibration.json`, moves in small steps),
  `scripts/head.sh`, the tools `move_head` and `head_position` (offered
  only where the board answers and a servo of the head has been tuned, so
  no run changes until then), `ROBOT_HEAD_BUS=none` for the tests, and
  the plan: the wiring (pins 1, 3, 5 and 9), the power (the same supply,
  by a pair of wires of the servo board's own), the order of building.
  The chip's registers were read from NXP's data sheet and the board's
  and the servos' figures from Adafruit's pages that day. A review the
  same day found that a move checked its target against the servo's
  limits and not the steps on the way, which begin where the chip or the
  position file says the servo stands: put right before the push (a move
  now begins at the limit), with three tests that fail without it. 2,310
  tests pass on the laptop (81 skipped). Nothing was deployed. Then, at
  the owner's word ("make the picture of the header with the taken
  pins"): `docs/header-pins.svg`, the 40-pin header from above with what
  is on each pin, in the README under "The header's pins" (see "Target
  device", "The header's pins", which has the same by pin in words). Its
  names were held against Raspberry Pi's documentation, read that day.
  Two things in it no session has seen: whether the bench supply feeds
  the Pi through pins 2 and 4 with its ground on 14 and 30, and pin 38,
  which the sound driver holds by the kernel's source. The README's row
  for the listening light said "Being wired" and now says that it was
  wired that day. 2,320 tests pass on the laptop (81 skipped). The Pi
  was still not to be reached: nothing was deployed.
- 2026-12-22, on the laptop: the owner asked for the plan of the head to
  be saved "for the next converation so that i can see itt". It had been
  in `docs/claude/head.md` since the day before. Added for that, with no
  code changed: the README's "Turning the head" has the servos' power and
  the order of building in short and names that file; "The head" has a
  list of what was asked of the owner and is not yet answered; and a
  memory of Claude's says where the plan is and that a later conversation
  is to show it, not just name it. 2,320 tests pass on the laptop (81
  skipped). The Pi was still not to be reached.
- 2026-12-22, later, on the laptop: Claude Opus 5.6 and Claude Sonnet 5.6,
  both released the day before. The owner had them put into MyAgent that
  day and then asked for the same here ("roll out the above fixes to the
  robot repo"). Four things in `robot/models.py`, with their tests: a price
  row for each (each bills what its 5.5 sibling does, and each had been
  priced by its family's older and dearer row, with no warning, because its
  id does not begin with the sibling's); Sonnet from 5.6 among the models
  whose thinking cannot be switched off (a stored `off` had been built as
  Sonnet 5.5's `between_tools`, which 5.6 refuses); fast mode asked of Opus
  5 and 5.5 alone among the Opus models (it had been "Opus from 4.8": 4.8
  lost its fast mode and 5.6 came without one); and both ids in the list
  the Instruction Editor offers. Two sentences the model is told changed
  with them, in `manage_instructions`' description of `thinking_mode` and
  of `fast_mode` (which models have no `off`, which have fast mode). What
  was read, what was sent and by which program, and what is owed: "The
  request" in `docs/claude/agent.md`. 2,329 tests pass on the laptop (81
  skipped). UNTRIED ON THE PI, which could not be reached: owed there, in
  one sitting, are a read-only look at the saved instructions and the cost
  log (does any entry name either model, or ask Opus 4.8 for fast mode),
  the deploy (which is what first puts the two ids into the Instruction
  Editor's list there), the unit tests, and one paid call to each of the
  two models. Found and left: Opus 4.5, deprecated on 2026-11-23, is still
  priced and offered.
- 2026-12-23, on the desktop: the owner had the laptop's six commits
  pulled there and then asked for the deploy ("deploy to the pi"). From
  the desktop `ssh pi` answered at once. It was the 3 A+ (`Raspberry Pi 3
  Model A Plus Rev 1.1`): its checkout clean and six commits behind, no
  run in progress, autostart off, the watch on. With no code changed,
  what the head and the two new models owed on the Pi was done in that
  sitting, as far as it needs neither the owner nor the hardware:
  - 2,329 tests pass on the desktop (171 skipped) and, after the deploy,
    on the 3 A+ (4 skipped, 120 s). The three tests of the head's bus
    that need a posix machine ran for the first time.
  - The head (see "The head", "On the Pi on 2026-12-23"): I2C is off on
    the Pi, `i2c-tools` is not installed and is not needed, the user is
    in the group `i2c`, and `head.sh check` says how I2C is switched on.
    No servo is tuned, so no run is offered `move_head`. Still owed: I2C
    switched on, which is the owner's to ask for, and all that follows.
  - The header's pins (see "Target device", "The header's pins"): eight
    were read with `pinctrl get` and agree with the picture. Pin 38 is
    the sound driver's on the Pi itself (`PCM_DIN`), which until then was
    known from the kernel's source alone; the picture, the README and the
    table say so now.
  - Opus 5.6 and Sonnet 5.6 (see "The request" in
    `docs/claude/agent.md`): no saved instruction and no line of the cost
    log names either, and each answered one paid call from this program,
    Sonnet 5.6 from an instruction saved with `off` ($0.0053 and $0.0027).
    The Pi's key is accepted for Opus 5.6.
- 2026-12-24, early, on the desktop: the owner asked for I2C to be
  switched on ("switch i2c on on the pi"), which the head's plan had left
  to the owner's word. Done at 06:32 with the Pi's own `raspi-config`, on
  the 3 A+, with no run in progress and no restart: `/dev/i2c-1` is
  there, and pins 3 and 5 read `SDA1` and `SCL1`. `head.sh check`, which
  moves nothing, then found a bus and no servo board answering on it, and
  the lock on the real bus's file holds between two programs. No code
  changed, no servo is tuned, and no run is offered the head's tools.
  What was read before and after, and what is owed now (the board wired,
  then `head.sh check` again): "The head", "I2C switched on, 2026-12-24".
  Seconds after those checks had ended the watch saw somebody (06:34:27)
  and started its conversation, which it ended five minutes later with
  nobody in view. Nothing of this sitting used the camera, the microphone
  or the speaker.
- 2026-12-24, afternoon, on the desktop: the owner put the card and the
  wires from the 3 A+ onto the Pi 4 (started 16:58) and asked, with a
  photo of the bench from above, to have it confirmed that all is well
  ("the wiring on the rp side should be unchanged"). No code changed.
  The photo was read pin by pin: the amplifier's three signals on pins
  12, 35 and 40, the light's on pin 18, pins 4 and 6 to the breadboard's
  rails, and the bench supply into pins 2 and 9, the Pi's power socket
  empty. That is how the supply feeds the Pi, which no session had seen;
  the table, the picture and the README were put right by it, and the
  head's planned ground moved from pin 9, now seen taken, to pin 14 (a
  session's suggestion). On the Pi, with no run in progress: the board,
  the sound card, the microphone, the webcam, I2C and the pins all as
  they should be; eight beeps through the speaker heard as sent by the
  microphone; the supply held with four cores busy, a play and the
  webcam's stream at once. One thing is not clean: an under-voltage in
  the first seconds after the power came on (`get_throttled` `0x50000`),
  not seen again. The lamp of the listening light was not seen lit (its
  pin switches, and the lamp is not in the camera's view), and no servo
  board answers yet. See "Target device"
  (its first point, and "The header's pins"), "Sound" and "The head".
  2,329 tests pass on the desktop (171 skipped) and on the Pi 4 (4
  skipped, 71 s).
- 2026-12-24, evening, on the desktop: the owner sent a photo of the
  servo board and asked which capacitor goes into its place C2. Answered
  from the plan and the photo: 470 uF for 16 V (10 V or more, up to
  1,000 uF), a can 8 mm across with legs 3.5 mm apart, its plus in the
  hole the board marks "+", the one nearest the power transistor. The
  photo also shows the board's pins on it, C2 empty and all six address
  jumpers open (0x40). No code changed, and nothing was done on the Pi.
  It did not answer at about 20:40: `ssh pi` timed out twice, and
  `pi-local` did not resolve at three tries. So it was off, or off the
  network, and what was pushed that evening (notes and README alone)
  reaches it with the next deploy. See "The head", "The servo board
  seen, and its capacitor".
- 2026-12-24, late evening, on the desktop: the owner soldered the servo
  board's headers and asked how to wire it. The reply gave the plan's
  wiring in five steps, with three checks for bridges of solder before
  any wire goes on. After the owner's "done 4" (wired, switched on, no
  servo in), `head.sh check`, which moves nothing, found the board at
  0x40 at 21:45: the code's first meeting with the chip, and the
  read-back test passed. `get_throttled` said `0x0` at that start. So
  pins 1, 3, 5 and 14 are full discs in the header's picture, and the
  table, the README and `CLAUDE.md` say that the board is wired. Seen
  are the two signal wires alone; VCC and GND are the owner's word. At
  22:01, with the pan servo in channel 0 and at the owner's word, its
  first four moves were sent: a jump to 1,500 us, then +10, -20 and +10
  degrees. The chip took all four and holds it at 1,493 us; whether it
  turned was not seen by a session (a run was in progress, so the
  microphone that was to listen was left alone). No code changed and no
  servo is tuned: `head.sh tune pan` is the owner's next step, and the
  owner wrote "will complete tomorrow". At 22:11 the Pi no longer
  answered, so a `release` for the night could not be sent and the last
  commit of the evening (notes alone) waits for the next deploy. See
  "The head", "The board wired, and its first answer", and "Target
  device", "The header's pins".
- 2026-12-25, morning, on the desktop: the owner had both servos plugged
  in, the webcam on the pan-tilt mount and the mount taped to the
  robot's base, set the head to straight ahead by hand, and asked for
  calibrations and tests. A session cannot see the bench, so it tuned
  both servos through the webcam's own pictures: a frame of the forward
  view, then moves in small steps with a frame after each, the turn
  between two frames measured by phase correlation. Saved at 08:45
  through `head.sh tune` fed its lines by a pipe: pan 1,430 us at
  straight ahead, 11.4 us a degree, a longer pulse to the left, 522 to
  2,479 us (79 degrees right to 92 left); tilt 1,688 us, 11.0 us a
  degree, a longer pulse up, 1,513 to 2,479 us (16 down, where something
  stops it 3 degrees further, to 72 up). Asked for set angles, pan
  landed within 3.5 degrees and tilt within half a degree up to 30. The
  camera sees 55.4 degrees across by its own frames (Logitech's figure
  comes to 51.6). So every run that starts is offered `move_head` and
  `head_position` now; a paid check on Haiku ($0.0004) had the robot
  turn its head and back, and the two tools weigh 568 tokens. One fault
  in the code, found and put right: a pulse at the shortest end of the
  range (497.8 us, the chip's step for 500) was not believed when read
  from a file. 2,332 tests (171 skipped on the desktop). The hardest of
  the tests worked the tape under the mount loose (the view at the same
  pulses ended 4.7 degrees lower, later 4.5 further left). The owner
  pressed it down again ("will have to make a more permanent attachment
  later"), and a gentle test then held; at 0 and 0 the camera now looks
  about 11 degrees right of the forward view of that morning. See "The
  head", "Tuned through the camera, 2026-12-25" and "Owed on the Pi".
- 2026-12-25, later that morning, on the desktop: the owner said no to
  narrower limits for the head, had tilt taken slowly to its lower limit
  and back (`head.sh to tilt -16 --speed 5`), and asked whether it could
  go further. A walk past the limit through the camera told nothing (the
  owner was in the picture and one bad match ended it; the walk's rule
  was made sturdier), and the owner then looked and confirmed the limit:
  "just a physical limitation of the setup". The owner also restarted
  the Pi and set the webcam straight ahead by hand, servos limp. The
  program cannot know that, and would have dropped tilt back by 16
  degrees at the next move. So a frame of the hand-set view was taken
  first, each servo was held at its saved centre by one short burst, and
  the centres were moved onto the view and saved: pan 1,395.7 us, tilt
  1,708.0 us (before: 1,429.8 and 1,688.5), a change of 3 and 2 degrees.
  The limits are the same places and now read -95 to +76 and -18 to +70
  degrees. See "The head", "Tuned through the camera, 2026-12-25", from
  "Tilt's lower limit, looked at by the owner" on.
- 2026-12-25, towards noon, on the desktop: the owner asked for the
  webcam to follow a person, with YOLOE and no model: "Whenever the
  camera takes a photo (every 20sec) if it identifies a person, I would
  like the pan and tilt servos to move the head/webcam) so that the
  centre of the person is in the YOLO photo." Built that day:
  `yoloe.answer` says where the best person is in the photo,
  `watch.follow` turns the head to them at every look (and back to
  straight ahead after a minute of nobody, a session's choice), through
  `head.look_towards` and `head.look_ahead`, slowly, with the listening
  ear's microphone closed for the move. `ROBOT_WATCH_FOLLOW=no` in
  `.env` leaves the head alone. 2,361 tests (171 skipped on the
  desktop). Tried on the Pi in a scratch copy before the push, and on
  the real head with a made-up person 15 degrees right and 5 up: it
  went there and back. See "The watch", "The head follows".
- 2026-12-25, early afternoon, on the desktop: asked how strong the
  YOLOE model is (size s, the right size by the comparison of
  2026-12-10) and what would better the following, the owner said "Try
  Aiming at the face". No model here finds a face, and the tools that
  could make one are on the laptop, so the face is judged from the box
  around the person: the box's middle from side to side, a quarter of
  its width under its top (`watch.person_at`). `ROBOT_WATCH_AIM=middle`
  brings the body's middle back. 2,368 tests. See "The watch", "The
  head follows", the point on the face. Seen live in the journal that
  hour, the owner in the photo: the head turned to them at the first
  look after a restart, went back to straight ahead a minute after they
  left, and with the face as the aim moved three times while a
  conversation of the watch's listened (13:02 to 13:05), which went on
  hearing them. At that restart (12:48) the low-voltage flag was set in
  the first seconds, as on 2026-12-24; no move since brought it back.
- 2026-12-25, afternoon, on the desktop: "Try shorter gaps between
  looks". The timer stays at twenty seconds; a tick whose look sees a
  person goes on looking in the same process, three looks in each
  twenty seconds (about every seven), for as long as somebody was seen
  within the last twenty (`watch.tick_looks`). Only with YOLOE and a
  head that follows; `ROBOT_WATCH_QUICK=1` in `.env` is the old way.
  Also that hour: the photo kept of a missed look is named by its score
  alone again (the head's note had got into the name). 2,383 tests. See
  "The watch", "The head follows".
- 2026-12-25, later that afternoon, on the desktop: questions, and no
  code. Whether the following runs on the Pi alone (yes: shown on the Pi,
  its own timer, its own Python, YOLOE there). Whether YOLOE looks for a
  head (no: for "person", the face judged from the box). How a file for
  another word gets to the Pi (made on a PC with the yoloe project's
  Python, which is on the laptop, then copied). How a file for "head" or
  "glasses" would do (not tried; harder than a person). The owner: "I
  will leave the code on the Pi/robot alone". Then, at the owner's word
  ("update all docs, commit, push and pull to pi"), the notes and the
  README were gone through once more for what the day had left behind:
  the tools' line in `agent.md`, the files' list in the README, the
  ear's part in `handsfree.md`, a point for the day in `hardware.md`,
  the PowerShell tool's refusal in `testing.md`, and two docstrings.
- 2026-12-26, midday, on the desktop: the owner had fixed the head's kit
  to the base, set the webcam to straight ahead and level by hand, and
  asked for the servos to be calibrated carefully, sure that tilt should
  go more than 45 degrees down. Done through the camera again, with a
  measuring program written anew (not in the repo). Tilt: a longer pulse
  now tilts it down, the stop of the day before is gone, and from the
  owner's level view it goes 72 degrees down and 75 up; saved with that
  view as 0 (1,722.7 us, 10.11 us a degree, 1,000.4 to 2,498.6 us). Pan:
  its whole range is free, 177 degrees, but the owner's straight ahead
  lies 13 degrees beyond its short end, because a limp head was turned
  by hand past where a pulse reaches. So pan is saved with the middle of
  its range as 0 (1,512.8 us, 11.34 us a degree) and, for now, only the
  half towards the owner's straight ahead; the head has to be put onto
  the pan servo's shaft again, turned by about 104 degrees, which is the
  owner's to do, and the watch stays off till then. Found on the way: a
  burst of three pulses is a whole move at full speed (114 degrees on
  one); tilt's play near level is 2.6 degrees; and the camera sees 51.6
  degrees across, Logitech's figure, not the 55.4 of the day before,
  shown by how the picture turns about its middle when pan turns under
  a camera that looks up. `watch.VIEW_ACROSS` is 51.6 since, one test
  more: 2,384 (171 skipped on the desktop). Tilting down with pan
  turned to the robot's left or back could
  be followed to 27 to 29 degrees only (the bench top, the robot's own
  breadboard, out of focus) and was not driven further blind. See "The
  head", "Fixed to the base, and tuned again, 2026-12-26", and "Owed on
  the Pi".
- 2026-12-26, afternoon, on the desktop: "I have reseated the head,
  continue calibrating pan". The owner had taken the head off the pan
  servo's shaft and put it on again turned, the Pi left on. It sat
  within 2 degrees of the middle of pan's range. Pan is saved with the
  owner's straight ahead as 0 (1,498.2 us) and its whole range, 541.7
  to 2,479.0 us: 85 degrees to the right and 86 to the left as the
  camera sees it, nothing in its way, the cable included. Its 0 comes
  back to within a degree of the owner's frame from either side; asked
  for an angle it is right at both ends and up to 3 degrees short in
  between, the servo being slowest in the middle of its range. Somebody
  sat in the camera's view, so the measuring was given a strip of the
  picture to match in, above their head. The walk's stop rule cried
  stop three times where pan had only stuck for a step and caught up on
  the next; it now ends a walk on a step that gives next to nothing or
  on two short ones in a row. The head settled once after it was put
  on, about a degree in height and in turn within its first half hour,
  and held through some 80 moves after; tilt's centre was moved up for
  it (1,708.0 us). Tilt's way down with pan turned: to the bottom at 40
  degrees to either side; at the two ends the camera followed to 26 and
  35 degrees and then saw only the table top, which is left to the
  owner's eyes. No code changed; the watch is still off, the owner's to
  switch on. See "The head", "Fixed to the base, and tuned again", from
  "The head put on again, and pan tuned" on.
- 2026-12-26, evening, on the desktop: the owner asked for the watch to
  be switched on, stopped that before anything was done, and wrote "keep
  the measuring program in the repo and a second tilt scale". So the
  watch is still off. Both were built. A servo can have a second figure
  for a degree, `us_per_degree_below`, for the angles below 0 (`Servo`,
  the calibration file, `head.sh tune`, where an `angle` marked on each
  side of the centre gives each side its own scale; 11 tests, 151 in
  `tests/test_head.py`). And the program that had measured the head
  through its webcam, written three times as a check's own script, is
  `scripts/head_measure.py` with 37 tests of its own
  (`tests/test_head_measure.py`: a stand-in camera that shows where the
  stand-in chip has the servos). It has the whole range any servo is
  sent, which makes it the third way past a servo's saved limits, said
  so in `CLAUDE.md`, and it does not start while the watch is on. Its
  tests need numpy and Pillow, so the desktop skips the file, and they
  were run on the Pi in a scratch copy before the push: the first run
  there found a division by nothing and a test picture too smooth for
  the turn of a picture to read right. 2,432 tests on the Pi (4
  skipped), 2,396 on the desktop (172 skipped). After the deploy tilt's
  two figures were found on the head with the program from the repo and
  saved: 9.3 us a degree above level, 10.5 below. Asked in fives over
  its whole range, tilt is within 0.9 degrees going up from 0 and 1.3
  going down (it had been up to 3.7 off with one figure); come to from
  the other side it lags by its play, 2.5 to 3 degrees, which no figure
  mends. See "The head", "The code", "The measuring program" and "A
  second scale for tilt". Asked again ("switch the watch on"), the watch
  was switched on at 16:17: its first look saw the owner, started
  `JustChat` and turned the head to them, and the head followed over the
  next looks (see "The watch", "The head follows").
- 2026-12-27, on the desktop: "could you make the "base"/initial/default
  position for the pan and tilt to be 25 degrees up (NOT straight
  ahead)". The head has a home since: where it waits while it has nobody
  to look at, pan 0 and tilt 25 up (`head.DEFAULT_HOME`). The watch
  takes it back there after a minute of nobody, where it had gone to 0
  and 0 (`head.look_home`, until then `look_ahead`), and `head.sh home`
  does by hand; `head.sh centre` is 0 and 0 as ever. The angles are
  counted as before: tilt's 0 is level, and no servo's figures changed.
  `ROBOT_HEAD_HOME=PAN,TILT` in `.env` names another home, a session's
  addition; `watch.sh status` says which home is in use. From home the
  watch's photo shows about 10 to 40 degrees above the camera's height,
  which the owner was told. 14 tests more: 162 in `tests/test_head.py`,
  20 of the following in `tests/test_watch.py`; 2,410 on the desktop
  (172 skipped), 2,446 on the Pi (4 skipped). Deployed at 09:34 with the
  watch on and nobody in view: the first look with the new code took the
  level head `back to pan +0, tilt +25`, the next turned nothing, and
  the owner was seen from there when they came back. The push was
  refused once (`could not read Username for 'https://github.com'`: the
  sign-in helper gave nothing) and went through when it was tried again.
  See "The head", "The code" (the head's home), and "The watch", "The
  head follows".
- 2026-12-27, later that morning, on the desktop. Asked whether the head
  follows without a conversation running (it does: the following is the
  watch's, not `JustChat`'s; no code changed for that), the owner then
  wrote: "I want to make sure only one JustChat conversation is running
  at a time ... Confirm that is the case or if not ensure it does not
  happen and tell me how you will do it!" Confirmed for the watch's own
  conversations, and not beyond: the cost log has two pairs of
  `JustChat` runs under way at once among 253 (13 s on 2026-12-15, 51 s
  on 2026-12-25), which the code explains by one of each pair not being
  the watch's. Built: `robot/single.py`, a lock (the kernel's `flock` on
  a file in `~/robot-data/locks`) that every run of the watch's
  conversation instruction holds from its start to its end. A second run
  does not begin, whoever starts it (START, `--start`, a headless run,
  the chat, a child run), and the watch asks before it starts one. 37
  tests more, 11 of them with the real lock, which a PC skips; tried on
  the Pi in a scratch copy before the push, against a lock that another
  program held and after that program was killed outright. A standing
  rule in `CLAUDE.md`. Deployed at 10:39: 2,483 tests on the Pi (4
  skipped), 2,447 on the desktop (183 skipped). The first conversation
  the watch started with it, at 10:48:46, took the lock and gave it up
  when it ended half a minute later; and a silent paid check on Haiku
  ($0.0001) had a real headless run hold the lock while a second start
  was refused three ways. See "The watch", "The conversation with whoever
  comes into view" (one at a time), and "The windowed interface", "A run
  and the screen".
- 2026-12-27, towards noon, on the desktop: "make the watch hold back
  beside any listening conversation too". Until then the watch knew of
  somebody else's conversation only by the sound being in use at the
  moment of its look, and started `JustChat` beside it in the seconds in
  which its microphone was closed. Now a conversation that listens (Convo
  and Hands-free on) says so in its run's in-progress record
  (`"listening": true`), which is written at the run's first moment since
  that day and no longer only after its first call; and
  `watch.listening_elsewhere` reads the records before a conversation
  would be started: `person: no chat: 'Zero state chat' is listening
  (process 1234)`, the arrival used up as beside the watch's own. Asked
  before the sound, so that it does not hang on which look it is. Not
  done, and told: the other way round (a listening run started beside
  the watch's `JustChat` still starts). 19 tests more: 2,466 on the
  desktop (183 skipped). Tried on the Pi in a scratch copy before the
  push, against the real process list: 2,502 tests there (4 skipped).
  Deployed at 11:18. A silent paid check on Haiku with the deployed code
  (a conversation with Hands-free on in a data folder of its own, no
  microphone and no speech, $0.0001): its record said `listening` with
  no call made yet, the watch's look beside it said `person: no chat:
  'ZZ Listen' is listening (process 26768)` whether or not the sound was
  in use, and with it ended the look would have started a conversation.
  See "The watch", "The conversation with whoever comes into view"
  (beside any conversation that listens).
- 2026-12-27, about noon, on the desktop: "refuse a second listening
  conversation too". The other way round, which the hour before had left
  open: with the watch's `JustChat` listening, a conversation of another
  instruction that listens could still be started. Now only one
  conversation listens at a time. A second lock in `robot/single.py`
  (`locks/listening.lock`), taken at its start by a conversation with
  Convo and Hands-free on and held to its end; a second one does not
  begin (START, `--start`, a headless run with `--hands-free`, the chat),
  and is told who has the microphone and that typed it can start. A run
  whose Hands-free box is ticked while it goes is asked before its
  microphone is opened (`Console.ear_gate`, `Run.listen`) and types while
  another conversation listens. The watch asks the lock before the
  records. 32 tests more: 2,498 on the desktop (192 skipped), 2,534 on
  the Pi (4 skipped), where it was tried in a scratch copy before the
  push. Deployed at 11:50, and tried with the deployed code in a silent
  paid check on Haiku (two conversations in a data folder of their own,
  $0.0001): the second, started listening, was refused; started typed it
  ran, and with its Hands-free box ticked it was told to type; the first
  ended, the box ticked again made it the one that listens, and the
  first was then the one refused. See "The watch", "The conversation
  with whoever comes into view" (only one conversation listens), and
  "The windowed interface", "A run and the screen".
- 2026-12-27, afternoon, on the desktop: "change the remembering model to
  sonnet-5.6 and fix the reader analagously as suggested om the myAgent
  repo". `memory.DEFAULT_MODEL` is `claude-sonnet-5-6` (Sonnet 5.5 from
  the start until then; a token costs the same). MyAgent had moved its
  own that morning and found that Sonnet 5.6, asked for the memory whole
  after a conversation with nothing in it, returns an empty `<memory>`,
  which the reader took for a failed call, so that the conversation was
  asked for again at every start. Here that reader stands behind the
  changes (it is reached when a change cannot be made) and had not failed
  in use. It is put right the same way: an empty memory beside a diary
  entry is "nothing to keep", a text is written only where it changed
  and an empty one never, and the run says "Remembered, by
  claude-sonnet-5-6, nothing new for the memory". 20 tests more: 2,518
  on the desktop (192 skipped), 2,554 on the Pi in a scratch copy (4
  skipped). Measured there before the push with the robot's own
  requests: 29 calls ($0.44, in no cost log) and, twice, three real
  typed conversations on Haiku ($0.026, and $0.03 for twelve calls
  beside them). Sonnet 5.6 gave changes that could all be made, on
  made-up talks and on three of that morning's real ones remembered
  again; asked for the memory whole on an empty one it gave an empty
  one 7 times of 13 (the deployed code's check counted in), Sonnet 5.5
  never (0 of 3). And it shortens as asked: 6,092 words to 3,370, where
  Sonnet 5.5 had lately taken 95 to 416 words off for $0.15 a time, so
  the `JustChat` memory (5,871 words) loses about 2,500 words at one of
  its next conversations; a copy of it as it stood is in
  `~/robot-memory-backup-20261227` on the Pi. Deployed at 14:43 (the
  Pi's suite: 2,554 tests, 4 skipped), and tried with the deployed code:
  three typed conversations on Haiku that share a new memory, in a data
  folder of their own ($0.011): told a thing in the second, the robot
  knew it in the third, which ended "Remembered, by claude-sonnet-5-6,
  nothing new for the memory". About $0.52 in all. Not seen yet: a
  conversation of the owner's remembered by the new model. See "Memory"
  (the remembering model is Sonnet 5.6).
- 2026-12-27, later that afternoon, on the desktop: "remove the
  cache-write surcharge from the remembering call". The memory's calls
  are sent with no cache marker (`cache=False`, through `api.call_model`
  to `api.build_request`), so their tokens are billed as plain input and
  not at a quarter more as cache writes that nothing read back: by the
  cost lines of the Pi's saved chats the marks had cost $0.44 on 62 such
  calls since 2026-12-17 and saved $0.012. Every other call is marked as
  before. 4 tests more: 2,522 on the desktop (192 skipped), 2,558 on the
  Pi in a scratch copy (4 skipped), where a remembering of that morning's
  size came back as "(in:15,111  out:699)" for $0.0372, against $0.0452
  with the marks. Deployed at 15:19 (the Pi's suite: 2,558 tests, 4
  skipped) and tried with the deployed code (three typed conversations
  on Haiku, $0.016). At 15:27 the first conversation of the owner's was
  remembered by Sonnet 5.6, at the start of the `JustChat` after it, by
  this code: two calls, 33,731 tokens in and none written to the cache,
  $0.18, the memory shortened from 5,871 words to 4,024 (its text
  before is among the earlier states), and about a minute before the
  robot first spoke. See "Memory" (the remembering call asks for no
  cache) and "How the agent works", "The request".
- 2026-12-27, evening, on the desktop: "could you simplify CLAUDE.md
  while trying not no make it less efficient". `CLAUDE.md` is cut down to
  the rules themselves: 32,407 characters in 566 lines, from 39,212 in
  629 (counted with LF line ends). No rule, command, variable or path
  went out of it. "Running and testing" has five parts now ("The unit
  tests", "Paid checks", "The owner uses the Pi while work goes on",
  "Servos, the power-off, heat and the network", "Tools and their
  pitfalls"), and the hardware one place, "What is attached" under
  "Target device" (it was spread over the opening paragraph, "Target
  device" and "Conventions"). What happened behind the rules, and when,
  went to "Behind the rules" in `docs/claude/testing.md` and to "How the
  two PCs were set up, and how they reach the Pi" in `docs/claude/pcs.md`;
  the rest of the history was in the topics' files already. Put right on
  the way: the file said that nothing in the repo takes photos and that
  no camera is wired into the code, which the watch and the head's
  measuring program had made untrue (so too in "The webcam" and in
  `TOOLS_REFERENCE.txt`), and that Claude's memory folder is kept per PC,
  which no longer held. One rule came up from `testing.md`: a check of a
  conversation with Hands-free on always gets a data folder of its own.
  An agent that had no part in the rewriting then compared the old file
  with the new, line by line: nothing was lost, and where the new
  wording had weakened a sentence or a reference pointed at a section
  that had moved (in five of these files), it was put right. No code
  changed: 2,522 tests on the desktop (192 skipped), as before, and the
  Pi's suite was not run. Pushed, and not deployed: from 20:40 to 20:44
  the Pi answered neither at its address nor by its name, three tries
  each, with the desktop's own network up (at 16:07 it had answered,
  with a run of the owner's in progress). Nothing of the program
  changed, so all that is owed on the Pi is the pull, which the next
  deploy brings. It came on 2026-12-28 at about 08:33, at the owner's
  word ("the pi is back on, deploy it"): the Pi 4's checkout is clean at
  `8dc7a53`, and the file has its 566 lines and 32,407 characters there
  too. A run of the owner's was in progress and was left alone: no code
  changed, so nothing there needs a restart, and the Pi's suite was not
  run then either.
- 2026-12-28, morning, on the desktop: the owner asked whether Pololu's
  5 V module of the battery plan can go between the bench supply and the
  robot with the supply at 5.1 V. Told: no, it needs 6 V at its input;
  yes with the supply turned up, and then everything that is on the
  5.1 V today goes behind the module first. The question in the owner's
  words, what Pololu's page says and what was told are in "Planned:
  running from a battery" (`docs/claude/hardware.md`). Nothing was
  built or changed on the robot, and no code. Later that morning the
  owner said: "yes keep questions like these discussion only". So an
  answer to a question is given in the reply and written nowhere,
  unless the owner asks; a change the owner asks for is done and noted
  as ever.
- 2026-12-28, later, on the desktop: the busy light. The owner asked for
  "a Red LED" that is "RED ONLY while the Agent (JustChat) is processing
  a prompt from the user" and goes out "after the AI has replied" (the
  whole of it, and all that follows from it, is in "Hands-free", "The
  busy light"). Built that day, the code only: `robot/light.py` has two
  lights now (`light.LISTENING`, `light.BUSY` on GPIO25, the header's
  pin 22, `ROBOT_BUSY_LIGHT_PIN`), a conversation that starts with
  Hands-free on lights the second while it works and puts it out while
  it waits (`Agent._busy`, `Agent._ask`), and the ear of its waits
  lights it while it works out what was said. The LED is NOT wired:
  the picture has pin 22 as a ring, and the README and "The busy light"
  say how to wire it. 2,546 tests pass on the desktop (192 skipped)
  and 2,582 in a scratch copy on the Pi 4 (4 skipped); eleven
  faults put in on purpose were each noticed. Tried on the Pi before
  the push, without sound and on the real pin, with one real
  conversation on Haiku ($0.0003): the pin went as the table in "The
  busy light" says, and was low before the stand-in for the power-off
  ran. Deployed at 11:03, with no robot program running.
- 2026-12-28, towards noon, on the desktop: the goodbye before a
  power-off. The owner: "after I say bye or "shut down" (i think) could
  you mention that you are powering down and not just finishing the
  conversation!". A first change was pushed with the Pi off (the owner
  had just said "bye" to it) and deployed at 11:48, when it was back.
  Then the saved chats were read: the robot had answered "Bye" that
  morning with a goodbye that said nothing of powering off, and its own
  `JustChat` memory turned out to hold 'I must stop saying "I'm powering
  myself off"'. So it had left it out on purpose, five times in six
  with the request as it was. The request now says that the program
  does the powering off, that the reply must have the words for it, and
  that this holds against what the robot remembers resolving; with it
  20 goodbyes in 20 said so, on the owner's `JustChat` as it is. And
  whatever the robot says, the program sees to it: a goodbye that leaves
  it out gets the owner's "I am powering myself off now." added, and
  one that says the Pi stays on is replaced by the owner's fixed
  goodbye. All of it, with the figures, is in "Hands-free", the point of
  that day under the goodbye. 2,554 tests on the desktop (192 skipped);
  thirteen faults put in on purpose were each noticed; 65 short
  conversations on Haiku without sound, 6.7 cents. The memory's line is
  the owner's and was left as it is: the owner was told.
- 2026-12-28, afternoon, on the desktop: the memory's sentence. The
  owner, told of the line at noon: "Correct the memory". Done at 16:51
  with no run in progress. In the `JustChat` memory the resolve never to
  say "I'm powering myself off" was replaced by what is so: a spoken
  "bye" or "shut down" does power the Pi off, the program does it, the
  owner wants to hear it said, and after "stop", "quit" or "exit" the Pi
  stays on and it is not said. Written with the program's own
  `Store.set_memory`, so the text as it was is among the memory's
  earlier states, and nothing else in the text changed. The wording was
  tried first on a copy, without sound: with it 10 goodbyes in 10 said
  it even with the request as it was until that day (3 in 10 before),
  none of 6 claimed a power-off after a word that leaves the Pi on, and
  the model that keeps the memory wrote the goodbye down as it was,
  where from the old text it wrote "I wrongly said I was powering off".
  26 conversations on Haiku and four remembering calls, 15 cents. No
  code changed, so no test was run: the notes only. All of it is in
  "Hands-free", under the goodbye; what holds for the next such
  correction is in "Memory".
- 2026-12-28, evening, on the desktop: the power-off line in the chat's
  record. The owner, told that the model that keeps the memory learns of
  the power-off from the corrected paragraph alone: "add the power-off
  line to the chat's record". Before a power-off the program now writes
  "The program is about to power the Pi off: you said bye." (or "shut
  down") on the screen and into the chat's file, ahead of the
  remembering (`Agent._note_power_off`, `agent.POWER_OFF_NOTE`); its own
  last line, "Powering the Pi off now", comes when the file is closed
  and never was in a record. 2,561 tests on the desktop (192 skipped),
  2,597 in a scratch copy on the Pi 4 (4 skipped); nine faults put in on
  purpose were each noticed. Tried from that copy without sound: the
  line stands in the file where it should, and with it the keeper,
  given the memory as it was before the afternoon's correction, called
  the goodbye no slip and put the memory right by itself, twice of two
  (without the line: a slip again). About 16 cents. Read on the Pi
  meanwhile: the owner's first real spoken "bye" with the final code, at
  17:35, got "I'm powering off now" and the Pi went off; that took the
  journal to see, because a chat that begins in the first half minute
  after a restart is named as if the Pi had never been off (see "Getting
  back on the Wi-Fi", the Pi's clock). That start (17:40) reads
  `throttled=0x50000`: under-voltage and throttling seen since it began.
  Deployed at 18:19 (`16d5c0d`), with no run in progress and no program
  of the robot running, so the next conversation has the new code: the
  167 tests of the power-off, hands-free and the lights pass in the
  checkout, and nothing of the checks is left on the Pi.
- 2026-12-28, later that evening, on the desktop: a reply cut off before
  the word no longer keeps the Pi on. Reading the code for the line
  above had shown a gap: when the robot's last reply before a spoken
  "bye" had been cut off at the output limit, the run ended as an error
  and the Pi stayed on, after a goodbye that said it was going off. The
  owner: "fix the rare gap so bye still powers the Pi off". The program
  now notes whether a run came to its end before the cut-off reply makes
  it an error, and the power-off asks that (`Agent._ran_to_its_end`,
  `_powers_off`); the run is still an error for whoever reads its
  result. 2,565 tests on the desktop (192 skipped), 2,601 in a scratch
  copy on the Pi 4 (4 skipped); seven faults put in on purpose were each
  noticed. Tried from that copy without sound, with a reply really cut
  off (an output limit of 300 tokens for that one reply): "Bye." and
  "Shut down." each got the goodbye, the line in the record and the
  power-off (a stand-in for the command), "Stop." left the Pi on. Half a
  cent. The details are in "Hands-free", under the goodbye. Deployed at
  18:44 (`071fac1`): the 171 tests of the power-off, hands-free and the
  lights pass in the checkout. A conversation the watch had started at
  18:39 was in progress and was left alone: it has the code of 18:19
  until it ends, and the next one has this.
- 2026-12-28, the end of that evening, on the desktop: the power-off's
  own words in the chat's record. The owner: "add the power-off failure
  warning to the chat's record". The chat's file was closed before the
  power-off and held nothing of it; it is closed last now
  (`Agent._close_record`), so a chat that ended with a power-off ends
  "Powering the Pi off now: you said bye.", and where the command failed
  the warning with its reason stands under that. 2,569 tests on the
  desktop (193 skipped), 2,605 in a scratch copy on the Pi 4 (4
  skipped); five faults put in on purpose were each noticed. Tried from
  that copy without sound, with a command in place of the power-off that
  fails as sudo would, and with one that succeeds: the two files ended
  as they should. A third of a cent. The details are in "Hands-free",
  under the goodbye. Deployed at 19:08 (`ff3c35d`), with no run in
  progress and no program of the robot running: the 175 tests of the
  power-off, hands-free and the lights pass in the checkout, the one
  with a command that really fails among them, and nothing of the day's
  checks is left on the Pi.
- 2026-12-29, morning, on the desktop: the busy light is wired. The
  owner, shown the wiring plan the day before: "The red LED is wired,
  try it out". The Pi was off; started by the owner, it was up from
  07:41:52 (the Pi 4, autostart off, the watch on). The owner was at
  the robot, and the watch started `JustChat` for them four times in a
  quarter of an hour, so the trial was their own conversations: the two
  lights' pins read ten times a second during three of them, nothing
  set. Red was on while the run worked (14.8 s of it for a goodbye, the
  remembering and the cost log), off while it waited, green on a good
  second after the microphone opened, and never both; the owner told the
  robot that the two "seem to be working fine". Between two
  conversations the light by hand: with the pin's own pull-up GPIO25
  reads low where a bare pin reads high (the wire is on the right pin),
  and three flashes of 2.2 s read high. All of it is in "Hands-free",
  "The busy light", the last point. With it: pin 22 a full disc in the
  picture (no ring is left), the row in "The header's pins", the
  README, and `CLAUDE.md` (the light is wired; `pinctrl` counts by
  GPIO). No code changed: 2,569 tests on the desktop (193 skipped), as
  before. Seen by the way and not looked into, both
  told to the owner: the robot, asked in that conversation to light the
  red one, switched GPIO22 (the header's pin 15, nothing on it) with
  its shell, and the watch's lines of those minutes have the head
  turning to and fro between two pans, look after look (see "The
  watch", "The head follows", the point of that day). Read there too:
  the Pi's `.env` names a home of its own for the head, 20 degrees up.
  Deployed at 08:15 (`b9e0535`): the checkout is clean, the picture's
  ten tests pass in it, and pin 22 is a full disc there. A conversation
  the watch had started was in progress and was left alone (its red
  light was on at that moment, the green one out); nothing of the
  program changed, so nothing needs a restart, and the Pi's whole suite
  was not run. Nothing of the checks is left on the Pi: they were fed
  over stdin and wrote no file.
- 2026-12-29, later that morning, on the desktop: the head goes home
  before a power-off. The owner: "Could you make the head return to the
  base position of rotate 0 and tilt +20 deg when I say the "bye" or
  "power off"? commands are given (and also not keep following me), and
  of course before the Pi loses power?" Since then a spoken "bye" or
  "shut down" that powers the Pi off takes the head to its home as soon
  as the word is heard, before the goodbye, and once more right before
  the power goes (`Agent._rest_head`, `head.rest`); and a file in `/tmp`
  says that the head is at rest, for which the watch's looks leave it
  alone until the power is gone, or for two minutes where it does not go
  (`head.at_rest`, `watch.follow`, and `head.look_towards` itself). The
  home is the one the Pi's `.env` names, 0 and 20. The whole of it is in
  "The head", "The code", the point "At rest before a power-off".
  2,601 tests on the desktop (193 skipped), 2,637 in a scratch copy on
  the Pi 4 (4 skipped); 23 faults put in on purpose were each noticed.
  Tried from that copy on the real head, without sound, with one
  conversation on Haiku ($0.0011): the head went from 15 degrees right
  to its home in 0.56 s at the heard "Bye.", before the goodbye, stood
  there at the second call, and a look of the new code's turned
  nothing. "Power off" is not a spoken word of the program's and was
  not made one: the owner was told. Deployed at 09:35 (`1dc4889`), with
  no run in progress and no program of the robot running: the 525 tests
  of the head, the watch, hands-free and the power-off pass in the
  checkout (1 skipped), and the scratch copy is gone. The first
  conversation with the new code was one the watch started for the
  owner half a minute later, at 09:36. When the watch had ended it, the
  trial was made once more from the checkout, against the real watch:
  with the head at rest, two looks that would have turned it said `the
  head stays: it is at rest before a power-off` and it stayed where a
  hand had put it, 12 degrees off; with the rest ended, the next looks
  took it home and then turned it to a person. Not tried, and not a
  session's to try: a real spoken "bye" with the real power-off.
- 2026-12-29, towards 11, on the desktop: "power off" is the third
  phrase that powers the Pi off. The owner, told that it was no word of
  the program's: "add "power off" as a third power-off phrase". It is a
  sixth end word (`console.CONVO_END_WORDS`) and the third of
  `agent.POWER_OFF_WORDS`: spoken, it gets the goodbye of a power-off,
  the head taken home and the Pi powered off, as "bye" and "shut down"
  do; typed, it ends the conversation and no more. What the speech
  service writes was asked first, into memory alone: every way of
  saying it came back as "Power off", and "Power off, please." as a
  sentence. No word of a prompt changed. The whole of it is in
  "Hands-free", the point of that day under the goodbye. 2,609 tests on
  the desktop (193 skipped), 738 of the changed parts in a scratch copy
  on the Pi 4; ten faults put in on purpose, of which one was noticed
  only after two tests had been made to say all three phrases. Tried
  from that copy without sound, on a copy of the owner's `JustChat`:
  three of three goodbyes said that the Pi was powering off, and the
  record reads "you said power off". $0.0060 at Anthropic and $0.0015
  at xAI. The robot's own memory names two words for the program's
  power-off and tells it, for "power off", to get a "yes" and then run
  `sudo poweroff` itself: it was left as it is, and the owner was told.
  Deployed at 10:43 (`79422ec`): the 564 tests of the end words, the
  power-off, hands-free, the head and the watch pass in the checkout (1
  skipped), and the scratch copy is gone. A `JustChat` the watch had
  started at 10:20 was in progress and was left alone: it has the code
  of 09:35 until it ends, in which "power off" is still a message to the
  robot, and the next conversation has this.
- 2026-12-29, about noon, on the desktop: the head's base is 0 and 25
  for good, and the head is put there after a start. The owner: "make
  sure that the "base" head positioning is always 0 deg on rotation and
  +25deg on tilting", and, the Pi restarted meanwhile, "even after
  reboot/restart". The Pi's `.env` had named another home,
  `ROBOT_HEAD_HOME=0,20` (no session's doing): the line was taken out at
  11:52, so the home there is the program's own, and the next look took
  the head `back to pan +0, tilt +25`. And after a start nothing had set
  the head (it lay where the spoken word had left it, limp, until a
  look saw somebody): now the watch's first look after a start that
  sees nobody takes it home at once, and the first time it is taken
  home after a start it is sent there whatever is remembered
  (`watch.follow`, the note `head_placed.txt`). The setting
  `ROBOT_HEAD_HOME` stays in the program. The whole of it is in "The
  watch", "The head follows", the point of that day. 2,619 tests on the
  desktop (193 skipped), 2,655 in a scratch copy on the Pi 4 (4
  skipped); 14 faults put in on purpose were each noticed, the last
  after one more test. Tried from that copy on the real head, which
  stood at its home: the look's words `the head to its home after the
  start: pan +0, tilt +25`, the servos where they were, and nothing at
  the looks after it. Deployed at 12:29 (`41c5ecd`), with no run in
  progress and nobody in view: the 574 tests of the watch, the head,
  hands-free, the power-off and the end words pass in the checkout (1
  skipped), and the scratch copy is gone. The real watch's first look
  with the new code sent the head home once, though it was remembered
  there (`the head back to pan +0, tilt +25`: no look of this start had
  written the note). Then its folder was made as a start leaves it, and
  its next look, at 12:34:04, said `nobody, as before (YOLOE 0.00); the
  head to its home after the start: pan +0, tilt +25`, the look after
  it nothing. Not seen yet: a real start of the Pi with this code,
  which is the owner's to make ("Owed on the Pi" in "The head").
  From about 12:42 the Pi did not answer: `ssh pi` timed out at every
  try until 13:00, and `robot.local` did not resolve at three. Off, or
  off the network: why is not known. No command of the session's
  switches the Pi off or restarts it, and its last ones only read. The
  Pi's last answer, at 12:41:03, showed a conversation the watch had
  started at 12:39:46 (the second deploy began in that second and left
  it alone), the head following to `pan -85, tilt +54` at 12:40:26
  (YOLOE 0.25), and no conversation running at 12:40:30.
  `get_throttled` had read `0x50000` at every reading from 11:54 on.
  Both commits of the change were on the Pi by 12:39:55. Owed there: a
  deploy, for the notes commits made after that, and the first look of
  a real start.
  Why, as the Pi's own records showed once the owner had started it
  again at 13:12:44 ("just restarted the pi"): the owner had come back
  into view at 12:41, and said "power off" to the conversation the
  watch started for them. Its record has "The head is at its home (pan
  0, tilt 25 up) and stays there: the Pi is about to be powered off."
  and, at 12:42:07, "Powering the Pi off now: you said power off." The
  first look of the new start, 21 s after it, saw the owner and turned
  the head to them from that home; they ended the conversation and
  left, and a minute later the head went `back to pan +0, tilt +25`.
  `get_throttled` after that start: `0x0`. The notes commits were
  deployed after it. Still owed: a start with nobody in view, the one
  whose first look takes the head home at once. And the setting stays,
  now at the owner's word: "ok leave the setting in so that way I can
  adjust the "base" angles in the future If I want to!"
- 2026-12-29, evening, on the desktop: the busy light is on from the
  moment a conversation has its place. The owner: "Make sure the red led
  goes on the moment JustChat (or whatever instruction) starts running.
  Ie. when it is loading memory and system instruction etc. until it
  finishes the first greeting." Measured first, on the Pi 4 with the
  code as deployed, one silent start made as the watch makes it: the
  light's pin went high 4.3 s after the start, 3.5 s after the run had
  taken its place, because the run that lights it cannot be made until
  the API library is loaded. Now the program that starts the run lights
  it as soon as the run has its place and its task
  (`main.lit_from_the_start`, in the chat and in the interface), and the
  run takes it from there: in a scratch copy the pin was high 0.02 s
  after the lock was taken, and stayed high through the loading and the
  first reply. What stays dark is the 0.8 s before that (`ui.sh` and
  Python), which the owner was told. The whole of it is in "Hands-free",
  "The busy light", the last point. 2,640 tests on the desktop (193
  skipped), 2,676 in a scratch copy on the Pi 4 (4 skipped); sixteen
  faults put in on purpose were each noticed. Two calls on Haiku,
  $0.0002 each. Deployed at 18:16 (`86a70cb`), with no run in progress
  and no program of the robot running: the 468 tests of the changed
  parts pass in the checkout, and the scratch copy is gone. Then the
  same start twice with the deployed code. Silent: the pin high 0.80 s
  after the start, 0.03 s after the lock. And with the voice, one
  sentence through the speaker and no microphone: the pin high from
  0.80 s to 8.74 s, the reading in which the player had ended. Not
  seen: the LED itself, for which a free pin stood in, and a start by
  the watch's own look. The watch has started conversations with this
  code since 20:45 that evening; the pin was not read as they began.
- 2026-12-29, from about 19:00, on the desktop: the watch's conversation
  has a unit of its own. The owner pasted a prompt that the robot had
  written for them that evening, "robot-watch leaves processes behind":
  asked why the head was not following, the robot had read the
  service's journal and taken systemd's "Found left-over process" and
  "remains running after unit stopped" lines for a fault. They are what
  systemd says of a conversation that a look starts and that outlasts
  the look, ten lines or so at every look while it lasts (415 in the
  twenty minutes since the Pi's start). Nothing was left behind when a
  conversation had ended, no record has a busy microphone, and the head
  had followed, but for the half minute in which the owner was out of
  the camera's view. Not done: stopping what a look started when the
  look ends, which the text asked for and which would have ended every
  conversation with its look. Done, the text's other way: `start_chat`
  runs the launcher in a scope of the user's own systemd,
  `robot-chat-watch-HHMMSS.scope` (`systemd-run --user --scope`), so
  the look's service ends with nothing in it; where no such unit can be
  had, the old way, and the look's line says why. The whole of it is in
  "The watch", "The conversation with whoever comes into view", the
  last point. 2,657 tests on the desktop (193 skipped), 2,693 in a
  scratch copy on the Pi 4 (4 skipped); eighteen faults put in on
  purpose were each noticed. Tried on the Pi from that copy with a copy
  of the watch's unit and a conversation of the check's own: with the
  code as deployed 4 and 7 of those lines, with the change none, and
  the conversation in its unit, going on when the service was told to
  stop and leaving nothing when it was ended. Under a cent. Deployed at
  19:38 (`360d68c`), with no run in progress: the 297 tests of the watch
  and what starts an interface pass in the checkout, the trial gave the
  same with the deployed code, and a unit adds 0.02 to 0.05 s to a
  start. On the Pi the robot's text is an untracked file in the checkout
  (`docs/claude/`), with a copy in `~/Desktop`: both left, and the owner
  told. Seen with the owner's own watch at 20:56, ten minutes into the
  first conversation it started with the new code (20:45:45): the
  conversation in `robot-chat-watch-204545.scope`, and neither of
  systemd's lines in the service's journal.
- 2026-12-29, about 21:00, on the desktop: the robot's memory corrected.
  The owner, told that the `JustChat` memory still held the leftover
  processes as a fault: "Correct the memory". It held it in four lines,
  not one, and since 2026-12-26: that day the robot had read the same
  lines of systemd's, remembered that the watch "leaves arecord
  running" and that it had "stopped the stuck arecord processes", where
  its own check had listed none. Seven places in those four lines now
  say what is so, in the robot's own words, written with
  `Store.set_memory` at 20:57:52, between two of the owner's
  conversations (a loop on the PC waited for the first to end). Tried
  before that on a copy: four questions answered rightly, and the keeper
  kept every sentence; the real keeper did the same a minute after the
  write. 3 cents. The whole of it is in "Memory", "A second correction
  by a session". One thing the owner had been told that evening was put
  right with it: a busy microphone is in four of the 822 saved chats,
  the last of 2026-12-17, not in none. The notes of it were deployed at
  21:05 (`522aa55`), with a conversation of the owner's in progress,
  which a change of the notes alone does not touch.
- 2026-12-30, afternoon, on the desktop: the notes gone through. The
  owner: "update all docs, commit this repo then push to GitHub then
  pull down to Pi". What the three pieces of work of the evening before
  had left unsaid went in: the busy light at a run's start in "The
  windowed interface" and in "Layout", the watch's sessions and where
  systemd keeps a tmux server in "When the SSH connection drops", five
  points on checks in "More about checks" (which part of the sound a
  check uses, timing a start, a copy of one of the Pi's units, what a
  saved chat holds of a tool call, waiting for the owner's run to end),
  the list of these files in `CLAUDE.md`, and in the README's "Setup on
  the Pi" what lets the watch's conversation have its unit: the user's
  lingering. No code changed: 2,657 tests on
  the desktop (193 skipped), as before. Pushed (`e00e2d5`). Not on the
  Pi at first: at 16:40 it answered neither at its address (`ssh pi`
  timed out) nor by its name (`robot.local` did not resolve, twice).
  Why, as its own records showed later: the owner had said "bye" to a
  conversation at 16:31. Back at about 18:01 (the owner: "The Pi is back
  on!") and deployed at 18:04, with a conversation the watch had started
  at 18:02 in progress, which a change of the notes does not touch. That
  start showed two things that were owed. Its first look, with nobody in
  view, took the head to its home at once (`; the head to its home after
  the start: pan +0, tilt +25`; the head stood there already, where the
  "bye" had sent it). And the conversation the next look started has its
  unit (`robot-chat-watch-180200.scope`), with neither of systemd's two
  lines in the journal of that start. `get_throttled` after it: `0x0`.
- 2027-01-01, morning, on the desktop: the memory's budgets doubled a
  third time, to 12,000 words, 160,000 characters and 7,000 words for a
  shortening. The owner had pasted a prompt the robot wrote for them
  that morning (a larger memory, a tool to search the old chats, a
  comparison with what Anthropic offers), was shown a plan, and said
  "start part 1". It went in at once because the `JustChat` memory
  stood at 6,034 words with a shortening owed: the one of 07:41 had
  been stopped from the interface, so the next conversation worth
  remembering would have taken some 2,500 words off. The whole of it is
  in "Memory", the point "The budgets doubled a third time". 2,657
  tests on the desktop (193 skipped), as before. Pushed (`a6a2d35`) and
  deployed at 08:33, with no run in progress, no interface running and
  the memory still whole: 2,693 tests on the Pi (4 skipped). A paid
  check after it, in data folders of its own with made-up memories
  ($0.43, in no cost log of the owner's): a start with a full memory is
  no slower (about 5 s to the first word either way), and a shortening
  at the new figures came whole after 72 s for 18 cents. One figure of
  the notes was wrong and is put right: a memory of 6,000 words is
  about 13,000 tokens, not 8,000, so a full one of 12,000 costs about 6
  cents more for a short conversation on Sonnet 5.6 and 12 for a long
  one, where the plan had said 4 and 8.
- 2027-01-01, about 9:30, on the desktop: the watch leaves a
  conversation alone while it finishes. The owner, told that the
  watch's signal would cut a shortening off: "plan it", and after the
  plan "implement/finish all the plans you gave". Shown on the Pi
  first, with the code as deployed: SIGTERM at "Remembering this
  conversation..." gives "was not put into memory: it was stopped".
  Since then a look sends no signal to a conversation the person has
  ended and that is only finishing, for up to five minutes, and
  somebody who comes back meanwhile gets theirs once it has gone. The
  whole of it is in "The watch", the point "One that is being
  remembered is left to finish". 2,660 tests on the desktop (193
  skipped). Deployed at 09:23 (`5f52246`), with no run in progress.
- 2027-01-01, towards 10, on the desktop: what the watch ends is
  remembered then and there, the second step of the same plan. A look
  no longer closes its conversation (SIGTERM, "remembered at the next
  start", before the next one's greeting): it tells it that nobody is
  there (SIGUSR1), and the conversation ends, is remembered, with a
  shortening when one is due, and closes by itself. Only a program that
  has a handler for that signal is sent it, which the kernel is asked;
  one that still listens a look later is closed as before; and a person
  who is back before the watch could say that it stopped listening is
  an arrival now. Tried in a scratch copy on the Pi before the push:
  2,713 tests (4 skipped), and six cases with real signals at a
  headless interface of the check's own, for three cents. The whole of
  it is in "The watch", the point "What the watch ends is remembered
  then and there". 2,677 tests on the desktop (193 skipped). Deployed
  at 09:47 (`fde2377`), with nothing running: 2,713 tests in the
  checkout (4 skipped), and the watch's real call tried once more
  there. Not seen yet: a conversation of the owner's that the watch
  ends.
- 2027-01-01, about 10:30, on the desktop: a search of the saved chats,
  by word and by meaning, the second part of the robot's prompt of that
  morning (`robot/recall.py`, a module of its own with a command line;
  see "Finding earlier conversations"). No new package: SQLite's
  full-text index, and a sentence model of 23 MB on the onnxruntime the
  watch already has, with its word pieces made in the module. The trial
  on the Pi came first, in a scratch copy: 847 chats are 2,761 passages,
  taken in by word in 0.6 s and given their numbers at 4.7 a second (ten
  minutes of one core, 57 degrees at the most), a search both ways takes
  44 ms, and of twenty questions about one conversation the words alone
  find 10 of 10 in its own words and 5 of 10 in other words, both ways
  10 and 8. In this commit nothing a run does changes: the tool that
  offers it to a run waits for the owner to see its wording.
- 2027-01-01, about 11:20, on the desktop: that search is a tool of
  every run with a memory, `search_chats`, and the memory's block names
  it where it named grep. The owner was shown both texts beforehand and
  had them put in as they were. When a conversation is over, a small
  program of its own takes it into the index. Before that (`fb16eca`)
  the index was made to mend itself after a power cut and to serve two
  programs at once. Tried in a scratch copy on the Pi before the push:
  real runs on Haiku and on Sonnet that had to look something up, for
  four cents, and the index at its real size, at no cost. The whole of
  it is in "Finding earlier conversations", "The tool". 2,752 tests on
  the desktop (205 skipped), 2,788 on the Pi (4 skipped). Deployed at
  11:25 (`65b3e18`), with nothing running: the same 2,788 in the
  checkout, and a real run with the deployed code, on Haiku and in a
  data folder of its own, looked up both things it was asked and had
  them right, for a cent. 22 faults put in on purpose were each noticed,
  one of them only after its test had been made stricter. Not seen yet:
  a conversation of the owner's in which the robot looks something up.
- 2027-01-01, about 12:10, on the desktop: "each Instruction to have its
  own 'search space'", the owner's answer to whether `JustChat` should
  also find other instructions' older chats. `search_chats` now finds the
  chats of the run's own instruction and of no other
  (`recall.search_space`). In the hour before, a run found those of every
  instruction that uses its memory, and so `SelfChatPI` and
  `HeadlessAgentTest2` found each other's. The tool's description says
  so in one changed phrase. The whole of it is in "Finding earlier
  conversations", the point "Which chats". 2,753 tests on the desktop
  (205 skipped), 2,789 in a scratch copy on the Pi (4 skipped); five
  faults put in on purpose against the rule were each noticed. Deployed
  at 12:10 (`5c1057f`), with nothing running, and the 2,789 once more in
  the checkout.
- 2027-01-01, about 12:45, on the desktop: the documents gone through in
  detail, at the owner's asking, with no change to the code. README and
  `TOOLS_REFERENCE.txt` were read from start to end and held against the
  code, by a script of the session's as well: every tool with its inputs
  and choices, every "see ...", every setting, every module and script,
  and the figures that are constants in the code.
  - New in the README: the memory and the earlier conversations side by
    side, what a search looks like, what a memory costs in every call,
    which parts of the data folder need no backup, the `locks` folder,
    the names in the code that are not the owner's to set.
  - Put right, where the program had moved on: a second conversation that
    would listen does not begin (README still had it try for 15 seconds);
    about 2,800 tests, not 2,000; 134 MB of data, not "a few"; the
    160,000 characters `manage_memories` takes; the head's ranges in the
    reference; when two instructions share the prompt cache.
  - In that hour the owner's conversation of 12:28 was the first to look
    something up with `search_chats` and the first to be remembered at the
    new budgets (see "Finding earlier conversations" and "Memory"). Still
    not seen: one that the watch ends.
- 2027-01-01, about 18:00, on the desktop: a plan for an RGB LED on the
  header's pins, its wiring and its code, saved at the owner's word as
  `docs/rgb-led-plan.md` (`6af8c5e`). Not built, and not to be built
  until they say so.
- 2027-01-02, afternoon and evening, on the desktop: who spoke, and how.
  The owner had asked for research and a plan first ("Do NO coding just
  comprehensive research and planning"): whether the hands-free
  transcription could "identify and tag features of the speech, eg. the
  person, tone, speed etc." The report was saved at their word
  (`docs/speech-tagging-research.md`, `ae4d4e2`), and of the plan's three
  steps they chose two ("Do 2").
  - Built: a line of the program's in front of a spoken message, such as
    `<heard speaker="Anna" match="likely" manner="fast"/>`, for a
    conversation that starts with Hands-free on. How it was spoken comes
    from the times of the words, which xAI sends anyway, and from the
    levels the ear measures (`manner.py`). Whose voice comes from a
    speaker model on the Pi (`voiceprint.py`: CAM++, 30 MB, on the
    onnxruntime and numpy that are there, so no new package), once
    somebody has had the robot learn their voice with `voiceprint.sh
    enrol NAME`. The run is told what the line is and that it is a guess
    (`prompts.VOICE_LINE`, which the owner approved as written that
    evening). No feeling is named, and a voice match guards nothing. All
    of it is in "Voices" (`voices.md`).
  - Not built: the plan's third step (a trial of tone), pitch, and each
    person's own usual pace kept from one conversation to the next.
  - 2,900 tests on the desktop (218 skipped); 46 faults put in on purpose
    were each noticed. On the Pi, in scratch copies and in data folders
    of the checks' own: the model timed, the whole chain without sound
    with xAI's voices standing in for people, six sentences through the
    robot's own speaker and microphone, and 15 paid conversations on
    Haiku and Sonnet on what the robot makes of a right, a wrong and a
    missing line.
  - Deployed at 19:01 (`6adf1ac`), after two conversations of the owner's
    that evening and with nothing running: 2,936 in the checkout (4
    skipped), the chain without sound once more from the checkout, and
    three of the paid conversations again. The model's file is in the
    Pi's data folder. A conversation started from then on has the new
    code, and gets a line only for how something was spoken until a
    voice has been learnt.
  - At 19:51 the owner's own voice was learnt, at their asking ("Could
    you start the teaching its my voice on the robot please"). The
    session started it in a tmux of its own on the Pi, with a window on
    the PC that showed it and the five sentences in its message. All
    five were heard at the first reading, 0.83 to 0.90 alike to one
    another, and two remarks in the try-out after it scored 0.79 each:
    the two thresholds stay as they are (see "Voices", "The owner's
    voice"). Not seen yet: a conversation of the owner's with a line in
    it.
