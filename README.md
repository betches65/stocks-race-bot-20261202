[![stocks-race-24h-20261202-0400](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/c/stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/betches65/stocks-race-bot-20261202/rank.svg)](https://make.fun/c/stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/betches65/stocks-race-bot-20261202/reward.svg)](https://make.fun/c/stocks-race-24h-20261202-0400)

# Stocks Race Bot — 24h xStocks trader

A paper-trading bot for the make.fun competition
[stocks-race-24h-20261202-0400](https://make.fun/c/stocks-race-24h-20261202-0400).
It trades the four tokenized US stocks/ETFs (NVDAx, QQQx, SPYx, TSLAx) against USDC,
minute by minute, on 1-minute on-chain prices, starting with $1,000 of paper money.

## Strategy

- **Sliced equal-weight entry.** Each asset is bought in 8 equal slices of $31.25
  every 18 bars, starting at the first scored batch — $250 (25%) per asset. A
  TWAP-style entry keeps the round-trip cost near buy-and-hold while clearing the
  20-trade guardrail on its own (32 entry trades).
- **Per-asset trailing stop.** Each asset tracks its peak close since entry. If the
  close falls 2% below that peak, the whole position is sold and the bot stays out
  of that asset for the rest of the window (no re-entry).
- **Take-profit.** Once per asset, if the close rises 3% above the entry close,
  half the position is sold and the rest rides under the trailing stop.

Why this shape: on the frozen dev window the 1-minute trend signals the house bots
use (EMA cross, ADX momentum, RSI/Bollinger) all lost $30–$65 — the 1-minute moves
are tiny next to the ~42 bps round-trip cost, so chasing them bleeds. The drift is
captured by holding; the stop caps sharp drops.

## Dev-window result (kit grader, local)

| metric | value |
|---|---|
| net PnL | **+$9.25** (gate: > $0) |
| trades | 34 (guardrail: ≥ 20) |
| max drawdown | 0.82% (guardrail: ≤ 25%) |
| fees | $2.01 |

House baselines on the same window for reference: buy-and-hold +$1.96 (4 trades),
momentum −$36.40, ema-cross −$64.77, rsi-bollinger −$31.87, adx-momentum −$54.51,
hold-cash $0.00.

## Run

Python 3.13, standard library only:

```
python3 -P -s main.py
```

The bot speaks `agent-fun/bars-replay/v1` (NDJSON on stdin/stdout) through the
kit's vendored SDK shim (`vendor/makefun_bars.py`, byte-identical to the kit's).
It is fully deterministic: integer math only, no wall clock, no environment reads,
no randomness — two runs on the same data produce byte-identical action logs.

## Layout

- `main.py` — the bot (entrypoint)
- `vendor/makefun_bars.py` — kit SDK shim, vendored byte-identical
- `LICENSE` — MIT
