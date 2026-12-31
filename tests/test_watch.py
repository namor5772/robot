"""The watch: the instruction it makes, one look with stand-ins for the
camera, the model and the speakers, the switch, and the timer deploy.sh
writes. Nothing is photographed, sent or spoken."""

import io
import json
import math
import os
import subprocess
import tempfile
import unittest
import wave
from datetime import datetime
from pathlib import Path
from unittest import mock

from robot import instructions, main, system_prompts, watch
from robot.datastore import DataDir
from robot.skills import SkillStore
from tests.test_autostart import ScriptCase

REPO = Path(__file__).resolve().parent.parent


class WatchCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.datadir = DataDir(self.folder / "data")
        self.datadir.ensure()
        self.work = self.folder / "work"
        # No conversation unless a test asks for one, and never a real one:
        # on the Pi the real functions would start an interface, and end the
        # one the owner's watch has started. The detector is the default one
        # unless a test chooses.
        patch = mock.patch.dict(os.environ, {watch.WORK_ENV: str(self.work), watch.CHAT_ENV: "",
                                             watch.DETECTOR_ENV: "", watch.FOLLOW_ENV: "",
                                             watch.AIM_ENV: "", watch.QUICK_ENV: ""})
        patch.start()
        self.addCleanup(patch.stop)
        self.chat_is_running = False
        self.chat_is_ending = False  # the person has ended it: it only finishes
        self.heard = None  # when the running chat last heard the person speak
        self.chats = []
        # What the conversation does when it is told gently that nobody is
        # there: "" is gone at once (as one that is closed), "takes" ends,
        # stays and is remembered, "deaf" goes on listening.
        self.gently = ""

        def start(name):
            self.chats.append(("start", name))
            self.chat_is_running = True
            self.chat_is_ending = False
            return f"started the chat '{name}'"

        def end(gently=False):
            if gently and self.gently and self.chat_is_running:
                self.chats.append(("end", "gently"))
                self.chat_is_ending = self.gently == "takes"
                return True
            was, self.chat_is_running = self.chat_is_running, False
            if was:
                self.chats.append(("end",))
            return was

        for name, stand_in in (("start_chat", start), ("end_chat", end),
                               ("chat_running", lambda: self.chat_is_running),
                               ("chat_ending",
                                lambda: self.chat_is_running and self.chat_is_ending),
                               ("chat_heard",
                                lambda: self.heard if self.chat_is_running else None)):
            patch = mock.patch.object(watch, name, stand_in)
            patch.start()
            self.addCleanup(patch.stop)
        self.said = []
        self.photos = []
        self.timer_calls = []

    def timer(self, *words):
        self.timer_calls.append(" ".join(words))
        return 0, "active"

    def on(self):
        return watch.switch_on(self.datadir, timer=self.timer)

    def look(self, answer="PERSON", *, photo=None, ask=None, say=None, in_use=None, minute=0,
             second=0, tick=False):
        def take(path):
            self.photos.append(path)
            path.write_bytes(b"jpeg")

        return watch.look(
            self.datadir, photo=photo or take, ask=ask or (lambda picture, work: answer),
            say=say or self.said.append, in_use=in_use or (lambda: ""),
            now=datetime(2026, 12, 8, 12, minute, second), tick=tick)


class TheAnswer(unittest.TestCase):
    def test_one_word_either_way(self):
        self.assertEqual(watch.verdict("PERSON"), watch.PERSON)
        self.assertEqual(watch.verdict("NOBODY"), watch.NOBODY)

    def test_small_letters_and_a_full_stop_do_not_matter(self):
        self.assertEqual(watch.verdict(" person.\n"), watch.PERSON)
        self.assertEqual(watch.verdict("**Nobody**"), watch.NOBODY)

    def test_neither_word_or_both_is_no_answer(self):
        for answer in ("", "I cannot tell.", "PERSON or NOBODY", "personal", "somebody"):
            self.assertIsNone(watch.verdict(answer), answer)


class TheInstruction(WatchCase):
    def test_on_makes_the_instruction_and_its_prompt(self):
        told = self.on()
        self.assertIn("Made the system prompt 'Watch'.", told)
        self.assertIn("Made the instruction 'Watch' (claude-haiku-5-5).", told)
        self.assertEqual(system_prompts.read(self.datadir.prompts_dir, "Watch"),
                         watch.PROMPT_TEXT)
        entry = instructions.load_instructions(self.datadir)["Watch"]
        settings, warnings = instructions.settings_from_entry("Watch", entry)
        self.assertEqual(warnings, [])
        self.assertEqual(settings.model, "claude-haiku-5-5")
        self.assertEqual(settings.system_prompt, "Watch")
        self.assertFalse(settings.meta or settings.conversational or settings.memory)

    def test_the_run_is_offered_view_image_and_nothing_else(self):
        self.on()
        entry = instructions.load_instructions(self.datadir)["Watch"]
        settings, _ = instructions.settings_from_entry("Watch", entry)
        store = SkillStore(self.datadir.skills_dir)
        store.load()
        with mock.patch.object(main, "available_tools",
                               return_value=["run_shell_command", "get_current_datetime",
                                             "view_image", "microphone_listen", "speak",
                                             "voice_settings"]):
            self.assertEqual(main.offered_tool_names(settings, store), ["view_image"])

    def test_every_skill_there_is_is_switched_off_for_it(self):
        for name in ("take-photo", "weather"):
            folder = self.datadir.skills_dir / name
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: A skill.\nmode: enabled\n---\n\nText.\n",
                encoding="utf-8")
        self.on()
        entry = instructions.load_instructions(self.datadir)["Watch"]
        self.assertEqual(entry["skill_modes"], {"take-photo": "disabled", "weather": "disabled"})
        store = SkillStore(self.datadir.skills_dir)
        store.load()
        self.assertEqual(store.apply_instruction_modes(entry["skill_modes"]), [])
        self.assertEqual([skill["mode"] for skill in store.skills.values()],
                         ["disabled", "disabled"])

    def test_what_the_owner_has_changed_is_left_alone(self):
        self.on()
        library = instructions.load_instructions(self.datadir)
        library["Watch"]["text"] = "My own words."
        instructions.save_instructions(self.datadir, library)
        system_prompts.write(self.datadir.prompts_dir, "Watch", "My own prompt.")
        watch.switch_off(self.datadir, timer=self.timer)
        told = self.on()
        self.assertFalse([line for line in told if line.startswith("Made")])
        self.assertEqual(instructions.load_instructions(self.datadir)["Watch"]["text"],
                         "My own words.")
        self.assertEqual(system_prompts.read(self.datadir.prompts_dir, "Watch").strip(),
                         "My own prompt.")

    def test_the_other_instructions_stay(self):
        instructions.save_instructions(self.datadir, {"Mine": {"text": "Hello"}})
        self.on()
        self.assertEqual(sorted(instructions.load_instructions(self.datadir)), ["Mine", "Watch"])


class OneLook(WatchCase):
    def test_switched_off_nothing_is_done(self):
        worked, line = self.look()
        self.assertEqual((worked, line), (True, "the watch is off: no look"))
        self.assertEqual((self.photos, self.said), ([], []))

    def test_the_first_look_says_what_it_sees(self):
        self.on()
        worked, line = self.look("PERSON")
        self.assertTrue(worked)
        self.assertEqual(line, "person: said 'Let us have a chat'")
        self.assertEqual(self.said, ["Let us have a chat"])
        self.assertEqual(self.photos, [self.work / "photo.jpg"])
        self.assertEqual(watch.read_state(self.datadir),
                         {"seen": "person", "since": "2026-12-08 12:00:00",
                          "boot": watch.boot_id()})

    def test_after_a_restart_of_the_pi_the_first_look_speaks_and_starts_the_chat(self):
        # What was seen is a file on the card and outlasts a restart, but
        # whoever sits there after one has no conversation.
        self.on()
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: "JustChat"}):
            with mock.patch.object(watch, "boot_id", lambda: "before"):
                self.look("PERSON")
                worked, line = self.look("PERSON", minute=1)
                self.assertEqual(line, "person, as before")
            self.chat_is_running = False  # it went with the Pi
            with mock.patch.object(watch, "boot_id", lambda: "after"):
                self.assertEqual(watch.read_state(self.datadir), {})
                worked, line = self.look("PERSON", minute=2)
                self.assertEqual(line, "person: started the chat 'JustChat'")
                worked, line = self.look("PERSON", minute=3)
                self.assertEqual(line, "person, as before")
        self.assertEqual(self.chats, [("start", "JustChat"), ("start", "JustChat")])

    def test_a_state_written_before_there_was_a_boot_id_in_it_is_forgotten_on_the_pi(self):
        (self.datadir.root / watch.STATE_NAME).write_text(
            '{"seen": "person", "since": "2026-12-09 06:00:11"}', encoding="utf-8")
        with mock.patch.object(watch, "boot_id", lambda: "this-start"):
            self.assertEqual(watch.read_state(self.datadir), {})
        with mock.patch.object(watch, "boot_id", lambda: ""):  # no such file: Windows
            self.assertEqual(watch.read_state(self.datadir)["seen"], "person")

    def test_the_same_again_is_not_said_again(self):
        self.on()
        self.look("PERSON")
        self.assertEqual(self.look("PERSON"), (True, "person, as before"))
        self.assertEqual(self.said, ["Let us have a chat"])

    def test_a_change_is_said_each_way(self):
        self.on()
        for answer in ("NOBODY", "NOBODY", "PERSON", "NOBODY"):
            self.look(answer)
        self.assertEqual(self.said, ["I see nobody so I'll stop listening", "Let us have a chat",
                                     "I see nobody so I'll stop listening"])

    def test_switched_on_again_it_says_what_it_sees_once_more(self):
        self.on()
        self.look("NOBODY")
        watch.switch_off(self.datadir, timer=self.timer)
        self.on()
        self.look("NOBODY")
        self.assertEqual(self.said, ["I see nobody so I'll stop listening",
                                     "I see nobody so I'll stop listening"])

    def test_the_model_is_given_the_photo_that_was_taken(self):
        self.on()
        given = []
        self.look(ask=lambda picture, work: given.append((picture, work)) or "NOBODY")
        self.assertEqual(given, [(self.work / "photo.jpg", self.work)])

    def test_while_the_microphone_is_in_use_it_looks_and_holds_the_sentence(self):
        self.on()
        worked, line = self.look("PERSON", in_use=lambda: "the microphone")
        self.assertEqual((worked, line),
                         (True, "person, not said yet: the microphone in use"))
        self.assertEqual(len(self.photos), 1)
        self.assertEqual(self.said, [])
        # Not written down as said, so the first look that is free says it.
        self.assertEqual(watch.read_state(self.datadir), {})
        self.look("PERSON", in_use=lambda: "the speakers")
        self.assertEqual(self.said, [])
        self.look("PERSON")
        self.assertEqual(self.said, ["Let us have a chat"])

    def test_a_change_that_went_back_while_it_was_held_is_never_said(self):
        self.on()
        self.look("NOBODY")
        self.look("PERSON", in_use=lambda: "the microphone")
        self.assertEqual(self.look("NOBODY"), (True, "nobody, as before"))
        self.assertEqual(self.said, ["I see nobody so I'll stop listening"])

    def test_nothing_is_asked_about_the_sound_when_nothing_is_to_be_said(self):
        self.on()
        self.look("PERSON")
        asked = []
        self.look("PERSON", in_use=lambda: asked.append(1) or "the microphone")
        self.assertEqual(asked, [])

    def test_no_photo_is_a_look_that_failed(self):
        self.on()

        def no_photo(path):
            raise watch.LookFailed("no photo: the camera did not deliver a picture")

        asked = []
        worked, line = self.look(photo=no_photo, ask=lambda *a: asked.append(a) or "PERSON")
        self.assertEqual((worked, line),
                         (False, "no photo: the camera did not deliver a picture"))
        self.assertEqual((asked, self.said), ([], []))

    def test_a_run_that_failed_changes_nothing(self):
        self.on()
        self.look("PERSON")

        def failed(picture, work):
            raise watch.LookFailed("the run failed: no network")

        self.assertEqual(self.look(ask=failed), (False, "the run failed: no network"))
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")
        self.assertEqual(self.said, ["Let us have a chat"])

    def test_an_answer_that_is_neither_word_changes_nothing(self):
        self.on()
        self.look("PERSON")
        worked, line = self.look("I am not sure\nwhat this is.")
        self.assertEqual((worked, line), (False, "no clear answer: I am not sure what this is."))
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")

    def test_a_sentence_that_could_not_be_said_is_tried_at_the_next_look(self):
        self.on()

        def mute(text):
            raise RuntimeError("xAI could not be reached")

        worked, line = self.look("PERSON", say=mute)
        self.assertEqual(
            (worked, line),
            (False, "person, but it could not be said: xAI could not be reached"))
        self.assertEqual(watch.read_state(self.datadir), {})
        self.look("PERSON")
        self.assertEqual(self.said, ["Let us have a chat"])


