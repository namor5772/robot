"""Named system prompts: a text with a name, which an instruction can ask for.

Every run is sent the built-in system prompt (robot/prompts.py) unless its
instruction names another: the entry's `system_prompt` is the name, and ''
or no key at all is the built-in one. A named prompt is one plain text file,
`<data folder>/agent_prompts/<Name>.md`, so instructions that give the same
name share it, and the owner can read and correct it with any editor.

A named prompt takes the place of the WHOLE built-in prompt, as in MyAgent:
who the robot is, how the run works (a conversation, or a single task whose
questions must go through user_prompt) and the rule about plain text. What
the program still adds after it are the instruction's skills, its memory and
the paragraph about the run. The built-in prompt has two forms, one for a
conversation and one for a single task; a named prompt is sent as it is to
either kind of run, so a new one starts from the built-in text and keeps
those rules unless they are taken out on purpose.

A run can rewrite or delete a prompt (the manage_system_prompts tool), so the
text a prompt had before each change is kept in `agent_prompts/versions/`.
The built-in prompt is not a file and cannot be changed from here.

This module is the files, the names and the tool's wording. It imports
nothing heavy and nothing of the screen.

    python -m robot.system_prompts list         the prompts and who uses each
    python -m robot.system_prompts show NAME    a prompt's text ("default" too)
"""

import os
import re
import shutil
import sys
import time
from pathlib import Path

from robot import prompts
from robot.datastore import atomic_write_text

# The built-in prompt, as an entry names it and as a person reads it.
DEFAULT = ""
DEFAULT_LABEL = "Default"
EXTENSION = ".md"
MAX_NAME = 40
VERSIONS_FOLDER = "versions"
KEPT_VERSIONS = 20

_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 _-]*[A-Za-z0-9_-])?\Z")
# Not names: the word for the built-in prompt, and what Windows will not have
# as a file's name (the data folder may be looked at from a PC).
_RESERVED = {"default", "con", "prn", "aux", "nul",
             *(f"com{n}" for n in range(1, 10)), *(f"lpt{n}" for n in range(1, 10))}


def label(name) -> str:
    return name or DEFAULT_LABEL


def name_problem(name) -> str:
    """Why `name` cannot be a system prompt's name, or '' when it can.
    '' itself is the built-in prompt and is fine."""
    if not isinstance(name, str):
        return "A system prompt's name must be text."
    if name == DEFAULT:
        return ""
    if len(name) > MAX_NAME or not _NAME.match(name):
        return (f"A system prompt's name is 1 to {MAX_NAME} letters, digits, spaces, "
                "- or _, and starts with a letter or a digit.")
    if name.lower() in _RESERVED:
        return f"'{name}' cannot be a system prompt's name."
    return ""


def prompt_of(entry) -> str:
    """The prompt an instruction's entry names: '' for the built-in one, also
    for an entry that says nothing and for a name that will not do."""
    name = entry.get("system_prompt") if isinstance(entry, dict) else None
    name = name if isinstance(name, str) else ""
    return "" if name_problem(name) else name


def names(root) -> list:
    """The named prompts there are, in the order a list shows them."""
    try:
        found = os.listdir(root)
    except OSError:
        return []
    out = []
    for file in found:
        stem, extension = os.path.splitext(file)
        if extension.lower() == EXTENSION and stem and not name_problem(stem):
            out.append(stem)
    return sorted(out, key=str.lower)


def find(root, name) -> str:
    """The name as it is on disk, or '' when there is no such prompt. Capitals
    make no difference: two prompts must not differ by those alone, since the
    folder may be copied to a disk that cannot tell them apart."""
    wanted = (name or "").lower()
    if not wanted:
        return ""
    for existing in names(root):
        if existing.lower() == wanted:
            return existing
    return ""


def path(root, name) -> Path:
    return Path(root) / (name + EXTENSION)


def read(root, name) -> str:
    """A named prompt's text. Raises ValueError when there is no prompt of
    that name (or its file is not text), OSError when it cannot be read."""
    existing = find(root, name)
    if not existing:
        raise ValueError(f"there is no system prompt named '{name}'")
    return path(root, existing).read_text(encoding="utf-8")


