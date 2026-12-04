# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ahh955/repo-Roblox-breakout-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ahh955/repo-Roblox-breakout-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A small deterministic Python forecaster for make.fun's simulated Roblox snapshots. It ranks games below 25,000 visits by their estimated chance of reaching 100,000 within 30 days. Recent level, sustained growth, engagement, and platform drift determine which games make the shortlist; weak weeks can return no picks.

Python 3.13, standard library only; also checked with the system Python 3. Run one snapshot with explicit file paths:

```sh
python3 main.py snapshot.in answer.out
```

With no pair of path arguments, it reads sorted `*.in` files from `/input` and writes matching `<stem>.out` files under `/output`. Override those directories locally:

```sh
MAKEFUN_INPUT_DIR=examples/input MAKEFUN_OUTPUT_DIR=answers python3 main.py
```

Answers are compact JSON, such as `{"ranked":["g114"]}`. The program does not use stdin, print answers to stdout, access the network, or create runtime scratch files. Invalid JSON exits nonzero with a diagnostic on stderr.

All 13 public cases pass the supplied checker. The 12 practice cases average **0.716867**; separate process runs produce identical bytes. See [NOTES.md](NOTES.md) for the model, its checker-driven projection gate adjustment, detailed results, and limitations.

[Competition and bounty](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · [Try make.fun (referral)](https://make.fun/?ref=xsff4jzh)

MIT licensed.
