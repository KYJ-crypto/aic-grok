"""Turn a PM's structured decision into a plain-language advice card with Grok.

The card explains a decision. It must not change it: every ticker and action in
the card has to match the input exactly, or the card is rejected. That keeps
the final call with the person reading it, which is the point of AIC.

Usage:
  python -m aic_grok.advice_card examples/sample_decision.json --dry-run   # print the prompt, no API call
  python -m aic_grok.advice_card examples/sample_decision.json             # call Grok (needs XAI_API_KEY)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Callable

from .client import call_responses

ACTIONS = {"ADD", "TRIM", "HOLD", "EXIT", "BUY", "SELL"}
DISCLAIMER = "Paper trading only. This is not investment advice."


class CardError(ValueError):
    pass


def build_prompt(decision: dict, language: str = "English") -> str:
    return (
        "You write advice cards for office workers who check the stock market twice a day.\n"
        "Explain the portfolio manager's decision below in plain language. Rules:\n"
        "- Do not change any ticker or action. Do not add or drop lines.\n"
        "- One short reason per line, based only on the evidence given. No new facts.\n"
        "- For each line, say what would change the view, using the given invalidation.\n"
        "- No price targets, no promises, no hype.\n"
        f"- Write in {language}.\n"
        "Return only one JSON object, no Markdown, with this shape:\n"
        '{"headline": str, "lines": [{"ticker": str, "action": str, "why": str, '
        '"what_would_change": str}], "read_time_seconds": int}\n\n'
        "Decision:\n" + json.dumps(decision, ensure_ascii=False, indent=2)
    )


def _first_json_object(text: str) -> dict:
    start = text.find("{")
    if start == -1:
        raise CardError("no JSON object in model output")
    obj, _ = json.JSONDecoder().raw_decode(text[start:])
    if not isinstance(obj, dict):
        raise CardError("model output is not a JSON object")
    return obj


def parse_card(text: str, decision: dict) -> dict:
    card = _first_json_object(text)
    lines = card.get("lines")
    if not isinstance(card.get("headline"), str) or not isinstance(lines, list):
        raise CardError("card is missing headline or lines")
    for line in lines:
        if not all(isinstance(line.get(k), str) and line[k].strip()
                   for k in ("ticker", "action", "why", "what_would_change")):
            raise CardError("card line is missing a field")
    expected = sorted((d["ticker"], d["action"].upper()) for d in decision["decisions"])
    got = sorted((line["ticker"], line["action"].upper()) for line in lines)
    if got != expected:
        raise CardError("card changed the decision: tickers or actions differ from the input")
    card["disclaimer"] = DISCLAIMER
    return card


def validate_decision(decision: dict) -> None:
    items = decision.get("decisions")
    if not isinstance(items, list) or not items:
        raise CardError("decision needs a non-empty 'decisions' list")
    for d in items:
        if d.get("action", "").upper() not in ACTIONS:
            raise CardError(f"unknown action: {d.get('action')!r}")


def make_card(decision: dict, *, language: str = "English",
              call: Callable[..., dict] = call_responses) -> dict:
    validate_decision(decision)
    result = call(build_prompt(decision, language))
    card = parse_card(result["output_text"], decision)
    card["model"] = result.get("model")
    return card


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("decision_json", type=Path)
    parser.add_argument("--language", default="English")
    parser.add_argument("--dry-run", action="store_true", help="print the prompt without calling Grok")
    args = parser.parse_args(argv)
    decision = json.loads(args.decision_json.read_text(encoding="utf-8"))
    validate_decision(decision)
    if args.dry_run:
        print(build_prompt(decision, args.language))
        return 0
    print(json.dumps(make_card(decision, language=args.language), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
