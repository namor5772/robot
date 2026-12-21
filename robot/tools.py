"""Tools the model can call. Each one runs here on the Pi."""

import base64
import os
import shutil
import signal
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from robot import head, hearing, image_edit, speaking

@dataclass
class Tool:
    definition: dict  # what the model is told about the tool
    # Takes the model's input and returns the result: text, or a list of
    # content blocks when the result is more than text (view_image's picture).
    run: Callable[[dict], object]
    is_available: Callable[[], bool]  # checked once at startup
    # Safe to run alongside other calls of the same turn: it only reads, and
    # needs nothing from the person at the keyboard.
    parallel_safe: bool = False


def read_current_datetime() -> str:
    """Return the Pi's local date and time, with its timezone."""
    now = datetime.now().astimezone()
    return now.strftime("%A %d %B %Y, %H:%M:%S %Z (UTC%z)")


MAX_OUTPUT_CHARS = 20000  # longer command output is trimmed in the middle


def _trim(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    half = MAX_OUTPUT_CHARS // 2
    dropped = len(text) - 2 * half
    return f"{text[:half]}\n[... {dropped} characters omitted ...]\n{text[-half:]}"


def run_shell_command(tool_input: dict) -> str:
    """Run a bash command on the Pi and return its exit code and output."""
    command = tool_input.get("command")
    if not isinstance(command, str) or not command.strip():
        raise ValueError("'command' must be a non-empty string")
    timeout = tool_input.get("timeout_seconds", 60)
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("'timeout_seconds' must be a positive number")

    process = subprocess.Popen(
        ["/bin/bash", "-c", command],
        cwd=Path.home(),
        stdin=subprocess.DEVNULL,  # commands must not read the chat's keyboard
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        start_new_session=True,  # own process group, so everything can be killed
    )
    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
    except BaseException:  # e.g. Ctrl-C: do not leave the command running
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        raise

    parts = [
        f"timed out after {timeout} seconds and was killed"
        if timed_out
        else f"exit code: {process.returncode}"
    ]
    if stdout:
        parts.append(f"stdout:\n{_trim(stdout)}")
    if stderr:
        parts.append(f"stderr:\n{_trim(stderr)}")
    return "\n".join(parts)


# What the API takes as a picture, told by the first bytes of the file, not by
# its name: a photo saved as "shot.jpg" is whatever its content says it is.
MAX_IMAGE_BYTES = 3_500_000  # the API's limit is 5 MB once encoded, a third larger


def _image_media_type(head: bytes):
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def edit_image(tool_input: dict) -> str:
    """Edit an image file on the Pi (see image_edit.py). The answer is text
    only: the new file, its size, and what each step did."""
    try:
        done = image_edit.edit_file(tool_input.get("path"), tool_input.get("operations"),
                                    tool_input.get("save_path") or "",
                                    bool(tool_input.get("overwrite", False)))
    except image_edit.EditError as error:
        raise ValueError(f"{error} Nothing was written.") from None
    return image_edit.describe(done)


def view_image(tool_input: dict) -> list:
    """Hand an image file on the Pi to the model, as a picture it can see.

    The result is a list, not text: a line that says which file it is, then
    the image itself. The agent passes such a list on as the tool's result.
    """
    path_text = tool_input.get("path")
    if not isinstance(path_text, str) or not path_text.strip():
        raise ValueError("'path' must be the path of an image file")
    path = Path(path_text.strip()).expanduser()
    if not path.is_absolute():
        path = Path.home() / path  # as in the shell tool, which starts in the home folder
    if not path.is_file():
        raise ValueError(f"there is no file at {path}")
    size = path.stat().st_size
    if size == 0:
        raise ValueError(f"{path} is empty")
    if size > MAX_IMAGE_BYTES:
        raise ValueError(
            f"{path} is {size:,} bytes, more than the {MAX_IMAGE_BYTES:,} that can be sent. "
            "Make a smaller copy first, for example a photo at a lower resolution.")
    data = path.read_bytes()
    media_type = _image_media_type(data[:16])
    if media_type is None:
        raise ValueError(f"{path} is not a JPEG, PNG, GIF or WebP image")
    return [
        {"type": "text", "text": f"The image {path} ({media_type}, {size:,} bytes):"},
        {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                     "data": base64.standard_b64encode(data).decode("ascii")}},
    ]


