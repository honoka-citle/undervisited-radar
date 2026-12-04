"""Rank the next Roblox breakout from a single snapshot.

Usage: the program is run once per snapshot.  It reads every ``*.in``
file from the directory named by ``MAKEFUN_INPUT_DIR`` (default
``/input``) and writes one ``*.out`` file per input into the directory
named by ``MAKEFUN_OUTPUT_DIR`` (default ``/output``).  Each output is
``{"ranked": [...]}`` with at most ten game ids, all of them belonging
to games with fewer than 25,000 visits.

How the ranking is made:

1.  First decide what kind of week the snapshot comes from.  For the
    established games (25,000 visits or more, with a positive count on
    every one of the recorded days) fit a straight line to the log of
    their daily visits and take the median slope.  When that median is
    below -0.017 the platform is sliding and nothing breaks out, so
    the answer is the empty list.

2.  Then clean each candidate's daily series.  A day that is more than
    four times the previous day, and also more than four times the
    median of the positive days in the eight days before it (with at
    least three positive days already seen), is a one-day spike: the
    series is cut off just before it, and the game is marked as
    spiked.

3.  Project the cleaned series forward.  A log-linear fit gives a
    slope; how much of that slope is trusted depends on how many
    positive days back it.  The favorites share and the average
    session length nudge the resulting daily rate, which is clamped to
    [-0.04, 0.22].  Compounding that rate for thirty days from a
    recent level (a blend of the last day, the last three days and
    the last seven days) estimates the visits still to come.

4.  Score each game by how far that projection overshoots the visits
    it still needs to reach 100,000, plus a small staying-power bonus
    and a penalty when its series was cut at a spike.  Keep the games
    scoring above 1.1, best first (ties by ascending id), at most ten;
    if that leaves fewer than three, fall back to the best three
    candidates (or all of them, when there are fewer).

Standard library only; no randomness, no clock, no network, so two
runs on the same input produce byte-identical outputs.
"""

import json
import math
import os
import statistics
import sys

IN_DIR = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

ELIGIBLE_MAX = 25000
TARGET_VISITS = 100000
DAYS_AHEAD = 30

DEAD_WEEK = -0.017
MIN_SCORE = 1.1
TOP_N = 10
FALLBACK_N = 3

LOW_RATE = -0.04
HIGH_RATE = 0.22


def fit_log_line(series):
    """Slope of log(daily) against day number, over positive days only.

    Returns ``(slope, positive_day_count)``.  A series with fewer than
    two positive days has no usable trend, so its slope is zero.
    """
    xs = []
    ys = []
    for day, count in enumerate(series):
        if count > 0:
            xs.append(day)
            ys.append(math.log(count))
    n = len(xs)
    if n < 2:
        return 0.0, n
    x_bar = sum(xs) / n
    y_bar = sum(ys) / n
    denom = sum((x - x_bar) ** 2 for x in xs)
    if denom == 0:
        return 0.0, n
    numer = sum((x - x_bar) * (y - y_bar) for x, y in zip(xs, ys))
    return numer / denom, n


def trim_spike(series):
    """Cut a daily series at its first spike day, if it has one.

    Returns ``(kept_series, had_spike)``.  A spike day needs three
    positive days before it, must beat four times the day before it,
    and must beat four times the median of the positive counts in the
    eight days leading up to it.
    """
    positives_seen = 0
    for t in range(len(series)):
        today = series[t]
        if positives_seen >= 3 and t > 0:
            window = [v for v in series[max(0, t - 8):t] if v > 0]
            if window:
                middle = statistics.median(window)
                if today > 4 * series[t - 1] and today > 4 * middle:
                    return series[:t], True
        if today > 0:
            positives_seen += 1
    return list(series), False


def established_median_slope(games):
    """Median log-slope of the established games, or 0.0 if there are none."""
    slopes = []
    for game in games:
        if game.get("visits", 0) < ELIGIBLE_MAX:
            continue
        daily = game.get("daily_visits") or []
        if daily and min(daily) > 0:
            slope, _n = fit_log_line(daily)
            slopes.append(slope)
    return statistics.median(slopes) if slopes else 0.0


def score_game(game):
    """Forecast score for one game, or None if it cannot be scored."""
    daily = game.get("daily_visits") or []
    if not daily:
        return None
    kept, had_spike = trim_spike(daily)
    if not kept:
        return None

    visits = game.get("visits", 0)
    fav_share = game.get("favorites", 0) / visits if visits else 0.0
    session_min = game.get("avg_session_min", 0.0)

    last3 = kept[-3:]
    last7 = kept[-7:]
    recent = (0.4 * kept[-1]
              + 0.4 * (sum(last3) / len(last3))
              + 0.2 * (sum(last7) / len(last7)))

    slope, n_pos = fit_log_line(kept)
    confidence = n_pos / (n_pos + 3)
    rate = (slope * 1.1 * confidence
            + (fav_share - 0.05) * 0.5
            + (session_min - 14.0) * 0.002)
    rate = min(HIGH_RATE, max(LOW_RATE, rate))

    if abs(rate) < 1e-9:
        future = recent * DAYS_AHEAD
    else:
        future = recent * ((1.0 + rate) ** DAYS_AHEAD - 1.0) / rate

    still_needed = TARGET_VISITS - visits
    if still_needed <= 0:
        return None
    score = math.log1p(future) - math.log(still_needed)
    score += 0.3 * ((fav_share - 0.05) * 10.0
                    + (session_min - 14.0) / 15.0)
    if had_spike:
        score -= 1.0
    return score


def rank_games(games):
    """Ranked shortlist of eligible game ids for one snapshot."""
    if established_median_slope(games) < DEAD_WEEK:
        return []
    scored = []
    for game in games:
        if game.get("visits", 0) >= ELIGIBLE_MAX:
            continue
        value = score_game(game)
        if value is not None:
            scored.append((value, str(game.get("id"))))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    picks = [gid for value, gid in scored if value > MIN_SCORE][:TOP_N]
    if len(picks) < FALLBACK_N:
        picks = [gid for _value, gid in scored[:FALLBACK_N]]
    return picks


def run():
    os.makedirs(OUT_DIR, exist_ok=True)
    try:
        filenames = sorted(os.listdir(IN_DIR))
    except OSError:
        filenames = []
    for name in filenames:
        if not name.endswith(".in"):
            continue
        in_path = os.path.join(IN_DIR, name)
        if not os.path.isfile(in_path):
            continue
        with open(in_path, "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_games(snapshot.get("games") or [])
        out_path = os.path.join(OUT_DIR, name[:-3] + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(run())
