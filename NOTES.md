# Breakout Forecaster v3 notes

The model follows the written design: 45% pace/projection (equal halves), 25% trend (65% logarithmic slope, 35% rising-day share), 10% acceleration, 10% quality (equal favorites/session halves), and 10% data confidence. Spike penalties are 0.25 or 0.10; decay penalties are 0.30 or 0.10. The projection caps growth at 0.30, halves the rate every seven days, and caps each projected day at 25 times recent pace. Platform drift selects an empty list below 0.95, otherwise thresholds/caps of 0.55/4, 0.50/8, or 0.45/10 at the 1.15 and 1.35 boundaries. In the low bucket (0.95 through 1.15), take games at or above 0.55, at most 4, and fill to the top 2 if fewer than 2 qualify. In the middle bucket (above 1.15 through 1.35), take games at or above 0.50, at most 8; if exactly 8 games qualify before applying the cap, fill to 10 with the next-best games. With 9 or more qualifiers, retain the cap of 8. The top-3 fallback still applies only when no game reaches the middle- or high-bucket threshold.

The v3 spike exemption skips the unchanged 0.25/0.10 penalty only if the last occurrence of the observed maximum lies within the last 2 observed days, has two observed predecessors, and those predecessors are at least 0.4 times the peak and 0.4 times the immediately preceding day, respectively. Peaks on the first or second observed day cannot qualify. The other v3 changes are the low-bucket minimum of 2 and the exactly-8 middle-bucket fill described above. Acceleration remains 0.10; every other numeric constant is unchanged.

Rejected experiments recorded in the revised design were tested and NOT applied: the broad spike skip (peak in the last 2 days OR fewer than 7 observed days) reduced practice passes from 8/12 to 6/12; the always-3 low-bucket rule reduced the quiet average from 0.29 to 0.26. The 0.15 acceleration proposal was also rejected; this patch does not use it. These experiment outcomes are reported by the supplied specification, not new tuning runs.

Actual kit checker results:

| Case | Kind | Actual v3 | Expected prototype | Pass |
| --- | --- | ---: | ---: | :---: |
| ex1 | Example | 1.0000 | 1.0000 | Yes |
| p01 | Quiet | 0.3869 | 0.3900 | No |
| p02 | Quiet | 0.1952 | 0.2000 | No |
| p03 | Quiet | 0.2961 | 0.3000 | No |
| p04 | Normal | 0.2140 | 0.2100 | No |
| p05 | Normal | 0.5585 | 0.5600 | Yes |
| p06 | Normal | 0.5307 | 0.5300 | Yes |
| p07 | Viral | 0.4171 | 0.4800 | Yes |
| p08 | Viral | 0.9266 | 0.9300 | Yes |
| p09 | Viral | 0.5239 | 0.5200 | Yes |
| p10 | No breakout | 1.0000 | 1.0000 | Yes |
| p11 | No breakout | 1.0000 | 1.0000 | Yes |
| p12 | No breakout | 1.0000 | 1.0000 | Yes |

Practice passes: 8/12 at the 0.4 bar: viral 3/3, no-breakout 3/3, normal 2/3, quiet 0/3. The example passes its 1.0 bar. After the final code correction, all 13 cases were rerun twice in separate processes and every output pair was byte-identical. Wall times including interpreter startup ranged from 0.0559 to 0.1081 seconds, well inside the 2-second cap. Each answer was scored with the kit checker from the kit directory. Local Python was 3.12.3; the source uses standard-library features supported by Python 3.13, but that interpreter was unavailable for local execution.

Verification also passed all five required process-level edge checks: empty games, all-zero history, missing fields, numbers as strings, and a single game. Thirteen focused spike checks cover both recent peak positions, both support inequalities and their exact 0.4 boundary, tied maxima, short observed histories, zero history, and unchanged 0.35/0.50 penalty boundaries. Thirty-four selection checks cover 0 through 12 qualifiers, the drift/threshold boundaries, low-bucket minimum 2 and maximum 4, exactly-8 fill, 9-or-more cap 8, high-bucket cap/fallback, and a single available candidate.

Reconstructed section-9 histories gave A=0.4965, B=0, C=0, D=0.4698, E=0.5309: steady growth beats a spike, climbing beats fading, E at 24,999 visits is selected, and F at 25,000 is excluded. The specification provides approximate histories, so the reconstructed daily values are illustrative rather than an exact numerical fixture.

One prototype expectation does not match the literal v3 rule: p07 scores 0.4171 versus expected 0.4800 (a shortfall greater than 0.05). Re-reading section 7(4) and inspecting the implementation found drift 1.232093817057849 and 11 games at or above 0.50. Because the rule says EXACTLY 8 qualifying games, not at least 8 and not 8 after truncation, p07 retains 8 picks and does not fill to 10. The implementation keeps that rule exactly as written; no threshold, weight, or other spec number was changed to chase the expected score. Every other checker result is within 0.05 of its prototype expectation.

Limits: future growth with no observable precursor cannot be forecast. Twelve simulated practice snapshots offer little evidence about performance on other weeks, and quiet weeks remain weak. The p07 expected score and the literal exactly-8 condition appear inconsistent; all spec numbers were retained. README.md was left unchanged because it does not state any of the three changed rules. The write-proof file remains in place.

Two edge conventions deserve disclosure. With no established-game baseline, drift is neutral (1.0); a zero baseline followed by positive activity gives unbounded positive drift. These undefined divisions are not resolved in the design. Also, the design's claim that zero-history games are never selected conflicts with its unconditional fallback when nothing passes the threshold. The implementation preserves that explicit fallback, which can select a zero-history game in a small snapshot. Missing daily counts are zeros; unknown age uses a 14-day window. These conventions do not affect the 13 public checker results.

Boundary fix verified: the exactly-8 fill already requires 1.15 < drift <= 1.35; main.py needed no edit. All 13 checker scores are unchanged (8/12 practice scores >= 0.4); two separate processes per case produced identical bytes in 0.0556-0.1772 seconds. Synthetic selection checks with exactly 8 games at confidence 0.60 produced 4 picks at drift 1.00 and 10 at drift 1.20, both deterministic in 0.0548-0.0588 seconds.