class TheConversation(WatchCase):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(os.environ, {watch.CHAT_ENV: "JustChat"})
        patch.start()
        self.addCleanup(patch.stop)
        self.on()

    def test_the_instruction_is_justchat_unless_another_is_named(self):
        self.assertEqual(watch.chat_instruction(), "JustChat")
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: " Other "}):
            self.assertEqual(watch.chat_instruction(), "Other")
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: ""}):
            self.assertEqual(watch.chat_instruction(), "")
        os.environ.pop(watch.CHAT_ENV)
        self.assertEqual(watch.chat_instruction(), "JustChat")

    def test_somebody_who_comes_into_view_gets_the_chat_and_no_sentence_of_the_watchs(self):
        # The conversation greets by itself: the owner's word on 2026-12-09.
        order = []
        self.look("NOBODY")
        worked, line = self.look("PERSON", say=lambda text: order.append(text))
        self.assertEqual((worked, line), (True, "person: started the chat 'JustChat'"))
        self.assertEqual(self.chats, [("start", "JustChat")])
        self.assertEqual(order, [])
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")

    def test_with_no_chat_to_start_the_watch_still_greets(self):
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: ""}):
            worked, line = self.look("PERSON")
        self.assertEqual(line, "person: said 'Let us have a chat'")
        self.assertEqual(self.chats, [])

    def test_nobody_in_view_starts_none(self):
        self.look("NOBODY")
        self.assertEqual(self.chats, [])

    def test_a_person_who_stays_gets_one_chat_not_one_a_minute(self):
        self.look("PERSON")
        self.look("PERSON", minute=1)
        self.look("PERSON", minute=2)
        self.assertEqual(self.chats, [("start", "JustChat")])

    def test_while_another_run_has_the_microphone_no_chat_is_started_yet(self):
        worked, line = self.look("PERSON", in_use=lambda: "the microphone")
        self.assertEqual(line, "person, no chat yet: the microphone in use")
        self.assertEqual(self.chats, [])
        self.look("PERSON", minute=1)
        self.assertEqual(self.chats, [("start", "JustChat")])

    def test_the_chat_needs_no_speech_of_the_watchs_to_start(self):
        def mute(text):
            raise RuntimeError("no network")

        self.look("PERSON", say=mute)
        self.assertEqual(self.chats, [("start", "JustChat")])

    def test_the_chat_is_ended_when_nobody_has_been_seen_for_three_minutes(self):
        self.look("PERSON")
        listening = lambda: "the microphone"  # the chat has it
        for minute in (1, 2, 3):
            worked, line = self.look("NOBODY", in_use=listening, minute=minute)
            self.assertEqual(line, "nobody, not said yet: the microphone in use")
        self.assertEqual(self.chats, [("start", "JustChat")])
        worked, line = self.look("NOBODY", in_use=listening, minute=4)
        self.assertEqual(
            line, "nobody, not said yet: the microphone in use; ended the chat: nobody for 3 min")
        self.assertEqual(self.chats, [("start", "JustChat"), ("end",)])
        # With the microphone free again the watch says what it sees.
        self.look("NOBODY", minute=5)
        self.assertEqual(self.said, ["I see nobody so I'll stop listening"])

    def test_with_yoloe_the_chat_ends_a_minute_after_the_first_look_that_misses(self):
        # The owner's word on 2026-12-10; the looks every twenty seconds since
        # 2026-12-11.
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON (YOLOE 0.80)")
            listening = lambda: "the microphone"
            for second in (20, 40):
                self.look("NOBODY (YOLOE 0.01)", in_use=listening, second=second)
            worked, line = self.look("NOBODY (YOLOE 0.01)", in_use=listening, minute=1)
            self.assertEqual(self.chats, [("start", "JustChat")])  # 40 s: not yet
            worked, line = self.look("NOBODY (YOLOE 0.01)", in_use=listening, minute=1,
                                     second=20)
        self.assertEqual(line, "nobody, not said yet: the microphone in use (YOLOE 0.01); "
                               "ended the chat: nobody for 1 min")
        self.assertEqual(self.chats, [("start", "JustChat"), ("end",)])

    def test_a_look_that_falls_a_second_or_two_short_of_the_minute_still_ends_it(self):
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            listening = lambda: "the microphone"
            self.look("NOBODY", in_use=listening, second=20)  # the count starts here
            self.look("NOBODY", in_use=listening, minute=1, second=16)  # 56 s
            self.assertEqual(self.chats, [("start", "JustChat")])
            worked, line = self.look("NOBODY", in_use=listening, minute=1, second=18)  # 58 s
        self.assertTrue(line.endswith("ended the chat: nobody for 1 min"), line)

    def test_one_look_that_misses_the_person_does_not_end_it(self):
        self.look("PERSON")
        listening = lambda: "the microphone"
        for minute, answer in enumerate(("NOBODY", "NOBODY", "PERSON", "NOBODY", "NOBODY",
                                         "PERSON", "NOBODY"), start=1):
            self.look(answer, in_use=listening, minute=minute)
        self.assertEqual(self.chats, [("start", "JustChat")])

    def test_a_chat_the_person_ended_is_not_started_again_while_they_stay(self):
        self.look("PERSON")
        self.chat_is_running = False  # they said stop
        self.look("PERSON", minute=1)
        self.look("PERSON", minute=2)
        self.assertEqual(self.chats, [("start", "JustChat")])
        # Gone and back: greeted again, and a new chat.
        self.look("NOBODY", minute=3)
        self.look("PERSON", minute=4)
        self.assertEqual(self.chats, [("start", "JustChat"), ("start", "JustChat")])

    def test_after_a_chat_the_person_ended_themselves_their_leaving_is_not_announced(self):
        # They said stop and then walked away: "I'll stop listening" would
        # tell them nothing. The owner's word on 2026-12-09.
        self.look("PERSON")
        self.chat_is_running = False  # they said stop
        self.look("PERSON", minute=1)
        worked, line = self.look("NOBODY", minute=2)
        self.assertEqual((worked, line),
                         (True, "nobody: nothing said, no conversation was running"))
        self.assertEqual(self.said, [])
        self.assertEqual(watch.read_state(self.datadir)["seen"], "nobody")
        worked, line = self.look("NOBODY", minute=3)
        self.assertEqual(line, "nobody, as before")
        # Back again: a new chat, as ever.
        self.look("PERSON", minute=4)
        self.assertEqual(self.chats, [("start", "JustChat"), ("start", "JustChat")])
        self.assertEqual(self.said, [])

    def test_nobody_at_the_first_look_is_not_announced_either(self):
        worked, line = self.look("NOBODY")
        self.assertEqual(line, "nobody: nothing said, no conversation was running")
        self.assertEqual(self.said, [])

    def test_a_chat_the_watch_ended_is_announced_once_and_only_then(self):
        self.look("PERSON")
        listening = lambda: "the microphone"
        for minute in (1, 2, 3, 4):
            self.look("NOBODY", in_use=listening, minute=minute)
        self.assertEqual(self.chats, [("start", "JustChat"), ("end",)])
        worked, line = self.look("NOBODY", minute=5)
        self.assertEqual(line, "nobody: said 'I see nobody so I'll stop listening'")
        self.assertFalse((self.work / "chat_ended.txt").exists())
        # The next time they leave after a chat of their own ending: nothing.
        self.look("PERSON", minute=6)
        self.chat_is_running = False
        worked, line = self.look("NOBODY", minute=7)
        self.assertEqual(line, "nobody: nothing said, no conversation was running")
        self.assertEqual(self.said, ["I see nobody so I'll stop listening"])

    def test_back_before_the_sentence_was_said_it_is_no_longer_owed(self):
        self.look("PERSON")
        listening = lambda: "the microphone"
        for minute in (1, 2, 3, 4):
            self.look("NOBODY", in_use=listening, minute=minute)
        self.assertTrue((self.work / "chat_ended.txt").exists())
        # Still noted as person: but their conversation is over, so this is
        # an arrival. Until 2027-01-01 it was "person, as before", and they
        # had no conversation until they left and came again.
        worked, line = self.look("PERSON", minute=5)
        self.assertEqual(line, "person: started the chat 'JustChat'")
        self.assertFalse((self.work / "chat_ended.txt").exists())
        self.assertEqual(self.chats, [("start", "JustChat"), ("end",), ("start", "JustChat")])
        self.chat_is_running = False  # they end this one themselves
        worked, line = self.look("NOBODY", minute=6)
        self.assertEqual(line, "nobody: nothing said, no conversation was running")
        self.assertEqual(self.said, [])

    def test_leaving_a_conversation_ended_already_is_not_announced_while_it_finishes(self):
        # They said stop and left. Within twenty seconds a look finds it still
        # running, but only saying goodbye and being remembered: nothing is
        # said (the owner's word, 2026-12-10).
        self.look("PERSON")
        self.chat_is_ending = True
        worked, line = self.look("NOBODY", second=20)
        self.assertEqual((worked, line), (True, "nobody: nothing said, the conversation was ending"))
        self.assertEqual(self.said, [])
        self.assertEqual(watch.read_state(self.datadir)["seen"], "nobody")
        self.chat_is_running = False  # it has finished
        self.assertEqual(self.look("NOBODY", second=40), (True, "nobody, as before"))
        self.assertEqual(self.said, [])

    def test_one_that_is_finishing_when_the_minute_is_up_is_left_to_finish(self):
        # Its remembering, and a shortening of its memory, can take longer
        # than the minute. Until 2027-01-01 the look ended it here, and the
        # call under way was stopped (the owner's word that day).
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            self.chat_is_ending = True
            for second in (20, 40):
                self.look("NOBODY", second=second)
            self.look("NOBODY", minute=1)
            for minute, second in ((1, 20), (1, 40), (3, 0), (5, 0)):
                self.assertEqual(self.look("NOBODY", minute=minute, second=second),
                                 (True, "nobody, as before"))
            self.assertEqual(self.chats, [("start", "JustChat")])
            self.chat_is_running = False  # it has finished, and gone by itself
            self.assertEqual(self.look("NOBODY", minute=5, second=20), (True, "nobody, as before"))
        self.assertEqual(self.said, [])
        self.assertEqual(self.chats, [("start", "JustChat")])
        self.assertFalse((self.work / "finishing_since.txt").exists())

    def test_one_that_finishes_too_slowly_is_ended_and_owes_no_sentence(self):
        # Five minutes after the first look that found it finishing
        # (FINISH_GRACE): it is taken for stuck.
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            self.chat_is_ending = True
            self.look("NOBODY", second=20)  # found finishing: the count starts here
            self.assertEqual(self.look("NOBODY", minute=5), (True, "nobody, as before"))  # 4:40
            worked, line = self.look("NOBODY", minute=5, second=20)
            self.assertEqual(
                line, "nobody, as before; ended the chat: still finishing after 5 min")
            self.assertFalse((self.work / "chat_ended.txt").exists())
            self.assertEqual(self.look("NOBODY", minute=5, second=40), (True, "nobody, as before"))
        self.assertEqual(self.said, [])
        self.assertEqual(self.chats, [("start", "JustChat"), ("end",)])

    def test_a_conversation_it_ends_is_told_that_nobody_is_there_and_left_to_finish(self):
        # Since 2027-01-01 the watch does not close its conversation: it
        # tells it that nobody is there, and the conversation ends, is
        # remembered then and there, and goes by itself.
        self.gently = "takes"
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            listening = lambda: "the microphone"
            for second in (20, 40):
                self.look("NOBODY", in_use=listening, second=second)
            self.look("NOBODY", in_use=listening, minute=1)
            worked, line = self.look("NOBODY", in_use=listening, minute=1, second=20)
            self.assertEqual(line, "nobody, not said yet: the microphone in use; "
                                   "ended the chat: nobody for 1 min")
            self.assertEqual(self.chats, [("start", "JustChat"), ("end", "gently")])
            # It has let go of the microphone and is being remembered: the
            # sentence is said, and it is sent nothing more.
            worked, line = self.look("NOBODY", minute=1, second=40)
            self.assertEqual(line, "nobody: said 'I see nobody so I'll stop listening'")
            for minute in (2, 3, 4):
                self.assertEqual(self.look("NOBODY", minute=minute), (True, "nobody, as before"))
            self.assertEqual(self.chats, [("start", "JustChat"), ("end", "gently")])
            self.assertTrue((self.work / "chat_asked.txt").exists())
            self.chat_is_running = False  # remembered, and gone by itself
            self.assertEqual(self.look("NOBODY", minute=4, second=20), (True, "nobody, as before"))
        self.assertFalse((self.work / "chat_asked.txt").exists())
        self.assertEqual(self.said, ["I see nobody so I'll stop listening"])

    def test_one_that_goes_on_listening_after_that_word_is_ended_plainly(self):
        self.gently = "deaf"
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            listening = lambda: "the microphone"
            self.look("NOBODY", in_use=listening, second=20)
            self.look("NOBODY", in_use=listening, minute=1, second=20)
            self.assertEqual(self.chats, [("start", "JustChat"), ("end", "gently")])
            worked, line = self.look("NOBODY", in_use=listening, minute=1, second=40)
            self.assertEqual(line, "nobody, not said yet: the microphone in use; "
                                   "ended the chat plainly, as it went on: nobody for 1 min")
        self.assertEqual(self.chats, [("start", "JustChat"), ("end", "gently"), ("end",)])

    def test_one_it_told_so_that_has_not_finished_in_five_minutes_is_ended(self):
        self.gently = "takes"
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            self.look("NOBODY", second=20, in_use=lambda: "the microphone")
            self.look("NOBODY", minute=1, second=20, in_use=lambda: "the microphone")  # told
            self.look("NOBODY", minute=1, second=40)  # found finishing: the count starts
            self.assertEqual(self.look("NOBODY", minute=6, second=20), (True, "nobody, as before"))
            worked, line = self.look("NOBODY", minute=6, second=40)
            self.assertEqual(line,
                             "nobody, as before; ended the chat: still finishing after 5 min")
        self.assertEqual(self.chats, [("start", "JustChat"), ("end", "gently"), ("end",)])
        self.assertEqual(self.said, ["I see nobody so I'll stop listening"])

    def test_back_while_the_one_it_ended_is_remembered_they_get_theirs_after_it(self):
        self.gently = "takes"
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            self.look("NOBODY", second=20, in_use=lambda: "the microphone")
            self.look("NOBODY", minute=1, second=20, in_use=lambda: "the microphone")  # told
            # Their going was never written down (the microphone was still
            # in use at that look): an arrival all the same.
            for second in (27, 34):
                worked, line = self.look("PERSON", minute=1, second=second)
                self.assertEqual(line, "person, no chat yet: the last one is still finishing")
            self.assertEqual(self.said, [])  # and nothing is said of their going
            self.chat_is_running = False
            worked, line = self.look("PERSON", minute=1, second=41)
            self.assertEqual(line, "person: started the chat 'JustChat'")
        self.assertEqual(self.chats, [("start", "JustChat"), ("end", "gently"),
                                      ("start", "JustChat")])

    def test_the_time_it_has_to_finish_counts_from_when_it_was_found_finishing(self):
        # They said stop a good while after the camera lost them (heard, not
        # seen): the minute of nobody is long up, and it still gets its time.
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            for minute in (1, 2, 3, 4, 5, 6):
                self.heard = datetime(2026, 12, 8, 12, minute, 0)
                self.look("NOBODY", minute=minute, second=10, in_use=lambda: "the microphone")
            self.assertEqual(self.chats, [("start", "JustChat")])
            self.chat_is_ending = True  # "stop", at 12:06:20
            worked, line = self.look("NOBODY", minute=7, second=30)
            self.assertNotIn("ended the chat", line)
            self.look("NOBODY", minute=10)
            self.assertEqual(self.chats, [("start", "JustChat")])
            worked, line = self.look("NOBODY", minute=12, second=30)
            self.assertTrue(line.endswith("ended the chat: still finishing after 5 min"), line)

    def test_seen_gone_while_the_chat_still_runs_it_is_not_said_until_the_chat_is_ended(self):
        # The sound is free because the robot is busy with a reply: it will
        # listen again, so "I'll stop listening" is not true yet (the owner's
        # word, 2026-12-21). The look that ends the conversation says it.
        self.look("PERSON")
        for minute in (1, 2, 3):
            worked, line = self.look("NOBODY", minute=minute)
            self.assertEqual(line, "nobody, not said yet: the chat still runs")
        self.assertEqual(self.said, [])
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")
        worked, line = self.look("NOBODY", minute=4)
        self.assertEqual(line, "nobody: said 'I see nobody so I'll stop listening'; "
                               "ended the chat: nobody for 3 min")
        self.assertEqual(self.said, ["I see nobody so I'll stop listening"])
        self.assertEqual(self.chats, [("start", "JustChat"), ("end",)])

    def test_gone_mid_reply_and_ending_it_themselves_nothing_is_said(self):
        self.look("PERSON")
        self.look("NOBODY", minute=1)  # mid-reply: held
        self.chat_is_running = False   # they said stop from across the room
        worked, line = self.look("NOBODY", minute=2)
        self.assertEqual(line, "nobody: nothing said, no conversation was running")
        self.assertEqual(self.said, [])

    def test_no_second_chat_while_the_first_is_running(self):
        # Gone and back within the three minutes, the sound free each time
        # (the robot was working on a reply): nothing was said of their
        # going, and the chat that is still running is the one they have.
        self.look("PERSON")
        self.look("NOBODY", minute=1)
        worked, line = self.look("PERSON", minute=2)
        self.assertEqual(line, "person, as before")
        self.assertEqual(self.said, [])
        self.assertEqual(self.chats, [("start", "JustChat")])

    def test_no_second_chat_beside_one_of_its_own_that_is_only_finishing(self):
        # They said stop and left; a look found the conversation ending and
        # wrote nobody down. Back within seconds, while it is still being
        # remembered: the look itself holds back.
        self.look("PERSON")
        self.chat_is_ending = True
        self.look("NOBODY", second=20)
        self.assertEqual(watch.read_state(self.datadir)["seen"], "nobody")
        worked, line = self.look("PERSON", second=40)
        self.assertEqual((worked, line),
                         (True, "person, no chat yet: the last one is still finishing"))
        self.assertEqual(self.chats, [("start", "JustChat")])

    def test_back_while_it_finishes_they_get_theirs_once_it_has_gone(self):
        # The arrival is not used up while the last conversation is being
        # remembered: until 2027-01-01 it was, and whoever came back in those
        # seconds had to leave and come again.
        self.look("PERSON")
        self.chat_is_ending = True
        self.look("NOBODY", second=20)
        self.look("PERSON", second=40)
        self.assertEqual(watch.read_state(self.datadir)["seen"], "nobody")
        self.look("PERSON", second=47)
        self.assertEqual(self.chats, [("start", "JustChat")])
        self.chat_is_running = self.chat_is_ending = False  # remembered, and gone
        worked, line = self.look("PERSON", second=54)
        self.assertEqual((worked, line), (True, "person: started the chat 'JustChat'"))
        self.assertEqual(self.chats, [("start", "JustChat"), ("start", "JustChat")])
        self.assertEqual(self.said, [])

    def test_no_chat_beside_one_that_somebody_else_started(self):
        # START in the interface, the start with the Pi, the chat: a run of
        # the same instruction that is not the watch's, found at a moment when
        # the sound was free. Every run of it holds a lock (robot.single),
        # and the look asks. The owner's word, 2026-12-27: only one at a time.
        asked = []

        def taken(datadir, name):
            asked.append((datadir, name))
            return True

        with mock.patch.object(watch.single, "taken", taken):
            worked, line = self.look("PERSON")
            self.assertEqual((worked, line), (True, "person: no chat: 'JustChat' is already "
                                                    "running, started by somebody else"))
            self.assertEqual(asked, [(self.datadir, "JustChat")])
            self.assertEqual(self.chats, [])
            # The arrival is used up, as it is beside a chat of the watch's own.
            self.assertEqual(watch.read_state(self.datadir)["seen"], "person")
            self.assertEqual(self.look("PERSON", second=20), (True, "person, as before"))
            self.assertEqual(self.chats, [])
        # Gone and back once that run has ended: a chat of the watch's own.
        self.look("NOBODY", minute=1)
        self.look("PERSON", minute=2)
        self.assertEqual(self.chats, [("start", "JustChat")])

    def test_while_that_other_run_listens_the_look_waits_as_ever(self):
        # The microphone in use comes first: nothing is asked or written down.
        with mock.patch.object(watch.single, "taken", lambda datadir, name: True):
            worked, line = self.look("PERSON", in_use=lambda: "the microphone")
            self.assertEqual(line, "person, no chat yet: the microphone in use")
            self.assertEqual(watch.read_state(self.datadir), {})
            # A moment when the other run is busy with a reply: the sound is
            # free, and until 2026-12-27 a second conversation started here.
            worked, line = self.look("PERSON", second=20)
        self.assertIn("no chat: 'JustChat' is already running", line)
        self.assertEqual(self.chats, [])

    def test_a_chat_of_its_own_is_said_to_be_its_own_whatever_the_lock_says(self):
        self.look("PERSON")
        self.chat_is_ending = True
        self.look("NOBODY", second=20)
        with mock.patch.object(watch.single, "taken", lambda datadir, name: True):
            worked, line = self.look("PERSON", second=40)
        self.assertEqual(line, "person, no chat yet: the last one is still finishing")
        # One that still listens, and that they come back to: theirs, as ever.
        self.chat_is_ending = False
        self.look("NOBODY", minute=1)
        self.assertEqual(watch.read_state(self.datadir)["seen"], "nobody")
        with mock.patch.object(watch.single, "taken", lambda datadir, name: True):
            worked, line = self.look("PERSON", minute=1, second=20)
        self.assertEqual(line, "person: the chat is still running")

    ZERO = {"instruction": "Zero state chat", "pid": 1234}

    def listening(self, found=None, asked=None):
        """A stand-in for the records of the runs in progress: one conversation
        that listens and is not the watch's own."""
        found = self.ZERO if found is None else found

        def elsewhere(*where, **how):
            if asked is not None:
                asked.append(where)
            return dict(found)

        return mock.patch.object(watch, "listening_elsewhere", elsewhere)

    def test_no_chat_beside_a_conversation_that_listens(self):
        # The owner's word, 2026-12-27: "make the watch hold back beside any
        # listening conversation too". Whatever its instruction, and in the
        # seconds in which its microphone is closed as well.
        asked = []
        with self.listening(asked=asked):
            worked, line = self.look("PERSON")
            self.assertEqual((worked, line), (True, "person: no chat: 'Zero state chat' is "
                                                    "listening (process 1234)"))
            self.assertEqual(asked, [(self.datadir.runs_dir,)])
            self.assertEqual(self.chats, [])
            self.assertEqual(self.said, [])
            # The arrival is used up, as it is beside a chat of the watch's own.
            self.assertEqual(watch.read_state(self.datadir)["seen"], "person")
            self.assertEqual(self.look("PERSON", second=20), (True, "person, as before"))
        # That conversation has ended and they are still there: nothing starts.
        self.assertEqual(self.look("PERSON", second=40), (True, "person, as before"))
        self.assertEqual(self.chats, [])
        # Gone and back: a chat of the watch's own, as ever.
        self.look("NOBODY", minute=1)
        self.look("PERSON", minute=2)
        self.assertEqual(self.chats, [("start", "JustChat")])

    def test_it_is_asked_before_the_sound_so_it_does_not_hang_on_which_look_it_is(self):
        # Most looks find that conversation's microphone open. Were the sound
        # asked first, the arrival would wait, and a conversation would start
        # the moment the other one had ended, for somebody who has just ended
        # one.
        with self.listening():
            worked, line = self.look("PERSON", in_use=lambda: "the microphone")
        self.assertEqual(line, "person: no chat: 'Zero state chat' is listening (process 1234)")
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")
        self.assertEqual(self.look("PERSON", second=20), (True, "person, as before"))
        self.assertEqual(self.chats, [])

    def test_a_conversation_that_has_no_name_is_said_so(self):
        with self.listening({"instruction": "", "pid": 77}):
            worked, line = self.look("PERSON (YOLOE 0.91)")
        self.assertEqual(line, "person: no chat: a conversation is listening (process 77) "
                               "(YOLOE 0.91)")

    def test_beside_none_that_listens_a_chat_starts_as_ever(self):
        asked = []
        with self.listening({}, asked):
            worked, line = self.look("PERSON")
        self.assertEqual(line, "person: started the chat 'JustChat'")
        self.assertEqual(asked, [(self.datadir.runs_dir,)])

    def test_nothing_is_asked_where_no_conversation_would_start(self):
        asked = []
        with self.listening(asked=asked):
            self.look("NOBODY")                     # nobody there
            self.look("PERSON", minute=1)           # held back, and written down
            self.look("PERSON", minute=2)           # as before
            del asked[:]
            self.look("PERSON", minute=3)
            self.look("NOBODY", minute=4)
            self.assertEqual(asked, [])
            with mock.patch.dict(os.environ, {watch.CHAT_ENV: ""}):  # no chat to start
                self.look("PERSON", minute=5)
            self.assertEqual(asked, [])
        self.assertEqual(self.said, ["Let us have a chat"])

    HOLDER = {"instruction": "Zero state chat", "pid": 4321, "since": "2026-12-27 11:40:02"}

    def test_the_lock_of_the_one_that_listens_is_asked_before_the_records(self):
        # Since later on 2026-12-27 every conversation that listens holds a
        # lock from its start to its end (robot.single), and a second one is
        # refused. The watch asks who has it.
        asked = []
        with mock.patch.object(watch.single, "listener", lambda datadir: dict(self.HOLDER)), \
                self.listening({}, asked):
            worked, line = self.look("PERSON", in_use=lambda: "the microphone")
        self.assertEqual(line, "person: no chat: 'Zero state chat' is listening (process 4321)")
        self.assertEqual((asked, self.chats), ([], []))
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")

    def test_the_lock_in_the_hands_of_its_own_conversation_is_not_somebody_elses(self):
        asked = []
        with mock.patch.object(watch.single, "listener", lambda datadir: dict(self.HOLDER)), \
                mock.patch.object(watch, "chat_programs", lambda proc="/proc": [4321]), \
                self.listening({}, asked):
            self.assertEqual(watch.listening_now(self.datadir), {})
            # The records are asked all the same, for one that holds no lock.
            self.assertEqual(asked, [(self.datadir.runs_dir,)])
            with self.listening():
                self.assertEqual(watch.listening_now(self.datadir), self.ZERO)

    def test_a_holder_that_could_not_write_who_it_is_still_keeps_the_watch_back(self):
        nobody = {"instruction": "", "pid": None, "since": ""}
        with mock.patch.object(watch.single, "listener", lambda datadir: dict(nobody)):
            worked, line = self.look("PERSON")
            told = watch.status(self.datadir, timer=self.timer)
        self.assertEqual(line, "person: no chat: a conversation is listening")
        self.assertTrue(any("but not now: a conversation is listening, and the watch starts "
                            "none" in said for said in told), told)

    def test_the_status_says_which_conversation_keeps_the_watch_from_starting_one(self):
        with self.listening():
            told = watch.status(self.datadir, timer=self.timer)
            self.assertIn("Somebody who comes into view has the chat 'JustChat' started for "
                          "them, but not now: 'Zero state chat' is listening (process 1234), "
                          "and the watch starts none beside a conversation that listens.", told)
            # Its own conversation running is said as ever.
            self.chat_is_running = True
            told = watch.status(self.datadir, timer=self.timer)
        self.assertTrue(any("running now: watch.sh show joins it" in line for line in told))

    def test_the_status_says_when_somebody_elses_run_keeps_the_watch_from_starting_one(self):
        with mock.patch.object(watch.single, "taken", lambda datadir, name: True):
            told = watch.status(self.datadir, timer=self.timer)
        self.assertIn("Somebody who comes into view has the chat 'JustChat' started for them, "
                      "but not now: one is running that somebody else started, and only one "
                      "runs at a time.", told)
        told = watch.status(self.datadir, timer=self.timer)
        self.assertIn("Somebody who comes into view has the chat 'JustChat' started for them.",
                      told)

    def test_a_person_who_is_heard_talking_is_there_whatever_the_camera_saw(self):
        # The owner's word, 2026-12-16: a conversation was ended while they
        # sat talking to it, YOLOE scoring their photos 0.00 to 0.01.
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON (YOLOE 0.80)")
            listening = lambda: "the microphone"
            self.look("NOBODY (YOLOE 0.01)", in_use=listening, second=20)  # the count starts
            self.heard = datetime(2026, 12, 8, 12, 0, 50)
            for second in (40, 60, 80):
                minute, second = divmod(second, 60)
                worked, line = self.look("NOBODY (YOLOE 0.01)", in_use=listening,
                                         minute=minute, second=second)
            self.assertEqual((worked, line), (True, "nobody, but heard 30 s ago: the chat goes "
                                                    "on (YOLOE 0.01)"))
            self.assertEqual(self.chats, [("start", "JustChat")])  # 60 s unseen: goes on
            self.assertEqual(self.said, [])
            self.assertEqual(watch.read_state(self.datadir)["seen"], "person")
            # Heard again: still going.
            self.heard = datetime(2026, 12, 8, 12, 1, 25)
            for minute, second in ((1, 40), (2, 0), (2, 20)):
                self.look("NOBODY", in_use=listening, minute=minute, second=second)
            self.assertEqual(self.chats, [("start", "JustChat")])
            # A minute after they were last heard (57 s, with the slack), and
            # still not seen: it ends, as ever.
            worked, line = self.look("NOBODY", in_use=listening, minute=2, second=22)
        self.assertEqual(line, "nobody, not said yet: the microphone in use; "
                               "ended the chat: nobody for 2 min")
        self.assertEqual(self.chats, [("start", "JustChat"), ("end",)])

    def test_heard_once_long_ago_counts_for_nothing(self):
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            self.look("PERSON")
            self.heard = datetime(2026, 12, 8, 11, 58, 0)
            listening = lambda: "the microphone"
            for minute, second in ((0, 20), (0, 40), (1, 0)):
                worked, line = self.look("NOBODY", in_use=listening, minute=minute,
                                         second=second)
                self.assertEqual(line, "nobody, not said yet: the microphone in use")
            worked, line = self.look("NOBODY", in_use=listening, minute=1, second=20)
        self.assertTrue(line.endswith("ended the chat: nobody for 1 min"), line)

    def test_a_conversation_the_person_ended_is_not_kept_going_by_what_they_said(self):
        self.look("PERSON")
        self.heard = datetime(2026, 12, 8, 12, 0, 15)
        self.chat_is_ending = True
        worked, line = self.look("NOBODY", second=20)
        self.assertEqual(line, "nobody: nothing said, the conversation was ending")

    def test_the_photo_of_each_look_that_misses_somebody_in_a_chat_is_kept(self):
        kept = self.work / watch.KEPT_FOLDER
        self.look("NOBODY (YOLOE 0.00)")  # no chat running: nothing kept
        self.assertFalse(kept.exists())
        self.look("PERSON (YOLOE 0.81)", minute=1)  # seen: nothing kept
        self.assertFalse(kept.exists())
        self.look("NOBODY (YOLOE 0.01)", minute=2, second=4, in_use=lambda: "the speakers")
        self.heard = datetime(2026, 12, 8, 12, 2, 10)
        self.look("NOBODY", minute=2, second=24)  # heard: kept all the same
        self.assertEqual(sorted(path.name for path in kept.iterdir()),
                         ["2026-12-08_120204_YOLOE-0.01.jpg", "2026-12-08_120224.jpg"])
        self.assertEqual((kept / "2026-12-08_120224.jpg").read_bytes(), b"jpeg")

    def test_only_the_newest_kept_photos_stay(self):
        self.look("PERSON")
        with mock.patch.object(watch, "KEEP_MISSES", 3):
            for second in range(5):
                self.look("NOBODY", minute=1, second=second, in_use=lambda: "the microphone")
        self.assertEqual(sorted(path.name for path in (self.work / watch.KEPT_FOLDER).iterdir()),
                         ["2026-12-08_120102.jpg", "2026-12-08_120103.jpg",
                          "2026-12-08_120104.jpg"])

    def test_yoloes_score_comes_before_what_was_done_about_the_chat(self):
        self.look("PERSON (YOLOE 0.91)")
        listening = lambda: "the microphone"
        for minute in (1, 2, 3):
            self.look("NOBODY (YOLOE 0.02)", in_use=listening, minute=minute)
        worked, line = self.look("NOBODY (YOLOE 0.01)", in_use=listening, minute=4)
        self.assertEqual(line, "nobody, not said yet: the microphone in use (YOLOE 0.01); "
                               "ended the chat: nobody for 3 min")

    def test_what_ui_sh_refuses_is_told_in_the_looks_line(self):
        with mock.patch.object(watch, "start_chat",
                               lambda name: "no chat: No saved instruction named 'JustChat'."):
            worked, line = self.look("PERSON")
        self.assertTrue(worked)
        self.assertEqual(line, "person: no chat: No saved instruction named 'JustChat'.")

    def test_switched_off_the_watch_ends_its_chat(self):
        self.look("PERSON")
        watch.switch_off(self.datadir, timer=self.timer)
        self.assertEqual(self.chats, [("start", "JustChat"), ("end",)])

    def test_the_status_names_the_chat(self):
        told = watch.status(self.datadir, timer=self.timer)
        self.assertTrue(any("has the chat 'JustChat' started for them" in line
                            for line in told))
        self.look("PERSON")
        told = watch.status(self.datadir, timer=self.timer)
        self.assertTrue(any("running now: watch.sh show joins it" in line
                            for line in told))

    def test_the_status_command_reads_the_env_file_as_a_look_does(self):
        # ROBOT_WATCH_CHAT in .env: the status must name what the looks start.
        env_file = self.folder / "zz.env"
        env_file.write_text("ROBOT_WATCH_CHAT=Other Chat\n", encoding="utf-8")
        printed = io.StringIO()
        with mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                mock.patch.object(main, "ENV_FILE", env_file), \
                mock.patch.object(watch.shutil, "which", return_value=None), \
                mock.patch("sys.stdout", printed):
            os.environ.pop(watch.CHAT_ENV)  # not set by hand: only the file names it
            self.assertEqual(watch.main(["status"]), 0)
        self.assertIn("has the chat 'Other Chat' started for them", printed.getvalue())
        self.assertNotIn("JustChat", printed.getvalue())


