#!/usr/bin/env python3
"""elo-tracker-cli: keep a local log of your rated chess games and
recompute your Elo after each one using FIDE rules. Standard library only."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

__version__ = "0.1.0"
DEFAULT_DB = os.path.expanduser("~/.elo-tracker.json")

# FIDE dp table (Handbook B.02, 8.1.2): fractional score p -> rating difference dp.
DP_TABLE = {
    100: 800, 99: 677, 98: 589, 97: 538, 96: 501, 95: 470, 94: 444, 93: 422,
    92: 401, 91: 383, 90: 366, 89: 351, 88: 336, 87: 322, 86: 309, 85: 296,
    84: 284, 83: 273, 82: 262, 81: 251, 80: 240, 79: 230, 78: 220, 77: 211,
    76: 202, 75: 193, 74: 184, 73: 175, 72: 166, 71: 158, 70: 149, 69: 141,
    68: 133, 67: 125, 66: 117, 65: 110, 64: 102, 63: 95, 62: 87, 61: 80,
    60: 72, 59: 65, 58: 57, 57: 50, 56: 43, 55: 36, 54: 29, 53: 21, 52: 14,
    51: 7, 50: 0,
}
RESULTS = {"1": 1.0, "w": 1.0, "win": 1.0, "0.5": 0.5, "1/2": 0.5, "d": 0.5,
           "draw": 0.5, "0": 0.0, "l": 0.0, "loss": 0.0}


def expected_score(rating: float, opponent: float) -> float:
    """E = 1 / (1 + 10^((Rb - Ra)/400)), with FIDE's 400-point difference cap."""
    diff = max(-400.0, min(400.0, opponent - rating))
    return 1.0 / (1.0 + 10 ** (diff / 400.0))


def k_factor(rating: float, games_played: int, peak: float,
             birth_year: int | None = None, game_year: int | None = None) -> int:
    """FIDE K-factor.

    K=40: fewer than 30 rated games, or a junior (until the end of the year of
          the 18th birthday) rated under 2300.
    K=10: once the player has reached 2400 (stays 10 afterwards).
    K=20: everyone else.
    """
    if peak >= 2400:
        return 10
    if games_played < 30:
        return 40
    if birth_year is not None and game_year is not None:
        if game_year - birth_year <= 18 and rating < 2300:
            return 40
    return 20


def rating_change(rating: float, opponent: float, score: float, k: int) -> float:
    return k * (score - expected_score(rating, opponent))


def performance_rating(opponents: list[float], score: float) -> float:
    """FIDE tournament performance: average opponent rating + dp(p)."""
    if not opponents:
        raise ValueError("no games")
    n = len(opponents)
    avg = sum(opponents) / n
    p = round(score / n * 100)
    dp = DP_TABLE[p] if p >= 50 else -DP_TABLE[100 - p]
    return avg + dp


def parse_result(text: str) -> float:
    key = text.strip().lower()
    if key not in RESULTS:
        raise ValueError(f"result must be one of 1, 0.5, 0, win, draw, loss (got {text!r})")
    return RESULTS[key]


def replay(db: dict) -> list[dict]:
    """Recompute the full history from the starting rating."""
    rating = float(db["start_rating"])
    played = int(db.get("start_games", 0))
    peak = max(rating, float(db.get("start_peak", rating)))
    rows = []
    for g in sorted(db["games"], key=lambda g: g["date"]):
        year = int(g["date"][:4])
        k = k_factor(rating, played, peak, db.get("birth_year"), year)
        e = expected_score(rating, g["opponent"])
        delta = k * (g["score"] - e)
        before = rating
        rating += delta
        played += 1
        peak = max(peak, rating)
        rows.append({**g, "before": before, "k": k, "expected": e,
                     "change": delta, "after": rating})
    return rows


def load(path: str) -> dict:
    if not os.path.exists(path):
        sys.exit(f"No database at {path}. Run: elo_tracker.py init --rating 1500")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(path: str, db: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(db, fh, indent=2)


def fmt_score(s: float) -> str:
    return {1.0: "1", 0.5: "½", 0.0: "0"}[s]


def cmd_init(args) -> None:
    if os.path.exists(args.db) and not args.force:
        sys.exit(f"{args.db} exists; use --force to overwrite")
    db = {"start_rating": args.rating, "start_games": args.games,
          "start_peak": args.peak or args.rating, "birth_year": args.birth_year,
          "games": []}
    save(args.db, db)
    print(f"Initialised {args.db}: rating {args.rating}, {args.games} prior rated games")


def cmd_add(args) -> None:
    db = load(args.db)
    score = parse_result(args.result)
    db["games"].append({"date": args.date, "opponent": args.opponent,
                        "score": score, "note": args.note or ""})
    save(args.db, db)
    row = [r for r in replay(db) if r["date"] == args.date and r["opponent"] == args.opponent][-1]
    print(f"{args.date} vs {args.opponent:.0f}: {fmt_score(score)}  "
          f"K={row['k']}  E={row['expected']:.3f}  "
          f"{row['change']:+.1f}  ->  {row['after']:.1f}")


def cmd_history(args) -> None:
    rows = replay(load(args.db))
    if not rows:
        print("No games yet.")
        return
    print(f"{'#':>3}  {'date':10}  {'opp':>5}  {'res':>3}  {'K':>2}  {'E':>5}  {'change':>6}  {'rating':>7}")
    for i, r in enumerate(rows, 1):
        print(f"{i:>3}  {r['date']:10}  {r['opponent']:>5.0f}  {fmt_score(r['score']):>3}  "
              f"{r['k']:>2}  {r['expected']:>5.3f}  {r['change']:>+6.1f}  {r['after']:>7.1f}")


def cmd_perf(args) -> None:
    rows = [r for r in replay(load(args.db))
            if (not args.since or r["date"] >= args.since)
            and (not args.until or r["date"] <= args.until)]
    if not rows:
        sys.exit("No games in that range.")
    opps = [r["opponent"] for r in rows]
    score = sum(r["score"] for r in rows)
    avg = sum(opps) / len(opps)
    print(f"Games: {len(rows)}  Score: {score:g}/{len(rows)}  "
          f"Average opponent: {avg:.0f}")
    print(f"Performance rating (FIDE dp table): {performance_rating(opps, score):.0f}")
    print(f"Rating change over these games: {sum(r['change'] for r in rows):+.1f}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="elo_tracker.py", description=__doc__)
    p.add_argument("--db", default=DEFAULT_DB, help=f"JSON file (default {DEFAULT_DB})")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="create a new game log")
    s.add_argument("--rating", type=float, required=True)
    s.add_argument("--games", type=int, default=0, help="rated games already played")
    s.add_argument("--peak", type=float, help="highest rating ever reached")
    s.add_argument("--birth-year", type=int, help="for the junior K=40 rule")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("add", help="record a game")
    s.add_argument("opponent", type=float, help="opponent rating")
    s.add_argument("result", help="1 / 0.5 / 0 (or win / draw / loss)")
    s.add_argument("--date", default=date.today().isoformat())
    s.add_argument("--note")
    s.set_defaults(func=cmd_add)

    s = sub.add_parser("history", help="print the rating history table")
    s.set_defaults(func=cmd_history)

    s = sub.add_parser("perf", help="tournament performance rating")
    s.add_argument("--since", help="YYYY-MM-DD (inclusive)")
    s.add_argument("--until", help="YYYY-MM-DD (inclusive)")
    s.set_defaults(func=cmd_perf)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
