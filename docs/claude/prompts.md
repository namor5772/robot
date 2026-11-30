# System prompts

An instruction can have a system prompt of its own since 2026-11-30. The
owner had asked for that in MyAgent the same day ("Integrate System-Prompt
editing etc. into the MyAgent harness") and then for "the analagous
functionality in this repo". MyAgent's record is
`docs/system-prompts-2026-11-30.md` in its repo; this is the robot's.

## What it is

- **Named system prompts.** A prompt is a text with a name. An instruction
  names the one its runs are sent: the entry's `system_prompt`, where `''`
  or no key at all is the built-in prompt (`robot/prompts.py`). Several
  instructions can name the same prompt, and a change to it reaches all of
  them.
- A prompt is one plain text file, `~/robot-data/agent_prompts/<Name>.md`
  (`DataDir.prompts_dir`; the folder name and the entry's key are MyAgent's,
  so a prompt and the instruction that names it can be copied across). The
  folder is made when the first prompt is written.
- **A named prompt replaces the WHOLE built-in prompt.** The owner's
  decision, on 2026-11-30: "i want you to do the same as in My agent and
  replace the whole system prompt!" The first version here had replaced
  only the first part (who the robot is) and had the program still add the
  paragraph about the kind of run and the one about plain text; that was
  given up before it was committed.
  - What that costs: the built-in prompt has two forms
    (`prompts.default_text(conversational)`), because its paragraph about
    how the run works differs. A single task run is told that a question
    must go through `user_prompt`; a conversation that it may just reply.
    A named prompt is sent as it is to either kind of run. One written for
    a conversation and given to a single-task instruction leaves that run
    without the `user_prompt` rule.
  - So New (in the window) and `copy` from `default` (the tool) start from
    the built-in text, in the form that fits: the window's for the
    instruction in use (or, opened from the editor, for the form's Convo
    box), the tool's for the run that is calling.
- What the program still adds after a named prompt, exactly as after the
  built-in one: in block 1 the enabled skills and the on-demand list
  (`SkillStore.compose_system_prompt`), in block 2 the memory and the
  "About this run" paragraph. Block 1 is still what is cached; two
  instructions with the same named prompt and the same skills share it.
- The built-in prompt is not a file and cannot be changed or deleted from
  the window or by the tool. There is always a known-good one, and the rule
  in CLAUDE.md about its wording stands: `default` is a reserved name.
- Names: 1 to 40 letters, digits, spaces, `-` and `_`, starting with a
  letter or a digit; not `default` and not a Windows device name (`con`,
  `nul`, ...: the data folder may be looked at from a PC). Capitals make
  no difference (`find`), so two prompts never differ by those alone.

## How it works

- `robot/system_prompts.py`: the files, the names and the tool. Standard
  library only, nothing of the screen. `names`, `find`, `read`, `write`
  (atomic, through `datastore.atomic_write_text`), `delete`, `versions`,
  `keep`, `users`, `prompt_of`, `name_problem`, and
  `manage_system_prompts`.
- **Earlier texts.** `write` and `delete` first copy the text the prompt
  had to `agent_prompts/versions/<Name>.<UTC stamp>-<NNN>.md` (`keep`), the
  last 20 of each prompt. That goes for the window's changes as for the
  tool's. Nothing in the program reads them back: the owner copies one
  over the prompt's file by hand. A deleted prompt's texts stay there.
- **The setting.** `instructions.settings_from_entry` puts the name into
  `RunSettings.system_prompt`. A name that will not do (a hand-edited
  file) is a warning there and the built-in prompt.
- **The run.** `Agent.compose_system_prompt` (called once, by
  `_freeze_run`) reads the named text with `_own_prompt_text` and hands it
  to `prompts.base_system_prompt(conversational, own_text)`. A prompt
  whose file is gone, cannot be read or is empty never stops a run: a
  warning, and the built-in prompt. `Agent.prompt_name` is the prompt the
  run was really sent (`''` after such a warning). The text is read once
  and is fixed for the run, like everything else in the system prompt.
- The banner says `System prompt: 'Name', in place of the built-in one.`
  (`main.show_banner`), the interface's top row and `--list` say
  `prompt: Name` (`instructions.prompt_flag`).
- A child run needs nothing extra: it is started by its instruction's name
  and reads its own entry.
- **Memory.** The keeper's prompt quotes "how the robot is told who it is"
  (`prompts.character()`, the first paragraph of the built-in prompt). A
  run with a named prompt was told something else, so the note that a run
  is to be remembered carries the prompt's name (`Store.begin(...,
  prompt=)`, a key `prompt` in `state.json`'s pending entry, left out for
  the built-in one), and `Agent._remember` gives the keeper the first
  paragraph of THAT prompt (`memory.remember(..., character=)`). For a
  prompt since deleted the built-in lines are used. So: the first
  paragraph of a named prompt should say who the robot is, as the built-in
  one's does. The keeper's own wording is unchanged.
- **The tool.** `manage_system_prompts`, the sixth Meta tool (schema in
  `meta.py`, placed after `manage_memories`): list, read, create, update,
  copy, delete. `default` reads and copies the built-in prompt; with no
  name, read and copy mean the run's own. "This run's prompt" is
  `Agent.prompt_name`, whatever the instruction's entry has been made to
  say since.
  - It can delete, unlike `manage_memories`: a deleted prompt's text is
    kept, a deleted memory was not.
  - Its description ends "Never change or delete a prompt unless the
    person asked for that change", as the memory tool's does: with
    Hands-free on the robot hears whoever speaks. An instruction that must
    not touch prompts at all gets the tool in its blocked tools.
  - A change reaches the next run of each instruction that names the
    prompt, never the run that made it.
- `manage_instructions` has `system_prompt`: the name of a prompt that
  EXISTS (it refuses one there is none of, so an instruction is never left
  naming nothing), or `default` / `''` to take it away. The key is removed
  from the entry for the built-in prompt, by the editor's Save as well.
- **The editor.** A Prompt list (Alt+P) after Memory: Default, each named
  prompt, the entry's own even when its file is gone, and a last row
  "write prompts..." that opens the System Prompts window and chooses
  nothing (the idiom of Memory's "new name..."). There is no button for
  the window in the editor: a fifth would not fit the row at 80 columns.
  The main window has one (below).
- **The window.** `robot/tui/promptsui.py`, `SystemPromptsWindow`, F7 on
  the main window, and a Prompts button there after Memories.
  - The first version had F7 alone, the top row being full at 72 columns.
    The owner asked the same day for a button "analagously to [Memories]"
    and whether that was a problem. It is one of room only:
    `MainWindow.layout` shows the button when it fits with one cell before
    Quit, which is from 81 columns, and Help gives up its place to it
    under 90. At 80 columns and under there is no button and F7 opens the
    window as before. The Pi's own screen is 240 columns wide.
  - The button has no Alt letter. P, r, o, m, t and s are all taken on the
    main window (STOP, Memories, Output, Your message, Thinking, START).
    Tab, a click and F7 reach it.
  - New (from the built-in text), Edit, Copy, Delete; the built-in
    prompt is shown read-only. It opens on the prompt of the instruction
    in use. It may be used while a run is going: the run has its text
    already.
- `python -m robot.system_prompts list` and `show NAME` (`show` alone, or
  `show default`, prints the built-in prompt as a conversation is sent it;
  `--single-task` the other form).

## What was checked

- Unit tests: `tests/test_system_prompts.py` (90, the last 5 for the main
  window's button at 80, 81, 89, 90 and 100 columns): the names, the files
  and the earlier texts in temp folders, every action and refusal of the
  tool, the settings, `manage_instructions`, what a run's requests hold
  (the named text alone in block 1's place, the skills after it, a prompt
  that is gone, a change made mid-run not reaching the run), the note for
  the memory, and the window and the editor's list driven by keys.
  One test pins that a run WITHOUT a named prompt is sent the same text as
  before, for both kinds of run.
- On the Pi, 2026-11-30, after the deploy: 1,783 tests pass (2 skipped),
  in 94 s with a run of the owner's in progress.
- Paid checks on the Pi the same day, single-task instructions named
  `ZZ ...` on `claude-haiku-5-5` with the sound tools, the shell,
  `view_image` and `web_search` blocked, the task "Say hello in one short
  sentence. Use no tools.":
  - A named prompt ("Begin every reply with the single word ARRR...."):
    `ARRR Hello there, it's nice to meet you!`. The first call wrote 931
    tokens to the cache, where the built-in prompt's wrote 1,471: the
    built-in text was not sent.
  - No named prompt: "Hello, I'm Otto, and I seem to have woken up in a
    jail cell...".
  - A prompt that is not there: the warning (`The system prompt 'ZZ
    Vanished' could not be used: there is no system prompt named 'ZZ
    Vanished'. This run uses the built-in one.`) and Otto's hello, with
    1,339 tokens READ from the cache the run before it had written: the
    built-in prompt is byte for byte what it was.
  - The robot writing a prompt. A Meta run told to read `default`, copy it
    to `ZZ Parrot`, add the line "End every reply with the words YO HO.",
    give it to the instruction `ZZ Plain` and list the prompts:
    - **Haiku declined it twice, before any tool was called**
      (`stop_reason=refusal, category=cyber`, no output), in two wordings
      of the task. It is the task that does it, not the tool: the same
      instruction with the hello task ran, with and without
      `manage_system_prompts` offered. (The tool's definition is 728
      tokens: 3,757 against 3,029 written.)
    - On `claude-sonnet-5-5` (Low) the same task went through in five
      calls for 3 cents: read, copy, update, `manage_instructions`, list.
      `versions/ZZ Parrot.20261130T021928Z-001.md` held the copy's text
      before the update. The next run of `ZZ Plain` (Haiku): "Hello, Roman,
      Otto here, stuck in this cell but ready to chat. YO HO."
    - So: where the robot is to write prompts itself, the instruction
      wants a model above Haiku. Nothing was changed for it.
- The real windows on the Pi, in a tmux of the check's own (`zz-ui`, 100 x
  30): F7 showed the System Prompts window with Default and the two `ZZ`
  prompts, "Built in (conversation form), 335 words." and, one row down,
  "Used by: ZZ Plain" and "Earlier texts kept: 1."; F4 and Alt+P showed
  the editor's Prompt row and its list ending in "write prompts...".
  Nobody has pressed New, Edit, Copy or Delete in a real terminal: those
  are driven by the unit tests alone.
- Everything the checks made was removed again (the `ZZ` instructions,
  the prompts, their earlier texts and the `agent_prompts` folder itself,
  which the checks had made). Their chats and cost-log lines stay.
- Not run: a named prompt together with a memory, live (the keeper being
  told the named prompt's first paragraph is covered by unit tests); a
  conversation under a named prompt; hands-free.
- Three older tests changed with it: the Meta tools are six, the help text
  is a page longer, and a message box in the editor covers a line it did
  not cover before the form grew a row.