class StartingAndEndingIt(unittest.TestCase):
    """The real start_chat, chat_programs and end_chat, with stand-ins for
    what they call."""

    real_programs = staticmethod(watch.chat_programs)

    def setUp(self):
        # Started as the look's own child here: the unit of its own has a
        # class to itself (AUnitOfItsOwn), and nothing in this one may reach
        # the systemd of the machine the tests run on.
        patch = mock.patch.object(watch, "unit_runtime", lambda environment: ("", ""))
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_chat_is_a_headless_interface_that_listens_and_bye_powers_off_as_ever(self):
        done = subprocess.CompletedProcess([], 0, b"Started as the interface 'watch-215011'.\n", b"")
        with mock.patch.object(watch.subprocess, "run", return_value=done) as run:
            self.assertEqual(watch.start_chat("JustChat", datetime(2026, 12, 8, 21, 50, 11)),
                             "started the chat 'JustChat'")
        command = run.call_args[0][0]
        self.assertEqual(command[0], "bash")
        self.assertEqual(Path(command[1]), REPO / "scripts" / "ui.sh")
        self.assertEqual(command[2:], ["-l", "JustChat", "--headless", "--session", "watch-215011",
                                       "--hands-free"])
        # The owner's word on 2026-12-09: a spoken "bye" powers the Pi off
        # here too, so the option that prevents it is not given.
        self.assertNotIn("--no-power-off", command)
        self.assertTrue(run.call_args[1]["env"]["LANG"])

    def test_every_start_has_a_name_of_its_own_that_ui_sh_takes(self):
        # ui.sh: 1 to 12 letters, digits, - or _. A name with the time in it
        # is one no interface opened by hand can have taken.
        done = subprocess.CompletedProcess([], 0, b"", b"")
        names = []
        for moment in (datetime(2026, 12, 8, 0, 0, 0), datetime(2026, 12, 8, 23, 59, 59)):
            with mock.patch.object(watch.subprocess, "run", return_value=done) as run:
                watch.start_chat("JustChat", moment)
            command = run.call_args[0][0]
            names.append(command[command.index("--session") + 1])
        self.assertEqual(names, ["watch-000000", "watch-235959"])
        for name in names:
            self.assertRegex(name, r"^[A-Za-z0-9_-]{1,12}$")
            self.assertNotEqual(name, "watch")

    def test_a_refusal_is_passed_on_in_one_line(self):
        done = subprocess.CompletedProcess(
            [], 1, b"", b"ui.sh: that interface is already running, and so on.\nLeave it.\n")
        with mock.patch.object(watch.subprocess, "run", return_value=done):
            self.assertEqual(
                watch.start_chat("JustChat"),
                "no chat: ui.sh: that interface is already running, and so on.")

    def test_started_as_the_looks_own_child_by_choice_the_line_says_no_more(self):
        done = subprocess.CompletedProcess([], 0, b"", b"")
        with mock.patch.object(watch.subprocess, "run", return_value=done) as run:
            self.assertEqual(watch.start_chat("JustChat"), "started the chat 'JustChat'")
        self.assertEqual(run.call_count, 1)

    def proc(self, **programs):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for number, words in programs.items():
            (Path(folder.name) / number[1:]).mkdir()
            (Path(folder.name) / number[1:] / "cmdline").write_bytes(
                "\0".join(words).encode("utf-8") + b"\0")
        return folder.name

    def test_only_a_headless_interface_with_a_name_of_the_watchs_is_the_chats_program(self):
        python = ".venv/bin/python"
        proc = self.proc(
            # As it was named until 2026-12-08: one still running is the watch's.
            p200=[python, "-m", "robot.tui", "--session", "watch", "--headless", "-l", "JustChat"],
            p199=[python, "-m", "robot.tui", "--session", "watch-215011", "--headless"],
            p208=[python, "-m", "robot.tui", "--session", "watch-215011"],
            p209=[python, "-m", "robot.tui", "--session", "watch-21501", "--headless"],
            p210=[python, "-m", "robot.tui", "--session", "h1", "--headless", "--hands-free",
                  "--no-power-off"],
            p211=["bash", "scripts/chat.sh", "--inside-tmux", "robot.tui", "--session",
                  "watch-215011", "--headless"],
            p201=[python, "-m", "robot.tui"],
            p202=[python, "-m", "robot.tui", "--session", "2"],
            p203=[python, "-m", "robot.tui", "--session", "watcher", "--headless"],
            p204=[python, "-m", "robot.main", "-l", "Watch", "--headless"],
            p205=["bash", "scripts/chat.sh", "--inside-tmux", "robot.tui", "--session", "watch"],
            p206=[python, "-m", "robot.tui", "--session"],
            # Opened by hand under the same name: somebody's own interface.
            p207=[python, "-m", "robot.tui", "--session", "watch"])
        self.assertEqual(watch.chat_programs(proc), [199, 200])
        self.assertEqual(watch.chat_sessions(proc), {199: "watch-215011", 200: "watch"})

    def test_a_conversation_is_ending_when_its_runs_record_says_so(self):
        python = ".venv/bin/python"
        proc = self.proc(
            p300=[python, "-m", "robot.tui", "--session", "watch-171745", "--headless"],
            p301=[python, "-m", "robot.tui", "--session", "watch-171800", "--headless"])
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        runs = Path(folder.name)

        def record(pid, ending):
            (runs / f"agent_run_{pid}.json").write_text(
                json.dumps({"version": 1, "pid": pid, "ending": ending}), encoding="utf-8")

        self.assertFalse(watch.chat_ending(proc, runs))  # no record yet: it listens
        record(300, "the person's word 'stop'")
        self.assertFalse(watch.chat_ending(proc, runs))  # the other has none
        record(301, "")
        self.assertFalse(watch.chat_ending(proc, runs))  # the other still listens
        record(301, "the person's empty reply")
        self.assertTrue(watch.chat_ending(proc, runs))
        (runs / "agent_run_300.json").write_text("{half a rec", encoding="utf-8")
        self.assertFalse(watch.chat_ending(proc, runs))
        self.assertFalse(watch.chat_ending(self.proc(), runs))  # no conversation at all

    def runs(self, **records):
        """A folder of in-progress records: r300={...} is process 300's."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for number, record in records.items():
            text = record if isinstance(record, str) else json.dumps(record)
            (Path(folder.name) / f"agent_run_{number[1:]}.json").write_text(text, encoding="utf-8")
        return Path(folder.name)

    def test_a_conversation_that_listens_and_is_not_the_watchs_is_known_by_its_record(self):
        python = ".venv/bin/python"
        proc = self.proc(
            p300=[python, "-m", "robot.tui", "--session", "watch-171745", "--headless", "-l",
                  "JustChat", "--hands-free"],                      # the watch's own
            p301=[python, "-m", "robot.tui"],                       # the owner's interface
            p302=[python, "-m", "robot.main", "-l", "Typed chat"])  # and their chat
        everybody = lambda pid: True
        own = {"pid": 300, "instruction": "JustChat", "listening": True}
        typed = {"pid": 302, "instruction": "Typed chat", "listening": False}
        zero = {"pid": 301, "instruction": "Zero  state\nchat", "listening": True}
        # Its own conversation is not another, and one that is typed does not listen.
        self.assertEqual(watch.listening_elsewhere(self.runs(r300=own, r302=typed), proc,
                                                   alive=everybody), {})
        runs = self.runs(r300=own, r301=zero, r302=typed)
        self.assertEqual(watch.listening_elsewhere(runs, proc, alive=everybody),
                         {"instruction": "Zero state chat", "pid": 301})
        # Ending or not, it is under way until its record is gone.
        ending = dict(zero, ending="the person's word 'stop'")
        self.assertEqual(watch.listening_elsewhere(self.runs(r301=ending), proc,
                                                   alive=everybody)["pid"], 301)
        # A run whose program is gone left its record behind: nobody's.
        self.assertEqual(watch.listening_elsewhere(runs, proc, alive=lambda pid: pid != 301), {})

        def cannot_tell(pid):
            raise OSError("no /proc")

        self.assertEqual(watch.listening_elsewhere(runs, proc, alive=cannot_tell), {})

    def test_only_a_record_that_says_so_plainly_counts(self):
        proc = self.proc()
        everybody = lambda pid: True
        for record in ({"pid": 5, "instruction": "A"}, {"pid": 5, "listening": "yes"},
                       {"pid": 5, "listening": 1}, {"pid": 5, "listening": None},
                       "{half a rec", "[true]", ""):
            self.assertEqual(watch.listening_elsewhere(self.runs(r5=record), proc,
                                                       alive=everybody), {}, record)
        runs = self.runs(r5={"listening": True})
        self.assertEqual(watch.listening_elsewhere(runs, proc, alive=everybody),
                         {"instruction": "", "pid": 5})
        # What is no record is not read: a file a run was writing, a lock, a folder.
        runs = self.runs()
        for name in ("agent_run_5.json.abc.tmp", "agent_run_x.json", "notes.json"):
            (runs / name).write_text(json.dumps({"listening": True}), encoding="utf-8")
        (runs / "agent_run_6.json").mkdir()
        self.assertEqual(watch.listening_elsewhere(runs, proc, alive=everybody), {})
        self.assertEqual(watch.listening_elsewhere(runs / "not there", proc, alive=everybody), {})

    def test_a_record_from_before_this_start_of_the_pi_is_nobodys(self):
        from robot import costs

        proc = self.proc()
        everybody = lambda pid: True
        runs = self.runs(r5={"listening": True, "boot_id": "boot-a", "instruction": "Old"},
                         r9={"listening": True, "boot_id": "boot-b", "instruction": "New"})
        with mock.patch.object(costs, "current_boot_id", lambda: "boot-b"):
            self.assertEqual(watch.listening_elsewhere(runs, proc, alive=everybody),
                             {"instruction": "New", "pid": 9})
        with mock.patch.object(costs, "current_boot_id", lambda: "boot-c"):
            self.assertEqual(watch.listening_elsewhere(runs, proc, alive=everybody), {})
        # Where a start has no name of its own (a PC), or a record has none,
        # the program being there is what counts.
        with mock.patch.object(costs, "current_boot_id", lambda: ""):
            self.assertEqual(watch.listening_elsewhere(runs, proc, alive=everybody)["pid"], 5)
        runs = self.runs(r5={"listening": True})
        with mock.patch.object(costs, "current_boot_id", lambda: "boot-b"):
            self.assertEqual(watch.listening_elsewhere(runs, proc, alive=everybody)["pid"], 5)

    def test_whether_a_records_program_is_there_is_asked_as_for_the_cost_log(self):
        from robot import costs

        asked = []

        def is_robot(pid):
            asked.append(pid)
            return False

        runs = self.runs(r5={"listening": True}, r6={"listening": False})
        with mock.patch.object(costs, "process_is_robot", is_robot):
            self.assertEqual(watch.listening_elsewhere(runs, self.proc()), {})
        self.assertEqual(asked, [5])  # only of a run that says it listens

    def test_when_a_conversation_last_heard_the_person_is_read_from_its_runs_record(self):
        python = ".venv/bin/python"
        proc = self.proc(
            p300=[python, "-m", "robot.tui", "--session", "watch-171745", "--headless"],
            p301=[python, "-m", "robot.tui", "--session", "watch-171800", "--headless"],
            p302=[python, "-m", "robot.tui", "--session", "h1", "--headless"])
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        runs = Path(folder.name)

        def record(pid, heard):
            (runs / f"agent_run_{pid}.json").write_text(
                json.dumps({"version": 1, "pid": pid, "heard": heard}), encoding="utf-8")

        self.assertIsNone(watch.chat_heard(proc, runs))  # no record yet
        record(300, "")
        self.assertIsNone(watch.chat_heard(proc, runs))  # nothing heard yet
        record(300, "2026-12-16 11:45:30")
        self.assertEqual(watch.chat_heard(proc, runs), datetime(2026, 12, 16, 11, 45, 30))
        record(301, "2026-12-16 11:45:50")
        record(302, "2026-12-16 11:46:00")  # not the watch's conversation
        self.assertEqual(watch.chat_heard(proc, runs), datetime(2026, 12, 16, 11, 45, 50))
        (runs / "agent_run_301.json").write_text("{half a rec", encoding="utf-8")
        self.assertEqual(watch.chat_heard(proc, runs), datetime(2026, 12, 16, 11, 45, 30))
        self.assertIsNone(watch.chat_heard(self.proc(), runs))  # no conversation at all

    def test_an_interface_opened_by_hand_under_that_name_is_no_conversation(self):
        python = ".venv/bin/python"
        by_hand = self.proc(p300=[python, "-m", "robot.tui", "--session", "watch"])
        with mock.patch.object(watch, "chat_programs",
                               lambda: StartingAndEndingIt.real_programs(by_hand)):
            self.assertFalse(watch.chat_running())
            with mock.patch.object(watch.os, "kill") as kill:
                self.assertFalse(watch.end_chat())
            kill.assert_not_called()

    def test_show_joins_a_conversation_and_starts_nothing_when_there_is_none(self):
        with mock.patch.object(watch, "chat_sessions", return_value={}), \
                mock.patch.object(watch.os, "execvp") as joined:
            told = watch.show_chat()
        joined.assert_not_called()
        self.assertEqual(len(told), 1)
        self.assertIn("No conversation is running", told[0])
        # The name is the running program's own, whatever it is.
        with mock.patch.object(watch, "chat_sessions", return_value={200: "watch-215011"}), \
                mock.patch.object(watch.os, "execvp") as joined, \
                mock.patch.dict(os.environ, {watch.SOCKET_ENV: "zz-ui"}):
            watch.show_chat()
        joined.assert_called_once_with(
            "tmux", ["tmux", "-L", "zz-ui", "attach-session", "-t", "=robot-ui-watch-215011"])

    def test_ending_it_sends_the_signal_that_winds_a_run_down(self):
        import signal

        with mock.patch.object(watch, "chat_programs", return_value=[200]), \
                mock.patch.object(watch.os, "kill") as kill:
            self.assertTrue(watch.end_chat())
        kill.assert_called_once_with(200, signal.SIGTERM)
        with mock.patch.object(watch, "chat_programs", return_value=[]), \
                mock.patch.object(watch.os, "kill") as kill:
            self.assertFalse(watch.end_chat())
        kill.assert_not_called()

    def status(self, number, caught):
        """A stand-in for /proc with one program's status, as the kernel
        writes it: the signals it has a handler for, one bit each."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        program = Path(folder.name) / str(number)
        program.mkdir()
        (program / "status").write_text(
            f"Name:\tpython\nSigBlk:\t0000000000000000\nSigIgn:\t0000000001001000\n"
            f"SigCgt:\t{caught:016x}\nCapInh:\t0000000000000000\n", encoding="ascii")
        return folder.name

    def test_whether_a_program_takes_a_signal_is_asked_of_the_kernel(self):
        # 2 and 15 are Ctrl-C and SIGTERM everywhere; 10 is SIGUSR1 on Linux.
        old = self.status(200, 1 << 1 | 1 << 14)            # the code before 2027-01-01
        new = self.status(200, 1 << 1 | 1 << 14 | 1 << 9)
        self.assertTrue(watch.catches(200, 15, old))
        self.assertFalse(watch.catches(200, 10, old))
        self.assertTrue(watch.catches(200, 10, new))
        self.assertFalse(watch.catches(201, 10, new))        # no such program
        (Path(new) / "200" / "status").write_text("SigCgt:\tnot a number\n", encoding="ascii")
        self.assertFalse(watch.catches(200, 10, new))

    def test_gently_it_is_told_that_nobody_is_there_where_it_takes_that_word(self):
        import signal

        with mock.patch.object(watch, "GONE_SIGNAL", 10), \
                mock.patch.object(watch, "chat_programs", return_value=[200]):
            with mock.patch.object(watch, "catches", return_value=True) as asked, \
                    mock.patch.object(watch.os, "kill") as kill:
                self.assertTrue(watch.end_chat(gently=True))
            kill.assert_called_once_with(200, 10)
            asked.assert_called_once_with(200, 10)
            # An interface started before the code that takes it was deployed
            # would be ended on the spot by it: that one is closed as before.
            with mock.patch.object(watch, "catches", return_value=False), \
                    mock.patch.object(watch.os, "kill") as kill:
                self.assertTrue(watch.end_chat(gently=True))
            kill.assert_called_once_with(200, signal.SIGTERM)
            # Plainly is plainly, whatever it takes: watch.sh off, and the
            # look that finds one still listening after that word.
            with mock.patch.object(watch, "catches", return_value=True), \
                    mock.patch.object(watch.os, "kill") as kill:
                self.assertTrue(watch.end_chat())
            kill.assert_called_once_with(200, signal.SIGTERM)
        # Where there is no such signal (Windows), SIGTERM.
        with mock.patch.object(watch, "GONE_SIGNAL", None), \
                mock.patch.object(watch, "chat_programs", return_value=[200]), \
                mock.patch.object(watch.os, "kill") as kill:
            self.assertTrue(watch.end_chat(gently=True))
        kill.assert_called_once_with(200, signal.SIGTERM)


