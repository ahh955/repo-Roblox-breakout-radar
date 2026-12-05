"""Breakout Forecaster v3. MIT licensed; deterministic, standard-library only."""

import heapq
import json
import math
import os
from pathlib import Path
import statistics
import sys


def number(value):
    """Return a finite nonnegative number, or None for unknown data."""
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


def clamp(value, lower=0.0, upper=1.0):
    return max(lower, min(upper, value))


def history(game):
    raw = game.get('daily_visits')
    if not isinstance(raw, list):
        return [0.0] * 14
    return [number(value) or 0.0 for value in raw[-14:]]


def log_slope(window):
    """Least-squares daily slope, using only the observed window."""
    center = (len(window) - 1) / 2
    denominator = sum((index - center) ** 2 for index in range(len(window)))
    if not denominator:
        return 0.0
    return sum((index - center) * math.log1p(value)
               for index, value in enumerate(window)) / denominator


def score_game(game, visits, daily):
    age = number(game.get('days_since_release'))
    # Unknown age supplies no evidence of a short release window.
    age = age if age is not None and age > 0 else 14.0
    observed = daily[-min(14, int(age)):] if int(age) > 0 else []
    recent = statistics.median(observed[-3:]) if observed else 0.0
    window = observed[-7:]
    count = len(window)
    slope = log_slope(window)
    up_share = (sum(right > left for left, right in zip(window, window[1:]))
                / (count - 1) if count > 1 else 0.0)
    trend = (0.65 * ((clamp(slope, -0.1, 0.5) + 0.1) / 0.6)
             + 0.35 * clamp((up_share - 0.2) / 0.6))
    required = (100000 - visits) / 30
    ratio_part = (clamp((math.log10(recent / required) + 1.5) / 2)
                  if recent > 0 else 0.0)
    total_history = sum(observed)
    spike = max(observed, default=0.0) / total_history if total_history else 0.0
    spike_penalty = 0.25 if spike > 0.50 else 0.10 if spike >= 0.35 else 0.0
    # Tied maxima use the most recent observed day as the peak.
    peak_index = max(range(len(observed)),
                     key=lambda index: (observed[index], index), default=-1)
    if (peak_index >= 2 and peak_index >= len(observed) - 2
            and observed[peak_index - 1] >= 0.4 * observed[peak_index]
            and observed[peak_index - 2] >= 0.4 * observed[peak_index - 1]):
        spike_penalty = 0.0
    peak = max(window, default=0.0)
    decay = statistics.mean(observed[-2:]) / peak if peak else 1.0
    decay_penalty = 0.30 if decay < 0.50 else 0.10 if decay <= 0.70 else 0.0
    baseline = visits / age
    if recent > 0 and baseline > 0:
        acceleration = (clamp(math.log2(recent / baseline), -1, 2) + 1) / 3
    elif recent > 0:
        acceleration = 1.0
    else:
        acceleration = 0.0
    favorites = number(game.get('favorites'))
    session = number(game.get('avg_session_min'))
    favorite_part = (0.5 if favorites is None else
                     (clamp(favorites / visits * 1000 if visits else 0, 20, 100) - 20) / 80)
    session_part = 0.5 if session is None else (clamp(session, 8, 20) - 8) / 12
    quality = (favorite_part + session_part) / 2
    growth = clamp(slope, -0.05, 0.30)
    projected = visits
    pace = recent
    for day in range(30):
        pace = min(25 * recent, pace * (1 + growth * 2 ** (-day / 7)))
        projected += pace
    projection_part = clamp(projected / 200000)
    data_confidence = 1.0
    if sum(daily) > visits:
        data_confidence *= 0.7
    if age < 7:
        data_confidence *= 0.8
    confidence = clamp(0.45 * (ratio_part + projection_part) / 2
                       + 0.25 * trend + 0.10 * acceleration
                       + 0.10 * quality + 0.10 * data_confidence
                       - spike_penalty - decay_penalty)
    return confidence, recent


def forecast(snapshot):
    games = snapshot.get('games', []) if isinstance(snapshot, dict) else []
    if not isinstance(games, list):
        games = []
    seen = set()
    candidates = []
    first = last = 0.0
    for game in games:
        if not isinstance(game, dict):
            continue
        identifier = game.get('id')
        if not isinstance(identifier, str) or identifier in seen:
            continue
        seen.add(identifier)
        visits = number(game.get('visits'))
        if visits is None:
            continue
        daily = history(game)
        if visits >= 25000:
            first += sum(daily[:3])
            last += sum(daily[-3:])
            continue
        confidence, recent = score_game(game, visits, daily)
        candidates.append((-confidence, -recent, visits, identifier))
    # No established baseline is neutral; zero-to-positive drift is unbounded.
    drift = last / first if first else (math.inf if last else 1.0)
    if drift < 0.95:
        return {'ranked': []}
    if drift <= 1.15:
        threshold, cap, fallback = 0.55, 4, 2
    elif drift <= 1.35:
        threshold, cap, fallback = 0.50, 8, 3
    else:
        threshold, cap, fallback = 0.45, 10, 3
    best = heapq.nsmallest(10, candidates)
    qualifying = [item for item in best if -item[0] >= threshold]
    selected = qualifying[:cap]
    if drift <= 1.15 and len(selected) < 2:
        selected = best[:2]
    elif 1.15 < drift <= 1.35 and len(qualifying) >= 8:
        selected = best[:10]
    elif not selected:
        selected = best[:fallback]
    return {'ranked': [item[3] for item in selected]}


def run_file(source, destination):
    content = source.read_text(encoding='utf-8-sig')
    snapshot = json.loads(content) if content.strip() else {}
    answer = forecast(snapshot)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(answer, separators=(',', ':')) + '\n', encoding='utf-8')


def main():
    if len(sys.argv) == 3:
        run_file(Path(sys.argv[1]), Path(sys.argv[2]))
    elif len(sys.argv) == 1:
        input_dir = Path(os.environ.get('MAKEFUN_INPUT_DIR', '/input'))
        output_dir = Path(os.environ.get('MAKEFUN_OUTPUT_DIR', '/output'))
        for source in sorted(input_dir.glob('*.in')):
            run_file(source, output_dir / (source.stem + '.out'))
    else:
        raise ValueError('usage: python3 main.py [input-path output-path]')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError) as error:
        print(f'Breakout Forecaster v3: {error}', file=sys.stderr)
        sys.exit(1)
