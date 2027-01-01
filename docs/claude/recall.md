# Finding earlier conversations

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

## What it is

- `robot/recall.py`, since 2027-01-01, at the owner's word ("implement/finish
  all the plans you gave", of a plan shown first). It finds passages of
  earlier conversations in the data folder's `saved_chats`, from a question
  in plain words, by word and by meaning, and gives each back with the name
  and the date of its conversation.
- Where it came from. In a conversation that morning
  (`JustChat_2027-01-01_065733`) the owner asked the robot about other ways
  to remember than its memory, and the robot spoke of a search of its old
  chats "by meaning", with a small model on the Pi. At the owner's asking it
  wrote a prompt for Claude Code, whose second part this is (the first, the
  memory's budgets, is in "Memory"; the third, a comparison with what
  Anthropic offers, was answered in the plan and nothing came of it: the
  last section here). The memory that is told at every start stays as it
  is: this is for the details it does not hold.
- Until then a run with memory was told to search the chats' files "with
  the shell tool (grep, for example)" (`memory._RECORDS`). That finds a
  word, in every instruction's chats alike, and gives back lines.
- In two commits. The first has the module, its command line and its
  tests: nothing a run does changes with it. The second offers it to a
  run as the tool `search_chats` and has the memory's block name it. Both
  of those are text the model reads, and the plan had said that the owner
  would be shown them before they go in (see "The tool"). They were shown
  that same morning, whole, and the owner had both put in as they were:
  a change to either is shown first, like any change to the prompt. One
  phrase of the description followed the owner's word on the search space
  an hour later ("Only conversations held with this memory" became "Only
  conversations of this same instruction"), and they were told of it.

## How it works

- A chat's `.txt` is cut into passages (`recall.passages`): a few messages
  in a row, `you: ...` and `robot: ...`, of about 110 words
  (`PASSAGE_WORDS`). The run's own task, its first message, is left out: it
  is the same in every run of an instruction. So is what nobody said: the
  heading, the indented lines the program notes (`  call 3: ...`,
  `  Conversation ended.`), tool calls, warnings. A message is never cut
  between two passages unless it is over 220 words by itself; a short last
  message (45 words at most) is said again at the start of the next
  passage, so that an answer keeps its question.
- The index is one SQLite file, `recall/index.sqlite` in the data folder
  (`recall.Index`): the chats (name, instruction, start, size and time of
  the file), the passages with their numbers, and SQLite's full-text index
  of the passages (`FTS5`, tokenizer `porter unicode61`, so "firecracker"
  finds "firecrackers"). `refresh` takes in the chats that are new or have
  changed and drops those that are gone, by the file's size and time; it
  reads 847 chats in 0.6 s and finds nothing new in 0.05 s.
  - Two programs may use it at once (a search, and the one that indexes
    after a conversation): SQLite keeps its log beside the file (WAL), and
    `embed` writes each passage's numbers as soon as it has them, so
    neither holds the file for longer than one of them takes.
  - Everything in it was made from the chats. A file that SQLite calls
    damaged, which a power cut in the middle of a write to the card can
    leave, is put aside as `index.sqlite.damaged` (one is kept) and made
    anew from them (`damaged`, `Index.start_anew`), by the search or the
    indexing that came upon it. By word it is whole again at once. The
    numbers come back with the searches and the ends of conversations
    that follow, or at once with `python -m robot.recall index`.
  - It notes which model made its numbers, by the SHA-256 of that model's
    file (the table `facts`), because numbers of two models cannot be put
    side by side: with another model in `MODEL_FILES` they are dropped
    and made anew (`Index._one_model`).
- By word: the question's words, the commonest left out, any of them
  (`word_query`: each in quotes, joined by OR, so nothing in a question can
  mean anything to the index), ranked by SQLite's own measure (BM25).
- By meaning: the sentence model all-MiniLM-L6-v2, in the form its
  publisher quantised for ARM (23 MB), turns a passage and a question into
  384 numbers of length one each; the passages whose numbers lie nearest
  the question's are the nearest in meaning (`Embedder`, `Index.embed`).
  It runs on `onnxruntime` with `numpy`, which `requirements-yoloe.txt`
  installs for the watch's detector: no new package.
  - The model's word pieces are made in the module itself
    (`recall.WordPieces`): BERT's own rule for a model with small letters
    only, some sixty lines, so that no tokenizer package is needed. Its
    tests are the cases of BERT's own tests, and on the Pi the sentence
    "Hello, my dog is cute" gives the numbers that are known for it (101,
    7592, 1010, 2026, 3899, 2003, 10140, 102).
  - The model's two files are fetched once, `python -m robot.recall
    fetch`, into the data folder's `recall`: `model.onnx` (the publisher's
    `onnx/model_qint8_arm64.onnx`, 23,026,053 bytes) and `vocab.txt`
    (231,508 bytes), from one fixed state of the publisher's repository,
    each checked against its length and its SHA-256 (`MODEL_SOURCE`,
    `MODEL_FILES`). Seven seconds on the Pi.
  - Without the files, without the two packages, or with under 400 MB of
    memory free (`MIN_FREE_MB`: the 3 A+ has 415 in all), the search is by
    word alone, and its answer says so and why.
- The two lists (40 passages each) are merged by their places
  (`Index.search`: one over 60 plus the place, added up), so a passage that
  both ways find comes first. Of one conversation at most two passages are
  given, and five in all unless asked otherwise (ten at most).
- Which chats: each instruction has a search space of its own. A run finds
  the chats of its own instruction and no others, also where two
  instructions share one memory, as `SelfChatPI` and `HeadlessAgentTest2`
  do (`recall.search_space`). The owner's word of 2027-01-01: "each
  Instruction to have its own 'search space'". Do not widen it unasked.
  - It was their answer to whether `JustChat` should also find the older
    chats of `HandsFreeChatAgent`, `SelfChatPI` and `Agent`. Until then,
    from 11:25 that day, the space was the memory's: the chats of every
    instruction that uses it.
  - A chat is its instruction's by its file name, which begins with the
    instruction's name (`chat_parts`). So an instruction saved under a new
    name starts with nothing to find, and `JustChat_TEXT` is another one
    than `JustChat`. Two names that differ only in what a file name cannot
    hold would share a space.
  - Runs without an instruction have a space too, `Agent`.
  - The index holds every instruction's chats, and the search keeps to
    one. The command line looks through them all unless `--for` names an
    instruction: that is for the owner and a session, not for a run.
  - The shell is not bound by it. The memory's block says where all the
    chats are, and a run can read any of those files if it sets out to.
- Nothing leaves the machine: the model runs on the Pi and the index is a
  file there. What a search gives back goes to Anthropic in the
  conversation, as what grep gave back did.
- `numpy` and `onnxruntime` are imported by `Embedder` alone, when a
  passage or a question is turned into numbers; the rest of the module is
  the standard library. On a PC without them (the desktop) the search is
  by word, and twelve tests are skipped: a change to the search by meaning
  is tested on the Pi or the laptop.

## The tool

- `search_chats` (`recall.SEARCH_CHATS_TOOL`, `recall.search_tool`): a
  question in plain words, and optionally `after`, `before` (days as
  YYYY-MM-DD) and `limit` (1 to 10). It brings the index up to date
  (`refresh`: the words of new chats, at once), gives the passages it is
  to look through their numbers where they have none, for two seconds at
  most (`SEARCH_CATCH_UP`), searches the chats of the run's instruction,
  and answers with the passages, each under its conversation's name, date
  and line, and with where the whole conversations are. It says when it
  looked by word only, and why, and how many of those passages have no
  numbers yet.
- The conversation it is asked from is not searched: its chat is left out
  when the index is brought up to date and again in the search, since the
  program that indexes after another conversation may have taken it in.
- Offered to a run that has a memory, and to no other: with Memory off a
  run is not to know of the runs before it. The memory decides whether a
  run may look, and the instruction what it finds. `blocked_tools` takes it away like any
  tool, and the Instruction Editor's Tools list shows it switched off,
  "(needs Memory)", while Memory is off, as Meta's tools are without Meta.
  In the list it stands after the run's own tools and before Meta's. The
  tools are the first part of what the prompt cache goes by, so a run
  with a memory and one without share no cached prompt any more, where
  they otherwise had the same tools.
- With the tool, the last sentence of the memory's block names it
  (`memory._RECORDS_SEARCH`, `Store.prompt_block(search=True)`); a run
  that does not have it is told of the shell, word for word as before.
- Its weight, by the API's token counting (free) on 2027-01-01: the
  definition 394 tokens, on Sonnet 5.6 as on Haiku 5.5, and the block's
  sentence 103 where it was 90. On Sonnet about a tenth of a cent for a
  conversation's first call, next to nothing for each later one. What a
  search gives back comes on top: five passages were 3,000 to 3,500
  characters, some 1,200 to 1,350 tokens at the 2.6 characters a token
  that were measured for a memory's text (see "Memory").
- When a conversation is over, the run starts a program of its own that
  brings the index up to date and ends (`Agent._index_chats`, the last
  step of `_end_run`; `recall.index_in_background`): `python -m
  robot.recall index --background`, in a session of its own, at the
  lowest priority, saying nothing. Not before a power-off, not while the
  program is being closed, and not where the model's files are missing:
  there is nothing to do then but take in words, which the next search
  does at no cost.
- Tried in real runs on the Pi before the push, in the scratch copy: a
  data folder of its own with five made-up earlier chats and the model's
  files copied in, an instruction with every tool blocked but this one,
  piped lines (no sound), on Haiku 5.5 and on Sonnet 5.6, each with a
  memory that was empty. Asked "What is the name of my neighbour's dog?
  Look it up if you do not remember.", both called `search_chats` (the
  queries "name of the neighbour's dog" and "the name of the neighbour's
  dog") and answered with the name and the day it was told. Asked next,
  with no word of looking anything up and in words the chats do not have,
  "And what did I once tell you about the oven we fire the pottery in?":
  Haiku searched again ("oven we fire the pottery in") and gave what was
  said of the kiln, while saying that it had found nothing about an
  "oven"; Sonnet answered it rightly from the passages its first search
  had brought. After each run the index held every passage with its
  numbers, the run's own conversation among them, and the background
  program had gone. Four cents, in the checks' own cost logs. Once more
  with the deployed code, on Haiku, for a cent: it searched for each of
  the two and had both right, the kiln as well.
  - The search space, tried the same way on Haiku, for a cent: two made-up
    instructions with one memory, the other's chats holding wrong answers
    in words that fit the questions better. The run found its own chats,
    had both answers right, and nothing of the other's came in. And on the
    real index, five searches for each of the five instructions that have
    a memory: of the 91 chats found none was another instruction's. A
    check's made-up chats are named after the instruction that runs.
  - Seen the same day in the owner's own conversation of 12:28, a spoken
    `JustChat` that the watch had started: the robot searched twice, by
    word and by meaning, and got three passages each time, all of
    `JustChat`'s. When it was over, the conversation itself was in the
    index, its ten passages with their numbers, and `indexing.lock` was
    there: the program that starts at a conversation's end had done its
    work. A chat's `.txt` shows a search as `[tool: search_chats: ...]`;
    what came back is in its `.json`.
  - In a spoken conversation a search costs one more call of the model's,
    which is some seconds of silence before the answer.
  - A first try ran both models on one memory, and the second run then
    answered from what the first had been remembered to have looked up
    ("no lookup needed"): the memory at work, and no test of the tool. A
    check of the tool gives each run a memory of its own.
- Tried on the Pi with an index of the real size (a copy of it, in a
  folder of its own on the card, with a link to the owner's chats; no
  call, no cost):
  - The tool's first search in a fresh program took 1.1 s, those after it
    0.1 s. `index_in_background` holds its caller up for 3 ms.
  - The program it starts works at priority 19 in 109 MB. Ten searches
    made while it gave 150 passages their numbers: no error, each 2.1 to
    3.1 s, two of them the catching up. A second such program beside it
    ended at once.
  - Killed in the middle of its work (`SIGKILL`) it left a whole index
    (`PRAGMA integrity_check`), and the next one did the rest.
  - Written passage by passage on the card: 4.5 passages a second, as
    before.
  - Damaged in three ways (4 MB in the middle overwritten, the first 64
    kB overwritten, cut off at half its length): each time the search
    that came upon it put it aside, made a new one and answered, in 3.1
    to 4.1 s, and said that 1,454 passages could be found by their words
    only so far.

## The command line

```
python -m robot.recall status           what is indexed, and whether the model is there
python -m robot.recall index            bring the index up to date (--seconds N, --words-only)
python -m robot.recall search "words"   try a search (--for INSTRUCTION, --limit N, --words-only)
python -m robot.recall fetch            get the model's two files, once
```

- `index --background` is what a conversation starts when it is over
  (`index_in_background`): at the lowest priority, saying nothing, for
  five minutes at most, and not beside another one (a lock of the
  kernel's on `recall/indexing.lock`, as `robot/single.py` has its own).
- A search prints passages of the owner's conversations. A session that
  only wants to know whether something is found asks `Index.search` from a
  script and prints the chats' names.

## The trial, on the Pi 4 on 2027-01-01

Before anything was pushed, in a scratch copy, from a script fed over stdin
and then started detached with a log. It read the owner's saved chats and
wrote nothing into their data folder: the index and the model's files were
in `/tmp`. It printed counts, times and places, and no word of any
conversation. One core, at the lowest priority.

- The chats: 847 `.txt` files, 3.5 MB. 2,761 passages of 227,729 words (82
  a passage): what was said is under half of what the files hold, the rest
  being the program's lines. 413 of the chats are `JustChat`'s.
- By word: the index made in 0.6 s, 3.6 MB; a search 7 ms on average, 20
  at most.
- The model: `numpy` and `onnxruntime` imported in 0.3 s (30 MB), the model
  loaded in 0.4 s (50 MB more: the program stood at 113 to 116 MB, and at
  131 to 139 after a long run of work). A question into numbers: 19 to 28
  ms. A search both ways: 44 ms on average, 62 at most.
- Every passage into numbers: 4.4 to 4.7 a second, so all 2,761 in about
  ten minutes of one core. The Pi went from 42 to 57 degrees, with no rest
  needed (the script would have rested above 62) and `throttled=0x0`. The
  file with the numbers: 10.9 MB. The plan had guessed five to fifteen
  minutes.
- Twenty questions about one conversation whose content the session knew,
  the owner's of that morning: ten things it holds, each asked once in its
  own words (as "double-sided tape webcam") and once in other words (as
  "what holds the lights on top of the camera"). Counted: whether that
  conversation is among the five best passages of `JustChat`'s chats.

  | | In its own words | In other words |
  |---|---|---|
  | By word | 10 of 10 | 5 of 10 |
  | By meaning | 9 of 10 | 7 of 10 |
  | Both, merged | 10 of 10 | 8 of 10 |

  So the meaning finds what the words miss, which is what the plan had made
  the building of it depend on. The two it missed in other words are
  things other conversations hold as well (a prompt written for Claude
  Code, a photo described). In three of the twenty the merged place was
  lower than the better of the two ways; with one conversation to judge by,
  the merging was left as it is.
- The model in full precision (the publisher's `onnx/model.onnx`, 90 MB),
  for comparison: loaded in 0.5 s, 115 MB more, 4.0 passages a second, and
  its numbers agree with the small model's to 0.991 on average. So the
  small one: a quarter of the size, a little faster, the same answers.
- The rehearsal before it (400 passages) found two things: a script that
  is started as a file from `/tmp` does not find the scratch copy's
  `robot` (`PYTHONPATH` gives it), and the first of the model's numbers.

## What Anthropic offers, and why none of it was taken

Read on 2027-01-01, for the third part of the robot's prompt (the pages
"Memory tool", "Context editing" and "Compaction" of Anthropic's
documentation). The owner was told in the plan, and said "not 3 of course".

- The memory tool (`memory_20250818`): the model keeps notes of its own as
  files, which the program stores and serves (view, create, replace,
  insert, delete, rename). With it in a request the API adds to the system
  prompt that the model must look into its memory folder before anything
  else: every conversation would begin with tool calls before its
  greeting. It has a delete, which the owner ruled out for the robot's
  memory (see "Memory", `manage_memories`). And it does not search: it
  lists files and reads them.
- Context editing (`clear_tool_uses_20250919`, a beta): drops old tool
  results once a conversation passes 100,000 tokens. The long conversation
  of that morning, 49 calls, ended at 54,000.
- Compaction (a beta): sums up the older part of a conversation that nears
  the model's limit, a million tokens for the models in use. Never reached.
- None of the three looks through files of the owner's.