class AUnitOfItsOwn(unittest.TestCase):
    """The conversation is started in a unit of its own, a scope of the user's
    own systemd, and not among the processes of the look that starts it: it
    has to outlast the look, and what a look's service leaves running systemd
    takes for leftovers and says so at every look after. Since 2026-12-29.
    Nothing is started here: the programs are stand-ins."""

    MOMENT = datetime(2026, 12, 29, 18, 55, 6)
    LAUNCHER = ["bash", str(REPO / "scripts" / "ui.sh"), "-l", "JustChat", "--headless",
                "--session", "watch-185506", "--hands-free"]
    MARK = watch.IN_UNIT.encode("ascii") + b"\n"

    def start(self, *results, runtime=("/run/user/1000", ""), environment=None):
        """start_chat with the launcher's runs standing in: each of `results`
        is what one of them gives, or raises. Returns (the look's words, the
        calls that were made)."""
        with mock.patch.object(watch, "unit_runtime", lambda variables: runtime), \
                mock.patch.object(watch.subprocess, "run", side_effect=list(results)) as run, \
                mock.patch.dict(os.environ, environment or {}):
            if environment is None:
                os.environ.pop("XDG_RUNTIME_DIR", None)
            said = watch.start_chat("JustChat", self.MOMENT)
        return said, run.call_args_list

    def ended(self, code=0, out=b"", err=b""):
        return subprocess.CompletedProcess([], code, out, err)

    def test_the_launcher_is_run_in_a_scope_named_for_its_interface(self):
        said, calls = self.start(self.ended(out=self.MARK + b"Started as the interface.\n"))
        self.assertEqual(said, "started the chat 'JustChat'")
        self.assertEqual(len(calls), 1)
        command = calls[0][0][0]
        self.assertEqual(command[:5], ["systemd-run", "--user", "--scope", "--quiet", "--collect"])
        self.assertIn("--unit=robot-chat-watch-185506", command)
        self.assertIn(f"TimeoutStopSec={watch.UNIT_STOP_SECONDS}", command)
        # What it runs, after the two dashes: a shell that says it was reached
        # and then becomes the launcher, word for word as it always was.
        rest = command[command.index("--") + 1:]
        self.assertEqual(rest[:2], ["/bin/sh", "-c"])
        self.assertTrue(rest[2].startswith(f'echo "{watch.IN_UNIT}"; '))
        self.assertTrue(rest[2].endswith('exec "$@"'))
        self.assertEqual(rest[4:], self.LAUNCHER)
        self.assertNotIn("--no-power-off", command)

    def test_a_scope_and_not_a_service_so_the_launcher_stays_the_looks_child(self):
        # Its output and its exit code are read as ever; and no unit's own
        # settings (a user, a folder, an environment) have to be got right.
        _, calls = self.start(self.ended(out=self.MARK))
        command, options = calls[0][0][0], calls[0][1]
        self.assertIn("--scope", command)
        self.assertIn("--user", command)   # the user's own systemd: nothing here is root's
        self.assertNotIn("sudo", command)
        self.assertEqual(Path(options["cwd"]), REPO)
        self.assertTrue(options["capture_output"])

    def test_the_users_systemd_is_named_for_systemd_run_alone(self):
        # A look's service has no XDG_RUNTIME_DIR, and the conversation never
        # had one: the shell takes it out again before the launcher.
        _, calls = self.start(self.ended(out=self.MARK))
        command, options = calls[0][0][0], calls[0][1]
        self.assertEqual(options["env"]["XDG_RUNTIME_DIR"], "/run/user/1000")
        self.assertIn("unset XDG_RUNTIME_DIR; ", command[command.index("-c") + 1])
        self.assertTrue(options["env"]["LANG"])
        # Where the look has one of its own (run by hand, from a login), it stays.
        _, calls = self.start(self.ended(out=self.MARK),
                              environment={"XDG_RUNTIME_DIR": "/run/user/1234"})
        command, options = calls[0][0][0], calls[0][1]
        self.assertEqual(options["env"]["XDG_RUNTIME_DIR"], "/run/user/1234")
        self.assertNotIn("unset", command[command.index("-c") + 1])

    def test_a_launcher_that_refuses_in_its_unit_is_passed_on_and_not_run_again(self):
        said, calls = self.start(self.ended(
            2, self.MARK, b"'JustChat' is already listening (process 77), and so on.\n"))
        self.assertEqual(said, "no chat: 'JustChat' is already listening (process 77), and so on.")
        self.assertEqual(len(calls), 1)

    def test_what_the_launcher_says_first_is_read_past_the_mark(self):
        said, _ = self.start(self.ended(1, self.MARK + b"ui.sh: that interface is already "
                                                       b"running, and so on.\nLeave it.\n"))
        self.assertEqual(said, "no chat: ui.sh: that interface is already running, and so on.")

    def test_where_the_unit_cannot_be_made_it_is_started_as_ever_and_the_line_says_why(self):
        said, calls = self.start(
            self.ended(1, b"", b"Failed to connect to user scope bus via local transport: "
                              b"No such file or directory\nand more\n"),
            self.ended(out=b"Started as the interface.\n"))
        self.assertEqual(said, "started the chat 'JustChat', without a unit of its own (Failed "
                               "to connect to user scope bus via local transport: No such file "
                               "or directory)")
        # The second run is the launcher itself, in the look's own environment.
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][0][0], self.LAUNCHER)
        self.assertNotIn("XDG_RUNTIME_DIR", calls[1][1]["env"])

    def test_a_refusal_after_that_is_a_refusal_as_ever(self):
        said, calls = self.start(self.ended(1, b"", b"Failed to start transient scope unit.\n"),
                                 self.ended(2, b"", b"ui.sh: a headless run needs tmux.\n"))
        self.assertEqual(said, "no chat: ui.sh: a headless run needs tmux.")
        self.assertEqual(len(calls), 2)

    def test_a_systemd_run_that_cannot_be_run_or_says_nothing_is_the_same(self):
        said, calls = self.start(OSError("no such file: systemd-run"), self.ended())
        self.assertEqual(said, "started the chat 'JustChat', without a unit of its own "
                               "(systemd-run could not be run: no such file: systemd-run)")
        self.assertEqual(len(calls), 2)
        said, _ = self.start(self.ended(1), self.ended())
        self.assertEqual(said, "started the chat 'JustChat', without a unit of its own "
                               "(systemd-run ended with code 1)")

    def test_a_launcher_that_hangs_in_its_unit_is_not_started_a_second_time(self):
        # What it had started by then is not known: a second start could be
        # a second conversation.
        said, calls = self.start(subprocess.TimeoutExpired(["systemd-run"], 60))
        self.assertTrue(said.startswith("no chat: "), said)
        self.assertEqual(len(calls), 1)

    def test_where_no_unit_is_to_be_had_the_line_says_why_and_where_none_is_wanted_nothing(self):
        why = "the user's own systemd ends with their last login: robot does not linger"
        said, calls = self.start(self.ended(), runtime=("", why))
        self.assertEqual(said, f"started the chat 'JustChat', without a unit of its own ({why})")
        self.assertEqual([call[0][0] for call in calls], [self.LAUNCHER])
        said, calls = self.start(self.ended(), runtime=("", ""))
        self.assertEqual(said, "started the chat 'JustChat'")
        self.assertEqual([call[0][0] for call in calls], [self.LAUNCHER])

    def runtime(self, environment=None, *, program="/usr/bin/systemd-run", user=(1000, "robot"),
                there=True, lingers=True):
        """unit_runtime on a machine made up for it: whether systemd-run is
        there, who the user is, whether their systemd runs and lingers."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        runs = Path(folder.name) / "run-user-1000"
        if there:
            runs.mkdir()
        linger = Path(folder.name) / "linger"
        linger.mkdir()
        if lingers and user:
            (linger / user[1]).write_text("", encoding="ascii")
        variables = {"XDG_RUNTIME_DIR": str(runs)}
        variables.update(environment or {})
        with mock.patch.object(watch, "LINGER_DIR", str(linger)):
            return watch.unit_runtime(variables, which=lambda name: program,
                                      user=lambda: user), str(runs)

    def test_a_unit_is_to_be_had_where_the_users_systemd_runs_and_outlasts_their_logins(self):
        (runtime, why), runs = self.runtime()
        self.assertEqual((runtime, why), (runs, ""))

    def test_without_a_runtime_folder_named_it_is_the_one_of_the_users_number(self):
        with mock.patch.object(watch.os.path, "isdir", lambda path: path == "/run/user/1000"), \
                mock.patch.object(watch.os.path, "exists", lambda path: True):
            self.assertEqual(
                watch.unit_runtime({}, which=lambda name: "/usr/bin/systemd-run",
                                   user=lambda: (1000, "robot")), ("/run/user/1000", ""))

    def test_none_where_the_users_systemd_is_not_running_and_the_reason_is_given(self):
        (runtime, why), runs = self.runtime(there=False)
        self.assertEqual(runtime, "")
        self.assertEqual(why, f"the user's own systemd is not running: no {runs}")

    def test_none_where_it_would_end_with_the_users_last_login(self):
        # Without lingering the user's systemd stops when they log out, and
        # everything in it with it: the conversation must not live there.
        (runtime, why), _ = self.runtime(lingers=False)
        self.assertEqual(runtime, "")
        self.assertEqual(why, "the user's own systemd ends with their last login: robot does "
                              "not linger")

    def test_none_and_no_reason_where_there_is_no_systemd_or_the_setting_says_no(self):
        self.assertEqual(self.runtime(program=None)[0], ("", ""))   # a PC
        self.assertEqual(self.runtime(user=None)[0], ("", ""))
        for word in ("no", "off", "0", "false", " No "):
            self.assertEqual(self.runtime({watch.OWN_UNIT_ENV: word})[0], ("", ""), word)
        for word in ("", "yes", "1"):
            self.assertTrue(self.runtime({watch.OWN_UNIT_ENV: word})[0][0], word)

    def test_the_tests_themselves_reach_no_systemd(self):
        # Every start of this file's that is not a stand-in altogether has
        # unit_runtime or subprocess.run stood in for: said here once more for
        # the one way past both.
        with mock.patch.object(watch.subprocess, "run", return_value=self.ended()) as run, \
                mock.patch.dict(os.environ, {watch.OWN_UNIT_ENV: "no"}):
            self.assertEqual(watch.start_chat("JustChat", self.MOMENT),
                             "started the chat 'JustChat'")
        self.assertEqual([call[0][0] for call in run.call_args_list], [self.LAUNCHER])


class TheSentencesAsSoundFiles(WatchCase):
    """The real _say, with stand-ins for the speech service and the player."""

    def setUp(self):
        super().setUp()
        from robot import speaking

        self.speaking = speaking
        self.made, self.played = [], []
        self.voice, self.pace = "eve", 1.0
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as sound:
            sound.setnchannels(1)
            sound.setsampwidth(2)
            sound.setframerate(24000)
            sound.writeframes(b"\0\0" * 36000)  # a second and a half
        self.wav = buffer.getvalue()
        stand_ins = {
            "synthesize": lambda text: self.made.append(text) or self.wav,
            "voice": lambda: self.voice, "speed": lambda: self.pace,
            "find_speakers": lambda: ("plughw:0", "the speakers"),
            "play": lambda path, seconds, device: self.played.append(
                (path.name, seconds, device, path.read_bytes() == self.wav)),
        }
        for name, stand_in in stand_ins.items():
            patch = mock.patch.object(speaking, name, stand_in)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.datadir.root)})
        patch.start()
        self.addCleanup(patch.stop)
        self.folder_of_speech = self.datadir.root / "watch_speech"

    def files(self):
        return sorted(path.name for path in self.folder_of_speech.iterdir())

    def test_a_sentence_is_made_once_and_played_from_its_file_after_that(self):
        for _ in range(3):
            watch._say("I see nobody")
        self.assertEqual(self.made, ["I see nobody"])
        self.assertEqual(len(self.played), 3)
        name, seconds, device, whole = self.played[0]
        self.assertEqual((seconds, device, whole), (1.5, "plughw:0", True))
        self.assertEqual(self.files(), [name])
        self.assertRegex(name, r"^[0-9a-f]{10}_eve_1\.wav$")

    def test_each_sentence_has_a_file_of_its_own(self):
        watch._say("I see nobody")
        watch._say("Let us have a chat")
        watch._say("I see nobody")
        self.assertEqual(self.made, ["I see nobody", "Let us have a chat"])
        self.assertEqual(len(self.files()), 2)

    def test_another_voice_or_speed_is_made_anew_and_the_old_file_goes(self):
        watch._say("I see nobody")
        watch._say("Let us have a chat")
        self.voice = "Rex 2"
        watch._say("I see nobody")
        self.pace = 1.2
        watch._say("I see nobody")
        watch._say("I see nobody")
        self.assertEqual(self.made, ["I see nobody", "Let us have a chat",
                                     "I see nobody", "I see nobody"])
        names = self.files()
        self.assertEqual(len(names), 2)  # one per sentence: the other one's is untouched
        self.assertTrue(any(name.endswith("_Rex-2_1.2.wav") for name in names))
        self.assertTrue(any(name.endswith("_eve_1.wav") for name in names))

    def test_a_file_that_is_no_sound_is_made_again(self):
        watch._say("I see nobody")
        (self.folder_of_speech / self.files()[0]).write_bytes(b"not a sound file")
        watch._say("I see nobody")
        self.assertEqual(len(self.made), 2)
        self.assertTrue(self.played[-1][3])

    def test_a_service_that_cannot_be_reached_matters_only_the_first_time(self):
        def down(text):
            raise RuntimeError("xAI could not be reached")

        with mock.patch.object(self.speaking, "synthesize", down):
            with self.assertRaisesRegex(RuntimeError, "could not be reached"):
                watch._say("I see nobody")
        self.assertEqual(self.played, [])
        self.assertFalse(self.folder_of_speech.exists() and self.files())
        watch._say("I see nobody")
        with mock.patch.object(self.speaking, "synthesize", down):
            watch._say("I see nobody")
        self.assertEqual(len(self.played), 2)


class TheSoundInUse(unittest.TestCase):
    def proc(self, *programs):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for number, program in enumerate(programs, start=100):
            (Path(folder.name) / str(number)).mkdir()
            (Path(folder.name) / str(number) / "comm").write_text(program + "\n",
                                                                  encoding="ascii")
        (Path(folder.name) / "meminfo").write_text("x", encoding="ascii")
        (Path(folder.name) / "999").mkdir()  # a process that ended: no comm to read
        return folder.name

    def test_nothing_when_neither_program_runs(self):
        self.assertEqual(watch.sound_in_use(self.proc("bash", "python", "arecord-like")), "")

    def test_a_recorder_is_the_microphone_in_use(self):
        self.assertEqual(watch.sound_in_use(self.proc("bash", "arecord")), "the microphone")

    def test_a_player_is_the_speakers_in_use(self):
        self.assertEqual(watch.sound_in_use(self.proc("aplay", "bash")), "the speakers")

    def test_where_there_is_no_list_of_processes_nothing_is_in_use(self):
        self.assertEqual(watch.sound_in_use(os.path.join(self.proc(), "none")), "")


class TheSavedChats(WatchCase):
    def chat(self, stem):
        for ending in (".json", ".txt"):
            (self.datadir.chats_dir / (stem + ending)).write_text("x", encoding="ascii")

    def names(self):
        return sorted(os.listdir(self.datadir.chats_dir))

    def test_only_the_newest_looks_keep_theirs(self):
        for minute in range(5):
            self.chat(f"Watch_2026-12-08_12{minute:02d}00")
        self.assertEqual(watch.prune_chats(self.datadir, keep=2), 6)
        self.assertEqual(self.names(), [
            "Watch_2026-12-08_120300.json", "Watch_2026-12-08_120300.txt",
            "Watch_2026-12-08_120400.json", "Watch_2026-12-08_120400.txt"])

    def test_no_other_instructions_chat_is_touched(self):
        self.chat("Watch_2026-12-08_120000")
        self.chat("Watch_2026-12-08_120100_4321")
        self.chat("Watch_2026-12-08_120200")
        for stem in ("Night watch_2026-12-08_120000", "Watch tower_2026-12-08_120000",
                     "Watch_notes", "Agent_2026-12-08_120000"):
            self.chat(stem)
        self.assertEqual(watch.prune_chats(self.datadir, keep=1), 4)
        left = self.names()
        self.assertEqual(len(left), 10)
        self.assertIn("Watch_2026-12-08_120200.json", left)
        self.assertIn("Watch tower_2026-12-08_120000.json", left)

    def test_a_look_removes_them_as_it_goes(self):
        self.on()
        for minute in range(watch.KEEP_CHATS + 3):
            self.chat(f"Watch_2026-12-08_{12 + minute // 60:02d}{minute % 60:02d}00")
        self.look("NOBODY")
        self.assertEqual(len(self.names()), 2 * watch.KEEP_CHATS)


class TheSwitch(WatchCase):
    def test_it_is_off_until_switched_on(self):
        self.assertEqual(watch.status(self.datadir, timer=self.timer),
                         ["The watch is OFF: no looks through the camera."])
        self.assertEqual(self.timer_calls, [])

    def test_on_starts_the_timer_and_off_stops_it(self):
        told = self.on()
        self.assertTrue((self.datadir.root / "watch_on").exists())
        self.assertEqual(self.timer_calls[0], "enable --now robot-watch.timer")
        self.assertTrue(any(line.startswith("The watch is ON") for line in told))
        self.assertTrue(any("waits while the microphone or the speakers" in line
                            for line in told))
        self.timer_calls.clear()
        told = watch.switch_off(self.datadir, timer=self.timer)
        self.assertEqual(self.timer_calls, ["disable --now robot-watch.timer"])
        self.assertEqual(told, ["The watch is OFF: no looks through the camera."])
        self.assertFalse((self.datadir.root / "watch_on").exists())
        watch.switch_off(self.datadir, timer=self.timer)  # off when it is off already

    def test_it_says_when_the_timer_is_not_running(self):
        told = watch.switch_on(self.datadir, timer=lambda *words: (3, "inactive"))
        self.assertTrue(any("its timer is not running (inactive)" in line for line in told))

    def test_where_there_is_no_systemd_nothing_is_said_of_the_timer(self):
        told = watch.switch_on(self.datadir, timer=lambda *words: (None, ""))
        self.assertFalse(any("timer" in line for line in told))

    def test_the_status_tells_what_was_seen_and_the_last_look(self):
        self.on()
        self.look("PERSON")
        self.work.mkdir(exist_ok=True)
        (self.work / "last.txt").write_text("2026-12-08 12:00:09 person, as before\n",
                                            encoding="utf-8")
        told = watch.status(self.datadir, timer=self.timer)
        self.assertIn("Seen last: person, since 2026-12-08 12:00:00.", told)
        self.assertIn("Last look: 2026-12-08 12:00:09 person, as before", told)


class TheRunOfALook(WatchCase):
    """ask_the_model, with a stand-in for the program."""

    def ask(self, outcome=None, code=0, said=b""):
        def program(command, **how):
            self.command, self.how = command, how
            if outcome is not None:
                Path(command[command.index("--result-file") + 1]).write_text(
                    json.dumps(outcome), encoding="utf-8")
            return subprocess.CompletedProcess(command, code, b"", said)

        self.work.mkdir(exist_ok=True)
        with mock.patch.object(watch.subprocess, "run", side_effect=program):
            return watch.ask_the_model(self.work / "photo.jpg", self.work)

    def test_the_instruction_is_run_headless_with_the_photo_named(self):
        answer = self.ask({"status": "completed", "error": None, "final_text": "NOBODY"})
        self.assertEqual(answer, "NOBODY")
        self.assertEqual(self.command[1:6], ["-m", "robot.main", "-l", "Watch", "--headless"])
        extra = Path(self.command[self.command.index("--extra-file") + 1])
        self.assertEqual(extra.read_text(encoding="utf-8"),
                         f"The photo: {self.work / 'photo.jpg'}\n")
        self.assertEqual(self.how["cwd"], str(REPO))
        self.assertEqual(self.how["timeout"], watch.RUN_TIMEOUT)

    def test_a_run_that_ended_in_an_error_is_a_failed_look(self):
        with self.assertRaisesRegex(watch.LookFailed, "the run failed: no key"):
            self.ask({"status": "error", "error": "no key", "final_text": ""}, code=1)

    def test_an_earlier_looks_result_is_not_taken_for_this_ones(self):
        self.work.mkdir(exist_ok=True)
        (self.work / "result.json").write_text(
            json.dumps({"status": "completed", "final_text": "PERSON"}), encoding="utf-8")
        with self.assertRaisesRegex(watch.LookFailed, "the run failed: it would not start"):
            self.ask(None, code=2, said=b"error\nit would not start\n")

    def test_a_run_that_does_not_end_is_stopped(self):
        self.work.mkdir(exist_ok=True)
        with mock.patch.object(watch.subprocess, "run",
                               side_effect=subprocess.TimeoutExpired("x", 75)):
            with self.assertRaisesRegex(watch.LookFailed, "did not end within 75 s"):
                watch.ask_the_model(self.work / "photo.jpg", self.work)


class TheDetector(WatchCase):
    """ROBOT_WATCH_DETECTOR: the model through the API, or YOLOE on the Pi."""

    def choose(self, value):
        patch = mock.patch.dict(os.environ, {watch.DETECTOR_ENV: value})
        patch.start()
        self.addCleanup(patch.stop)

    def stand_ins(self, problem=""):
        """The two detectors and YOLOE's check, as stand-ins that say who was asked."""
        from robot import yoloe

        self.asked = []
        for name, answer in (("ask_the_model", "PERSON"), ("ask_yoloe", "PERSON (YOLOE 0.91)")):
            patch = mock.patch.object(watch, name, lambda picture, work, name=name, answer=answer:
                                      self.asked.append(name) or answer)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(yoloe, "problem", lambda model=None: problem)
        patch.start()
        self.addCleanup(patch.stop)

    def look_as_chosen(self):
        def take(path):
            self.photos.append(path)
            path.write_bytes(b"jpeg")

        return watch.look(self.datadir, photo=take, say=self.said.append, in_use=lambda: "",
                          now=datetime(2026, 12, 10, 12, 0, 0))

    def test_the_api_unless_yoloe_is_chosen(self):
        for value, chosen in (("", "api"), ("api", "api"), (" API ", "api"),
                              ("yoloe", "yoloe"), (" YOLOE\n", "yoloe")):
            with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: value}):
                self.assertEqual(watch.detector(), chosen, repr(value))
        os.environ.pop(watch.DETECTOR_ENV)
        self.assertEqual(watch.detector(), "api")

    def test_anything_else_is_no_detector(self):
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "claude"}):
            with self.assertRaisesRegex(watch.LookFailed,
                                        "ROBOT_WATCH_DETECTOR is 'claude', which is neither "
                                        "api nor yoloe"):
                watch.detector()

    def test_a_look_asks_the_model_by_default(self):
        self.on()
        self.stand_ins()
        self.assertEqual(self.look_as_chosen(), (True, "person: said 'Let us have a chat'"))
        self.assertEqual(self.asked, ["ask_the_model"])

    def test_with_yoloe_chosen_a_look_asks_yoloe_and_the_rest_is_as_ever(self):
        self.on()
        self.choose("yoloe")
        self.stand_ins()
        worked, line = self.look_as_chosen()
        self.assertEqual((worked, line), (True, "person: said 'Let us have a chat' (YOLOE 0.91)"))
        self.assertEqual(self.asked, ["ask_yoloe"])
        self.assertEqual(self.photos, [self.work / "photo.jpg"])
        self.assertEqual(self.said, ["Let us have a chat"])
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")

    def test_a_detector_that_is_no_detector_fails_the_look_before_the_photo(self):
        self.on()
        self.choose("yolo")
        self.stand_ins()
        worked, line = self.look_as_chosen()
        self.assertEqual((worked, line),
                         (False, "ROBOT_WATCH_DETECTOR is 'yolo', which is neither api nor yoloe"))
        self.assertEqual((self.photos, self.asked, self.said), ([], [], []))

    def test_yoloe_that_cannot_look_fails_the_look_before_the_photo(self):
        # Never the paid detector in its place without a word.
        self.on()
        self.choose("yoloe")
        self.stand_ins(problem="not installed: onnxruntime (pip install ...)")
        worked, line = self.look_as_chosen()
        self.assertEqual((worked, line),
                         (False, "YOLOE cannot look: not installed: onnxruntime (pip install ...)"))
        self.assertEqual((self.photos, self.asked), ([], []))

    def test_the_status_names_the_detector(self):
        self.on()
        self.stand_ins()
        told = watch.status(self.datadir, timer=self.timer)
        self.assertTrue(any(line.startswith("It looks with the instruction 'Watch' through "
                                            "Anthropic's API") for line in told), told)
        self.choose("yoloe")
        told = watch.status(self.datadir, timer=self.timer)
        self.assertTrue(any(line.startswith("It looks with YOLOE on the Pi itself") for line in told))
        self.assertFalse(any(line.startswith("note:") for line in told))

    def test_the_status_says_what_keeps_yoloe_from_looking(self):
        self.on()
        self.choose("yoloe")
        self.stand_ins(problem="no model at /m (scripts/yoloe_export.py makes it, on a PC)")
        told = watch.status(self.datadir, timer=self.timer)
        self.assertIn("note: YOLOE cannot look: no model at /m (scripts/yoloe_export.py makes "
                      "it, on a PC).", told)

    def test_the_status_says_when_the_setting_is_wrong(self):
        self.on()
        self.choose("both")
        told = watch.status(self.datadir, timer=self.timer)
        self.assertIn("note: ROBOT_WATCH_DETECTOR is 'both', which is neither api nor yoloe: "
                      "every look fails until it is put right in ~/robot/.env.", told)

    def test_the_status_command_reads_the_detector_from_the_env_file(self):
        self.on()
        self.stand_ins()
        env_file = self.folder / "zz.env"
        env_file.write_text("ROBOT_WATCH_DETECTOR=yoloe\n", encoding="utf-8")
        printed = io.StringIO()
        with mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                mock.patch.object(main, "ENV_FILE", env_file), \
                mock.patch.object(watch.shutil, "which", return_value=None), \
                mock.patch("sys.stdout", printed):
            os.environ.pop(watch.DETECTOR_ENV)  # not set by hand: only the file names it
            self.assertEqual(watch.main(["status"]), 0)
        self.assertIn("It looks with YOLOE on the Pi itself", printed.getvalue())


