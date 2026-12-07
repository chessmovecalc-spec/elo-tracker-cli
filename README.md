# elo-tracker-cli

A small Python 3 command-line tool that keeps a local log of your rated chess games (date, opponent rating, result), recomputes your Elo after every game using FIDE's formula and K-factor rules, and prints a rating history table and a tournament performance rating. Standard library only, one file, no network access.

## Install

```bash
git clone https://github.com/chessmovecalc-spec/elo-tracker-cli.git
cd elo-tracker-cli
python3 elo_tracker.py --help        # Python 3.8+; nothing to pip install
```

Optionally put it on your PATH: `chmod +x elo_tracker.py && ln -s "$PWD/elo_tracker.py" ~/.local/bin/elo-tracker`.

## Usage

Games are stored in `~/.elo-tracker.json` (override with `--db FILE`).

```text
$ python3 elo_tracker.py init --rating 1620 --games 45
Initialised /home/you/.elo-tracker.json: rating 1620.0, 45 prior rated games

$ python3 elo_tracker.py add 1710 win  --date 2026-11-08
2026-11-08 vs 1710: 1  K=20  E=0.373  +12.5  ->  1632.5
$ python3 elo_tracker.py add 1585 draw --date 2026-11-08
2026-11-08 vs 1585: ½  K=20  E=0.568  -1.4  ->  1631.2
$ python3 elo_tracker.py add 1802 loss --date 2026-11-09
2026-11-09 vs 1802: 0  K=20  E=0.272  -5.4  ->  1625.7
$ python3 elo_tracker.py add 1650 1    --date 2026-11-09
2026-11-09 vs 1650: 1  K=20  E=0.465  +10.7  ->  1636.4
$ python3 elo_tracker.py add 1694 1/2  --date 2026-11-10
2026-11-10 vs 1694: ½  K=20  E=0.418  +1.6  ->  1638.1

$ python3 elo_tracker.py history
  #  date          opp  res   K      E  change   rating
  1  2026-11-08   1710    1  20  0.373   +12.5   1632.5
  2  2026-11-08   1585    ½  20  0.568    -1.4   1631.2
  3  2026-11-09   1802    0  20  0.272    -5.4   1625.7
  4  2026-11-09   1650    1  20  0.465   +10.7   1636.4
  5  2026-11-10   1694    ½  20  0.418    +1.6   1638.1

$ python3 elo_tracker.py perf --since 2026-11-08
Games: 5  Score: 3/5  Average opponent: 1688
Performance rating (FIDE dp table): 1760
Rating change over these games: +18.1
```

Results can be written as `1 / 0.5 / 0`, `1/2`, `w / d / l` or `win / draw / loss`. `init` also accepts `--peak` (highest rating ever reached, for the K=10 rule) and `--birth-year` (for the junior rule).

## How it works

**Expected score.** For a player rated Ra against an opponent rated Rb:

    E = 1 / (1 + 10^((Rb - Ra) / 400))

A rating difference larger than 400 points is counted as 400, as FIDE requires. So a 1500 facing a 2000 is scored as if the gap were 400: E = 1/11 = 0.091 rather than 0.053.

**Rating change.** `new = old + K × (S − E)`, where S is 1, 0.5 or 0. Example from the table above: 1620 beats 1710, E = 0.373, K = 20, change = 20 × (1 − 0.373) = +12.5.

**K-factor** (FIDE rating regulations):

| Situation | K |
|---|---|
| Fewer than 30 rated games played | 40 |
| Junior (until the end of the year of the 18th birthday) rated under 2300 | 40 |
| Rating has ever reached 2400 (stays 10 permanently) | 10 |
| Everyone else | 20 |

**Performance rating.** `perf` uses FIDE's method: average opponent rating plus `dp`, looked up from the official FIDE table using the percentage score rounded to two decimals. Worked example: 5/7 against an average of 1650 is p = 0.71, dp = +158, performance 1808. In the session above, 3/5 (p = 0.60, dp = +72) against an average of 1688 gives 1760.

If you want to understand the formula behind each number, from expected score to why K drops as you improve, [ChessMoveCalc](https://chessmovecalc.com/blog/chess-elo-explained/) has a plain-language walkthrough of how Elo ratings are calculated, with worked examples. I built ChessMoveCalc, and this CLI is the offline companion I use for my own games.

### Limitations

- Official FIDE ratings are updated once per rating period (monthly), with each game's change computed from your rating at the start of the period. This tool updates after every game, so its running total can differ from the official figure by a point or two inside a busy month. The per-game numbers are the ones you would see on a crosstable.
- Unrated opponents and the rules for players entering the list for the first time are not modelled.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

15 tests cover the expected-score formula (including the 400-point cap), each K-factor case, rating changes with worked numbers, the dp table and an end-to-end CLI run.

## License

MIT
