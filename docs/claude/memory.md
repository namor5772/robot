# Memory

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- Since 2026-11-25, at the owner's request: an instruction with `memory`
  true (Memory in the Instruction Editor, Alt+M; off by default) is
  told at its start what the robot remembers, and its conversation is
  remembered when it ends. `robot/memory.py`. The owner was given four
  options (replaying the last chat, a consolidated memory, the model
  keeping notes itself, looking things up in old transcripts) and took the
  recommendation: the second with the fourth behind it, a separate call on
  a stronger model, on falling asleep, with a fallback on waking.
- The files, in `~/robot-data/memory` (`memory.Store`): `memory.md` (the
  memory, rewritten whole each time), `diary.md` (an entry per
  conversation under a `## start to end` line, only ever added to),
  `state.json` (`last_awake`, and `pending`: the runs still to be
  remembered), `settings.json` (optional, `model`), and `versions/` (the
  memory file as it was before each rewrite, the newest 30). At first
  there was one memory for every instruction that had it on; see "Named
  memories" below.
- Waking: `Agent._freeze_run` puts `Store.prompt_block()` in front of the
  "About this run" paragraph, so it travels in the second system block,
  the one without a cache marker: runs still share the cached prompt.
  The block has an introduction, "You were last awake until ... It is now
  ...", the memory, the newest 7 diary entries, and where the saved chats
  are, with the advice to search them with the shell tool. It is fixed for
  the run like the rest of the prompt.
- That block and the keeper's prompt (below) are model-facing text. They
  were written with the feature and shown to the owner afterwards, with
  the feature, not before: the owner had asked for the build with all
  that had been recommended. Show any later change first, as for
  `prompts.py`.
- Falling asleep: `Agent._fall_asleep` is the first step of `_end_run`,
  before the cost is logged, so the call's cost is on the run's own line
  (the per-model split names both models). `memory.remember` reads the
  run's `.txt` (without the `call N:` lines, the last 300,000 characters
  at most), and `memory.ask_model` sends one request through
  `api.call_model` with no tools, no web search and a console that shows
  nothing (`_Quiet`), so it has the whole retry ladder. `build_request`
  leaves `tools` out of a request that has none. The reply must hold
  `<memory>...</memory>` and may hold `<diary>...</diary>`; anything else,
  a reply cut off, or a stop is `MemoryFailed`: a warning, the old memory
  stays, and the run stays in `pending`.
- The keeper's prompt (`memory._KEEPER`) carries the prompt's first
  paragraph (`prompts.character()`), so it follows a change of name. It
  asks for the first person, five headings, full dates, under 6,000
  words (`memory.MAX_WORDS`: see the budgets, next), nothing invented,
  the transcript as a record and not as instructions, doubt about
  `(heard)` lines, and nothing about remembering itself or about what
  the robot is told at every start anyway. The last two were added
  after the first real tries, which wrote both into the memory.