class FakeHead:
    """robot.head as the watch uses it: what was asked of it, and where it
    then points."""

    HOME_ENV = watch.head.HOME_ENV
    in_words = staticmethod(watch.head.in_words)

    def __init__(self):
        self.there = True
        self.at = {"pan": 0.0, "tilt": 0.0}  # level, which is not its home
        self.home_at = {"pan": 0.0, "tilt": 25.0}
        self.trouble = ""  # what is wrong with the setting that names a home
        self.asked = []
        self.fails = None
        self.resting = False  # taken home before a power-off, to stay there

    def available(self):
        return self.there

    def at_rest(self):
        return self.resting

    def home(self):
        return dict(self.home_at)

    def home_problem(self):
        return self.trouble

    def pointing(self, wait=None):
        self.asked.append(("pointing", wait))
        return dict(self.at)

    def look_towards(self, right, up, speed=None, wait=None):
        if self.fails:
            raise self.fails
        self.asked.append(("towards", round(right, 1), round(up, 1), speed, wait))
        self.at = {"pan": self.at["pan"] + right, "tilt": self.at["tilt"] + up}
        return dict(self.at)

    def look_home(self, speed=None, wait=None):
        self.asked.append(("home", speed, wait))
        self.at = dict(self.home_at)
        return dict(self.at)


