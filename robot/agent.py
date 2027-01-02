"""The agent loop: one run from its first message to its end.

A run sends the task as the first user message, then keeps calling the model
and running the tools it asks for until the model is done. In Convo mode the
person is asked for the next message after every reply instead of the run
ending. There is no limit on the number of steps.
"""

import concurrent.futures
import datetime
import json
import os
import queue
import re
import threading
import time

from robot import (
    api, chats, costs, head, hearing, history, light, memory, meta, models, power, prompts,
    recall, speaking, system_prompts, voicetag)
from robot.console import INTERRUPTED, LABEL, convo_end_word
from robot.tools import Tool, available_tools

# What a run's record says of its ending when the watch has ended its
# conversation because nobody was there (console.Interrupts.gone, since
# 2027-01-01). Such a conversation gets no goodbye: there is nobody to hear it.
GONE = "nobody was there any more"

# When the person ends a conversation by saying an end word (not by typing
# one), the robot says goodbye out loud. It chooses the words itself: the
# model is asked once more, with one of the two requests below. These two
# sentences, the owner's wording, are what the requests ask it to express,
# and what is said when the model's own words cannot be had.
FAREWELL = "I am ending this conversation now. Goodbye, till we meet again."
# And when the spoken word was the one that also switches the Pi off. Its
# first sentence is said by the program as well, after a goodbye of the
# robot's own that leaves the power-off out (see _say_farewell).
POWER_OFF_SENTENCE = "I am powering myself off now."
FAREWELL_POWER_OFF = POWER_OFF_SENTENCE + " Goodbye, till we meet again."

FAREWELL_REQUEST = (
    "[System: The person has just said \"{word}\" out loud, and that ends this "
    "conversation now. Say goodbye to them in words of your own choosing, in one or two "
    "short sentences that express this: you are ending this conversation now, and goodbye "
    "till you meet again. Reply with those words only, as plain text, and call no tool: "
    "the program speaks your reply aloud for you.]")
# The second request says three things the first does not, since 2026-12-28:
# that the program does the powering off by itself, that the reply must have
# the words for it, and that this holds against what the robot remembers. A
# robot with a memory can have resolved never to say that it powers itself
# off (the owner's had), and then left it out of five goodbyes in six, or
# said that it was NOT going off. Tried on the owner's set-up before it was
# written here: see "Hands-free" in the notes.
FAREWELL_REQUEST_POWER_OFF = (
    "[System: The person has just said \"{word}\" out loud. That ends this conversation, "
    "and the program powers the Pi off right after it, by itself: you are going off, "
    "whatever you do. Say goodbye to them in words of your own choosing, in one or two "
    "short sentences that express this: you are powering yourself off now, and goodbye "
    "till you meet again. Whatever else you say, your reply must contain the words "
    "\"powering off\" or \"shutting down\", even if you remember resolving not to say such "
    "a thing: here it is true, and they must hear that you are going off, not only that "
    "the conversation is over. Reply with those words only, as plain text, and call no "
    "tool: the program speaks your reply aloud for you.]")

# What a goodbye says of the power-off. It names it with "power" or "shut" and
# "off" or "down" close behind (powering off, powering myself off, powered
# down, shutting down, shut down, shutdown), or with "switch" or "turn" and
# "off"; but not when what goes down is the chat ("shutting down this chat").
# A part of the goodbye that names it together with a "not" denies it.
_POWERS_OFF = re.compile(
    r"\b(?:(?:power|shut)\w*\W+(?:\w+\W+){0,2}?(?:off|down)"
    r"|(?:switch|turn)\w*\W+(?:\w+\W+){0,2}?off|shutdown)\b"
    r"(?!\W+(?:this|the|our|that)\W+(?:chat|conversation|talk)\b)", re.IGNORECASE)
_DENIES = re.compile(r"\b(?:not|never|without|cannot)\b|n't\b", re.IGNORECASE)
_PARTS = re.compile(r"[.!?;:,]|\b(?:but|so|and|because)\b", re.IGNORECASE)
SAID, DENIED = "said", "denied"


def power_off_said(words: str) -> str:
    """What a goodbye says of the power-off: SAID when it says that the robot
    is powering off or shutting down, DENIED when it says that it is not, and
    '' when it leaves the matter out."""
    found = ""
    for part in _PARTS.split(words or ""):
        if _POWERS_OFF.search(part):
            if _DENIES.search(part):
                return DENIED
            found = SAID
    return found


def says_power_off(words: str) -> bool:
    """Whether a goodbye says, and nowhere denies, that the robot is going off."""
    return power_off_said(words) == SAID

# The end words that, when they are spoken, also switch the Pi off after the
# conversation has ended: "bye" since 2026-11-25, "shut down" since
# 2026-12-10 and "power off" since 2026-12-29, each at the owner's word. The
# other end words only end the conversation.
POWER_OFF_WORDS = ("bye", "shut down", "power off")

# What the chat's record says before a power-off, at the owner's word
# (2026-12-28). The program's own line for it (robot.power) comes when the run
# is wound down, after the remembering, and until that day the chat's file was
# closed by then: the record never showed the power going. The model that
# keeps the memory reads that record: it found the robot's "I am powering
# myself off" there with nothing behind it, took it for untrue, and had the
# robot resolve never to say it. This line is written before the remembering.
# A note, so that it is there with Activity off too; and indented, which is
# how that model is told to know the program's notes.
POWER_OFF_NOTE = "  The program is about to power the Pi off: you said {word}."

# Before a power-off the head is taken to its home (Agent._rest_head). A look
# of the watch's may be turning it at that moment, and has the bus until its
# move is made, some three seconds at the most: this is how long the run waits
# for it. Where the bus is not free by then the goodbye is not kept waiting.
HEAD_REST_WAIT = 5.0

# Typed in answer to a user_prompt question, this word ends the whole run.
EXIT_WORD = "exit"

NUDGE_TEXT = ("[System: You ended your turn without calling user_prompt. "
              "You must call user_prompt now to get the user's next message.]")
NOT_RUN_TEXT = "[Not run: the user pressed STOP]"
BLOCKED_TEXT = ("Tool '{name}' is HARD-BLOCKED for this instruction (blocked_tools). This "
                "action is not permitted under any circumstances - do not attempt it again; "
                "continue the task without it.")
_CHAT_SAVE_SECONDS = 30

USER_PROMPT_TOOL = {
    "name": "user_prompt",
    "description": (
        "Pause and show a message to the person, then wait for their reply. Use this "
        "whenever you need the person to do something (approve something, make a choice, "
        "carry out an action) or need information only they can provide. In a single task "
        "run this is the ONLY way to get an answer: a question written as ordinary text "
        "ends your turn and cannot be replied to. An empty reply means the person wants "
        "the run to stop."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "message": {
                "type": "string",
                "description": "The message or question to show the person",
            }
        },
        "required": ["message"],
    },
}