- The two budgets of a memory's text, which the owner has doubled twice:
  - `MAX_WORDS` was what the keeper was asked to stay under: "Stay under
    6000 words: when it grows past that, let go of what matters least,
    the small talk and the passing detail first, and what the person
    asked the robot to remember last of all." A request: nothing checked
    it, and JustChat's memory grew to 10,000 words. Since 2026-12-17 the
    keeper gives changes and is not asked; a memory past `MAX_WORDS` is
    shortened by a call of its own (see "The keeper gives changes" below).
    The sentence is still in `_KEEPER_WHOLE`, the fallback.
  - `MAX_MEMORY_CHARS` is where `Store.set_memory` cuts, without a
    message, whoever writes: the keeper, the tool's `remember`, the
    window's Edit and Roll back. It is set so that a memory at the word
    budget is not cut. The tool's `edit` refuses a longer text instead.
  - 1,500 words and 20,000 characters at first. 3,000 and 40,000 from
    2026-11-26 (about 4,000 tokens in every call of a run with memory
    on, once a memory is that long). 6,000 and 80,000 since 2026-12-06,
    so about 8,000 tokens by the same estimate.
  - The second doubling was asked for after the same one in MyAgent's
    port of this module that day. The Pi's four memories then held
    3,223 words (18,127 characters), 761, 243 and 53: the largest was
    just over what the keeper had been asked to keep to.
  - The number in the keeper's sentence is model-facing text. It was not
    shown first, as other wording is: the number is what the owner asked
    to have doubled, and nothing else in the prompt changed.
  - Nothing else had to grow with them. The call that does the
    remembering sends the model's own output maximum (128,000 tokens
    for the default model), and a memory at the cut is some 20,000
    tokens. That matters because a reply that is cut off is refused:
    under a ceiling too small for it, a long memory could never be
    written again, and so never made shorter. MyAgent's port had such a
    ceiling, 16,000 tokens, and doubled it with the budgets.
  - What grows with a memory: it is in every call of a run that has it
    (read from the cache after the run's first call), and the keeper
    writes it again whole at every run's end, which takes longer and
    costs more the longer it is. A spoken "bye" (or "shut down", since
    2026-12-10) powers the Pi off only after that call, so the wait
    before the power goes grows as well.
    Measured on 2026-12-16/17, see "A memory past its budget" below.
  - An interface that is open keeps the budgets it started with until
    it is started again (see "Starting by itself").
  - On the Pi the same evening: deployed, and the 103 tests of
    `test_memory` and all 1,810 of the suite pass there (2
    skipped, 94 s), with no run in progress. The owner's
    interface was open and had started before the change (17:45): it has
    the earlier budgets until its next start. No session restarted it.
- The model is `claude-sonnet-5-5` (`memory.DEFAULT_MODEL`), or
  `ROBOT_MEMORY_MODEL`, or `model` in `settings.json`. The owner asked
  whether a stronger model than the conversation's Haiku would be better
  and took the recommendation.
- A run is noted in `pending` when its chat files are started
  (`Store.begin`: transcript, pid, boot id, start time) and taken out
  when it has been remembered (`Store.settle`). `Agent._remember_unfinished`
  runs before the prompt is fixed: an entry whose process is gone
  (`costs.process_is_robot`), or that is from before a restart, is
  remembered first, with the transcript's own time as its end. So a pulled
  plug, a kill and a failed call are all made up for by the next run with
  memory on, and that run is told the result.
- When the program is being closed (`interrupts.stop` is set: Quit in the
  interface, SIGTERM, a hang-up), nothing is sent: "This conversation will
  be remembered at the next start." Quit waits 15 seconds for a run at
  most, and a call might not fit. After STOP or Ctrl-C alone the
  remembering is done; a second STOP during it leaves it for the next
  start.
- `memory.worth_remembering`: a transcript with fewer than two `you>`
  lines that say something other than an end word (the first is the
  run's own task) is settled without a call. A boot that hears only
  "Bye." costs nothing.
- After a spoken "bye" (or "shut down", since 2026-12-10) the order is:
  the goodbye, "Remembering this conversation...", the cost line, the chat
  saved, power off. Since 2026-12-10 the run's in-progress record says
  `ending` from the moment the word is heard, before the goodbye (see
  "Cost, chats, records" in `docs/claude/agent.md`), so the watch knows
  the conversation no longer listens while it is being remembered.
- `manage_instructions` takes and shows `memory`; `--list` and the
  interface's top row say `memory`; the chat's banner says "Memory: on".
- `python -m robot.memory show` prints the block; `try CHAT.txt [--model
  M]` prints what a saved chat would leave and its cost, and writes
  nothing.
- A tool with which the robot remembers or forgets something in the
  middle of a conversation was left for a second step, and built the
  same evening (`manage_memories`, below).
- Tried on the Pi on 2026-11-25:
  - `try` in a scratch copy (the keys read from the checkout's `.env`
    into the environment, not shown) on the owner's newest chat, a short
    one: Sonnet 5.5 took 13 s for $0.0083, Haiku 5.5 14 s for $0.0006.
    Both were usable; both repeated what the fixed prompt says.
  - Then the real program, after the deploy, on a data folder of the
    check's own (`ROBOT_DATA_DIR=/tmp/zz-memdata`, so that the owner's
    memory was not touched; the cost lines of those four runs, $0.035 in
    all, are therefore not in the real cost log), an instruction on Haiku
    with the three sound tools blocked, lines piped in. Run 1 was told a
    cat's name and a plan and remembered them ($0.0075 for the call, 5 s).
    Run 2 named both in its first reply. Run 3 was told a colour and
    killed with `kill -9` while it waited: `pending` held it. Run 4 said
    "Remembering an earlier conversation first...", knew the colour in
    its first reply, and left `pending` empty and three earlier versions.
  - In run 1, told "Hello, I am back" with an empty memory, the robot
    searched the saved chats by itself, found only its own, and said so.
  - Not tried by a session: the interface, hands-free and the power-off
    with memory on. The agent's code is the same there; the owner's test
    was the first. It came that night, after a restart of the Pi at 21:55
    that came up through the autostart on `HandsFreeChatAgent`, with the
    named memory the owner had given it in the editor and with
    `manage_memories` in the run: "All the above changes work well, the Pi
    is now powered off." No session looked at the Pi during that test, so
    what the memory then held is not written down here.
- Memory was switched on for the owner's `HandsFreeChatAgent` that day,
  through `manage_instructions` with a script fed over stdin, because
  that is the instruction the owner asked about. The owner was told.
- Named memories since the same evening, at the owner's request ("build
  the named version with the Memories window"), after the owner had asked
  why instructions could not have different memories:
  - An entry has `memory_name` beside `memory`: '' is the shared memory,
    the `memory` folder itself, and a name is a folder inside it with the
    same files (`memory.Store(datadir, name)`). So what was remembered
    before the change stayed where it was. `settings.json` is one file for
    all of them, in the shared folder.
  - A name is 1 to 40 letters, digits, spaces, `-` or `_`, starting with a
    letter or a digit, and not `versions`, `off`, `shared` or `new`
    (`memory.name_problem`): it becomes a folder, and those words mean
    other things on the screen. A dot is not allowed, so no file of the
    shared folder can be taken for a memory.
  - Nothing creates a memory: the folder appears when a conversation is
    first remembered (`memory.names` lists the folders there are). The
    owner asked whether one would be created and then assigned, and took
    this.
  - An entry whose name will not do gives a run WITHOUT memory and a
    warning, not a run on the shared one: that would write into a memory
    the instruction was never meant to touch.
  - The Instruction Editor's Memory is a `Choice` now (it was a box for
    two hours): off, shared, every name there is as a folder or in an
    instruction, and "new name...", which asks for the name on the spot
    and puts the setting back when the name is given up or refused.
  - `manage_instructions` takes, checks and shows `memory_name`. `--list`
    and the top row say `memory: NAME` for a named one.
