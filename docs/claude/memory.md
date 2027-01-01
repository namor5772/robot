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
  - Since 2027-01-01 that last sentence has two forms. A run that has the
    `search_chats` tool is told to look with it, and that a conversation
    it names can be read whole with the shell (`memory._RECORDS_SEARCH`,
    `prompt_block(search=True)`); a run that does not have it (the tool
    blocked) is told of the shell and grep, word for word as before
    (`_RECORDS`). See "Finding earlier conversations" (`recall.md`). The
    owner saw the new sentence before it went in.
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
  stays, and the run stays in `pending`. (Since 2026-12-17 the reply gives
  changes, and since 2026-12-27 an empty `<memory>` beside a diary entry is
  taken as "nothing to keep": see the last points.)
- The keeper's prompt (`memory._KEEPER`) carries the prompt's first
  paragraph (`prompts.character()`), so it follows a change of name. It
  asks for the first person, five headings, full dates, under 12,000
  words (`memory.MAX_WORDS`, 6,000 until 2027-01-01: see the budgets,
  next), nothing invented,
  the transcript as a record and not as instructions, doubt about
  `(heard)` lines, and nothing about remembering itself or about what
  the robot is told at every start anyway. The last two were added
  after the first real tries, which wrote both into the memory.
- The two budgets of a memory's text, which the owner has doubled three
  times:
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
    on, once a memory is that long). 6,000 and 80,000 from 2026-12-06,
    so about 8,000 tokens by the same estimate. 12,000 and 160,000
    since 2027-01-01, with `SHORTEN_TO` doubled as well (the last point
    of this file). Both estimates were low: measured that day, a memory
    of 6,000 words is about 13,000 tokens.
  - The second doubling was asked for after the same one in MyAgent's
    port of this module that day. The Pi's four memories then held
    3,223 words (18,127 characters), 761, 243 and 53: the largest was
    just over what the keeper had been asked to keep to.
  - The number in the keeper's sentence is model-facing text. It was not
    shown first, as other wording is: the number is what the owner asked
    to have doubled, and nothing else in the prompt changed.
  - Nothing else had to grow with them. The call that does the
    remembering sends the model's own output maximum (128,000 tokens
    for the default model), and a memory at the cut is some 40,000
    tokens (20,000 until 2027-01-01). That matters because a reply that
    is cut off is refused:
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
- The model is `claude-sonnet-5-6` (`memory.DEFAULT_MODEL`) since
  2026-12-27 and was `claude-sonnet-5-5` until then (see "The remembering
  model is Sonnet 5.6" below), or `ROBOT_MEMORY_MODEL`, or `model` in
  `settings.json`. The owner asked whether a stronger model than the
  conversation's Haiku would be better and took the recommendation.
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
  start. The watch ended its conversations this way until 2027-01-01,
  so each was remembered at the start of the next, before its greeting.
  Since then the watch tells its conversation that nobody is there,
  which is no closing: it is remembered then and there (see "The
  watch", "What the watch ends is remembered then and there").
- `memory.worth_remembering`: a transcript with fewer than two `you>`
  lines that say something other than an end word (the first is the
  run's own task) is settled without a call. A boot that hears only
  "Bye." costs nothing.
- After a spoken "bye" (or "shut down", since 2026-12-10) the order is:
  the goodbye, "Remembering this conversation...", the cost line, the chat
  saved, power off. Since 2026-12-28 a line stands in front of the
  remembering, "The program is about to power the Pi off: you said bye.":
  the keeper reads the chat's file, and that file showed the power going
  nowhere (see "Hands-free", the goodbye, and the point of that day below).
  Since 2026-12-10 the run's in-progress record says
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
    `_KEEPER_WHOLE` (with its "Stay under 6000 words", 12000 since
    2027-01-01), so the conversation is not lost. A reply that holds `<memory>` and no
    `<changes>` is taken whole; one that holds neither is `MemoryFailed`.
  - Past `MAX_WORDS` after that, one more call shortens the memory
    (`_SHORTEN`, the wording of the one-off calls above, approved for this
    the same day) to about `SHORTEN_TO` = 3,500 words (7,000 since
    2027-01-01). `checked_shortening`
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
- The remembering model is Sonnet 5.6, and a reply with nothing to keep is
  taken (2026-12-27, at the owner's word: "change the remembering model to
  sonnet-5.6 and fix the reader analagously as suggested om the myAgent
  repo"). `memory.DEFAULT_MODEL` is `claude-sonnet-5-6`; it had been
  `claude-sonnet-5-5` from the start. A token costs the same on both ($2
  in and $10 out a million, $2.50 written to the cache, $0.10 read). The
  call is shaped as it was: no tools, adaptive thinking at `low` (Sonnet
  5.6 has no off switch, and thinks at `medium` where no level is named),
  the model's own output maximum. The Pi had no `ROBOT_MEMORY_MODEL` and
  no `settings.json`: the constant decides there.
  - What MyAgent had found that morning (its commit `bcb42f2`, its
    `docs/remembering-model-sonnet-5-6-2026-12-27.md`). Its port of this
    module asks for the memory whole, in this module's earlier wording,
    whose last rule is "If nothing in the conversation is worth keeping,
    return the old memory unchanged". For a memory that is still empty,
    Sonnet 5.6 keeps that to the letter and returns an EMPTY `<memory>`,
    7 times of 8 there; Sonnet 5.5 always wrote something (0 of 8).
    `parse_reply` took an empty `<memory>` for a failed call, so such a
    conversation stayed noted and was asked for again, and paid for, at
    every later start with that memory. Its notes said of this repo: the
    twin "has the same reader and needs this before its remembering model
    is moved".
  - How far that reached here. Since 2026-12-17 the keeper gives changes,
    and "nothing changes" is an empty `<changes>`, which was always read.
    The reader that fails is reached two ways only: a change that cannot
    be made (the memory is then asked for whole, with `_KEEPER_WHOLE`),
    and a reply with no `<changes>` in it. Neither had happened in use:
    the Pi's saved chats hold 55 conversations remembered since
    2026-12-17, with no "Written whole" and no failure (177 in all, and
    five failures, all on 2026-12-15 and 2026-12-16). So nothing was
    broken yet. It would have been the first quiet conversation in which
    a change of Sonnet 5.6's could not be made, on a memory still empty.
  - The fix, in three places. No word that a model is told changed.
    - `parse_reply`: an empty `<memory>` beside a diary entry is "nothing
      to keep" and comes back as ''. So does one that holds only the
      words the request shows in place of an empty memory
      (`EMPTY_MEMORY`), which must never become a memory's text. Still a
      failure: no `<memory>` at all, and neither a memory nor an entry.
    - `Store.write` writes the text only where it changed
      (`Store.would_change`) and says whether it did. An empty text is
      never written, whatever the memory holds: nothing can be emptied
      from there, and a new memory gets no empty `memory.md` (the code
      before made one). The same text again was left alone before; it is
      now compared the way the file reads back, so a text past the cut is
      not written a second time either.
    - `remember` takes '' as "leave the memory as it is", also where
      changes would take out everything the memory holds. The call whose
      reply left the text as it was is named `unchanged`, a fourth kind
      beside `changes`, `whole` and `shortened`, and the run's line for
      it is "Remembered, by claude-sonnet-5-6, nothing new for the
      memory: $...". The conversation is settled, its diary entry
      written and its cost on the run's line, like any other. `try`
      says "(nothing to keep: the memory stays as it is)". With nothing
      new the file is not touched at all: the text the run read at its
      start is not written back, so what another run added to the same
      memory while the call was being made stays. (A run that does
      change the memory still writes over such an addition: two runs on
      one memory at a time are as little looked into as before.)
  - Measured on the Pi that day, in a scratch copy, before the push: 29
    calls from a script fed over stdin, $0.44, in no cost log. The
    conversations were made up and in a data folder of the check's own,
    except the replays and the shortening, which read the owner's own
    files without changing them and printed numbers only.
    - Changes asked for, a thin talk (the time asked, a goodbye). On a
      memory still empty: no marks and a diary entry of 48 to 61 words,
      6 of 6, in 1.6 to 2.5 s. On a memory of 271 words: the same, 3 of
      3.
    - The memory asked for whole, the same talk, a memory still empty.
      Sonnet 5.6: an empty `<memory>` 3 times of 4, and 34 words once.
      Sonnet 5.5: never, 0 of 3 (68, 81 and 102 words, among them how
      the time is looked up, which the keeper is told not to keep). On
      the memory of 271 words, Sonnet 5.6 gave the old text back to the
      letter, 2 of 2.
    - A talk with something in it, memory still empty: two `<add>`
      marks, 3 of 3. A talk that corrects the memory: one `<replace>`,
      two `<remove>` and one `<add>`, 3 of 3, every `<old>` copied
      letter for letter.
    - Three of the owner's `JustChat` conversations of that morning,
      remembered again by `remember` with `keep` false, each from the
      memory as it stood then (its earlier state of that minute, 5,726
      to 5,958 words) and the diary up to then. The first request was
      the morning's to the token: 15,107 written to the cache both
      times. Every mark was made at the first call (three `<replace>`,
      then one `<add>`, then one `<add>`), in about 5 s, for $0.042 to
      $0.045. Sonnet 5.5 had cost $0.043 to $0.045 on the same three.
      Tokens out: 588 to 739, against 446 to 533 (thinking is in that
      count); in the first two the memory grew by 43 and 134 words where
      Sonnet 5.5 had added 40 and 192. The third is under "The
      shortening", below.
    - The real program, three typed conversations on Haiku with every
      tool blocked and one new memory between them, in a data folder of
      the check's own. Done three times: twice in the scratch copy (the
      second time with the code as it was pushed) and once with the
      deployed code ($0.0132, $0.0123 and $0.0112, the nine lines added
      to the owner's cost log). Run 1, thin: "Remembered, by
      claude-sonnet-5-6", a memory of 43 words (31 and 24 the other
      times). Run 2, told that a neighbour keeps bees and what his dog
      is called: 64 words (51, 44), one earlier state. Run 3, asked for
      the dog's name: answered from memory, then "Remembered, by
      claude-sonnet-5-6, nothing new for the memory: $0.0039 ..."
      ($0.0032, $0.0029), the text and its one earlier state as they
      were, three diary entries, nothing left noted. Each line of the
      cost log names both models.
    - The way that failed, with real replies: `remember` on a made-up
      thin talk and a memory still empty, the reading of the changes
      made to fail by the script, so that the memory was asked for
      whole. Nine tries beside the three sets of runs (about $0.05, in
      no log): an empty `<memory>` four times, which until that day left
      the run noted for the next start, and now settled it (calls
      `changes` and `unchanged`, no `memory.md`, one diary entry,
      nothing noted); a memory of 24 to 58 words five times, written.
      With the four calls above that is an empty memory 7 times of 13:
      what tips Sonnet 5.6 one way or the other was not found out, here
      or in MyAgent.
  - The shortening is what the new model changes most. Sonnet 5.5 had
    stopped doing what `_SHORTEN` asks ("Write it again at about 3500
    words"). From 2026-12-25 to 2026-12-27 the `JustChat` memory was
    shortened six times. One call was stopped. The other five wrote
    some 12,000 tokens each, for $0.150 to $0.158, and took 95 to 416
    words off: 6,052 to 6,293 words became 5,853 to 6,066, once still
    past the budget. So the memory stayed at the edge, and the next
    conversation or the one after paid for the same again. (A seventh
    since the keeper gives changes was on 2026-12-18: 6,111 words, 9,756
    tokens out, $0.131; what it left is no longer among the earlier
    states.)
    - Sonnet 5.6, in the third replay above: 6,092 words after its one
      `<add>`, shortened to 3,370 in 42 s for $0.108 (7,578 tokens
      out). And a real earlier state of 6,066 words by itself: 3,304
      words, 41 s, $0.108. Both times all six headings were there,
      "Asked to remember" was word for word (566 and 486 words), and
      `checked_shortening` took the reply.
    - What follows from it: the `JustChat` memory stood at 5,871 words
      that afternoon, so one of its next conversations has it shortened
      by about 2,500 words at once. That is what the wording of
      2026-12-17 asks for, and it had not happened since the condensing
      of that day. The text as it was is then among the earlier states
      (Roll back, in the Memories window) until 30 further changes have
      pushed it out. After that the shortening is due again only when
      the memory has grown by some 2,600 words.
  - Not changed, none having been asked for: the wording of the three
    requests, the two budgets and `SHORTEN_TO`, `ROBOT_MEMORY_MODEL` and
    `settings.json`. Seen and left at first: the remembering call marked
    its request for the cache like every call (`cache_system`,
    `cache_messages`), and in use hardly anything read that cache again
    before it lapsed (the next conversation's remembering sends another
    memory and another transcript). So the 15,000 tokens of a `JustChat`
    remembering were billed at $2.50 a million and not at $2, about
    $0.0075 of each call's $0.043. The owner had it taken out the same
    afternoon: the next point.
  - On the Pi after the deploy (14:43, the checkout at `1097a4c`): all
    2,554 tests pass there (4 skipped, 89 s), with no run in progress
    and no program of the robot running, so no interface was left on
    the code before; the next `JustChat` the watch starts has the new
    one. Then the third set of runs above, with the deployed code.
    Nothing of the checks is left: their folders in `/tmp` are gone,
    and no instruction, chat or memory of theirs is in the owner's data
    folder, only the nine lines in the cost log. In all the day's calls
    for this came to about $0.52: $0.44 for the 29, $0.047 for the 18
    beside the runs (in no cost log; the first six of them by the
    measure of the other twelve), and $0.037 in the cost log.
  - A copy of the `JustChat` memory's text as it stood at the deploy
    (5,871 words, as written at 10:32 that day) is on the Pi in
    `~/robot-memory-backup-20261227/JustChat/memory.md`. The session
    made it, unasked, because of the first shortening to come: the
    earlier states keep the text only until 30 further changes. It is
    the owner's to keep or to delete; nothing reads it.
  - Not seen yet when this was written: a conversation of the owner's
    remembered by Sonnet 5.6, and the first real shortening. Both show
    in the chat's own last lines ("Remembered, by ...", "The memory is
    N words, past 6000: shortening it...", "Shortened, by ...") and in
    `python -m robot.memory list`. (Both came at 15:27 the same day:
    the last part of the next point.)
  - MyAgent's files still say that the robot's twin does not have this
    (its `myagent/memory.py`, its write-up of that day). That repository
    was only read: its newer commits were fetched on the desktop, not
    merged.
- The remembering call asks for no cache (2026-12-27, later, at the
  owner's word: "remove the cache-write surcharge from the remembering
  call"). `memory.ask_model` passes `cache=False` to `api.call_model`,
  which hands it to `api.build_request` at every attempt: the system
  prompt goes as the same one block with no marker, and the message as it
  is. So the three kinds of call (the changes, the memory whole, the
  shortening) are billed as plain input, $2 a million on Sonnet 5.6, and
  not as cache writes at $2.50. Every other call of the program is marked
  as before.
  - Why the marks only cost here. A marker pays where a later call reads
    the same text back, at a twentieth of the price of input on this
    model. These calls carry another memory and another conversation
    every time, so the most a later one could read back was the keeper's
    own text in front, 1,049 tokens, and that only when two conversations
    ended within five minutes of each other. From the cost lines of the
    Pi's saved chats, 2026-12-17 to that day: 62 remembering calls had
    882,157 tokens written to the cache, a surcharge of $0.44; 6 of them
    read 1,049 tokens back, which saved $0.012.
  - What is given up, beside those six: a call that is sent again after
    an overload or a broken connection would have read its first try's
    text back, where that try had got far enough to write it; it now pays
    plain input twice. And a check that sends the same request several
    times in a minute is dearer than it was (the six calls beside the
    runs: $0.024, against $0.015 to $0.017).
  - On the Pi, in a scratch copy before the push: all 2,558 tests (4
    skipped), then the three typed conversations on Haiku again ($0.013,
    their lines added to the owner's cost log). Their remembering lines
    read "(in:1,404  out:85)", "(in:1,551  out:158)" and "(in:1,644
    out:100)", with no cache write, and the cost log's part for the model
    is the plain price to the last place
    (`claude-sonnet-5-6,0.003658,1404,85,0,0`). The first of them, a thin
    talk on a memory still empty, also showed the no-marks way with the
    real program: "nothing new for the memory", a diary entry, and no
    `memory.md` made.
  - And at the size that matters: the morning's `JustChat` conversation
    of 08:47 remembered again from the memory as it then stood (nothing
    written). The request, which had been 15,107 tokens written to the
    cache and 4 in, came back as "(in:15,111  out:699)" for $0.0372. The
    same call had cost $0.0452 an hour before with the marks, and $0.0430
    from Sonnet 5.5 that morning. The marks were $0.0076 of it. The
    shortening was not sent again: by the same sum it is $0.0065 less on
    its $0.108.
  - `tests/test_api.py` (3 more: the system block without a marker, a
    request with and without, every attempt of a call) and
    `tests/test_memory.py` (1 more, and one made stricter: none of the
    three kinds of call asks for the cache, while the run's own calls
    still do). All four fail on the code before.
  - On the Pi after the deploy (15:19, the checkout at `7538309`): all
    2,558 tests pass (4 skipped), run beside a `JustChat` conversation
    of the owner's that had started on the code before and kept it. Then
    the three typed conversations with the deployed code ($0.016, their
    lines in the owner's cost log): "Remembered, by claude-sonnet-5-6:
    $0.0060 this call ... (in:1,448  out:314)", "(in:1,573  out:164)",
    and for the third "nothing new for the memory: $0.0047 ... (in:1,724
    out:130)"; the cost log's parts read
    `claude-sonnet-5-6,0.006036,1448,314,0,0` and the like. The checks
    of this change came to about $0.12, of it $0.029 in six lines of the
    cost log, and nothing of them is left on the Pi.
  - Seen once in that check, in the six calls beside the runs: asked for
    the memory whole on an empty one, Sonnet 5.6 returned as its
    `<memory>` the six words the request shows in place of an empty
    memory: the old memory unchanged, to the letter. The reader took
    them for the empty memory they stand for (`EMPTY_MEMORY`). The code
    before that day would have written those words as the memory's
    text. MyAgent's port guards against this without having seen it. (Of
    the six such replies in this change's two checks, three were empty,
    one was this, and two held a small memory.)
  - The first conversation of the owner's that Sonnet 5.6 remembered,
    at 15:27 the same day, by the code of this change. A `JustChat`
    conversation of 197 lines had been ended by the watch at 15:22
    ("ended the chat: nobody for 1 min" in its log). The watch closes
    the program, and a program that is being closed sends nothing, so
    the chat ended "This conversation will be remembered at the next
    start". The owner came back into view at 15:27:45. The new
    `JustChat` remembered the earlier one first and shortened the
    memory, and its own first call came at 15:28:53: about a minute
    before the robot first spoke. From its record while it ran: Sonnet
    5.6, two calls, 33,731 tokens in and 11,523 out, none written to
    the cache, $0.1827 (with the marks, $0.1996). The memory went from
    5,871 words to 4,024, with all six headings. The text as it was is
    the earlier state `memory_20261227_152853.md`, which is also what
    the copy in `~/robot-memory-backup-20261227` holds.
    - One line under "Asked to remember" was reworded on the way (three
      words out, four in: something that had been so, put into the
      past). That is the changes' doing, which the keeper may:
      `checked_shortening` puts the section back as the shortening was
      given it, and only the shortening is asked to keep it word for
      word.
    - The lines "Remembered, by ..." and "Shortened, by ..." of a
      conversation that is made up for at a start are on the screen
      only. The new chat's file is started after them: it began at
      15:28:53 with the run's own first call, and the remembering's
      cost is in that run's total and in the part of its cost-log line
      that names the model.
- A sentence of a memory corrected by a session (2026-12-28, at the
  owner's word: "Correct the memory"). The `JustChat` memory held a
  resolve that worked against what the owner wanted, never to say "I'm
  powering myself off". What it was, where it came from, the sentences
  that took its place and what was tried are in "Hands-free", under the
  goodbye, in the point of that day. What holds for the next such
  correction:
  - It is written with `Store.set_memory`, by a script fed over stdin,
    as the Memories window's Edit writes: the text as it was is then
    among the earlier states, and Roll back undoes the correction. The
    sentence to go must be in the text exactly once, nothing else is
    written, and the diary stays as it is: it is a record. There were 30
    earlier states already, so the oldest (of 2026-12-25) went, as with
    any change.
  - Only while no run is in progress (`runs` empty, and no `robot.main`
    or `robot.tui` among the processes), which is when the window
    refuses: a run has the old text in its prompt for as long as it
    lasts, and a change written while its remembering call is under way
    is written over. With the watch on, a conversation can begin at any
    moment, so the script looks, writes and reads back in one go.
  - The wording is tried first on a copy, in a data folder of the
    check's own: for what the robot then says, and for what the keeper
    then writes (`remember` with `keep` false and the `character` of
    the instruction's named prompt, as `Agent._remember` passes it).
    The chat for that needs its heard messages in its file, as `you>
    (heard)` lines (`Console._after_heard`): a check's console that
    hands messages over without writing them leaves a file that
    `worth_remembering` turns down, and no call is made.
  - What it showed about the keeper: it judges what the robot said by
    the chat's file alone, and holds the robot to what the memory says
    it resolved. So a resolve that is wrong is kept up at every
    conversation's end and grows ("I slipped again"): a memory can teach
    itself a mistake, and only a correction of the text ends that. What
    the file does not show, the keeper cannot know: the same evening the
    program began to write the coming power-off into it, and with that
    line the keeper put the old text right by itself, twice of two.
  - A look at a memory prints the lines that are needed and no others:
    the text is the owner's, and personal. Its headings are plain lines
    with no `#` in front (`memory.HEADINGS`, and "Asked to remember"),
    and a part such as "Ending and power:" is one long line under
    "About me". A script of that day that was to print "the part up to
    the next heading" looked for `#` and so printed the whole text: into
    a file in the session's scratch folder, which was deleted, and into
    the session's own record on that PC. The owner was told.
- A second correction by a session (2026-12-29, at the owner's word,
  again "Correct the memory"): what the `JustChat` memory held about the
  watch's service. What was wrong, and what is so, is in "The watch",
  "The conversation with whoever comes into view", the point "In a unit
  of its own". What this one added to the points above:
  - A mistake stands in more places than the one that was noticed. The
    owner had been told of one sentence, of that evening. A search of
    the text for the topic's words (the service's name, "left-over",
    "arecord", "cleanup") found it in four of the 140 lines: a paragraph
    under "What we are in the middle of" on the microphone, one on the
    evening itself, and two entries under "Asked to remember", of
    2026-12-26 and 2026-12-29; a fifth line, under "Promises and plans",
    was a plan that followed from it. The entry of the 26th said that the watch's
    service "leaves arecord processes running after it stops" and "I
    stopped the stuck arecord processes at Roman's request"; the saved
    chat of that day has the command, `pgrep -a arecord; pkill -x
    arecord; ...`, and its output, in which the first `pgrep` lists
    nothing. So the memory had been teaching itself this for three days
    (the point on the keeper above).
  - A look for that: the saved chat's `.json` holds each tool call with
    what came back, which the `.txt` does not. Only the calls whose
    command names the topic were printed, with their results.
  - Seven places were changed in those four lines, by a script that
    stops unless each old sentence is in the text exactly once. Five
    sentences were replaced: each new one says what is so and that the
    old belief was a mistake, in the robot's own first person, and most
    say who found it ("Claude Code checked this on the Pi on 29 December
    2026"). One was given its outcome (the prompt was pasted into Claude
    Code, "which found nothing left behind and gave the watch's chats a
    unit of their own"). And one sentence was added that corrects
    nothing, to the paragraph on the evening: why the head had seemed
    not to follow. The wording is the session's, and the owner was shown
    it in the reply. The plan ("Ask Roman how Claude Code got on ...")
    was left, and so was the diary, whose entry of that evening is among
    the newest 7.
  - The seven, as written. In the paragraph on the microphone, for
    'robot-watch leaves arecord running when it stops; still unfixed on
    28 December 2026 (see "Asked to remember").': 'I used to think that
    robot-watch leaves arecord running when it stops, and that was a
    mistake: the arecord that the log named as "left-over" from
    robot-watch was my own recorder in a chat the watch had started, and
    nothing is left running once a chat has ended (Claude Code checked
    this on the Pi on 29 December 2026; see "robot-watch cleanup").'
    In the paragraph "robot-watch cleanup", for 'The trouble is that a
    chat it starts ... stays in the service's group, giving "left-over
    process" log lines.': 'The "left-over process" and "remains running"
    log lines were no fault, though I took them for one: a chat the
    watch starts (tmux, python robot.tui, my recorder or player) has to
    outlast the look that starts it, and the log listed it as that
    look's leftovers at every look. Nothing was left running after a
    chat had ended, and no leftover arecord kept the microphone busy.'
    There too, for "... and pressed enter; I don't yet know the
    result.": "... that evening. The result: Claude Code checked all of
    this on the Pi, did not make the watch stop its chat when a look
    ends (that would end every chat with its look), and changed one
    thing. Since then a chat the watch starts runs in a unit of its own,
    robot-chat-watch-HHMMSS.scope in Roman's own systemd (systemctl
    --user status 'robot-chat-*' shows it while it runs), so nothing of
    it is in robot-watch.service and those log lines no longer come.
    There is nothing left to fix here." And after its last sentence,
    the one added: "Why it had seemed not to, as Claude Code read it
    from the watch's log: the head turns only when my camera sees him
    more than about 3 degrees off the middle of the picture, and for
    nearly a minute my camera did not see him at all, so the head had
    nobody to follow until a look saw him again." In the entry of the
    26th, for "I stopped the stuck arecord processes at Roman's
    request.": "At Roman's request I looked for stuck arecord processes
    to stop, and none was running; I had remembered that wrongly as
    having stopped some. Corrected on 29 December 2026: the message was
    mistaken and needs no passing on any more. The arecord in the log
    was my own recorder in a running chat, and Claude Code found that
    the watch leaves nothing running once a chat has ended." In the
    entry of the 29th, for "I found why robot-watch kept stopping: ...
    and the chat it starts is left running in its group.": "I found that
    robot-watch does not keep stopping: it is a timer-driven service
    that runs a look about every 20 seconds and then ends, which is how
    it is meant to work. I took the chat it starts, which has to outlast
    the look, for something left behind that needed fixing, and that was
    a mistake." And its last sentence ends ", which found nothing left
    behind and gave the watch's chats a unit of their own (see
    "robot-watch cleanup")."
  - Tried first on a copy, in a data folder of the check's own (the
    memory with the sentences replaced, the diary, the instruction's
    named prompt, the instruction as `ZZ JustChat` with every tool
    blocked): four typed questions, piped in ("is it still leaving
    processes behind, and is there anything Claude Code still has to
    fix?", the recorder and the busy microphone, `inactive (dead)`, the
    head). All four answers were right, with the diary's entry saying
    the old thing beside them. The keeper then: "nothing new for the
    memory", the seven sentences word for word, a diary entry that it
    had "answered from what I already knew". $0.0325, three cents of it
    the keeper's call, its line appended to the owner's cost log.
  - A conversation of the owner's was in progress when the write was
    first tried (20:54): the script stopped. A loop on the PC then
    asked the Pi every 20 seconds and wrote at the first answer that
    had no run (20:57:52; `memory_20261229_205752.md` is the text as it
    was). The script is fed over stdin each time: `/tmp` on the Pi does
    not outlast a restart, and a spoken "bye" in that conversation
    would have been one.
  - What followed by itself. The watch had ended that conversation
    (nobody for a minute), so it was to be remembered at the next
    start; the watch started the next one at 20:58:46, and its keeper,
    working on the corrected text, wrote at 20:59:00: every corrected
    sentence still there, one sentence added about the head, from that
    conversation, and the plan gone. So a correction written between a
    conversation and its remembering is what the keeper then builds on,
    and it took the plan for done without being told.
- `tests/test_memory.py` (147 tests since 2026-12-27, 126 from
  2026-12-17, on every machine): the files and the two budgets, the
  noted runs, the block, a diary with second headings, the texts, the
  changes and how they are made, the call on the fake client and what it
  may write, the fallback and the shortening, the named memories, the
  tool, and the agent from waking to falling asleep. The 20 of
  2026-12-27: what `Store.write` writes and answers (an empty text, the
  same text, a text past the cut), the reader's two answers and what
  still fails, the model and the level the call asks of it, nothing to
  keep by each of the ways it can come (no marks, an empty memory in
  place of the changes, the memory asked for whole, the old text given
  back, changes that would empty the memory), what another run wrote
  meanwhile, a memory past its budget that nothing was added to, `try`,
  and a run whose next start asks for nothing again. 19 of them fail on
  the code before, and four older tests were changed with them. The
  twenty-first, later that day: none of its calls asks for the cache.
- The budgets doubled a third time (2027-01-01, at the owner's word:
  "start part 1", of a plan the owner had been shown). `MAX_WORDS` is
  12,000, `MAX_MEMORY_CHARS` 160,000 and `SHORTEN_TO` 7,000: each twice
  what it was.
  - Where it came from. In a conversation that morning
    (`JustChat_2027-01-01_065733`) the owner asked the robot how big its
    memory was and how it could be made larger. The robot read
    `memory.py` with its shell, named the three figures, and at the
    owner's asking wrote a prompt for Claude Code
    (`~/robot/docs/claude/memory-upgrade-prompt.md` on the Pi, an
    untracked file there, with a copy on its Desktop), which the owner
    pasted into a session. It asks for a plan first and has three
    parts: these budgets, a tool to search the old chats, and a
    comparison with what Anthropic offers. Only the first is in this
    change. Its three figures were right. The second was built later that
    day, and the third answered with nothing to build: both are in
    "Finding earlier conversations" (`recall.md`).
  - Why at once. The `JustChat` memory stood at 6,034 words, past the
    6,000 of that morning. The conversation of 07:37 had ended with "The
    memory is 6034 words, past 6000: shortening it..." and then "The
    memory could not be shortened: it was stopped. It is kept as it is."
    (13,861 tokens in and 1,238 out, $0.04, for a call that left
    nothing). So the shortening was due again at the end of the next
    conversation worth remembering, and by the figures of that morning
    it would have taken some 2,500 words. By these it is due at 12,000.
  - What stopped it, as far as the Pi's records say: not the watch. Its
    journal has no "ended the chat" in those minutes; the chat's file
    was last written at 07:41:07, and the next conversation began at
    07:41:30, started by something other than the watch (whose next
    start is in the journal at 07:42:28). A stop from the interface,
    then, by hand or by its closing. The owner was not asked.
  - What the code shows beside that, as it reads and not tried: the
    watch ends a conversation it started once nobody has been seen or
    heard for a minute, one that is only being remembered too
    (`watch.look` calls `end_chat` whatever `chat_ending` says; the
    SIGTERM sets `interrupts.stop`, and a call under way is stopped). A
    shortening took 42 s at the figures before (2026-12-27), and by the
    same count about a minute and a half at these: longer than that
    minute. So a memory past 12,000 words may have its shortening cut
    off, and paid for, more than once before one gets through. Left as
    it was in this change. Changed later the same day, at the owner's
    word, and shown on the Pi first: see "The watch", "The conversation
    with whoever comes into view", the point "One that is being
    remembered is left to finish".
  - Nothing else had to grow. The call still sends the model's own
    output maximum, 128,000 tokens, and a memory at the new cut is some
    40,000. The numbers in two of the three requests are model-facing
    text, filled in from the constants: "Stay under 12000 words" in
    `_KEEPER_WHOLE`, and "should be under 12000. Write it again at
    about 7000 words." in `_SHORTEN`. No other word changed, and the
    plan had told the owner so.
  - What grows. The earlier points reckoned a memory of 6,000 words at
    about 8,000 tokens. It is about 13,000: the shortening request of
    that morning was 13,861 tokens in, for the `JustChat` memory of
    6,034 words and a few hundred tokens of wording, and the made-up
    memories of the check below came to 13,608 and 26,618 tokens for
    34,835 and 69,458 characters (2.6 characters a token). So a memory
    of 12,000 words adds some 13,000 tokens to what one of 6,000
    takes. On Sonnet 5.6 that is 3.3 cents at a conversation's first
    call, 0.13 cents at every later one and 2.6 cents for the
    remembering: about 6 cents more for a short conversation and 12
    for one like that morning's (49 calls, $0.49), once the memory is
    full. The plan had told the owner 4 and 8, from the estimate; the
    owner was told the measured figures after the check.
  - `tests/test_memory.py`: eleven tests changed and none added (the
    two budgets and now `SHORTEN_TO`, the numbers in the two requests,
    two texts the limit before would have cut, the tool's refusal at
    160,001 characters, a comment, and four that build a memory past
    its budget, which now take the budget from the module). 2,657 tests
    on the desktop (193 skipped), as before.
  - Measured on the Pi after the deploy (08:33, the checkout at
    `a6a2d35`, with no run in progress and no interface running, so
    none was left on the figures before; the `JustChat` memory still at
    6,034 words). All 2,693 tests pass there (4 skipped, 92 s). Then a
    paid check from a script fed over stdin, in three data folders of
    its own under `/tmp` with made-up memories (random sentences about
    made-up people, under the memory's own headings), removed at its
    end: 13 calls, $0.43, in no cost log of the owner's.
    - A start is not slower. The real program (`python -m robot.main`,
      one task, every tool blocked, no input), from the start of the
      process to the first word of the reply, with a memory as long in
      characters as the owner's is at 6,000 words and as it would be
      at 12,000: on Sonnet 5.6 5.65 and 5.10 s against 5.37 and 5.17;
      on Haiku 5.5 5.45, 4.86 and 4.84 s against 5.11, 5.00 and 5.86.
      One size's runs differ among themselves by more than the two
      sizes do. Each run wrote its memory to the cache afresh (its
      first line was changed before every run) and read the shared
      prompt of 1,221 tokens back. Most of the five seconds is the
      program's own start.
    - A shortening at these figures, with the program's own parts
      (`shorten_texts`, `ask_model`, `checked_shortening`) on a made-up
      memory of 12,300 words. The request said "it is 12300 words and
      should be under 12000. Write it again at about 7000 words.", and
      the reply came whole after 71.7 s (`end_turn`, 23,304 tokens in
      and 13,102 out, $0.178). `checked_shortening` took it: all six
      headings, "Asked to remember" word for word. It held 3,772
      words, not 7,000. The made-up text repeats itself and is mostly
      what the request says to let go of first (past weather, single
      photos, times looked up), so this shows that a reply of that
      length arrives and is taken, and little about how near a real
      memory comes to the figure asked. With the owner's memory Sonnet
      5.6 came near it at 3,500 (2026-12-27). By that day's count
      (7,578 tokens out for 3,370 words, 42 s) a real shortening to
      7,000 words is about 15,700 tokens out: a minute and a half and
      about 21 cents, due when the memory has grown by some 5,000
      words, where it was 2,600.
    - Seen the same day: the owner's conversation of 12:28 was
      remembered in one call ("Remembered, by claude-sonnet-5-6", 17,751
      tokens in and 1,569 out, $0.051), with no shortening. The memory
      then held 6,096 words: past the 6,000 of the morning, and half of
      what it may hold now.
