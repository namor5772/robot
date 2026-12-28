"""Powering the Pi off after a spoken goodbye. No machine is switched off: the
command is a stand-in in every test (see tests/__init__.py), and here it is
watched as well."""

import os
import subprocess
import unittest
from unittest import mock

from robot import agent as agent_module
from robot import power, speaking
from tests.fakes import piped_console, reply, text_block
from tests.test_agent import LoopCase
from tests.test_handsfree import HeardConsole


class NoTestSwitchesAMachineOff(unittest.TestCase):
    def test_the_command_is_a_stand_in_for_every_test(self):
        self.assertEqual(os.environ.get(power.COMMAND_ENV), "true")
        self.assertEqual(power.command(), "true")

    def test_without_that_it_is_the_real_one(self):
        with mock.patch.dict("os.environ", {power.COMMAND_ENV: " "}):
            self.assertEqual(power.command(), "sudo -n poweroff")


class PoweringOff(unittest.TestCase):
    def power_off(self, done=None, error=None, system="posix"):
        self.console, self.out = piped_console()
        done = done or subprocess.CompletedProcess([], 0, stdout="", stderr="")
        with mock.patch.object(power.os, "name", system), \
                mock.patch.object(power.os, "sync", create=True) as sync, \
                mock.patch.object(power.subprocess, "run", return_value=done,
                                  side_effect=error) as run:
            result = power.power_off(self.console)
        self.sync, self.run = sync, run
        return result

    def test_it_writes_what_is_unwritten_and_runs_the_command(self):
        self.assertTrue(self.power_off())
        self.sync.assert_called_once_with()
        self.assertEqual(self.run.call_args.args[0], ["/bin/bash", "-c", "true"])
        self.assertIs(self.run.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertIn("Powering the Pi off now", self.out.getvalue())

    def test_a_command_that_fails_is_a_warning_with_its_reason(self):
        refused = subprocess.CompletedProcess([], 1, stdout="",
                                              stderr="sudo: a password is required\n")
        self.assertFalse(self.power_off(done=refused))
        self.assertIn("warning: The Pi could not be powered off: sudo: a password is required",
                      self.out.getvalue())

    def test_a_command_that_cannot_run_is_a_warning_too(self):
        self.assertFalse(self.power_off(error=OSError("no bash")))
        self.assertIn("could not be powered off: no bash", self.out.getvalue())

    def test_off_the_pi_nothing_is_run(self):
        self.assertFalse(self.power_off(system="nt"))
        self.run.assert_not_called()
        self.assertIn("nothing is powered off", self.out.getvalue())

    def test_the_line_names_what_the_person_said(self):
        self.console, self.out = piped_console()
        done = subprocess.CompletedProcess([], 0, stdout="", stderr="")
        with mock.patch.object(power.os, "name", "posix"), \
                mock.patch.object(power.os, "sync", create=True), \
                mock.patch.object(power.subprocess, "run", return_value=done):
            self.assertTrue(power.power_off(self.console, "shut down"))
        self.assertIn("Powering the Pi off now: you said shut down.", self.out.getvalue())


class AfterASpokenGoodbye(LoopCase):
    def end_with(self, replies, spoken, script=None):
        console = HeardConsole(replies)
        console.spoken = spoken
        # The second reply is the goodbye the model is asked for when the end
        # word was spoken.
        made = self.make(script or [reply(text_block("Hi.")), reply(text_block("So long!"))],
                         console=console, conversational=True)
        order = []
        wind_down = made._end_run

        def end_run():
            wind_down()
            order.append("run wound down")

        with mock.patch.object(speaking, "available", return_value=True), \
                mock.patch.object(speaking, "say",
                                  side_effect=lambda text: order.append("goodbye")), \
                mock.patch.object(agent_module.power, "power_off",
                                  side_effect=lambda console, word: order.append("power off")) \
                as off, \
                mock.patch.object(made, "_end_run", side_effect=end_run):
            self.status = made.run()
        self.order = order
        return off

    def test_after_a_spoken_bye_the_pi_is_powered_off_once_the_run_is_wound_down(self):
        for word in ("Bye.", "bye", "BYE!", " Bye "):
            with self.subTest(word=word):
                off = self.end_with([word], spoken=(word,))
                off.assert_called_once()
                self.assertEqual(off.call_args.args[1], "bye")
                self.assertEqual(self.status, "completed")
                # The goodbye, then the cost and the chat, then the power.
                self.assertEqual(self.order, ["goodbye", "run wound down", "power off"])

    def test_a_spoken_shut_down_powers_it_off_the_same_way(self):
        for word in ("Shut down.", "shut down", "SHUTDOWN!", "Shut-down"):
            with self.subTest(word=word):
                off = self.end_with([word], spoken=(word,))
                off.assert_called_once()
                self.assertEqual(off.call_args.args[1], "shut down")
                self.assertEqual(self.status, "completed")
                self.assertEqual(self.order, ["goodbye", "run wound down", "power off"])

    def test_so_does_a_spoken_power_off(self):
        # The third phrase, at the owner's word (2026-12-29). "Power off" is
        # how the speech service wrote it, however it was said.
        for word in ("Power off", "Power off.", "power off", "POWEROFF!", "Power-off"):
            with self.subTest(word=word):
                off = self.end_with([word], spoken=(word,))
                off.assert_called_once()
                self.assertEqual(off.call_args.args[1], "power off")
                self.assertEqual(self.status, "completed")
                self.assertEqual(self.order, ["goodbye", "run wound down", "power off"])

    def cut_off(self):
        """The robot's reply before the word, cut off at the output limit."""
        return reply(text_block("Hi, and"), stop_reason="max_tokens")

    def test_a_reply_cut_off_before_the_word_does_not_keep_the_pi_on(self):
        # The owner's word, 2026-12-28. Until then such a run ended as an
        # error and the Pi stayed on, after a goodbye that said it was going off.
        for word, said in (("Bye.", "bye"), ("Shut down.", "shut down"),
                           ("Power off", "power off")):
            with self.subTest(word=word):
                off = self.end_with([word], spoken=(word,),
                                    script=[self.cut_off(), reply(text_block("So long!"))])
                off.assert_called_once()
                self.assertEqual(off.call_args.args[1], said)
                self.assertEqual(self.order, ["goodbye", "run wound down", "power off"])
                # Still an error, for whoever reads the run's result.
                self.assertEqual(self.status, "error")

    def test_nor_does_a_goodbye_that_could_not_be_had_after_it(self):
        # The call for the goodbye fails too: the fixed one is said, and the Pi goes off.
        off = self.end_with(["Bye."], spoken=("Bye.",), script=[self.cut_off()])
        off.assert_called_once()
        self.assertEqual(self.order, ["goodbye", "run wound down", "power off"])
        self.assertEqual(self.status, "error")

    def test_a_cut_off_reply_does_not_power_it_off_where_the_word_would_not(self):
        for word, spoken in (("Stop.", ("Stop.",)), ("bye", ())):
            with self.subTest(word=word, spoken=bool(spoken)):
                off = self.end_with([word], spoken=spoken,
                                    script=[self.cut_off(), reply(text_block("So long!"))])
                off.assert_not_called()
                self.assertEqual(self.status, "error")

    def test_the_other_end_words_spoken_end_the_conversation_and_leave_the_pi_on(self):
        self.assertEqual(agent_module.POWER_OFF_WORDS, ("bye", "shut down", "power off"))
        for word in ("Stop.", "quit", "Exit!"):
            with self.subTest(word=word):
                off = self.end_with([word], spoken=(word,))
                off.assert_not_called()
                self.assertEqual(self.order, ["goodbye", "run wound down"])

    def test_a_typed_end_word_leaves_the_pi_on(self):
        for word in ("bye", "stop", "shut down", "power off", "Power off."):
            with self.subTest(word=word):
                self.end_with([word], spoken=()).assert_not_called()
                self.assertEqual(self.status, "completed")
                # It ends the conversation all the same: no second call.
                self.assertEqual(len(self.client.requests), 1)

    def test_shut_down_inside_a_sentence_leaves_it_on(self):
        off = self.end_with(["Shut down the music, please.", None],
                            spoken=("Shut down the music, please.",),
                            script=[reply(text_block("Hi.")), reply(text_block("Done."))])
        off.assert_not_called()

    def test_so_does_power_off_inside_a_sentence(self):
        # As the speech service wrote them: ordinary messages, answered as such.
        for said in ("Power off the lights.", "Power off, please."):
            with self.subTest(said=said):
                off = self.end_with([said, None], spoken=(said,),
                                    script=[reply(text_block("Hi.")),
                                            reply(text_block("Done."))])
                off.assert_not_called()
                self.assertEqual(len(self.client.requests), 2)
                self.assertEqual(self.order, ["run wound down"])  # no goodbye, no power-off

    def test_an_empty_reply_and_nobody_there_leave_it_on(self):
        for replies in ([""], [None]):
            self.end_with(replies, spoken=()).assert_not_called()

    def test_something_else_said_leaves_it_on(self):
        off = self.end_with(["Bye for now, see you tomorrow.", None],
                            spoken=("Bye for now, see you tomorrow.",),
                            script=[reply(text_block("Hi.")), reply(text_block("See you."))])
        off.assert_not_called()

    def test_it_is_powered_off_for_real_through_the_stand_in(self):
        # Nothing is patched here but the voice: the command of the tests runs.
        console = HeardConsole(["Bye."])
        console.spoken = ("Bye.",)
        made = self.make([reply(text_block("Hi."))], console=console, conversational=True)
        with mock.patch.object(speaking, "available", return_value=False):
            made.run()
        shown = console.out.getvalue()
        said = ("Powering the Pi off now: you said bye." if os.name == "posix"
                else "nothing is powered off")
        self.assertIn(said, shown)
        self.assertNotIn("could not be powered off", shown)
        self.assertLess(shown.index("Logged API cost"), shown.index(said))

    def test_after_shut_down_the_line_says_so(self):
        console = HeardConsole(["Shut down."])
        console.spoken = ("Shut down.",)
        made = self.make([reply(text_block("Hi."))], console=console, conversational=True)
        with mock.patch.object(speaking, "available", return_value=False):
            made.run()
        said = ("Powering the Pi off now: you said shut down." if os.name == "posix"
                else "nothing is powered off")
        self.assertIn(said, console.out.getvalue())

    def test_after_power_off_the_line_says_so(self):
        console = HeardConsole(["Power off"])
        console.spoken = ("Power off",)
        made = self.make([reply(text_block("Hi."))], console=console, conversational=True)
        with mock.patch.object(speaking, "available", return_value=False):
            made.run()
        said = ("Powering the Pi off now: you said power off." if os.name == "posix"
                else "nothing is powered off")
        self.assertIn(said, console.out.getvalue())
        self.assertTrue(made.power_off)
        self.assertEqual(made.power_off_word, "power off")


class TheRecordOfAPowerOff(LoopCase):
    """Before a power-off the chat's record says that the program is about to
    power the Pi off: the model that keeps the robot's memory reads that
    record, and the program's last line comes after the remembering. The
    record is closed last, so that it holds what the power-off says too, the
    warning of one that failed above all."""

    NOTE = "  The program is about to power the Pi off: you said bye."
    SCRIPT = [reply(text_block("Hi.")), reply(text_block("So long!"))]
    KEPT = "<changes>\n</changes>\n<diary>\nWe said hello and goodbye.\n</diary>"

    def end_with(self, replies, spoken=("Bye.",), script=None, may_power_off=True,
                 patched=True, flags=None, **settings):
        console = HeardConsole(replies, **(flags or {}))
        console.spoken = spoken
        made = self.made = self.make(script or list(self.SCRIPT), console=console,
                                     conversational=True, **settings)
        made.may_power_off = may_power_off
        with mock.patch.object(speaking, "available", return_value=False):
            if patched:
                with mock.patch.object(agent_module.power, "power_off") as off:
                    self.status = made.run()
                self.off = off
            else:
                self.status = made.run()
        return console.out.getvalue()

    def record(self):
        return (self.datadir.chats_dir / f"{self.made.chat_stem}.txt").read_text(
            encoding="utf-8")

    def test_the_record_says_that_the_pi_is_about_to_be_powered_off(self):
        shown = self.end_with(["Bye."])
        self.off.assert_called_once()
        # A line of its own, indented as the program's notes are, and once.
        self.assertEqual(shown.splitlines().count(self.NOTE), 1)
        self.assertEqual(self.record().splitlines().count(self.NOTE), 1)
        # After the goodbye and the conversation's end, before the cost is logged.
        self.assertLess(shown.index("So long!"), shown.index(self.NOTE))
        self.assertLess(shown.index("Conversation ended."), shown.index(self.NOTE))
        self.assertLess(shown.index(self.NOTE), shown.index("Logged API cost"))

    def test_it_names_the_words_that_were_said(self):
        shown = self.end_with(["Shut down."], spoken=("Shut down.",))
        said = "  The program is about to power the Pi off: you said shut down."
        self.assertEqual(agent_module.POWER_OFF_NOTE.format(word="shut down"), said)
        self.assertIn(said + "\n", shown)
        self.assertIn(said + "\n", self.record())
        self.assertNotIn("you said bye", shown)
        # And the third phrase, as the speech service writes it.
        shown = self.end_with(["Power off"], spoken=("Power off",))
        said = "  The program is about to power the Pi off: you said power off."
        self.assertIn(said + "\n", shown)
        self.assertIn(said + "\n", self.record())

    def test_the_programs_last_line_is_in_the_record_as_well(self):
        # The record is closed last (until 2026-12-28 it was closed before
        # the power-off, and held nothing of it). Nothing is patched here but
        # the voice, so the command of the tests runs.
        shown = self.end_with(["Bye."], patched=False)
        last = ("Powering the Pi off now: you said bye." if os.name == "posix"
                else "nothing is powered off")
        record = self.record()
        self.assertIn(last, shown)
        self.assertEqual(record.count(last), 1)
        self.assertNotIn("could not be powered off", record)
        # The note before the remembering, then the cost, then the last line.
        self.assertLess(record.index(self.NOTE), record.index("Logged API cost"))
        self.assertLess(record.index("Logged API cost"), record.index(last))

    def spoken_bye(self, power_off):
        """A conversation ended by a spoken "Bye.", with `power_off` in place
        of the program's own. Returns what the screen showed."""
        console = HeardConsole(["Bye."])
        console.spoken = ("Bye.",)
        made = self.made = self.make(list(self.SCRIPT), console=console, conversational=True)
        with mock.patch.object(speaking, "available", return_value=False), \
                mock.patch.object(agent_module.power, "power_off", side_effect=power_off):
            self.status = made.run()
        return console.out.getvalue()

    WARNING = "warning: The Pi could not be powered off: sudo: a password is required\n"

    def test_the_warning_of_a_power_off_that_failed_is_in_the_record(self):
        def fails(console, word):  # what robot.power says when the command fails
            console.note(f"Powering the Pi off now: you said {word}.")
            console.warn("The Pi could not be powered off: sudo: a password is required")
            return False

        shown = self.spoken_bye(fails)
        record = self.record()
        self.assertIn(self.WARNING, shown)
        self.assertEqual(record.count(self.WARNING), 1)
        self.assertTrue(record.endswith(
            "Powering the Pi off now: you said bye.\n" + self.WARNING), record[-300:])
        self.assertLess(record.index("Logged API cost"), record.index(self.WARNING))

    @unittest.skipUnless(os.name == "posix", "the command is run through bash")
    def test_a_command_that_really_fails_leaves_its_reason_in_the_record(self):
        failing = "echo 'sudo: a password is required' >&2; exit 1"
        with mock.patch.dict("os.environ", {power.COMMAND_ENV: failing}):
            shown = self.end_with(["Bye."], patched=False)
        self.assertIn(self.WARNING, shown)
        self.assertTrue(self.record().endswith(
            "Powering the Pi off now: you said bye.\n" + self.WARNING), self.record()[-300:])

    def test_the_record_is_closed_when_the_run_is_over(self):
        for what, replies, spoken in (("a power-off", ["Bye."], ("Bye.",)),
                                      ("a typed end", ["stop"], ()),
                                      ("nobody there", [None], ())):
            with self.subTest(what=what):
                self.end_with(replies, spoken=spoken)
                before = self.record()
                self.assertIsNone(self.console._transcript)
                self.console.note("said after the run")
                self.assertEqual(self.record(), before)
                self.assertTrue(self.made._transcript._file.closed)

    def test_it_is_closed_even_when_the_power_off_breaks(self):
        def breaks(console, word):
            raise RuntimeError("no such thing")

        with self.assertRaises(RuntimeError):
            self.spoken_bye(breaks)
        self.assertTrue(self.made._transcript._file.closed)
        self.assertIn(self.NOTE, self.record())

    def test_the_remembering_is_sent_it(self):
        shown = self.end_with(
            ["How are you?", "Bye."], memory=True,
            script=[reply(text_block("Hi.")), reply(text_block("Fine.")),
                    reply(text_block("So long!")), reply(text_block(self.KEPT))])
        self.assertEqual(self.client.remaining, 0)
        self.off.assert_called_once()
        material = self.client.requests[-1]["messages"][0]["content"]
        transcript = material.split("<transcript>")[1]
        self.assertIn("robot> So long!\n", transcript)
        self.assertIn(self.NOTE + "\n", transcript)
        self.assertLess(shown.index(self.NOTE), shown.index("Remembering this conversation"))

    def test_it_is_there_with_activity_off(self):
        shown = self.end_with(["Bye."], flags={"activity": False})
        self.assertNotIn("Conversation ended.", shown)
        self.assertIn(self.NOTE + "\n", shown)
        self.assertIn(self.NOTE + "\n", self.record())

    def test_no_such_line_where_the_pi_stays_on(self):
        for what, replies, spoken, may in (
                ("a spoken stop", ["Stop."], ("Stop.",), True),
                ("a typed bye", ["bye"], (), True),
                ("an empty reply", [""], (), True),
                ("a spoken bye where no power-off is allowed", ["Bye."], ("Bye.",), False)):
            with self.subTest(what=what):
                shown = self.end_with(replies, spoken=spoken, may_power_off=may)
                self.off.assert_not_called()
                self.assertEqual(self.status, "completed")
                self.assertNotIn("about to power", shown)
                self.assertNotIn("about to power", self.record())

    def test_a_reply_cut_off_before_the_word_keeps_the_line_and_the_power_off(self):
        # Such a run is an error for whoever reads its result. The person
        # said the word all the same, and the goodbye said that the Pi goes off.
        shown = self.end_with(["Bye."], script=[
            reply(text_block("Hi, and"), stop_reason="max_tokens"),
            reply(text_block("So long!"))])
        self.assertEqual(self.status, "error")
        self.assertIn("reply was cut off", self.made.error)
        self.off.assert_called_once()
        self.assertEqual(self.off.call_args.args[1], "bye")
        self.assertEqual(shown.splitlines().count(self.NOTE), 1)
        self.assertEqual(self.record().splitlines().count(self.NOTE), 1)
        self.assertLess(shown.index("So long!"), shown.index(self.NOTE))

    def test_a_run_that_was_stopped_or_failed_says_nothing_of_a_power_off(self):
        # Nothing ends a run so once the word has been said, as the program
        # stands: the question is put to a run that is made to end that way.
        for status in ("stopped", "error"):
            with self.subTest(status=status):
                console = HeardConsole([])
                made = self.make([], console=console, conversational=True)
                made.power_off, made.power_off_word, made.status = True, "bye", status
                made._end_run()
                self.assertFalse(made._powers_off())
                self.assertNotIn("about to power", console.out.getvalue())
        made = self.make([], console=HeardConsole([]), conversational=True)
        made.power_off, made.power_off_word = True, "bye"
        self.assertFalse(made._powers_off())  # not before the run is wound down
        made._end_run()
        self.assertTrue(made._powers_off())
        made.power_off = False
        self.assertFalse(made._powers_off())


if __name__ == "__main__":
    unittest.main()
