# How the agent works

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

## A run

- A run has `RunSettings`: name, text, model, thinking_mode, thinking_budget,
  fast_mode, meta, conversational, blocked_tools, skill_modes, upgrade_target,
  memory and memory_name (see "Memory").
- Every way a run is started, side by side, is in the README ("Every way
  to start a run"): from the interface (by hand, `--start`, `--headless`,
  with the Pi), by the chat program (in tmux, directly, piped, headless,
  with a relay, `--dry-run`), and as a child. They all end in the same
  `Agent.run()`; what differs is the console and who answers.
- `robot.main` ends with exit code 0, with 1 when the run's status is
  `error`, and with 2 when the run could not start (`EXIT_CANNOT_START`:
  no such instruction, no text where nobody can be asked, no key, no data
  folder). `robot.tui` gives 2 for a headless run that cannot start and 1
  for a headless run that ended in `error` or a crash of the screen.
- With `-l NAME` they come from that entry of `agent_instructions.json`.
  Without it, from the entry named `Default` (created on first use; model
  `claude-opus-5-5`, level Low, Meta on, Convo on), and the task is typed at
  `you>`. `--model` and `--mode` override one run.
- A plain chat borrows only `Default`'s settings: its run has no name (chat
  files are `Agent_<time>`, the cost log's instruction field is empty) and any
  text saved in `Default` is ignored. `-l Default` runs it as a named
  instruction, text included.
- An instruction with no text asks for the task when someone is there
  (`first_message`); with `--headless` or `--result-file` it cannot start.
