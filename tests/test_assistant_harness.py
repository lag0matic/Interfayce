from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from interfayce.assistant import AssistantResult, AssistantState
from interfayce.assistant_harness import AssistantHarness, tts_text
from interfayce.settings import AppSettings


class _Assistant:
    def ask(self, transcript):
        return AssistantResult(
            True,
            "An **EFHW** is resonant [S1].",
            AssistantState.RESPONDING,
            ("search_web", "open_search_result"),
        )


class _Research:
    def citations(self):
        return {
            "[S1]": {"title": "Antenna Guide", "url": "https://example.com/guide"},
            "[S2]": {"title": "Unused", "url": "https://example.com/unused"},
        }


class AssistantHarnessTests(unittest.TestCase):
    def test_display_answer_keeps_citations_but_speech_does_not(self):
        harness = AssistantHarness(assistant=_Assistant(), research=_Research())
        result = harness.ask("Tell me about EFHW antennas")
        self.assertIn("[S1]", result.answer)
        self.assertEqual(result.spoken_answer, "An EFHW is resonant.")
        self.assertEqual(result.sources, ((
            "[S1]", "Antenna Guide", "https://example.com/guide"
        ),))

    def test_synchronous_speech_uses_clean_answer(self):
        harness = AssistantHarness(assistant=_Assistant(), research=_Research())
        with patch("interfayce.kokoro.speak") as speak:
            harness.ask("question", speak=True)
        speak.assert_called_once_with("An EFHW is resonant.")

    def test_audio_file_uses_configured_remote_stt_then_assistant(self):
        harness = AssistantHarness(assistant=_Assistant())
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.m4a"
            path.write_bytes(b"audio")
            with patch("interfayce.assistant_harness.load_settings", return_value=AppSettings(
                    stt_endpoint="http://server:5010", stt_model="whisper-turbo")), \
                    patch("interfayce.assistant_harness.transcribe_audio_file",
                          return_value="What is an EFHW?") as transcribe:
                result = harness.ask_audio_file(path)
        transcribe.assert_called_once_with(
            path, "http://server:5010", "whisper-turbo")
        self.assertEqual(result.transcript, "What is an EFHW?")

    def test_tts_cleanup_preserves_complete_reply_and_delivery_tags(self):
        self.assertEqual(tts_text("**Answer** [S1]"), "Answer")
        self.assertEqual(len(tts_text("x" * 2_000)), 2_000)
        self.assertEqual(tts_text("[voice:soft] **Hello** [sigh]"), "[voice:soft] Hello [sigh]")

    def test_codex_movie_citations_are_not_spoken(self):
        answer = ("The latest released movie is 2024's Kingdom of the Planet of the Apes.\n\n"
                  "There's no confirmed release date yet. "
                  "\ue200cite\ue202turn4search0\ue202turn4search10\ue201")
        self.assertEqual(tts_text(answer),
                         "The latest released movie is 2024's Kingdom of the Planet of the Apes. "
                         "There's no confirmed release date yet.")

    def test_mixed_citations_preserve_surrounding_speech(self):
        self.assertEqual(tts_text(
            "[voice:neutral] **First** \ue200cite\ue202turn1search0\ue201. "
            "Second [S2], and third \ue200cite\ue202turn2search1\ue201!"),
            "[voice:neutral] First. Second, and third!")

    def test_codex_cleanup_does_not_modify_display_answer(self):
        answer = "A movie answer. \ue200cite\ue202turn4search0\ue201"
        with patch.object(_Assistant, 'ask', return_value=AssistantResult(
                True, answer, AssistantState.RESPONDING, ())):
            result = AssistantHarness(assistant=_Assistant()).ask("question")
        self.assertEqual(result.answer, answer)
        self.assertEqual(result.spoken_answer, "A movie answer.")


if __name__ == "__main__":
    unittest.main()
