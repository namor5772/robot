"""The System Prompts window: the named system prompts, and the built-in one.

A run is sent the built-in system prompt unless its instruction names
another (the Instruction Editor's Prompt list). This window is where the
named ones are written: New starts from the built-in text, so a prompt keeps
its rules unless they are taken out on purpose. The built-in one is shown to
be read and copied from, and cannot be changed here.

The folder is read again before every change: a run may have written a
prompt since the window opened (its manage_system_prompts tool).
"""

from robot import instructions, prompts, system_prompts
from robot.tui.widgets import Button, Label, ListBox, TextArea, Window, flow

TITLE = "System Prompts"

_HINT = "Replaces the built-in prompt, from the next run."


class SystemPromptsWindow(Window):
    hint = "Esc: close"

    def __init__(self, app, select=None, conversational=None):
        """`select` is the prompt to open on and `conversational` the form of
        the built-in prompt to show; left out, both are those of the
        instruction in use."""
        super().__init__(app)
        entry = instructions.load_instructions(app.datadir).get(app.instruction) or {}
        if conversational is None:
            conversational = bool(entry.get("conversational"))
        self.conversational = conversational
        self.own = system_prompts.prompt_of(entry) if select is None else select
        self.names = []
        self.shown = system_prompts.DEFAULT
        self.list = self.add(ListBox("&Prompts", on_move=self._on_move))
        self.used_label = self.add(Label())
        self.facts_label = self.add(Label("", "dim"))
        self.text = self.add(TextArea("Its &text", read_only=True))
        self.actions = [
            self.add(Button("&New", self.new)),
            self.add(Button("&Edit", self.edit)),
            self.add(Button("Cop&y", self.copy)),
            self.add(Button("&Delete", self.delete)),
        ]
        self.close_button = self.add(Button("Close", self.on_escape))
        self._reload(self.own)
        self.focus = self.list

    @property
    def title(self):
        return f"{TITLE}: {system_prompts.label(self.shown)}"

    # -- showing -------------------------------------------------------------------

    @property
    def root(self):
        return self.app.datadir.prompts_dir

    def _default_text(self):
        return prompts.default_text(self.conversational)

    def _body(self, name):
        """A prompt's text, or None when its file is gone or cannot be read."""
        if not name:
            return self._default_text()
        try:
            return system_prompts.read(self.root, name)
        except (OSError, ValueError):
            return None

    def _reload(self, select=None):
        """Read what there is and show the prompt called `select`."""
        select = self.shown if select is None else select
        self.names = [system_prompts.DEFAULT] + system_prompts.names(self.root)
        lowered = [name.lower() for name in self.names]
        if self.own and self.own.lower() not in lowered:
            # Named by the instruction and its file gone. It is listed all the
            # same: it is the one the person came to see.
            self.names.append(self.own)
            lowered.append(self.own.lower())
        index = lowered.index(select.lower()) if select.lower() in lowered else 0
        self.list.set_items([system_prompts.label(name) for name in self.names], index)
        self._show(self.names[index])

    def _show(self, name):
        self.shown = name
        library = instructions.load_instructions(self.app.datadir)
        used = system_prompts.users(library, name)
        body = self._body(name)
        if not name:
            self.used_label.text = ("Used by: all that name no other"
                                    + (f" ({len(used)} now)" if used else ""))
            form = "conversation" if self.conversational else "single task"
            self.facts_label.text = (f"Built in ({form} form), "
                                     f"{system_prompts.words(body)}.")
        else:
            self.used_label.text = "Used by: " + (", ".join(used) or "no instruction")
            if body is None:
                self.facts_label.text = ("Its file is gone: a run that names it is sent "
                                         "the built-in prompt.")
            else:
                kept = len(system_prompts.versions(self.root, name))
                self.facts_label.text = (f"{system_prompts.words(body)}. "
                                         f"Earlier texts kept: {kept}.")
        self.text.set_text((body or "").strip())

    def _on_move(self, index):
        self._show(self.names[index])
        return True

    def _fail(self, error):
        self.app.message(TITLE, f"That could not be done: {error}")

    # -- the buttons -------------------------------------------------------------------

    def _ask_name(self, title) -> str:
        """A new prompt's name, or '' when none was given or it will not do."""
        typed = self.app.edit_text(
            title, "", hint="Letters, digits, spaces, - and _. An instruction then "
                            "chooses it in the editor's Prompt list.")
        name = " ".join((typed or "").split())
        if not name:
            return ""
        problem = system_prompts.name_problem(name)
        if not problem and system_prompts.find(self.root, name):
            problem = (f"There is a system prompt named "
                       f"'{system_prompts.find(self.root, name)}' already.")
        if problem:
            self.app.message(TITLE, problem)
            return ""
        return name

    def _write(self, name, text) -> bool:
        if not text.strip():
            self.app.message(TITLE, "A system prompt cannot be empty.")
            return False
        try:
            system_prompts.write(self.root, name, text)
        except (OSError, ValueError) as error:
            self._fail(error)
            return False
        return True

    def new(self):
        """A new prompt, begun from the built-in text."""
        name = self._ask_name("Name of the new system prompt")
        if not name:
            return
        text = self.app.edit_text(f"System prompt '{name}'", self._default_text(), hint=_HINT)
        if text is None or not self._write(name, text):
            return
        self._reload(name)
        self.app.status = f"Saved the system prompt '{name}'."

    def edit(self):
        name = self.shown
        if not name:
            self.app.message(TITLE, "The built-in prompt cannot be changed. Copy it, and "
                                    "choose the copy in the instruction's Prompt list.")
            return
        before = self._body(name)
        text = self.app.edit_text(
            f"System prompt '{name}'",
            self._default_text() if before is None else before.strip(), hint=_HINT)
        if text is None or (before is not None and text.strip() == before.strip()):
            return
        if not self._write(name, text):
            return
        self._reload(name)
        self.app.status = f"Saved the system prompt '{name}'."

    def copy(self):
        source = self.shown
        body = self._body(source)
        if body is None:
            self.app.message(TITLE, "This prompt's file is gone: there is nothing to copy.")
            return
        name = self._ask_name("Name of the copy")
        if not name or not self._write(name, body):
            return
        self._reload(name)
        self.app.status = f"Copied '{system_prompts.label(source)}' to '{name}'."

    def delete(self):
        name = self.shown
        if not name:
            self.app.message(TITLE, "The built-in prompt cannot be deleted.")
            return
        if self._body(name) is None:
            self.app.message(TITLE, "This prompt's file is gone already.")
            return
        used = system_prompts.users(instructions.load_instructions(self.app.datadir), name)
        after = (f" {', '.join(used)} will be sent the built-in prompt instead, with a "
                 "warning at each run, until another is chosen." if used else "")
        if not self.app.confirm(
                TITLE, f"Delete the system prompt '{name}'?{after} Its text is kept among "
                       "the earlier ones on disk."):
            return
        try:
            system_prompts.delete(self.root, name)
        except OSError as error:
            self._fail(error)
            return
        if name.lower() == self.own.lower():
            self.own = system_prompts.DEFAULT  # no longer listed for being named
        self._reload(system_prompts.DEFAULT)
        self.app.status = f"Deleted the system prompt '{name}'."

    def on_escape(self):
        self.close(None)

    # -- layout --------------------------------------------------------------------------

    def layout(self, rows, cols):
        self.y = self.x = 0
        self.h, self.w = rows, cols
        list_width = max(16, min(30, cols // 3 - 2))
        self.list.place(1, 1, list_width, rows - 2)
        x = list_width + 2
        width = cols - x - 2
        self.used_label.place(1, x, width)
        self.facts_label.place(2, x, width)
        self.text.place(3, x, width, max(3, rows - 5))
        flow(self.actions, rows - 2, x, width)
        self.close_button.place(rows - 2, cols - 2 - self.close_button.w)