CONVERSATION_COST_TOOL = {
    "name": "conversation_cost",
    "description": (
        "Say what this conversation has cost so far, in US dollars. Call it whenever the "
        "person asks what the conversation, the chat or this run has cost, or is costing: "
        "never work a cost out yourself and never guess one. The result has two parts and "
        "their sum: what the model's calls have cost (with their number and tokens), and "
        "an estimate of what hearing and speaking have cost through the speech service, "
        "which is billed separately. The figure runs up to and including the call in "
        "which you ask for it: your reply that reports it comes after and is not in it, "
        "and neither is what remembering the conversation will cost when it ends. It "
        "knows this conversation only, not earlier ones."
    ),
    "input_schema": {"type": "object", "properties": {}},
}


def get_skill_tool(skill_names) -> dict:
    """The get_skill tool, offering exactly the skills that are on demand."""
    return {
        "name": "get_skill",
        "description": ("Retrieve the full content of an on-demand skill by name. Each "
                        "skill's purpose is listed under '## On-Demand Skills' in the "
                        "system prompt."),
        "input_schema": {
            "type": "object",
            "properties": {
                "skill_name": {
                    "type": "string",
                    "description": "Name of the skill to retrieve.",
                    "enum": list(skill_names),
                }
            },
            "required": ["skill_name"],
        },
    }


def _block_field(block, name, default=None):
    if isinstance(block, dict):
        return block.get(name, default)
    return getattr(block, name, default)


def _spoke_aloud(block) -> bool:
    """Whether a tool call is the model speaking through the speakers: speak,
    unless it asked for the file alone."""
    if _block_field(block, "name") != "speak":
        return False
    tool_input = _block_field(block, "input")
    return not (isinstance(tool_input, dict) and tool_input.get("play") is False)


