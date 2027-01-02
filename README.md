# robot

The agent "brain" for a small robot running on a Raspberry Pi 4 Model B
(before 2026-12-07 a Pi 3 Model A+, and before that a Pi Zero 2 W: the same
SD card runs on all three). It talks to
Anthropic's Claude models and can act on the Pi through tools. With a webcam
and speakers attached it also sees, hears speech and talks out loud (see
"Tools"); the hearing and the voice come from xAI's speech services.

The program is a terminal port of the MyAgent harness: the same way of running
saved instructions, the same skills format, the same Meta tools and Convo
mode, the same cost log. In place of MyAgent's graphical windows it has
windows drawn with characters, which work over SSH and on the Pi's own
screen. It leaves out MyAgent's safety-confirm system and every provider
other than Anthropic.

What it can do, in short:

- **Two faces.** A line-by-line chat (`chat.sh`) and a windowed interface
  (`ui.sh`) with buttons, an Instruction Editor, a Skills Manager, a
  Memories window and a System Prompts window. Both run inside tmux and
  survive a dropped connection.
- **Saved instructions.** A task together with its model, thinking level and
  switches, run by name: from the interface, from the command line, headless,
  or by another run as its child.
- **Skills.** Pieces of know-how that every run can draw on, always or on
  demand.
- **Tools.** A shell on the Pi with no restrictions, web search and reading
  web pages, looking at pictures, hearing speech, speaking, turning the
  head its camera sits on, looking things up in its earlier conversations,
  and tools with which it manages its own instructions, skills and memories.
- **Hands-free.** It listens whenever it waits for you, answers aloud if told
  to, and switches itself off at a spoken "bye", "shut down" or "power off".
- **Whose voice, and how.** In a hands-free conversation it is told whose
  voice a message was taken for, once it has learnt that voice, and whether
  it was spoken fast, slowly, with long pauses, or louder or quieter than
  before. All of that is worked out on the Pi itself.
- **Memory.** An instruction with Memory on wakes up knowing what the robot
  remembers of earlier conversations, and can look up the rest in what was
  said in them, by word and by meaning.
- **Starting by itself.** Switched on, the Pi can come up running an
  instruction and listening, with no screen and no keyboard.