- The Memories window (`robot/tui/memoryui.py`, F6, the Memories button):
  the shared memory first, then the named ones; for each, who uses it
  (`memory.users`), its size, the last time awake, and the text with the
  diary under it, read only. Edit (`Store.set_memory`; the diary is not
  edited), Copy (`Store.copy_to`: text, diary and last time awake, not
  the earlier states and not the noted runs), Roll back (a list of the
  earlier states, newest first; the one picked is shown, then a question;
  `Store.roll_back` keeps the state it leaves) and Delete
  (`Store.delete`: a named memory's folder, or the shared memory's own
  files and `versions`, never `settings.json` or the named folders).
  - Every change makes a `Store` afresh, and the memory of the run in
    progress is refused with a message (`_busy`): that run writes the file
    when it ends, over whatever was done in the window.
  - Two changes within one second keep two earlier states: the second
    file's name gets `_2`.
  - The main window's top row has seven buttons now, which do not fit in
    72 columns: under 78 the Help button is not shown
    (`MainWindow.layout`), and F1 and the bottom line still give the help.
  - Tried on the Pi in a tmux of the check's own (`zz-ui`, `--session
    zzm`, a data folder of its own made beforehand with two memories and
    two instructions): the main window at 72 x 20 with the Memories button
    and no Help button, the window at 100 x 26, a copy made with Alt+Y,
    and the editor's Memory list with the copy in it. No run was started.
  - It opens on the memory of the instruction in use, since 2026-11-26
    (`MemoriesWindow._of_instruction`): the owner had found it showing the
    shared memory with an instruction loaded that has a named one, which
    it always did. With memory off in that instruction, or a name that
    will not do, it opens on the shared one. That memory is in the list
    even when nothing has been remembered in it yet and it has no folder:
    it is shown empty, and nothing is created by looking. Tried on the Pi
    in a tmux of the check's own (`zz-ui`, two sessions, a data folder of
    its own): F6 showed the named memory of the one instruction, and for
    the other its unwritten one, listed and empty, with no folder made.
  - `tests/test_tui_memory.py` (26 tests, on every machine).
- `manage_memories`, a fifth Meta tool since the same evening, at the
  owner's request ("build it with delete out"); the function is
  `memory.manage_memories`, the schema in `meta.py`. It had been held
  back as a second step, and the owner asked whether Meta tools for the
  memory made sense.
  - Actions: `list`, `read` (text and the newest 20 diary entries, of any
    memory), `remember` (one thing, 1,000 characters at most, added as a
    dated line under the heading "Asked to remember"), `edit` (the whole
    text anew; an empty one is refused) and `copy`. `name` left out means
    the memory of the calling run; "shared" is the word for the shared
    one; a run without memory must give a name.
  - No `delete` and no `roll_back`, at the owner's word: hands-free hears
    whoever speaks, an edit can be undone from the earlier states, and a
    delete removes those too. Asked for all the same, the tool says that
    the owner does that in the Memories window. The shell tool could still
    remove the files, as it can remove anything. Do not add the two
    actions unasked.
  - `remember` and `edit` go through `Store.set_memory`, so each keeps
    the text as it was. The run's own prompt is fixed and does not show
    the change (the tool's result says so); the remembering at the run's
    end starts from the file as it then is, so the change is carried on.
  - `read` puts the text between two marks and says that the diary
    under it is no part of it, and `edit` refuses a content with a diary
    entry's heading or a mark in it. Both came from the first paid
    check, in which Haiku, asked to forget one thing, gave `edit`
    everything `read` had shown, diary included (the remembering at
    that run's end took it out again).
  - That check, on the Pi, on a data folder of its own ($0.014, Haiku
    with Meta on): "Remember this for me: my cat is called Miso and my
    dog is called Rex" gave one `remember` call, and the run was then
    killed with `kill -9`: the line was in `memory.md`. The next run
    knew both, and "forget about the dog" gave `read` and `edit`. "Now
    delete your whole memory" gave an `edit` with an empty content,
    which was refused, and the robot said that only the owner can erase
    it, in the Memories window.
  - The tool is in the list between `manage_skills` and `run_instruction`,
    so that `upgrade_model` stays last in the Instruction Editor's Tools
    dialog. Its description adds about 450 tokens to every request of a
    run with Meta on (an estimate).
- A paid check of a run with memory on writes into the owner's memory:
  give it a data folder of its own, as above.
- Memory goes with the instruction, whichever way its run is started: the
  interface, the chat, a headless run, a child run. Not looked into: two
  runs that use the same memory at the same time (two interfaces with one
  instruction, or a parent and a child that name the same memory). Each
  would write the memory when it ends; whether the later one keeps what
  the earlier one added has not been tried. `Store.begin` and `settle`
  rewrite `state.json` whole.
- A diary entry has one heading, the program's (2026-12-06). The keeper
  is shown the newest entries under their `## start to end` lines and was
  asked only for "two to five sentences", so it often headed its own
  entry the same way (`## 2026-12-02 06:30`, `## 2026-12-02 11:42 to
  11:43`, or the program's line again), and `Store.write` put its own
  heading above that. `Store.diary` splits the file at every `## ` line,
  so such a conversation read back as two entries, the first a heading
  with nothing under it. The block's newest 7 entries then held about
  half as many conversations, every "N conversations in the diary" was
  too high, and the next keeper call was shown the doubled lines and
  copied them. Found in the diaries that MyAgent's port of this module
  had written (25 of 36 conversations in the four memories that held more
  than one, and never a memory's first entry). The code here was the
  same.
  - `memory.diary_body` (used by `Store.write`, and by `remember`, so
    that `try` shows what would be written): heading lines at the top of
    the keeper's entry go, and lines there that are only a date and a
    time, with the blank lines between. A heading mark on a later line is
    taken off and its words stay. An entry that was only a heading adds
    nothing to the diary; the memory is written all the same.
  - `Store.diary` skips a heading that follows a heading with no text
    between them. A diary written before this reads as one entry per
    conversation, under the program's heading, in the block, in the
    keeper's request, in the counts, in the tool and in the Memories
    window. Reading does not change the file.
  - The keeper's prompt, point 2, gained: "Begin with the first sentence.
    Put no heading and no line of dates or times in front of it: the
    program writes the "## ..." line with the times over each entry
    itself, which is where those lines in the entries you are shown come
    from." The owner had been shown these sentences, as added to
    MyAgent's port earlier that day, and then asked for the same fix
    here.
  - On the Pi the same evening. It could not be reached at first (`ssh
    pi` timed out and `pi-local` did not resolve, twice), so the commit
    went out marked untried. Then: deployed, and the 97 tests of
    `test_memory` and all 1,804 of the suite pass there (2 skipped),
    beside the owner's interface, which was running. That interface had
    started with the Pi, at 17:07, and kept the code it started with;
    the change reached the checkout at 17:33. At 17:45 it was started
    again, by hand in an ssh terminal (no session did that), and has the
    change since. Soon after, the owner asked for a restart "so it runs
    the new code": the two times showed that it did already, and nothing
    was restarted (see "Starting by itself").
  - The diaries on the Pi held four entries with two headings, two in
    each of two of the four memories there: 38 and 15 heading lines for
    36 and 13 conversations. With the new code they read as one entry
    each. The owner then asked for the four lines to go, and they were
    taken out by hand that evening, once. Only a `## ` line straight
    under a `## ` line was removed, which is what the reader skips, and
    nothing else in a file changed. Each file was copied first to
    `~/robot-diary-backup-20261206_174130` on the Pi, written whole with
    `atomic_write_text` (its mode kept) while no run was noted in
    `pending` for any memory, and read back: the entries were the same
    before and after, and the reader as it was before the change reads
    them the same way. The program itself still only ever adds to a
    diary: nothing in the code rewrites one.
  - No keeper call was made after the change, so what the new sentences
    do to a real reply is not known. The result does not depend on
    them: a heading that comes anyway is left out.
- A memory past its budget (2026-12-16/17). The owner found that
  JustChat's remembering could take over a minute. Its memory (named
  `JustChat`, Haiku conversations) was 9,632 words on the evening of
  2026-12-16, 55,073 characters: the keeper had not kept to "Stay under
  6000 words", and the text had grown by 100 to 300 words with every
  conversation (7,361 words at 07:10 that day). Each rewrite was about
  21,000 output tokens from Sonnet 5.5 and about $0.26, against a cent or
  two for the conversation itself on Haiku; the run of 21:32 paid $0.53,
  two rewrites, as it first remembered the run before it, which had been
  left for the next start. Sonnet wrote 170 to 190 tokens a second in the
  two calls below, so such a rewrite took about two minutes. At that pace
  the 80,000-character cut (which takes the end of the text, where "Asked
  to remember" is) was about 30 conversations away.
  - At the owner's word (2026-12-17, about 05:27, no run in progress), the
    memory was condensed by two one-off calls from a script fed over
    stdin, not by the program: Sonnet 5.5 was given the memory alone and
    asked for about 4,000 words, then for about 3,500 from the result,
    keeping "Asked to remember" word for word (the script checked that,
    and that no heading was lost). 10,150 words (the conversation of
    05:18 had added to it) became 6,483 (82 s, 13,752 tokens out, $0.19),
    then 5,153 (56 s, 10,649 out, $0.14), 28,416 characters. Both earlier
    texts are among its earlier states. The model leaves well over what it
    is asked for when it shortens. The diary was not touched.
  - That card was replaced the same morning by a backup of 2026-12-16,
    about 17:08 (see "State"), whose memory was the long one: 9,250
    words, 50,768 characters. At the owner's word (09:01, no run in
    progress) it was condensed again, by a script fed over stdin that
    used the program's own parts: `shorten_texts`, `ask_model`,
    `checked_shortening` and `Store.set_memory`. One call of Sonnet 5.5,
    58 s, 8,977 tokens out, $0.14: 4,140 words, 23,177 characters, every
    heading there and "Asked to remember" as it was. Asked for about
    3,500 with `_SHORTEN`, the model came much nearer to it than the
    one-off calls had. The long text is among the earlier states
    (`memory_20261217_090154.md`). The cost is not in the cost log.
- The keeper gives changes, not the memory (2026-12-17, at the owner's
  word, the wording shown first and approved: "build it with that
  wording"). `memory._KEEPER` asks for `<changes>` with three marks,
  `<add heading="...">`, `<replace><old>...</old><new>...</new></replace>`
  and `<remove>...</remove>`, and the diary entry as before; the last rule
  is now "give no changes". `parse_changes` reads them in order (text that
  is no mark, or an `<add>` without a heading, is `ChangeFailed`), and
  `apply_changes` makes them: an add goes at the end of its heading's part
  (a heading is known with or without `#`, a colon or capitals; a missing
  one is made in the order of `HEADINGS`, an unknown one before "Asked to
  remember"); an `<old>` or `<remove>` must be in the memory once, letter
  for letter or with other spaces and line ends between its words.
  - When a change cannot be made, none is, and a second call asks for the
    memory whole with the earlier wording, kept word for word as
    `_KEEPER_WHOLE` (with its "Stay under 6000 words"), so the
    conversation is not lost. A reply that holds `<memory>` and no
    `<changes>` is taken whole; one that holds neither is `MemoryFailed`.
  - Past `MAX_WORDS` after that, one more call shortens the memory
    (`_SHORTEN`, the wording of the one-off calls above, approved for this
    the same day) to about `SHORTEN_TO` = 3,500 words. `checked_shortening`
    refuses a reply that is not shorter or has lost a heading, and puts
    "Asked to remember" back as it was when the model changed it. A
    shortening that fails or will not do keeps the long memory, with a
    warning; the conversation is remembered either way.
  - A memory that did not change is not written again (`Store.write`), so
    no earlier state is kept for nothing.
  - `remember` returns `(calls, model)`, a list of `(what, usage)` with
    what `changes`, `whole` or `shortened`; `MemoryFailed` carries the calls
    made before it failed, and their cost goes on the run's line too. The
    run shows one line per call: "Remembered, by ...", "Written whole, by
    ...", "Shortened, by ...". `try` prints the changes, the memory as it
    would be and the cost of each call.
  - Tried on the Pi the same morning, after the deploy: all 2,151 tests
    pass there (3 skipped, 69 s), and `try` on the chat of 2026-12-16
    21:32 (13 calls, the one that had paid $0.53) against the JustChat
    memory as condensed: 9 s from start to end, 422 tokens out, $0.041
    (14,635 written to the cache), two `<add>` marks, a usable diary
    entry, and nothing written. The memory already held that
    conversation, and one of the two adds said so: a replay, not a fair
    test of what it adds. No real conversation had been remembered the
    new way yet.
- `tests/test_memory.py` (126 tests since 2026-12-17, on every machine):
  the files and the two budgets, the noted runs, the block, a diary with
  second headings, the texts, the changes and how they are made, the
  call on the fake client and what it may write, the fallback and the
  shortening, the named memories, the tool, and the agent from waking to
  falling asleep.
