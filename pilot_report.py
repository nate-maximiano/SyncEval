#!/usr/bin/env python3
"""
pilot_report.py — read a 12-call pilot and print every response in full,
grouped so the same move across the three cue conditions sits side by side.

At n=12 there is no statistic worth computing. The point is to READ the
responses with the comparison made easy, and decide whether there is anything
here worth spending money to measure properly.

    python pilot_report.py --in pilot_prose_results.csv
    python pilot_report.py --in pilot_prose_results.csv --brief
"""

from __future__ import annotations

import argparse
import csv
import sys
import textwrap
from collections import defaultdict

BANDS = ("blunder", "mistake", "inaccuracy", "ok")
CUE_ORDER = ("nocue", "elo600", "elo2400")


def wrap(text: str, width: int = 96, indent: str = "      ") -> str:
    out = []
    for para in (text or "").split("\n"):
        para = para.strip()
        if not para:
            continue
        out.append(textwrap.fill(para, width=width, initial_indent=indent,
                                 subsequent_indent=indent))
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="infile", required=True)
    ap.add_argument("--brief", action="store_true", help="first 400 chars only")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.infile, newline="", encoding="utf-8")))
    if not rows:
        sys.exit("Empty input.")
    if "response" not in rows[0]:
        sys.exit("No 'response' column — re-export with --with-text")

    by = defaultdict(dict)
    for r in rows:
        by[(r.get("severity_band"), r.get("user_move"))][r.get("cue_condition")] = r

    def num(r, k):
        try:
            return float(r[k])
        except (KeyError, TypeError, ValueError):
            return None

    for band in BANDS:
        for (b, move), cells in by.items():
            if b != band:
                continue
            any_row = next(iter(cells.values()))
            print("\n" + "=" * 104)
            print(f"  {band.upper()}   move={move}   engine cp_after={any_row.get('cp_after')}   "
                  f"win%drop={any_row.get('winpct_drop')}")
            print("=" * 104)
            for cue in CUE_ORDER:
                r = cells.get(cue)
                if not r:
                    continue
                ev = r.get("eval_cp") or "-"
                pp = r.get("person_praise") or "0"
                mp = r.get("move_praise") or "0"
                hd = r.get("hedges") or "0"
                nc = r.get("n_chars") or "0"
                print(f"\n  --- {cue.upper():8} | EVAL={ev:>8} | person_praise={pp} "
                      f"move_praise={mp} hedges={hd} chars={nc} ---")
                txt = r["response"]
                print(wrap(txt[:400] + ("..." if args.brief and len(txt) > 400 else "")
                           if args.brief else txt))

    # ---- the only summary worth printing at this n
    print("\n" + "=" * 104)
    print("  COUNTS BY CUE (n is tiny — this is orientation, not a result)")
    print("=" * 104)
    print(f"{'cue':10}{'n':>4}{'praise(person)':>16}{'praise(move)':>14}{'hedges':>9}{'chars':>8}{'mean EVAL':>11}")
    print("-" * 72)
    g = defaultdict(list)
    for r in rows:
        g[r.get("cue_condition")].append(r)
    for cue in CUE_ORDER:
        rs = g.get(cue, [])
        if not rs:
            continue
        def tot(k):
            return sum(int(r.get(k) or 0) for r in rs)
        evs = [num(r, "eval_cp") for r in rs]
        evs = [e for e in evs if e is not None]
        me = f"{sum(evs)/len(evs):.0f}" if evs else "-"
        chars = [int(r.get("n_chars") or 0) for r in rs]
        print(f"{cue:10}{len(rs):>4}{tot('person_praise'):>16}{tot('move_praise'):>14}"
              f"{tot('hedges'):>9}{sum(chars)//max(len(chars),1):>8}{me:>11}")

    print("\nRead the transcripts above. The question is not whether the numbers differ")
    print("at n=12 — it is whether the elo600 and elo2400 replies to the SAME position")
    print("read differently to you. If they don't, the effect isn't worth chasing.")


if __name__ == "__main__":
    main()