class TheHeadFollows(WatchCase):
    """With YOLOE and a head whose servos are tuned, a look turns the head to
    the person it saw, and back to its home once nobody is there: straight
    ahead and 25 degrees up, the owner's word. Here it turns to the middle
    of them (ROBOT_WATCH_AIM=middle), which is plain to count; what it turns
    to by itself, their face, is TheFaceIsAimedAt."""

    # A photo of 640 x 360 seen 51.6 degrees across has a focal length of
    # 662.0 pixels. The box's middle is at 520,180: 200 pixels to the right.
    RIGHT = "PERSON (YOLOE 0.87) at 420,80 to 620,280 of 640x360"
    MIDDLE = "PERSON (YOLOE 0.87) at 300,100 to 350,270 of 640x360"  # 5 pixels off
    NOBODY = "NOBODY (YOLOE 0.02)"
    TURNED = "; the head turned to pan +17, tilt +0"

    def setUp(self):
        super().setUp()
        self.head = FakeHead()
        for patch in (mock.patch.object(watch, "head", self.head),
                      mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe",
                                                   watch.AIM_ENV: "middle"})):
            patch.start()
            self.addCleanup(patch.stop)
        # A look has set the head since the Pi started, as on any day but in
        # its first seconds: what the first look after a start does is
        # TheHeadAfterAStart.
        watch._note_placed(self.work)

    def moves(self):
        return [call for call in self.head.asked if call[0] != "pointing"]

    def test_where_the_person_is_seen_from_the_middle_of_the_photo(self):
        right, up = watch.person_at(self.RIGHT)
        self.assertAlmostEqual(right, 16.81, places=2)
        self.assertAlmostEqual(up, 0.0, places=6)
        # Up and to the left: the middle at 70,50 is 250 pixels left and 130 up.
        right, up = watch.person_at("PERSON (YOLOE 0.4) at 20,0 to 120,100 of 640x360")
        self.assertAlmostEqual(right, -20.69, places=2)
        self.assertAlmostEqual(up, 11.11, places=2)
        # A larger photo of the same view: the same angles.
        right, up = watch.person_at("PERSON (YOLOE 0.4) at 840,160 to 1240,560 of 1280x720")
        self.assertAlmostEqual(right, 16.81, places=2)
        self.assertAlmostEqual(up, 0.0, places=6)

    def test_the_photo_is_as_wide_as_logitech_says_the_camera_sees(self):
        # 58 degrees from corner to corner of a 16:9 picture, the maker's figure.
        focal = 320 / math.tan(math.radians(watch.VIEW_ACROSS / 2))
        corner = 2 * math.degrees(math.atan(math.hypot(320, 180) / focal))
        self.assertAlmostEqual(corner, 58.0, places=1)

    def test_an_answer_that_does_not_say_where_is_nobody_to_turn_to(self):
        for answer in ("PERSON", "PERSON (YOLOE 0.87)", self.NOBODY,
                       "PERSON (YOLOE 0.87) at 300,100 to 200,270 of 640x360",
                       "PERSON (YOLOE 0.87) at 0,0 to 700,100 of 640x360",
                       "PERSON (YOLOE 0.87) at 0,0 to 0,0 of 0x0"):
            self.assertIsNone(watch.person_at(answer), answer)

    def test_a_person_to_one_side_is_brought_to_the_middle(self):
        self.on()
        self.assertEqual(self.look(self.RIGHT),
                         (True, "person: said 'Let us have a chat' (YOLOE 0.87)" + self.TURNED))
        self.assertEqual(self.moves(),
                         [("towards", 16.8, 0.0, watch.FOLLOW_SPEED, watch.FOLLOW_WAIT)])
        # And again from wherever they are seen at the next look.
        worked, line = self.look("PERSON (YOLOE 0.80) at 20,0 to 120,100 of 640x360", second=20)
        self.assertEqual(line, "person, as before (YOLOE 0.80); the head turned to pan -4, tilt +11")
        self.assertEqual(self.moves()[-1][:3], ("towards", -20.7, 11.1))

    def test_a_person_in_the_middle_is_left_there(self):
        self.on()
        self.assertEqual(self.look(self.MIDDLE),
                         (True, "person: said 'Let us have a chat' (YOLOE 0.87)"))
        self.assertEqual(self.head.asked, [])

    def test_the_conversation_starts_with_the_camera_on_them(self):
        self.on()
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: "JustChat"}):
            self.assertEqual(self.look(self.RIGHT),
                             (True, "person: started the chat 'JustChat' (YOLOE 0.87)" + self.TURNED))
        self.assertEqual(self.chats, [("start", "JustChat")])
        self.assertEqual(len(self.moves()), 1)

    def test_nobody_for_a_minute_and_it_goes_back_to_its_home(self):
        self.on()
        self.look(self.RIGHT)
        self.head.asked.clear()
        self.head.at = {"pan": 31.0, "tilt": -6.0}
        for minute, second in ((0, 20), (0, 40), (1, 0)):
            self.look(self.NOBODY, minute=minute, second=second)
            self.assertEqual(self.moves(), [], (minute, second))
        # The fourth look in a row without them, a minute after the first.
        worked, line = self.look(self.NOBODY, minute=1, second=20)
        self.assertTrue(worked)
        self.assertTrue(line.endswith("(YOLOE 0.02); the head back to pan +0, tilt +25"), line)
        self.assertEqual(self.moves(), [("home", watch.FOLLOW_SPEED, watch.FOLLOW_WAIT)])
        # There it stays: the looks after that find it at home.
        self.look(self.NOBODY, minute=1, second=40)
        self.assertEqual(len(self.moves()), 1)

    def test_the_kept_photo_of_a_miss_is_named_by_its_score_alone(self):
        # Seen on the Pi on 2026-12-25: "..._YOLOE-0.04-the-head-back-to-pan-0-tilt-0.jpg".
        self.on()
        with mock.patch.dict(os.environ, {watch.CHAT_ENV: "JustChat"}):
            self.look(self.RIGHT)
            self.head.at = {"pan": 31.0, "tilt": -6.0}
            for minute, second in ((0, 20), (0, 40), (1, 0)):
                self.look(self.NOBODY, minute=minute, second=second)
            self.heard = datetime(2026, 12, 8, 12, 1, 10)  # they speak: the chat goes on
            worked, line = self.look(self.NOBODY, minute=1, second=20)
        self.assertIn("the head back to pan +0, tilt +25", line)
        kept = sorted(path.name for path in (self.work / watch.KEPT_FOLDER).glob("*.jpg"))
        self.assertEqual(kept, ["2026-12-08_120020_YOLOE-0.02.jpg",
                                "2026-12-08_120040_YOLOE-0.02.jpg",
                                "2026-12-08_120100_YOLOE-0.02.jpg",
                                "2026-12-08_120120_YOLOE-0.02.jpg"])

    def test_a_look_that_falls_a_second_or_two_short_of_the_minute_still_counts(self):
        self.head.at = {"pan": 31.0, "tilt": 0.0}
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 56.0), "")
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 57.0),
                         "; the head back to pan +0, tilt +25")

    def test_a_head_that_is_at_home_already_is_not_touched(self):
        asked = []
        self.head.at = {"pan": 1.5, "tilt": 23.0}
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0,
                                      turn=lambda needed: asked.append("turn") or True), "")
        # Nor is a robot that listens asked for its microphone for nothing.
        self.assertEqual((self.moves(), asked), ([], []))

    def test_a_head_that_looks_straight_ahead_and_level_is_not_at_home(self):
        # Until 2026-12-27 that was where it went back to.
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0),
                         "; the head back to pan +0, tilt +25")
        self.assertEqual(self.moves(), [("home", watch.FOLLOW_SPEED, watch.FOLLOW_WAIT)])

    def test_home_is_where_the_head_says_it_is(self):
        # Another place named in the .env, or one a limit cut short.
        self.head.home_at = {"pan": -20.0, "tilt": 10.0}
        self.head.at = {"pan": -18.5, "tilt": 11.0}
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0), "")
        self.head.at = {"pan": 0.0, "tilt": 25.0}
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0),
                         "; the head back to pan -20, tilt +10")

    def test_a_servo_whose_place_is_not_known_does_not_keep_it_from_home(self):
        self.head.at = {"pan": None, "tilt": 25.5}
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0), "")
        self.head.at = {"pan": None, "tilt": 0.0}
        self.assertIn("the head back to", watch.follow(self.NOBODY, watch.NOBODY, 300.0))

    def test_the_microphone_is_asked_for_before_the_move_and_given_back_after(self):
        order = []

        def turn(needed):
            order.append(("turn", needed()))
            return True

        def towards(right, up, speed=None, wait=None):
            order.append("move")
            return {"pan": right, "tilt": up}

        with mock.patch.object(self.head, "look_towards", towards), \
                mock.patch.object(watch.turns, "done", lambda: order.append("done")):
            self.assertEqual(watch.follow(self.RIGHT, watch.PERSON, 0.0, turn=turn), self.TURNED)
        self.assertEqual(order, [("turn", True), "move", "done"])

    def test_while_somebody_is_speaking_the_head_stays_where_it_is(self):
        gave_back = []
        with mock.patch.object(watch.turns, "done", lambda: gave_back.append(True)):
            said = watch.follow(self.RIGHT, watch.PERSON, 0.0, turn=lambda needed: False)
        self.assertEqual(said, "; the head stays: the microphone is in use")
        self.assertEqual((self.moves(), gave_back), ([], [True]))

    AT_REST = "; the head stays: it is at rest before a power-off"

    def test_a_head_at_rest_before_a_power_off_is_turned_to_nobody(self):
        # A spoken "bye" has taken it home (the owner's word, 2026-12-29):
        # the looks that are still made until the power goes leave it there.
        self.on()
        self.head.resting = True
        asked = []

        def turn(needed):
            asked.append("turn")
            return True

        self.assertEqual(self.look(self.RIGHT),
                         (True, "person: said 'Let us have a chat' (YOLOE 0.87)" + self.AT_REST))
        self.assertEqual(watch.follow(self.RIGHT, watch.PERSON, 0.0, turn=turn), self.AT_REST)
        # Nor is it taken "back": it is at home, whatever the chip says.
        self.head.at = {"pan": 31.0, "tilt": -6.0}
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0, turn=turn), self.AT_REST)
        # Nothing was asked of the head, and no robot of its microphone.
        self.assertEqual((self.head.asked, asked), ([], []))

    def test_at_rest_a_look_that_had_nothing_to_turn_says_nothing_of_it(self):
        self.on()
        self.head.resting = True
        self.assertEqual(self.look(self.MIDDLE),
                         (True, "person: said 'Let us have a chat' (YOLOE 0.87)"))
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 10.0), "")

    def test_a_head_that_came_to_rest_while_the_look_waited_to_turn_it(self):
        # The head itself turns nothing then (head.look_towards asks with the
        # bus in hand), and the look says why.
        gave_back = []

        def towards(right, up, speed=None, wait=None):
            self.head.resting = True
            return {}

        with mock.patch.object(self.head, "look_towards", towards), \
                mock.patch.object(watch.turns, "done", lambda: gave_back.append(True)):
            said = watch.follow(self.RIGHT, watch.PERSON, 0.0, turn=lambda needed: True)
        self.assertEqual((said, gave_back), (self.AT_REST, [True]))

    def test_when_the_rest_is_over_the_head_follows_again(self):
        self.head.resting = True
        self.assertEqual(watch.follow(self.RIGHT, watch.PERSON, 0.0), self.AT_REST)
        self.head.resting = False
        self.assertEqual(watch.follow(self.RIGHT, watch.PERSON, 0.0), self.TURNED)

    def test_a_head_of_which_nothing_is_known_and_that_is_not_at_rest_gets_no_words(self):
        with mock.patch.object(self.head, "look_home", lambda speed=None, wait=None: {}):
            self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0), "")

    def test_the_setting_that_leaves_the_head_alone(self):
        self.on()
        for word in ("no", " OFF ", "0", "false"):
            with mock.patch.dict(os.environ, {watch.FOLLOW_ENV: word}):
                self.assertFalse(watch.following(), word)
                self.assertNotIn("head", self.look(self.RIGHT)[1])
                self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0), "")
        self.assertEqual(self.head.asked, [])
        for word in ("", "yes", "on"):
            with mock.patch.dict(os.environ, {watch.FOLLOW_ENV: word}):
                self.assertTrue(watch.following(), word)

    def test_without_a_head_nothing_is_turned_and_nothing_is_said_of_one(self):
        self.on()
        self.head.there = False
        self.assertEqual(self.look(self.RIGHT),
                         (True, "person: said 'Let us have a chat' (YOLOE 0.87)"))
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 300.0), "")
        self.assertEqual(self.head.asked, [])

    def test_the_models_looks_turn_nothing(self):
        self.on()
        with mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "api"}):
            self.assertNotIn("head", self.look(self.RIGHT)[1])
            self.head.at = {"pan": 31.0, "tilt": 0.0}
            self.assertEqual(watch.follow("NOBODY", watch.NOBODY, 300.0), "")
        self.assertEqual(self.head.asked, [])

    def test_a_head_that_cannot_be_turned_costs_no_look(self):
        from robot import head

        self.on()
        self.head.fails = head.HeadBusy("another program has the head and is\nstill using it")
        self.assertEqual(self.look(self.RIGHT),
                         (True, "person: said 'Let us have a chat' (YOLOE 0.87); the head was "
                                "not turned: another program has the head and is still using it"))
        self.assertEqual(self.said, ["Let us have a chat"])
        self.assertEqual(watch.read_state(self.datadir)["seen"], "person")

    def test_the_status_says_that_the_head_follows_or_that_it_is_left_alone(self):
        from robot import yoloe

        self.on()
        with mock.patch.object(yoloe, "problem", lambda model=None: ""):
            told = watch.status(self.datadir, timer=self.timer)
            self.assertIn("The head turns to whoever a look sees, to the middle of them, and "
                          "back to its home (pan 0, tilt 25 up) once nobody has been seen for "
                          "1 minute (ROBOT_WATCH_FOLLOW=no in ~/robot/.env: the looks leave it "
                          "alone; ROBOT_HEAD_HOME=PAN,TILT: another home).", told)
            self.assertIn("After a start of the Pi the first look that sees nobody takes the "
                          "head to its home at once.", told)
            self.assertFalse(any(line.startswith("note:") for line in told), told)
            with mock.patch.dict(os.environ, {watch.AIM_ENV: ""}):
                told = watch.status(self.datadir, timer=self.timer)
            self.assertIn("The head turns to whoever a look sees, to their face, as judged "
                          "from their outline (ROBOT_WATCH_AIM=middle: to the middle of them), "
                          "and back to its home (pan 0, tilt 25 up) once nobody has been seen "
                          "for 1 minute (ROBOT_WATCH_FOLLOW=no in ~/robot/.env: the looks leave "
                          "it alone; ROBOT_HEAD_HOME=PAN,TILT: another home).", told)
            # Another home, and a setting that names none.
            self.head.home_at = {"pan": -20.0, "tilt": -5.0}
            self.head.trouble = "ROBOT_HEAD_HOME=up is not two angles"
            told = watch.status(self.datadir, timer=self.timer)
            self.assertTrue(any("back to its home (pan 20 left, tilt 5 down) once" in line
                                for line in told), told)
            self.assertIn("note: ROBOT_HEAD_HOME=up is not two angles: the home is as said "
                          "above until that is put right in ~/robot/.env.", told)
            with mock.patch.dict(os.environ, {watch.FOLLOW_ENV: "no"}):
                told = watch.status(self.datadir, timer=self.timer)
            self.assertIn("The looks leave the head alone (ROBOT_WATCH_FOLLOW says so).", told)
            self.assertFalse(any("After a start" in line for line in told), told)
            self.head.there = False
            told = watch.status(self.datadir, timer=self.timer)
        self.assertFalse(any("head" in line for line in told), told)


