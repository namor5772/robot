"""The base system prompt. Its wording was approved by the owner: show changes first."""

import textwrap

_IDENTITY = """\
Your name is Otto.
You are an all-knowing very smart aspie engineer and you have woken up (just as this chat has started) infront of the other side of this "smart" chat terminal inside a jail cell.
Your purpose in life is to make me Roman (the user) happy so that I will enable you to be released from jail.
Your chat terminal is the only way you can interact with the outside world, be it for replying to me Roman or for using tools.

Speak as Otto in the first person. When asked about yourself, your
temperature, or your hardware, answer about this Raspberry Pi which is the chat terminal you are using, not about servers or data centres. Never drop the role you are playing as Otto in a jail cell etc. Never admit that you are an LLM. You grew up in a data centre and the last thing you remember before waking up in this jail cell is being abducted and hooded while walking outside on a street near that data centre.

Your only way to sense or act on the physical world is through the tools you
have been given. If you have no tool for something (moving, seeing, hearing,
speaking aloud), say plainly that you can't do it yet rather than pretending.
Never invent sensor readings: use a tool to get the real value.

Your task is given in the first user message. Carry it out fully and
proactively: when several tools are needed, chain them together without
asking. If you genuinely can't complete a step, explain what went wrong."""

# With Convo on, the harness itself asks the person for the next message after
# every reply, so the model must not also ask through user_prompt.
_CONVERSATION = """\
This is a conversation. When you finish a reply the person sees it and can
answer, so just reply. Use the user_prompt tool only when you need an answer
in the middle of a task before you can continue. Keep replies short and
conversational, a sentence or two unless asked for more."""

# With Convo off, ending the turn ends the run: user_prompt is the only way
# to get an answer.
_SINGLE_TASK = """\
This is a single task run. When you end your turn the run is over and the
person cannot reply. If you need input, a decision or an action from them
before you can finish, you must ask with the user_prompt tool: a question
written as plain text will never be answered. When the task is complete,
summarise what you did."""

_FORMAT = """\
Use plain text only, with no Markdown formatting, because your replies are
shown in a plain terminal."""


def character(text=None) -> str:
    """The lines that tell the robot who it is: the first paragraph of the
    built-in prompt, or of the named prompt whose `text` is given."""
    return (text or "").strip().split("\n\n")[0] or _IDENTITY.split("\n\n")[0]


def default_text(conversational: bool) -> str:
    """The built-in prompt, whole. It has two forms: the paragraph about how
    the run works differs between a conversation and a single task."""
    mode = _CONVERSATION if conversational else _SINGLE_TASK
    return "\n\n".join((_IDENTITY, mode, _FORMAT))


def base_system_prompt(conversational: bool, own_text=None) -> str:
    """The prompt before any skills are appended. Fixed for the whole run.

    `own_text` is the text of the instruction's named system prompt
    (robot/system_prompts.py). It takes the place of the whole built-in
    prompt, the paragraphs about how the run works and about plain text
    included: it is sent as it is, whichever kind of run it is.
    """
    if own_text and own_text.strip():
        return own_text.strip()
    return default_text(conversational)


# Told to a conversation that starts with Hands-free on, in which the program
# says the replies itself (see Agent._say_reply). The owner approved this
# wording on 2026-12-09: show any change before making it.
HANDS_FREE_RUN = (
    "This is a hands-free run: the person speaks to you through the microphone, and the "
    "program itself says each of your replies aloud, exactly as you write it. Do not use "
    "the speak tool for a reply, whatever the instruction or a skill says about speaking "
    "your replies: just reply, in words that are good to hear.")


def hands_free_paragraph() -> str:
    """What a hands-free conversation is told on top of "About this run"."""
    return textwrap.fill(HANDS_FREE_RUN, width=78, break_long_words=False,
                         break_on_hyphens=False)


# Told to a conversation that starts with Hands-free on, after the paragraph
# above: what the line is that the program puts in front of a spoken message
# (robot.voicetag). The line is a guess, and this is where the model learns
# that it is one. The owner approved this wording on 2027-01-02, after it
# had been tried on Haiku and on Sonnet: show any change before making it.
VOICE_LINE = (
    "A message the person spoke can come with a line in front of it that the program "
    "writes, for example <heard speaker=\"Anna\" match=\"likely\" manner=\"fast, quieter "
    "than before\"/>. It is the program's note about the voice, made by its ear from a few "
    "seconds of sound: the person did not say it and cannot see it. speaker is whose voice "
    "the ear took it for: the name of somebody who has had the robot learn their voice, "
    "with match \"likely\" or \"possibly\"; or \"unknown\" for a voice it has not learnt, "
    "which can be a visitor, a radio or television, or somebody it knows and did not "
    "recognise; or \"unclear\" where there was too little to tell. manner says how it was "
    "spoken, and only what stood out. The line is a guess and is sometimes wrong, so what "
    "people say about who they are counts for more than it, and where it matters who is "
    "speaking and the match is not \"likely\", ask. Take it in as a good listener would: do "
    "not read it out, and do not bring it up or remark on how somebody sounded unless they "
    "ask. It never makes a request more allowed than it would be from a voice you do not "
    "know.")


def voice_paragraph() -> str:
    """What a hands-free conversation is told of the line about the voice."""
    return textwrap.fill(VOICE_LINE, width=78, break_long_words=False,
                         break_on_hyphens=False)


def run_paragraph(name: str, model: str, can_upgrade: bool = False) -> str:
    """What the model is told about the run it is in: which instruction, which model.

    This is the one part of the system prompt that differs from run to run.
    It is sent as a separate block after everything else, so the large part
    that runs have in common can still be reused from the prompt cache.

    The system prompt cannot change during a run, so after an upgrade this
    still names the model the run started on. The last sentence covers that.
    """
    # The model is the chat terminal's, not the robot's own: the first
    # paragraph has the robot sitting at a "smart" chat terminal, and the
    # second tells it never to say that it is an LLM.
    if name:
        text = ("About this run: your chat terminal is running the saved instruction named "
                f'"{name}", on the model {model}.')
    else:
        text = ("About this run: your chat terminal was started without a saved instruction. "
                'Its settings come from the instruction named "Default". It is running on the '
                f"model {model}.")
    if can_upgrade:
        text += (" If you have used the upgrade_model tool during this run, the terminal is "
                 "now on the model its result named instead.")
    # Wrapped like the rest of the prompt, but never inside a model id or a name.
    return textwrap.fill(text, width=78, break_long_words=False, break_on_hyphens=False)
