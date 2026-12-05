"""Undervisited Radar: rank the next Roblox breakout.

Reads every ``*.in`` snapshot in ``MAKEFUN_INPUT_DIR`` (default ``/input``)
and writes ``<snapshot>.out`` files containing ``{"ranked": [...]}`` into
``MAKEFUN_OUTPUT_DIR`` (default ``/output``).

Method, in short:

* Decide whether the week is a "nothing breaks out" week by looking at the
  recent trend of already-established games.  If their median log-slope is
  strongly negative, emit an empty shortlist.
* For each small game, cut its daily series at the first one-day spike
  (a day more than four times both the previous day and the median of the
  preceding positive days), because a spike is not organic growth.
* Fit a log-linear trend to the cleaned series, shrink it by a confidence
  factor based on how many positive days support it, adjust it with the
  favourite rate and the average session length, and project thirty days
  of visits as a geometric series.
* Score each candidate by the projected visits relative to the distance
  to the 100,000-visit breakout line, plus an engagement bonus, with a
  penalty for games whose series contained a spike.

Only the Python standard library is used, and the program is fully
deterministic: no randomness, no clock, no network.
"""

import json
import math
import os
import sys
from pathlib import Path

BREAKOUT_VISITS = 100_000
CANDIDATE_VISIT_CAP = 25_000
MAX_PICKS = 10
MIN_PICKS = 3
SCORE_THRESHOLD = 1.1
QUIET_WEEK_SLOPE = -0.017
PROJECTION_DAYS = 30


def median(values):
    """Median of a non-empty sequence of numbers."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def log_slope(series):
    """Least-squares slope of log(value) against day index.

    Only strictly positive days take part in the regression; their day
    index (position in the series) is used as the x coordinate so gaps
    left by zero days still count as elapsed time.

    Returns ``(slope, positive_day_count)``.  The slope is 0.0 when fewer
    than two positive days are available.
    """
    points = [(i, math.log(v)) for i, v in enumerate(series) if v > 0]
    n = len(points)
    if n < 2:
        return 0.0, n
    mean_x = sum(p[0] for p in points) / n
    mean_y = sum(p[1] for p in points) / n
    sxx = sum((p[0] - mean_x) ** 2 for p in points)
    if sxx == 0.0:
        return 0.0, n
    sxy = sum((p[0] - mean_x) * (p[1] - mean_y) for p in points)
    return sxy / sxx, n


def is_quiet_week(games):
    """True when established games are collectively sliding downhill.

    Established games are those at or above the candidate cap whose daily
    series never touches zero.  If their median log-slope falls below the
    quiet-week threshold, no breakout is expected this week.
    """
    slopes = []
    for game in games:
        daily = game.get("daily_visits") or []
        if game.get("visits", 0) < CANDIDATE_VISIT_CAP:
            continue
        if not daily or min(daily) <= 0:
            continue
        slope, _ = log_slope(daily)
        slopes.append(slope)
    week_slope = median(slopes) if slopes else 0.0
    return week_slope < QUIET_WEEK_SLOPE


def truncate_at_spike(series):
    """Cut a daily series at its first spike day.

    A day ``t`` is a spike when at least three positive days precede it,
    its value is more than four times the previous day's value, and it is
    also more than four times the median of the positive values in the
    (up to) eight days before it.  The spike day itself is dropped.

    Returns ``(cleaned_series, spike_found)``.
    """
    for t in range(1, len(series)):
        prior_positive = [v for v in series[:t] if v > 0]
        if len(prior_positive) < 3:
            continue
        window = [v for v in series[max(0, t - 8):t] if v > 0]
        if not window:
            continue
        if series[t] > 4 * series[t - 1] and series[t] > 4 * median(window):
            return series[:t], True
    return list(series), False


def engagement_ratio(game):
    """Favourites per visit, 0.0 when the game has no visits recorded."""
    visits = game.get("visits", 0)
    if not visits:
        return 0.0
    return game.get("favorites", 0) / visits


def project_future(game, cleaned):
    """Project the next thirty days of visits from the cleaned series."""
    slope, n_positive = log_slope(cleaned)
    confidence = n_positive / (n_positive + 3) if n_positive else 0.0

    if cleaned:
        last_day = cleaned[-1]
        recent3 = cleaned[-3:]
        recent7 = cleaned[-7:]
        base = (
            0.4 * last_day
            + 0.4 * (sum(recent3) / len(recent3))
            + 0.2 * (sum(recent7) / len(recent7))
        )
    else:
        base = 0.0

    ratio = engagement_ratio(game)
    session = game.get("avg_session_min", 0.0)
    rate = (
        slope * 1.1 * confidence
        + (ratio - 0.05) * 0.5
        + (session - 14) * 0.002
    )
    rate = max(-0.04, min(0.22, rate))

    if abs(rate) < 1e-12:
        return base * PROJECTION_DAYS
    growth = 1.0 + rate
    return base * ((growth ** PROJECTION_DAYS - 1.0) / rate)


def score_game(game):
    """Score one candidate game; higher means more likely to break out."""
    daily = list(game.get("daily_visits") or [])
    cleaned, spiked = truncate_at_spike(daily)
    future = project_future(game, cleaned)

    visits = game.get("visits", 0)
    ratio = engagement_ratio(game)
    session = game.get("avg_session_min", 0.0)

    score = (
        math.log1p(future)
        - math.log(BREAKOUT_VISITS - visits)
        + 0.3 * ((ratio - 0.05) * 10 + (session - 14) / 15)
    )
    if spiked:
        score -= 1.0
    return score


def rank_snapshot(snapshot):
    """Return the ranked shortlist of game ids for one snapshot."""
    games = snapshot.get("games") or []
    if is_quiet_week(games):
        return []

    scored = []
    for game in games:
        if game.get("visits", 0) >= CANDIDATE_VISIT_CAP:
            continue
        game_id = str(game.get("id"))
        scored.append((game_id, score_game(game)))

    # Highest score first; ties broken by ascending id for determinism.
    scored.sort(key=lambda item: (-item[1], item[0]))

    picked = [game_id for game_id, score in scored if score > SCORE_THRESHOLD]
    picked = picked[:MAX_PICKS]
    if len(picked) < MIN_PICKS:
        picked = [game_id for game_id, _ in scored[:MIN_PICKS]]
    return picked


def main():
    input_dir = Path(os.environ.get("MAKEFUN_INPUT_DIR", "/input"))
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    output_dir.mkdir(parents=True, exist_ok=True)

    if not input_dir.is_dir():
        return 0

    for in_path in sorted(input_dir.glob("*.in")):
        snapshot = json.loads(in_path.read_text(encoding="utf-8"))
        ranked = rank_snapshot(snapshot)
        out_path = output_dir / (in_path.stem + ".out")
        out_path.write_text(
            json.dumps({"ranked": ranked}) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
