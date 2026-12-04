"""Undervisited Radar entry.

For every snapshot file in the input directory this program ranks the
games that are still under 25,000 visits and writes the ten it judges
most likely to reach 100,000 visits during the following 30 days.

The ranking is built in four steps:

* Look at the established games first.  If their daily counts are
  sliding downhill as a group, the snapshot comes from a week in which
  nothing breaks out, so the answer for that snapshot is empty.
* Drop one-day spikes.  A day that suddenly quadruples both the day
  before it and the typical day leading into it is treated as a blip:
  the series is cut there and only the part before the spike is used.
* Project each remaining game forward.  A log-linear trend over its
  cleaned daily counts, discounted by how many real observations back
  it and adjusted a little by its favorites share and session length,
  becomes a daily growth rate.  Compounding that rate for 30 days,
  starting from a blend of the most recent levels, estimates the
  visits still to come.
* Rank by how comfortably that projection covers the visits a game
  still needs, with a small bonus for staying power and a penalty for
  games whose series had to be cut at a spike.

Only the Python standard library is used, and the program is fully
deterministic: no randomness, no clock reads, no network access.
"""

import json
import math
import os
import statistics
import sys

# Directory contract: the grader mounts one snapshot per run, but the
# local practice kit ships many, so every *.in file is handled.
INPUT_DIR = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
OUTPUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

VISIT_LIMIT = 25000      # games at or above this are not eligible
VISIT_TARGET = 100000    # the breakout line a game has to reach
FORECAST_DAYS = 30       # how far past the snapshot we project

DOWN_WEEK_MEDIAN = -0.017  # established-game slope below this: no picks
PICK_THRESHOLD = 1.1       # score a game must beat to be listed
FEWEST_PICKS = 3           # ...unless that yields fewer than this many
MOST_PICKS = 10            # the answer format never allows more

RATE_MIN = -0.04
RATE_MAX = 0.22


def log_trend(values):
    """Least-squares slope of log(value) versus day position.

    Only days with a positive count take part in the fit, but they keep
    their original positions on the time axis.  Returns the slope along
    with the number of positive days that supported it.
    """
    pts = [(pos, math.log(v)) for pos, v in enumerate(values) if v > 0]
    count = len(pts)
    if count < 2:
        return 0.0, count
    mean_x = sum(p[0] for p in pts) / count
    mean_y = sum(p[1] for p in pts) / count
    sxx = sum((p[0] - mean_x) ** 2 for p in pts)
    if sxx == 0.0:
        return 0.0, count
    sxy = sum((p[0] - mean_x) * (p[1] - mean_y) for p in pts)
    return sxy / sxx, count


def cut_spike(daily):
    """Return (series, spiked): the series truncated at any spike day.

    Scanning from the start, a day counts as a spike when it is more
    than four times the previous day and also more than four times the
    median of the positive counts in the (up to) eight days before it,
    provided at least three positive days came earlier in the series.
    Everything from the spike day onward is discarded.
    """
    seen_positive = 0
    for t, value in enumerate(daily):
        if t > 0 and seen_positive >= 3:
            before = [v for v in daily[max(0, t - 8):t] if v > 0]
            if before:
                typical = statistics.median(before)
                yesterday = daily[t - 1]
                if value > 4 * yesterday and value > 4 * typical:
                    return daily[:t], True
        if value > 0:
            seen_positive += 1
    return list(daily), False


def platform_drift(games):
    """Median log-trend of the established games in a snapshot.

    Established means at least VISIT_LIMIT visits and a daily series
    whose smallest entry is still positive.  With no such game the
    drift is defined as zero, i.e. a neutral week.
    """
    trends = []
    for game in games:
        if game.get("visits", 0) < VISIT_LIMIT:
            continue
        series = game.get("daily_visits") or []
        if series and min(series) > 0:
            trend, _ = log_trend(series)
            trends.append(trend)
    if not trends:
        return 0.0
    return statistics.median(trends)


def projected_score(game):
    """Score one eligible game, or return None when it cannot be scored."""
    series = game.get("daily_visits") or []
    if not series:
        return None
    cleaned, spiked = cut_spike(series)
    if not cleaned:
        return None

    visits = game.get("visits", 0)
    fav_ratio = (game.get("favorites", 0) / visits) if visits else 0.0
    session = game.get("avg_session_min", 0.0)

    # Recent level: the last day itself, the last three days and the
    # last week, blended 40 / 40 / 20.
    recent3 = cleaned[-3:]
    recent7 = cleaned[-7:]
    level = (0.4 * cleaned[-1]
             + 0.4 * (sum(recent3) / len(recent3))
             + 0.2 * (sum(recent7) / len(recent7)))

    trend, n_positive = log_trend(cleaned)
    trust = n_positive / (n_positive + 3)
    growth = (trend * 1.1 * trust
              + (fav_ratio - 0.05) * 0.5
              + (session - 14.0) * 0.002)
    growth = max(RATE_MIN, min(RATE_MAX, growth))

    # Thirty days of a geometric series whose first term is the recent
    # level and whose ratio is (1 + growth); a (near-)zero rate simply
    # repeats the level every day.
    if abs(growth) < 1e-9:
        coming = level * FORECAST_DAYS
    else:
        coming = level * ((1.0 + growth) ** FORECAST_DAYS - 1.0) / growth

    gap = VISIT_TARGET - visits
    if gap <= 0:
        return None
    value = math.log1p(coming) - math.log(gap)
    value += 0.3 * ((fav_ratio - 0.05) * 10.0 + (session - 14.0) / 15.0)
    if spiked:
        value -= 1.0
    return value


def choose(games):
    """Build the ranked shortlist for one snapshot's games."""
    if platform_drift(games) < DOWN_WEEK_MEDIAN:
        return []

    ranked_pairs = []
    for game in games:
        if game.get("visits", 0) >= VISIT_LIMIT:
            continue
        value = projected_score(game)
        if value is not None:
            ranked_pairs.append((value, str(game.get("id"))))
    # Highest score first; equal scores fall back to ascending id so
    # the output order is stable between runs.
    ranked_pairs.sort(key=lambda pair: (-pair[0], pair[1]))

    chosen = [gid for value, gid in ranked_pairs
              if value > PICK_THRESHOLD][:MOST_PICKS]
    if len(chosen) < FEWEST_PICKS:
        chosen = [gid for _, gid in ranked_pairs[:FEWEST_PICKS]]
    return chosen


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    try:
        entries = sorted(os.listdir(INPUT_DIR))
    except OSError:
        entries = []
    for entry in entries:
        if not entry.endswith(".in"):
            continue
        source = os.path.join(INPUT_DIR, entry)
        if not os.path.isfile(source):
            continue
        with open(source, "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
        answer = {"ranked": choose(snapshot.get("games") or [])}
        target = os.path.join(OUTPUT_DIR, entry[:-len(".in")] + ".out")
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(answer) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