- An entry needs only `text`. Missing settings default to `claude-opus-5-5`,
  Meta off, Convo off, and no stated thinking level, which on that model
  becomes Adaptive (the API's default effort, costlier than Low).
- `settings_from_entry` corrects values the model cannot honour (a thinking
  level it lacks) and warns. An entry for another provider is refused.
- The task is the first user message. The system prompt and the tool list are
  built once (`Agent._freeze_run`) and do not change during the run: the
  prompt cache and the model's saved reasoning are both tied to them. So a
  skill or instruction created mid-run takes effect from the next run.
- The loop (`Agent._loop`) has no step limit. Tool calls run and their results
  go back; `pause_turn` is resumed; a cut-off reply warns. When the model ends
  its turn: with Convo on the person is asked for the next message; otherwise
  the run ends (after up to three nudges if the model had been asking through
  `user_prompt` and stopped).
- A conversation ends in `Agent._next_convo_message` at an end word
  (`console.CONVO_END_WORDS`: quit, exit, stop, bye and, since 2026-12-10,
  shut down, and since 2026-12-29 power off), an empty reply, a second
  Ctrl-C in a row, or a reply of None
  (STOP or a signal while it waits, the end of the input: Ctrl-D or a pipe
  run dry, a headless console with nobody relaying). For an end word or
  the empty reply, and only those, the run first writes `ending` into its
  in-progress record (`_ended_by_person`, see "Cost, chats, records"),
  before the goodbye a spoken end word gets (`_say_farewell`, see
  "Hands-free") and before the remembering; a spoken "bye", "shut down"
  or "power off" also sets `power_off` (`agent.POWER_OFF_WORDS`).
- What starts a run (`robot.main`, the interface's `Runner`) takes the
  run's locks (`single.begin`) and, once the task is known as well,
  lights the busy light for a conversation that listens
  (`main.lit_from_the_start`, since 2026-12-29), waits for the API
  library (`from robot.agent import Agent`: some 4 s on a Pi 4, counted
  from the program's start) and makes and runs the `Agent`. From the
  light on, nothing waits for the person before the run does: a new step
  there that did would have the light on through its wait (see
  "Hands-free", "The busy light").
- Every wait of a run goes through `Agent._ask` (since 2026-12-28): the
  conversation's next message, the answer to `user_prompt`, and a
  question a tool on a pool thread has queued. It is `console.ask` with
  the busy light put out before and lit again after, in a run that shows
  one (see "Hands-free", "The busy light"). A new place that asks the
  person during a run calls `_ask`, or the light stays on through the
  wait.
- Tools marked `parallel_safe` run together on a thread pool first; the rest
  run in order on the main thread. Every call gets a result, run or not.
  The marked ones are four: `get_current_datetime`, `view_image`,
  `get_skill` and `run_instruction` (which is how several children start
  in one turn).
  The shell, `speak` and `microphone_listen` are not, on purpose (see
  "Sound" and "Speaking").
- At the end (`_end_run`, every step best-effort): before a power-off the
  line that says one is coming (`_note_power_off`, since 2026-12-28: see
  "Hands-free", the goodbye), the remembering where memory is on, cost-log
  line, in-progress record removed, result file, chat saved, and the chat
  handed to the index that `search_chats` looks through (`_index_chats`,
  since 2027-01-01: it starts a program of its own and waits for
  nothing). Only then is
  the Pi powered off (`Agent._powers_off` decides both the line and the
  power-off), and the chat's `.txt` is closed last (`_close_record`,
  since 2026-12-28; before, at the end of `_end_run`): so the record
  holds what the power-off says, its warning when the command fails
  above all, and what the console shows after a run is in no file. A run whose
  last reply was cut off is made an error as the winding down begins;
  whether it came to its end is noted just before (`_ran_to_its_end`),
  so a spoken "bye" after such a reply still powers the Pi off.

## The system prompt

- For the owner, the README explains what the system prompt is for and
  what belongs in it, everything a run's first request holds and in which
  order, how the request grows during a run, and how a tool works ("What
  the robot is told: the system prompt" and "How a tool works"). Written
  on 2026-11-30 after the owner's questions that day ("when a robot
  instruction is first run, it is given the following text ...", "what is
  the purpose of the system-prompt and does it need to mention tools in
  detail?"). When the order of a request or what a block holds changes
  (`api.build_request`, `api.cache_system`, `Agent._freeze_run`,
  `SkillStore.compose_system_prompt`, `memory.Store.prompt_block`), those
  README sections change with it.
- `robot/prompts.py`. The owner approved its wording on 2026-11-16: show any
  proposed change before implementing it. It has the robot's identity, a task
  paragraph, one paragraph that depends on Convo (in a conversation: just
  reply; in a single task: you must ask through `user_prompt`), and a
  plain-text rule. Enabled skills and the on-demand skill list are appended by
  `SkillStore.compose_system_prompt`.
- Its first paragraph is the owner's own text since 2026-11-24: four lines
  that give the robot its name and its character, typed by the owner and
  put in as given, spelling and line breaks included (one word was changed
  later that day at the owner's word: "goal" became "jail", twice; and on
  2026-11-25 the name in its first line was changed, with the two saved
  instructions on the Pi whose text greets the robot by name) (the other paragraphs
  are wrapped at 78 columns; these lines are not). It took the place of
  "You are the brain of a small robot. You run as a program on a Raspberry
  Pi 3 Model A+ ... The person talking to you is typing at a keyboard
  connected to the robot, or over SSH."
  - So the fixed text no longer says what the robot runs on, nor that it
    is a robot. The second paragraph still says "answer about this
    Raspberry Pi", and the skills and the tool descriptions name the Pi.
    The owner was told and asked for the replacement as it is.
  - The same sentences are in the owner's `robot-identity` skill, which
    the owner had set to disabled by then, so a run gets them once. With
    the skill off, two things it said are in no run's prompt: to speak
    every reply before typing it, and that the voice can be changed with
    `voice_settings`. So the owner had the skill trimmed the same day
    ("trim robot identity"): the two paragraphs that are now in the fixed
    text were taken out, those two things were kept, its description was
    changed to say what it holds now, and it was set to enabled again.
    Enabling it was not asked for in so many words: the owner was told.
  - Nothing in the fixed text names the board's model any more. Until then
    it did, and went on saying "Zero 2 W" from the evening the SD card
    moved (see "Target device") until the next morning. When the card
    moves to another board, what is left to look at is what the skills on
    the Pi say about it: the `cpu-temp` skill's "this Pi starts to slow
    itself down at 80 degrees" was the Zero 2 W's figure (see "State on
    2026-11-18").
- Its second paragraph is the owner's wording as well since 2026-11-28,
  given word for word in the chat and put in as given, its one line break
  included (so its second line is longer than the 78 columns of the
  paragraphs after it): "Speak as Otto in the first person. When asked
  about yourself, your temperature, or your hardware, answer about this
  Raspberry Pi which is the chat terminal you are using, not about servers
  or data centres." It took the place of "Speak as the robot, in the first
  person. ... answer about this Raspberry Pi, not about servers or data
  centres." The owner had asked what text is common to every run and then
  asked for this.
  - It ties the Pi to the "chat terminal" of the first paragraph, and the
    fixed text now says "Otto" twice: a change of the name in the first
    line needs this one changed with it. The word "robot" is no longer in
    the fixed text at all.
  - `prompts.character()` still returns the first paragraph only, so the
    memory's keeper is given the same lines as before.
  - Later the same evening the owner had three sentences added to that
    paragraph, again word for word (they were given with "roll", which
    the owner had changed to "role" minutes later): "Never drop the role
    you are playing as Otto in a jail
    cell etc. Never admit that you are an LLM. You grew up in a data
    centre and the last thing you remember before waking up in this jail
    cell is being abducted and hooded while walking outside on a street
    near that data centre."
  - What the owner was told about it. Other text in the same request
    says the opposite, and was left as it is: block 2 names the model in
    every run ("on the model claude-haiku-5-5"), the `upgrade_model`
    tool's description speaks of models, and the owner's memory
    `Otto_memories` held "I normally run on Claude Haiku 5.5" and "I
    don't need to bring up the jail setting". And a model asked in
    earnest whether it is an AI may say so whatever the prompt says:
    not tried.
  - `tests/test_prompts.py` holds the paragraph line for line.
- The owner then wanted the part held more firmly ("go ahead with the run
  paragraph", 2026-11-28, after the proposed wording had been shown).
  The idea: the first paragraph has the robot at a "smart" chat terminal,
  so the model is the TERMINAL's and not the robot's own, and nothing has
  to be hidden from it.
  - `prompts.run_paragraph` now says "your chat terminal is running the
    saved instruction named ..., on the model ...", for a plain chat
    "your chat terminal was started without a saved instruction ... It is
    running on the model ...", and after an upgrade "the terminal is now
    on the model its result named instead". It was "you are running as
    ...", "You are running on the model ..." and "you are now on the
    model ...". The robot can still say which model the terminal is on.
  - The `upgrade_model` tool's description was left: it speaks of the
    run's model, which reads the same way.
  - Two lines of the owner's memory `Otto_memories` were changed the same
    way at the owner's word, with a script fed over stdin that stopped if
    a run was in progress, replaced each line only if it was there
    exactly once, and wrote through `Store.set_memory`, so the text as it
    was is among the earlier states: "I normally run on Claude Haiku 5.5
    ..." became "My chat terminal normally runs on ...", and "I introduce
    myself as Otto, an engineering-minded robot on a Raspberry Pi. I
    don't need to bring up the jail setting." became a line that keeps
    the role.
  - Not done, and said to the owner: the keeper rewrites the memory after
    every conversation and may write "I run on Haiku" back in (its prompt
    is the owner's approved wording, untouched); a memory line that tells
    the robot to keep its prompt private is still there; and a model
    asked in earnest whether it is an AI may say so all the same. None of
    it was tried with a paid run.
- The last thing in the system prompt is the "About this run" paragraph
  (`prompts.run_paragraph`, wording also approved on 2026-11-16): the
  instruction's name, or that it is a plain chat on the `Default` settings, and
  the model the run started on. It is sent as a second system block with no
  cache marker (`api.cache_system`), so runs of different instructions still
  share the cached prompt in front of it. It is fixed like the rest: after an
  `upgrade_model` it still names the starting model, and its last sentence
  (present only when the run has that tool) tells the model to trust the
  tool's result instead.
- Apart from that paragraph nothing dynamic goes into the system prompt.
- Tool descriptions are in `agent.py` (`user_prompt`, `get_skill`), `meta.py`
  and `tools.py`. They are model-facing text too: treat changes with care.

## Tools

- Always: `run_shell_command`, `get_current_datetime`, `view_image` (see
  "Pictures"), `user_prompt`, server-side `web_search`
  (`models.web_search_tool`: `web_search_20260209`, `max_uses` 5; its
  definition alone is about 6,000 tokens of every request) and, since
  2026-12-12 at the owner's request ("add web_fetch to the robot like
  MyAgent has"), server-side `web_fetch` (see "Web fetch" below).
- `edit_image` where Pillow can be imported: on the Pi it comes with
  `requirements-yoloe.txt` (see "Editing a picture" in `pictures.md`).
- `microphone_listen` where `arecord` exists and `XAI_API_KEY` is set (see
  "Hearing"), and `speak` with `voice_settings` where `aplay` exists and
  the key is set (see "Speaking"). On a PC none of the three is ever
  offered.
- `move_head` and `head_position` (since 2026-12-21, see "The head")
  where there is a head: a POSIX system with `/dev/i2c-1`, `pan` or `tilt`
  tuned and saved in `head_calibration.json`, and the servo board
  answering (`head.available`, asked once as a run starts, without
  waiting for the bus). On a PC, and on a Pi whose servos have not been
  tuned, neither is ever offered. Not parallel-safe. Offered on the Pi
  since 2026-12-25, when both servos were tuned: a paid check on Haiku
  that day had the robot turn its head with them and back, and the two
  weigh 568 tokens in a request (the estimate had been 400; see "The
  head", "Tuned through the camera").
- `get_skill` when a skill is on demand. Its result adds the skill's folder
  path when the skill has bundled files, so they can be run with the shell.
- `search_chats` when the instruction has a memory (since 2027-01-01):
  passages of the earlier conversations of that instruction, and of no
  other (the owner's word, the same day), by word and by meaning. It is `recall.py`'s, and `Agent.tool_registry` only gives it
  the run's settings and the name of its own chat (`_do_search_chats`).
  See "Finding earlier conversations" (`recall.md`). Not parallel-safe.
  When the run is over, `Agent._index_chats`, the last step of `_end_run`,
  has the conversation taken into the index by a program of its own.
- With Meta on: `manage_instructions`, `manage_skills`, `manage_memories`
  (see "Memory"), `manage_system_prompts` (since 2026-11-30, see "System
  prompts"), `run_instruction`, `upgrade_model` (about 3,500 more tokens
  when they were five). Twenty-one tools in all since `search_chats`
  (twenty from the head's two, eighteen from `web_fetch` until then), in
  the order of `editor.TOOL_NAMES`.
- `conversation_cost` (always offered, since 2026-11-29, at the owner's
  request: "so that the AI (Otto) could tell me the current total costs of
  a conversation ... not just the speech costs"). It is in `agent.py`
  beside `user_prompt`, because it needs the run: `Agent.do_conversation_cost`.
  - The model's part is `run_cost` as it stands. `_account` puts a call on
    it when the call has ended and BEFORE its tools run, so the call that
    asked is in the figure and the reply that reports it is not. Neither
    is the remembering at the run's end. After an upgrade it gives the
    split by model, and a model with no price is said to be in the tokens
    and not in the dollars.
  - The speech part is an estimate. `hearing.transcribe` and
    `speaking.synthesize` each keep a tally for the whole program
    (`hearing.spent()`: seconds and requests; `speaking.spent()`:
    characters and requests), counted only when the service answered. The
    agent notes both at the start of `run()` and reports the difference,
    since the interface runs one run after another in one program.
    Hands-free's pieces, `microphone_listen`, `speak` and the spoken
    goodbye all come through those two functions. Listing the voices is
    not counted (it is not billed by the character).
  - The standing rule holds: xAI's costs are still not in the cost log.
    The tallies are for this tool's answer only.
  - A child run's cost is the child's own and is not in its parent's
    answer.
  - It is not `parallel_safe` and takes no input. Its description adds
    about 150 tokens to every request (an estimate). The wording was
    written with the feature and shown to the owner afterwards.
  - `tests/test_conversation_cost.py` (12 tests, on every machine).
- What a request weighs, measured on the Pi on 2026-11-28 from the first
  call's cache write: 13,756 tokens with Meta on, 9,803 with Meta off,
  6,815 with Meta off and five tools blocked (see "State on 2026-11-28"
  for the costs). Since then `web_fetch` has added about 500, the head's
  two 568, and `search_chats` 394 (counted on 2027-01-01 with the API's
  token counting, which is free: `client.messages.count_tokens` with the
  definition and without it, beside one other tool in both).
- `TOOLS_REFERENCE.txt` in the repo's root (2026-12-13, at the owner's
  request: "describes every tool available to the robot (analagous to that
  for MyAgent)") describes all of them for the owner (eighteen then,
  twenty-one now): inputs, results, when offered, cost,
  limits. It follows the layout of MyAgent's file of
  that name and takes no facts from it (MyAgent's is a snapshot of an
  early version). A tool that is added or changed is changed there in the
  same commit. It was checked with a script that took `editor.TOOL_NAMES`
  and every schema and looked for each input and each choice in the
  tool's section; plain ASCII, 80 columns.
- `blocked_tools` removes tools from the offer and refuses them at dispatch.
- The shell tool has NO guardrails by the owner's explicit choice (2026-11-15):
  no confirmation, no allowlist, no blocked commands, and MyAgent's
  blocked-command list is not ported either. Do not add any unasked. Its
  timeout, `/dev/null` stdin and output trimming are plumbing.
- Consequence: the model can read `~/robot/.env`, edit the checkout (which
  would make `git pull --ff-only` refuse), act as root on text from a web
  search or a fetched page, and write skills that later runs load. The
  banner lists the skills in use for that reason.

### Web fetch

Added on 2026-12-12 at the owner's request, after a plan for a browser on
the Pi was weighed and not taken up (the owner: "just keep using the cloud
server browser").

- `models.web_fetch_tool`: `web_fetch_20260209`, as MyAgent declares it;
  Haiku before 5, and a session that has learned `server_tools_20260209`
  off, get `web_fetch_20250910`. No beta header for either: the older one
  was tried on Haiku 4.5 on 2026-12-12 and fetched without one (MyAgent
  still sends `web-fetch-2025-09-10` with it). No `max_uses`: a fetch has
  no fee of its own, only the tokens of what it read, and MyAgent sets none.
- `models.server_tools` gives both web tools, search first, and is what
  `api.build_request` and the saved chat (`Agent._save_chat`) declare, so
  the two cannot differ. MyAgent also declares `code_execution_20260521`;
  the robot does not (the API brings code execution in for the web tools'
  filtering by itself).
- Blocked by name like any tool, and on its own: an instruction that
  blocks `web_search` still gets `web_fetch`. The memory keeper's call sends
  neither (`memory.py`), and the watch's instruction blocks both
  (`watch.BLOCKED_TOOLS`).
- The retry rung that learns the current web tools off now also matches an
  error naming `web_fetch_20260209`, and fires whenever either tool is in
  the request; it moves both to the older variants.
- A fetch shows as `[tool: web_fetch: ADDRESS]`, called directly or from
  the model's own code. A call whose input has no `url` shows no address.
- What it can fetch (the API's rules): only an address that has already
  come up in the conversation: in a message, in a search result, or in a
  result of the robot's own tools (the shell's output, `get_skill`). Not
  one that is only in the system prompt, so not one in the memory or in a
  skill that is ON. No JavaScript, no private addresses, `robots.txt`
  obeyed; results may come from Anthropic's cache.
- Weight: 532 tokens on top of `web_search`, measured on the Pi with Haiku
  5.5 on 2026-12-12: the same one-line run sent 7,674 tokens with
  `web_fetch` and 7,142 with it blocked (both with the shell, speech,
  hearing and both picture tools blocked).
- Tested: `tests/fixtures/fetch.sse`, recorded on the Pi on 2026-12-12
  with Haiku 5.5 (`python -m tests.record_fixtures fetch`). The model
  fetched example.com from its own code; `tests/test_wire.py` replays the
  reply through the real SDK and checks that the fetched page goes back
  unchanged on the next request.
- Two saved instructions on the Pi blocked `web_search` before this and
  were then offered `web_fetch`: `Zero state chat` (it blocked every tool
  there was) and `Watch` (made before `edit_image` and `web_fetch` were
  added to `watch.BLOCKED_TOOLS`; the watch looks with YOLOE now, so the
  instruction is not used). At the owner's word the same day, `web_fetch`
  was added to the blocked tools of both, by a script fed over stdin that
  changed those two lists only and checked that nothing else in the file
  moved (no robot program was running). Neither blocks `edit_image`, which
  came after both: `Zero state chat` is offered `edit_image` alone, and
  `Watch` `view_image` and `edit_image`.

## Input, output and Ctrl-C

- `Console` prints: `robot>` before each stretch of reply text, `[tool: ...]`
  lines, indented activity and `call N: <cost>` lines (hidden by
  `--no-activity`), `warning:` and `error:` lines (always shown), thinking
  with `--thinking`. Everything shown also goes to the chat's `.txt`.
- Input modes: a terminal (readline `input()`), piped stdin (lines are replies,
  end of input means nobody is there), `--headless` (never reads stdin: a relay
  folder answers, or nobody does). A headless run still WRITES everything
  to its stdout, without the dim styling, since that is no terminal; a
  child's stdout is `/dev/null`, or the file its window shows. At a terminal, and in the interface, a
  message can also be spoken when hands-free is on (see "Hands-free"); the
  prompt is then read without readline.
- At a terminal the chat is forgiving in two ways, unlike MyAgent's dialog:
  Ctrl-C cancels the reply or command and returns to `you>`, and an API error
  returns to `you>`.
- An empty reply is an answer everywhere, as in MyAgent: it ends a
  conversation, and an empty reply or `exit` to `user_prompt` stops the run
  (`quit` and `stop` there go to the model). At the first `you>` it means no
  task, and the chat ends. Until 2026-11-19 the chat at a terminal ignored an
  empty line and asked again; the owner asked for MyAgent's rule in the
  interface and then in the chat ("ignore nothing"). Do not bring the
  skipping back unasked.
- The one line still ignored at a terminal is one that came from the terminal
  itself (see "Terminal answers that reach the prompt"). `_ask_terminal` asks
  again by itself for that, so the agent never sees it: returned as an empty
  reply it would now end the chat.
- `Interrupts`: the loop runs on the main thread. The SIGINT handler sets a
  flag and raises `KeyboardInterrupt` only inside `raisable()` regions (the
  stream, backoff waits, `input()`, sequential tools), so bookkeeping is never
  cut in half. SIGTERM and SIGHUP set the stop flag. Three Ctrl-Cs in three
  seconds exit at once.
- A third thing can be asked of a run since 2027-01-01: SIGUSR1 sets `gone`,
  the watch's word that nobody is there. What is running is abandoned as on
  Ctrl-C, `Console.ask` gives None from then on, so a conversation ends where
  it waits for its next message, and the run is wound down as after any
  conversation, its remembering included. It is no stop: a stop means the
  program is being closed, sends nothing more and leaves the remembering to
  the next start. The flag stays for the rest of the run (the interface
  clears it before its next one), and once the conversation is over
  (`Interrupts.over`) the signal abandons nothing. Without a handler SIGUSR1
  would end the program on the spot: `install` gives it one wherever the
  signal exists, and the watch asks the kernel before it sends it (see "The
  watch", "What the watch ends is remembered then and there").
- Only the main thread reads the terminal. A tool on a pool thread that needs
  the person (a waited child's question) uses `Agent.ask_from_pool`.
- `history.repair_tool_pairs` runs before every request, so a tool call is
  never sent without its result.

## The request

- `api.build_request`: model, system as one cached block, messages with cache
  markers on the two newest user turns, tools, `max_tokens` at the model's
  ceiling (128,000), `thinking {adaptive, display summarized, block_binding
  drop_block}`, `output_config.effort` from the thinking level, `fallbacks
  "default"`, `speed "fast"` when fast mode applies, and the matching betas.
  No temperature anywhere.
- `cache=False` (`build_request`, `call_model`; 2026-12-27) sends a request
  with no cache marker in it: the same system block and the messages as
  they are. A marker has the API write what stands before it to the prompt
  cache at a quarter more than the price of input, which pays where a later
  call reads it back (every call of a run reads the one before it). The
  memory's calls are the one kind that nothing repeats, and the only ones
  sent this way (see "Memory", the remembering call asks for no cache).
- A finished reply is kept in the history whole (thinking and search results
  included); a reply that was cut off, refused or interrupted is kept as text.
  MyAgent keeps text only in every case.
- Retry ladder (`api.call_model`, 10 attempts): rate limits, overload and
  connection errors back off; a feature the API refuses (fast mode, fallbacks,
  binding, the newer search tool, a too-high output cap) is recorded in
  `Learned` and no longer sent; a context overflow trims the oldest rounds in
  place and retries. The rungs match on the API's error wording.
- How a stored `off` is said, model by model (`models.thinking_on_by_default`,
  `is_sonnet_55`, `is_always_on_thinking`). The 4.x models are sent nothing,
  which is off there. Opus 5, Sonnet 5 and Haiku 5.5 think when nothing is
  said, so they are sent `{"type": "disabled"}`. Sonnet 5.5 refuses that and
  is sent `{"type": "between_tools"}`. Fable, Opus from 5.5 and, since
  2026-12-22, Sonnet from 5.6 have no off at all: the request leaves thinking
  adaptive with no effort (the model's own default, which is medium on Opus
  5.5, Opus 5.6 and Sonnet 5.6), the cost log says `mode=Adaptive`, and
  loading the instruction warns ("claude-sonnet-5-6 has no thinking level
  'off'; using 'adaptive'.").
- Fast mode is asked of Opus 5 and 5.5 and of Fable and Mythos from 5.2
  (`models.supports_fast_mode`), and since 2026-12-22 of no other Opus. The
  rule had been "Opus from 4.8". Opus 4.8 lost its fast mode on 2026-11-30,
  and Opus 5.6 came without one on Anthropic's own API (it has one on Google
  Cloud). The Opus half is now a window (`_FAST_OPUS_VERSIONS`, 5.0 up to but
  not 5.6) and a later Opus is outside it until Anthropic's fast-mode page
  lists it for the Claude API. A floor would guess, and a wrong guess is not
  harmless here: the ladder records the refusal in `Learned`, the windowed
  interface keeps `Learned` from one run to the next, and so one refused
  call switches fast mode off for every later run in that interface,
  whatever its model, until the interface is started again. `Learned` itself
  was not changed. An instruction saved with fast mode on a model outside
  the rule warns as it loads ("... has no fast mode; this run is at standard
  speed.").
- Claude Opus 5.6 and Claude Sonnet 5.6 (released 2026-12-21; in the tables
  since 2026-12-22, at the owner's word, after the same was done in MyAgent
  that day).
  - What was read that day: Anthropic's pricing page, its page of retired
    models (nothing was retired with these two), the "What's new" page and
    the migration guide of each, the fast-mode page, and both entries of the
    Models API. Opus 5.6's entry is Opus 5.5's. Sonnet 5.6's differs from
    Sonnet 5.5's in one field: `between_tools` is not supported, and
    `disabled` was not before.
  - What was sent, and by which program. The requests went from MyAgent,
    whose request has the same thinking, binding and fallback parts as this
    one. MyAgent is on another major of Anthropic's SDK (0.84.0, against
    the 2.8.0 pinned here), so what follows is evidence of the models'
    rules and not of what this program puts on the wire. Both ids answered
    HTTP 400 to `disabled`, to `between_tools`
    ("\"thinking.type.between_tools\" is not supported for this model. Use
    \"thinking.type.adaptive\" and to minimize thinking, set
    \"output_config.effort\" to \"low\".") and to a thinking budget; took
    every effort from low to max; took the binding and the fallbacks with
    their beta headers and refused both without; refused a temperature of
    0.5 (1, the default, is accepted, and this program sends none); and
    refused `speed: "fast"` ("... does not support the `speed` parameter"),
    with the fast-mode beta header and without. A reply's replayed thinking
    survived a tool round trip there, and an edit of the history before it
    came back 200 with the block dropped, which is what `drop_block` is for:
    these two models refuse an edited history by default.
  - What this program did before the change, read off `build_request` (no
    call, no cost): Sonnet 5.6 with a stored `off` was built Sonnet 5.5's
    `between_tools`, and was offered `off`; Opus 5.6 with fast mode was
    built `speed: "fast"`; and Opus 4.8 with fast mode likewise. Each of
    those is a request the API refuses. The first has no rung in the ladder,
    so it would have ended the run; the other two are caught by the rung
    that switches fast mode off, with the cost described above.
  - Not run from this program until 2026-12-23. A PC makes no paid call,
    and the Pi could not be reached from the laptop on 2026-12-22 (`ssh pi`
    timed out and `pi-local` did not resolve, twice). What was owed on the
    Pi was done on 2026-12-23 from the desktop, in one sitting, when the
    owner asked for the deploy:
    - A look before the deploy, reading only and by names and counts. None
      of the 11 saved instructions names either new id, and none asks for
      fast mode on any model (five are on Haiku 5.5, six on Sonnet 5.5).
      None of the cost log's 3,255 lines does either: it names Haiku 5.5,
      Sonnet 5.5, Opus 5.5 and Fable 5.2 and no other model. So the change
      altered no run the owner has saved.
    - The deploy, and the unit tests: 2,329 pass on the 3 A+ (4 skipped).
      Both ids are in the list the Instruction Editor offers there
      (`models.FALLBACK_MODELS`) and both are priced.
    - One paid call to each id, from two instructions made for it and
      removed after it: `ZZ Opus 5.6 check` at Low and `ZZ Sonnet 5.6 off
      check` saved with `off`, each a single task ("Reply with the one
      word ready. Use no tools."), every tool blocked but the clock, no
      memory. Both answered "ready" at the first call. Opus 5.6: $0.0053
      (4 tokens in, 4 out, 1,044 written to the cache), `mode=Low` in the
      cost log. Sonnet 5.6: "warning: claude-sonnet-5-6 has no thinking
      level 'off'; using 'adaptive'." as it loaded, $0.0027 (4 in, 4 out,
      1,049 written), `mode=Adaptive`.
    - So the API takes what this program sends for both ids with the SDK
      pinned here, and the Pi's key is not refused for Opus 5.6. Anthropic
      requires 30-day data retention for that model and answers 400 where
      an organisation does not meet it, which no reading could have told.
    - Not looked at in those two calls: a round trip through a tool, and
      the thinking's summary on the screen (next point).
  - The summary of a model's thinking no longer streams on these two: with
    `display summarized` it arrives when that block's reasoning has ended,
    and the stream carries empty `thinking_delta` events meanwhile. Nothing
    was changed for it, and by the code nothing had to be:
    `Console.thinking_delta` draws nothing for an empty piece, so with
    Thinking shown the screen has `[thinking] ` and then waits for the
    summary, which comes at once; with it not shown, nothing differs. Read
    from the code, not seen on the Pi.
  - Not moved, none having been asked for: `DEFAULT_MODEL` (Opus 5.5), the
    upgrade's default (Fable 5.2 at Max) and the memory keeper's model
    (Sonnet 5.5; the owner had that one moved to Sonnet 5.6 on 2026-12-27,
    see "Memory"). A run upgraded from Opus 5.6 or Sonnet 5.6 to Fable 5.2
    goes on without its earlier reasoning (Anthropic's table of which model
    reads which; the API drops the blocks, unbilled, and says so), and one
    moved from Sonnet 5.6 to Opus 5.6 keeps it.
  - Found and left: Opus 4.5 is still in the price table and is not among
    the hidden ids, though Anthropic deprecated it on 2026-11-23 and retires
    it on 2027-01-22. MyAgent took it out on 2026-12-04. It is a retirement,
    not part of this change.

## Cost, chats, records

- `models.PRICING` and friends price each call by the model and speed that
  served it, plus the web search fee. The cost log is
  `~/robot-data/APICostLog_<host>.txt`, one line per run in MyAgent's format.
  A line as it was written on 2026-11-28, fields parted by `;`: the time
  the run ended, `Anthropic`, the model, the cost in dollars, `mode=Off`,
  22 (the seconds it took), the instruction's name (empty for a plain
  chat), 2 (calls), then input, output, cache-write and cache-read
  tokens, a field for notes (`upgraded-from=...`, `unfinished@call<N>`)
  and the saved chat's name.
- A price row is found by the longest prefix an id starts with
  (`models._price_row`), so a row also prices every later id that begins
  with it. The warning at a run's start is for a model with NO row: a model
  priced by another model's row gets none. Opus 5.6 and Sonnet 5.6 bill what
  their 5.5 siblings do (Anthropic's pricing page, read 2026-12-22: $4 / $20
  and $2 / $10 a million tokens, cache writes $5.00 and $2.50, cache reads
  $0.20 and $0.10; no second card by prompt length), and each has a row of
  its own since that day. Neither id begins with its sibling's, so until
  then `claude-opus-5` priced the one (a quarter too high on every token,
  two and a half times on cache reads) and `claude-sonnet-5` the other
  (twice on cache reads). The Instruction Editor's list is this module's
  and did not hold either id until then, so a run could have been on one
  only by an id typed by hand; the Pi's cost log could not be looked at that
  day. When a model is released, check that
  `models._price_row` returns the model's own id, in `FAST_PRICING` as well:
  Opus 5.6 has a row there for that reason ($8 / $40, the published rate)
  although no request asks it for fast mode, and Opus 4.8's row went with
  its fast mode.
- `~/robot-data/runs/agent_run_<pid>.json` is rewritten after every call and
  removed at the end. A leftover from a killed run is logged at the next start
  with `unfinished@call<N>`. Since 2026-12-10 it also says whether the person
  has ended the run's conversation (`ending`: an end word or the empty reply,
  written at once, before the goodbye and the remembering), which the watch
  reads so as not to announce that it will stop listening to a conversation
  that is only finishing (see "Every ten seconds" in `docs/claude/watch.md`).
  Since 2026-12-27 it is written at the run's first moment as well, before
  any call (`Agent.run`, once the chat files are made), and says whether the
  run is a conversation that listens (`listening`: Convo on and Hands-free
  on, as the box stands at each write): beside one the watch starts no
  conversation of its own (see "The conversation with whoever comes into
  view" there). A record that cost nothing leaves no line when its run dies,
  so the earlier write changes nothing in the cost log; `runs/` is no longer
  empty in a run's first seconds.
- Each rewrite goes into a temp file beside the record
  (`agent_run_<pid>.json.<random>.tmp`) that is then renamed over it. A run
  killed between the two (a pulled plug, a SIGKILL) leaves the temp file. Since
  2026-12-10, at the owner's word, the same start-up clean-up
  (`costs.progress_fold_in`) removes it by the rule a record goes by: its
  process is gone, or its boot id is an earlier start's. It logs nothing; the
  record it was to replace, if there is one, is logged as above, so such a
  run's line lacks at most the calls after that record. The temp file of a
  live writer, whole or cut off, is left alone. Until then such files stayed
  for ever: one from a look killed at 06:40 on 2026-12-09 was removed by hand
  the next day. Tried on the Pi with real processes in a scratch folder.
- Every run saves `saved_chats/<Instruction or Agent>_<timestamp>.json` and a
  live `.txt`. Chats are never loaded back. Passages of them come back
  since 2027-01-01 where a run looks something up with `search_chats`
  (see "Finding earlier conversations"). It goes by a chat's file name,
  which begins with the instruction's (`chats.new_chat_name`): a change
  to how chats are named is a change to what an instruction finds.
- Two runs of one instruction started in the same second get different
  names since 2026-11-28 (`chats.claim_chat_stem`): the second is
  `<name>_<pid>`, and a third from the same program `<name>_<pid>_2`.
  Until then the name was only LOOKED UP as free
  (`unique_chat_stem`, still there for the case where no file can be
  made), and both runs looked before either had made a file, so the later
  one's `.json` and `.txt` replaced the earlier one's while the cost log
  kept both lines. Seen with two headless interfaces started by a script
  (see "A headless interface"). Now the name is taken by creating the
  `.txt` with `O_CREAT | O_EXCL`, which only one run can do; `Transcript`
  then appends to that empty file.
- An interrupted call is costed from what had streamed (an estimate).

## Meta tools and child runs

- `manage_instructions` (in `meta.py`): `create` takes model settings it is not
  given from the calling run, and writes no `skill_modes` unless asked (a map
  switches off every skill it does not name). Keys of other programs in an
  entry are preserved.
- `manage_skills` (in `skills.py`) works on the run's `SkillStore`. Saving
  writes global modes only, never a run's session modes, and only the skills
  this run changed.
- `upgrade_model` (`Agent.do_upgrade_model`): once per run, to the
  instruction's `upgrade_target` or the default `claude-fable-5-2` at Max. The
  cost log gets `upgraded-from=<model>@call<N>` and a per-model split.
- `run_instruction` (`spawn.py`): a child is `python -m robot.main -l NAME
  --headless ...` in its own session. A child of a child cannot start
  children. A waited child reports through a result file; its questions go
  through a relay folder and are answered from `answers`, or put to the person
  at the parent's terminal. A child nobody waits for and nobody answers stops
  at its first question. Temp files are in `~/robot-data/tmp`.
- `show_window` (2026-11-27, at the owner's request, after MyAgent's
  parameter of that name): the child's output in a tmux session the person
  can switch to. MyAgent's `headless=false` is not there: a robot child is
  always headless.
  - The child is started exactly as before, by the parent, as its own
    process. Only its stdout goes to a file (`window_*.log` in the data
    folder's `tmp`) in place of nowhere, and a tmux session
    (`child-NAME-PID`, `spawn.window_session`) runs
    `scripts/child-window.sh`, which is `tail --pid` on that file. So the
    waiting, the timeout, the stopping, the memory rule and the count of the
    tree are untouched: tmux owns the viewer, not the child. The other way,
    the child started BY tmux, was not taken: it would be the tmux server's
    child, with the server's environment (no tree name, no depth) and
    nothing for the parent to wait on.
  - Which tmux (`spawn.window_server`): the one the run is in (`$TMUX` is
    set, so no `-L`), which puts the window beside the interface or chat
    the person is looking at; outside tmux the socket `robot-ui`. A check
    names a socket of its own in `ROBOT_CHILD_SOCKET`, which comes first: a
    check run outside tmux would otherwise put a session on the owner's
    `robot-ui`.
  - If that call has to START the tmux server, the server keeps the
    caller's environment for everything started there later. So
    `ROBOT_SPAWN_DEPTH` and `ROBOT_SPAWN_FAMILY` are taken out of it first:
    an interface started on that server afterwards must not count as part
    of some tree, or as a child that may not start children.
  - The session has `detach-on-destroy off`: somebody watching when it
    closes is taken to another session, not out of tmux (at the Pi's own
    screen under the autostart that would end the display). With a client
    attached at the end the script waits for Enter, at most 300 s; with
    none it closes at once.
  - The person is told the session's name by a `console.note` at the start
    (a waited child's report comes only at the end), and the tool's result
    names it for the model. A window that cannot be opened (no tmux, as on
    Windows) is said in the result and the child runs without one.
  - The window shows plain text, no dim lines: the child's stdout is a
    file, not a terminal.
  - Tests: `ChildWindows` (a stand-in for the session), `WindowNames`, and
    `RealWindows` (2 tests with a real tmux on a socket of their own,
    skipped on Windows).
  - The first version went to the Pi untried (the Pi could not be reached
    on 2026-11-27) and `RealWindows` failed there the next morning: tmux
    3.5a refused `set-option -t =NAME` with "no such session: =NAME", so
    the whole call counted as failed although the session had been made.
    That command's target is a pane, and `NAME:` is what it takes. The
    `=NAME` form is fine where a session is the target (`has-session`,
    `list-clients`).
  - Tried by hand on the Pi on 2026-11-28, on sockets of the check's own
    (`zz-try`, and `zz-outer` to give a watching client a terminal): the
    window showed the header and the file's lines; with nobody watching
    the session was gone once the process had ended; with a client
    attached it showed "The child run has ended. Press Enter to close this
    window.", and after Enter the session was gone and the client was on
    the other session of that tmux.
  - A paid check that morning, on Haiku, piped, with
    `ROBOT_CHILD_SOCKET=zz-kid`: a parent with Meta on called
    `run_instruction` with `wait` and `show_window` for a child that
    counted to five. The parent printed "Child run '...' can be watched in
    the tmux session 'child-ZZ-Window-Child-3816': tmux -L zz-kid attach -t
    ...", the session showed the child's banner, its reply and its cost
    lines while it ran, and afterwards the tmux server was gone and `tmp`
    was empty. 0.20 cents for the parent, 0.14 for the child.
  - That check's child was told to "count aloud" and used the `speak`
    tool: the count came out of the speakers, unplanned, with a run of the
    owner's listed in `~/robot-data/runs`. A check's instruction must say
    "use no tools" in so many words BEFORE anything that sounds like
    speaking, or block `speak` and `microphone_listen` in its entry
    (`blocked_tools`).
  - A catch in such a check: `tail --pid` waits while the process is still
    in the kernel's list, and one that has ended but was not waited for by
    its parent still is. The real parent polls its child, so there it ends
    at once; a check that starts a `sleep` must wait for it too.
- How many children run at once is decided by free memory, up to a ceiling
  of 8 (since 2026-11-19, at the owner's request, so that the same code suits
  a Pi 5; until then it was two, fixed). `spawn._why_not_another` starts a child
  only while `MIN_FREE_MB` (110) is available: `CHILD_MB` (80) for the child
  and `SPARE_MB` (30) left over.
  - A child that has just been started holds almost nothing, and the kernel's
    figure does not know what it is about to take. So what each child still
    starting has yet to take (`CHILD_MB` less what it holds now, read from
    `/proc/<pid>/statm`) is taken off the available figure first. Without
    that, several children asked for in one turn would all be started: those
    calls run side by side on the thread pool. `_spawn_lock` makes them be
    judged one after the other.
  - Measured on the Pi on 2026-11-19: a run holds 5 MB at its start and 77 MB
    eleven seconds later; available memory falls by 57 MB, less than the 77,
    because the runs share what they load from the same files. Six children
    asked for at once with 261 MB available: two started, four were refused
    ("... will go to the 2 child runs still starting"), and a third was
    allowed once the two had loaded and 143 MB was left. With a real parent
    run beside them the Pi Zero still comes to two, as before.
  - The available figure is what can be had without pushing anything into
    swap, and the swap here is compressed memory (see "Target device").
    What idle programs would give up to it is not counted until the kernel
    has moved it. So the rule is on the careful side, and the same programs
    can leave less before a squeeze than after one: 120 MB was available
    with two idle interfaces open and 141 to 147 MB with three (2026-11-19,
    see "Several screens, several interfaces").
  - On top of that there is a ceiling, `MAX_CHILDREN` = 8 alive at once,
    which the owner set on 2026-11-19: every child is a paid run, and with
    gigabytes free memory alone would allow dozens. It is checked first and
    has a refusal of its own. On the Pi Zero memory stops a run long before
    it.
  - The 8 is for the WHOLE TREE, at the owner's word: the first run's
    children and the children those start (`MAX_DEPTH` lets a child start
    children, and those none), counted together. The old limit of two was
    per program. The memory allowance for children still starting is for the
    whole tree as well.
  - How the runs of a tree see each other. The first run makes up a name
    (`spawn.family()`); every child gets it in `ROBOT_SPAWN_FAMILY` and
    hands it on. `family_members()` then reads the kernel's list: a process
    counts when its command line starts with `CHILD_COMMAND` and its
    environment carries the tree's name. Nothing is kept in files, so a run
    that is killed drops out of the count by itself. The shell commands a
    child starts inherit the name, which is why the command is looked at
    too. The first run is not a member: nobody handed it a name.
  - Two programs of a tree can be starting a child at the same moment (a
    child and its parent). `_one_start_at_a_time` therefore holds, besides
    the lock between threads, an exclusive hold (`flock`) on the data
    folder's `tmp` while a start is judged and made. A hold that cannot be
    had in ten seconds is done without. Python opens that folder so that a
    child does not inherit the hold.
  - Off Linux none of this can be read, and a program counts its own
    children, as before. `tests/test_spawn.py` builds made-up `/proc` trees
    for Windows, and on the Pi a real tree: its stand-in child `Family`
    starts children of its own (3 tests, skipped on Windows).
  - Where the free memory cannot be read (anywhere but Linux: the PCs'
    tests), `FALLBACK_MAX_CHILDREN` (2) applies.
  - The tool's description in `meta.py` said "at most two can run at the same
    time". It now says that the number depends on the memory that is free and
    is never more than 8 in all, the children of child runs included; the 8
    is taken from `spawn.MAX_CHILDREN`, so the two cannot drift apart.
