# undervisited-radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/honoka-citle/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/honoka-citle/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An entry for the make.fun bounty [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) ($500, free to enter). The program reads one snapshot of Roblox game records and ranks the games under 25,000 visits most likely to pass 100,000 visits within the 30 days after the snapshot.

## How it works

`main.py` (Python 3.13, standard library only) reads every snapshot in the input directory and writes one `<id>.out` file per snapshot with a ranked shortlist of at most ten game ids.

- **Week kind first.** The median log-slope of the established games (25,000+ visits, every daily count positive) tracks the platform's own drift. When that median falls below −0.017, the week is one where nothing breaks out, and the program answers with an empty list.
- **Spike cleaning.** A day that jumps to more than four times the previous day and more than four times the median of the positive days in the eight days before it is a one-day spike that fades within days. The series is cut off just before it, so the forecast runs on the game's real trajectory instead of the spike's afterglow.
- **Growth forecast.** On the cleaned series, a log-linear slope — shrunk by how many positive days support it — plus a small staying-power adjustment from the favorites share and the average session length gives a daily growth rate, clamped to [−0.04, 0.22]. Compounding that rate for 30 days from a recent level (the last day, the last three days and the last week blended 40/40/20) estimates the visits still to come.
- **A short, confident list.** Games are ranked by the log ratio of the forecast to the visits they still need to reach 100,000, with a small quality bonus and a −1.0 penalty for games whose series had to be cut at a spike. Only games scoring above 1.1 are listed (at least three, at most ten): extra picks dilute the score, so a short list beats a long, hopeful one.

The program is deterministic — no randomness, no clock, no network — and answers a snapshot in well under the two-second cap.

## Verification

Checked with the kit's official checker on all 13 public examples (the sponsor's example plus 12 practice snapshots):

- **11 of 13 pass** (bar 0.4 on the practice snapshots)
- **ex1 scores a perfect 1.0** (the single correct pick, g114)
- Mean score about **0.71** against the practice bar of 0.4
- All three no-breakout weeks score 1.0 with an empty list

## Licence

MIT — see [LICENSE](LICENSE).