def write(root, name, text) -> str:
    """Create or replace a named prompt; returns the name as it is on disk.
    The text it had is kept first. Raises ValueError for a name that will not
    do or an empty text, OSError when the folder cannot be written."""
    problem = name_problem(name)
    if problem or not name:
        raise ValueError(problem or "A system prompt needs a name.")
    if not (text or "").strip():
        raise ValueError("A system prompt cannot be empty.")
    new_text = text.strip() + "\n"
    existing = find(root, name)
    name = existing or name
    if existing:
        keep(root, existing, unless=new_text)
    atomic_write_text(path(root, name), new_text)
    return name


def delete(root, name) -> bool:
    """Remove a named prompt, keeping its text; True when there was one."""
    existing = find(root, name)
    if not existing:
        return False
    keep(root, existing)
    path(root, existing).unlink()
    return True


def versions(root, name) -> list:
    """The earlier texts kept of a prompt (also of one since deleted), oldest
    first."""
    folder = Path(root) / VERSIONS_FOLDER
    prefix = (name or "").lower() + "."
    try:
        found = [file for file in os.listdir(folder)
                 if file.lower().startswith(prefix) and file.lower().endswith(EXTENSION)
                 and file[len(prefix):-len(EXTENSION)].replace("-", "").isalnum()]
    except OSError:
        return []
    return [folder / file for file in sorted(found, key=str.lower)]


def keep(root, name, unless=None):
    """Put the prompt's present text among its earlier ones, before it is
    replaced or deleted (not when the new text, `unless`, is the same). A
    copy that cannot be made never stands in the way of the change."""
    try:
        now = path(root, name).read_text(encoding="utf-8", errors="replace")
        if unless is not None and now == unless:
            return
        folder = Path(root) / VERSIONS_FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        # A count after the stamp, one past the highest of this second, so
        # changes made within one second still sort in the order they came.
        head = f"{name}.{stamp}-".lower()
        counts = []
        for old in versions(root, name):
            tail = old.name.lower()[len(head):-len(EXTENSION)]
            if old.name.lower().startswith(head) and tail.isdigit():
                counts.append(int(tail))
        target = folder / f"{name}.{stamp}-{max(counts, default=0) + 1:03d}{EXTENSION}"
        shutil.copyfile(path(root, name), target)
        for old in versions(root, name)[:-KEPT_VERSIONS]:
            old.unlink()
    except OSError:
        pass


def users(library, name) -> list:
    """The instructions that name this prompt ('' is the built-in one)."""
    wanted = (name or "").lower()
    return sorted((title for title, entry in (library or {}).items()
                   if prompt_of(entry).lower() == wanted), key=str.lower)


def default_form(conversational) -> str:
    """Which of the built-in prompt's two forms a text is, in words."""
    return ("as a conversation is sent it" if conversational
            else "as a single task run is sent it")


def words(text) -> str:
    count = len((text or "").split())
    return f"{count:,} word{'' if count == 1 else 's'}"


# ---- the tool ----------------------------------------------------------------

ACTIONS = ("list", "read", "create", "update", "copy", "delete")

_NEXT_RUN = ("An instruction is sent it once its system_prompt is set to that name "
             "(manage_instructions).")


def given_name(params, key) -> tuple:
    """A name a call gave under `key`: (name, ''), where '' is the built-in
    prompt (the word "default" means it too); (None, '') when the call gave
    none; (None, an error text) for one that will not do."""
    value = params.get(key)
    if value is None:
        return None, ""
    if not isinstance(value, str):
        return None, f"Error: '{key}' must be a string."
    name = " ".join(value.split())
    if name.lower() == DEFAULT_LABEL.lower():
        name = DEFAULT
    problem = name_problem(name)
    if problem:
        return None, f"Error: {problem}"
    return name, ""