class Agent:
    """One run. Create it, call run(), read status afterwards."""

    def __init__(self, *, settings, console, datadir, get_client, skills=None, learned=None,
                 save_thinking=False, result_file=None, dry_run=False, may_power_off=True):
        self.settings = settings
        self.console = console
        self.datadir = datadir
        self.get_client = get_client
        self.skills = skills  # a SkillStore with this run's modes applied, or None
        self.learned = learned if learned is not None else api.Learned()
        self.save_thinking = save_thinking
        self.result_file = result_file
        self.dry_run = dry_run

        # The live model settings. An upgrade changes them for the rest of the
        # run; the instruction's own values stay in self.settings.
        self.model = settings.model
        self.thinking_mode = settings.thinking_mode
        self.fast_mode = settings.fast_mode
        self.upgraded_from = None
        self.upgraded_call = None

        self.status = "completed"
        self.error = ""
        self.messages = []
        self.system_prompt = ""
        # The named system prompt this run was really sent: '' is the
        # built-in one, also when the instruction's own could not be read.
        self.prompt_name = ""
        self.run_facts = ""
        self.tools = {}
        self.client_tool_defs = []
        self.web_search = True
        self.web_fetch = True
        self.run_cost = costs.RunCost()
        self._speech_before = (hearing.spent(), speaking.spent())
        self.chat_stem = ""
        # Why the run is ending, once the person has ended its conversation
        # (an end word, or the empty reply) or the watch has, for nobody
        # being there (GONE): kept in its in-progress record, where the
        # watch reads it (watch.chat_ending).
        self.ending = ""
        # When the person's last spoken message was heard: kept in the record
        # too, where the watch takes it as a sign that they are still there
        # (watch.chat_heard).
        self.heard_at = ""
        self._transcript = None
        self._stop_run = False  # set when a reply to user_prompt ends the run
        # Set when the person ended the conversation by saying "bye", "shut
        # down" or "power off" out loud: the Pi is then powered off once the
        # run has been wound down. The word is kept for the line that says so.
        self.power_off = False
        self.power_off_word = ""
        # False for a conversation that must never do that (an interface
        # started with --no-power-off): such a word then only ends it.
        self.may_power_off = bool(may_power_off)
        # Whether the run came to its end by itself, neither stopped nor
        # failed. Noted as the winding down begins (_end_run), before a reply
        # that was cut off turns the run into an error: see _powers_off.
        self._ran_to_its_end = False
        # Whether the head has been taken to its home for the power-off, and
        # that been said (_rest_head): it is said once.
        self._head_rested = False
        # Whether the program says this run's replies itself (a conversation
        # that started with Hands-free on, see _freeze_run), and whether the
        # model has spoken with its tool since the person's last message.
        self.speaks_replies = False
        self._spoke_this_turn = False
        # Whether this run is told whose voice a spoken message was and how
        # it was spoken, in a line the program puts in front of the message
        # (a conversation that started with Hands-free on, see _freeze_run).
        self.voice_tags = False
        # Whether this run shows its work with the busy light (a conversation
        # that starts with Hands-free on, see run), and whether the light is on.
        self.shows_busy = False
        self._busy_on = False
        self._turn_text = ""
        self._truncated_note = ""
        self._drops_noted = None
        self._last_chat_save = 0.0
        self._started = time.monotonic()
        self._client = None
        self._pool_requests = queue.Queue()  # questions from tools on pool threads
        # With memory on for the instruction: where it is kept, and the note
        # that this run's conversation still has to be remembered.
        self.memory = (memory.Store(datadir, settings.memory_name)
                       if settings.memory else None)
        self._memory_entry = None

    # -- set-up ------------------------------------------------------------

    def _own_prompt_text(self):
        """The text of the instruction's named system prompt, or None for the
        built-in one. A prompt that is gone or cannot be read never stops a
        run: it is a warning, and the run is sent the built-in one."""
        self.prompt_name = ""
        wanted = self.settings.system_prompt
        if not wanted:
            return None
        root = self.datadir.prompts_dir
        try:
            text = system_prompts.read(root, wanted).strip()
        except (OSError, ValueError) as error:
            self.console.warn(f"The system prompt '{wanted}' could not be used: {error}. "
                              "This run uses the built-in one.")
            return None
        if not text:
            self.console.warn(f"The system prompt '{wanted}' is empty. "
                              "This run uses the built-in one.")
            return None
        self.prompt_name = system_prompts.find(root, wanted) or wanted
        return text

    def compose_system_prompt(self) -> str:
        """The base prompt (the instruction's own system prompt when it names
        one, else the built-in one), then every enabled skill, then the list
        of skills the model can fetch on demand."""
        base = prompts.base_system_prompt(self.settings.conversational,
                                          self._own_prompt_text())
        if self.skills is None:
            return base
        return self.skills.compose_system_prompt(base)

    def tool_registry(self) -> dict:
        """Every tool this run could offer, before the blocklist is applied."""
        registry = dict(available_tools())
        registry["user_prompt"] = Tool(
            definition=USER_PROMPT_TOOL, run=self._do_user_prompt, is_available=lambda: True)
        registry["conversation_cost"] = Tool(
            definition=CONVERSATION_COST_TOOL, run=self.do_conversation_cost,
            is_available=lambda: True)
        on_demand = self.skills.on_demand_names() if self.skills is not None else []
        if on_demand:
            registry["get_skill"] = Tool(
                definition=get_skill_tool(on_demand), run=self._do_get_skill,
                is_available=lambda: True, parallel_safe=True)
        if self.settings.memory:
            # A run with a memory can look into the earlier conversations of
            # its instruction (robot/recall.py). One without a memory is not
            # to know of the runs before it, and has no such tool.
            registry["search_chats"] = Tool(
                definition=recall.SEARCH_CHATS_TOOL, run=self._do_search_chats,
                is_available=lambda: True)
        if self.settings.meta:
            registry.update(meta.meta_tools(self))
        return registry

    def _do_search_chats(self, tool_input) -> str:
        """The search_chats tool: passages of earlier conversations of this
        run's instruction, and of no other. Its own conversation is left out."""
        return recall.search_tool(self.datadir, self.settings, tool_input or {}, self.chat_stem)

    def do_conversation_cost(self, tool_input=None) -> str:
        """The conversation_cost tool: what this run has cost up to now.

        The model's part is the run's own account (costs.RunCost). A call is
        put on it when it has ended and before its tools are run, so the call
        that asked for this tool is in the figure and the reply that follows
        is not. The speech part is an estimate from what was sent to the
        service since the run began, at the prices the two speech tools
        state; it is billed by xAI and is in no log.
        """
        spent = self.run_cost
        parts = []
        if not spent.had_usage:
            model_cost = 0.0
            parts.append("The model: no call of this conversation has reported what it "
                         "used, so nothing can be said about its cost yet.")
        else:
            model_cost = spent.total_cost
            tokens_in, tokens_out, cache_write, cache_read = spent.tokens()
            calls = spent.calls
            parts.append(
                f"The model: ${model_cost:.4f} for {calls} call{'s' if calls != 1 else ''} "
                f"({tokens_in:,} input, {tokens_out:,} output, {cache_write:,} cache-write "
                f"and {cache_read:,} cache-read tokens), the call that asked this "
                "included. The reply that follows is not in it yet.")
            if len(spent.per_model) > 1:
                split = ", ".join(f"{name} ${entry[0]:.4f}"
                                  for name, entry in spent.per_model.items())
                parts.append(f"By model: {split}.")
            unpriced = [name for name in spent.per_model
                        if models.get_pricing(name) is None]
            if unpriced:
                parts.append("No price is known for " + ", ".join(unpriced) + ", so its "
                             "calls are in the token counts and not in the dollars.")

        heard_seconds, heard_calls = (now - before for now, before
                                      in zip(hearing.spent(), self._speech_before[0]))
        spoken_chars, spoken_calls = (now - before for now, before
                                      in zip(speaking.spent(), self._speech_before[1]))
        heard_cost = heard_seconds * hearing.STT_DOLLARS_PER_SECOND
        spoken_cost = spoken_chars * speaking.TTS_DOLLARS_PER_CHAR
        speech_cost = heard_cost + spoken_cost
        if heard_calls or spoken_calls:
            parts.append(
                f"Speech (xAI, an estimate, billed separately): ${speech_cost:.4f}: hearing "
                f"${heard_cost:.4f} for {heard_seconds:.0f} seconds of sound in {heard_calls} "
                f"piece{'s' if heard_calls != 1 else ''}, speaking ${spoken_cost:.4f} for "
                f"{spoken_chars:,} characters in {spoken_calls} "
                f"sentence{'s' if spoken_calls != 1 else ''} or longer texts.")
        else:
            parts.append("Speech: nothing heard or spoken through the speech service in "
                         "this conversation.")
        parts.append(f"Together so far: about ${model_cost + speech_cost:.4f}.")
        return "\n".join(parts)

    def do_upgrade_model(self, tool_input=None) -> str:
        """The upgrade_model tool: move the rest of this run to a stronger model.

        Only the run changes. The instruction's own settings stay as they are,
        so its next run starts on its own model again.
        """
        target = self.settings.upgrade_target
        if target is None:
            target = dict(models.UPGRADE_DEFAULT_TARGET)
        if self.upgraded_from is not None:
            return f"Nothing changed - this run was already upgraded to {self.model}."
        if not target.get("model"):
            return "Nothing changed - no upgrade model is set for this instruction."
        if target["model"] == self.model:
            return f"Nothing changed - this run is already on {self.model}."

        before = self.model
        new_model = target["model"]
        level = models.upgrade_level_for(new_model, target.get("level"))
        fast = bool(target.get("fast")) and models.supports_fast_mode(new_model)
        self.upgraded_from = before
        self.upgraded_call = self.run_cost.calls
        self.model = new_model
        self.thinking_mode = models.upgrade_params_for(new_model, target.get("level"))[
            "thinking_mode"]
        self.fast_mode = fast
        detail = ", ".join(part for part in (level, "fast" if fast else "") if part)
        shown = f" ({detail})" if detail else ""
        self.console.note(f"Model upgraded for the rest of this run: {before} -> {new_model}"
                          f"{shown}, from call #{self.upgraded_call + 1} on.")
        self._startup_warnings()  # the new model's pricing may need a warning too
        return (f"Upgraded: {before} -> {new_model}{shown} for the rest of this run, from "
                "your next call on. The saved instruction is unchanged.")

    def _do_get_skill(self, tool_input) -> str:
        """The get_skill tool: the full text of an on-demand skill."""
        name = str(tool_input.get("skill_name", ""))
        body = self.skills.get_on_demand(name) if self.skills is not None else None
        if body is None:
            return f"Skill not found or not on-demand: {name}"
        # A skill may come with scripts or reference files. The model can only
        # use them through the shell, so say where they are.
        if self.skills.resources(name):
            body = f"{body.rstrip()}\n\n(This skill's bundled files are in: {self.skills.folder(name)})"
        return body

    def _freeze_run(self):
        """Fix the system prompt and tool list for the whole run.

        Both are part of what the prompt cache and the model's saved reasoning
        are tied to, so neither may change between calls of one run.
        """
        blocked = set(self.settings.blocked_tools or ())
        self.system_prompt = self.compose_system_prompt()
        self.tools = {name: tool for name, tool in self.tool_registry().items()
                      if name not in blocked}
        self.client_tool_defs = [tool.definition for tool in self.tools.values()]
        self.web_search = "web_search" not in blocked
        self.web_fetch = "web_fetch" not in blocked
        # Which instruction and which model: sent as a block of its own after
        # the shared prompt. It names the model the run starts on and, like
        # the rest, stays as it is even if the run is upgraded later.
        self.run_facts = prompts.run_paragraph(
            self.settings.name, self.model, can_upgrade="upgrade_model" in self.tools)
        # A conversation that starts with Hands-free on has its replies said
        # by the program, and is told so. Decided here, once, like the rest of
        # what the run is told: ticking the box later does not bring it on.
        self.speaks_replies = bool(
            self.settings.conversational and getattr(self.console, "hands_free", False)
            and speaking.available())
        if self.speaks_replies:
            self.run_facts += "\n\n" + prompts.hands_free_paragraph()
        # Such a conversation is also told whose voice a spoken message was
        # and how it was spoken: the program puts a line in front of the
        # message (robot.voicetag), and the run is told here what that line
        # is, and that it is a guess. Decided once as well: a run that was
        # not told gets no such line, whatever is ticked later.
        self.voice_tags = bool(
            self.settings.conversational and getattr(self.console, "hands_free", False)
            and hearing.available() and voicetag.wanted())
        if self.voice_tags:
            self.run_facts += "\n\n" + prompts.voice_paragraph()
        if self.memory is not None:
            # What the robot remembers differs from run to run as well, so it
            # travels in the same block, after the part that runs share.
            # It names the tool that looks into the earlier conversations
            # where this run has it, and the shell where it has not.
            told = self.memory.prompt_block(search="search_chats" in self.tools)
            self.run_facts = told + "\n\n" + self.run_facts

    def _mode_label(self) -> str:
        return models.mode_label(self.model, self.thinking_mode,
                                 thinking_budget=self.settings.thinking_budget)

    def fast_active(self) -> bool:
        return bool(self.fast_mode and models.supports_fast_mode(self.model)
                    and "speed" not in self.learned.unsupported)

    def _request_args(self) -> dict:
        return dict(
            model=self.model, system_prompt=self.system_prompt, messages=self.messages,
            client_tools=self.client_tool_defs, web_search=self.web_search,
            web_fetch=self.web_fetch,
            thinking_mode=self.thinking_mode, thinking_budget=self.settings.thinking_budget,
            fast_mode=self.fast_mode, learned=self.learned, run_facts=self.run_facts)

    def describe_request(self) -> str:
        kwargs, betas, _ = api.build_request(**self._request_args())
        return api.describe_request(kwargs, betas)

    def _start_chat_files(self):
        self.datadir.ensure()
        stem = chats.new_chat_name(self.settings.name)
        self.chat_stem = chats.claim_chat_stem(self.datadir.chats_dir, stem, os.getpid())
        self._transcript = chats.Transcript(self.datadir.chats_dir / f"{self.chat_stem}.txt")
        self._transcript.write(
            f"=== {self.chat_stem} | {self.model} | {self._mode_label()} ===\n"
            f"you> {self.settings.text}\n")
        self.console.set_transcript(self._transcript)
        if self.memory is not None:
            try:
                self._memory_entry = self.memory.begin(
                    self._transcript.path, os.getpid(), costs.current_boot_id(),
                    prompt=self.prompt_name)
            except OSError as error:
                self.console.warn(
                    f"This conversation cannot be noted for the memory: {error}")

    def _startup_warnings(self):
        for warning in (models.generic_pricing_warning(self.model),
                        models.unpriced_model_warning(self.model, fast=self.fast_active())):
            if warning:
                self.console.warn(warning)

    # -- the run -----------------------------------------------------------

    def run(self) -> str:
        """Run to the end. Returns "completed", "stopped" or "error"."""
        console = self.console
        console.input_wait_secs = 0.0
        self._started = time.monotonic()
        # A run's conversation is not over before it has begun: the interface
        # runs one run after another on the same Interrupts.
        console.interrupts.over = False
        # The interface runs one run after another in one program: this run's
        # speech is what is sent from here on.
        self._speech_before = (hearing.spent(), speaking.spent())
        self.messages = [{"role": "user", "content": self.settings.text}]
        # A conversation that starts with Hands-free on shows its work with
        # the busy light: lit from here to the run's end, except while it
        # waits for the person (_ask). Decided once, like what the run is
        # told: ticking the box later does not bring it on. Such a run is the
        # one conversation that listens (robot.single), so the light is its
        # own for as long as it lasts.
        # The program that starts the run has lit it already where the run
        # took that place (main.lit_from_the_start), and says so through the
        # console: the API library is loaded between there and here, seconds
        # on a Pi. The run takes the light as it finds it. Where the box was
        # cleared in those seconds the run shows nothing, and puts it out.
        lit = bool(getattr(console, "shows_busy", False))
        self.shows_busy = bool(not self.dry_run and self.settings.conversational
                               and getattr(console, "hands_free", False))
        console.shows_busy = self.shows_busy
        if lit and not self.shows_busy:
            light.BUSY.switch(False)
        self._busy_on = lit and self.shows_busy
        self._busy(True)
        try:
            if self.memory is not None and not self.dry_run:
                # Before the prompt is fixed: what is made up for here is
                # part of what this run is told.
                self._client = self.get_client()
                self._remember_unfinished()
            self._freeze_run()
            if self.dry_run:
                console.note(self.describe_request())
                return self.status
            # What the ear of each wait asks about the voices it hears, in a
            # run that is told of them: kept for the length of the run.
            console.voices = voicetag.Conversation() if self.voice_tags else None
            self._start_chat_files()
            # The record is there from the run's first moment, before any
            # call: the watch reads in it that a conversation listens, and
            # the first reply of one is seconds away.
            self._write_progress()
            self._startup_warnings()
            self._client = self.get_client()
            self._loop()
        except KeyboardInterrupt:
            self.status = "stopped"
        except Exception as error:
            self.status = "error"
            self.error = str(error) or type(error).__name__
            console.error(self.error)
        finally:
            try:
                try:
                    if not self.dry_run:
                        self._end_run()
                finally:
                    # Out when the run has been wound down, and before the Pi
                    # is powered off: nothing puts a light out after that.
                    self._busy(False)
                    console.shows_busy = False
                    console.voices = None
                if self._powers_off():
                    # After the cost is logged and the chat saved, never before.
                    # The head once more: at its home when the power goes.
                    self._rest_head()
                    power.power_off(console, self.power_off_word)
            finally:
                # The chat's record is closed last, so that what the power-off
                # says is in it: its warning above all, when the Pi could not
                # be powered off (the owner's word, 2026-12-28).
                self._close_record()
        return self.status

    def _powers_off(self) -> bool:
        """Whether this run ends with the Pi powered off: the person ended its
        conversation with a spoken word for that, and the run came to its end
        (it was not stopped and did not fail).

        A reply that was cut off before the word makes the run an error, for
        whoever reads its result. It does not keep the Pi on (the owner's
        word, 2026-12-28): the person said the word, and the goodbye has told
        them by then that the Pi is going off."""
        return not self.dry_run and self.power_off and self._ran_to_its_end

    def _rest_head(self):
        """Before a power-off the head goes to its home and stays there (the
        owner's word, 2026-12-29): the Pi is then off with the head where it
        waits, and the watch, whose looks go on until the system stops them,
        does not turn it to the person again (head.rest).

        Asked twice. As soon as the word has been heard, before the goodbye:
        the head stops following then. And once more when the run has been
        wound down, right before the power goes: that brings back a head that
        was turned meanwhile, where the winding down took long, and keeps the
        looks off it while the system stops. The second move is none where
        the head is at home already. A head that is not there, or that cannot
        be moved, stops nothing: not the goodbye and not the power-off."""
        try:
            if not head.available():
                return
            went = head.rest(wait=HEAD_REST_WAIT)
        except Exception as error:
            self.console.warn("The head could not be taken to its home: "
                              + (" ".join(str(error).split())[:200] or type(error).__name__))
            return
        if went and not self._head_rested:
            self._head_rested = True
            self.console.activity(f"The head is at its home ({head.in_words(went)}) and "
                                  "stays there: the Pi is about to be powered off.")

    def _busy(self, on):
        """Switch the busy light, in a run that shows one. A light that cannot
        be switched is said once and stops nothing."""
        if not self.shows_busy or on == self._busy_on:
            return
        self._busy_on = on
        problem = light.BUSY.switch(on)
        if problem:
            self.console.warn(light.BUSY_FAILED.format(problem=problem))

    def _ask(self, **how):
        """Ask the person, as console.ask does. The run waits meanwhile and
        its busy light is out; it is lit again with whatever comes back, for
        the work that follows: a reply, or the winding down."""
        self._busy(False)
        try:
            return self.console.ask(**how)
        finally:
            self._busy(True)

    def _interactive_convo(self) -> bool:
        """A conversation with a person at the keyboard.

        There the chat forgives: Ctrl-C and API errors return to the prompt
        instead of ending the run. An empty reply is not forgiven: it ends
        the conversation, as it does everywhere.
        """
        return self.settings.conversational and self.console.tty

    def _loop(self):
        console = self.console
        interrupts = console.interrupts
        messages = self.messages
        user_prompt_count = 0
        nudges = 0

        while True:
            if interrupts.stop.is_set() or self._stop_run:
                console.activity("Agent stopped.")
                self.status = "stopped"
                break

            # Never send a tool call without its result.
            history.repair_tool_pairs(messages)
            self.run_cost.calls += 1
            call_num = self.run_cost.calls
            console.call_header(call_num)
            if console.debug_on:
                console.debug_payload(self.describe_request())

            try:
                result = api.call_model(self._client, console, interrupts, **self._request_args())
            except Exception as error:
                if not self._interactive_convo():
                    raise
                console.error(str(error) or type(error).__name__)
                if not self._next_convo_message():
                    break
                continue

            self._account(result, call_num)
            self._note_dropped_thinking(result.dropped_thinking)

            if result.interrupted:
                console.end_line()
                if result.text:
                    messages.append({"role": "assistant", "content": result.text})
                if not self._after_interrupt():
                    break
                continue

            if result.stop_reason == "pause_turn":
                # A long server-side tool turn was paused: send it back as it
                # is and the API carries on from there.
                messages.append({"role": "assistant", "content": result.content})
                console.activity("Server-side tools paused the turn - resuming...")
                continue

            self._truncated_note = ""
            if result.stop_reason in ("max_tokens", "model_context_window_exceeded"):
                self._warn_truncated(result)

            tool_blocks = [block for block in result.content
                           if _block_field(block, "type") == "tool_use"]
            if result.stop_reason == "tool_use" and tool_blocks:
                if any(_spoke_aloud(block) for block in tool_blocks):
                    self._spoke_this_turn = True
                messages.append({"role": "assistant", "content": result.content})
                results, asked_user, interrupted = self._run_tools(tool_blocks, result.text)
                messages.append({"role": "user", "content": results})
                if asked_user:
                    user_prompt_count += 1
                    nudges = 0
                if interrupted and not self._after_interrupt():
                    break
                continue

            # The model ended its turn.
            console.end_line()
            clean_end = result.stop_reason == "end_turn"
            if self.settings.conversational and (result.text or console.tty):
                self._append_reply(result, clean_end)
                if not result.text:
                    console.note("(the reply had no text)")
                elif not result.interrupted:
                    self._say_reply(result.text)
                self._spoke_this_turn = False
                if not self._next_convo_message():
                    break
                continue

            # A model that has been asking through user_prompt and then just
            # stops has most likely forgotten to ask again: remind it.
            if user_prompt_count >= 2 and result.text and nudges < 3:
                nudges += 1
                messages.append({"role": "assistant", "content": result.text})
                messages.append({"role": "user", "content": NUDGE_TEXT})
                console.activity("Model forgot user_prompt - nudging...")
                continue

            self._append_reply(result, clean_end)
            break

    def _append_reply(self, result, clean_end):
        """Add the finished reply to the history.

        A reply that ended normally is kept whole, with its reasoning and any
        search results, so follow-up questions can use them. A reply that was
        cut off or refused is kept as text only.
        """
        if clean_end and result.content:
            self.messages.append({"role": "assistant", "content": result.content})
        elif result.text:
            self.messages.append({"role": "assistant", "content": result.text})

    def _say_reply(self, text):
        """In a conversation that started with Hands-free on, the program says
        the reply itself, so that the model need not call speak and then give
        the same words again: one call for a reply in place of two.

        Not when the box has been cleared since, and not when the model has
        spoken with its tool in this turn (an instruction that still asks for
        that is then heard once, as before). STOP or Ctrl-C cuts the speech
        short; the conversation goes on. Whatever goes wrong, it goes on."""
        console = self.console
        if not (self.speaks_replies and getattr(console, "hands_free", False)) \
                or self._spoke_this_turn or not text.strip():
            return
        try:
            with console.interrupts.raisable():
                speaking.say(text.strip())
        except KeyboardInterrupt:
            console.interrupts.clear()
        except Exception as error:
            console.warn(f"The reply could not be spoken: {error}")

    def _after_interrupt(self) -> bool:
        """After Ctrl-C. True to carry on (with the person's next message)."""
        console = self.console
        if self._interactive_convo() and not console.interrupts.stop.is_set():
            console.interrupts.clear()
            console.note("(stopped)")
            return self._next_convo_message()
        console.activity("Agent stopped by user.")
        self.status = "stopped"
        return False

    def _next_convo_message(self) -> bool:
        """Ask the person for the next message. False when the conversation ends."""
        console = self.console
        self._save_chat()
        pressed_ctrl_c = False
        while True:
            reply = self._ask()
            if reply is INTERRUPTED:
                if pressed_ctrl_c:
                    break
                pressed_ctrl_c = True
                console.note("(press Ctrl-C again, or type exit, to end the conversation)")
                continue
            pressed_ctrl_c = False
            if reply is None:
                if console.interrupts.gone.is_set():
                    # The watch's word that nobody is there any more. The
                    # record says at once that this conversation listens no
                    # longer and is only finishing: the watch leaves it to
                    # its remembering then (watch.chat_ending).
                    self._ended_by_person(GONE)
                break  # nobody is there to answer
            if reply == "":
                self._ended_by_person("the person's empty reply")
                break  # the empty reply ends a conversation, typed or not
            word = convo_end_word(reply)
            if word:
                self._ended_by_person(f"the person's word '{word}'")
                if console.last_reply_heard:
                    self.power_off = self.may_power_off and word in POWER_OFF_WORDS
                    self.power_off_word = word if self.power_off else ""
                    if self.power_off:
                        self._rest_head()  # home, and no more following, from the word on
                    self._say_farewell(word)
                break
            if getattr(console, "last_reply_heard", False):
                self._heard_now()
            self.messages.append({"role": "user", "content": self._with_voice(reply)})
            return True
        console.activity("Conversation ended.")
        return False

    def _with_voice(self, reply):
        """A message as the model gets it. A spoken one, in a run that is
        told of voices, has the program's line about the voice in front of
        it: whose it was taken for, and how it was spoken (robot.voicetag).
        The line is a block of its own, so that the person's words stay
        theirs alone; a message with nothing to tell of is its words and
        nothing else, as a typed one always is."""
        console = self.console
        if not (self.voice_tags and getattr(console, "last_reply_heard", False)):
            return reply
        voice = getattr(console, "last_voice", None)
        line = voice.tag() if voice is not None else ""
        if not line:
            return reply
        return [{"type": "text", "text": line}, {"type": "text", "text": reply}]

    def _own_farewell(self, word):
        """Have the model choose the goodbye: one more call, in the conversation.

        Returns its words, already shown as its reply. '' when they cannot be
        had (the call failed, or the reply is not a plain sentence to speak):
        the fixed sentence is said then. None when STOP cut the call short.
        """
        console = self.console
        messages = self.messages
        asked = {"role": "user", "content": (
            FAREWELL_REQUEST_POWER_OFF if self.power_off else FAREWELL_REQUEST
        ).format(word=word)}

        def take_back():
            # By identity: a call may have trimmed the history in place.
            messages[:] = [message for message in messages if message is not asked]

        history.repair_tool_pairs(messages)
        messages.append(asked)
        self.run_cost.calls += 1
        call_num = self.run_cost.calls
        console.call_header(call_num)
        if console.debug_on:
            console.debug_payload(self.describe_request())
        try:
            result = api.call_model(self._client, console, console.interrupts,
                                    **self._request_args())
        except Exception as error:
            take_back()
            console.end_line()
            console.warn("The robot could not choose its own goodbye: "
                         f"{str(error) or type(error).__name__}")
            return ""
        self._account(result, call_num)
        self._note_dropped_thinking(result.dropped_thinking)
        console.end_line()
        if result.interrupted:
            take_back()
            console.interrupts.clear()  # STOP or Ctrl-C: no goodbye, the end as asked
            return None
        words = (result.text or "").strip()
        called_tool = any(_block_field(block, "type") == "tool_use"
                          for block in result.content or ())
        if result.stop_reason != "end_turn" or called_tool or not words:
            # Not something to speak. No tool is run for a goodbye.
            take_back()
            return ""
        self._append_reply(result, True)
        return words

    def _say_farewell(self, word):
        """The robot's last words when the person said goodbye out loud: shown,
        and spoken where the robot has a voice. The model chooses them; the
        program speaks them. Whatever goes wrong, the conversation still ends.

        Before a power-off the person must hear that the Pi is going off, not
        only that the conversation is over (the owner's word, 2026-12-28).
        Where the robot's own goodbye leaves that out, the program adds the
        owner's sentence that says it; where it says that the Pi is NOT
        going off, the owner's fixed goodbye is spoken in its place."""
        console = self.console
        words = self._own_farewell(word)
        if words is None:
            return
        if not words:
            words = FAREWELL_POWER_OFF if self.power_off else FAREWELL
            console.note(LABEL + words)
        elif self.power_off:
            said = power_off_said(words)
            if said == DENIED:
                words = FAREWELL_POWER_OFF
                console.note(LABEL + words)
            elif not said:
                console.note(LABEL + POWER_OFF_SENTENCE)
                words = f"{words} {POWER_OFF_SENTENCE}"
        if not speaking.available():
            return
        try:
            with console.interrupts.raisable():
                speaking.say(words)
        except KeyboardInterrupt:
            console.interrupts.clear()  # STOP or Ctrl-C: the goodbye is cut short
        except Exception as error:
            console.warn(f"The goodbye could not be spoken: {error}")

    # -- tools -------------------------------------------------------------

    def _result(self, block, content, is_error=False) -> dict:
        result = {"type": "tool_result", "tool_use_id": _block_field(block, "id"),
                  "content": content}
        if is_error:
            result["is_error"] = True
        return result

    def _run_tool(self, block) -> dict:
        """Run one tool call and build the result that goes back to the model."""
        name = _block_field(block, "name", "")
        tool_input = _block_field(block, "input")
        if not isinstance(tool_input, dict):
            tool_input = {}
        if name in (self.settings.blocked_tools or ()):
            return self._result(block, BLOCKED_TEXT.format(name=name))
        tool = self.tools.get(name)
        if tool is None:
            return self._result(block, f"Unknown tool: {name}", is_error=True)
        if name != "user_prompt":
            self.console.tool_line(
                name, json.dumps(tool_input, ensure_ascii=False) if tool_input else "")
        try:
            output = tool.run(tool_input)
        except Exception as error:
            # Tell the model what went wrong instead of ending the run.
            return self._result(
                block, f"Error executing {name}: {type(error).__name__}: {error}", is_error=True)
        if not isinstance(output, (str, list)):
            output = str(output)
        return self._result(block, output)

    def _run_tools(self, tool_blocks, turn_text):
        """Run a turn's tool calls. Returns (results, asked_user, interrupted).

        Tools marked parallel_safe run together first; the rest run one at a
        time in the order the model gave. Every call gets a result, run or not.
        """
        console = self.console
        interrupts = console.interrupts
        self._turn_text = turn_text or ""
        for block in tool_blocks:
            console.tool_call_json(json.dumps(
                {"tool": _block_field(block, "name"), "id": _block_field(block, "id"),
                 "input": _block_field(block, "input")}, indent=2, ensure_ascii=False,
                default=str))

        results = [None] * len(tool_blocks)
        parallel, sequential = [], []
        for index, block in enumerate(tool_blocks):
            tool = self.tools.get(_block_field(block, "name", ""))
            (parallel if tool is not None and tool.parallel_safe else sequential).append(
                (index, block))

        interrupted = False
        if parallel:
            if len(parallel) > 1:
                console.activity(f"Running {len(parallel)} tools in parallel...")
            interrupted = self._run_parallel(parallel, results)

        asked_user = False
        for index, block in sequential:
            if interrupted or interrupts.pending() or self._stop_run:
                interrupted = interrupted or interrupts.pending()
                results[index] = self._result(block, NOT_RUN_TEXT)
                continue
            try:
                with interrupts.raisable():
                    results[index] = self._run_tool(block)
            except KeyboardInterrupt:
                interrupted = True
                results[index] = self._result(block, "[Interrupted by the user]", is_error=True)
            if _block_field(block, "name") == "user_prompt":
                asked_user = True
        return results, asked_user, interrupted

    def _run_parallel(self, items, results) -> bool:
        """Run parallel-safe tools on a thread pool. True if interrupted."""
        interrupts = self.console.interrupts
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=len(items))
        futures = {executor.submit(self._run_tool, block): (index, block)
                   for index, block in items}
        pending = set(futures)
        interrupted = False
        try:
            # A timed wait, so Ctrl-C is noticed while tools are still running.
            while pending:
                done, pending = concurrent.futures.wait(pending, timeout=0.2)
                for future in done:
                    index, block = futures[future]
                    try:
                        results[index] = future.result()
                    except BaseException as error:  # never lose a result slot
                        results[index] = self._result(
                            block, f"Error: {type(error).__name__}: {error}", is_error=True)
                if interrupts.pending():
                    interrupted = True
                self._serve_pool_requests()
        finally:
            executor.shutdown(wait=False)
            self._drop_pool_requests()
        return interrupted

    def stop_requested(self) -> bool:
        """Whether this run has been told to end (not merely interrupted)."""
        return self._stop_run or self.console.interrupts.stop.is_set()

    def ask_from_pool(self, question):
        """Have the person asked a question on behalf of a tool on a pool thread.

        Only the main thread may read the terminal, so the question is queued
        for it and this waits for the reply. Returns the reply, or None when
        nobody answered.
        """
        box = {"done": threading.Event(), "reply": None}
        self._pool_requests.put((question, box))
        while not box["done"].wait(0.2):
            if self.stop_requested():
                return None
        return box["reply"]

    def _serve_pool_requests(self):
        """Main thread: ask the person whatever pool-thread tools have queued."""
        console = self.console
        while True:
            try:
                question, box = self._pool_requests.get_nowait()
            except queue.Empty:
                return
            reply = None
            try:
                reply = self._ask(question=question)
                if reply is INTERRUPTED:
                    reply = None
            finally:
                box["reply"] = reply or None
                box["done"].set()

    def _drop_pool_requests(self):
        """Answer any question still queued with 'nobody answered'."""
        while True:
            try:
                _, box = self._pool_requests.get_nowait()
            except queue.Empty:
                return
            box["done"].set()

    def _do_user_prompt(self, tool_input) -> str:
        """The user_prompt tool: ask the person and return their reply."""
        console = self.console
        message = str(tool_input.get("message", ""))
        reply = self._ask(question=message, preface=self._turn_text)
        if reply is INTERRUPTED:
            reply = None
        if not reply:
            self._stop_run = True
            return "[User submitted empty response - stopping agent]"
        if convo_end_word(reply) == EXIT_WORD:
            self._stop_run = True
            return "[User typed 'exit' - stopping the agent]"
        return reply

    # -- accounting and wind-down -------------------------------------------

    def _params(self) -> str:
        return ", ".join(models.param_summary(
            self.model, self.thinking_mode, fast_active=self.fast_active(),
            upgraded_from=self.upgraded_from, upgraded_call=self.upgraded_call,
            thinking_budget=self.settings.thinking_budget))

    def _working_seconds(self) -> float:
        """Run time, not counting time spent waiting on the person."""
        return max(0.0, time.monotonic() - self._started - self.console.input_wait_secs)

    def _account(self, result, call_num):
        if result.usage:
            update, long_context_warning = self.run_cost.add_call(result.usage, self.model)
            self.console.cost(call_num, costs.cost_line(update))
            if long_context_warning:
                self.console.warn(long_context_warning)
            # Rewritten after every call, so a run that is killed still gets
            # its cost-log line at the next start.
            self._write_progress()
        if time.monotonic() - self._last_chat_save >= _CHAT_SAVE_SECONDS:
            self._save_chat()

    def _write_progress(self):
        """Save the in-progress record: what the cost-log line would say if
        the run ended now, whether it is ending, and whether it listens."""
        warning = costs.progress_write(
            self.datadir.runs_dir, os.getpid(), self.run_cost, model=self.model,
            params=self._params(), seconds=self._working_seconds(),
            instruction=self.settings.name, chat=self.chat_stem,
            boot_id=costs.current_boot_id(), ending=self.ending, heard=self.heard_at,
            listening=self._listens())
        if warning:
            self.console.warn(warning)

    def _listens(self) -> bool:
        """Whether this is a conversation that listens: Convo on, and
        Hands-free on as its box stands now. Between two of its waits its
        microphone is closed, and it is still one: the watch starts no
        conversation of its own beside it (watch.listening_elsewhere)."""
        return bool(self.settings.conversational
                    and getattr(self.console, "hands_free", False))

    def _heard_now(self):
        """The person has just been heard saying a message: say so in the
        record at once. The watch ends its conversation when nobody has been
        seen for a minute, and a person who is talking to the robot is there
        even when the camera misses them."""
        self.heard_at = time.strftime("%Y-%m-%d %H:%M:%S")
        if not self.dry_run:
            self._write_progress()

    def _ended_by_person(self, why):
        """The person has ended the conversation: say so in the record at once,
        before the goodbye and the remembering. The watch then knows that the
        conversation no longer listens, and does not tell somebody who has
        just ended it, and left, that it will stop listening. The same when
        the watch itself has ended it because nobody was there (GONE): from
        that moment it is one that is only finishing, which the watch leaves
        to finish."""
        self.ending = why
        # Nothing is left for the watch's word to end: it must not cut the
        # goodbye or the remembering short (console.Interrupts.over).
        self.console.interrupts.over = True
        if not self.dry_run:
            self._write_progress()

    def _note_dropped_thinking(self, dropped):
        # Said once per run for each distinct shape, not on every call.
        if dropped and dropped != self._drops_noted:
            self._drops_noted = dropped
            count, reasons = dropped
            self.console.activity(
                f"API dropped {count} replayed thinking block(s): "
                f"{api.thinking_drop_reason(reasons)}. The model continues without that "
                "reasoning (not billed; the text and tool history is intact).")

    def _warn_truncated(self, result):
        unfinished_tool = any(_block_field(block, "type") == "tool_use"
                              for block in result.content or ())
        self._truncated_note = (
            f"the model's reply was cut off (stop_reason={result.stop_reason})"
            + ("; its unfinished tool call was not run" if unfinished_tool else ""))
        if result.stop_reason == "max_tokens":
            cap = self.learned.output_caps.get(self.model) or models.output_cap_for(self.model)
            why = (f"it filled the whole {cap:,}-token output window {self.model} allows "
                   "per call (thinking included)")
        else:
            why = "it filled the whole output window the call allows"
        note = self._truncated_note
        self.console.warn(f"{note[0].upper()}{note[1:]}: {why}. The turn ends here - "
                          "ask for smaller steps.")

    def _save_chat(self):
        if not self.chat_stem:
            return
        self._last_chat_save = time.monotonic()
        try:
            tools = list(self.client_tool_defs) + models.server_tools(
                self.model, self.learned.unsupported, web_search=self.web_search,
                web_fetch=self.web_fetch)[0]
            system_prompt = "\n\n".join(part for part in (self.system_prompt, self.run_facts)
                                        if part)
            payload = chats.chat_payload(
                name=self.chat_stem, messages=self.messages, tools=tools,
                system_prompt=system_prompt, instruction=self.settings.name,
                model=self.model, thinking_mode=self.thinking_mode,
                save_thinking=self.save_thinking)
            chats.save_chat_json(self.datadir.chats_dir / f"{self.chat_stem}.json", payload)
        except Exception as error:
            self.console.activity(f"Could not save the chat: {error}")

    def _write_result_file(self):
        """The run's outcome, for a parent run that is waiting on this one."""
        if not self.result_file:
            return
        try:
            with open(self.result_file, "w", encoding="utf-8", newline="\n") as handle:
                json.dump({
                    "instruction": self.settings.name,
                    "status": self.status,
                    "error": self.error,
                    "final_text": history.final_assistant_text(self.messages),
                }, handle, ensure_ascii=False, indent=1)
        except OSError as error:
            self.console.warn(f"Could not write result file: {error}")

    # -- memory --------------------------------------------------------------

    def _remember(self, entry, ended=None) -> bool:
        """One noted conversation into the memory. Its cost joins this run's."""
        console = self.console
        # The keeper is told who the robot was told it is. A conversation held
        # under a named system prompt was told that prompt's first paragraph;
        # with the prompt gone since, the built-in lines have to do.
        character = None
        if entry.get("prompt"):
            try:
                character = prompts.character(
                    system_prompts.read(self.datadir.prompts_dir, entry["prompt"]))
            except (OSError, ValueError):
                pass
        try:
            calls, model = memory.remember(
                self.memory, entry, self._client, console, console.interrupts,
                ended=ended, learned=self.learned, character=character)
        except memory.MemoryFailed as error:
            self._count_memory_calls(error.calls, error.model)
            console.warn(f"The conversation was not put into memory: {error}. "
                         "The next start tries again.")
            return False
        self._count_memory_calls(calls, model)
        return True

    _MEMORY_CALLS = {"changes": "Remembered", "whole": "Written whole",
                     "shortened": "Shortened", "unchanged": "Remembered"}
    # A call whose reply left the memory's text as it was says so: the
    # conversation is remembered (the diary has its entry), with nothing new.
    _MEMORY_NOTES = {"unchanged": ", nothing new for the memory"}

    def _count_memory_calls(self, calls, model):
        """The remembering's calls join this run's cost, one line each."""
        for what, usage in calls:
            update, _ = self.run_cost.add_call(usage, model)
            self.console.activity(f"{self._MEMORY_CALLS.get(what, what)}, by {model}"
                                  f"{self._MEMORY_NOTES.get(what, '')}: "
                                  f"{costs.cost_line(update).strip()}")

    def _remember_unfinished(self):
        """Waking up: conversations that ended without being remembered (the
        power went, the program was killed) are made up for first."""
        try:
            waiting = self.memory.unfinished(
                costs.process_is_robot, costs.current_boot_id(), os.getpid())
        except OSError:
            return
        for entry in waiting:
            self.console.note("Remembering an earlier conversation first...")
            try:
                self._remember(entry)
            except KeyboardInterrupt:
                raise
            except Exception as error:
                self.console.warn(f"An earlier conversation could not be remembered: {error}")

    def _fall_asleep(self):
        """The run is over: put its conversation into the memory."""
        entry, self._memory_entry = self._memory_entry, None
        if entry is None or self._client is None:
            return
        console = self.console
        if console.interrupts.stop.is_set():
            # The program is being closed. The note stays, and the next start
            # does the remembering.
            console.note("This conversation will be remembered at the next start.")
            return
        console.interrupts.clear()
        console.note("Remembering this conversation...")
        try:
            self._remember(entry, ended=datetime.datetime.now())
        except KeyboardInterrupt:
            console.interrupts.clear()
            console.note("Stopped: this conversation will be remembered at the next start.")

    def _restore_upgrade(self):
        """Hook: an upgraded run goes back to the instruction's own model."""

    def _end_run(self):
        """Wind the run down. Every step is best-effort: none may stop the rest."""
        console = self.console
        console.end_line()
        # Asked before the next lines: a run whose last reply was cut off is
        # an error from here on, and it still came to its end.
        self._ran_to_its_end = self.status == "completed"
        if self.status == "completed" and self._truncated_note:
            self.status = "error"
            self.error = self._truncated_note
        if console.interrupts.gone.is_set() and not self.ending:
            # Told that nobody is there while it was not waiting for a reply
            # of the conversation's (a single task, a tool's question): the
            # record says that it is finishing here too.
            try:
                self._ended_by_person(GONE)
            except Exception:
                pass
        # From here the run only winds down, however it came to its end: the
        # watch's word, should it come now, abandons none of it.
        console.interrupts.over = True
        # The note of a power-off comes before the remembering, which reads the
        # chat's file. Remembering comes before the cost: what it costs belongs
        # on the run's line.
        steps = (self._note_power_off, self._fall_asleep, self._log_cost, self._clear_progress,
                 self._restore_upgrade, self._write_result_file, self._save_chat,
                 self._index_chats)
        for step in steps:
            try:
                step()
            except Exception as error:
                try:
                    console.activity(f"{step.__name__} failed: {error}")
                except Exception:
                    pass

    def _index_chats(self):
        """Have this conversation taken into what search_chats looks through,
        by a program of its own that nothing waits for (robot/recall.py). Not
        before a power-off, and not where the program is being closed: the
        next conversation's end, or the next search, makes up for it."""
        if "search_chats" not in self.tools or self._powers_off() \
                or self.console.interrupts.stop.is_set():
            return
        recall.index_in_background(self.datadir)

    def _close_record(self):
        """Close the chat's .txt: the last thing a run does (see run). What
        the console shows after this is in no file."""
        if self._transcript is not None:
            self.console.set_transcript(None)
            self._transcript.close()

    def _note_power_off(self):
        """Say in the chat's record that the Pi is about to be powered off,
        before the remembering reads it (see POWER_OFF_NOTE)."""
        if self._powers_off():
            self.console.note(POWER_OFF_NOTE.format(word=self.power_off_word))

    def _log_cost(self):
        written, note = costs.log_run(
            self.datadir.costlog_file, self.run_cost, model=self.model, params=self._params(),
            seconds=self._working_seconds(), instruction=self.settings.name,
            chat=self.chat_stem)
        if note:
            # A run that spent money but could not be logged must not be hidden
            # by --no-activity.
            (self.console.activity if written else self.console.warn)(note)

    def _clear_progress(self):
        warning = costs.progress_clear(self.datadir.runs_dir, os.getpid())
        if warning:
            self.console.warn(warning)
