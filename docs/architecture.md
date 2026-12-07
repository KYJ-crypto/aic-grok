# AIC architecture

AIC is organised like a small investment firm. Each role is a separate AI agent with its own instructions and memory. Every decision is tied to the exact inputs it saw.

## One trading day

```text
Collect     prices, investor flow, filings, news for 626 instruments
            each record is hashed together with its capture time
   ↓
Analyse     a market analyst and a material-event analyst write separate reports
            both reports are sealed before anyone reads them
   ↓
Prepare     one shared input: up to 16 shortlisted candidates plus each account's holdings
   ↓
Decide      portfolio managers read the same sealed input in parallel, one per account
   ↓
Execute     paper fills at a defined time and price, recorded append-only
   ↓
Reflect     after the close, managers file improvement requests back to research
```

Decisions are made at two fixed times, 10:00 and 15:20 KST. The 15:20 decision lands before the 15:30 close.

## Roles

| Role | Job |
|---|---|
| Market analyst | Trends, flows and regime, written once for everyone |
| Material-event analyst | Filings and news that could move a position |
| Portfolio manager (PM) | Final decision for one paper account. Each PM has its own temperament and state |
| CHIP researcher | Designs and tests strategy modules |
| Agent researcher | Compares how the agents themselves perform |
| Independent reviewer | Checks research before anything is promoted |

## CHIPs

A CHIP is a strategy module that can be swapped in and out, such as a trend signal or a cross-market signal. New CHIPs go through research, validation and owner approval before any PM can use them.

## Rules that keep it honest

- Point-in-time inputs only. A decision can only see data that existed at that moment.
- Inputs are hash-pinned, so any past decision can be replayed and audited.
- One PM failing never turns into another account's decision or a silent HOLD.
- Reflection happens after decisions are sealed, and it never rewrites them.
- Paper accounts only. Real-money orders are not allowed.

## Where Grok fits

Adding a model is adding an account, not rewriting the system. A Grok PM would read the same sealed input at the same time as the existing PMs, on its own paper account, so the comparison is fair. Grok's real-time context is also a natural fit for the material-event analyst.
