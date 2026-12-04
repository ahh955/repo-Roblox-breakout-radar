"""Deterministic, file-based Roblox breakout shortlist."""
import json
import math
import os
from pathlib import Path
import statistics
import sys

PSEUDO = 15.0


def history(game):
    days = game['daily_visits'][-min(14, game['days_since_release']):]
    total = sum(days)
    scale = min(1.0, game['visits'] / total) if total else 1.0
    return [x * scale for x in days]


def weekly_rate(days):
    return math.log((sum(days[-7:]) + PSEUDO) /
                    (sum(days[-14:-7]) + PSEUDO)) / 7


def growth(days):
    n = len(days)
    if n < 2:
        return 0.0
    if n >= 14:
        return weekly_rate(days)
    middle = n // 2
    prior = PSEUDO * (14 / n) ** 2
    before = sum(days[:middle]) / middle
    after = sum(days[middle:]) / (n - middle)
    return math.log((after + prior) / (before + prior)) / (n / 2) * n / 14


def qualities(games):
    raw = [(g['favorites'] + 10) / (g['visits'] + 200) *
           g['avg_session_min'] for g in games]
    if not raw:
        return []
    low, high = min(raw), max(raw)
    bins = [min(199, int(199 * (x - low) / (high - low)))
            if high > low else 0 for x in raw]
    counts = [0] * 200
    for b in bins:
        counts[b] += 1
    cumulative = [0]
    for count in counts:
        cumulative.append(cumulative[-1] + count)
    return [0.8 + 0.45 * (cumulative[b] + counts[b] / 2) / len(raw)
            for b in bins]


def forecast(game, days, quality):
    recent = days[-7:]
    level = min(statistics.mean(days[-3:]), 2 * statistics.median(recent))
    persistence = min(1.0, statistics.mean(days[-3:]) / max(recent)) if max(recent) else 0.0
    total = sum(recent)
    baseline = 1 / len(recent)
    concentration = ((max(recent) / total - baseline) / (1 - baseline)
                     if total and len(recent) > 1 else 0.0)
    consistency = (sum(b >= a for a, b in zip(days, days[1:])) /
                   (len(days) - 1) if len(days) > 1 else 0.0)
    rate = max(-0.15, min(0.30, 0.65 * growth(days)))
    spike = any(b + PSEUDO > 3 * (a + PSEUDO)
                for a, b in zip(days, days[1:]))
    if spike or persistence < 0.6:
        rate = min(rate, 0.0)
    projected = (level * math.exp(rate) * math.expm1(30 * rate) /
                 math.expm1(rate) if abs(rate) > 1e-10 else 30 * level)
    ratio = projected / (100000 - game['visits'])
    if ratio <= 0:
        return 0.0, ratio
    logit = (-0.5 + math.log(ratio) + 0.6 * persistence +
             0.4 * concentration + 0.3 * consistency + 0.25 * quality)
    return 1 / (1 + math.exp(-logit)), ratio


def rank(snapshot):
    games = snapshot['games']
    if not games:
        return []
    histories = [history(g) for g in games]
    drift = math.fsum(max(-0.04, min(0.04, growth(d)))
        for d in histories) / len(games)
    if drift < -0.008:
        return []
    candidates = []
    for game, days, quality in zip(games, histories, qualities(games)):
        if game['visits'] >= 25000 or not days:
            continue
        probability, ratio = forecast(game, days, quality)
        if ratio >= 0.85 and probability >= 0.35:
            candidates.append((probability, ratio, game['id']))
    candidates.sort(key=lambda row: (-row[0], -row[1], row[2]))
    if math.fsum(row[0] for row in candidates) < 0.5:
        return []
    cap = min(10, max(3, math.ceil(1.3 * math.fsum(
        row[0] for row in candidates[:10])) + 1))
    return [row[2] for row in candidates[:cap]]


def reject_constant(value):
    raise ValueError(f'non-JSON numeric constant: {value}')


def run(source, destination):
    with source.open(encoding='utf-8') as handle:
        snapshot = json.load(handle, parse_constant=reject_constant)
    result = rank(snapshot)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps({'ranked': result}, separators=(',', ':')),
                           encoding='utf-8')


def main():
    if len(sys.argv) == 3:
        run(Path(sys.argv[1]), Path(sys.argv[2]))
    else:
        output = Path(os.environ.get('MAKEFUN_OUTPUT_DIR', '/output'))
        for source in sorted(Path(os.environ.get('MAKEFUN_INPUT_DIR', '/input')).glob('*.in')):
            run(source, output / (source.stem + '.out'))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f'input error: {error}', file=sys.stderr)
        sys.exit(1)
