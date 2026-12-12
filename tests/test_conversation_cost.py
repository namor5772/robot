"""The conversation_cost tool: what a run has cost so far, model and speech."""

import unittest
from unittest import mock

from robot import hearing, speaking
from tests.fakes import reply, text_block, tool_use, usage
from tests.test_agent import LoopCase


class ConversationCost(LoopCase):
    def result_of(self, request):
        """The tool's result as the model was given it."""
        return request["messages"][-1]["content"][0]["content"]

    def ask(self, *earlier, **settings):
        script = list(earlier) + [reply(tool_use("conversation_cost", {}, "c")),
                                  reply(text_block("told"))]
        made = self.make(script, **settings)
        made.run()
        return made, self.result_of(self.client.requests[-1])

    def test_it_is_offered_to_every_run_after_user_prompt(self):
        made = self.make([reply(text_block("ok"))], meta=False)
        made.run()
        names = [tool["name"] for tool in self.client.requests[0]["tools"]]
        self.assertEqual(names, ["user_prompt", "conversation_cost", "web_search", "web_fetch"])

    def test_it_can_be_blocked_like_any_tool(self):
        made = self.make([reply(text_block("ok"))], blocked_tools=["conversation_cost"])
        made.run()
        names = [tool["name"] for tool in self.client.requests[0]["tools"]]
        self.assertNotIn("conversation_cost", names)

    def test_the_models_cost_runs_up_to_the_call_that_asked(self):
        # Opus 5.5: $4 a million in, $20 a million out. One call of 100 in
        # and 20 out is 0.0004 + 0.0004 dollars.
        made, shown = self.ask()
        self.assertIn("The model: $0.0008 for 1 call (100 input, 20 output, 0 cache-write "
                      "and 0 cache-read tokens), the call that asked this included.", shown)
        self.assertIn("The reply that follows is not in it yet.", shown)
        # The run goes on: by its end there is one call more than was reported.
        self.assertEqual(made.run_cost.calls, 2)
        self.assertAlmostEqual(made.run_cost.total_cost, 0.0016)

    def test_earlier_calls_are_in_it_with_their_cache_tokens(self):
        first = reply(tool_use("echo", {}, "e"),
                      usage_=usage(input_tokens=10, output_tokens=50, cache_write=10000))
        _made, shown = self.ask(first, tools={"echo": self.recorder("echo")})
        self.assertIn("for 2 calls (110 input, 70 output, 10,000 cache-write and 0 cache-read "
                      "tokens)", shown)
        # 10 in + 50 out + 10,000 written at $5 a million, then 100 in + 20 out.
        self.assertIn("The model: $0.0518 for 2 calls", shown)

    def test_with_no_speech_it_says_so_and_the_sum_is_the_models(self):
        _made, shown = self.ask()
        self.assertIn("Speech: nothing heard or spoken through the speech service in this "
                      "conversation.", shown)
        self.assertTrue(shown.endswith("Together so far: about $0.0008."))

    def test_speech_since_the_run_began_is_estimated_at_xais_prices(self):
        made = self.make([reply(tool_use("conversation_cost", {}, "c")),
                          reply(text_block("told"))])
        # An hour of sound in 3 pieces and 2,000 characters in 4 texts, of
        # which 600 seconds and 1,000 characters were before this run.
        made._speech_before = ((600.0, 1), (1000, 2))
        with mock.patch.object(hearing, "spent", lambda: (4200.0, 4)), \
                mock.patch.object(speaking, "spent", lambda: (3000, 6)):
            shown = made.do_conversation_cost({})
        self.assertIn("Speech (xAI, an estimate, billed separately): $0.1300: hearing $0.1000 "
                      "for 3600 seconds of sound in 3 pieces, speaking $0.0300 for 2,000 "
                      "characters in 4 sentences or longer texts.", shown)
        self.assertTrue(shown.endswith("Together so far: about $0.1300."))

    def test_a_run_counts_only_its_own_speech(self):
        # The interface runs one run after another in one program.
        with mock.patch.object(hearing, "spent", lambda: (90.0, 3)), \
                mock.patch.object(speaking, "spent", lambda: (500, 2)):
            _made, shown = self.ask()
        self.assertIn("Speech: nothing heard or spoken", shown)

    def test_a_model_with_no_price_is_said_to_be_missing_from_the_dollars(self):
        priced = reply(tool_use("conversation_cost", {}, "c"), model="claude-next-9")
        made = self.make([priced, reply(text_block("told"), model="claude-next-9")],
                         model="claude-next-9")
        made.run()
        shown = self.result_of(self.client.requests[-1])
        self.assertIn("No price is known for claude-next-9", shown)
        self.assertIn("100 input, 20 output", shown)

    def recorder(self, name):
        from tests.test_agent import _tool
        return _tool(name, lambda _input: "done")


class SpeechTallies(unittest.TestCase):
    def test_what_is_transcribed_is_counted_by_its_length(self):
        before = hearing.spent()
        wav = b"\0" * (44 + hearing.RATE * 2 * 3)  # three seconds of sound
        answer = mock.MagicMock()
        answer.__enter__.return_value.read.return_value = b'{"text": "hello"}'
        with mock.patch.dict("os.environ", {hearing.KEY_ENV: "k"}), \
                mock.patch("urllib.request.urlopen", return_value=answer):
            self.assertEqual(hearing.transcribe(wav), "hello")
        seconds, calls = hearing.spent()
        self.assertAlmostEqual(seconds - before[0], 3.0)
        self.assertEqual(calls - before[1], 1)

    def test_a_transcription_that_fails_is_not_counted(self):
        before = hearing.spent()
        with mock.patch.dict("os.environ", {hearing.KEY_ENV: "k"}), \
                mock.patch("urllib.request.urlopen", side_effect=OSError("down")):
            with self.assertRaises(RuntimeError):
                hearing.transcribe(b"\0" * 1000)
        self.assertEqual(hearing.spent(), before)

    def test_what_is_spoken_is_counted_by_its_characters(self):
        before = speaking.spent()
        with mock.patch.object(speaking, "_ask", return_value=b"RIFF"), \
                mock.patch.object(speaking, "voice", lambda: "eve"), \
                mock.patch.object(speaking, "speed", lambda: 1.0):
            speaking.synthesize("Hello there.")
        characters, calls = speaking.spent()
        self.assertEqual((characters - before[0], calls - before[1]), (12, 1))

    def test_speech_that_fails_is_not_counted(self):
        before = speaking.spent()
        with mock.patch.object(speaking, "_ask", side_effect=RuntimeError("no")), \
                mock.patch.object(speaking, "voice", lambda: "eve"), \
                mock.patch.object(speaking, "speed", lambda: 1.0):
            with self.assertRaises(RuntimeError):
                speaking.synthesize("Hello there.")
        self.assertEqual(speaking.spent(), before)


if __name__ == "__main__":
    unittest.main()