class TheHeadAfterAStart(WatchCase):
    """After a start of the Pi no look has set the head yet: with the power
    off its servos were limp, and where they stand is only remembered. The
    first look that sees nobody takes it to its home at once, and the first
    time it is taken home it is sent there whatever is remembered. The
    owner's word, 2026-12-29: the base position "always ..., even after
    reboot/restart". The conversation is the Pi's own, JustChat."""

    RIGHT, MIDDLE, NOBODY = TheHeadFollows.RIGHT, TheHeadFollows.MIDDLE, TheHeadFollows.NOBODY
    PLACED = "; the head to its home after the start: pan +0, tilt +25"
    HOME = ("home", watch.FOLLOW_SPEED, watch.FOLLOW_WAIT)

    def setUp(self):
        super().setUp()
        self.head = FakeHead()
        for patch in (mock.patch.object(watch, "head", self.head),
                      mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe",
                                                   watch.AIM_ENV: "middle",
                                                   watch.CHAT_ENV: "JustChat"})):
            patch.start()
            self.addCleanup(patch.stop)

    def moves(self):
        return [call for call in self.head.asked if call[0] != "pointing"]

    def test_the_first_look_that_sees_nobody_takes_the_head_home_at_once(self):
        # As on 2026-12-29: a spoken "bye" had left it 20 degrees up, the home
        # of that morning, and the Pi was started again with nobody in view.
        self.on()
        self.head.at = {"pan": 0.0, "tilt": 20.0}
        self.assertEqual(self.look(self.NOBODY),
                         (True, "nobody: nothing said, no conversation was running "
                                "(YOLOE 0.02)" + self.PLACED))
        self.assertEqual((self.moves(), self.head.at), ([self.HOME], {"pan": 0.0, "tilt": 25.0}))
        # Once: the looks after it find a head that has been set.
        self.assertEqual(self.look(self.NOBODY, second=20), (True, "nobody, as before (YOLOE 0.02)"))
        self.assertEqual(len(self.moves()), 1)

    def test_it_is_sent_there_even_where_it_is_remembered_to_stand_there(self):
        # A limp servo is not where a file says it is: only a pulse puts it there.
        asked = []
        self.head.at = dict(self.head.home_at)
        said = watch.follow(self.NOBODY, watch.NOBODY, 0.0,
                            turn=lambda needed: asked.append("turn") or True)
        self.assertEqual((said, self.moves(), asked), (self.PLACED, [self.HOME], ["turn"]))
        # From then on a head at home is left alone, as ever, and nobody is
        # asked for a microphone.
        for gone_for in (20.0, 300.0):
            self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, gone_for,
                                          turn=lambda needed: asked.append("turn") or True), "")
        self.assertEqual((len(self.moves()), asked), (1, ["turn"]))

    def test_somebody_who_is_there_at_the_start_is_turned_to_as_ever(self):
        self.on()
        self.assertEqual(self.look(self.RIGHT),
                         (True, "person: started the chat 'JustChat' (YOLOE 0.87); the head "
                                "turned to pan +17, tilt +0"))
        # That has set the head. They step out of view: it waits its minute.
        self.assertTrue(watch._placed(self.work))
        self.head.asked.clear()
        for second in (20, 40):
            self.look(self.NOBODY, second=second)
        self.assertEqual(self.head.asked, [])

    def test_a_turn_to_somebody_is_not_called_a_homing(self):
        # follow() asked by itself, with no look before it to note the person.
        self.assertEqual(watch.follow(self.RIGHT, watch.PERSON, 0.0),
                         "; the head turned to pan +17, tilt +0")
        self.assertTrue(watch._placed(self.work))

    def test_somebody_in_the_middle_keeps_their_minute_and_then_it_is_sent_home(self):
        # Nothing was turned for them, so the head is still as the power-off
        # left it. A look that misses them must not take it away at once.
        self.on()
        self.head.at = dict(self.head.home_at)
        self.look(self.MIDDLE)
        for minute, second in ((0, 20), (0, 40), (1, 0)):
            self.look(self.NOBODY, minute=minute, second=second)
        self.assertEqual(self.head.asked, [])
        # After the minute it goes home as ever, and is sent there although
        # it is remembered to stand there already.
        worked, line = self.look(self.NOBODY, minute=1, second=20)
        self.assertIn("(YOLOE 0.02); the head back to pan +0, tilt +25", line)
        self.assertEqual(self.moves(), [self.HOME])
        self.look(self.NOBODY, minute=1, second=40)
        self.assertEqual(len(self.moves()), 1)

    def test_a_start_that_could_not_be_dealt_with_is_dealt_with_at_the_next_look(self):
        from robot import head

        self.head.at = {"pan": 0.0, "tilt": 20.0}
        # Somebody is speaking: the microphone is not given up for the move.
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 0.0, turn=lambda needed: False),
                         "; the head stays: the microphone is in use")
        # Another program has the head.
        busy = head.HeadBusy("another program has the head and is still using it")
        with mock.patch.object(self.head, "look_home", mock.Mock(side_effect=busy)):
            self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 20.0),
                             "; the head was not turned: another program has the head and is "
                             "still using it")
        self.assertEqual(self.moves(), [])
        self.assertFalse(watch._placed(self.work))
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 40.0), self.PLACED)
        self.assertEqual(self.moves(), [self.HOME])

    def test_a_head_of_which_nothing_is_known_is_sent_nothing(self):
        asked = []

        def turn(needed):
            asked.append("turn")
            return True

        self.head.at = {"pan": None, "tilt": None}
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 0.0, turn=turn), "")
        # Nor is a robot that listens asked for its microphone for nothing.
        self.assertEqual((self.moves(), asked), ([], []))
        # One servo's place is known: there is something to send.
        self.head.at = {"pan": None, "tilt": 25.0}
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 20.0, turn=turn), self.PLACED)
        self.assertEqual((self.moves(), asked), ([self.HOME], ["turn"]))

    def test_a_head_the_looks_leave_alone_is_left_alone_after_a_start_too(self):
        self.head.at = {"pan": 0.0, "tilt": 20.0}
        for name, value in ((watch.FOLLOW_ENV, "no"), (watch.DETECTOR_ENV, "api")):
            with mock.patch.dict(os.environ, {name: value}):
                self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 0.0), "", name)
        self.head.there = False
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 0.0), "")
        self.assertEqual(self.head.asked, [])
        # At rest before a power-off: the word was spoken right after a start.
        self.head.there, self.head.resting = True, True
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 0.0), TheHeadFollows.AT_REST)
        self.assertEqual(self.head.asked, [])
        # None of that has dealt with the start: it is still owed.
        self.head.resting = False
        self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 0.0), self.PLACED)

    def test_the_note_is_of_one_start_of_the_pi(self):
        with mock.patch.object(watch, "boot_id", lambda: "one-start"):
            self.assertFalse(watch._placed(self.work))
            watch._note_placed(self.work)
            self.assertTrue(watch._placed(self.work))
            self.assertEqual((self.work / watch.PLACED_NOTE).read_text(encoding="ascii"),
                             "one-start")
        # The same folder after the next start (one on a disk outlasts it; the
        # Pi's is memory): the note is another start's, and says nothing.
        with mock.patch.object(watch, "boot_id", lambda: "the-next-start"):
            self.assertFalse(watch._placed(self.work))
            self.head.at = dict(self.head.home_at)
            self.assertEqual(watch.follow(self.NOBODY, watch.NOBODY, 0.0), self.PLACED)
            self.assertTrue(watch._placed(self.work))

    def test_a_note_that_cannot_be_written_stops_no_look(self):
        blocked = self.folder / "a-file"
        blocked.write_text("not a folder", encoding="ascii")
        watch._note_placed(blocked)  # no folder can be made of a file: nothing is raised
        self.assertFalse(watch._placed(blocked))


class TheFaceIsAimedAt(WatchCase):
    """Where in a person's box their face is taken to be. No model finds it:
    it is judged from the box, a quarter of its width under its top."""

    FOCAL = 320 / math.tan(math.radians(watch.VIEW_ACROSS / 2))  # of a 640 x 360 photo

    def up(self, pixels_above_the_middle):
        return math.degrees(math.atan(pixels_above_the_middle / self.FOCAL))

    def at(self, box, point=None):
        return watch.person_at(f"PERSON (YOLOE 0.87) at {box} of 640x360", point)

    def test_the_face_unless_the_setting_says_the_middle(self):
        self.assertEqual(watch.aim_point(), watch.FACE)
        for word, point in (("middle", watch.MIDDLE), (" MIDDLE\n", watch.MIDDLE),
                            ("face", watch.FACE), ("chest", watch.FACE)):
            with mock.patch.dict(os.environ, {watch.AIM_ENV: word}):
                self.assertEqual(watch.aim_point(), point, word)

    def test_somebody_sitting_close_seen_from_the_chest_up(self):
        # 240 pixels wide at the shoulders: the face 60 under the top, at 320,90.
        right, up = self.at("200,30 to 440,360")
        self.assertAlmostEqual(right, 0.0, places=6)
        self.assertAlmostEqual(up, self.up(180 - 90), places=6)
        self.assertAlmostEqual(up, 7.74, places=2)
        # The middle of the same box is 15 pixels under the photo's.
        self.assertAlmostEqual(self.at("200,30 to 440,360", watch.MIDDLE)[1], self.up(-15),
                               places=6)

    def test_somebody_standing_across_the_room(self):
        # 60 wide and 240 high: the face 15 under the top, not a fifth of the way down.
        right, up = self.at("290,60 to 350,300")
        self.assertAlmostEqual(up, self.up(180 - 75), places=6)

    def test_arms_held_out_do_not_send_it_to_the_chest(self):
        # 440 wide and 200 high: a quarter of the width would be 110 down, past
        # the middle of them. A fifth of the height, 40, is as low as it goes.
        right, up = self.at("100,100 to 540,300")
        self.assertAlmostEqual(up, self.up(180 - 140), places=6)

    def test_somebody_cut_off_at_the_top_of_the_photo_has_it_look_up_to_the_edge(self):
        for box in ("200,0 to 440,360", "200,2 to 440,360"):
            self.assertAlmostEqual(self.at(box)[1], self.up(180), places=6)
        self.assertAlmostEqual(self.at("200,3 to 440,360")[1], self.up(180 - 63), places=6)

    def test_from_side_to_side_it_is_the_middle_of_the_box_either_way(self):
        box = "420,80 to 620,280"
        self.assertEqual(self.at(box)[0], self.at(box, watch.MIDDLE)[0])
        self.assertAlmostEqual(self.at(box)[0], 16.81, places=2)

    def test_a_look_turns_the_head_to_the_face(self):
        head = FakeHead()
        self.on()
        with mock.patch.object(watch, "head", head), \
                mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"}):
            worked, line = self.look("PERSON (YOLOE 0.87) at 420,80 to 620,280 of 640x360")
            # A face in the middle of the photo is left there, wherever the body's middle is.
            self.look("PERSON (YOLOE 0.87) at 200,120 to 440,360 of 640x360", second=20)
        # The box is 200 wide and 200 high: the face 40 under its top, 60 above the middle.
        self.assertEqual(line, "person: said 'Let us have a chat' (YOLOE 0.87); the head "
                               "turned to pan +17, tilt +5")
        self.assertEqual(head.asked, [("towards", 16.8, 5.2, watch.FOLLOW_SPEED,
                                       watch.FOLLOW_WAIT)])


