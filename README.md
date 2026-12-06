# Undervisited Radar — Rank the Next Roblox Breakout (v4)

A program that reads one snapshot of Roblox games and ranks the ones most
likely to break out — to reach 100,000 total visits within 30 days — while
still under 25,000 visits.

## What changed in v4

Exactly one thing versus v3: the trend slope is now the **robust slope** —
the median of all 21 pairwise slopes of ln(visits + 1) over the last 7
observed days — instead of a least-squares fit. One huge final day inflated
the least-squares slope and forced the spike rules to clean up after it;
the median cannot be dragged that way. The robust slope feeds both the
trend component and the projection's growth rate. Every other number,
weight, penalty, threshold and bucket rule is unchanged from v3.

## Scoring, in detail

| Part | Weight | What it measures |
| --- | --- | --- |
| Pace + projection | 0.45 | Half the log10 pace ratio (recent pace vs the pace still needed), half the 30-day projection (projected total / 200,000) |
| Trend | 0.25 | 0.65 × robust-slope part + 0.35 × rise-share part over the last 7 observed days |
| Acceleration | 0.10 | Recent pace vs lifetime average pace, log2 scale |
| Quality | 0.10 | Half favorites per 1,000 visits, half average session length |
| Data confidence | 0.10 | 1.0, ×0.7 for an inconsistent history (age ≥ 14 and the 14 daily counts sum above total visits), ×0.8 for age under 7 days |

Two penalties are subtracted after the weighted sum, before the final clamp
to [0, 1]:

- **Spike (−0.25 / −0.10).** The largest observed day's share of the sum of
  observed days: above 0.50 costs 0.25, 0.35–0.50 costs 0.10. Skipped
  entirely for a genuine three-day climb (peak within the last 2 days, the
  two days before it each at least 0.4× the day after them).
- **Decay (−0.30 / −0.10).** Mean of the last 2 days over the highest of the
  last 7: below 0.50 costs 0.30, 0.50–0.70 costs 0.10. A zero peak means no
  penalty.

Only days since release are ever used. Pre-release zeros are ignored in
every window, so a young game is never punished for the days before it
existed. The rise share counts only rises where both days sit inside the
last-7-days window, divided by (days in the window − 1); with fewer than 2
days in the window the rise part is neutral (0.5).

## How it works

Each eligible game (total visits strictly under 25,000) gets one confidence
score in [0, 1], built from the five parts in the table above, minus the
spike and decay penalties. The recent pace is the median of the last 3 days
since release; the required pace is (100,000 − visits) / 30; the projection
compounds the recent pace at the clamped robust slope (clamped to
[−0.05, 0.30] per day, halving every 7 days, each day capped at 25× the
recent pace). Quality is neutral (0.5) for a missing favorites count or
session length, never zero.

## How many picks

The platform drift — established games' (25,000+ visits) last-3-days sum
divided by their first-3-days sum — decides how many ids to output, because
wrong picks are penalized:

| Drift | Output |
| --- | --- |
| below 0.95 | empty list (looks like a no-breakout week) |
| 0.95 – 1.15 | confidence ≥ 0.55, at most 4, never fewer than the top 2 |
| 1.15 – 1.35 | confidence ≥ 0.50, at most 8; top 3 if none reaches it; fill to 10 when 8 or more reach it |
| above 1.35 | confidence ≥ 0.45, at most 10; top 3 if none reaches it |

Ties break by higher recent pace, then lower total visits, then id
alphabetically, so the output is fully deterministic.

## Usage

```text
python3 main.py <input.json> <answer.json>
python3 main.py            # batch mode: /input/*.in -> /output/*.out
```

Batch mode honours `MAKEFUN_INPUT_DIR` and `MAKEFUN_OUTPUT_DIR`. Successful
runs print nothing. Malformed JSON input exits non-zero with a diagnostic on
stderr and writes no output file.

## Edge cases

- Empty games list → `{"ranked": []}`.
- All-zero history → recent pace 0, slope 0, no spike or decay penalty; the
  game scores low and is not picked.
- Missing fields: unknown total visits excludes the game; unknown favorites
  or session length is neutral; a missing daily-visits list is 14 zeros.
- Numbers given as text are parsed; unparseable or negative values are
  treated as unknown.
- Exactly 25,000 visits is excluded; duplicate ids keep the first occurrence.

## Verification

Run on the 12 public practice snapshots plus the worked example, the entry
scores 26 of 36 bar points (quiet 5/9, normal 5/9, viral 7/9,
no-breakout 9/9), with every run valid and deterministic and each case well
under the 2-second cap. Per-case scores:

| Case | Kind | Score | Bars |
| --- | --- | --- | --- |
| ex1 | example | 1.0000 | pass |
| p01 | quiet | 0.3869 | 1/3 |
| p02 | quiet | 0.5307 | 2/3 |
| p03 | quiet | 0.4693 | 2/3 |
| p04 | normal | 0.3392 | 1/3 |
| p05 | normal | 0.5856 | 2/3 |
| p06 | normal | 0.5307 | 2/3 |
| p07 | viral | 0.5501 | 2/3 |
| p08 | viral | 0.9266 | 3/3 |
| p09 | viral | 0.5361 | 2/3 |
| p10–p12 | no-breakout | 1.0000 each | 3/3 each |

Edge cases verified separately: empty games list → `{"ranked": []}`;
all-zero history; missing fields; numbers given as text; a single game;
exactly 25,000 visits (excluded); negative visits (excluded); malformed
JSON exits non-zero with a stderr diagnostic and writes no output file;
no-argument batch mode reads `*.in` and writes matching `*.out` while
printing nothing.

## License

MIT — see `LICENSE`.
