# Where it comes from

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- MyAgent is the owner's tkinter agent app, in the folder
  `Claude_Python_Testbed` next to this one on both PCs. Its package cannot
  be imported on the Pi (every module imports tkinter), so its engine logic
  was copied and adapted here. That repo documents itself in its `CLAUDE.md`
  and `docs/claude/myagent/`.
- Mapping: `streaming_mixin.py` (loop, cost) -> `agent.py`, `costs.py`;
  `anthropic_mixin.py` -> `api.py`; `ui_mixin.py` capability helpers and the
  tables in `constants.py` -> `models.py`; `helpers.py` -> `history.py`;
  `instructions_mixin.py` -> `instructions.py`, `meta.py`; `skills_mixin.py`
  and `datapaths.py` -> `skills.py`, `spawn.py`, `datastore.py`;
  `chat_mixin.py` -> `chats.py`; `relay.py` -> `relay.py`;
  `image_edit.py` -> `image_edit.py` (2026-12-11; this one answers in
  words and sends no picture back; the pictures it saves are the same as
  MyAgent's, compared the same day, see "Editing a picture").
- `robot/tui` is new code, not a port: MyAgent's windows are tkinter. It
  follows MyAgent's layout and habits (START / STOP / Instruction, the
  editor's list beside its form, the skill list's `[ON]` and `[OD]`, Cycle
  Mode, where the focus starts). MyAgent's sections in the instruction list,
  its Apply of an unsaved draft, images, the Mike button that dictates a
  reply, and window colours are not there.
- `robot/recall.py`, the search of the earlier conversations (2027-01-01),
  is new code too: nothing in it was taken from MyAgent.
- MyAgent's ways of running unattended, and what they are here:
  `MyAgent.py -l NAME --headless` is `ui.sh -l NAME --headless` (see "A
  headless interface"), and also `python -m robot.main -l NAME --headless`,
  which has no window at all and ends at its first question. Of
  `run_instruction`'s parameters `show_window` is here (a tmux session
  that shows the child's output) and `headless` is not: a robot child is
  always headless. MyAgent numbers its instances by itself (1, 2, 3 in
  the order of starting); here an interface has the name given with
  `--session`.
- Left out on purpose: MyAgent's tkinter code, the safety confirm system,
  other providers, MyAgent's file, document, desktop, browser, mail and MCP
  tools, OneDrive sharing, images, voice input for replies (the Mike
  button and Voice Setup; `microphone_listen` IS here, see "Hearing"), the
  live model listing. MyAgent runs
  on SDK 0.84.0;
  this runs on 2.8.0, which is why temperature and several of MyAgent's
  workarounds are gone.
- Anthropic's server tools: MyAgent declares `web_search`, `web_fetch` and
  `code_execution`. The port took `web_search` alone; `web_fetch` came on
  2026-12-12, at the owner's request ("like MyAgent has"), and
  `code_execution` is still not declared (see "Web fetch" in `agent.md`).
- File formats match MyAgent's (`agent_instructions.json`, `SKILL.md`, the
  cost log, the relay files), so data can be copied across. MyAgent skills
  name tools the robot lacks (`run_command`, not `run_shell_command`).