def manage_system_prompts(datadir, own, params, conversational=True) -> str:
    """The manage_system_prompts tool: look at the named system prompts, and
    write, copy and delete them.

    `own` is the prompt the calling run was sent as it started ('' for the
    built-in one), and `conversational` says which form of the built-in
    prompt is that run's: the one "default" reads and copies. Nothing has
    been written when the reply begins "Error:".
    """
    from robot import instructions

    if not isinstance(params, dict):
        return "Error: the tool takes an object with an 'action'."
    action = params.get("action")
    if action not in ACTIONS:
        return f"Error: 'action' must be one of {', '.join(ACTIONS)}."
    root = datadir.prompts_dir
    library = instructions.load_instructions(datadir)
    default_text = prompts.default_text(conversational)
    form = default_form(conversational)
    own = find(root, own) or own or DEFAULT

    def body(name):
        return default_text if not name else read(root, name)

    if action == "list":
        default_users = users(library, DEFAULT)
        lines = ["System prompts:",
                 f"- {DEFAULT_LABEL} (built in, {words(default_text)}, {form}): used by every "
                 "instruction that names no other"
                 + (f" ({len(default_users)} now)" if default_users else "")
                 + ("  <- this run's" if not own else "")]
        for name in names(root):
            try:
                size = words(read(root, name))
            except (OSError, ValueError):
                size = "unreadable"
            used = ", ".join(users(library, name)) or "no instruction"
            mine = "  <- this run's" if name.lower() == own.lower() else ""
            lines.append(f"- {name} ({size}): used by {used}{mine}")
        return "\n".join(lines)

    name, problem = given_name(params, "name")
    if problem:
        return problem
    try:
        if action in ("read", "copy"):
            name = own if name is None else name
            if name and not find(root, name):
                return f"Error: there is no system prompt named '{name}'."
            name = find(root, name) or name
            if action == "read":
                text = body(name).strip()
                size = words(text) + ("" if name else f", {form}")
                return f"System prompt '{label(name)}' ({size}):\n\n{text}"
            new_name, problem = given_name(params, "new_name")
            if problem:
                return problem
            if not new_name:
                return ("Error: 'new_name' is required for copy, and cannot be the built-in "
                        "prompt.")
            if find(root, new_name):
                return f"Error: there is a system prompt named '{find(root, new_name)}' already."
            write(root, new_name, body(name))
            return f"System prompt '{new_name}' created as a copy of '{label(name)}'. {_NEXT_RUN}"

        if name is None:
            return f"Error: 'name' is required for {action}."
        if not name:
            return ("Error: the built-in prompt cannot be changed or deleted. Copy it "
                    "(action copy, name 'default', new_name ...) and change the copy.")
        existing = find(root, name)

        if action == "delete":
            if not existing:
                return f"Error: there is no system prompt named '{name}'."
            left = users(library, existing)
            delete(root, existing)
            return (f"System prompt '{existing}' deleted; the text it had is kept among its "
                    "earlier ones."
                    + (f" {', '.join(left)} still name it and will be sent the built-in "
                       "prompt, with a warning at each run, until given another."
                       if left else ""))

        content = params.get("content")
        if not isinstance(content, str) or not content.strip():
            return f"Error: 'content' is required for {action}: the prompt's whole text."
        if action == "create":
            if existing:
                return (f"Error: there is a system prompt named '{existing}' already. Use "
                        "update to replace its text.")
            write(root, name, content)
            return f"System prompt '{name}' created ({words(content)}). {_NEXT_RUN}"
        if not existing:
            return f"Error: there is no system prompt named '{name}'. Use create to make it."
        write(root, existing, content)
        return (f"System prompt '{existing}' updated ({words(content)}); the text it had is "
                "kept among its earlier ones. It reaches the next run of each instruction "
                "that names it"
                + (": this run keeps the text it started with."
                   if existing.lower() == own.lower() else "."))
    except (OSError, ValueError) as error:
        return f"Error: that could not be done: {error}"


# ---- the command line --------------------------------------------------------


def main(argv=None) -> int:
    import argparse

    from robot import instructions
    from robot.datastore import DataDir

    parser = argparse.ArgumentParser(
        prog="python -m robot.system_prompts",
        description="Look at the robot's system prompts.")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list", help="the prompts there are, and who uses each")
    shown = actions.add_parser("show", help="print a prompt's text")
    shown.add_argument("name", nargs="?", default=DEFAULT_LABEL,
                       help='a prompt\'s name (now: "default", the built-in one)')
    shown.add_argument("--single-task", action="store_true",
                       help="the built-in prompt as a single task run is sent it "
                            "(now: as a conversation is)")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    datadir = DataDir()
    if args.action == "list":
        print(manage_system_prompts(datadir, DEFAULT, {"action": "list"})
              .replace("  <- this run's", ""))
        return 0
    name, problem = given_name({"name": args.name}, "name")
    if problem:
        print(problem)
        return 2
    try:
        text = (prompts.default_text(not args.single_task) if not name
                else read(datadir.prompts_dir, name).strip())
    except (OSError, ValueError) as error:
        print(f"It could not be shown: {error}")
        return 1
    print(text)
    library = instructions.load_instructions(datadir)
    print(f"\n({words(text)}; used by "
          f"{', '.join(users(library, name)) or 'no instruction'})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
