# AIC × Grok (`aic-grok`)

AIC is an AI market adviser built for people who cannot watch market ticks all day. It studies 626 Korean stocks and ETFs at two fixed workday windows (`10:00` and `15:20 KST`), explains each call, and leaves the final decision with the human reader.

Project overview page: [https://aic-market-adviser.vercel.app](https://aic-market-adviser.vercel.app)

> **Scope & Safety Notice:** AIC currently runs privately on paper accounts only (`0` real-money orders). This public repository contains **only** the Grok integration components, synthetic examples, architecture overview, and offline unit tests. Nothing in this repository or its examples is investment advice, and no historical performance figures are claimed.

## Project Status & Scope

| Component / Track | Status | Location / Notes |
|---|---|---|
| xAI Responses API client | Built & tested (`grok-4.7`) | `aic_grok/client.py` (Python stdlib only, single POST, zero retries) |
| Advice-card explainer & contract check | Built & tested offline & with `grok-4.7` | `aic_grok/advice_card.py` (`validate_decision`, `parse_card`, CLI `--dry-run`) |
| Offline unit test suite | 13 offline `unittest` cases | `tests/test_advice_card.py` (synthetic inputs, mocked HTTP/transport/errors) |
| Live daily AIC paper core | Private, running on paper | 626 KRX instruments, `10:00` & `15:20 KST` windows; Grok cards are **not yet wired** into daily paper runs |
| Grok Company PM & Event Analyst | Next milestone | Designed for parallel execution on identical sealed feeds (`docs/architecture.md`) |
| Direct US equities & public community | Planned / later | Experimental US cross-market signal exists privately; full US market analysis & open sharing come later |

## Design & Decision-Preservation Contract

AIC's portfolio managers emit structured JSON (`ticker`, `action`, `evidence`, `risks`, `invalidation`) that is exact and auditable, not formatted for a busy reader between meetings. `aic_grok` translates that structured output into a concise advice card under strict fail-closed bounds:

1. **Input validation (`validate_decision`)**: requires a non-empty JSON object with a non-empty `decisions` list, a non-blank `ticker`, and an `action` in `{"ADD", "TRIM", "HOLD", "EXIT", "BUY", "SELL"}`.
2. **Bounded prompt (`build_prompt`)**: instructs Grok to summarize strictly from supplied evidence and invalidation criteria—no new facts, no price targets, no hype.
3. **Single-shot API call (`call_responses`)**: reads `XAI_API_KEY` from the environment (never printed, logged, or saved), enforces positive timeouts and non-empty inputs before hitting the network, and raises `GrokApiError` on HTTP/transport/JSON shape failures.
4. **Immutable decision check (`parse_card`)**: extracts the JSON object, checks `headline`, `lines`, and optional `read_time_seconds`, and compares `sorted((ticker, action.upper()))` against the PM input. Any added, dropped, or altered ticker or action raises `CardError`.
5. **Mandatory disclaimer**: attaches `"Paper trading only. This is not investment advice."` to every accepted card.

## Runnable Local Demo (No API Key Needed)

Requires **Python 3.10+** and **zero third-party packages**. All examples under `examples/` use synthetic tickers and numbers.

### 1. Run all offline tests

```bash
python -m unittest discover -v tests
```

Expected result: all `13` tests in `AdviceCardTest` and `ClientTest` pass in under a second with zero network calls.

### 2. Inspect the exact prompt without calling xAI (`--dry-run`)

```bash
python -m aic_grok.advice_card examples/sample_decision.json --dry-run
```

Expected output begins cleanly with:

```text
You write advice cards for office workers who check the stock market twice a day.
Explain the portfolio manager's decision below in plain language. Rules:
- Do not change any ticker or action. Do not add or drop lines.
...
```

### 3. Input vs. validated `grok-4.7` sample output

Synthetic input excerpt ([`examples/sample_decision.json`](examples/sample_decision.json)):

```json
{
  "ticker": "Example ETF B",
  "action": "TRIM",
  "size_change_pct": -3.0,
  "evidence": [
    "position is at the 10% single-holding cap",
    "a new filing raised uncertainty the model cannot price yet"
  ],
  "invalidation": "the filing is clarified or corrected"
}
```

Corresponding card line recorded from `grok-4.7` ([`examples/sample_output.json`](examples/sample_output.json)):

```json
{
  "ticker": "Example ETF B",
  "action": "TRIM",
  "why": "The position is at the 10% single-holding cap, and a new filing raised uncertainty the model cannot price yet.",
  "what_would_change": "The view would change if the filing is clarified or corrected."
}
```

*(Full sample output covers all three synthetic positions — `Example stock A`, `Example ETF B`, and `Example stock C` — with `"read_time_seconds": 40` and `"disclaimer": "Paper trading only. This is not investment advice."`)*

### 4. Optional live call (requires your own `XAI_API_KEY`)

```bash
export XAI_API_KEY="your-key"                               # PowerShell: $env:XAI_API_KEY = "your-key"
python -m aic_grok.advice_card examples/sample_decision.json
python -m aic_grok.advice_card examples/sample_decision.json --language Korean
```

## API, Error Handling & Safety Limitations

- **Client (`aic_grok/client.py`)**:
  - Single POST request to `https://api.x.ai/v1/responses` (default `DEFAULT_MODEL = "grok-4.7"`, `DEFAULT_TIMEOUT_SECONDS = 90`), no automatic retries.
  - Pre-network validation raises `GrokApiError` for missing/whitespace `XAI_API_KEY`, empty `prompt` or `model`, or non-positive/boolean `timeout`.
  - HTTP errors raise `GrokApiError("HTTP <code> from xAI Responses API")` without echoing response bodies or keys; transport errors (`URLError`, `http.client.HTTPException`, `TimeoutError`, `OSError`) and malformed UTF-8/JSON/schema payloads also raise `GrokApiError`.
  - `extract_output` skips `reasoning` items and joins `output_text` blocks across `message` items.
- **Parser & CLI (`aic_grok/advice_card.py`)**:
  - `validate_decision`, `parse_card`, and `make_card` fail closed with `CardError` on non-object inputs, blank tickers/headlines/reasons, unknown actions, modified line counts/actions/tickers, or invalid `read_time_seconds`.
  - CLI `main()` catches file/JSON/`CardError`/`GrokApiError` failures, prints a concise `error: ...` message to `stderr`, and exits with code `1` without emitting secrets.
- **Limitations**: `grok-4.7` output checks have only been verified on synthetic examples; Grok is strictly read-only relative to trading decisions and is not wired into the live daily AIC paper engine.

## Repository Contents

| Path | Purpose |
|---|---|
| `aic_grok/client.py` | Standard-library xAI Responses API client & payload extractor |
| `aic_grok/advice_card.py` | Prompt builder, `validate_decision`, `parse_card` guardrail, CLI |
| `examples/sample_decision.json` | Synthetic multi-position input (`ADD`, `TRIM`, `HOLD`) |
| `examples/sample_output.json` | Full `grok-4.7` advice card produced from `sample_decision.json` |
| `tests/test_advice_card.py` | Offline `unittest` suite (client errors, parser guardrails, CLI paths) |
| `docs/architecture.md` | Full AIC role & replayability design and where Grok fits |

## Contributor & Testing Guide

- Keep all modules dependency-free (**Python 3.10+ standard library only**).
- Always verify offline tests and `--dry-run` before proposing changes:
  ```bash
  python -m unittest discover -v tests
  python -m aic_grok.advice_card examples/sample_decision.json --dry-run
  ```
- Never commit API keys (`.env*` is gitignored), private KRX vendor data, internal AIC runtime files, or real portfolio holdings; use synthetic examples only.
- Preserve the core invariant: any Grok output formatting layer must fail closed rather than modify or fabricate tickers or actions.
