# Roblox Radar — Breakout Forecaster v2

Ranks eligible Roblox games by their likelihood of reaching 100,000 total visits within 30 days. Python 3.13, standard library only; deterministic, offline, and independent of dates and clocks.

The v2 design combines recent median pace and a damped 30-day growth projection (45%), logarithmic trend and rise consistency (25%), lifetime-relative acceleration (10%), favorites and session quality (10%), and data confidence (10%). It subtracts spike and decay penalties, excludes games with 25,000 visits or more, and uses established-game platform drift to choose confidence thresholds and list lengths. All constants follow the supplied written design.

Run with explicit paths:

```sh
python3 main.py snapshot.in answer.out
```

With no arguments, reads every `.in` file in `/input` and writes matching `.out` files in `/output`. Override these directories with `MAKEFUN_INPUT_DIR` and `MAKEFUN_OUTPUT_DIR`. Successful runs print nothing; each output contains one compact JSON line such as `{"ranked":["g123"]}`. Malformed JSON produces a nonzero exit and a stderr diagnostic.

[![Competition](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ahh955/repo-Roblox-breakout-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ahh955/repo-Roblox-breakout-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

[make.fun referral](https://make.fun/?ref=xsff4jzh)

MIT licensed.