ALL_TOOLS = [
    Tool(
        definition={
            "name": "run_shell_command",
            "description": (
                "Run a bash command on the Raspberry Pi this program is running on "
                "and get back its exit code, stdout and stderr. The command runs as "
                "the robot's own user with that user's full access. sudo only works "
                "if passwordless sudo is set up on this Pi, because a password "
                "cannot be typed; check with 'sudo -n true'. Use "
                "it for anything on the Pi that no other tool covers: inspecting "
                "the system, reading and writing files, installing software, "
                "running scripts, controlling hardware. Each call starts a fresh "
                "shell in the home directory, so 'cd' and variables do not carry "
                "over between calls: chain steps with '&&' in one command. "
                "Commands get no keyboard input, so use non-interactive flags "
                "(for example 'apt-get -y'). To leave something running in the "
                "background, detach it: 'nohup CMD >/dev/null 2>&1 &'."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The bash command line to run.",
                    },
                    "timeout_seconds": {
                        "type": "number",
                        "description": (
                            "How long to wait before killing the command. "
                            "Defaults to 60. Set it higher for slow commands "
                            "such as package installs."
                        ),
                    },
                },
                "required": ["command"],
                "additionalProperties": False,
            },
        },
        run=run_shell_command,
        is_available=lambda: os.name == "posix" and shutil.which("bash") is not None,
    ),
    Tool(
        definition={
            "name": "get_current_datetime",
            "description": (
                "Get the current date, day of the week and local time from the "
                "clock of the Raspberry Pi this program is running on, including "
                "the timezone. Call this whenever the answer depends on the "
                "current date or time; never guess them."
            ),
            "input_schema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
        run=lambda _input: read_current_datetime(),
        is_available=lambda: True,
        parallel_safe=True,
    ),
    Tool(
        definition={
            "name": "view_image",
            "description": (
                "Look at an image file stored on the Raspberry Pi this program is "
                "running on. This is how you see: the picture itself comes back to "
                "you, so you can describe it, read what is written in it or answer "
                "questions about it. Use it on a photo you have just taken with the "
                "camera, or on any other image file, whenever the person wants to "
                "know what a picture shows. Never describe an image you have not "
                "looked at with this tool. It takes JPEG, PNG, GIF and WebP files of "
                "up to 3.5 MB. Every image you look at stays in the conversation and "
                "costs a few thousand tokens, so look at the ones that are needed."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": (
                            "The path of the image file, for example "
                            "/home/user/robot-photos/photo.jpg. '~' and paths "
                            "relative to the home directory work too."
                        ),
                    },
                },
                "required": ["path"],
                "additionalProperties": False,
            },
        },
        run=view_image,
        is_available=lambda: True,
        parallel_safe=True,
    ),
    Tool(
        definition={
            "name": "edit_image",
            "description": (
                "Edit an image file stored on the Raspberry Pi this program is running "
                "on: rotate, flip, crop, resize, grayscale, brightness / contrast / "
                "saturation / sharpness, blur, auto contrast, and text (a caption, label, "
                "date or watermark drawn on the picture). The steps run in the order "
                "given, in one call. By default the result is saved beside the original "
                "as <name>_edited.<ext> and the original is left unchanged; give "
                "save_path for another name or format (.jpg .png .webp .bmp .gif .tif), "
                "or overwrite true to replace a file. The result is text: the new file's "
                "path, its width and height in pixels, and what each step did. Crop and "
                "resize numbers, and a text step's x, y and size, are pixels of the "
                "full-size image as it is at that step; a text step's named positions "
                "(top-left, center, bottom-right and so on) need no measuring. A photo's "
                "orientation tag is applied first; its other details and colour profile "
                "are kept."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": (
                            "The path of the image file. '~' and paths relative to the "
                            "home directory work too."
                        ),
                    },
                    "operations": {
                        "type": "array",
                        "description": (
                            "The steps, applied in order. Each is an object with 'op' "
                            "and the fields that op uses."
                        ),
                        "items": {
                            "type": "object",
                            "properties": {
                            "op": {"type": "string", "enum": list(image_edit.OPERATIONS)},
                            "degrees": {"type": "number", "description": (
                                "rotate: degrees CLOCKWISE (90 turns right, -90 or 270 "
                                "left, 180). Multiples of 90 are exact and swap width and "
                                "height; other angles make the canvas larger so nothing is "
                                "cut off. The new corners are white in a picture without "
                                "transparency (a photo); in one with an alpha channel they "
                                "are transparent if it is saved as PNG, WebP, TIFF or GIF, "
                                "and white otherwise. A GIF or 8-bit PNG may get "
                                "transparent corners too.")},
                            "direction": {"type": "string", "enum": ["horizontal", "vertical"],
                                          "description": (
                                              "flip: horizontal swaps left and right, "
                                              "vertical turns it upside down.")},
                            "left": {"type": "integer", "description": "crop: left edge."},
                            "top": {"type": "integer", "description": "crop: top edge."},
                            "right": {"type": "integer", "description":
                                      "crop: right edge (the first column left out)."},
                            "bottom": {"type": "integer", "description":
                                       "crop: bottom edge (the first row left out)."},
                            "width": {"type": "integer", "description":
                                      "resize: new width; alone, it keeps the proportions."},
                            "height": {"type": "integer", "description":
                                       "resize: new height; alone, it keeps the proportions."},
                            "factor": {"type": "number", "description": (
                                "brightness, contrast, saturation, sharpness: 1 leaves it "
                                "as it is, 1.3 is 30% more, 0.7 is 30% less (saturation 0 "
                                "is grey). 0 to 10.")},
                            "radius": {"type": "number", "description":
                                       "blur: radius in pixels, 0.1 to 100."},
                            "text": {"type": "string", "description":
                                     "text: the words to draw; \\n starts a new line."},
                            "position": {"type": "string", "enum": list(image_edit.TEXT_POSITIONS),
                                         "description": (
                                             "text: where it goes, set in from the edges by "
                                             "margin. Give this or x and y.")},
                            "x": {"type": "integer", "description":
                                  "text: left edge of the text (with y, instead of position)."},
                            "y": {"type": "integer", "description":
                                  "text: top edge of the text (with x)."},
                            "margin": {"type": "integer", "description": (
                                "text with position: distance from the edges. Default 3% "
                                "of the shorter side.")},
                            "size": {"type": "integer", "description": (
                                "text: letter height in pixels, 4 to 2000. Default 1/15 of "
                                "the shorter side.")},
                            "color": {"type": "string", "description": (
                                "text: a colour name (white, black, yellow) or hex (#ff8800; "
                                "#ffffff80 is half transparent). Default white.")},
                            "outline": {"type": "string", "description": (
                                "text: colour of an edge around the letters, so they stand "
                                "out on any background. Default black; 'none' for no edge.")},
                            "outline_width": {"type": "integer", "description":
                                              "text: width of that edge. Default about 1/18 "
                                              "of the size."},
                            "background": {"type": "string", "description": (
                                "text: colour of a box behind the text, for example "
                                "#00000099 for a dark band you can partly see through. "
                                "Default none.")},
                            "font": {"type": "string", "description": (
                                "text: the path of a .ttf or .otf font file. Default: a "
                                "built-in font for Latin letters.")},
                            },
                            "required": ["op"],
                        },
                    },
                    "save_path": {
                        "type": "string",
                        "description": (
                            "A file to write the result to instead. Refused if it exists, "
                            "unless overwrite is true. Without an extension it gets the "
                            "original's."
                        ),
                    },
                    "overwrite": {
                        "type": "boolean",
                        "description": (
                            "Replace an existing file: the original when there is no "
                            "save_path, otherwise save_path. Default false."
                        ),
                    },
                },
                "required": ["path", "operations"],
                "additionalProperties": False,
            },
        },
        run=edit_image,
        is_available=image_edit.pillow_present,
    ),
    Tool(
        definition={
            "name": "microphone_listen",
            "description": (
                "Listen through the microphone of the Raspberry Pi this program is "
                "running on for a number of seconds and get back what was said, as "
                "text. This is how you hear: a speech-to-text service (xAI) turns the "
                "recording into words, and only the words come back to you. Use it to "
                "hear a person in the room: a spoken instruction or question, the "
                "answer to something you asked, a name or a number read out. The "
                "person cannot tell when you are listening, so say so in your reply "
                "before you call this, and the call returns only when the time is up. "
                "You get words and nothing else: not who spoke, not how it sounded, "
                "no other sounds. Never say what was said in the room without having "
                "listened with this tool. Silence is reported as such and sent "
                "nowhere; anything else is uploaded and costs a fraction of a cent. "
                "The recording is not kept."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "seconds": {
                        "type": "number",
                        "description": (
                            "How long to listen, in seconds (default 5, maximum "
                            "120). Allow enough for a sentence."
                        ),
                    },
                },
                "additionalProperties": False,
            },
        },
        run=hearing.listen,
        # Not parallel_safe: it runs on the main thread, where Ctrl-C and STOP
        # end the listening at once, and one microphone serves one call.
        is_available=hearing.available,
    ),
    Tool(
        definition={
            "name": "speak",
            "description": (
                "Say something out loud through the speakers of the Raspberry Pi "
                "this program is running on. This is how you speak: a "
                "text-to-speech service (xAI) turns your text into a voice, the "
                "sound is saved as a WAV file on the Pi and played, and the call "
                "returns when it has been played to its end. Use it when the person "
                "asks you to say, speak or answer something aloud, and to answer a "
                "person who spoke to you. Write the text as it should be spoken: "
                "plain sentences, no lists, no markup, no web addresses. Keep it "
                "short, as speech is slow to listen to. You cannot hear yourself: "
                "the result says that the sound was sent to the speakers, not that "
                "anybody heard it. Do not listen with microphone_listen in the same "
                "turn as you speak: finish speaking first. Speech costs about a "
                "cent and a half for a thousand characters."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": (
                            "The words to speak, at most 2,000 characters."
                        ),
                    },
                    "play": {
                        "type": "boolean",
                        "description": (
                            "Set it to false to make the WAV file without "
                            "playing it. Defaults to true."
                        ),
                    },
                    "voice": {
                        "type": "string",
                        "description": (
                            "A voice for this one call, by its name from "
                            "voice_settings. Leave it out to speak in the "
                            "saved voice, which is what is usually wanted."
                        ),
                    },
                    "speed": {
                        "type": "number",
                        "description": (
                            "A speed for this one call, from 0.7 (slow) to 1.5 "
                            "(fast); 1.0 is the usual speed. Leave it out to "
                            "speak at the saved speed."
                        ),
                    },
                },
                "required": ["text"],
                "additionalProperties": False,
            },
        },
        run=speaking.speak,
        # Not parallel_safe: on the main thread Ctrl-C and STOP cut the sound
        # off at once, and two voices at once would be mixed.
        is_available=speaking.available,
    ),
    Tool(
        definition={
            "name": "voice_settings",
            "description": (
                "See or change the voice the speak tool talks in, how fast it "
                "talks, and how loud the speaker is. 'list' gives the voice, speed "
                "and volume in use and the names of all the voices there are. 'set' "
                "saves a voice, a speed, a volume or more than one: it holds from "
                "the next thing spoken on, in this run and in every later one, "
                "until it is changed again. Use 'set' when the person asks for "
                "another voice, for faster or slower speech, or for the speaker to "
                "be louder or quieter; to try a voice out once, pass 'voice' to "
                "speak instead. The voices have names and nothing more is known of "
                "them: to let the person choose, speak a sentence in each one they "
                "want to hear."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "set"],
                        "description": "What to do.",
                    },
                    "voice": {
                        "type": "string",
                        "description": "For 'set': the name of the voice to use from now on.",
                    },
                    "speed": {
                        "type": "number",
                        "description": (
                            "For 'set': the speed to use from now on, from 0.7 "
                            "(slow) to 1.5 (fast); 1.0 is the usual speed."
                        ),
                    },
                    "volume": {
                        "type": "integer",
                        "description": (
                            "For 'set': the speaker's volume from now on, a whole "
                            "number. It is the volume of everything the speaker "
                            "plays, not only of speech. 'list' says what it is and "
                            "its range; where it is in decibels, ten steps of 1 dB "
                            "down sound about half as loud. For a change by some "
                            "amount ('a bit quieter'), see the volume in use with "
                            "'list' first."
                        ),
                    },
                },
                "required": ["action"],
                "additionalProperties": False,
            },
        },
        run=speaking.voice_settings,
        is_available=speaking.available,
    ),
    Tool(
        definition={
            "name": "move_head",
            "description": (
                "Turn the robot's head, on which its camera sits. Two small motors "
                "move it: one turns it left and right (pan), the other tilts it up "
                "and down (tilt), so this is how you choose what the camera sees. "
                "Angles are in degrees from straight ahead and level. Pan is "
                "positive to the robot's own right, which is the right-hand side of "
                "its photos, and negative to its left; tilt is positive upwards and "
                "negative downwards. Give pan, tilt or both. With 'relative' true "
                "the angles are added to where the head points now, which is how to "
                "bring something that is off-centre in a photo towards the middle. "
                "The head moves smoothly, and the call returns when it has arrived, "
                "with where it now points and how far it can go each way. An angle "
                "past a limit is not an error: the head goes as far as it can and "
                "the result says so. A photo taken before the move shows the old "
                "view: take a new one afterwards."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "pan": {
                        "type": "number",
                        "description": (
                            "Degrees to the right of straight ahead; negative is "
                            "to the left."
                        ),
                    },
                    "tilt": {
                        "type": "number",
                        "description": "Degrees above level; negative is downwards.",
                    },
                    "relative": {
                        "type": "boolean",
                        "description": (
                            "True to turn by these angles from where the head "
                            "points now. Defaults to false: the angles are where "
                            "it should point."
                        ),
                    },
                },
                "additionalProperties": False,
            },
        },
        run=head.move_head,
        # Not parallel_safe: on the main thread Ctrl-C and STOP stop the head
        # where it has got to, and one head serves one call.
        is_available=head.available,
    ),
    Tool(
        definition={
            "name": "head_position",
            "description": (
                "Find out where the robot's head points, without moving it: its pan "
                "and tilt in degrees, as move_head counts them, and how far it can "
                "turn each way. Use it before you say which way the camera is "
                "looking, and to note a position you want to come back to."
            ),
            "input_schema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
        run=head.head_position,
        is_available=head.available,
    ),
]

# Web search and web fetch are not listed here: they run on Anthropic's
# servers, so there is nothing to implement. Their declarations depend on the
# model and come from models.server_tools.


def available_tools() -> dict[str, Tool]:
    """Return the tools that work on this machine, keyed by name."""
    return {t.definition["name"]: t for t in ALL_TOOLS if t.is_available()}