- **Watching.** Switched on, it looks through its camera every twenty seconds
  (with YOLOE on the Pi itself; once a minute when the looks are the API's)
  and starts a spoken conversation with whoever comes into view. With
  YOLOE its head turns to follow them.

## Contents

- [Starting a chat](#starting-a-chat)
- [The windowed interface](#the-windowed-interface): the main window,
  starting with the Pi, the watch, more than one at a time, the Pi's own
  screen
- [Every way to start a run](#every-way-to-start-a-run): interface, chat,
  headless, child runs, the watch
- [Saved instructions](#saved-instructions)
- [Skills](#skills)
- [What the robot is told: the system prompt](#what-the-robot-is-told-the-system-prompt):
  what it is for, everything a run's first request holds, how it grows, a
  system prompt of an instruction's own
- [Models and thinking levels](#models-and-thinking-levels)
- [Tools](#tools): how a tool works, seeing, sound, hearing, speaking,
  turning the head, hands-free,
  [whose voice and how it was spoken](#whose-voice-and-how-it-was-spoken),
  child runs
- [Memory](#memory): waking up and falling asleep, finding an earlier
  conversation, the Memories window
- [What you see](#what-you-see) and [What it costs](#what-it-costs)
- [Where things are kept](#where-things-are-kept)
- [Settings in the environment](#settings-in-the-environment)
- [Backing up the Pi](#backing-up-the-pi)
- [Getting back on the Wi-Fi](#getting-back-on-the-wi-fi)
- [Working on it](#working-on-it), [Files](#files) and
  [Setup on the Pi](#setup-on-the-pi), with a
  [picture of the header's pins](#the-headers-pins)

Commands are shown in full, as `bash ~/robot/scripts/chat.sh`. At the Pi's
own prompt the seven scripts typed by hand can be started by name from any
folder (`chat.sh`, `ui.sh`, `autostart.sh`, `watch.sh`, `head.sh`,
`voiceprint.sh`, `deploy.sh`; see "Setup on the Pi").

## Starting a chat

From a PC (the laptop or the desktop, see "Working on it"):

```powershell
ssh -t pi "bash ~/robot/scripts/chat.sh"
```

At the Pi's console:

```bash
bash ~/robot/scripts/chat.sh
```

You get a `you>` prompt straight away. What you type first is the task, and
after every reply you are asked for the next message. `quit`, `stop`, `exit`,
`bye`, `shut down`, `power off` or Ctrl-D end the chat, and so does Enter on an empty line, as in
MyAgent: nothing sent means you are done. (When the robot has asked you a
question, an empty line stops the run.) Ctrl-C stops the reply or command in
progress and returns to the prompt.

To talk instead of typing, start it hands-free:

```powershell
ssh -t pi "bash ~/robot/scripts/chat.sh --hands-free"
```

Whenever the robot waits for you it then listens through its microphone.
Speak, pause for a second and a half, and what you said is sent as your
message, shown as `you> (heard) ...`. Typing still works at the same prompt.
Say "bye" or "stop" on its own to end the conversation; the robot then says
goodbye, and after "bye", "shut down" or "power off" it also switches the
Pi off (see "Hands-free" further down). In the windowed
interface the same thing is the Hands-free box in the bottom row (Alt+H),
which can be ticked and cleared at any time; the bottom line shows
"Opening the microphone...", "Listening", "Hearing you..." and "Working out
what you said...". A green light on the robot, where one is wired (see
"Setup on the Pi"), is on exactly while it listens: speak once it is lit. In a
conversation that starts hands-free the robot also answers out loud: the
program says each reply through the speakers by itself. See "Hands-free"
further down for how it works and what it costs.

To run a saved instruction in place of typing the task, name it:
`bash ~/robot/scripts/chat.sh -l "Name"` (see "Saved instructions", and
"Every way to start a run" for all the other ways).

`chat.sh` runs the chat inside tmux, so it belongs to the Pi and not to your
SSH connection. If the PC sleeps or the connection drops, the chat keeps
running, and the same command brings you back to it.

- To leave a chat running on purpose, press Ctrl-B, then D.
- The mouse wheel scrolls back. To select text, hold Shift while dragging.
- When the chat ends, press Enter to close the window.
- If a line such as `11;rgb:0c0c/0c0c/0c0c` or `61;4;6;7c0;10;1c` shows up at
  `you>` without you typing it, it is your terminal's answer to a question
  from tmux that slipped through. Press Enter before typing anything else: it
  is ignored, not sent, and the prompt comes back. It is the one line that is
  ignored; it does not end the chat the way an empty line does.
- While a chat is starting, such answers are thrown away, and so is anything
  you type before the first `you>` appears.
- A second `chat.sh` while a chat is open joins that chat. Arguments given
  with it (`-l "Name"`, say) are ignored then, and it says so.

Without tmux: `cd ~/robot && .venv/bin/python -m robot.main`. The chat then
belongs to your terminal and ends with it.

## The windowed interface

The same agent behind buttons, lists, text boxes and dialogs, all drawn with
characters. It needs no graphical desktop: it works over SSH and on the Pi's
own screen and keyboard.

From a PC:

```powershell
ssh -t pi "bash ~/robot/scripts/ui.sh"
```

At the Pi's console:

```bash
bash ~/robot/scripts/ui.sh
```

```
 Robot  |  ZZ ui chat  |  claude-haiku-5-5 (Low)  |  conversation
 [ START ] [ STOP ] [ Instruction ] [ Skills ] [ Memories ]   [ Help ] [ Quit ]
┌─ Output ─────────────────────────────────────────────────────────────────────┐
│This instruction has no saved task. Type it as your message.                  ▲
│you> Say hello in exactly five words.                                         │
│  Starting up...                                                              │
│robot> Hello there, friend, nice to meet you.                                 │
│  call 1: $0.0010 this call  |  $0.0010 total  (in:4  out:15                  │
│cache_write:7,579)                                                            │
│you> How hot is your CPU right now? Check, then answer in one sentence.       │
│  call 2: $0.0001 this call  |  $0.0011 total  (in:4  out:71  cache_write:40  │
│cache_read:7,579)                                                             │
│[tool: run_shell_command: {"command": "cat                                    │
│/sys/class/thermal/thermal_zone0/temp"}]                                      │
│robot> My CPU is currently at about 49.4 °C (49388 millidegrees from the Pi's │
│thermal sensor).                                                              │
│  call 3: $0.0001 this call  |  $0.0012 total  (in:2  out:40  cache_write:93  │
│cache_read:7,619)                                                             │
└──────────────────────────────────────────────────────────────────────────────┘
┌─ Your message (Enter sends, empty Enter ends, Ctrl+J new line) ──────────────┐
│                                                                              │
│                                                                              │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
 [x] Activity [ ] Thinking [ ] Tool calls [ ] Debug [ ] Save thinking
 [ ] Hands-free
 Waiting for your message                  F1 Help  F2 Start  F3 Stop  F10 Quit
```

What the main window has:

- **The top line** names the instruction that START will run, with its model,
  its thinking level and whether it is a conversation or a single task. `meta`
  at the end means the instruction's Meta switch is on, which gives its runs
  the group of six Meta tools (see [Tools](#tools)). No other tool is shown
  here. A name too long for the window is shortened with `...`, so that the
  settings after it always stay in view.
- **START** (F2) runs it. What the run shows appears under *Output*, the same
  lines the chat prints. Each START clears *Output* first, as in MyAgent; the
  earlier run's lines are in its saved chat. **STOP** (F3 or Ctrl+C) stops the reply or command in
  progress; while the robot is waiting for your message, it ends the run.
- **Your message** takes the cursor whenever the robot waits for you. Enter
  sends; Ctrl+J starts a new line. `quit`, `exit`, `stop`, `bye` or `shut
  down` on its own ends a conversation, as in the chat. Enter on an empty box ends it too, as
  in MyAgent and in the chat: a conversation ends, and when the robot has
  asked a question the run stops.
- **Instruction** (F4) opens the Instruction Editor: a list of the saved
  instructions and a form for the one selected (name, model, thinking level,
  Fast, Meta, Convo, Memory, Prompt, notes, blocked tools, skills, upgrade
  model, text). Memory is a list: off, shared, each named memory, or a new
  name (see "Memory"). Prompt is a list too: Default, or a system prompt of
  the instruction's own (see "A system prompt of its own").
  *Save* stores the form under the name in the Name box, so a new name makes a
  new instruction. *Use* makes it the one START runs.
- **Memories** (F6) opens the Memories window: what the robot remembers,
  memory by memory (see "Memory"). In a window under 78 columns wide the
  Help button gives up its place to this one; F1 still opens the help.
- **Prompts** (F7) opens the System Prompts window, where system prompts of
  your own are written (see "A system prompt of its own"). The button is
  there in a window of 81 columns or more, and under 90 columns Help gives
  up its place to it; F7 opens the window at any width, and so does the
  last row of the editor's Prompt list. The button has no Alt letter: every
  letter of its name belongs to another control of the main window.
- **Skills** (F5) opens the Skills Manager: every skill with its mode, text,
  description and bundled files. Space on the list switches a skill between
  off, ON (in every prompt) and OD (on demand).
- **The boxes along the bottom** choose what a run shows: Activity (tool lines
  and the cost of each call), Thinking, Tool calls (each call as JSON) and
  Debug (every request sent). **Save thinking** keeps the model's thinking
  in the saved chat. The last one,
  **Hands-free** (Alt+H), has the robot listen for a spoken message whenever
  it waits for you (see "Hands-free" under "Tools"). All six are remembered.
  In a narrow window the boxes take two rows.
- **The bottom line** says what is going on (`Ready`, `Working 0:12`,
  `Waiting for your message`, and with Hands-free `Listening`, `Hearing
  you...`, `Working out what you said...`, and `The microphone is not
  working: trying again...` while it opens the microphone anew), then a
  short message when there is one, then a reminder of the main keys.
- **Help** (F1) lists every key. **Quit** is F10.

Getting around:

| Key | What it does |
|---|---|
| Tab, Shift+Tab | The next or the previous control. |
| Alt+letter | The control that shows that letter highlighted. |
| Enter or Space | Press the button, tick the box, open the list. |
| Escape | Close the window. Unsaved changes are asked about first. |
| Up, Down, PgUp, PgDn, Home, End | Move in a list or a text; look back through the output. |
| Mouse | Click a control; the wheel scrolls. Hold Shift to select text. |

Good to know:

- A run started here is always the run of a named instruction, `Default`
  included, so its saved chat and its cost-log line carry that name. An
  instruction with no text asks you for the task.
- One run at a time. The editors can be used while a run is going; what they
  save applies from the next run.
- Like the chat, it runs inside tmux and survives a dropped connection: the
  same command brings you back, and Ctrl-B then D leaves it running. It has a
  tmux of its own, so a chat can be open as well.
- Starting it again joins it. If the interface is already running, the
  command does not start a second one, whether you type it on a PC or
  at the Pi. There is then one program with several screens: each shows the
  same windows, and any of the keyboards drives them. The window takes the
  size of the screen that was used last.
- At the Pi's own screen it is the same command and the same keys, Shift+Tab
  included. There is no mouse there: the Pi's text screen passes no clicks on
  to a program, so everything is done with the keys.
- Text pasted into the terminal goes into the box that has the cursor, as text.
- It runs on the Pi only: Python on Windows has no curses.
- It needs a window of at least 72 columns by 18 rows, and says so in a
  smaller one until the window is made larger.
- START never has the cursor when the interface opens or a run ends: a
  stray Enter must not start a run that costs money.
- An interface that was open during a deploy keeps the old program until it
  is quit and started again.

Without tmux: `cd ~/robot && .venv/bin/python -m robot.tui`.

Options of `ui.sh`: `-l "Name"` opens on that instruction, `--session NAME`
is a further interface (see "More than one at a time"), `--start` begins the
run without START, and `--headless` is one run nobody has to watch (see "A
headless interface"). `--hands-free` starts with the Hands-free box ticked
whatever it was last time, and with `--no-power-off` a spoken "bye" or "shut
down" ends the conversation without switching the Pi off.

### Starting by itself when the Pi starts

The Pi can start the windowed interface on its own screen when it is switched
on, and begin the run at once, with nothing typed:

```bash
bash ~/robot/scripts/autostart.sh on       # from the next start on
bash ~/robot/scripts/autostart.sh off      # not any more
bash ~/robot/scripts/autostart.sh status
```

What starts is the first interface (the one with no session name) as you
left it: the instruction it had last and its boxes, Hands-free among them. So
tick Hands-free and choose the instruction you want once, and from then on
the Pi comes up running it and listening. To have it come up with another
instruction: join the interface over SSH, end the run with STOP (F3) or a
typed "stop", open the Instruction window (F4), pick the instruction and
press *Use*. That is saved at once; the instruction need not be run.

- It first waits (three minutes at most) for the Wi-Fi and for the clock to
  be set. On the Pi 3 A+ a run was listening about 47 seconds after the Pi
  got its power (not timed on the Pi 4).
- It is the ordinary interface: `ssh -t pi "bash ~/robot/scripts/ui.sh"`
  joins it from a PC, and when the run has ended (say "stop", or type "bye")
  you can choose another instruction there and press START.
- It starts one run per start of the Pi and does not start another by itself
  afterwards.
- Every start of the Pi is then a paid run, and with Hands-free the robot
  answers whoever speaks near it.
- What it did at the start is in `/var/log/robot-autostart.log`.

The Pi needs no screen for any of this, and no keyboard: with none attached,
the SSH command above is how you see the interface. It takes your terminal's
size once you join.

Saying "bye" (or "shut down", or "power off") is different: it ends the conversation and
switches the Pi off (see "Hands-free" under "Tools"). So with autostart on, the robot's day is:
give it power, it comes up and listens, you talk, you say "bye", it switches
itself off, and you can take its power away.

### Watching: a look through the camera every twenty seconds

The robot can keep watch by itself: every twenty seconds it takes a photo and
looks at it (once a minute when the looks are the API's, see "Looking with
YOLOE" below), and it acts when what it sees has changed. When somebody has come
into view it starts a spoken conversation with them, which begins with a
greeting of its own. When it ends that conversation because nobody is there
any more, it says "I see nobody so I'll stop listening" through the
speakers, and the conversation is remembered at once and closes by itself.
While nothing changes it does and says nothing.

```bash
bash ~/robot/scripts/watch.sh on       # from now on, and after every restart
bash ~/robot/scripts/watch.sh off      # not any more
bash ~/robot/scripts/watch.sh status   # which of the two, and the last look
bash ~/robot/scripts/watch.sh show     # join the conversation it has started
```

- What looks at the photo is one of two, chosen by a line in
  `~/robot/.env` (see "Looking with YOLOE" below): YOLOE on the Pi itself,
  at no cost, which the Pi's watch has used since 2026-12-10; or, with no
  such line, a short paid run of the instruction `Watch` on Haiku, which
  `on` makes the first time together with a system prompt of the same name.
  Both are yours to change afterwards, in the Instruction Editor and the
  System Prompts window. Either answers PERSON or NOBODY; the photo before
  it and whatever follows are the program's doing, the same for both.
- The photo is one file in `/tmp`, replaced at every look: none is kept.
  The API's looks send each one to Anthropic to be looked at; YOLOE's never
  let it leave the Pi.
- With YOLOE a look comes every twenty seconds and takes about four, so the
  watch notices you within twenty seconds or so of your sitting down. The API's
  looks come on the minute and take about ten seconds: up to a minute.
- It looks whatever else is running. What follows a look
  waits while the microphone or the speakers are in use: the sentence is
  held back, and no conversation is started, until the first look that
  finds them free. So a robot that listens (Hands-free) never hears the
  watch. Beside a conversation that listens the watch starts none at all
  (see "Only one at a time" below).
- Autostart is not changed by it: with both on, the Pi comes up with the
  interface and the watch, and while that interface's conversation
  listens the watch starts none of its own. With autostart off, the watch
  is the only thing that starts with the Pi.
- Only one `JustChat` runs at a time, whoever starts it (since
  2026-12-27). Every run of it holds a lock from its start until it has
  ended: the watch asks before it starts one, and a second one that you
  start yourself (START in the interface, `ui.sh -l JustChat`, the start
  with the Pi) is refused with a line that says who has it. See "Only one
  at a time" below.

The conversation it starts:

- It is the instruction `JustChat`, listening (Hands-free), in an interface
  of its own that `watch.sh show` joins while it runs. `JustChat` is one of
  the saved instructions on the Pi and yours to change. The watch says no
  sentence of its own before it.
- Each such interface has a name of its own with the time in it
  (`watch-215011`), so nothing you have open can be in its way.
- It starts once per arrival, and not while an earlier one is still
  running. After a restart of the Pi the first look starts one for whoever
  is in view.
- Saying nothing does not end it: it listens for as long as you are in
  view, with no time limit.
- The watch ends it when its looks have seen nobody for a minute (three
  minutes with the API's looks) AND the conversation has not heard you
  speak for that long either, and then says "I see nobody so I'll stop
  listening". One look that sees you again starts the count anew. While
  you talk to it you are there, whatever the camera makes of you: the
  look's line then says `nobody, but heard 12 s ago: the chat goes on`.
- What the watch ends is remembered there and then, with nobody waiting for
  it: the red light stays on for those seconds, and the interface closes by
  itself when it is done. So the next conversation begins with its greeting.
  (Until 2027-01-01 the next one had to remember the last one first, some
  five seconds before it spoke.)
- The photo of every look that missed you while a conversation ran is kept
  in `/tmp/robot-watch/missed/` (the newest 30, named by the time and
  YOLOE's score), so that a miss can be looked at afterwards. `/tmp` is
  memory on the Pi: they are gone when it is switched off.
- Saying "stop" ends it. No new one starts while you stay in view: leave
  until a look has missed you (twenty seconds or so with YOLOE, a minute or
  two with the API's looks) and come back, or give `watch.sh on` again,
  which makes the watch forget what it saw last. When you leave after having
  ended the conversation yourself, the watch says nothing, even while the
  robot is still saying goodbye or remembering the conversation: there is
  no listening left to stop.
- A conversation that is over, and only says its goodbye or is being
  remembered, is left alone by the watch until it has closed, for up to five
  minutes. Should you come back in that time, the look's line says `person,
  no chat yet: the last one is still finishing`, and the first look after it
  has closed starts a new one for you.
- A spoken "bye", "shut down" or "power off" ends it AND switches the Pi off,
  as in every conversation that listens: the Pi then stays off until its
  power is taken away and given back.
- A look that fails to make you out counts as your leaving. With no
  conversation running, the watch notes it without a word and starts a new
  conversation at the next look that sees you.
- `watch.sh off` ends a conversation the watch started, along with the
  looks. That one is closed at once, and is remembered at the next start of
  a run with the same memory.

Only one at a time:

- Two `JustChat` conversations at once would both hear you through the one
  microphone and both answer through the one speaker. So a run of
  `JustChat` holds a lock for as long as it lasts, the goodbye and the
  remembering included. A lock is a marker that the Pi's own system hands
  to one program at a time and takes back the moment that program ends,
  however it ends: nothing is left to clear away after a crash or a power
  cut.
- The watch asks for it before it starts a conversation. If a `JustChat`
  is running that you started yourself, its look says `person: no chat:
  'JustChat' is already running, started by somebody else`, and it starts
  none until you have been out of view and are back.
- If you start a second one yourself, it does not begin. The interface's
  output pane, or the terminal, says: `'JustChat' is already running
  (process 10398, since 2026-12-27 10:00:05), and only one conversation of
  it runs at a time: this one was not started. It is the watch's
  conversation: `watch.sh show` joins it.`
- A conversation you have just ended with "stop" still has the lock while
  it says goodbye and is being remembered, a few seconds: a start in that
  moment is told `It is ending: try again in a moment.`
- The lock is about `JustChat` only (or the instruction
  `ROBOT_WATCH_CHAT` names). Any other instruction starts as often as you
  like.
- The watch also starts no conversation beside ANY conversation that
  listens (Convo and Hands-free on), whatever its instruction and whoever
  started it. Such a conversation says that it listens for as long as it
  runs, so the watch knows it in the moments when its microphone is
  closed as well, while the robot works on a reply. The look's line then
  reads `person: no chat: 'Zero state chat' is listening (process 1234)`,
  and as beside its own conversation the watch starts none until you have
  been out of view and are back, even once that conversation has ended.
- Only one conversation listens at a time, whoever starts it (since later
  on 2026-12-27). A conversation that listens holds a second lock, as
  `JustChat` holds its own, and a second one that would listen does not
  begin: START with the Hands-free box ticked, `ui.sh ... --hands-free`,
  `chat.sh ... --hands-free` and the start with the Pi alike. It says
  who has the microphone: `'JustChat' is already listening (process 19979,
  since 2026-12-27 10:48:46), and only one conversation listens at a time:
  this one was not started. It is the watch's conversation: `watch.sh
  show` joins it. Without Hands-free it can start: it is then typed.`
- So while the watch's `JustChat` is listening to you, say "stop" to it
  before you start another conversation that listens (or join it with
  `watch.sh show`). Typed, any conversation starts beside it, and so does
  a single task whatever its Hands-free box says.
- Ticking the Hands-free box of a conversation that is already running
  typed does not open its microphone while another one listens: its
  output says `Hands-free is not listening: 'JustChat' is listening
  already (process 19979), and only one conversation listens at a time.
  Type instead.` Once that other one has ended, its next wait listens.
- Before it was there, two had been under way at once twice in 253
  conversations: for 13 seconds on 2026-12-15 and for 51 on 2026-12-25.

The head follows (with YOLOE's looks, and a head whose servos are tuned:
see "Turning the head"):

- At every look that sees a person, the head turns so that their face
  comes to the middle of the photo. So the camera follows you around. No
  model is asked and nothing is sent anywhere for it.
- While somebody is in view the looks come about every seven seconds:
  three in each twenty, and for twenty seconds after you were last seen.
  An empty room is looked at every twenty seconds as before. A line
  `ROBOT_WATCH_QUICK=1` in `~/robot/.env` keeps it at twenty seconds
  always (`2`: every ten).
- No face is detected: YOLOE gives the outline box of the whole person,
  and the face is taken to be in the middle of that box from side to side
  and a quarter of its width below its top. That is about right for
  somebody sitting or standing who faces the robot, and less so with an
  arm raised or seen from the side. A line `ROBOT_WATCH_AIM=middle` in
  `~/robot/.env` has it turn to the middle of the person instead.
- Within 3 degrees of the middle it stays put. With several people in view
  it turns to the one YOLOE is surest of.
- When nobody has been seen for a minute, it turns back to its home:
  straight ahead and 25 degrees up (since 2026-12-27; until then it was
  level). From there the photo shows what lies between about 10 and 40
  degrees above the camera's own height, so somebody whose head is lower
  than that is not in it. A line `ROBOT_HEAD_HOME=0,15` in `~/robot/.env`
  names another home: pan, then tilt, in degrees as `head.sh` counts
  them, here straight ahead and 15 up. Without such a line the home is
  the program's own, 0 and 25, and that is how the Pi is set since
  2026-12-29.
- After a start of the Pi the head goes to its home by itself (since
  2026-12-29). With the power off its servos are limp, so it is wherever
  it was left or was turned by hand. The first look after the start,
  about half a minute after the power comes on, sends it home at once if
  it sees nobody, even where the program remembers it to stand there
  already. If that look sees you, the head turns to you instead, and
  goes home when you have been gone for a minute. Its line ends `the head
  to its home after the start: pan +0, tilt +25`.
- It turns slowly. A robot that is listening closes its microphone for the
  moment of the move (the listening light goes out), so that it does not
  hear its own servos, and while you are speaking it does not move at all.
- The look's line says what was done, in `journalctl -u robot-watch` and
  `watch.sh status`: `person, as before (YOLOE 0.87); the head turned to
  pan +18, tilt +0`.
- After a spoken "bye", "shut down" or "power off" it follows nobody: the
  conversation has taken the head to its home for the power-off (see
  "Hands-free"), and
  a look's line then ends `the head stays: it is at rest before a
  power-off`.
- A line `ROBOT_WATCH_FOLLOW=no` in `~/robot/.env` leaves the head alone.
  Do that, or `watch.sh off`, before you put your hands on the head: with
  the watch on it moves by itself.

What it costs and leaves behind:

- A look of YOLOE's costs nothing. One of the API's costs about 0.01 cents,
  a whole day of them about 15 cents, whether anybody is there or not.
- The photo is 640 x 360. A line `ROBOT_WATCH_SIZE=1280x720` in
  `~/robot/.env` makes it larger, which lets the API's looks see a person
  across a room better, at twice the cost. YOLOE gains nothing by it: it
  scales every photo down to 640 x 360 before it looks.
- A Raspberry Pi 3 or a Zero needs one setting for the watch, which a
  Pi 4 does not: the words `dwc_otg.fiq_fsm_mask=0x3` at the end of the
  one line of `/boot/firmware/cmdline.txt`, and a restart. Without them
  the webcam there stops answering after about one photo in five, a photo
  ends a recording of its own microphone that is running, and within
  minutes the webcam drops off the USB until the Pi is restarted. With
  them the camera and the microphone work at the same time, as on a Pi 4.
- On such a board without that setting the watch and a robot that listens
  take turns, which helps and does not cure it. The robot stops listening
  for about three seconds of every twenty while the photo is taken (the
  listening light is out for that time), and while somebody is speaking
  no photo is taken at all. The watch finds out by itself whether turns
  are needed; `ROBOT_WATCH_TURNS=yes` or `no` in `~/robot/.env` overrules
  it.
- A conversation costs what any run of its instruction costs: on the first
  two days, 7 to 25 cents each for `JustChat` on Sonnet, more the longer it
  went. Waiting in silence costs nothing.
- The sentence for nobody is a sound file, made once in the robot's voice
  and kept in `watch_speech/` in the data folder: saying it costs nothing
  and needs no speech service. Change the robot's voice or speed and it is
  made anew, once.
- `journalctl -u robot-watch` shows what each look found since the Pi
  started, and `watch.sh status` the last one. Every look of the API's
  leaves a saved chat and a line in the cost log; the watch keeps only the
  newest 60 of those chats, and the lines stay. A look of YOLOE's leaves
  neither.
- `systemctl status robot-watch.service` says `inactive (dead)` nearly
  always, and that is as it should be: the service is one look. A timer
  starts it every twenty seconds, it looks for a few seconds and ends.
  `systemctl status robot-watch.timer` says whether the watch is ticking.
- The conversation a look starts outlasts that look, so it is not kept
  among the look's programs: it has a unit of its own in your own systemd,
  named for its interface. `systemctl --user status 'robot-chat-*'` shows
  it while it runs, with everything that belongs to it (tmux, the program,
  its recorder or player); when the conversation has ended, the unit is
  gone and nothing of it is left. Until 2026-12-29 the conversation ran
  among the look's own programs, and systemd wrote "Found left-over
  process" and "remains running after unit stopped" into the journal at
  every look for as long as it lasted: lines that looked like a fault and
  were none. Where the conversation cannot have a unit of its own (your
  systemd is not running, or would end when you log out), it is started
  that older way and the look's line says why. A line
  `ROBOT_WATCH_OWN_UNIT=no` in `~/robot/.env` asks for the older way.
- Another instruction for the conversation: a line `ROBOT_WATCH_CHAT=Name`
  in `~/robot/.env`. With `ROBOT_WATCH_CHAT=` (nothing after the sign) the
  watch starts no conversation and says "Let us have a chat" to whoever
  comes into view. `watch.sh status` names the instruction that is set.

#### Looking with YOLOE

The looks can be made on the Pi itself, by YOLOE (Ultralytics' YOLOE-26, a
detector that is told in words what to find: here "person"), in place of
the instruction `Watch`. Nothing is sent anywhere and nothing is paid for;
everything else about the watch stays as above.

```bash
ROBOT_WATCH_DETECTOR=yoloe    # a line in ~/robot/.env: YOLOE looks
ROBOT_WATCH_DETECTOR=api      # or no such line: the instruction Watch
```

- Every look reads the line, so the next look goes by it, and
  `watch.sh status` says which one looks.
- With YOLOE there is a look every twenty seconds, and a conversation the watch
  started ends once nobody has been seen or heard for a minute. The API's looks stay
  at one a minute, each a paid call, and its conversations end after three.
- Each look's line ends with YOLOE's best score for a person, from 0 to 1: `journalctl -u robot-watch` shows lines such as
  `person: started the chat 'JustChat' (YOLOE 0.87)`. From 0.20 it counts
  as somebody there; a line `ROBOT_WATCH_YOLOE_CONFIDENCE=0.3` in `.env`
  sets another figure. On the robot's own photos, people scored 0.2 to
  0.9 and empty rooms under 0.1.
- Unlike the instruction, YOLOE counts a person on a screen or in a
  picture on the wall.
- What it asks of the Pi: a look takes about 3.6 seconds of processor time
  in all, the photo included (YOLOE itself runs on two of the four cores),
  so the looks keep about a third of one core busy all the time. The Pi 4
  stayed at about 56 degrees with them.
- It needs three packages, which `deploy.sh` installs
  (`requirements-yoloe.txt`), and its model, `~/robot-data/yoloe/person.onnx`.
  A PC with the yoloe project next to this checkout makes the model and
  copies it to the Pi, from the checkout:

  ```powershell
  ..\yoloe\.venv\Scripts\python.exe scripts\yoloe_export.py              # size s
  ..\yoloe\.venv\Scripts\python.exe scripts\yoloe_export.py --size m     # a larger one
  ```

  With either missing, every look fails and its line says what is
  missing: the watch never turns to the paid looks by itself.

### More than one at a time

Whatever runs an instruction is a program of its own, taking 80 to 95 MB.
The Pi 4 has about 3,800 MB; the Pi 3 A+ and the Pi Zero 2 W had 415 MB,
which is where the figures "on a small board" below come from. So there are
three limits:

| What | Limit |
|---|---|
| Instructions in one interface | One at a time: START is off while a run is going. |
| `JustChat`, the conversation the watch starts | One at a time on the whole Pi, whoever starts it: a second one does not begin (see "Watching", "Only one at a time"). |
| Conversations that listen (Convo and Hands-free on) | One at a time on the whole Pi, whatever their instruction: a second one does not begin, and typed it can. |
| Child runs that a run starts itself (`run_instruction`, with Meta on) | As many as there is memory for, and never more than 8 at once in all, counting the children that children start: one is started only while 110 MB is free. On a small board that came to two at once; the Pi 4 has memory for all 8. |
| Interfaces and chats open at once | No fixed number. What memory limits is how many are working at the same moment: about three on a small board, however they were started, and far more on the Pi 4. One that is open but idle takes far less (see below). |

A chat and the interface can be open together: `chat.sh` and `ui.sh` each
have a tmux of their own. For a second interface, give it a session name:

```bash
bash ~/robot/scripts/ui.sh --session 2
```

From a PC that is `ssh -t pi "bash ~/robot/scripts/ui.sh --session 2"`.

At the Pi's own screen every interface can have a text terminal to itself.
Hold Alt and press F2 for the second terminal, log in there (it asks the
first time), and start the interface with `--session 2`. Alt+F1 goes back to
the first terminal, and Alt+F3 to Alt+F6 are four more. The keys work while
an interface is on the screen, and whatever you leave keeps running.

- Any short name will do in place of the 2: up to 12 letters, digits, `-`
  or `_`.
- The same command brings you back to that interface later. Without
  `--session` you get the first one, which is also what `--session 1` means.
- Each interface shows its name in its top row (`Robot 2  |  Default  | ...`)
  and remembers its own instruction in use and its own display boxes.
- `-l "Name"` still works beside it: `ui.sh --session 2 -l "Zero state chat"`.

All the interfaces are in one tmux, and its keys go from one to the other:

| Keys | What happens |
|---|---|
| Ctrl-B then `)` | The next interface. |
| Ctrl-B then `(` | The one before. |
| Ctrl-B then `s` | A list to pick from. |
| Ctrl-B then D | Leave them all running. |

The interfaces share the instructions, the skills and the cost log, and each
keeps its own runs and saved chats.

#### What an interface remembers, and what it does not

Several interfaces are like several MyAgent windows: separate programs, each
with a run of its own and something it remembers. An interface remembers
two things, in a file of its own (`tui_state.json` for the first,
`tui_state_NAME.json` for one started with `--session NAME`):

- the NAME of the instruction it has in use: the one last chosen with *Use*
  in the Instruction Editor. Running an instruction does not change it, and
  neither does a chat, a headless run or a child run;
- its six bottom-row boxes (the five display boxes and Hands-free).

So there is one remembered instruction per interface, not one for the Pi.
An interface started under a name never used before has no file yet and
opens on `Default`, and so does one whose instruction has been deleted.
`-l "Name"` on the command line takes the place of the remembered one for
that start. The first interface's file is also what decides which
instruction starts with the Pi.

Everything else comes with the instruction, not with the interface. It is
kept in the instruction's own entry and looked up from the name when START
is pressed:

- its text, model, thinking level and fast mode;
- Meta, Convo and Memory, on or off;
- which tools are blocked for it;
- its own skill modes, where it has any;
- its upgrade model;
- which memory it uses: the shared one, or one with a name.

What follows from that:

- Two interfaces with the same instruction in use get the same settings.
  Change its model in the editor from one of them, and the other runs it on
  the new model the next time.
- The settings are read at START. A run that is going keeps what it started
  with.
- A memory belongs to its name, not to an interface: two interfaces whose
  instructions name the same memory read and write the same one.
- The earlier conversations the robot can look into belong to the
  instruction: two interfaces that run the same one find the same ones, and
  two instructions never find each other's, whatever memory they use (see
  "Finding an earlier conversation").
- To run the same task with different settings in two interfaces, make two
  instructions.

Two things are in neither place:

- Every skill has a general setting (on, on demand or off) that all
  instructions share. An instruction's own skill modes take its place for
  that instruction's runs; an instruction with none uses the general ones.
- All interfaces share the one microphone and the one speaker. So only one
  conversation listens at a time, and a second one that would listen does
  not begin (see "Watching", "Only one at a time").

Compared with MyAgent: there each window is told apart by a number it is
given when it starts (1, 2, 3 in the order of starting), and it remembers
its window's size and place and its model settings as well. Here the name is
the one you type, so session 2 is the same one whatever was started first,
and typing the name again brings that interface back.

An interface takes about 80 MB when it starts. One that sits idle gives most
of that back when memory gets short: the Pi squeezes it into compressed
memory, and brings it back when the interface is used again. Measured on
2026-11-19 with no run going in any of them:

| Interfaces open | Memory still available | What each held |
|---|---|---|
| Two | 120 MB | 83 MB each |
| Three | 141 to 147 MB | The new one 79 MB, the two older ones 33 and 41 MB |

So three open interfaces left more room than two. Whether a run can start
child runs (110 MB must be free) depends on the memory at that moment, not on
how many interfaces are open.

An interface in which the robot has looked something up with `search_chats`
holds some 80 MB more from then on: the small model that finds by meaning
stays loaded until the interface is closed. On the Pi 4 that is nothing to
mind, and on a board with 512 MB it is never loaded.

### On the Pi's screen with no keyboard there

The Pi 4 has room for a keyboard beside the webcam; the Pi 3 A+ had one USB
port, so with the webcam in it there was no keyboard at the Pi. Either way
its screen can show what you do from a PC. Over SSH, this
puts the interface on the Pi's screen:

```bash
sudo openvt -c 8 -s -- sudo -u $USER env TERM=linux bash ~/robot/scripts/ui.sh
```

Then `bash ~/robot/scripts/ui.sh` in the same SSH terminal joins it: the
screen and your terminal show the same windows, and your keyboard drives
them. If the interface was running already, the first line joins it too.

For a plain terminal in place of the interface, start a tmux session and put
that on the screen:

```bash
tmux new -A -s shared
sudo openvt -c 8 -s -- sudo -u $USER env TERM=linux tmux attach -t shared
```

- The picture takes the size of your SSH window, as always with two screens.
  The Pi's screen has 240 columns and 67 rows, so a smaller window sits in
  its top left corner. `sudo setfont -C /dev/tty8
  /usr/share/consolefonts/Uni3-TerminusBold32x16.psf.gz` doubles the letters
  on that screen, which then has 120 columns and 33 rows.
- `sudo chvt 1` puts the screen back on its usual terminal, and `sudo chvt
  8` shows the other one again. Whatever runs keeps running.
- `openvt -c 8` uses the Pi's eighth text terminal, which nothing else uses,
  and `-s` switches the screen to it.

## Every way to start a run

A run gets started in one of three ways: from the windowed interface, by the
chat program, or by another run as its child. The watch uses two of them by
itself (see "By the watch" below). Whether it is a single task or
a conversation is not decided by how it starts but by the instruction (see
"Single task or conversation" below). The commands are as typed on the Pi in
`~/robot`; from a PC put them in `ssh -t pi "..."`.

### From the windowed interface

| How it starts | Command | Notes |
|---|---|---|
| By hand | `bash scripts/ui.sh`, then START | Runs the instruction the interface remembers. It is inside tmux, so it survives a dropped connection. |
| On a named instruction | `bash scripts/ui.sh -l "Name"`, then START | Opens on that instruction instead of the remembered one. |
| A further, separate interface | `bash scripts/ui.sh --session 2` | A run of its own, and its own remembered instruction and boxes. Any short name will do for the 2. |
| Without pressing START | `bash scripts/ui.sh --start` | The run begins by itself; the interface stays afterwards. |
| Headless | `bash scripts/ui.sh -l "Name" --headless` | One run that nobody has to watch, in an interface of its own that closes when the run has ended (see "A headless interface" below). |
| When the Pi starts | `bash scripts/autostart.sh on`, once | Starts the first interface with `--start` on the Pi's own screen (see "Starting by itself when the Pi starts"). |
| Joined from another screen | `bash scripts/ui.sh` again | The same program and the same run, on a second screen. |

You type into its input box, stop a reply with STOP, and speak to it when its
Hands-free box is ticked.

#### A headless interface

`ui.sh -l "Name" --headless` is MyAgent's `--headless` for the robot: the
run of that instruction starts at once, in an interface that is not put on
your screen, and the interface closes by itself when the run has ended.

```
$ ui.sh -l "Night watch" --headless
Started as the interface 'h1'. It closes when the run has ended.
To watch it meanwhile: ui.sh --session h1
```

- Every headless start is an interface of its own: it takes the first free
  of the names `h1`, `h2`, ... and never joins one that is running. Give it
  a name of your choice with `--session NAME`; a name that is in use is
  refused.
- It is a whole interface all the same. `ui.sh --session h1` shows it while
  the run goes, its bottom line says `Headless: closes when the run ends`,
  and you can read along, answer a question or press STOP. Ctrl-B then D
  leaves it running again.
- It remembers nothing: no file is written for `h1`, so the next `h1`
  starts with the boxes at their usual settings (Hands-free off).
- The instruction must be there and must have a saved task. If not,
  `ui.sh` says so at once and starts nothing.
- A question is not answered by anybody unless you join. An instruction
  with Convo on waits for a message after every reply (`ui.sh` says so when
  it starts one): for a run nobody watches, use an instruction with Convo
  off.
- The saved chat and the line in the cost log are written as for any run.

Compared with `robot.main -l "Name" --headless` (the chat program,
headless): that one ends at its first question and cannot be watched or
stopped from a screen; this one waits for you and can be joined at any
time, and it takes the memory of a whole interface.

### With the chat program

| How it starts | Command | Who answers its questions |
|---|---|---|
| In tmux, typing the task | `bash scripts/chat.sh` | You, at `you>` |
| In tmux, a saved instruction | `bash scripts/chat.sh -l "Name"` | You, at `you>` |
| Directly, without tmux | `.venv/bin/python -m robot.main` (with or without `-l "Name"`) | You. The run ends if the terminal goes away. |
| With speech | add `--hands-free` | You, speaking or typing. At a terminal only. |
| Piped | `printf 'first\nsecond\n' \| .venv/bin/python -m robot.main` | The piped lines, in order. The end of the input ends the run. |
| Headless | `.venv/bin/python -m robot.main -l "Name" --headless` | Nobody: a question ends the run. It needs a saved instruction that has text. |
| Headless with a relay | add `--relay-dir DIR` | Another program, through files in that folder. |
| Nothing sent | add `--dry-run` | Prints the first request and costs nothing. |

A second `chat.sh` while a chat is still open in tmux rejoins that chat and
ignores the `-l "Name"` given with it.

These work with any of the above: `--model` and `--mode` (for this run only,
nothing saved changes), `--prepend-file` and `--extra-file` (text in front of
and after the instruction, for this run only), `--result-file` (the outcome
as JSON), the display options `--thinking`, `--tool-calls`, `--debug` and
`--no-activity`, and `--save-thinking` (keeps the model's thinking in the
saved chat). `--help` lists them all.

### As a child of another run

A run whose instruction has Meta on can start a saved instruction as a child
with its `run_instruction` tool. A child is always the chat program, headless.

| Variant | What the parent run gets | Who answers the child's questions |
|---|---|---|
| Not waited for (the default) | An answer at once, with the child's process number | Nobody: it stops at its first question |
| Waited for (`wait`) | The child's final report | You, at the parent's terminal or interface |
| With `answers` | As above | The prepared answers, in order. When they are used up the child stops. |
| With `show_window` | As above | As above. You can also watch what it writes, in a tmux session `child-NAME-PID`. |

A child may start children of its own; those may not. See "Tools" for how
many can run at once.

### By the watch

With the watch on (`bash scripts/watch.sh on`, see "Watching: a look through
the camera every twenty seconds"), two kinds of run start with nobody typing
anything:

| What | How it is started | Notes |
|---|---|---|
| A look, once a minute (every twenty seconds with YOLOE) | The chat program, headless, on the instruction `Watch`; with YOLOE, `python -m robot.yoloe` and no run | A single task of two calls, started by a timer of the system (`robot-watch.timer`, which ticks every twenty seconds). A look of YOLOE's is no run: no call, no saved chat, no line in the cost log. |
| A conversation, when somebody has come into view | A headless interface on the instruction `JustChat`, with Hands-free | Named `watch-` and the time. `bash scripts/watch.sh show` joins it. It runs in a unit of its own, `robot-chat-watch-` and the time, which `systemctl --user status 'robot-chat-*'` shows. |

### Single task or conversation

- **Convo off**: the run does its task and ends. It can still ask you
  something through its `user_prompt` tool.
- **Convo on**: after every reply it waits for your next message. `quit`,
  `stop`, `exit`, `bye`, `shut down` or `power off` on its own, or an empty
  reply, ends it.

### Stopping and ending

- Ctrl-C in the chat, or STOP (F3) in the interface, stops the reply or the
  command in progress. In the interface, STOP while the robot waits for your
  message ends the run.
- An end word (`quit`, `stop`, `exit`, `bye`, `shut down`, `power off`) or an
  empty reply ends a conversation. An empty reply to a question the robot
  asked stops the run.
- A SPOKEN "bye", "shut down" or "power off" in a hands-free run ends the
  conversation and powers the Pi off. Typed, each only ends the run.
- Stopping a run that is waiting for a child stops the child as well.
- Quit (F10) in the interface asks first when a run is going, then stops it
  and waits until its cost is logged and its chat saved. With Memory on, its
  conversation is remembered at the next start of a run with that memory.
- The watch ends a conversation it started when nobody has been seen or heard
  for a minute. That one is remembered before it closes (see "Watching").
- Ctrl-B then D leaves a chat or an interface running in tmux and gives you
  your terminal back. It ends nothing.
- The chat program ends with exit code 0, with 1 when the run ended in an
  error, and with 2 when it could not start (no such instruction, no key).

### What is remembered afterwards

- An interface remembers its instruction and its bottom-row boxes, each
  interface under its own name (see "More than one at a time").
- A chat, a piped run, a headless run and a child run remember nothing of
  that kind: the instruction is named with `-l` each time.
- Every run, however it was started, leaves a saved chat and a line in the
  cost log, and its conversation is remembered if its instruction has Memory
  on. A run that was killed leaves its transcript as far as it got, and its
  cost is logged at the next start of any run.
- What was said stays there word for word, and later runs of the same
  instruction can look it up if that has a memory (see "Finding an earlier
  conversation"). When a run with a memory has ended, a small program of its
  own takes the new conversation into the index for that, at the lowest
  priority and for some seconds.

Two things start runs by themselves, and each has a switch that is off
unless you set it: the start with the Pi (`autostart.sh`) and the watch
(`watch.sh`), whose timer ticks every twenty seconds (a look at every tick with
YOLOE, at the first of each minute with the API). Nothing else runs on a
schedule; a headless run is what a scheduled job of your own would use.

## Saved instructions

An instruction is a saved task together with the settings to run it with:
model, thinking level, fast mode, Meta on or off, Convo on or off, Memory on
or off (see "Memory"), blocked tools, skill modes and an upgrade model. Its text is the first message of the
run.

```bash
.venv/bin/python -m robot.main --list            # show the library
.venv/bin/python -m robot.main -l "Name"         # run one
bash scripts/chat.sh -l "Name"                   # run one inside tmux
```

- A run with **Convo off** is a single task: it works until the model is done
  and then ends. If the model needs you, it asks through its `user_prompt`
  tool.
- A run with **Convo on** is a conversation: you are prompted after every reply.
- The entry named **Default** holds the settings of a chat started without a
  name. Change it to change the everyday chat. It is re-created if deleted.

### A chat and an instruction compared

A chat is not a separate mode. It is an ordinary run with no saved task,
using `Default`'s settings, and `Default` has Convo on.

| | Plain chat (no `-l`) | Instruction (`-l "Name"`) |
|---|---|---|
| First message | You type it at `you>` | The instruction's saved text |
| Settings | Borrowed from `Default` | The instruction's own |
| Convo | On, because `Default` has it on | What the instruction says (off unless set) |
| Name in the cost log and saved chat | None (`Agent_<time>`) | The instruction's name |

A plain chat uses only `Default`'s settings: any text saved in `Default` is
ignored unless you run it by name with `-l Default`. An instruction with no
text asks you for the task when run at a terminal.

The robot is told which instruction and which model it is running as, so you
can ask it ("which model are you on?").

### Creating and changing instructions

Three ways:

- **The Instruction Editor** of the windowed interface (above): a form with
  the name, the model, the thinking level, the switches and the text.
- **Ask the agent.** With Meta on it creates, changes and deletes instructions
  and skills itself ("save this as an instruction called Night watch", "make
  the default model Haiku").
- **Edit the file by hand** (below).

Whichever way, a change applies from the next run, not the one in progress.

An instruction saved under a new name is a new instruction. It uses whatever
memory it names, and it starts with no earlier conversations to look into:
`search_chats` goes by the name a conversation was held under (see "Finding
an earlier conversation").

The library is one JSON file, `~/robot-data/agent_instructions.json`. Each
instruction is a named block, for example:

```json
{
  "Default": {
    "text": "",
    "model": "claude-opus-5-5",
    "thinking_mode": "low",
    "meta": true,
    "conversational": true
  },
  "Health check": {
    "text": "Report your CPU temperature, free memory and disk space in three short lines.",
    "model": "claude-haiku-5-5",
    "thinking_mode": "low",
    "meta": false,
    "conversational": false
  }
}
```

Only `text` is needed; anything left out takes a default (Opus 5.5 at its
Adaptive thinking level, Meta off, Convo off). `thinking_mode` is one of
`off`, `adaptive`, `low`, `medium`, `high`, `xhigh`, `max`; a level the model
lacks is replaced by the nearest it has, with a warning. Other fields: `notes`
(for you, never sent to the model), `fast_mode`, `blocked_tools` (a list of
tool names), `skill_modes` (see "Skills"), `upgrade_target` (see "Models and
thinking levels"), `memory` (true or false) and `memory_name` (which memory:
left out or empty is the shared one, see "Memory").

- After a hand edit, check the file:
  `python3 -m json.tool ~/robot-data/agent_instructions.json`. If it cannot be
  read, the robot leaves it alone, warns, and runs with built-in settings.
- Meta is what lets a chat manage instructions. If you turn Meta off in
  `Default`, the plain chat can no longer change anything, including turning
  it back on: edit the file, or delete the `Default` block so it is re-created.
- Entries copied from MyAgent's library work. Settings the robot does not have
  are ignored, and an entry for another provider is refused when run.

## Skills

An instruction is something to do; a skill is something to know. A skill is a
piece of know-how in its own folder, which any run can draw on:

```
~/robot-data/skills/
  check-power/
    SKILL.md
    scripts/report.sh        (optional: any files and sub-folders)
```

`SKILL.md` is a short header followed by the skill's text:

```
---
name: check-power
description: How to check the robot's power supply. Use when asked about power.
mode: on_demand
---

To check the power supply, run `vcgencmd get_throttled` with the shell tool.
throttled=0x0 means the supply has been fine since boot.
```

Each skill has a mode:

- **enabled**: its text is part of every system prompt.
- **on_demand**: only its description is listed; the agent fetches the text
  with `get_skill` when it applies. Write the description as what the skill
  does and when to use it, because that line is how the model decides.
- **disabled**: not used. This is what a new skill gets unless you say otherwise.

`.venv/bin/python -m robot.main --skills` lists them.

- **Creating one:** ask in a chat, naming the skill, its mode, its description
  and its content. A good way is to have the robot do the job once and then
  say "save what you just did as a skill". It applies from the next chat.
- **Reading and changing them:** the Skills Manager of the windowed interface
  shows every skill, its text, its description and its bundled files, and
  switches its mode with one key.
- **Bundled files:** the robot can list, read, write and delete files inside a
  skill's folder. When it fetches a skill that has such files it is told where
  the folder is, so it can run a bundled script with the shell.
- **Per instruction:** an instruction may carry its own `skill_modes`, a list of
  skills with the mode each has for its runs. Then every skill it does not
  name is off for those runs. Without one, the instruction follows each
  skill's own mode. Only the run is affected; the skills are not changed.
- **Copying skills in:** the format is MyAgent's, so a skill folder copied from
  there works as it is. A plain Anthropic-format skill has no `mode` line and
  comes in as disabled until you set one. A skill written for MyAgent may
  name tools the robot does not have (`run_command` where the robot has
  `run_shell_command`).

The skills on the Pi on 2026-11-28, and the same eight on 2026-12-09. They
are data on the Pi, not part of this repository, and `--skills` shows what
is there now:

| Skill | What it is for |
|---|---|
| `robot-identity` | How the robot replies: briefly and out loud, and that its voice can be changed. |
| `take-photo` | Taking a photo with the webcam and looking at it with `view_image`. |
| `record-sound` | Recording through the webcam's microphone to a WAV file. |
| `play-sound` | Playing a WAV file through the speakers: one of its recordings, or any other. |
| `cpu-temp` | Reading the CPU temperature, and how hot is hot on this board. |
| `wifi-monitor` | The `robot-wifi` service and its log of drops and reconnects. |
| `weather` | Real weather for a place: forecast and current readings. |
| `share-price` | A near-live share price, index or exchange rate, with the day's change. |

Their modes are not listed here because they change: on that one day the
skills' own modes went from one enabled and seven on demand to all eight
enabled. And an instruction can carry modes of its own, which then count for
its runs: `Default` did, with `robot-identity` off and the other seven on
demand, so a plain chat's prompt held the seven descriptions and no skill's
full text. An enabled skill's text is in every prompt of the runs it is
enabled for; one on demand costs only its description until a run fetches
it. `--dry-run` shows what a given run gets (see the next section).

## What the robot is told: the system prompt

Every run starts with a system prompt: the standing text the model is given
before the task. Its wording is the same for every instruction (unless the
instruction has a prompt of its own, see "A system prompt of its own"
below), and a few parts of it are filled in from the instruction's settings. The instruction's
own text is not in it: that is sent as the first message, the task.

It is sent in two blocks.

**Block 1, the same for every run that shares its settings:**

| Part | Where it comes from |
|---|---|
| The opening lines: the robot's name and character | The owner's own text, in `robot/prompts.py` |
| Speak as Otto in the first person; answer about this Raspberry Pi, which is the chat terminal it is using; stay in the part it plays, and where it came from | The owner's wording too (since 2026-11-28), in the same file |
| The tools are the only way to sense or act; say plainly what it cannot do; never invent a sensor reading | Fixed |
| Carry the task out fully, chaining tools without asking | Fixed |
| One paragraph that depends on Convo | Convo on: "This is a conversation ... just reply", with `user_prompt` only for an answer needed in the middle of a task. Convo off: a single task, where it must ask through `user_prompt`. |
| Plain text only, no Markdown | Fixed: replies are shown in a plain terminal |
| The text of every skill that is enabled | The skills on the Pi, as that instruction has them |
| The list of on-demand skills, each with its description | The same. With none on demand, the list and the `get_skill` tool are left out. |

**Block 2, different from run to run:**

| Part | When |
|---|---|
| "About this run": which instruction the robot's chat terminal is running (or that it was started on `Default`'s settings) and the model the terminal is on. The model is spoken of as the terminal's, not the robot's own. | Always |
| A sentence saying that after `upgrade_model` the terminal is on the model the tool's result names | Only when the run has that tool (Meta on) |
| That this is a hands-free run, that the program says each reply aloud as written, and not to use `speak` for a reply | Only in a conversation that starts with Hands-free on |
| What the line is that the program puts in front of a spoken message (whose voice it was taken for, and how it was spoken), that it is a guess, and how to take it (see "Whose voice, and how it was spoken") | Only in a conversation that starts with Hands-free on, on a machine that can hear |
| What the robot remembers, its diary of the last conversations, when it was last awake, and where its conversations are kept word for word, with the advice to look there with `search_chats` before it says that it does not know | Only with Memory on (see "Memory") |

So what differs between two instructions is small: the Convo paragraph, the
skills, and block 2. Two instructions with the same Convo setting and the
same skills have the same block 1 word for word, whatever their text, model
or name. That is on purpose. Block 1 is what is written to the prompt cache
(see "What it costs"), together with the list of tools that goes before it.
So runs of different instructions started within five minutes of each other
share it, where they are on the same model and have the same tools as well,
and only the first pays for writing it. An instruction with a memory and one
without do not: only the first is offered `search_chats`.
Nothing in the prompt changes during a run: a skill or an instruction made
in the middle of one takes effect from the next.

Not in the system prompt, but sent with it and different per instruction:
the list of tools with their descriptions (Meta adds six, a memory adds
`search_chats`, and an instruction's blocked tools are left out), and the
model, thinking level and fast mode, which are settings of the request.

To see exactly what a run would be told, without sending anything and at no
cost:

```bash
cd ~/robot
printf 'hello\n' | .venv/bin/python -m robot.main --dry-run            # a plain chat
.venv/bin/python -m robot.main -l "Name" --dry-run                     # a saved instruction
```

It prints the banner and then the whole first request: the two `system`
blocks, the tools and the first message. On 2026-11-28 a plain chat's block 1
was 3,470 characters, most of it the seven on-demand skills' descriptions,
and its block 2 was 279.

### What the system prompt is for

The system prompt sets who the model is and how it behaves for the whole
run. The model treats it as the standing frame for everything that follows.
The built-in one holds four kinds of thing:

- **Who the robot is**: the name Otto, the character, speaking in the first
  person, staying in the part.
- **Rules that hold for every reply**: never invent a sensor reading, say
  plainly what it cannot do, plain text with no Markdown.
- **The situation**: that it is on a Raspberry Pi, that the tools are its
  only way to sense or act, whether this is a conversation or a single task.
- **How to go about the work**: carry the task out fully, chain tools
  without asking.

It does not describe the tools. Each tool brings its own description, which
is sent with every request (see "How a tool works" under
[Tools](#tools)). What belongs where:

| Kind of information | Where it goes |
|---|---|
| What a tool does and what inputs it takes | The tool's own definition |
| How to do a particular job with the tools (which command takes a photo) | A skill |
| Who the robot is and how it always behaves | The system prompt |
| What the robot knows of earlier conversations | The memory |
| What was said in them, word for word | The saved chats, which the robot looks into with `search_chats` |
| What to do in this run | The instruction's text |

The system prompt mentions a tool only for a rule about when to use it,
which the tool's definition cannot know. The built-in prompt has two such
rules: "use a tool to get the real value" instead of inventing a reading,
and the rule about `user_prompt`. A single task run is told that a question
written as plain text will never be answered, so it must ask through
`user_prompt`; a conversation is told that it may simply reply. (A third
comes with a memory, in block 2: to look a detail up with `search_chats`
before saying that it does not know.) A system
prompt of your own does not need to list the tools, but it replaces these
rules along with everything else, so keep the ones its runs need.

### Everything the model is given when a run starts

The system prompt is one part of the first request. This is all of it, in
the order the model reads it:

| # | Part | What is in it |
|---|---|---|
| 1 | The tool definitions | Every tool this run is offered: its name, a description and its inputs. Meta adds six, a memory adds `search_chats`; the instruction's blocked tools are left out. It is the largest part: the web search definition alone is about 6,000 tokens, and web fetch adds about 500 more. |
| 2 | System block 1 | The system prompt (the built-in one, or the instruction's own), then the full text of every skill that is ON, each under a heading `## Skill: name`, then the list of OD skills under `## On-Demand Skills`, one line each with its name and description. |
| 3 | System block 2 | The memory, if Memory is on: an introduction, when the robot was last awake and what time it is now, what it remembers, the newest seven entries of its diary, and where the full transcripts are and how to look into them (`search_chats`). Then "About this run": which instruction and which model. |
| 4 | The first message | The instruction's text, as if you had typed it. With no text (Default has none) it is what you type or say first. A child run's parent can add text before and after it. |

Sent beside these, as settings and not as text: the model, the thinking
level and fast mode.

Parts 1 and 2 are what is written to the prompt cache. Part 3 differs from
run to run, so it is kept out of the cached part on purpose.

One thing can happen before this first request. With Memory on, a
conversation that ended without being remembered (the power went, the
program was closed or killed) is remembered first, so that it is part of the memory
this run is told.

### As the run goes on

The model keeps nothing between calls. Every call sends everything again:

- **Parts 1 to 3 are sent again unchanged.** They are fixed when the run
  starts. A skill, a system prompt, a memory or an instruction changed in
  the middle of a run takes effect from the next run, also when the run
  itself made the change. After the first call these parts are read from
  the cache, at a small fraction of the price of sending them fresh (see
  "What it costs").
- **The conversation grows.** After the first message come the model's
  reply, then, if it asked for tools, the results of those tools, then its
  next reply, and so on. In a conversation your next message is added the
  same way. Each call sends the whole conversation so far, and the newest
  part of it is cached too, so only what was added since the last call is
  paid for in full.
- **The model's replies are kept whole**, its thinking, its web search
  results and the pages it fetched included. A reply that was cut off, refused or interrupted is kept
  as its text.
- **A conversation too long for the model** has its oldest rounds dropped,
  and the run goes on.
- **After `upgrade_model`** the later calls go to the stronger model. The
  system prompt still names the model the run started on, which is why
  "About this run" tells the robot to go by what the tool said.

`--debug` on the chat program, or the Debug box in the windowed interface,
prints every request as it is sent.

### A system prompt of its own

Everything above describes the built-in prompt. An instruction can be given
a system prompt of its own instead: a text with a name, which **replaces the
whole built-in prompt** for that instruction's runs, as in MyAgent. The
skills and block 2 (the memory, "About this run") are still added after it.

- **Choosing one.** In the Instruction Editor, the **Prompt** list (Alt+P):
  *Default* is the built-in prompt, and every named prompt follows. Several
  instructions can choose the same one. It takes effect at the next run.
- **Writing one.** **Prompts** (F7) on the main window, or the last row of that list
  ("write prompts..."), opens the **System Prompts** window. *New* starts a
  prompt from the built-in text, so it keeps the built-in rules unless you
  take them out. *Edit* changes one, *Copy* makes a second from the one
  shown, *Delete* removes one. *Default* is shown to be read and copied; it
  cannot be changed or deleted.
- **Mind the kind of run.** The built-in prompt has two forms. A single task
  run is told that a question to you must go through the `user_prompt` tool;
  a conversation is told that it can simply reply. A named prompt is sent
  as it is to either. The window shows and copies the form that fits the
  instruction in use.
- **A prompt that is gone.** If an instruction names a prompt whose file is
  missing or empty, the run says so and uses the built-in prompt. Nothing
  stops.
- **By tool.** With Meta on, the robot can do all of this itself with
  `manage_system_prompts` (list, read, create, update, copy, delete), and
  give an instruction an existing prompt with `manage_instructions`
  (`system_prompt`; `default` takes it away). It cannot change the built-in
  prompt, and a change never reaches the run that made it. To keep an
  instruction's runs from touching prompts, block that tool for it.
- **Earlier texts.** Before a prompt is replaced or deleted, by you or by
  the robot, the text it had is copied to `agent_prompts/versions/` (the
  last 20 of each prompt). To get one back, copy that file over the
  prompt's.
- **The files.** `~/robot-data/agent_prompts/<Name>.md`, plain text. A name
  is up to 40 letters, digits, spaces, `-` and `_`.

```bash
cd ~/robot
.venv/bin/python -m robot.system_prompts list         # the prompts, and who uses each
.venv/bin/python -m robot.system_prompts show Name    # one prompt's text
.venv/bin/python -m robot.system_prompts show         # the built-in one
```

## Models and thinking levels

Every instruction names its model and a thinking level. The program runs
Anthropic's models only.

| Model | Id | Price per million tokens: input / output |
|---|---|---|
| Opus 5.5 (the default) | `claude-opus-5-5` | $4 / $20 |
| Opus 5.6 | `claude-opus-5-6` | $4 / $20 |
| Fable 5.2 | `claude-fable-5-2` | $8 / $40 |
| Sonnet 5.6 | `claude-sonnet-5-6` | $2 / $10 |
| Sonnet 5.5 | `claude-sonnet-5-5` | $2 / $10 |
| Haiku 5.5 | `claude-haiku-5-5` | $0.10 / $0.50 |

Opus 5.6 and Sonnet 5.6 came out on 2026-12-21 and are in the program since
the day after. Each has answered from it on the Pi, on 2026-12-23.

The Instruction Editor's model list also offers the earlier ones the program
knows (Opus 5 and 4.8, Fable 5.1 and 5, Sonnet 5 and 4.6, Haiku 4.5), and any
other id can be typed into an instruction by hand. A model the program has no
price for is warned about when its run starts, and that run is not written to
the cost log.

- **Thinking level**: `off`, `adaptive`, `low`, `medium`, `high`, `xhigh` or
  `max`. Not every model has every level, and one it lacks is replaced by
  the nearest it has. Opus from 5.5, Sonnet from 5.6 and Fable always think:
  they have no `off`, and an instruction saved with `off` runs them at
  `adaptive` and says so when it starts.
- **Fast mode** (`fast_mode`, the Fast box) asks for faster output where the
  model offers it (Opus 5 and 5.5, Fable from 5.2), at twice the price. Opus
  5.6 does not offer it here, and Opus 4.8 no longer does.
- **Upgrade model.** With Meta on, a run can move itself to a stronger model
  once, with its `upgrade_model` tool, when you ask for it ("use the stronger
  model for this"). Where it goes is the instruction's upgrade model
  (`upgrade_target`), and Fable 5.2 at its highest level where none is set.
  Nothing saved changes, and the cost log says from which call on.
- `--model ID` and `--mode LEVEL` on the command line change one run of the
  chat program, and nothing that is saved. `--model claude-haiku-5-5` makes a
  whole chat cost well under a cent.
- There is no temperature setting anywhere: the current models do not take
  one.

## Tools

| Tool | When | What it does |
|---|---|---|
| `run_shell_command` | always | Runs any bash command on the Pi as its user, with sudo. |
| `get_current_datetime` | always | Reads the Pi's clock. |
| `view_image` | always | Shows the model an image file on the Pi (a photo it took, for instance), so that it can say what is in it. |
| `edit_image` | if Pillow is installed (it is on the Pi) | Edits an image file on the Pi in one call: rotate, flip, crop, resize, grey, brightness / contrast / saturation / sharpness, blur, auto contrast, and text (a caption, label or watermark). Keeps the original and answers in words: the new file, its size, what each step did. |
| `microphone_listen` | if the Pi has a microphone's recorder and an xAI key | Listens through the Pi's microphone for some seconds and gives the model what was said, as text. |
| `speak` | if the Pi has a sound player and an xAI key | Says a text out loud through the Pi's speakers, and keeps the speech as a WAV file. |
| `voice_settings` | with `speak` | Lists the voices there are, and saves the voice and the speed that `speak` uses, and the speaker's volume. |
| `move_head` | if the Pi has a head whose servos have been tuned (see "Turning the head") | Turns the head the camera sits on, left and right and up and down, to an angle or by one. |
| `head_position` | with `move_head` | Says where the head points and how far it can turn each way. |
| `user_prompt` | always | Asks you a question and waits for the answer. |
| `conversation_cost` | always | Says what this conversation has cost so far: the model's calls, and an estimate for hearing and speaking. |
| `get_skill` | if a skill is on demand | Fetches an on-demand skill's text. |
| `search_chats` | if the instruction has a memory | Finds passages of the earlier conversations of that instruction, by the words of a question and by its meaning, and gives each with the name and the date of its conversation (see "Finding an earlier conversation"). |
| `web_search` | always | Searches the web on Anthropic's servers, up to 5 searches per request. |
| `web_fetch` | always | Reads the whole text of a web page or a PDF on Anthropic's servers. Only an address that has already come up in the conversation: one you gave, one a search found, or one in a tool's result (not one in the memory or in a skill that is ON: those travel in the system prompt). It runs no JavaScript and cannot reach addresses on your own network. |
| `manage_instructions` | Meta on | Lists, reads, creates, updates and deletes instructions. |
| `manage_skills` | Meta on | The same for skills and their bundled files. |
| `manage_memories` | Meta on | Lists and reads the memories, adds a thing to one at once, corrects one, copies one. It cannot delete one (see "Memory"). |
| `manage_system_prompts` | Meta on | Lists, reads, writes, copies and deletes the named system prompts (see "A system prompt of its own"). It cannot change the built-in one. |
| `run_instruction` | Meta on | Runs another instruction as a child run. |
| `upgrade_model` | Meta on | Moves the rest of the run to a stronger model. |

Meta is the only group of tools. It is one switch on an instruction, and it
turns the last six on together: the tools with which the robot works on its
own setup. Their descriptions added about 3,500 tokens to every request when
they were five. The
first fifteen are not grouped: each is offered on its own, whenever it can work.
The start banner of every run lists the tools that run has.

`TOOLS_REFERENCE.txt`, beside this file, describes each of the twenty-one in
full: every input, what comes back, when the tool is offered, what it costs
and its limits.

### How a tool works

A tool has two halves. One is its **definition**, which is sent to the model
with every request and is the only way the model knows the tool exists:

- a **name**, such as `run_shell_command`;
- a **description** in plain language: what the tool does, when to use it
  and when not to. The model decides from this whether the tool fits the
  moment;
- its **inputs**: what each is called, what kind of value it is, which are
  required.

The other half is a **Python function inside the robot program**, which does
the work. A call goes like this:

1. The model runs nothing itself. When it wants a tool, its reply holds a
   request: the tool's name, and the inputs filled in as the definition says.
2. The program looks the name up among the tools this run has and calls that
   tool's function with those inputs.
3. What the function returns, always text (for `view_image`, the image),
   goes back to the model as the next message, and the model carries on
   from there. An error is text too, beginning "Error:"; the model reads it
   and reacts.

What the functions do differs. Some do everything themselves
(`manage_instructions` reads and writes the instruction file, `search_chats`
looks into an index of the saved chats). Some start
another program on the Pi (`run_shell_command` starts bash,
`microphone_listen` the recorder, `speak` the player). Some send something
to another service (hearing and speaking go to xAI). `run_instruction`
starts a second copy of the robot program.

`web_search` and `web_fetch` are the exceptions: they have no function here.
A search or a fetch is run on Anthropic's servers while the model is
answering, and the results come back inside the same reply. The page a fetch
reads goes to the model as text, so it can steer the model as anything else
it reads can; nothing in it is run on the Pi.

A tool that is not in the list does not exist for the model. Blocking a tool
for an instruction takes its definition out of the request; a call to it
would be refused as well.

The model can ask for several tools in one turn. Several `run_instruction`
calls then run side by side (that is how a run starts children that work at
the same time), and so do `get_skill` calls. The rest, the shell among them,
run one after the other.

There is no tool for the CPU temperature any more (there was one until
2026-11-20). Asked how hot it is, the robot reads the Pi's sensor with the
shell tool, told how by its `cpu-temp` skill.

### Seeing

`view_image` is how the robot sees. It takes a photo with the shell tool (a
webcam on the Pi's USB port, and a skill that says how), then looks at the
file with `view_image` and describes it. The tool takes JPEG, PNG, GIF and
WebP files of up to 3.5 MB. A picture costs by its size in pixels, not in
bytes: a 1920 x 1080 photo is a few thousand tokens, about a cent on the
default model, and it stays in the conversation for the rest of the run. The
saved chat keeps a note in place of each picture, and `--debug` shows only
how long its data was.

To look at one of the robot's photos yourself, on a PC, in the checkout:

```powershell
.venv\Scripts\python.exe scripts\pi_photo.py
```

It copies the Pi's newest photo to `RobotPhotos` in your home folder and
opens it in the PC's viewer. Put a photo's file name after it for another
one. The file it opens is `NAME_viewable.jpg`: the webcam's photos leave out
a part that Windows insists on, and opened as they come the viewer shows
nothing. The photo as it came is kept beside it, and nothing on the Pi is
changed. Photos are personal: the script keeps them out of this repository
and out of folders that are synced elsewhere.

The robot's photos are in `robot-photos` in the Pi's home folder. The webcam
is a Logitech Brio 100 on one of the Pi's USB ports; it gives photos of up to
1920 x 1080.

### Recording and playing sound

The webcam has a microphone as well, and with a skill that says how, the
robot records sound with the shell tool: WAV files in `robot-sound` in the
Pi's home folder. No tool takes a sound file in, so of a recording it has
made it can say where the file is, and nothing about what is on it. To hear
one yourself, on a PC, in the checkout:

```powershell
.venv\Scripts\python.exe scripts\pi_sound.py
```

It copies the Pi's newest recording to `RobotSound` in your home folder,
says how long and how loud it is, and plays it to its end through the PC's
speakers. Put a recording's file name after it for another one, or
`--no-play` to have it only described. Nothing on the Pi is changed.

With a speaker (since 2026-12-15 one on an I2S amplifier on the GPIO pins,
see "Hardware"; before that speakers on the headphone socket) and a skill
that says how, the robot also plays sound with the shell tool: one of its
recordings, or any other WAV file. It cannot hear what it plays, and it
cannot tell whether the speaker is connected: when it says that it played a
file, the sound was sent to it. Everything is played through ALSA's
`default` device, a `dmix` set up in the Pi's `/etc/asound.conf`, into
which the `robot-amp-silence` service plays silence all the time: the
amplifier's clock never stops, so a sound starts without a click, and
sounds played together mix. Its volume is ALSA's `softvol` in the same
file, the control `Speaker` (`amixer -c MAX98357A sget Speaker`), kept
across restarts (`docs/claude/sound.md`).

### Hearing

`microphone_listen` is how the robot hears, and what it hears is speech
only. Claude takes no sound, so the tool records through the webcam's
microphone (5 seconds unless the model asks for another length, 120 at most)
and sends the recording to xAI's speech-to-text service
(`grok-voice-transcribe-2.0`); the words come back as the tool's result. It
gets no voices, no tone and no other sounds. The robot cannot be spoken to
out of the blue: it listens when the model calls the tool, so ask for it
("listen to me for ten seconds") or give an instruction that says when. The
service costs $0.10 for an hour of sound, so a call is a fraction of a cent;
that is billed by xAI and is not in the robot's cost log. A recording made
this way is kept nowhere on the Pi. It needs `XAI_API_KEY=...` in
`~/robot/.env`: without the key the tool is not offered.

### Speaking

`speak` is how the robot talks. It sends a text of up to 2,000 characters
to xAI's text-to-speech service, saves what comes back as
`speech_<date>_<time>.wav` in `robot-sound` in the Pi's home folder, and
plays it through the speaker (the first sound output `aplay -l` lists,
unless `ROBOT_SPEAKER_DEVICE` in the `.env` names one: on the Pi it is
`default`, the shared device that also takes the volume); the tool returns when
the file has been played to its end. Asked for the file alone (`play` false),
it makes it and does not play it. The service costs $15 for
a million characters, about a tenth of a cent for a sentence; like hearing,
that is billed by xAI and is not in the robot's cost log. The robot cannot
hear itself and cannot tell whether the speakers are on. Together with
`microphone_listen` it can be talked with: tell it, typed, to listen, and to
answer aloud. In a hands-free conversation neither tool is needed for that:
the program listens and says the replies itself (see "Hands-free").

Ask the robot for the speaker's volume too: "set the volume to 45", or "a
bit quieter" (`voice_settings` again).
It goes from 0 to 50, the loudest, in steps of 1 dB (ten steps down sound
about half as loud), holds from the next sound on, and is kept across
restarts of the Pi. It is the volume of everything the speaker plays.

The voice and its speed are yours to choose: ask the robot which voices
it has, to switch to one, or to speak faster or slower. `voice_settings`
lists the service's voices (28 of them, each a name and whether it is male
or female) and saves a voice, a speed from 0.7 to 1.5, or both, in
`voice_settings.json` in the data folder. A saved choice holds from the next
sentence on, in every chat and interface on the Pi, until it is changed.
Nothing describes how a voice sounds, so ask to hear a sentence in the ones
you are curious about: `speak` takes a voice and a speed for one call, which
changes nothing that is saved. With nothing saved the voice is `eve` at
speed 1.

### Turning the head

Working since 2026-12-25, and since 2026-12-26 with the mount fixed to
the robot's base and both servos tuned for it. The driver board is
soldered and wired to the Pi (2026-12-24) and the webcam sits on the
pan-tilt mount. From the straight-ahead and level view that was set by
hand, the head turns 85 degrees to the right and 86 to the left, and
nods 72 degrees down and 75 up. Nothing stops it anywhere on those ways,
as far as the camera could follow (the caution below). Every run that
starts is offered the two tools described further down.

A caution about tilting all the way down. It was walked to the bottom
and back with the head facing straight ahead and 40 degrees to either
side. With pan at either end of its range the camera could follow to 26
degrees down (right end) and 35 (left end) and no further: below that it
sees only the table top under the head, and the head was not driven on
blind. Whether the webcam clears the table there is for you to look at:
`head.sh to pan 84`, then `head.sh to tilt -75 --speed 5`, takes it down
at its slowest, and Ctrl-C stops it where it is; the same after `head.sh
to pan -86`.

How it got there, because it can happen again. When the mount was first
fixed, the limp head was turned to straight ahead by hand, and the pan
servo's shaft went with it to the very end of its travel, 13 degrees
past the last place a pulse can send it. No setting mends that. With the
pan servo standing in the middle of its range, the head was taken off
the shaft, turned to straight ahead and pressed on again, and pan's 0
was then matched to that view through the camera. In its first half hour
on the shaft the head settled by about a degree, once, and has held
since; tilt's 0 was put back on level for it.

A head that is turned by hand while its servos are limp (the power off,
or after `head.sh release`) is not where the program thinks it is: a
servo cannot say where it stands, and at the next move the head goes
back to where it was last sent, at full speed. And a limp head can be
turned to where no pulse takes it, which is what happened to pan. The
safe way to set straight ahead is the other one: with the servos holding
0 and 0 (`head.sh centre`), seat the head so that the camera looks
straight ahead and level.

The webcam sits on a small pan-tilt mount with two servos: one turns it
left and right (pan), the other tilts it up and down (tilt). The servos plug
into a driver board (Adafruit's 16-channel PCA9685 board), which makes their
pulses itself. The Pi only tells the board where each servo should stand,
over two wires (I2C).

| Board | Goes to |
|---|---|
| VCC | The Pi's pin 1 (3.3 V, not 5 V) |
| GND | Pin 14 (pin 9, where the plan first had it, has the bench supply's ground lead) |
| SDA | Pin 3 (GPIO2) |
| SCL | Pin 5 (GPIO3) |
| The screw terminal, + and - | 5 V for the servos, by a pair of wires of its own from the power supply. Never from the Pi's 5V pins: a servo that starts would pull the Pi's voltage down. |

The pan servo goes in the board's channel 0 and the tilt servo in channel 1.
I2C is switched on once for each SD card, with `sudo raspi-config nonint
do_i2c 0`. That was done on 2026-12-24 for the card that was in the Pi
3 A+ then and is in the Pi 4 since that afternoon, and it needed no
restart. Where the four pins are, and what the others hold, is
drawn under "The header's pins" in "Setup on the Pi". Pin 1 sits right
beside the two 5 V pins: count twice.

**The servos' power.** They can run from the bench supply that feeds the
Pi, at 5.1 V, with four things minded:

- The driver board's screw terminal gets a pair of wires of its own from
  the supply's terminals, 22 AWG or thicker and short. Not the Pi's 5V
  pins, and not the wires that feed the Pi.
- The supply's current limit has to cover everything at its worst at once,
  about 4 A: the Pi 4 with the webcam 1.5 to 2 A, the amplifier up to
  0.8 A, two servos held against their stops about 1.5 A. What is really
  drawn is 1 to 1.5 A. A supply that reaches its limit lowers its voltage,
  and the Pi then fails.
- An electrolytic capacitor of 470 to 1,000 uF, for 10 V or more, in the
  place the driver board has for one, marked C2. The circle printed there
  is for a can 8 mm across with legs 3.5 mm apart, which a capacitor of
  470 uF for 16 V commonly is. Its longer leg, the plus, goes in the hole
  with the small "+" beside it: the one nearest the black part with the
  metal tab. The stripe on the can, the minus, is then at the other hole.
  The wrong way round it fails, and can burst.
- The first time the servos get power: the Pi on its own power adapter,
  and the bench supply for the driver board alone, limited to about 1 A. A
  mistake in the wiring then costs nothing. Never the adapter and the
  bench supply on the Pi's 5 V together.

**The order of building.** Nothing moves before step 5. The `head.sh`
commands are in the table below. Steps 1 to 4 were done on 2026-12-24,
and steps 5 to 9 on 2026-12-25 in another order: the webcam was on the
mount first, and both servos were then tuned through its own pictures
(how is in [`docs/claude/head.md`](docs/claude/head.md), "Tuned through
the camera"). The steps stand as they were planned, for a servo that is
changed or a head that is built again.

1. Solder the driver board's pins: the 6-pin header, the screw terminal,
   one block of servo pins, the capacitor. Then, before any wire goes on,
   touch three pairs with a multimeter on its beep setting; none may beep
   (a short chirp is the capacitor): V+ and VCC, V+ and GND, VCC and GND.
   V+ and VCC are neighbours on the 6-pin header, and a bridge of solder
   between them would put the servos' 5 V onto the Pi's 3.3 V pin.
2. With the Pi off, the four wires of the table above. No servo power and
   no servo yet.
3. Pi on, and I2C switched on (the command above; done on 2026-12-24).
   `head.sh check` then says that the board answers and that "what was
   written came back", as it did that evening. Until the four wires are
   in, it says that the board does not answer.
4. The servos' power, with no servo in yet: 5.1 V measured between the
   board's V+ and GND rows.
5. The pan servo in channel 0, the mount standing free with nothing on it.
   `head.sh pulse 0 1500` (it jumps to about its middle, this once), then
   small moves such as `head.sh by 0 10`, then `head.sh tune pan`.
6. The tilt servo in channel 1, the same way: `head.sh tune tilt`.
7. `head.sh sweep pan` and `head.sh sweep tilt`: the whole range, slowly.
   Look, listen, and read the supply's display.
8. From the first tuning that is saved, every run that starts is offered
   the two tools (further down).
9. The webcam on the mount. Then the limits once more (`tune`), because
   its cable now pulls.
10. One supply for everything.

The whole plan, with its reasons, what the parts' data sheets say, what is
still to be tried and what is still asked of you, is in
[`docs/claude/head.md`](docs/claude/head.md).

The servos are tried and tuned by hand with `head.sh` (by name at the Pi's
prompt; in full, `bash ~/robot/scripts/head.sh`):

| Command | What it does |
|---|---|
| `head.sh check` | Says whether the board answers and where each servo stands. It moves nothing. |
| `head.sh pulse 0 1500` | Sends channel 0 a pulse of 1,500 microseconds: about the middle of a servo. |
| `head.sh by 1 20` | Turns the servo in channel 1 by 20 degrees from where it stands (`-20` for the other way). |
| `head.sh to pan 30` | Turns pan to 30 degrees. |
| `head.sh centre` | Every servo to 0 degrees. |
| `head.sh home` | The head to its home, where it waits when nobody is in view: straight ahead and 25 degrees up, unless `ROBOT_HEAD_HOME` names another place. |
| `head.sh sweep pan` | Slowly to one limit, to the other, and back to the centre. |
| `head.sh release` | Stops holding the servos: they go limp. |
| `head.sh tune pan` | Finds a servo's centre, its two limits and its scale with you, and saves them. |
| `head.sh off` | Every output off. |

A servo is named (`pan`, `tilt`) or given as the number of its channel on
the board, 0 to 15. Moves are slow and even, 60 degrees a second unless
`--speed` says otherwise. The very first move after the board gets power is
the exception: where the servo stands is not known then, and it goes to its
place at full speed.

Until a servo has been tuned it is only sent pulses of 1,000 to 2,000
microseconds, which every such servo takes, and ten microseconds are taken
for a degree. `head.sh tune pan` then asks for lines. `+20` and `-20` nudge
the servo, `centre` marks straight ahead, `limit` marks how far it may go on
that side (stop a little before it strains), `angle 90` says that it now
stands 90 degrees from the centre (to the robot's right for pan, up for
tilt), and `save` writes it all to `head_calibration.json` in the data
folder. A servo need not be as quick on one side of its centre as on the
other: an `angle` given once on each side (`angle 40` up there, `angle -40`
down here) gives each side its own scale. From then on no tool sends that
servo past its limits, and no command but those that are there to find
them: `tune` itself, `pulse` with `--wide` (500 to 2,500 microseconds), and
the measuring program below. A servo driven against its stop is held there:
it gets hot and takes all the current it can.

A Claude Code session does not tune by eye, having none on the bench: it
measures through the webcam itself, with `scripts/head_measure.py` (on the
Pi: `cd ~/robot && .venv/bin/python scripts/head_measure.py help`). It takes
frames, compares them, and says by how many degrees the camera turned
between them; that is how the figures below were found. It does not use the
camera or move a servo while the watch is on, and what it keeps of its
frames is in the Pi's `/tmp` until `clean` removes it.

What is saved since 2026-12-26, found through the camera from the view
that was set by hand that day:

| | Pan (channel 0) | Tilt (channel 1) |
|---|---|---|
| 0 degrees | 1,498 microseconds: straight ahead | 1,708 microseconds: level |
| A longer pulse turns it | to the left | down |
| Microseconds a degree | 11.3 | 9.3 above level, 10.5 below |
| May be sent | 542 to 2,479: 84 degrees right to 86 left | 1,000 to 2,499: 76 degrees up to 75 down |
| After a move | let go | held |

- Straight ahead and level are the views set by hand that day, as near
  as the servos place them: pan within a degree, tilt within 2 degrees
  by which way it came.
- Nothing stops either servo in these ranges, as far as it was tried:
  pan over the whole of its range, tilt from 40 degrees left to 40 right
  (see the caution above for the two ends).
- Neither servo is quite even along its way. Pan is right at both ends
  of its range and up to 3 degrees short in between: it is slowest in
  the middle, where straight ahead is. Tilt is quicker above level than
  below, which is why it has a scale for each side: with them an angle
  is right to within about 1.5 degrees over its whole range, where tilt
  comes to it from 0.
- Coming back to a place from the other side, tilt lags by its play, 2.5
  to 3 degrees, and no figure mends that: asked for 30 down on its way
  back up from further down, it stands at 34. Pan's play is about 2
  degrees in slow steps, and after a move at its usual speed it lands
  nearer than that.
- The figures of 2026-12-25 were for the mount as it then sat on its
  tape, and their angles were counted about 8 per cent too large (the
  camera sees 51.6 degrees across, not the 55.4 taken that day).
- To change one limit: `head.sh tune tilt`, the pulse as a number (it goes
  there slowly), `limit`, `save`. The other marks stay as they are saved.
- Held, a servo buzzes a little, which the webcam's microphone hears.
  `hold off` in `head.sh tune` has a servo let go after each move instead,
  as pan is since 2026-12-26.

Once pan or tilt has been tuned, every run that starts is offered two tools.
With `move_head` the robot turns its head, to an angle or by one; with
`head_position` it says where the head points. Angles are in degrees from
straight ahead: to the robot's own right and upwards are positive. Ask it to
look left, to look up a little, or to look around the room and say what it
sees. An instruction that should leave the head alone blocks the two (see
"Switching tools off for one instruction").

The watch turns the head as well, by itself and without any model: with
YOLOE's looks it follows whoever is in view, and turns back to its home,
straight ahead and 25 degrees up, when nobody is, and at its first look
after a start of the Pi (see "Watching", "The
head follows"). So a head the robot has turned for you is turned back to
you, or to its home, within a minute or so, while the watch is on. The
angles themselves are counted as before: tilt 0 is still level.

### Hands-free

With hands-free on (see "Starting a chat") the robot listens whenever it
waits for a message: the first one, the next one in a conversation, or the
answer to a question it asked. It does not listen while it is working or
speaking, so it does not hear itself.

- **The replies are spoken by the program.** In a conversation (Convo on)
  that STARTS with hands-free on, the program says each reply through the
  speakers as soon as the model has written it, and the run is told so:
  the model just replies and does not use `speak` for it. That is one call
  to the model for a reply, where a model that speaks with its tool and
  then repeats the words as text needs two, and every call sends the whole
  conversation again.
  - It is decided when the run starts. Ticking the Hands-free box in the
    middle of a run makes the robot listen, but its replies are then not
    spoken by the program; clearing the box stops the speaking.
  - If the model does speak with its `speak` tool in a turn (an instruction
    or a skill that still tells it to), the program does not say that
    reply a second time. It is heard once, and costs two calls as before.
  - STOP or Ctrl-C cuts a reply's speech short and the conversation goes on.
    If the speech cannot be made, a warning says so and the reply stays on
    the screen.
  - A single task (Convo off), a run that is not hands-free, and a Pi with
    no speakers or no xAI key are as they were: nothing is spoken unless
    the model uses `speak`.
- The microphone's sound is watched a tenth of a second at a time. Sound
  that stands clearly above the room's own level starts a message; a second
  and a half of quiet ends it. Only that piece is sent to xAI's
  speech-to-text service, so silence costs nothing and a quiet room is never
  uploaded.
- A piece in which the service finds no words (a door, a cough) is dropped
  and the robot goes on listening. It never counts as an empty message,
  which would end the conversation.
- The room's level is followed all the time, so it works in a quiet room and
  in a noisy one. In a noisy one you have to speak up.
- A message can be a minute long at most. The first second after the robot
  starts listening is not heard: the microphone needs it to settle.
- **The listening light.** A green LED on GPIO24 is on while the robot
  really hears, and only then: not while the microphone settles (some 1.2
  seconds after the wait begins), not while what you said is turned into
  words, and not while it thinks, talks or uses a tool. Start speaking once
  it is lit and nothing you say is lost. It is switched with the Pi's own
  `pinctrl`; only the interface or chat that has the microphone switches
  it, and STOP, Quit or a spoken goodbye put it out. Without an LED, or on
  a PC, nothing changes. `ROBOT_LISTEN_LIGHT_PIN` names another GPIO, or
  `none`.
- **The busy light.** A red LED on GPIO25 says that the robot is at work,
  and not merely silent or not running. In a conversation (Convo on) that
  STARTS with hands-free on it is lit from the moment the run starts, goes
  out while the robot waits for you, and comes on again the moment it has
  taken what you said: the green light goes out and the red one comes on
  together. It stays on while the robot thinks, uses a tool and says its
  reply, and goes out when the reply has been said; the green one follows
  a good second later, once the microphone has settled. So green is
  "speak now" and red is "wait, I am working". With both dark for longer
  than that second, no conversation is listening.
  - "The moment the run starts" is the moment the conversation has its
    place as the one that listens, before the program has loaded what it
    needs to talk to the model (some 4 seconds on a Pi 4) and before the
    memory is read. When the watch starts a conversation for somebody,
    that is about a second after it has seen them and turned the head.
    The light then stays on through the first greeting, until that has
    been said.
  - A noise with no words in it lights the red one for the second it takes
    to find that out, and then the green one is back.
  - When the robot looks something up in its earlier conversations, or uses
    any other tool, the red one is on for as long as that takes: a few
    seconds more before the answer.
  - When a conversation ends, the red one stays on while the run is wound
    down (the goodbye, the remembering, the cost log), and it is out
    before the Pi powers off.
  - A typed conversation, a single task (Convo off) and a run whose
    Hands-free box was ticked after it started do not use it.
  - `ROBOT_BUSY_LIGHT_PIN` names another GPIO, or `none`. The LED is on
    the header's pin 22 since 2026-12-29: "Setup on the Pi" has the wiring.
- "Bye", "stop", "quit", "exit", "shut down" or "power off" said alone ends a
  conversation, as when typed. When it was said, the robot first says goodbye out loud, in words it
  chooses itself: it is asked, with one more call to the model, to say that
  it is ending the conversation now, and goodbye till you meet again. So the
  goodbye comes a few seconds after the word and is not the same every time.
  If that call fails, or the reply is not a plain sentence, it says the fixed
  "I am ending this conversation now. Goodbye, till we meet again." A typed
  end word ends the conversation without a goodbye.
- **A spoken "bye", "shut down" or "power off" also powers the Pi off.** Only
  those three ("power off" since 2026-12-29), and
  only when said, not typed. "Shut down" and "power off" count however the
  speech-to-text writes them ("Shut down.", "Shutdown!", "Power off",
  "Power-off."), but not inside a sentence ("shut down the music" and "power
  off the lights" are ordinary messages). Its goodbye is its own: the robot is asked to say
  that it is powering itself off now, and goodbye till you meet again (the
  fixed sentence behind it is "I am powering myself off now. Goodbye, till
  we meet again."). It is told that its reply must have the words
  "powering off" or "shutting down" in it, whatever it remembers having
  resolved about saying such a thing. Should its goodbye leave that out
  all the same, the program adds "I am powering myself off now." itself,
  and should it say that the Pi stays on, the fixed goodbye is said in
  its place: you always hear that the Pi is going off, and not only that
  the conversation is over. The screen and the chat's record then get the
  line "The program is about to power the Pi off: you said bye." (or "shut
  down", or "power off"), so a saved chat shows that the Pi was powered off
  after it, and
  the robot's memory, which is written from that record, does not take the
  goodbye for a slip. Then, once the run's cost is logged and its
  chat saved, the Pi runs `sudo poweroff`, without asking. The chat's
  record ends with "Powering the Pi off now: you said bye."; should the
  command fail, "warning: The Pi could not be powered off: ..." stands
  under it with the reason, on the screen and in the record. To use it again, take its
  power away and give it back; with autostart on it then comes up running
  and listening. "Stop", "quit" and "exit", spoken or typed, a typed "bye",
  "shut down" or "power off", STOP, Quit and an empty message all leave the
  Pi on. So do
  the three spoken in an interface that was started with `--no-power-off`:
  there they end the conversation and nothing more. The conversation the
  watch starts is not started that way, so they switch the Pi off there too.
- **Before that goodbye the head turns to its home, and stays there.** As
  soon as a "bye", "shut down" or "power off" that powers the Pi off has
  been heard, the
  head goes to where it waits when nobody is in view (`ROBOT_HEAD_HOME`, see
  "Turning the head"), and from then on the watch's looks leave it alone: it
  does not turn to you again while the robot says goodbye, remembers the
  conversation and powers off. The goodbye starts a second or so later for
  it. Right before the power goes the program takes the head there once
  more, in case something turned it meanwhile. So the Pi is off with the
  head at its home, which is also where the head is known to stand when the
  Pi next starts; the watch's first look after that start sends it there
  once more (see "The head follows"). "Stop", "quit" and "exit", one of the
  three typed,
  and an interface started with `--no-power-off` leave the head as it is,
  following you. Should the power-off not come after all (its command
  failed), the watch turns the head again two minutes later.
- If the microphone stops by itself while the robot listens (the webcam,
  which is also the microphone, busy taking the watch's photo; a hiccup on
  the USB), or cannot be found as the robot begins to listen, it is tried
  again after three seconds, up to five times in a row, and the screen
  says so once when it works again. Meanwhile the interface's bottom line
  says "The microphone is not working: trying again...".
- If the microphone cannot be used (another program has it, none is there,
  or there is no xAI key), a warning says so once and typing goes on
  working. Without the key that is at once; otherwise after those five
  tries, some 15 seconds.
- Every message is one transcription, about a hundredth of a cent, billed by
  xAI and not in the robot's cost log.
- There is one microphone and one speaker, so only one conversation listens
  at a time. A second one that would listen does not begin. A run that comes
  to listen later (its Hands-free box ticked while it goes, or a single task
  that asks something) is told once to type while another one listens (see
  "Watching", "Only one at a time").
- In the chat it is the option `--hands-free`, at a terminal only; in the
  interface it is the Hands-free box, which each interface remembers. A
  piped run, a headless run of the chat program and a child run never
  listen this way.

### Whose voice, and how it was spoken

Claude takes no sound: it gets the words you said and nothing of your voice.
So in a conversation (Convo on) that STARTS with hands-free on, the program
tells it two things about each spoken message, in a line of its own in front
of the words:

```
<heard speaker="Anna" match="likely" manner="fast, quieter than before"/>
```

- **How it was spoken**, where something stood out: `fast` or `slow`, `long
  pauses`, `louder than before` or `quieter than before`. An ordinary message
  gets no word. This needs nothing new and costs nothing: the speech service
  sends the time of every word back with the words, and the robot measures
  how loud each tenth of a second is anyway, to find speech at all.
  - Pace is only said of a message of eight words or more. Loudness is held
    against the same voice's earlier messages in the conversation, because
    the level at the microphone changes with where you stand.
  - No feeling is named. Whether somebody who speaks fast is excited or only
    in a hurry is for the robot to judge from the words as well.
- **Whose voice it was**, once the robot has learnt that voice: the name with
  `likely` or `possibly`, `unknown` for a voice it has not learnt (a visitor,
  the radio, or somebody it failed to recognise), or `unclear` where a word
  or two was too little to tell. A small model on the Pi does this (30 MB,
  fetched once); nothing leaves the Pi for it.
- **It is a guess, and the robot is told so.** On a short remark across a
  room a model like this is wrong about one time in ten to twenty, more
  often with a television on. The robot is told to go by what people say
  about who they are, to ask where it matters, and not to read the line out
  or remark on how somebody sounded unless asked. You see the same under the
  message on the screen and in the saved chat, for example "The ear took
  that for Anna's voice (likely)."; with Activity on, the measurements
  follow (words, seconds, syllables a second, the level, and how alike the
  voice was to each one the robot knows).
- **A voice match is no lock.** A recording of somebody passes as them. It
  is for names and for what the robot remembers of whom. The spoken "bye"
  powers the Pi off whoever says it, as before.

To have the robot learn a voice, on the Pi, with no conversation listening
(say "stop" to one first, not "bye"):

```bash
bash ~/robot/scripts/voiceprint.sh enrol Anna    # read five sentences, about a minute
bash ~/robot/scripts/voiceprint.sh list          # whose voices are kept
bash ~/robot/scripts/voiceprint.sh listen        # say something: whose voice is it taken for
bash ~/robot/scripts/voiceprint.sh forget Anna   # remove one
```

- `enrol` shows one sentence at a time. Read it aloud in your usual voice,
  from where you usually talk to the robot, once "Now:" is shown (the green
  light is on then). At the end it says how alike your readings were to one
  another: that is what your voice scores against itself in your room.
- What is kept is a list of 512 numbers for each person, in
  `~/robot-data/voiceprints/people.json`. No recording is kept, and nothing
  is kept of a voice the robot does not know. Only somebody who wants it
  should have their voice learnt.
- A voice is taken for somebody's from a likeness of 0.50, and for possibly
  theirs from 0.35. `listen` shows the figures for whatever you say, and
  `ROBOT_VOICE_LIKELY` and `ROBOT_VOICE_POSSIBLY` in `~/robot/.env` set the
  two. `ROBOT_VOICE_TAGS=no` there switches the whole line off.
- Until somebody's voice has been learnt, a message gets a line only for how
  it was spoken. A run that is typed, a single task, and a run whose
  Hands-free box was ticked after it started get none.

### Switching tools off for one instruction

Any of the twenty-one can be switched off for one instruction. In the Instruction
Editor the Tools button shows this list, in this order, with a tick beside
each tool the instruction may use. A cleared tool is blocked for that
instruction only (`blocked_tools` in the file), and a Meta tool needs both
the Meta switch and its tick. While the instruction's Meta box is not ticked,
the six Meta tools show `[-]` and "(needs Meta)" there in place of a box and
cannot be ticked or cleared: no run would get them either way. A block set on
one of them earlier is kept, and shows again once Meta is ticked.
`search_chats` shows "(needs Memory)" the same way while the instruction has
no memory.

### The shell tool has no restrictions

The shell tool is deliberately unrestricted: no confirmation, no allowlist, no
blocked commands, and the Pi has passwordless sudo, so the agent has root. It
can read `~/robot/.env`, change any file, and act on what it reads from the
web. With Meta on it can also write skills that later runs load, so text it
picked up can outlast a session: the start banner lists the skills in use. To
take root away, run `sudo rm /etc/sudoers.d/010_grobliro-nopasswd` on the Pi.
An instruction's `blocked_tools` list removes tools from its runs.

### Child runs

With Meta on, a run can start a saved instruction as a run of its own with
`run_instruction`, and either go on at once or wait for its report (see "As
a child of another run" for the variants). Ask for it in words: "run the
Health check instruction and tell me what it says".

A child run is a second copy of the program. It takes about 10 seconds to
start on the Pi 3 A+ (15 on the Pi Zero 2 W; on the Pi 4 the slowest part of
that, loading Anthropic's library, takes 4 seconds in place of 10) and about
80 MB of memory. How
many run at once is decided by the memory that is free, not by a fixed
number: a child is started only while 110 MB is free (80 for it, 30 to
spare), and memory that children still starting have yet to take counts as
taken. With the 512 MB that both of these boards have, that comes to two at
once. A computer with more memory, such as the Pi 4 with 4 GB that the robot
runs on now, runs as many as
fit, with no change to the program, up to a ceiling of 8 at once: every child
is a run that is paid for. The 8 is for the whole tree of runs. A child may
start children of its own (those may not start any), and they all count
together: the first run's children and the children those started.

A child run normally works out of sight. When the robot starts one with
`show_window` (ask it to "show the child's window"), what the child writes
appears in a tmux session of its own, named `child-NAME-PID`, beside the
interface or chat the run was started from: Ctrl-B then S lists the sessions,
and Ctrl-B then `)` goes to the next. The robot says the session's name when
the child starts. The window only shows: the child takes no typing there, and
its questions still come to the run that started it. It closes when the child
ends; if you are watching at that moment it waits for Enter (up to five
minutes) so that the last lines can be read, and then takes you back to
another session.

## Memory

A run does not know the runs before it. An instruction with **Memory** on
does: the robot wakes up knowing what it remembers of earlier conversations,
and when the conversation ends it remembers that one too. Choose a memory in
the Instruction Editor's Memory list (Alt+M) and save; it is off unless you
do. The top row of the interface then says `memory`, or `memory: NAME`.

- **Waking up.** At the start of the run the robot is told three things: its
  memory (a text of up to about 12,000 words, in its own words), its diary of
  the last 7 conversations, and when it was last awake and what time it is
  now. It is also told where the word-for-word record of every conversation
  is (`saved_chats`), and to look there with its `search_chats` tool for a
  detail it no longer remembers (see "Finding an earlier conversation").
- **Falling asleep.** When the run ends, however it ends, the program says
  `Remembering this conversation...` and makes one more call, to a model of
  its own (Sonnet 5.6): it reads the conversation and the memory as it was,
  and says what changes in the memory and a few lines for the diary. The
  program makes the changes. A line then says what came of it, with the
  call's cost:
  - `Remembered, by claude-sonnet-5-6: ...`: the memory was changed.
  - `Remembered, by claude-sonnet-5-6, nothing new for the memory: ...`:
    the conversation is in the diary, and the memory's text is as it was.
  - `Written whole, by ...`: a change could not be made as it was given,
    and a second call wrote the memory out whole.
  - `Shortened, by ...`: the memory had grown past 12,000 words, and one
    more call wrote it again at about 7,000. That takes about a minute and
    a half and 20 cents (reckoned from the 40 seconds and 10 cents it took
    at half these figures), and the text as it was is among the earlier
    states (see "The Memories window").

  The remembering takes about 5 seconds. It costs half a cent while the
  memory is small, 4 to 5 cents with a memory of 6,000 words and 7 to 8
  with one of 12,000, because the whole memory is sent each time; the cost
  is on the run's line in the cost log. After a spoken "bye", "shut down" or "power off" the Pi powers
  off only when this is done.
- **Cut off.** If the power goes or the program is closed before that (Quit,
  `watch.sh off`), nothing is lost: the next run with that memory does the
  remembering first (`Remembering an earlier conversation first...`), from
  the record on disk.
  A conversation the watch ends because nobody is there is not cut off: the
  watch tells it so, and it is remembered before it closes.
- A conversation in which you said nothing, or only goodbye, is not sent
  anywhere and costs nothing.
- A memory is not part of an instruction: the instruction only says which
  one it uses. The Memory list offers:
  - **off**: no memory.
  - **shared**: the one memory that instructions use together. Whatever
    the robot was told in one of them it knows in the others.
  - **a name**: a memory of its own. Two instructions that have the same
    name share that memory, and no other instruction sees it.
  - **new name...**: asks for a name (1 to 40 letters, digits, spaces, `-`
    or `_`) and starts an empty memory under it. Nothing has to be created
    first: its files appear when the first conversation has been remembered.
- Deleting or copying an instruction leaves its memory as it is, and its
  saved chats too. A copy uses the same memory; the earlier conversations it
  can look into are its own, and it has none yet.
- It works the same however the run was started: interface, chat, headless
  or as a child.

### Finding an earlier conversation

The memory holds what was worth keeping. The conversations themselves are all
kept too, word for word, in `saved_chats`, and an instruction with a memory
has a tool for looking into them: `search_chats`. Asked for something its
memory does not hold ("what was the name of the neighbour's dog?"), the robot
searches its earlier conversations and gets back the few passages that fit
best, each with the name and the date of its conversation.

| | The memory | The earlier conversations |
|---|---|---|
| What is in it | What the robot found worth keeping, in its own words | Everything that was said, word for word |
| How the robot has it | It is told all of it at the start of every run | It looks something up when it needs it |
| Whose it is | Every instruction's that uses this memory | The one instruction's alone |
| Can it be corrected | Yes, by you or by the robot | No, it is a record |

There is nothing to switch on. Ask as you would ask a person: the robot looks
by itself when its memory does not hold what you ask for, "look it up" makes
sure of it, and a day or a month can be part of the question ("what did we
say about the shed in December?"). It works from the first run on that starts
after the program was updated. On the screen it looks like this, here with
made-up conversations:

```
you> What is the name of my neighbour's dog?
[tool: search_chats: {"query": "name of the neighbour's dog"}]
robot> Your neighbour Tomas's dog is called Bracken. I found that in our conversation from 20 December 2026, where you said he barks at every delivery van.
```

What the robot got back is in the saved chat's `.json`, and not on the screen:

```
1 passage from earlier conversations of 'Talk', the best fit first. Each conversation is whole in .../saved_chats/NAME.txt.

1. Talk_2026-12-20_090000 (Sunday 20 December 2026, 09:00), from line 3:
   robot: Hello there, friend.
   you: Good morning. My neighbour Tomas keeps bees at the end of the lane.
   robot: Bees at the end of the lane: I hope they like the heather.
   you: They do. His dog is called Bracken and barks at every delivery van.
   robot: Bracken sounds like a dog with opinions.
```

- It finds **by word and by meaning**. By word: a passage that has the
  words of the question, whatever their endings ("firecracker" finds
  "firecrackers"). By meaning: a passage that says the same in other words
  ("the oven we fire the pottery in" finds the conversation about the
  kiln). A small model on the Pi does that (all-MiniLM-L6-v2, 23 MB).
  Nothing is sent anywhere for a search, and it costs nothing. What both ways
  find comes first. In a trial of twenty questions about one long
  conversation the words alone found it 10 times out of 10 when the question
  used its words, and 5 times out of 10 when it did not; both ways together,
  10 and 8.
- **Each instruction has a search space of its own.** A run finds the
  earlier conversations of its own instruction and of no other, also where
  two instructions share a memory. The conversation the question comes from
  is not found either. What counts is the instruction's name, with which a
  chat's file begins: an instruction saved under a new name starts with
  nothing to find. Runs without an instruction have a space too, their own
  (`Agent`).
- That is the rule of this tool, and no wall around the files. The robot's
  shell can open any file on the Pi, the chats of other instructions among
  them (see "The shell tool has no restrictions").
- What it looks through is what was said, by you and by the robot: not the
  task a run was started with, its tool calls or its costs. A passage is a
  few messages in a row, about 110 words. Five come back, or up to ten when
  the robot asks for more, and never more than two of one conversation.
- In a spoken conversation a search is one more call to the model: a few
  seconds with the red light on before the answer. The passages it found go
  to the model with the conversation, like any tool's result, and stay in it
  (see "What it costs").
- The index is `~/robot-data/recall/index.sqlite`. It is brought up to date
  by each search, and after every conversation by a small program that runs
  at the lowest priority. Nothing waits for it, and it is not started before
  a power-off. A conversation that is missing in it for that reason is taken
  in by the next search.
- On the Pi 4, on 1 January 2027: 847 conversations are 2,761 passages. A
  search takes a tenth of a second (the first one of a program about a
  second: the model is loaded then, and takes some 80 MB). Taking
  everything in for the first time took ten minutes of one core; a
  conversation's passages are taken in at about 4.5 a second.
- By meaning it needs the model's two files, fetched once into
  `~/robot-data/recall`, and numpy and onnxruntime, which the watch's YOLOE
  has brought to the Pi. Without them, or with less than 400 MB of memory
  free (a Pi 3 A+), the search is by word alone, and the robot is told so.

```bash
.venv/bin/python -m robot.recall status      # what is indexed, and whether the model is there
.venv/bin/python -m robot.recall fetch       # the model's two files, once (23 MB)
.venv/bin/python -m robot.recall index       # bring the index up to date
.venv/bin/python -m robot.recall search "the garden shed" --for JustChat   # try a search
```

The last of these is for you, at the Pi's prompt: it prints the passages it
finds, and without `--for` it looks through the chats of every instruction.

With `search_chats` blocked for an instruction (see "Switching tools off for
one instruction"), its robot is told to look through the files with the
shell instead, as it was before there was such a tool. An instruction with
Memory off has neither: its runs are not to know of the ones before them.

How it was built and measured is in
[`docs/claude/recall.md`](docs/claude/recall.md).

### Remember this, forget that

With Meta on, the robot has a tool for its memories, `manage_memories`, so
that it can act in the middle of a conversation and not only when it ends:

- **"Remember that ..."**: it adds the thing to its memory at once, as a dated
  line under "Asked to remember". It is then kept even if the run is cut
  off.
- **"Forget that ..."**, or a correction: it reads its memory and writes it
  again without that, or put right. The text as it was is kept among the
  earlier states, so you can roll it back.
- It can list the memories, read any of them (not only its own), and copy
  one under a new name.
- It **cannot delete** a memory or roll one back: that is for you, in the
  Memories window. With Hands-free on the robot hears whoever speaks, and a
  deleted memory cannot be had back.

What it changes this way it knows from its next waking: within the same
conversation it goes by what was said.

### The Memories window

**Memories** (F6) in the windowed interface lists the shared memory and every
named one. For the one selected it shows which instructions use it, how
large it is, when the robot was last awake with it, and the text and diary.
It opens on the memory of the instruction in use (on the shared one when
that instruction has no memory), and lists that memory even while nothing
has been remembered in it yet.

- **Edit** corrects what is remembered, by hand. The diary is a record and is
  not edited here.
- **Copy** makes a second memory from it under a new name, for an experiment
  that should not touch the original.
- **Roll back** lists the earlier states (the last 30 are kept, one from
  before every change), shows the one you pick, and makes it the memory
  again if you say yes. The state you leave is kept too.
- **Delete** makes the robot forget: the text, the diary and the earlier
  states. It names the instructions that will start again with nothing.
- While a run is using a memory, that memory cannot be changed here: the run
  writes it when it ends.

### The files

The memory is plain text in `~/robot-data/memory`, and yours to read and
correct there as well: `memory.md` is what the robot remembers, `diary.md` its
diary, and `versions/` holds the earlier states of `memory.md`. That folder
is the shared memory; a named one has the same files in a folder of its
name inside it (`~/robot-data/memory/NAME/`).

In `diary.md` every conversation is one entry under a line `## start to
end` that the program writes. Those lines are what divides the diary into
entries: leave them as they are when you correct an entry by hand.

```bash
.venv/bin/python -m robot.memory list            # the memories, and who uses each
.venv/bin/python -m robot.memory show            # what a run would be told now
.venv/bin/python -m robot.memory show --name NAME   # the same for a named one
.venv/bin/python -m robot.memory try CHAT.txt    # what that saved chat would leave
                                                 # (one paid call, changes nothing)
.venv/bin/python -m robot.memory try CHAT.txt --model claude-haiku-5-5
```

The model that does the remembering is Sonnet 5.6 (Sonnet 5.5 until
2026-12-27: the same price a token). Another one is set with
`ROBOT_MEMORY_MODEL=...` in `.env`, or with `{"model": "..."}` in
`~/robot-data/memory/settings.json` (one setting for every memory); `try` is
for comparing them on a chat you know.

With Hands-free on, whoever speaks is heard, and what was heard is
remembered: the robot is told to leave out what makes no sense, but a
visitor's words or a radio's can end up in its memory.

## What you see

```
you> How hot are you, and how long have you been up? Check both.
  call 1: $0.0014 this call  |  $0.0014 total  (in:4  out:188  cache_write:10,665)
[tool: run_shell_command: {"command": "cat /sys/class/thermal/thermal_zone0/temp; uptime -p; uptime -s"}]
robot> I'm running at about 49.4°C, which is comfortably cool for this Pi. I've been up for 2 hours and 25 minutes, since 08:56:35 on 2026-11-20.
  call 2: $0.0002 this call  |  $0.0016 total  (in:2  out:117  cache_write:237  cache_read:10,665)
```

(That chat ran on `claude-haiku-5-5`, when the tool list was shorter than it
is now.)

- The start banner names the instruction, the model and its thinking level,
  the tools this run has, the skills in use and whether Memory is on.
- `you>` is you, and `robot>` the model's reply as it arrives.
- `[tool: ...]` is a tool the model called, with what it asked for.
- Each `call` line is one request to the model: what it cost, the total so
  far, and the tokens (`in`, `out`, and what was written to and read from
  the prompt cache).
- At the end the run's total goes into the cost log, and the line that was
  written is shown.

Options for what is shown: `--no-activity` (hide tool and cost lines),
`--thinking`, `--tool-calls`, `--debug`. Others: `--model ID` and `--mode LEVEL`
for one run, `--dry-run` to print the request without sending it, and
`--help` for the rest. In the interface the bottom-row boxes do the same.

## What it costs

Two companies bill for what the robot does: Anthropic for the model, and xAI
for hearing and speaking. The robot's cost log holds Anthropic's part only.

**The model.** The first call of a run costs the most, because the system
prompt and the tool list are written to the prompt cache: about 14,000
tokens with Meta on and the Pi's skills as they are (about 10,000 with Meta
off), measured on 2026-11-28. Since then web fetch has added about 500, the
head's two tools about 570 and, for an instruction with a memory,
`search_chats` about 400. Later calls read them back at a fraction of the price, as long as the
next call comes within five minutes.

| | Haiku 5.5 | Opus 5.5 (the default) |
|---|---|---|
| The first call of a run, Meta on | about 0.2 cents | about 7 cents |
| A later call in a short conversation | about 0.02 cents | under 1 cent |
| A web search, on top of its tokens | 1 cent | 1 cent |
| A web page fetched: no fee, only its tokens (a typical page is about 2,500) | about 0.03 cents | about 1 cent |
| A 1920 x 1080 photo looked at | well under 0.1 cents | about a cent |

A long run costs more with every call, because the whole conversation is
sent again each time (read from the cache, where it can be).

**Remembering.** A run with Memory on makes one more call when it ends, to
Sonnet 5.6: half a cent with a small memory, 4 to 5 cents with one of
6,000 words and 7 to 8 with one of 12,000, and about 20 cents more on the
rare run after which the memory is shortened. It is on the run's line in
the cost log.

**Being told its memory.** What the robot remembers is sent with every call.
On Sonnet 5.6, which `JustChat` runs on, a full memory of 12,000 words (some
27,000 tokens) is about 7 cents at a conversation's first call and a quarter
of a cent at each later one; a memory of 6,000 words is half of that.

**Looking something up.** A search with `search_chats` costs nothing: it is
made on the Pi. It takes one more call to the model, and what it finds stays
in the conversation: five passages are some 1,300 tokens, about a third of a
cent on Sonnet (reckoned from their length).

**Child runs.** Every child is a run of its own with a first call of its
own, and a line of its own in the cost log.

**The watch.** With YOLOE (`ROBOT_WATCH_DETECTOR=yoloe`, as on the Pi since
2026-12-10) a look every twenty seconds, which costs nothing and leaves no line
in the cost log. With the API's looks, a look every minute: about 0.01 cents
each on Haiku, about 15 cents a day, with a line in the cost log for every
look. Each conversation it starts is a run of its instruction and costs what
such a run costs: the conversations are most of what the watch costs (see
"Watching: a look through the camera every twenty seconds").

**Hearing and speaking** (xAI, not in the cost log):

| What | Price | In practice |
|---|---|---|
| Speech to text (`microphone_listen`, hands-free) | $0.10 for an hour of sound | About a hundredth of a cent for a spoken message. Silence is never sent. |
| Text to speech (`speak`, and the replies of a hands-free conversation) | $15 for a million characters | About a tenth of a cent for a sentence. |

**Asking the robot.** "What has this conversation cost so far?" has it call
its `conversation_cost` tool and tell you: the model's part (the calls so
far, with their tokens), an estimate of the speech part (seconds heard and
characters spoken, at xAI's prices), and the two together. It is the cost of
the conversation you are in, up to the call in which it asked; its reply to
you comes after that and is not in the figure, and neither is the
remembering at the end. For earlier conversations there is the cost log.

**The cost log** is `~/robot-data/APICostLog_<host>.txt`, one line per run:
when it ended, the model, the cost in dollars, the thinking level, how long
it took, the instruction's name, the number of calls, the tokens, and the
name of its saved chat. A run that upgraded its model has that noted, and a
run that was killed is logged at the next start as unfinished. A run on a
model the program has no price for is not logged at all.

## Where things are kept

On the Pi, outside this repository, in `~/robot-data`:

| Path | Contents |
|---|---|
| `agent_instructions.json` | The instruction library. |
| `skills/<name>/SKILL.md` | The skills. |
| `saved_chats/` | Every run's transcript (`.txt`, written as the run goes) and messages (`.json`). The name is the instruction's (or `Agent`) and the second the run started, as `Night watch_2026-11-28_092150`; a second run of the same instruction started in that same second has its process number added. Chats are a record: none is loaded back into a run. An instruction with a memory can look passages of its own up (see "Finding an earlier conversation"). |
| `APICostLog_<host>.txt` | One line per run: time, model, cost, tokens (see "What it costs"). On this Pi `APICostLog_robot.txt`. |
| `tui_state.json` | What the windowed interface remembers: the instruction in use and the boxes of the bottom row (Hands-free among them). An interface started with `--session 2` has `tui_state_2.json`. |
| `memory/` | What the robot remembers from one run to the next: `memory.md`, `diary.md`, earlier versions, and a folder per named memory (see "Memory"). `memory/settings.json`, if there, names the model that does the remembering. |
| `recall/` | What `search_chats` looks through (see "Finding an earlier conversation"): `index.sqlite`, the passages of the saved chats with their words and their numbers, and the two files of the small model that finds by meaning, `model.onnx` and `vocab.txt`, fetched once. Everything in the index is made from `saved_chats`: deleted, it is made again by `python -m robot.recall index`. An index that a power cut damaged is put aside as `index.sqlite.damaged` and made anew by itself. `indexing.lock` has only one program at a time take new conversations in. |
| `agent_prompts/` | The named system prompts, one `<Name>.md` each, and in `versions/` the texts they had before (see "A system prompt of its own"). There once the first prompt is written. |
| `voice_settings.json` | The voice and the speed `speak` uses, once one has been chosen. |
| `voiceprints/` | The voices the robot knows (see "Whose voice, and how it was spoken"): `people.json`, a list of numbers for each person whose voice it has learnt, never a recording, and `model.onnx`, the small model that tells voices apart, fetched once. |
| `head_calibration.json`, `head_position.json` | What `head.sh tune` found for each servo of the head (its centre, its limits, its scale), and the pulse each servo was last sent. There once a servo has been tuned or moved (see "Turning the head"). |
| `autostart_on` | An empty file: the switch of `autostart.sh`. There while the Pi is to start the interface by itself. |
| `watch_on`, `watch_state.json` | The switch of `watch.sh`, there while the watch is on, and what the watch saw last. What it saw before the Pi was last started does not count. |
| `watch_speech/` | The watch's sentences as sound files, one per sentence it has said in the voice and speed in use. |
| `yoloe/person.onnx` | The model the watch looks with when it uses YOLOE, made on a PC by `scripts/yoloe_export.py`. |
| `runs/` | One small file per run in progress, removed when the run ends. An empty folder means nothing is running. A file left by a killed run is how its cost gets logged later. A `.tmp` file beside one is a save that was cut off; the next start removes it once its run has gone. The file also says when you have ended the run's conversation and it is only saying goodbye and being remembered: the watch reads that. |
| `locks/` | Two small files, for the one `JustChat` and the one conversation that listens (see "Watching", "Only one at a time"). Each names the program that had it last, and they stay there: what counts is the lock the system keeps on them, which ends with the program. |
| `tmp/` | Files that pass between a run and its child runs, removed afterwards. Here and not in `/tmp`, which on the Pi is held in memory. |
| `tui_errors.log` | Anything a library printed while the windows were up (normally empty). |

Elsewhere on the Pi:

| Path | Contents |
|---|---|
| `~/robot` | The checkout of this repository, with `.venv` and `.env` (the keys; never committed). |
| `~/robot-photos` | The photos the robot takes. |
| `~/robot-sound` | The sound it records, and every sentence it has spoken (`speech_<date>_<time>.wav`). |
| `/var/log/robot-wifi.log` | What the `robot-wifi` service did, and when. |
| `/var/log/robot-autostart.log` | What the start with the Pi did. |
| `/tmp/robot-watch/` | The watch's newest photo, the line of its last look (`last.txt`), since when nobody has been seen (`nobody_since.txt`), when somebody was last seen (`person_seen.txt`), that a look has set the head since the Pi started (`head_placed.txt`), since when its conversation has only been finishing (`finishing_since.txt`), that it has told one that nobody is there (`chat_asked.txt`), whether it still owes its sentence for one it ended (`chat_ended.txt`), the photos of the newest 30 looks that saw nobody while a conversation ran (`missed/`), and with the API's looks the run's extra text and result. In memory: gone when the Pi is switched off. |
| `~/.bashrc` (its last line) | Puts `~/robot/scripts` on the search path (see "Setup on the Pi"). |

The files in `~/robot-data` use MyAgent's formats, so instructions and
skills can be copied between the two programs. Nothing there is backed up by
itself: see "Backing up the Pi". The Pi keeps no system log across restarts
(its journal is in memory), so the two files in `/var/log` are what there is
to read after one. The watch's looks are in that journal only (`journalctl
-u robot-watch`); what stays of the API's looks is their lines in the cost
log, and of YOLOE's nothing.

## Settings in the environment

Nothing here needs setting for ordinary use. The keys go in `~/robot/.env`,
one `NAME=value` to a line; the others are for a single command, as in
`ROBOT_DATA_DIR=/tmp/try bash ~/robot/scripts/chat.sh`.

| Name | What it does |
|---|---|
| `ANTHROPIC_API_KEY` | The key for the model. Without it no run starts. |
| `XAI_API_KEY` | The key for hearing and speaking. Without it `microphone_listen`, `speak`, `voice_settings` and hands-free are not there. |
| `ROBOT_DATA_DIR` | Another data folder in place of `~/robot-data`: its own instructions, skills, memory, chats and cost log. Its own index of the chats as well, by word until the small model has been fetched there too (`python -m robot.recall fetch`). |
| `ROBOT_MEMORY_MODEL` | The model that does the remembering, in place of Sonnet 5.6. |
| `ROBOT_VOICE` | The voice `speak` uses while none has been saved. |
| `ROBOT_MIC_DEVICE`, `ROBOT_SPEAKER_DEVICE` | A sound device by its ALSA name, in place of the first one found. |
| `ROBOT_SOCKET`, `ROBOT_SESSION` | Another tmux and session for `chat.sh` and `ui.sh`, so that a trial never joins a chat or interface in use. `ROBOT_TMUX_DETACHED=1` starts it without putting it on the screen. |
| `ROBOT_CHILD_SOCKET` | The tmux a child run's window goes to, in place of the one the run is in. |
| `ROBOT_LISTEN_LIGHT_PIN` | The GPIO number of the listening light, in place of 24; `none` for no light. |
| `ROBOT_BUSY_LIGHT_PIN` | The GPIO number of the busy light, in place of 25; `none` for no light. |
| `ROBOT_VOICE_TAGS` | `no`: no conversation is told whose voice a message was or how it was spoken. In `.env`. |
| `ROBOT_VOICE_LIKELY`, `ROBOT_VOICE_POSSIBLY` | How alike a voice must be to one the robot has learnt to be taken for that person's, in place of 0.50, and for possibly theirs, in place of 0.35 (1 is the same voice). In `.env`. |
| `ROBOT_VOICEPRINTS` | `none`: no voice is told apart, and the model for it is never loaded. How a message was spoken is still told. |
| `ROBOT_HEAD_BUS`, `ROBOT_HEAD_ADDRESS` | The I2C bus the head's servo board is on, in place of 1 (`none` for no head), and the board's address, in place of 0x40. In `.env`. |
| `ROBOT_HEAD_HOME` | The head's home: where the watch takes it back to once nobody is in view, and where `head.sh home` sends it. Pan and tilt in degrees, as `0,15`; without the line it is `0,25`, straight ahead and 25 degrees up. An angle past a servo's limit is held to the limit. In `.env`, which every look reads. |
| `ROBOT_HEAD_REST_FILE` | The file that says the head was taken home before a power-off and is to be left there, in place of `robot-head-at-rest` in `/tmp`; `none` for no such file. It counts for two minutes, and is gone with the power. |
| `ROBOT_POWEROFF_COMMAND` | What is run in place of `sudo poweroff` after a spoken "bye", "shut down" or "power off": set it to something harmless to try that out without the Pi going off. |
| `ROBOT_WATCH_SIZE` | The size of the watch's photo, as `1280x720`, in place of 640 x 360. In `.env`, which every look reads. A larger one helps the API's looks only: YOLOE scales every photo to 640 x 360. |
| `ROBOT_WATCH_TURNS` | `yes`: the watch asks a listening robot to close the microphone for each photo; `no`: it never does. Not set: it does on a board whose USB cannot do both at once (a Pi 3 or a Zero without `dwc_otg.fiq_fsm_mask=0x3` on its boot line). In `.env`. |
| `ROBOT_CAMERA_TURN_FILE` | The file through which the watch asks for the camera, in place of `robot-camera-wanted` in the temp folder; `none` for no turns. |
| `ROBOT_WATCH_CHAT` | The instruction of the conversation the watch starts, in place of `JustChat`; set but empty, it starts none. In `.env`. |
| `ROBOT_WATCH_OWN_UNIT` | `no` (or `off`, `0`, `false`): the conversation the watch starts runs among the look's own programs, as it did until 2026-12-29. Without it, in a unit of its own (`robot-chat-watch-HHMMSS.scope` in your own systemd), where that can be had. In `.env`. |
| `ROBOT_WATCH_DETECTOR` | What the watch's looks use: `yoloe`, YOLOE on the Pi itself, or `api`, the instruction `Watch` (the default). In `.env`. It also sets how often the watch looks (every twenty seconds with YOLOE, once a minute with the API) and how soon it ends a conversation nobody is left in (after a minute, or three). |
| `ROBOT_WATCH_YOLOE_CONFIDENCE` | The score from which YOLOE's look counts a person, in place of 0.2. In `.env`. |
| `ROBOT_WATCH_FOLLOW` | `no` (or `off`, `0`, `false`): YOLOE's looks leave the head alone. Without it, the head turns to whoever a look sees and back to its home (`ROBOT_HEAD_HOME`) once nobody has been seen for a minute, and the first look after a start of the Pi that sees nobody takes it there at once. In `.env`. |
| `ROBOT_WATCH_AIM` | `middle`: the head turns to the middle of the person a look sees. Without it, to their face, as judged from the box around them. In `.env`. |
| `ROBOT_WATCH_QUICK` | How many looks each twenty seconds have while somebody is in view and the head follows: `3` (the default, one about every seven seconds), `2` or `1` (every twenty seconds, as when nobody is there). In `.env`. |
| `ROBOT_WATCH_YOLOE_MODEL` | Another model file for YOLOE, in place of `~/robot-data/yoloe/person.onnx`. |
| `ROBOT_WATCH_DIR` | Where the watch keeps its photo, in place of `/tmp/robot-watch`. |
| `ROBOT_AUTOSTART_WAIT` | How many seconds the start with the Pi waits for the network and the clock, in place of 180. |

You may come across a few more names in the code. Some are for trials of the
scripts that read them: `ROBOT_WIFI_...` (`wifi-reconnect.sh`),
`ROBOT_AUTOSTART_ARGS`, `_CONSOLE` and `_LOG` (`autostart.sh`),
`ROBOT_SYSTEMD_DIR` (`deploy.sh`) and `ROBOT_HEAD_MEASURE_DIR`
(`head_measure.py`). The others the program sets itself, for the programs it
starts: `ROBOT_MODULE`, `ROBOT_PROGRAM_ARGS`, `ROBOT_ESCAPE_TIME`,
`ROBOT_SPAWN_DEPTH` and `ROBOT_SPAWN_FAMILY`. None of them is yours to set.

The search of earlier conversations has no setting of its own: whether an
instruction has it is decided by its Memory list and its Tools list.

## Backing up the Pi

There are two kinds of backup, and both are kept on a PC. Either PC can make
them; so far they are on the laptop.

**The data that changes every day.** Instructions, skills, the robot's
memory, chats and the cost log are in `~/robot-data`: 134 MB on 2027-01-01,
61 of them the saved chats. Two of its folders hold nothing that cannot be
made again, and are 71 MB of it: `recall` (the index of the chats and its
small model) and `yoloe` (the model the watch looks with). Its
photos and sound are beside it, in `~/robot-photos` and `~/robot-sound` (19
and 710 MB that day; `scp -r pi:robot-photos .` in the same way; keep them
out of folders that are synced elsewhere). From PowerShell, in the folder
that is to hold the copy:

```powershell
scp -r pi:robot-data .
```

**The whole SD card.** One file, an exact copy of the card. Written back to a
card, it gives the Pi as it was that day: the system, the program and its
key. (The code alone is on GitHub.)

1. Shut the Pi down with `sudo poweroff`, wait until the green light stays
   off, and take the card out.
2. Put the card in the PC. If Windows offers to format a disk, cancel.
3. In Win32 Disk Imager, name a new image file, choose the card's drive
   letter (the drive called `bootfs`) and press **Read**. Write would
   overwrite the card with the file.

To restore, write the file to a card with Raspberry Pi Imager, with "Use
custom" as the operating system. If it asks about customisation settings,
answer No: with them the Pi sets itself up as a new machine at its first
start and may reset its name, password and keys.

- Keep the file private, and out of folders that are synced elsewhere: it
  holds the API key, the Wi-Fi password and the Pi's keys.
- The file is as large as the card, whatever is on it, and fits only a card
  of that size or larger. Cards sold as the same size differ a little, so a
  larger one is the safe choice.
- A copy has the same name and keys as the original. Two Pis must not run
  from the two cards on one network at the same time.

On a larger card the system does not use the extra room by itself: `df -h /`
still shows the old size. These two commands claim it while the Pi runs,
without a restart:

```bash
sudo growpart /dev/mmcblk0 2
sudo resize2fs /dev/mmcblk0p2
```

That is how the Pi moved from a 16 GB card to a 32 GB one on 2026-11-19.

## Getting back on the Wi-Fi

When a Wi-Fi network the Pi knows goes away and comes back (a phone's
hotspot, for instance), the Pi rejoins it by itself. Two things see to that:

- NetworkManager, the system's own network service, rejoins a saved network
  when it sees it again. Most of the time that is all it takes.
- Sometimes NetworkManager gives up on a network and waits for somebody to
  connect by hand; the Pi then stayed off the air until it was restarted. So a
  small service, `robot-wifi`, looks every half minute. When the Pi is off the
  Wi-Fi while a saved network is in range, it connects to it. If that fails
  ten times in a row it restarts NetworkManager, at most once an hour.

Expect the Pi back about a minute after the network returns. The service
knows no network by name: it uses the Wi-Fi networks saved on the Pi that are
set to connect automatically, the one with the highest priority first.
`deploy.sh` sets it up, and it starts with the Pi.

```bash
systemctl status robot-wifi          # is it running
tail /var/log/robot-wifi.log         # what it did, and when
sudo systemctl stop robot-wifi       # stop it until the Pi is next started
sudo systemctl disable --now robot-wifi   # switch it off for good
```

### Joining a new network

A network the Pi has never joined is added at the Pi's own keyboard and
screen, which need no network.

1. List the networks the Pi can see. Press `q` if the list waits at the
   bottom.

   ```bash
   sudo nmcli device wifi list --rescan yes
   ```

2. Join one. Type its name exactly as the list shows it, capitals and spaces
   included, in quotes. The password is asked for and not shown.

   ```bash
   sudo nmcli --ask device wifi connect "Network Name"
   ```

3. Check. `wlan0` should say `connected`, and `hostname -I` prints the Pi's
   address on this network.

   ```bash
   nmcli device status
   hostname -I
   ping -c 3 1.1.1.1
   ```

4. On each PC, put that address under `Host pi` in `~/.ssh/config` (see
   "Working on it").

`sudo nmtui`, then "Activate a connection", does steps 1 and 2 with menus.

The network is saved: from then on the Pi joins it by itself, and
`robot-wifi` brings the Pi back onto it like the other saved networks.

If it does not work:

- The network is not in the list. The Pi 4 and the Pi 3 A+ see both Wi-Fi
  bands. A Pi
  Zero 2 W has the 2.4 GHz band only: there a network that is sent on 5 GHz
  alone is not shown. Switch on the router's 2.4 GHz band.
- The password is refused. Try once with it visible, to see what the
  keyboard really produces: `sudo nmcli device wifi connect "Network Name"
  password 'the password'`.
- A failed try has left the network among the saved ones (`nmcli connection
  show` lists them). Remove it with `sudo nmcli connection delete "Network
  Name"` and join again; otherwise `robot-wifi` keeps trying it.
- The times in the logs look wrong. The Pi has no clock of its own: after a
  start it goes on from where its clock stood at the last shutdown, until a
  network gives it the time. What was logged before the join carries that
  old time.

## Working on it

Develop on a PC, push to GitHub, deploy to the Pi. Never edit files on the
Pi. The repo is on two Windows PCs, a laptop and a desktop, and the work is
the same on both. Start with a pull, because the other PC may have pushed
since, and end with a push: what is not pushed is on one PC only.

```powershell
git pull --ff-only
.venv\Scripts\python.exe -m unittest discover -s tests -t .
git push
ssh pi "bash ~/robot/scripts/deploy.sh"
```

The tests need no API key and make no network calls: a fake client scripts the
model's replies, and recorded API replies are replayed through the real SDK.
There are about 2,800 of them, a minute and a quarter on the desktop and a
minute and a half on the Pi 4. Some need what only the Pi has (bash, curses,
tmux, real process groups) and are skipped on Windows, so the suite is run
on the Pi as well after a deploy. Those of YOLOE's looks, those of the
head's measuring program, and those of finding a conversation by its
meaning need the packages of `requirements-yoloe.txt`
(`.venv\Scripts\python.exe -m pip install -r requirements-yoloe.txt`) and
are skipped without them.

```bash
cd ~/robot && .venv/bin/python -m unittest discover -s tests -t .
```

- `deploy.sh` runs on the Pi: it pulls with `git pull --ff-only` (which
  refuses if the checkout there was edited), installs the pinned packages
  (YOLOE's too) and tmux, and sets up the `robot-wifi` and `robot-autostart` services and
  the watch's timer (`robot-watch`), which it writes but never switches on
  or off. It never starts or restarts the interface: one that is open keeps the old
  program until it is quit and started again, and the deploy says so.
- The repository is public. Nothing secret or personal is committed: no
  keys, no addresses, no photos or recordings. The keys are in `.env`, which
  git ignores, and the robot's data is outside the checkout.
- Both PCs have an `ANTHROPIC_API_KEY` of their own, so the program run on a
  PC makes real, paid calls. On a PC use the tests or `--dry-run`; a paid
  trial belongs on the Pi, on `--model claude-haiku-5-5`.
- The owner may be using the Pi while work goes on. A trial there uses a
  tmux of its own (`ROBOT_SOCKET`, see "Settings in the environment") and
  never the sockets `robot` and `robot-ui`, and one that uses the microphone
  or the speakers does not start while `~/robot-data/runs` holds a file.

`ssh pi` is an alias in each PC's own `~/.ssh/config` pointing at the Pi's IP
address. That address comes from the router, so it changes when the Pi moves
to another network, and each PC's alias has to be put right separately. If
`ssh pi` times out, the address has changed (or the Pi is off, as after a
spoken "bye", "shut down" or "power off"). `ssh pi-local` reaches the same Pi by its name, `robot.local`,
from PowerShell; `hostname -I` there prints the address to put under `Host
pi`. See `CLAUDE.md` ("Reaching the Pi").

A PC needs three things for this: a key of its own that the Pi accepts, the
`pi` alias, and a `.venv` in its checkout for the tests. Both PCs have them.
`CLAUDE.md` ("The two PCs") says where the two differ: the desktop has
PowerShell only, the laptop also Git Bash. How they were set up is in
`docs/claude/pcs.md`.

## Files

- `robot/main.py`: the command line.
- `robot/agent.py`: the run loop. `robot/api.py`: the model call and its retries.
- `robot/console.py`: everything printed and typed, and Ctrl-C handling.
- `robot/tools.py`: the Pi's own tools. `robot/image_edit.py`: what `edit_image` does to an image file. `robot/hearing.py`: recording through the microphone and having the speech in it turned into text. `robot/handsfree.py`: listening for a spoken message while the robot waits for one. `robot/light.py`: the two lights, the listening light and the busy light. `robot/head.py`: the head's two servos on their driver board, the `head.sh` commands, the tools that turn it, and what the watch turns it with. `robot/speaking.py`: having a text turned into speech, and playing it. `robot/power.py`: switching the Pi off after a spoken goodbye. `robot/watch.py`: the watch, a look through the camera every twenty seconds (every minute with the API), and the head's following of whoever it sees. `robot/yoloe.py`: the watch's other way to look, YOLOE on the Pi itself, which also says where in the photo the person is. `robot/turns.py`: how the watch asks a robot that is listening for the webcam's microphone, for a photo where the board needs that and for a turn of the head. `robot/single.py`: the two locks that let only one `JustChat` conversation run, and only one conversation listen, at a time. `robot/meta.py`, `robot/spawn.py`: the Meta tools and child runs.
- `robot/instructions.py`, `robot/skills.py`: the library and the skills.
- `robot/memory.py`: what the robot remembers from one run to the next, the
  call that does the remembering, and the `python -m robot.memory` commands.
- `robot/recall.py`: finding a passage of an earlier conversation by word
  and by meaning, the `search_chats` tool, and the `python -m robot.recall`
  commands.
- `robot/manner.py`: how a message was spoken, from its words' times and
  its loudness. `robot/voiceprint.py`: whose voice, with a small speaker
  model, the voices kept, and the `voiceprint.sh` commands.
  `robot/voicetag.py`: the line that tells the model both.
- `robot/prompts.py`: the built-in system prompt's wording.
  `robot/system_prompts.py`: the named system prompts, their tool, and the
  `python -m robot.system_prompts` commands.
- `robot/models.py`: model and price tables. `robot/costs.py`, `robot/chats.py`, `robot/history.py`, `robot/datastore.py`, `robot/relay.py`: supporting parts.
- `robot/tui/`: the windowed interface. `app.py`: the main window and how a run and the screen work side by side. `editor.py`, `skillsui.py`, `memoryui.py`, `promptsui.py`: the Instruction Editor, the Skills Manager, the Memories window and the System Prompts window. `widgets.py`, `dialogs.py`: buttons, lists, text boxes and small windows. `screen.py`: the screen and the keyboard (curses). `text.py`: wrapping and editing text.
- `scripts/chat.sh`, `scripts/ui.sh`, `scripts/tmux.conf`: the tmux launchers for the chat and the windowed interface. `scripts/child-window.sh`: what a child run's window runs (started by `run_instruction`, not by hand). `scripts/deploy.sh`: run on the Pi to update it. `scripts/wifi-reconnect.sh`: the `robot-wifi` service, which puts the Pi back on the Wi-Fi. `scripts/autostart.sh`: the switch for starting the interface and its run when the Pi starts, and what the `robot-autostart` service runs. `scripts/watch.sh`: the switch of the watch, and what its timer runs. `scripts/head.sh`: trying and tuning the head's servos by hand. `scripts/voiceprint.sh`: having the robot learn a voice, and the voices it knows. `scripts/pi_photo.py`: run on a PC, fetches a photo from the Pi and opens it. `scripts/pi_sound.py`: the same for a sound recording, which it plays. `scripts/yoloe_export.py`: run on a PC with the yoloe project's Python, makes the model YOLOE's looks use and copies it to the Pi. `scripts/head_measure.py`: run on the Pi, measures the head's two servos through the webcam that sits on them (see "Turning the head").
- `TOOLS_REFERENCE.txt`: every tool the robot can be offered, described in full.
- `docs/header-pins.svg`: the picture of the Pi's header and what is on each pin (see "The header's pins").
- `tests/`: the test suite. `CLAUDE.md`: the rules and the layout for Claude Code sessions; `docs/claude/`: their detailed notes, one file per topic.
- `requirements.txt`: the two packages the program needs beyond Python itself, `anthropic` and `python-dotenv`, each pinned to one version. `requirements-yoloe.txt`: numpy, Pillow and onnxruntime, for the watch's YOLOE, the first two for the head's measuring program as well, and the first and the last for finding earlier conversations by meaning and for telling voices apart. `.gitattributes`: Unix line endings for the scripts.

## Setup on the Pi

The robot as it stands:

| Part | What |
|---|---|
| Board | Raspberry Pi 4 Model B: 4 GB of memory (about 3,800 MB usable), four cores at up to 1.8 GHz, four USB ports. |
| System | 64-bit Raspberry Pi OS Lite (Trixie), Python 3.13, tmux 3.5. No desktop. |
| Card | 32 GB SD card. |
| Camera and microphone | A Logitech Brio 100 webcam on a USB port, on the head's pan-tilt mount since 2026-12-25: what it sees depends on where the head points. It sees 51.6 degrees from left to right. |
| Speaker | One 4 Ohm 3 W speaker on an I2S amplifier (Adafruit MAX98357A) on the GPIO pins, powered through the Pi: Vin and GND from the breadboard's two rails, which pin 4 (5V) and pin 6 (GND) feed, BCLK to pin 12 (GPIO18), LRC to pin 35 (GPIO19), DIN to pin 40 (GPIO21). SD and GAIN are not connected (SD wired to GPIO4 made speech crackle). `/boot/firmware/config.txt` has `dtoverlay=max98357a`, with `dtparam=audio=off` and `dtoverlay=vc4-kms-v3d,noaudio`, so the amplifier is the only sound output. Two capacitors (100 uF and 100 nF) across Vin and GND at the amplifier. |
| Listening light | Wired on 2026-12-21: a green LED switched by an NPN transistor (BC547, BC337, 2N3904 or 2N2222). 5 V from the breadboard's rail (the Pi's pin 4) to a 150 Ohm resistor to the LED's long leg; the LED's short leg to the collector; pin 18 (GPIO24) to a 2.2 kOhm resistor to the base; the emitter to the breadboard's ground rail (the Pi's pin 6). |
| Busy light | Wired by 2026-12-29, to this plan: a red LED, switched as the listening light is, by an NPN transistor of its own. 5 V from the breadboard's rail to a 220 Ohm resistor to the LED's long leg (about 14 mA; not less than 150 Ohm); the LED's short leg to the collector; pin 22 (GPIO25) to a 2.2 kOhm resistor to the base; the emitter to the breadboard's ground rail. By hand, with no conversation running: `pinctrl set 25 op dh` lights it and `pinctrl set 25 op dl` puts it out. The 25 is the GPIO number: `pinctrl` does not count by the header's pins, and its 22 is another pin (pin 15). |
| Power | A bench supply at 5.1 V, through the header: its plus on pin 2 (5V) and its minus on pin 9 (GND), by two leads with hook clips. The Pi's own power socket is empty: never a power adapter in it while the bench supply is on the pins. |
| Head | Since 2026-12-25: the webcam on a small pan-tilt mount (Adafruit's kit with two micro servos), fixed to the robot's base since 2026-12-26. The servos are on a PCA9685 driver board on I2C (pins 1, 3, 5 and 14), pan in its channel 0 and tilt in channel 1, and are fed by the bench supply through the board's screw terminal. Both are tuned: 86 degrees left to 85 right, 72 down to 75 up: see "Turning the head". |
| Screen | Optional: a text console of 240 columns by 67 rows. No keyboard is needed at the Pi. |
| Network | Wi-Fi. The Pi is `robot.local`, and its address comes from the router. |

Every run is a program of 80 to 95 MB, some 80 MB more once the robot has
looked something up in its earlier conversations, and some 100 MB more in a
conversation that listens once it has a voice to tell apart. On the boards before this
one, with 512 MB, memory was what limited the robot; the program still runs on such a
board.

- Checkout at `~/robot`, venv at `~/robot/.venv` (created with `--system-site-packages`).
- `~/robot/.env` contains `ANTHROPIC_API_KEY=...` and is never committed. An
  `XAI_API_KEY=...` line there as well lets the robot hear and speak (see
  `microphone_listen` and `speak` under "Tools").
- Passwordless sudo for the Pi's user, if the agent should have root.
- `deploy.sh` installs the pinned Python packages and tmux, and sets up the
  `robot-wifi` and `robot-autostart` services and the watch's timer (it
  needs sudo for that). The
  first deploy that brings a new step to `deploy.sh` does not run that step
  yet, because the script that is running is the old one: deploy twice.
- The Pi's user is in the `video` group (for the webcam). Nothing else is
  installed for photos or sound: `v4l2-ctl`, `arecord` and `aplay` come with
  the system.
- For finding earlier conversations by meaning, once in a data folder:
  `.venv/bin/python -m robot.recall fetch` (the small model's two files, 23
  MB, into `~/robot-data/recall`), then `.venv/bin/python -m robot.recall
  index` (ten minutes for 850 conversations). `deploy.sh` does neither.
  Without them the robot still finds by word.
- For telling voices apart, once in a data folder: `.venv/bin/python -m
  robot.voiceprint fetch` (the speaker model, 30 MB, into
  `~/robot-data/voiceprints`). `deploy.sh` does not do it; `voiceprint.sh
  enrol` does when the file is not there.
- The Pi's user lingers (`loginctl show-user $USER -p Linger` says `yes`):
  its own systemd runs from the Pi's start and does not end when the user
  logs out. That is what lets the conversation the watch starts have a
  unit of its own (see "Watching: a look through the camera every twenty
  seconds"). Without it the conversation still starts, among the look's
  own programs, and the look's line says why. On a freshly set up Pi,
  `sudo loginctl enable-linger $USER` switches it on.
- The scripts typed by hand (`chat.sh`, `ui.sh`, `autostart.sh`, `watch.sh`,
  `head.sh`, `voiceprint.sh`, `deploy.sh`)
  can be started by name from any folder, as in `chat.sh -l "Name"`, since
  2026-11-28: the last line of `~/.bashrc` on the Pi puts `~/robot/scripts`
  on the shell's search path. That line was added by hand, not by
  `deploy.sh`, so a freshly set up Pi needs it again:
  `export PATH="$HOME/robot/scripts:$PATH"`. It holds at the Pi's prompt
  (the screen or `ssh pi`), not for a command given to ssh: there the full
  form stays, `ssh -t pi "bash ~/robot/scripts/chat.sh"`.

### The header's pins

![The Pi's 40-pin header seen from above, the SD card's end up, with what is on each pin](docs/header-pins.svg)

The picture shows the Pi's 40-pin header from above, turned so that the SD
card's end is up. Pin 1 is then at the top left: the odd pins are the row
away from the board's edge, the even pins the row at the edge, and pins 1
and 2 are the pair nearest the SD card.

- A full disc is a pin with a wire on it, thirteen in all. The bench
  supply's two, which feed the Pi: 5.1 V into pin 2 and its ground on pin
  9. Pins 4 and 6, which take 5 V and ground on to the breadboard's two
  rails, for the amplifier and the two lights. The amplifier's three
  signals (pins 12, 35 and 40) and the lights' two: the listening light's
  on pin 18 and the busy light's on pin 22, wired by 2026-12-29 (see
  "Hands-free"). And the four of the head's servo board (pins 1, 3, 5 and
  14; see "Turning the head"), wired on the evening of 2026-12-24.
- A ring is a pin that is planned and not wired yet. None is at present.
  The servo board's four were rings until they were wired (its ground was
  planned on pin 9 and moved to pin 14 when pin 9 turned out to be
  taken), and pin 22 was one for a day.
- A grey pin has no wire and is not free all the same. Pins 7 and 38 are
  held by the amplifier's sound drivers (both read on the Pi on
  2026-12-23); pins 27 and 28 are kept by the Pi for add-on boards.

Pin numbers are not GPIO numbers. `pinctrl` and the program count by GPIO,
so the listening light, on pin 18, is GPIO24, and the busy light, on pin
22, GPIO25. The picture was drawn on
2026-12-21 from this project's notes, with the pins' names from Raspberry
Pi's documentation; the Pi itself could not be asked that day. Asked on
2026-12-23 about eight of the pins (`pinctrl get`), it said what the
picture shows. On 2026-12-24 the wires were read from a photo of the
bench, pin by pin, and the picture put right by it: until then it had the
supply's ground on pins 14 and 30, "not confirmed", and the light's on
pin 20. That evening the servo board's four wires went on and the board
answered on its bus, which shows its two signal wires in place; that its
VCC is on pin 1 and its ground on pin 14 is as you wired them, and no
command can ask the Pi. On 2026-12-29 the busy light's wire was on pin 22:
asked as an input with its own pull-up, the pin reads low, as a
transistor's base makes it, where a pin with nothing on it reads high. It
is a text file (SVG): a pin that is taken or freed is a changed word or
two in it.

### Another board

On 2026-11-22 the SD card went from the Pi Zero 2 W into a Pi 3 Model A+ as
it was, and started there as the same machine, on the Wi-Fi by itself. On
2026-12-07 it went on into a Pi 4 Model B in the same way; the swap grew to
2 GB by itself with the memory. What to know when the card moves:

- The router gives the other board another address, so `ssh pi` times out on
  the PCs. `ssh pi-local` still works: `hostname -I` there prints the new
  address, which goes under `Host pi` in `~/.ssh/config` on each PC (see
  "Working on it").
- The Pi 3 A+ has one USB port. The webcam and the keyboard's receiver need
  a hub to be in at the same time. The Pi 4 has four.
- A Pi 3 or a Zero needs `dwc_otg.fiq_fsm_mask=0x3` at the end of the one
  line of `/boot/firmware/cmdline.txt` for the webcam to work with the
  watch (see "Watching"). It is on the card since 2026-12-17, when the card
  was in a Pi 3 A+ again, and does no harm in a Pi 4.
- On a board with 512 MB of memory the robot finds its earlier conversations
  by word only: the small model that finds by meaning is not loaded with less
  than 400 MB free. Nothing has to be set for that, or set back for a Pi 4.
- Two texts tell the robot about its board, and neither follows the card by
  itself. The first sentence of the system prompt names the Pi it runs on
  (`robot/prompts.py`: a change in the repo, then a deploy). And the
  `cpu-temp` skill on the Pi says how hot is hot: the 3 A+ lowers its clock
  from 1.4 to 1.2 GHz at 60 degrees already (measured), while a Zero 2 W
  slows down only from 80 (by Raspberry Pi's documentation). Both texts
  still described the Zero 2 W the morning after the move and were put right
  on 2026-11-23. The system prompt names no model since then. The skill
  still described the 3 A+ after the move to the Pi 4, which has no limit at
  60 degrees and slows down from 80, and was put right on 2026-12-08.
