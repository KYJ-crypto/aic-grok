# AIC × Grok

AIC is an AI market adviser for people who can't watch the market all day. It studies 626 Korean stocks and ETFs and gives its view at two fixed times each trading day (10:00 and 15:20 KST). It explains every call and leaves the final decision with the person.

The full AIC system runs privately on paper accounts. This repository holds the parts that are being built on Grok, so they can be read and run on their own.

Project page: https://aic-market-adviser.vercel.app

## What's here

| Path | What it does |
|---|---|
| `aic_grok/client.py` | Minimal client for the xAI Responses API. Standard library only, one call, no retries. The key comes from `XAI_API_KEY` and is never printed or stored. |
| `aic_grok/advice_card.py` | Turns a portfolio manager's structured decision into a plain-language advice card with Grok. |
| `examples/` | A synthetic decision and the card Grok produced from it. |
| `tests/` | Offline tests. No network or key needed. |
| `docs/architecture.md` | How the full AIC system is organised. |

## Advice cards: Grok explains, it doesn't decide

AIC's portfolio managers produce structured decisions: ticker, action, evidence, risks, and what would invalidate the view. Most people won't read that. The advice card turns it into something an office worker can read in under a minute, between meetings.

The card is only allowed to explain. `parse_card` rejects any card whose tickers or actions differ from the input, including added or dropped lines. Grok can't quietly upgrade a HOLD to an ADD, and the decision stays with the person reading it.

Input (`examples/sample_decision.json`, synthetic):

```json
{"ticker": "Example ETF B", "action": "TRIM",
 "evidence": ["position is at the 10% single-holding cap",
              "a new filing raised uncertainty the model cannot price yet"],
 "invalidation": "the filing is clarified or corrected"}
```

Grok's card line (`examples/sample_output.json`, from `grok-4.7`):

```json
{"ticker": "Example ETF B", "action": "TRIM",
 "why": "The position is at the 10% single-holding cap, and a new filing raised uncertainty the model cannot price yet.",
 "what_would_change": "The view would change if the filing is clarified or corrected."}
```

## Run it

Python 3.10+ and no dependencies.

```bash
python -m unittest discover tests                                     # offline
python -m aic_grok.advice_card examples/sample_decision.json --dry-run  # show the prompt, no API call
export XAI_API_KEY=...                                                 # PowerShell: $env:XAI_API_KEY = "..."
python -m aic_grok.advice_card examples/sample_decision.json           # call Grok
python -m aic_grok.advice_card examples/sample_decision.json --language Korean
```

## Status and next steps

- Done: the Responses API client and the advice card are built and tested against `grok-4.7`.
- Next: a Grok-driven portfolio manager on its own paper account, reading exactly the same sealed input as the existing managers, so decision quality can be compared fairly.
- Next: Grok as the material-event analyst for filings and news, where real-time context matters most.
- Later: extending data collection from Korea to the US market.

## What's not here, and why

The private system includes market data from licensed providers, account and execution settings, and internal operating rules. Those are not published. All examples here are synthetic.

AIC runs on paper accounts only. Nothing here is investment advice.
