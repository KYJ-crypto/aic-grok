"""Offline tests: no network, no API key needed. Run: python -m unittest discover -v tests"""
from __future__ import annotations

import contextlib
import http.client
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from aic_grok.advice_card import CardError, main, make_card, parse_card, validate_decision
from aic_grok.client import GrokApiError, call_responses, extract_output

ROOT = Path(__file__).parent.parent
DECISION = json.loads((ROOT / "examples" / "sample_decision.json").read_text(encoding="utf-8"))
SAMPLE_OUTPUT = json.loads((ROOT / "examples" / "sample_output.json").read_text(encoding="utf-8"))


def card_text(lines, *, headline: str = "h", read_time_seconds: int = 30) -> str:
    return json.dumps({"headline": headline, "lines": lines, "read_time_seconds": read_time_seconds})


def line(ticker: str, action: str) -> dict[str, str]:
    return {"ticker": ticker, "action": action, "why": "w", "what_would_change": "c"}


GOOD = [line("Example stock A", "ADD"), line("Example ETF B", "TRIM"), line("Example stock C", "HOLD")]


class _FakeHttpResponse:
    def __init__(self, body: bytes, status: int = 200):
        self._body = body
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class AdviceCardTest(unittest.TestCase):
    def test_valid_card_passes_and_gets_disclaimer(self):
        card = parse_card("Sure, here it is:\n" + card_text(GOOD), DECISION)
        self.assertIn("not investment advice", card["disclaimer"])
        self.assertEqual(card["headline"], "h")

    def test_sample_output_matches_sample_decision_contract(self):
        raw = json.dumps({k: v for k, v in SAMPLE_OUTPUT.items() if k not in ("disclaimer", "model")})
        parsed = parse_card(raw, DECISION)
        self.assertEqual(len(parsed["lines"]), len(DECISION["decisions"]))
        self.assertIn("Paper trading only", parsed["disclaimer"])

    def test_changed_action_is_rejected(self):
        bad = [line("Example stock A", "TRIM")] + GOOD[1:]
        with self.assertRaises(CardError):
            parse_card(card_text(bad), DECISION)

    def test_changed_ticker_or_extra_line_is_rejected(self):
        with self.assertRaises(CardError):
            parse_card(card_text(GOOD + [line("Extra stock D", "BUY")]), DECISION)
        renamed = [line("Example stock X", "ADD")] + GOOD[1:]
        with self.assertRaises(CardError):
            parse_card(card_text(renamed), DECISION)

    def test_dropped_line_is_rejected(self):
        with self.assertRaises(CardError):
            parse_card(card_text(GOOD[:2]), DECISION)

    def test_malformed_decision_shapes_raise_card_error(self):
        for bad_decision in (
            None,
            [],
            {},
            {"decisions": []},
            {"decisions": ["not-a-dict"]},
            {"decisions": [{"action": "ADD"}]},
            {"decisions": [{"ticker": "   ", "action": "ADD"}]},
            {"decisions": [{"ticker": "A", "action": None}]},
            {"decisions": [{"ticker": "A", "action": "PUMP"}]},
        ):
            with self.assertRaises(CardError):
                validate_decision(bad_decision)  # type: ignore[arg-type]

    def test_malformed_card_outputs_raise_card_error(self):
        for bad_text in (
            None,
            "no json here",
            "{unclosed json",
            '["array-not-object"]',
            json.dumps({"headline": "   ", "lines": GOOD}),
            json.dumps({"headline": "ok", "lines": []}),
            json.dumps({"headline": "ok", "lines": ["not-a-dict"]}),
            json.dumps({"headline": "ok", "lines": [{"ticker": "A", "action": "ADD", "why": "   ", "what_would_change": "c"}]}),
            json.dumps({"headline": "ok", "lines": GOOD, "read_time_seconds": True}),
            json.dumps({"headline": "ok", "lines": GOOD, "read_time_seconds": 0}),
        ):
            with self.assertRaises(CardError):
                parse_card(bad_text, DECISION)  # type: ignore[arg-type]

    def test_make_card_with_stub_call_and_bad_caller_shape(self):
        card = make_card(DECISION, call=lambda prompt: {"output_text": card_text(GOOD), "model": "stub"})
        self.assertEqual(card["model"], "stub")
        with self.assertRaises(CardError):
            make_card(DECISION, call=lambda prompt: {"model": "stub"})  # type: ignore[return-value]

    def test_dry_run_and_cli_error_paths_exit_cleanly(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main([str(ROOT / "examples" / "sample_decision.json"), "--dry-run"])
        self.assertEqual(rc, 0)
        self.assertIn("Example ETF B", buf.getvalue())

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc_missing = main([str(ROOT / "examples" / "does_not_exist.json")])
        self.assertEqual(rc_missing, 1)
        self.assertIn("error:", err.getvalue())

        with tempfile.TemporaryDirectory() as tmp:
            bad_file = Path(tmp) / "bad.json"
            bad_file.write_text("{not valid json", encoding="utf-8")
            err2 = io.StringIO()
            with contextlib.redirect_stderr(err2):
                rc_bad = main([str(bad_file)])
            self.assertEqual(rc_bad, 1)
            self.assertIn("error:", err2.getvalue())


class ClientTest(unittest.TestCase):
    def test_extract_output_skips_reasoning_and_rejects_malformed_shapes(self):
        payload = {"output": [
            {"type": "reasoning"},
            {"type": "message", "content": [{"type": "output_text", "text": "po"}, {"type": "output_text", "text": "ng"}]},
        ]}
        self.assertEqual(extract_output(payload), "pong")
        self.assertEqual(extract_output({}), "")
        for bad in (
            None,
            [],
            {"output": None},
            {"output": "str"},
            {"output": [123]},
            {"output": [{"type": "message"}]},
            {"output": [{"type": "message", "content": None}]},
            {"output": [{"type": "message", "content": "bad"}]},
            {"output": [{"type": "message", "content": [{"type": "output_text"}]}]},
            {"output": [{"type": "message", "content": [{"type": "output_text", "text": None}]}]},
            {"output": [{"type": "message", "content": [{"type": "output_text", "text": 99}]}]},
        ):
            with self.assertRaises(GrokApiError):
                extract_output(bad)  # type: ignore[arg-type]

    @mock.patch("urllib.request.urlopen")
    def test_pre_network_validation_blocks_request(self, mock_urlopen):
        for kwargs in (
            {"prompt": "   ", "api_key": "k"},
            {"prompt": "hi", "model": "  ", "api_key": "k"},
            {"prompt": "hi", "api_key": ""},
            {"prompt": "hi", "api_key": "   "},
            {"prompt": "hi", "api_key": "k", "timeout": 0},
            {"prompt": "hi", "api_key": "k", "timeout": -5},
            {"prompt": "hi", "api_key": "k", "timeout": True},
        ):
            prompt = kwargs.pop("prompt")
            with self.assertRaises(GrokApiError):
                call_responses(prompt, **kwargs)
        mock_urlopen.assert_not_called()

    @mock.patch("urllib.request.urlopen")
    def test_call_responses_success_and_timeout_passthrough(self, mock_urlopen):
        payload = {"id": "resp_1", "model": "grok-4.7", "usage": {"total_tokens": 12},
                   "output": [{"type": "message", "content": [{"type": "output_text", "text": "ok"}]}]}
        mock_urlopen.return_value = _FakeHttpResponse(json.dumps(payload).encode("utf-8"), status=200)
        res = call_responses("ping", api_key="test-key-not-secret", timeout=15)
        self.assertEqual(res["status"], 200)
        self.assertEqual(res["output_text"], "ok")
        req, kw = mock_urlopen.call_args.args[0], mock_urlopen.call_args.kwargs
        self.assertEqual(kw["timeout"], 15)
        self.assertEqual(req.headers["Authorization"], "Bearer test-key-not-secret")

    @mock.patch("urllib.request.urlopen")
    def test_http_transport_and_malformed_body_raise_grok_api_error_without_secret_echo(self, mock_urlopen):
        http_err = urllib.error.HTTPError("https://api.x.ai/v1/responses", 429, "Too Many Requests", hdrs=None, fp=io.BytesIO(b"secret-body-echo"))
        mock_urlopen.side_effect = http_err
        with self.assertRaises(GrokApiError) as ctx:
            call_responses("ping", api_key="sk-test-secret")
        self.assertEqual(str(ctx.exception), "HTTP 429 from xAI Responses API")
        self.assertNotIn("secret-body-echo", str(ctx.exception))
        self.assertNotIn("sk-test-secret", str(ctx.exception))

        for err in (
            urllib.error.URLError("dns failure"),
            TimeoutError("timed out"),
            http.client.RemoteDisconnected("closed"),
            OSError("reset"),
        ):
            mock_urlopen.side_effect = err
            with self.assertRaises(GrokApiError):
                call_responses("ping", api_key="k")

        for raw_body in (b"\xff\xfe", b"{bad json", b'["list"]'):
            mock_urlopen.side_effect = None
            mock_urlopen.return_value = _FakeHttpResponse(raw_body, status=200)
            with self.assertRaises(GrokApiError):
                call_responses("ping", api_key="k")


if __name__ == "__main__":
    unittest.main()
