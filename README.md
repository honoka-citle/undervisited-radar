# Undervisited Radar — Spike-Cleaned Growth Forecasts

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/honoka-citle/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/honoka-citle/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An entry for the make.fun bounty [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4): a program that reads one snapshot of game records and ranks the new titles under 25,000 visits most likely to pass 100,000 visits within the following 30 days.

## How it works

`main.py` (Python 3.13, standard library only) reads every `/input/<id>.in` snapshot and writes `/output/<id>.out` with a ranked shortlist of at most ten game ids.

- **Week kind first.** The median log-slope of the established games (25,000+ visits) tracks the platform's own drift. When it is clearly negative, the week is one where nothing breaks out, and the program answers with an empty list — the only answer that scores on such a week.
- **Spike cleaning.** A day that jumps more than fourfold over the day before and over the median of the days leading into it is a one-day spike that fades within days. The series is truncated at the spike, so the forecast runs on the game's real trajectory instead of the spike's afterglow — the single biggest correction on the practice snapshots.
- **Growth forecast.** On the cleaned series, a log-linear slope (shrunk by the number of observations behind it) plus a small staying-power term from the favorites share and the average session length gives a capped daily growth rate. Compounding it for 30 days from a recent level estimates the coming month's visits.
- **A short, confident list.** Games are ranked by the log ratio of forecast to still-needed visits. Only games the forecast clears by a wide margin are listed (at least three, at most ten): every extra pick dilutes the score, so the list stops where the evidence stops.

On the kit's twelve practice snapshots the program passes 11 of 13 public examples (including the sponsor's example at a perfect score and all three no-breakout weeks), with a mean score of about 0.71 against the practice bar of 0.4. It is deterministic — no randomness, no clock, no network — and answers a snapshot in well under a tenth of the two-second cap.

## Licence

MIT — see [LICENSE](LICENSE).