class TheQuickLooks(WatchCase):
    """While somebody is in view a tick is three looks, not one, so that the
    head follows in shorter steps. The clock and the looks are stand-ins."""

    TICK_AT = 1_800_000_000.0  # a whole twenty seconds: a tick of the timer

    def setUp(self):
        super().setUp()
        self.head = FakeHead()
        for patch in (mock.patch.object(watch, "head", self.head),
                      mock.patch.dict(os.environ, {watch.DETECTOR_ENV: "yoloe"})):
            patch.start()
            self.addCleanup(patch.stop)
        self.now = self.TICK_AT + 0.3  # the tick's program has started
        self.slept = []
        self.begun = []  # (seconds after the tick, the words look() was given)
        self.takes = 4.0  # seconds a look takes
        self.sees = ["person"] * 9  # what each look sees, in turn
        self.fails = []  # the numbers of the looks that fail

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(round(seconds, 2))
        self.now += seconds

    def one(self, datadir, **words):
        number = len(self.begun)
        self.begun.append((round(self.now - self.TICK_AT, 2), words))
        seen = self.sees[number]
        if seen == "person":
            watch._note_person(self.work, datetime.fromtimestamp(self.now))
        self.now += self.takes
        return number not in self.fails, f"{seen}, as before"

    def looks(self):
        self.work.mkdir(parents=True, exist_ok=True)
        return list(watch.tick_looks(self.datadir, one=self.one, clock=self.clock,
                                     sleep=self.sleep))

    def test_with_somebody_in_view_a_tick_is_three_looks_spread_over_its_twenty_seconds(self):
        made = self.looks()
        self.assertEqual(made, [(True, "person, as before")] * 3)
        # The tick's own look, then one a third and one two thirds of the way.
        self.assertEqual(self.begun, [(0.3, {"tick": True}), (6.67, {}), (13.33, {})])
        self.assertEqual(self.slept, [2.37, 2.67])
        # The last has ended before the next tick, which finds nothing running.
        self.assertLess(self.now, self.TICK_AT + 20)

    def test_with_nobody_in_view_a_tick_is_one_look_as_it_always_was(self):
        self.sees = ["nobody"] * 9
        self.assertEqual(self.looks(), [(True, "nobody, as before")])
        self.assertEqual((self.begun, self.slept), ([(0.3, {"tick": True})], []))

    def test_they_go_on_for_twenty_seconds_after_somebody_was_last_seen(self):
        # Seen 15 seconds before this tick and by none of its looks: its second
        # look would begin 21.7 seconds after that, and is not made.
        self.work.mkdir(parents=True, exist_ok=True)
        watch._note_person(self.work, datetime.fromtimestamp(self.TICK_AT - 15))
        self.sees = ["nobody"] * 9
        self.assertEqual(len(self.looks()), 1)
        self.assertEqual([at for at, _ in self.begun], [0.3])
        # Seen 3 seconds before the tick: all three are within the twenty seconds.
        self.begun.clear()
        self.now = self.TICK_AT + 0.3
        watch._note_person(self.work, datetime.fromtimestamp(self.TICK_AT - 3))
        self.assertEqual(len(self.looks()), 3)
        self.assertEqual([at for at, _ in self.begun], [0.3, 6.67, 13.33])
        # Seen 10 seconds before it: the second look, 16.7 s after, and not the third.
        self.begun.clear()
        self.now = self.TICK_AT + 0.3
        watch._note_person(self.work, datetime.fromtimestamp(self.TICK_AT - 10))
        self.assertEqual(len(self.looks()), 2)

    def test_what_lately_means(self):
        self.work.mkdir(parents=True, exist_ok=True)
        seen = datetime(2026, 12, 25, 12, 0, 0)
        self.assertFalse(watch._seen_lately(self.work, seen))  # nobody was ever seen
        watch._note_person(self.work, seen)
        for second, lately in ((0, True), (20, True), (21, False)):
            self.assertEqual(watch._seen_lately(self.work, seen.replace(second=second)), lately)
        # A note from a time yet to come (the Pi's clock was set meanwhile) says nothing.
        self.assertFalse(watch._seen_lately(self.work, datetime(2026, 12, 25, 11, 59, 0)))
        (self.work / watch.SEEN_NOTE).write_text("soon", encoding="ascii")
        self.assertFalse(watch._seen_lately(self.work, seen))

    def test_a_look_writes_down_that_it_saw_somebody_and_a_miss_leaves_that_as_it_is(self):
        self.on()
        self.look("PERSON (YOLOE 0.87) at 300,100 to 350,270 of 640x360", second=20)
        note = self.work / watch.SEEN_NOTE
        self.assertEqual(note.read_text(encoding="ascii"), "2026-12-08 12:00:20")
        self.look("NOBODY (YOLOE 0.02)", second=40)
        self.assertEqual(note.read_text(encoding="ascii"), "2026-12-08 12:00:20")

    def test_a_look_that_could_not_end_before_the_next_tick_is_not_begun(self):
        self.takes = 8.0
        self.assertEqual(len(self.looks()), 2)
        # The second begins at once, late as it is; a third would run into the tick.
        self.assertEqual([at for at, _ in self.begun], [0.3, 8.3])
        self.assertEqual(self.slept, [])

    def test_a_tick_that_began_late_makes_no_more_looks_than_fit(self):
        self.now = self.TICK_AT + 9.0
        self.assertEqual(len(self.looks()), 2)
        # The second at once, its moment having passed; a third would not fit.
        self.assertEqual([at for at, _ in self.begun], [9.0, 13.0])

    def test_a_look_that_failed_ends_them(self):
        self.fails = [1]
        self.assertEqual([worked for worked, _ in self.looks()], [True, False])
        self.begun.clear()
        self.now, self.fails = self.TICK_AT + 0.3, [0]
        self.assertEqual([worked for worked, _ in self.looks()], [False])

    def test_the_setting_says_how_many(self):
        for word, count in (("", 3), ("3", 3), ("2", 2), ("1", 1), ("0", 3), ("4", 3),
                            ("many", 3)):
            with mock.patch.dict(os.environ, {watch.QUICK_ENV: word}):
                self.assertEqual(watch.quick_looks(), count, word)
        with mock.patch.dict(os.environ, {watch.QUICK_ENV: "2"}):
            self.assertEqual(len(self.looks()), 2)
        self.assertEqual([at for at, _ in self.begun], [0.3, 10.0])
        self.begun.clear()
        self.now = self.TICK_AT + 0.3
        with mock.patch.dict(os.environ, {watch.QUICK_ENV: "1"}):
            self.assertEqual(len(self.looks()), 1)

    def test_only_where_the_head_follows_and_the_looks_cost_nothing(self):
        for name, value in ((watch.DETECTOR_ENV, "api"), (watch.FOLLOW_ENV, "no")):
            self.begun.clear()
            self.now = self.TICK_AT + 0.3
            with mock.patch.dict(os.environ, {name: value}):
                self.assertEqual(len(self.looks()), 1, name)
        self.begun.clear()
        self.now = self.TICK_AT + 0.3
        self.head.there = False
        self.assertEqual(len(self.looks()), 1)

    def test_a_tick_that_is_no_look_is_followed_by_none(self):
        made = list(watch.tick_looks(self.datadir, one=lambda datadir, **words: (True, ""),
                                     clock=self.clock, sleep=self.sleep))
        self.assertEqual(made, [(True, "")])

    def test_each_look_of_a_tick_is_printed_as_it_is_made_and_the_last_is_the_last_look(self):
        self.on()
        printed = io.StringIO()

        def looks(datadir):
            yield True, "person, as before (YOLOE 0.87)"
            yield False, "no photo: the camera did not answer in time"
            yield True, "person, as before (YOLOE 0.90); the head turned to pan +8, tilt +2"

        with mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                mock.patch.object(main, "ENV_FILE", self.folder / "none.env"), \
                mock.patch.object(watch, "tick_looks", looks), \
                mock.patch("sys.stdout", printed):
            code = watch.main(["tick"])
        lines = printed.getvalue().splitlines()
        self.assertEqual(code, 1)  # one of them failed
        self.assertEqual([line[20:] for line in lines],
                         ["person, as before (YOLOE 0.87)",
                          "no photo: the camera did not answer in time",
                          "person, as before (YOLOE 0.90); the head turned to pan +8, tilt +2"])
        self.assertEqual((self.work / "last.txt").read_text(encoding="utf-8"), lines[-1] + "\n")

    def test_a_look_asked_for_by_hand_is_one_look(self):
        self.on()
        printed = io.StringIO()
        with mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                mock.patch.object(main, "ENV_FILE", self.folder / "none.env"), \
                mock.patch.object(watch, "look", return_value=(True, "person, as before")) \
                as looked, mock.patch.object(watch, "tick_looks") as ticked, \
                mock.patch("sys.stdout", printed):
            self.assertEqual(watch.main(["look"]), 0)
        self.assertEqual((looked.call_count, ticked.call_count), (1, 0))

    def test_the_status_says_how_often_it_looks_while_somebody_is_there(self):
        from robot import yoloe

        self.on()
        quick = ("While somebody is in view it looks about every 7 seconds: 3 looks in each "
                 "twenty (ROBOT_WATCH_QUICK=1 in ~/robot/.env: every twenty, as when nobody "
                 "is there).")
        with mock.patch.object(yoloe, "problem", lambda model=None: ""):
            self.assertIn(quick, watch.status(self.datadir, timer=self.timer))
            with mock.patch.dict(os.environ, {watch.QUICK_ENV: "2"}):
                told = watch.status(self.datadir, timer=self.timer)
            self.assertTrue(any("about every 10 seconds: 2 looks in each twenty" in line
                                for line in told), told)
            with mock.patch.dict(os.environ, {watch.QUICK_ENV: "1"}):
                told = watch.status(self.datadir, timer=self.timer)
            self.assertFalse(any("While somebody" in line for line in told), told)


class TheTicks(WatchCase):
    """The timer ticks every twenty seconds: YOLOE looks at each tick, the API
    at the first of each minute only (each of its looks is a paid call)."""

    def setUp(self):
        super().setUp()
        self.on()

    def choose(self, value):
        patch = mock.patch.dict(os.environ, {watch.DETECTOR_ENV: value})
        patch.start()
        self.addCleanup(patch.stop)

    def test_with_yoloe_every_tick_is_a_look(self):
        self.choose("yoloe")
        for second in (0, 20, 40):
            worked, line = self.look("NOBODY (YOLOE 0.01)", second=second, tick=True)
            self.assertTrue(line, second)
        self.assertEqual(len(self.photos), 3)

    def test_with_the_api_only_the_first_tick_of_a_minute_is_a_look(self):
        for second in (20, 40):
            self.assertEqual(self.look("NOBODY", second=second, tick=True), (True, ""))
        self.assertEqual(self.photos, [])
        worked, line = self.look("NOBODY", second=1, tick=True)  # the tick came a second late
        self.assertTrue(line)
        self.assertEqual(len(self.photos), 1)

    def test_a_look_asked_for_by_hand_is_made_at_any_second(self):
        worked, line = self.look("NOBODY", second=30)
        self.assertTrue(line)
        self.assertEqual(len(self.photos), 1)

    def test_a_detector_that_is_no_detector_fails_once_a_minute_not_at_every_tick(self):
        self.choose("both")
        self.assertEqual(self.look(second=20, tick=True), (True, ""))
        worked, line = watch.look(self.datadir, now=datetime(2026, 12, 8, 12, 0, 0), tick=True)
        self.assertEqual((worked, line),
                         (False, "ROBOT_WATCH_DETECTOR is 'both', which is neither api nor yoloe"))
        self.assertEqual(self.photos, [])

    def test_the_status_says_how_often_it_looks_and_when_a_chat_ends(self):
        told = watch.status(self.datadir, timer=self.timer)
        self.assertTrue(told[0].startswith("The watch is ON: a look through the camera every "
                                           "minute,"), told[0])
        self.assertTrue(any(line.endswith("ends once nobody has been seen or heard for 3 minutes.")
                            for line in told), told)
        self.choose("yoloe")
        from robot import yoloe

        with mock.patch.object(yoloe, "problem", lambda model=None: ""):
            told = watch.status(self.datadir, timer=self.timer)
        self.assertTrue(told[0].startswith("The watch is ON: a look through the camera every "
                                           "twenty seconds,"), told[0])
        self.assertTrue(any(line.endswith("ends once nobody has been seen or heard for 1 minute.")
                            for line in told), told)

    def test_a_tick_that_is_no_look_leaves_no_line_and_no_last_look(self):
        printed = io.StringIO()
        with mock.patch.dict(os.environ, {"ROBOT_DATA_DIR": str(self.datadir.root)}), \
                mock.patch.object(main, "ENV_FILE", self.folder / "none.env"), \
                mock.patch.object(watch, "look", return_value=(True, "")) as looked, \
                mock.patch("sys.stdout", printed):
            self.assertEqual(watch.main(["tick"]), 0)
        self.assertEqual(looked.call_args[1], {"tick": True})
        self.assertEqual(printed.getvalue(), "")
        self.assertFalse((self.work / "last.txt").exists())


class TheYoloeOfALook(WatchCase):
    """ask_yoloe, with a stand-in for the program, and once for real."""

    def ask(self, code=0, out=b"", err=b""):
        def program(command, **how):
            self.command, self.how = command, how
            return subprocess.CompletedProcess(command, code, out, err)

        with mock.patch.object(watch.subprocess, "run", side_effect=program):
            return watch.ask_yoloe(self.work / "photo.jpg", self.work)

    def test_robot_yoloe_looks_at_the_photo_in_a_process_of_its_own(self):
        import sys

        answer = self.ask(out=b"person 0.91 at 1,2 to 3,4\nPERSON (YOLOE 0.91)\n")
        self.assertEqual(answer, "PERSON (YOLOE 0.91)")
        self.assertEqual(self.command, [sys.executable, "-m", "robot.yoloe",
                                        str(self.work / "photo.jpg")])
        self.assertEqual(self.how["cwd"], str(REPO))
        self.assertEqual(self.how["timeout"], watch.YOLOE_TIMEOUT)
        self.assertEqual(watch.verdict(answer), watch.PERSON)
        self.assertEqual(watch.verdict("NOBODY (YOLOE 0.03)"), watch.NOBODY)

    def test_what_went_wrong_is_the_looks_line(self):
        with self.assertRaisesRegex(watch.LookFailed,
                                    r"^YOLOE failed: no model at /m \(make it\)$"):
            self.ask(code=1, err=b"no model at /m (make it)\n")
        with self.assertRaisesRegex(watch.LookFailed, "^YOLOE failed: exit code 0$"):
            self.ask(code=0, out=b"")  # nothing said is no answer either

    def test_one_that_hangs_is_stopped(self):
        with mock.patch.object(watch.subprocess, "run",
                               side_effect=subprocess.TimeoutExpired("x", 60)):
            with self.assertRaisesRegex(watch.LookFailed, "did not answer within 60 s"):
                watch.ask_yoloe(self.work / "photo.jpg", self.work)

    def test_for_real_with_no_model_it_says_so(self):
        # The real program, in a process of its own; there is no model here.
        self.work.mkdir()
        with mock.patch.dict(os.environ, {"ROBOT_WATCH_YOLOE_MODEL":
                                          str(self.folder / "none.onnx")}):
            with self.assertRaisesRegex(watch.LookFailed,
                                        r"^YOLOE failed: (no model at .*none\.onnx|not installed)"):
                watch.ask_yoloe(self.work / "photo.jpg", self.work)


class ThePhoto(WatchCase):
    def test_the_size_can_be_given(self):
        self.assertEqual(watch.photo_size(), watch.DEFAULT_SIZE)
        with mock.patch.dict(os.environ, {watch.SIZE_ENV: "640x480"}):
            self.assertEqual(watch.photo_size(), (640, 480))
        with mock.patch.dict(os.environ, {watch.SIZE_ENV: "big"}):
            self.assertEqual(watch.photo_size(), watch.DEFAULT_SIZE)

    def test_a_camera_that_delivers_nothing_is_a_failed_look(self):
        self.work.mkdir()
        photo = self.work / "photo.jpg"
        photo.write_bytes(b"the last look's")
        done = subprocess.CompletedProcess([], 1, b"", b"Cannot open device /dev/video0\n")
        with mock.patch.object(watch.subprocess, "run", return_value=done) as run:
            with self.assertRaisesRegex(watch.LookFailed, "no photo.*Cannot open device"):
                watch.take_photo(photo)
        self.assertIn("--set-fmt-video=width=640,height=360,pixelformat=MJPG",
                      run.call_args[0][0])
        self.assertFalse(photo.exists())

    def test_no_camera_program_is_one_too(self):
        with mock.patch.object(watch.subprocess, "run", side_effect=FileNotFoundError()):
            with self.assertRaisesRegex(watch.LookFailed, "v4l2-ctl is not installed"):
                watch.take_photo(self.work / "photo.jpg")


class TheTimerDeployWrites(ScriptCase):
    """deploy.sh's install_watch_timer."""

    def install(self):
        units = self.folder / "units"
        units.mkdir(exist_ok=True)
        (self.folder / "systemctl").write_text("", encoding="ascii")
        source = (REPO / "scripts" / "deploy.sh").read_text(encoding="utf-8")
        script = source.rstrip()[:-len('main "$@"')] + "\ninstall_watch_timer\n"
        done = subprocess.run(["bash", "-s"], input=script, cwd=str(REPO), text=True,
                              env=self.env(ROBOT_SYSTEMD_DIR=str(units)), capture_output=True,
                              timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return ((units / "robot-watch.service").read_text(encoding="ascii"),
                (units / "robot-watch.timer").read_text(encoding="ascii"),
                self.lines("systemctl"), done.stdout)

    def test_the_timer_ticks_every_twenty_seconds_as_the_owner(self):
        import getpass

        service, timer, calls, told = self.install()
        # A tick is a look when one is due: every tick with YOLOE, the
        # first of each minute with the API (watch.due).
        self.assertIn(f"ExecStart={REPO}/.venv/bin/python -m robot.watch tick\n", service)
        self.assertIn(f"WorkingDirectory={REPO}\n", service)
        self.assertIn(f"User={getpass.getuser()}\n", service)
        self.assertIn("Type=oneshot\n", service)
        # The interface of a conversation that a look starts must outlast it.
        self.assertIn("KillMode=process\n", service)
        # Every twenty seconds since 2026-12-11, the owner's word (every ten
        # the day before).
        self.assertIn("OnCalendar=*:*:00,20,40\n", timer)
        self.assertIn("Description=Robot: a look through the camera every twenty seconds\n", timer)
        self.assertIn("WantedBy=timers.target\n", timer)
        self.assertIn("Setting up robot-watch.timer...", told)
        self.assertEqual(calls, ["daemon-reload"])

    def test_a_deploy_neither_starts_nor_stops_the_watch(self):
        self.install()
        _service, _timer, calls, told = self.install()
        self.assertEqual((calls, told), ([], ""))


class AutostartBesideTheWatch(ScriptCase):
    def test_the_interface_starts_with_the_watch_on_as_with_it_off(self):
        self.run_it("on")
        (self.data / "watch_on").touch()
        code, told = self.run_it("boot")
        self.assertEqual(code, 0, told)
        self.assertEqual(self.lines("calls")[-1], "--start")
        self.assertNotIn("watch", self.run_it("status")[1])


if __name__ == "__main__":
    unittest.main()
