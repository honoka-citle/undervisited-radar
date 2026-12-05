# Undervisited Radar: Rank the Next Roblox Breakout

An entry for the [Undervisited Radar](https://make.fun) competition on
make.fun ($500 prize pool, free to enter).

- Competition page: https://make.fun — search for "Undervisited Radar: Rank the Next Roblox Breakout"
- Repository: this repository contains the complete entry in a single
  Python file, `main.py`.

## What the program does

Each test is one weekly snapshot of Roblox game records. The program
reads every `*.in` file in `MAKEFUN_INPUT_DIR` (default `/input`) and,
for each one, writes `<snapshot>.out` in `MAKEFUN_OUTPUT_DIR` (default
`/output`) containing `{"ranked": [game_id, ...]}` — at most ten games,
all with fewer than 25,000 visits, ranked most likely to pass 100,000
visits within the next thirty days first.

## Method: spike-cleaned growth forecasting

1. **Quiet-week detection.** Games already at or above 25,000 visits
   whose daily series never touches zero are treated as the week's
   background trend. Their log-scale least-squares slopes are combined
   by median; if that median is strongly negative, the week is judged
   one where nothing breaks out and the shortlist is empty.
2. **Spike removal.** A single viral day is not organic growth. When a
   day jumps to more than four times both the previous day and the
   median of the positive days just before it, the series is cut at
   that point and the game is penalised in scoring.
3. **Growth forecast.** On the cleaned series, a log-linear trend is
   shrunk by a confidence factor that grows with the number of positive
   days, then adjusted by favourite rate and average session length.
   The resulting daily growth rate is clamped to a sane range and the
   next thirty days are projected as a geometric series starting from a
   level blended out of the last day and the recent 3-day and 7-day
   means.
4. **Scoring and selection.** Each candidate under 25,000 visits is
   scored by its projected thirty-day visits relative to its remaining
   distance to 100,000 visits, plus an engagement term (favourite rate
   and session length), minus the spike penalty. Games above the score
   threshold are listed in score order (ties by id), up to ten; if fewer
   than three clear the threshold, the top three candidates are listed
   instead.

The program uses only the Python 3.13 standard library, runs well
within the 2-second-per-test limit, and is fully deterministic — no
randomness, no clock, no network access.

## Verification

Checked against the official checker bundled with the competition kit
over all 13 practice cases (the sponsor example plus twelve practice
snapshots):

- **11 of 13 cases pass**
- **Average score: about 0.71**
- **The example case (ex1) scores a perfect 1.0**

## Usage

```sh
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```

Without the environment variables, the program defaults to reading
`/input` and writing `/output`.
