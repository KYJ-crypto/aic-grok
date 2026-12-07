"""Offline tests: no network, no API key needed. Run: python -m unittest discover tests"""
import json
import unittest
from pathlib import Path

from aic_grok.advice_card import CardError, make_card, parse_card
from aic_grok.client import GrokApiError, call_responses, extract_output

DECISION = json.loads((Path(__file__).parent.parent / "examples" / "sample_decision.json").read_text(encoding="utf-8"))


def card_text(lines):
    return json.dumps({"headline": "h", "lines": lines, "read_time_seconds": 30})


def line(ticker, action):
    return {"ticker": ticker, "action": action, "why": "w", "what_would_change": "c"}


GOOD = [line("Example stock A", "ADD"), line("Example ETF B", "TRIM"), line("Example stock C", "HOLD")]


class AdviceCardTest(unittest.TestCase):
    def test_valid_card_passes_and_gets_disclaimer(self):
        card = parse_card("Sure, here it is:\n" + card_text(GOOD), DECISION)
        self.assertIn("not investment advice", card["disclaimer"])

    def test_changed_action_is_rejected(self):
        bad = [line("Example stock A", "TRIM")] + GOOD[1:]
        with self.assertRaises(CardError):
            parse_card(card_text(bad), DECISION)

    def test_dropped_line_is_rejected(self):
        with self.assertRaises(CardError):
            parse_card(card_text(GOOD[:2]), DECISION)

    def test_make_card_with_stub_call(self):
        card = make_card(DECISION, call=lambda prompt: {"output_text": card_text(GOOD), "model": "stub"})
        self.assertEqual(card["model"], "stub")

    def test_extract_output_skips_reasoning(self):
        payload = {"output": [{"type": "reasoning"},
                              {"type": "message", "content": [{"type": "output_text", "text": "pong"}]}]}
        self.assertEqual(extract_output(payload), "pong")

    def test_missing_key_fails_before_network(self):
        with self.assertRaises(GrokApiError):
            call_responses("ping", api_key="")


if __name__ == "__main__":
    unittest.main()
