#!/usr/bin/env python3
"""Undervisited Radar - rank the next Roblox breakout.

Reads one snapshot of Roblox games and writes the game ids most likely to
break out (reach 100,000 total visits within 30 days) while still under
25,000 visits. Pure Python 3 standard library, deterministic, no network,
no clock, no randomness.

Usage:
    python3 main.py <input.json> <answer.json>
    python3 main.py            # batch mode: /input/*.in -> /output/*.out
                               # (honours MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR)

The answer is one JSON object: {"ranked": [...]} with at most 10 ids.
Successful runs print nothing.
"""

import json
import math
import os
import statistics
import sys

TARGET_VISITS = 100000.0
ELIGIBLE_MAX = 25000.0
FORECAST_DAYS = 30


def clamp(value, low, high):
    """Limit value to the closed range [low, high]."""
    if value < low:
        return low
    if value > high:
        return high
    return value


def parse_number(value):
    """Parse a JSON value as a number.

    Accepts ints, floats and numeric strings. Anything else (missing,
    unparseable text, booleans, NaN/inf) is unknown and returns None.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    else:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def known_number(value):
    """Parse a number, returning None for unknown or negative values."""
    number = parse_number(value)
    if number is None or number < 0:
        return None
    return number


def median(values):
    """Median of a non-empty list of numbers."""
    return statistics.median(values)


class Game:
    """One eligible game with everything the scoring needs, precomputed."""

    __slots__ = ("gid", "visits", "age", "observed", "daily_total",
                 "recent_pace", "robust_slope", "confidence")

    def __init__(self, gid, visits, age, observed, daily_total):
        self.gid = gid
        self.visits = visits
        self.age = age                # int days since release, or None
        self.observed = observed      # daily counts since release only
        self.daily_total = daily_total  # sum of the whole 14-count list
        self.recent_pace = 0.0
        self.robust_slope = 0.0
        self.confidence = 0.0


def clean_daily(raw):
    """Clean the 14 daily counts: unknown/negative entries become 0."""
    if not isinstance(raw, list):
        return [0.0] * 14
    cleaned = []
    for entry in raw:
        number = known_number(entry)
        cleaned.append(number if number is not None else 0.0)
    if len(cleaned) > 14:
        cleaned = cleaned[-14:]
    return cleaned


def observed_days(daily, age):
    """The days since release only: the trailing `age` days of the list,
    or the whole list when the age is unknown. Pre-release zeros are
    ignored everywhere, so they never enter any window."""
    if age is not None and age >= 1:
        if age < len(daily):
            return daily[len(daily) - age:]
        return list(daily)
    return list(daily)


def robust_slope(window):
    """Median of all pairwise slopes of ln(visits + 1) over the window.

    0 with fewer than 2 days in the window; the single pairwise slope
    with exactly 2 days. One huge day cannot drag this the way a
    least-squares fit can.
    """
    n = len(window)
    if n < 2:
        return 0.0
    logs = [math.log(v + 1.0) for v in window]
    slopes = []
    for i in range(n):
        for j in range(i + 1, n):
            slopes.append((logs[j] - logs[i]) / (j - i))
    return median(slopes)


def projection_component(visits, recent, slope):
    """Projected-total component: 30 days compounding the recent pace.

    The growth rate is the slope clamped to [-0.05, 0.30] per day, halving
    every 7 days; each projected day is capped at 25x the recent pace.
    The projected total (current visits + 30 projected days) is divided
    by 200,000 and clamped to [0, 1].
    """
    growth = clamp(slope, -0.05, 0.30)
    projected_gain = 0.0
    today = recent
    cap = 25.0 * recent
    for day in range(1, FORECAST_DAYS + 1):
        rate = growth * (0.5 ** ((day - 1) / 7.0))
        today = today * (1.0 + rate)
        if today > cap:
            today = cap
        projected_gain += today
    return clamp((visits + projected_gain) / 200000.0, 0.0, 1.0)


def spike_penalty(obs):
    """Penalty when one day dominates the observed history.

    Largest observed day's share of the sum of observed days: above 0.50
    costs 0.25, 0.35 to 0.50 costs 0.10. Skipped entirely for a genuine
    three-day climb: the peak (last occurrence) is within the last 2 days
    and the two days before it are each at least 0.4x the day after them.
    A zero history has no spike.
    """
    n_obs = len(obs)
    total_obs = sum(obs)
    if not n_obs or total_obs <= 0.0:
        return 0.0
    peak = max(obs)
    share = peak / total_obs
    if share > 0.50:
        penalty = 0.25
    elif share >= 0.35:
        penalty = 0.10
    else:
        return 0.0
    idx = n_obs - 1 - obs[::-1].index(peak)
    if idx >= 2 and idx >= n_obs - 2:
        if obs[idx - 1] >= 0.4 * peak and obs[idx - 2] >= 0.4 * obs[idx - 1]:
            return 0.0
    return penalty


def decay_penalty(obs):
    """Penalty when the last days have faded from the recent peak.

    Mean of the last 2 observed days divided by the highest of the last 7:
    below 0.50 costs 0.30, 0.50 to 0.70 costs 0.10. A zero peak means no
    penalty (there is nothing to fall from).
    """
    if not obs:
        return 0.0
    peak7 = max(obs[-7:])
    if peak7 <= 0.0:
        return 0.0
    mean2 = sum(obs[-2:]) / len(obs[-2:])
    ratio = mean2 / peak7
    if ratio < 0.50:
        return 0.30
    if ratio < 0.70:
        return 0.10
    return 0.0


def score_game(game, favorites, session_min):
    """Score one eligible game; returns its confidence in [0, 1]."""
    visits = game.visits
    obs = game.observed
    n_obs = len(obs)

    # --- recent pace: median of the last 3 observed days ---
    if n_obs:
        recent = median(obs[-3:])
    else:
        recent = 0.0
    game.recent_pace = recent

    # --- pace ratio component (log10 scale) ---
    required = (TARGET_VISITS - visits) / FORECAST_DAYS
    if recent <= 0.0 or required <= 0.0:
        ratio_part = 0.0
    else:
        ratio_part = clamp((math.log10(recent / required) + 1.5) / 2.0, 0.0, 1.0)

    # --- trend: robust slope + rise share over the last 7 observed days ---
    window = obs[-7:]
    n_win = len(window)
    slope = robust_slope(window)
    game.robust_slope = slope
    slope_part = clamp((slope + 0.1) / 0.6, 0.0, 1.0)
    if n_win < 2:
        rise_part = 0.5
    else:
        rises = sum(1 for k in range(1, n_win) if window[k] > window[k - 1])
        share = rises / (n_win - 1)
        rise_part = clamp((share - 0.2) / 0.6, 0.0, 1.0)
    trend = 0.65 * slope_part + 0.35 * rise_part

    # --- projection: 30 days compounding the recent pace at the clamped
    # robust slope, halving every 7 days, each day capped at 25x recent ---
    projection_part = projection_component(visits, recent, slope)

    # --- acceleration versus the game's own lifetime pace ---
    if game.age is not None and game.age >= 1:
        lifetime = visits / game.age
    else:
        lifetime = visits / 14.0
    if recent <= 0.0 or lifetime <= 0.0:
        accel = 0.0
    else:
        accel = clamp((math.log2(recent / lifetime) + 1.0) / 3.0, 0.0, 1.0)

    # --- quality: favorites per 1,000 visits and session length ---
    if favorites is None or visits <= 0.0:
        fav_part = 0.5
    else:
        per_thousand = clamp(favorites / visits * 1000.0, 20.0, 100.0)
        fav_part = (per_thousand - 20.0) / 80.0
    if session_min is None:
        sess_part = 0.5
    else:
        sess_part = (clamp(session_min, 8.0, 20.0) - 8.0) / 12.0
    quality = (fav_part + sess_part) / 2.0

    # --- data confidence ---
    confidence_data = 1.0
    if game.age is not None and game.age >= 14 and game.daily_total > visits:
        confidence_data *= 0.7
    if game.age is not None and game.age < 7:
        confidence_data *= 0.8

    # --- spike and decay penalties (subtractions, before the final clamp) ---
    spike = spike_penalty(obs)
    decay = decay_penalty(obs)

    # --- combine ---
    pace_projection = (ratio_part + projection_part) / 2.0
    score = (0.45 * pace_projection
             + 0.25 * trend
             + 0.10 * accel
             + 0.10 * quality
             + 0.10 * confidence_data
             - spike
             - decay)
    return clamp(score, 0.0, 1.0)


def rank_games(snapshot):
    """Score every eligible game and return (sorted games, drift).

    Sorted by confidence desc, recent pace desc, total visits asc, id asc.
    Drift is the established games' (visits >= 25,000) last-3-days sum
    divided by their first-3-days sum; 1.0 when there are none.
    """
    raw_games = snapshot.get("games")
    if not isinstance(raw_games, list):
        raw_games = []

    seen_ids = set()
    eligible = []
    est_first3 = 0.0
    est_last3 = 0.0
    est_count = 0

    for entry in raw_games:
        if not isinstance(entry, dict):
            continue
        gid = entry.get("id")
        if not isinstance(gid, str) or not gid:
            continue
        if gid in seen_ids:
            continue
        seen_ids.add(gid)

        visits = known_number(entry.get("visits"))
        if visits is None:
            continue  # unknown total: cannot be proven eligible

        daily = clean_daily(entry.get("daily_visits"))

        if visits >= ELIGIBLE_MAX:
            est_first3 += sum(daily[:3])
            est_last3 += sum(daily[-3:])
            est_count += 1
            continue

        age_num = known_number(entry.get("days_since_release"))
        age = int(age_num) if age_num is not None else None
        obs = observed_days(daily, age)
        game = Game(gid, visits, age, obs, sum(daily))
        favorites = known_number(entry.get("favorites"))
        session_min = known_number(entry.get("avg_session_min"))
        game.confidence = score_game(game, favorites, session_min)
        eligible.append(game)

    if est_count and est_first3 > 0.0:
        drift = est_last3 / est_first3
    else:
        drift = 1.0

    eligible.sort(key=lambda g: (-g.confidence, -g.recent_pace, g.visits, g.gid))
    return eligible, drift


def select_picks(ranked, drift):
    """Choose the output list from the ranked games, by platform drift."""
    if drift < 0.95:
        return []
    if drift <= 1.15:
        # Quiet/normal-looking week: threshold 0.55, at most 4, never
        # fewer than the top 2.
        picks = [g for g in ranked if g.confidence >= 0.55][:4]
        if len(picks) < 2:
            picks = ranked[:2]
        return picks
    if drift <= 1.35:
        # Middle bucket: threshold 0.50, at most 8; top 3 if none
        # reaches it; fill to 10 when 8 or more reach it.
        above = [g for g in ranked if g.confidence >= 0.50]
        if not above:
            return ranked[:3]
        if len(above) >= 8:
            return ranked[:10]
        return above[:8]
    # Viral-looking week: threshold 0.45, at most 10; top 3 if none.
    picks = [g for g in ranked if g.confidence >= 0.45][:10]
    if not picks:
        return ranked[:3]
    return picks


def solve(snapshot):
    """Return the answer dict for one parsed snapshot."""
    ranked, drift = rank_games(snapshot)
    picks = select_picks(ranked, drift)
    return {"ranked": [g.gid for g in picks]}


def run_single(input_path, output_path):
    """Read one snapshot file, write one answer file. Returns exit code."""
    try:
        with open(input_path, "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
    except (OSError, ValueError) as exc:
        print("error: cannot read %s: %s" % (input_path, exc), file=sys.stderr)
        return 1
    if not isinstance(snapshot, dict):
        print("error: %s: snapshot is not a JSON object" % input_path,
              file=sys.stderr)
        return 1
    answer = solve(snapshot)
    try:
        with open(output_path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(answer) + "\n")
    except OSError as exc:
        print("error: cannot write %s: %s" % (output_path, exc), file=sys.stderr)
        return 1
    return 0


def run_batch():
    """Batch mode: every *.in in the input dir -> matching *.out."""
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = sorted(os.listdir(input_dir))
    except OSError as exc:
        print("error: cannot list %s: %s" % (input_dir, exc), file=sys.stderr)
        return 1
    try:
        os.makedirs(output_dir, exist_ok=True)
    except OSError as exc:
        print("error: cannot create %s: %s" % (output_dir, exc), file=sys.stderr)
        return 1
    failed = False
    for name in names:
        if not name.endswith(".in"):
            continue
        in_path = os.path.join(input_dir, name)
        out_path = os.path.join(output_dir, name[:-3] + ".out")
        if run_single(in_path, out_path) != 0:
            failed = True
    return 1 if failed else 0


def main(argv):
    if len(argv) == 3:
        return run_single(argv[1], argv[2])
    if len(argv) == 1:
        return run_batch()
    print("usage: python3 main.py <input> <answer>", file=sys.stderr)
    print("   or: python3 main.py  (batch mode)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
