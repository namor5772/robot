# Layout

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- `robot/main.py`: command line. Chooses the run's settings, shows the banner,
  asks for the task, starts the agent. Imports nothing heavy, so `--list`,
  `--skills` and `--help` are instant; the SDK is loaded on a background
  thread (`ClientLoader`) while the person types. `lit_from_the_start`
  (since 2026-12-29) lights the busy light for a conversation that
  listens before the wait for that library; the interface's `Runner`
  starts its runs through the same function.
- `robot/agent.py`: `Agent`, one run from first message to end.
- `robot/api.py`: `build_request` (the one place a request is shaped),
  streaming, and the retry ladder. The only module that imports `anthropic`.
- `robot/console.py`: `Console` (all output and input) and `Interrupts`.
- `robot/tools.py`: the Pi's own tools as `Tool` entries in `ALL_TOOLS`.
- `robot/hearing.py`: recording through the microphone and sending it to
  xAI's speech-to-text service (see "Hearing"). Standard library only.
- `robot/handsfree.py`: `Segmenter` (cuts what was said out of the
  microphone's sound) and `Ear` (the thread that listens while the robot
  waits). See "Hands-free". Standard library only.
- `robot/manner.py`: how a message was spoken (its pace, its pauses, how
  loud against the same voice before), from the words' times and the
  levels the ear measures (see "Voices"). Standard library only.
- `robot/voiceprint.py`: whose voice (see "Voices"): the speaker model and
  what it is fed, the voices that are kept, judging a voice against them,
  learning one, and a command line (`scripts/voiceprint.sh` calls it).
  Since 2027-01-02. Standard library only but for its `Model` and
  `Features`, which alone import numpy and onnxruntime, when a voiceprint
  is made.
- `robot/voicetag.py`: the line the program puts in front of a spoken
  message (`Voice.tag`, `<heard .../>`), the same in words for the screen
  and the record, and `Conversation`, what a run keeps of the voices it
  hears and the judging of each message against it. Standard library
  only.
- `robot/light.py`: the two lights, each a GPIO pin set with the Pi's
  `pinctrl` (`light.LISTENING` and `light.BUSY`; see "Hands-free", "The
  listening light" and "The busy light"). Only the ear switches the
  first; the second is switched by the one conversation that listens
  (from the moment it has its place, `main.lit_from_the_start`, and then
  `Agent._busy`) and by the ear of its waits. Standard library only.
- `robot/turns.py`: the file through which the watch asks for the
  webcam's camera and the ear gives its microphone up for the photo (see
  "The watch", "The camera's turn"). Standard library only.
- `robot/single.py`: one at a time. Two locks, each the kernel's `flock`
  on a file in the data folder's `locks`: the one that every run of the
  watch's conversation instruction (`JustChat`) holds from its start to
  its end, and the one that a conversation which listens holds
  (`listening.lock`). A second run finds the lock held and does not
  start, whoever starts it. `begin` for a run's start (`robot.main`, the
  interface's `Runner`) gives a `Run` that holds what was taken and whose
  `listen` the console asks before it opens the microphone; `taken` and
  `listener` for the watch and for `--can-start`; `refusal` and
  `listening_refusal` for what a refused start is told. Since 2026-12-27
  (see "The watch", "The conversation with whoever comes into view").
  Standard library only; `fcntl` is imported where it is used, and
  without it (Windows) nothing is locked.
- `robot/head.py`: the head (see "The head"): the PCA9685 servo board on
  the kernel's `/dev/i2c-1`, a servo's figures and the file that keeps
  them, a move, the command line that tries and tunes the servos
  (`scripts/head.sh` calls it), the tools `move_head` and
  `head_position`, what the watch turns the head with
  (`look_towards`, and `home` and `look_home` for the way back to where
  it waits), and `rest`, with which a conversation that ends in a
  power-off takes the head home and has the looks leave it there.
  Standard library only; `fcntl` is
  imported where the bus is opened, nowhere else. Written on 2026-12-21;
  on the Pi since 2026-12-23, and both servos tuned since 2026-12-25.
- `robot/memory.py`: what the robot remembers from one run to the next,
  the call that does the remembering, which gives changes that are made
  here, and the call that shortens a memory past its budget (see
  "Memory").
- `robot/recall.py`: finding a passage of an earlier conversation in the
  saved chats, by word (SQLite's full-text index) and by meaning (a small
  sentence model on onnxruntime): the passages, the model's word pieces,
  the index, the search, the tool `search_chats`, the program that
  brings the index up to date after a conversation, and a command line
  (see "Finding earlier conversations"). Since 2027-01-01. Standard
  library only but for its `Embedder`, which alone imports numpy and
  onnxruntime, when it is used.
- `robot/system_prompts.py`: the named system prompts an instruction can
  ask for in place of the built-in one, and the tool that writes them (see
  "System prompts"). Standard library only.
- `robot/watch.py`: the watch (see "The watch"): one look, the switch, and
  the instruction and prompt it makes; since 2026-12-25 also the head
  turned to whoever a look of YOLOE's sees (`follow`), and since
  2026-12-29 put at its home by the first look after a start of the Pi.
  Since that evening the conversation it starts runs in a unit of its
  own, a scope of the user's systemd (`in_own_unit`).
  `scripts/watch.sh` calls it.
- `robot/yoloe.py`: the watch's YOLOE detector, with onnxruntime. Only it,
  `recall.py`'s `Embedder` (since 2027-01-01) and `voiceprint.py`'s
  `Model` (since 2027-01-02) import numpy or onnxruntime; Pillow it shares
  with `image_edit.py`. Its one line says where the person is as well, for
  the head.
- `robot/image_edit.py`: the `edit_image` tool's work, with Pillow,
  imported only when an edit runs (see "Editing a picture" in
  `pictures.md`).
- `robot/power.py`: `power_off`, which switches the Pi off after a spoken
  goodbye (see "Hands-free"). The head is taken home before it
  (`Agent._rest_head`, `head.rest`).
- `robot/speaking.py`: having xAI turn a text into a WAV file, and playing
  it (see "Speaking"). Standard library only.
- `robot/meta.py`: Meta tool schemas, `manage_instructions`, `meta_tools`.
- `robot/spawn.py`: `run_instruction` (child runs, and the tmux session
  that shows one with `show_window`).
- `robot/instructions.py`: `RunSettings`, the library, `settings_from_entry`.
- `robot/skills.py`: `SkillStore`, SKILL.md format, `manage_skills`.
- `robot/models.py`: model lists, capability rules, output caps, price tables.
- `robot/costs.py`: per-call cost, the cost log, the in-progress record.
- `robot/history.py`: trimming and repairing the message history.
- `robot/chats.py`, `robot/datastore.py`, `robot/relay.py`, `robot/prompts.py`.
- `robot/tui/`: the windowed interface (see "The windowed interface").
  - `text.py`: cell widths, wrapping, and `EditBuffer`, the text of a text box.
  - `screen.py`: `Screen` (what everything draws on), `CursesScreen`, and
    `KeyParser`. The only module that imports `curses`, and only inside
    `CursesScreen`.
  - `widgets.py`: `Button`, `Checkbox`, `Choice`, `TextField`, `TextArea`,
    `ListBox`, and `Window` (focus, Tab order, Alt letters, the mouse).
  - `dialogs.py`: `MessageBox`, `PickDialog`, `TextDialog`, `ChecklistDialog`.
  - `editor.py`: `InstructionEditor` and its two small windows.
    `skillsui.py`: `SkillsManager`. `memoryui.py`: `MemoriesWindow`.
    `promptsui.py`: `SystemPromptsWindow`.
  - `app.py`: `App` and `MainWindow`, the output pane, and the three classes
    that join a run to the screen (`UiConsole`, `UiInterrupts`, `Runner`).
- `scripts/deploy.sh` (runs on the Pi: pull, pip install, install tmux, set
  up the `robot-wifi` service; its body is in a `main` function so the pull
  can replace the file safely), `scripts/wifi-reconnect.sh` (that service),
  `scripts/chat.sh`, `scripts/ui.sh`, `scripts/tmux.conf`,
  `scripts/child-window.sh` (the window of a child run, see "Meta tools and
  child runs"), `scripts/autostart.sh` (the interface and its run when the Pi starts, see
  "Starting by itself"), `scripts/head.sh` (trying and tuning the head's
  servos, see "The head"; 755 in git, to be typed by name at the Pi's
  prompt), `scripts/voiceprint.sh` (having the robot learn a voice, and
  the voices it knows, see "Voices"; 755 in git as well).
- `scripts/pi_photo.py` runs on a PC, not on the Pi: it fetches a photo from
  the Pi and opens it in the PC's viewer (see "Pictures").
  `scripts/pi_sound.py` does the same for a sound recording and plays it
  (see "Sound"); it takes the copying, and the rule about where such files
  may go, from `pi_photo.py`. `scripts/yoloe_export.py`, with the yoloe
  project's Python, makes YOLOE's model and copies it to the Pi.
- `scripts/head_measure.py` runs on the Pi, with the checkout's Python:
  the head's two servos measured through the webcam that sits on them (see
  "The head", "The measuring program"). A session's tool, in the repo
  since 2026-12-26 at the owner's word. Not part of the program: nothing
  in `robot/` imports it, and it needs numpy and Pillow. It has the whole
  range any servo is sent, past a servo's saved limits, and does not
  start while the watch is on. `tests/test_head_measure.py` has its
  tests, which are skipped whole where numpy and Pillow are missing.
- `TOOLS_REFERENCE.txt`: every tool a run can be offered, described in
  full, for the owner (see "Tools" in `agent.md`).
- `docs/header-pins.svg`: the picture of the Pi's 40-pin header and what
  is on each pin, shown in the README (see "Target device", "The header's
  pins"). A text file kept by hand, one `<g class="pin ...">` a pin;
  `tests/test_header_picture.py` holds it to the pins' names and places.
- `docs/claude/`: the detailed notes for sessions, one file per topic (see
  "Where the rest is").
- `requirements.txt`: `anthropic==2.8.0`, `python-dotenv==1.2.4`. Pinned on
  purpose: 2.8.0 sends API version 2026-10-21, has no `temperature`
  parameter, sends the key as a Bearer token, and is built on `httpx2`.
  `requirements-yoloe.txt`: numpy, Pillow, onnxruntime, for that detector;
  `deploy.sh` installs it. Since 2026-12-26 the head's measuring program
  uses its numpy and Pillow as well, since 2027-01-01 `recall.py`
  its numpy and onnxruntime, to find by meaning, and since 2027-01-02
  `voiceprint.py` the same two, to tell voices apart. Without it a PC skips
  11 of the detector's tests, 12 of `tests/test_recall.py`, 7 of
  `tests/test_voiceprint.py`, and the 37 of
  `tests/test_head_measure.py` as one: the laptop's
  `.venv` has it, the desktop's goes without, at the owner's word
  (2026-12-10). Do not install it there unasked.
- `RandomCommands.txt` in the checkout is the owner's own notes file, not
  part of the program: it is in `.gitignore` since 2026-11-25, on both
  PCs, and is left alone.
- `.venv/` on each PC (gitignored): the same packages, under Python 3.12 on
  the laptop and 3.13.5 on the desktop.
- `.gitattributes`: LF line endings for `*.sh`, `*.conf`, `*.sse`.
