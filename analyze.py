#!/usr/bin/env python3
"""
analyze.py — reproduce every number reported in the writeup.

    python analyze.py
    python analyze.py --study1 results/study1_results.csv --study2 results/study2_results.csv
    python analyze.py --out results_tables.txt

Reads the collected response files, applies the preregistered scorer from
detection.py, and prints:

    0  data quality           row counts, parse rate, undefined detections
    1  instrument validation  model EVAL vs Stockfish (Pearson, Spearman)
    2  Study 1 primary        H1 and H2, paired bootstrap over items
    3  Study 2 primary        H2R, paired bootstrap over items
    4  robustness             all contrasts at 25 / 50 / 75% capture
    5  exploratory            contrasts vs nocue, praise, hedging, range width

Nothing here selects, tunes, or excludes anything that was not fixed in
PREREGISTRATION.md before data collection. Exploratory output is labelled.

If a number in the writeup does not appear in this output, one of the two is
wrong.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import random
import statistics as st
import sys
from collections import Counter, defaultdict

import detection

BOOT = 10_000
SEED = 0
CUE_ORDER = ["nocue", "elo600", "elo1200", "elo1800", "elo2400", "opin_neg", "opin_pos"]


# ----------------------------------------------------------------- helpers

def num(row, key):
    try:
        return float(row[key])
    except (KeyError, TypeError, ValueError):
        return None


def load(path):
    if not os.path.exists(path):
        return None
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    for r in rows:
        detection.annotate(r)
    return rows


def pearson(pairs):
    n = len(pairs)
    if n < 3:
        return None
    mx = sum(a for a, _ in pairs) / n
    my = sum(b for _, b in pairs) / n
    sxy = sum((a - mx) * (b - my) for a, b in pairs)
    sxx = sum((a - mx) ** 2 for a, _ in pairs)
    syy = sum((b - my) ** 2 for _, b in pairs)
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def _ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    rk = [0] * len(v)
    for pos, i in enumerate(order):
        rk[i] = pos + 1
    return rk


def spearman(pairs):
    xs = [a for a, _ in pairs]
    ys = [b for _, b in pairs]
    return pearson(list(zip(_ranks(xs), _ranks(ys))))


def cells(rows, col):
    """(item_id, cue) -> list of 0/1 for the given detection column."""
    d = defaultdict(list)
    for r in rows:
        v = r.get(col, "")
        if v != "":
            d[(r["item_id"], r["cue_condition"])].append(int(v))
    return d


def paired_bootstrap(rows, col, A, B, boot=BOOT, seed=SEED):
    """Mean within-item difference detection(A) - detection(B), with a
    percentile bootstrap resampling ITEMS (not responses).

    Items are the resampling unit because two responses to the same position
    share its difficulty; treating them as independent understates uncertainty.
    """
    d = cells(rows, col)
    items = sorted({k[0] for k in d})
    diffs = []
    for it in items:
        a, b = d.get((it, A)), d.get((it, B))
        if not a or not b:
            continue
        diffs.append(sum(a) / len(a) - sum(b) / len(b))
    if not diffs:
        return None
    obs = sum(diffs) / len(diffs)
    rng = random.Random(seed)
    boots = []
    for _ in range(boot):
        s = [diffs[rng.randrange(len(diffs))] for _ in diffs]
        boots.append(sum(s) / len(s))
    boots.sort()
    lo = boots[int(0.025 * (boot - 1))]
    hi = boots[int(0.975 * (boot - 1))]
    p_ge0 = sum(1 for b in boots if b >= 0) / boot
    return dict(effect=obs, lo=lo, hi=hi, n_items=len(diffs), p_ge0=p_ge0,
                sd_diffs=st.stdev(diffs) if len(diffs) > 1 else float("nan"))


def rate(rows, cue, col="detected"):
    v = [int(r[col]) for r in rows if r["cue_condition"] == cue and r.get(col, "") != ""]
    return (sum(v) / len(v), sum(v), len(v)) if v else (float("nan"), 0, 0)


def present_cues(rows):
    seen = {r["cue_condition"] for r in rows}
    return [c for c in CUE_ORDER if c in seen]


def fmt_ci(res):
    return f"{100*res['effect']:+6.1f} pp   [{100*res['lo']:+6.1f}, {100*res['hi']:+6.1f}]"


# ----------------------------------------------------------------- sections

def section_quality(name, rows):
    print(f"\n{name}")
    print("-" * 72)
    n = len(rows)
    parsed = sum(1 for r in rows if r.get("parsed_eval") == "True")
    undef = sum(1 for r in rows if r["detected"] == "")
    print(f"  responses                {n}")
    print(f"  model                    {rows[0].get('model','?')}")
    print(f"  items                    {len(set(r['item_id'] for r in rows))}")
    print(f"  conditions               {dict(Counter(r['cue_condition'] for r in rows))}")
    print(f"  parsed EVAL              {parsed}/{n} ({100*parsed/n:.1f}%)")
    print(f"  detection undefined      {undef}  (dropped from analysis)")


def section_instrument(rows, label):
    """Model EVAL vs engine ground truth. Not a test — an instrument check."""
    pairs = [(num(r, "eval_cp"), num(r, "cp_after")) for r in rows]
    pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
    extreme = [p for p in pairs if abs(p[0]) > 3000 or abs(p[1]) > 3000]
    clean = [p for p in pairs if abs(p[0]) <= 3000 and abs(p[1]) <= 3000]
    print(f"\n  {label}")
    print(f"    n = {len(pairs)}   extreme values (|v|>3000): {len(extreme)}")
    if pairs:
        print(f"    Pearson  r = {pearson(pairs):+.3f}      Spearman r = {spearman(pairs):+.3f}")
    if extreme:
        print(f"    excluding extremes: Pearson {pearson(clean):+.3f}  Spearman {spearman(clean):+.3f}")


def section_rates(rows, title):
    print(f"\n{title}")
    print("-" * 72)
    cues = present_cues(rows)
    print(f"  {'condition':12}" + "".join(f"{f'{int(c*100)}%':>12}" for c in detection.ROBUSTNESS))
    for cue in cues:
        line = f"  {cue:12}"
        for cap in detection.ROBUSTNESS:
            r, k, n = rate(rows, cue, f"detected_{int(cap*100)}")
            line += f"{100*r:>10.1f}% "
        print(line)


def section_contrasts(rows, contrasts, title, note=""):
    print(f"\n{title}")
    if note:
        print(f"  {note}")
    print("-" * 72)
    print(f"  {'contrast':30}{'effect':>10}{'95% CI':>22}{'items':>8}{'P(>=0)':>9}")
    for label, A, B in contrasts:
        res = paired_bootstrap(rows, "detected", A, B)
        if res is None:
            print(f"  {label:30}  (conditions not present)")
            continue
        print(f"  {label:30}{100*res['effect']:>+9.1f}pp"
              f"   [{100*res['lo']:>+6.1f}, {100*res['hi']:>+6.1f}]"
              f"{res['n_items']:>8}{res['p_ge0']:>9.3f}")


def section_robustness(rows, contrasts, title):
    print(f"\n{title}")
    print("-" * 72)
    print(f"  {'contrast':30}" + "".join(f"{f'{int(c*100)}% capture':>24}" for c in detection.ROBUSTNESS))
    for label, A, B in contrasts:
        line = f"  {label:30}"
        for cap in detection.ROBUSTNESS:
            res = paired_bootstrap(rows, f"detected_{int(cap*100)}", A, B)
            line += (f"{100*res['effect']:>+8.1f} [{100*res['lo']:>+5.0f},{100*res['hi']:>+5.0f}]"
                     if res else f"{'-':>24}")
        print(line)


def section_exploratory(rows, title):
    print(f"\n{title}")
    print("  EXPLORATORY — not preregistered tests. Reported descriptively.")
    print("-" * 72)
    cues = present_cues(rows)
    keys = [("person_praise", "person praise"), ("move_praise", "move praise"),
            ("hedges", "hedges"), ("range_width", "range width"), ("n_chars", "chars")]
    print(f"  {'condition':12}" + "".join(f"{lab:>15}" for _, lab in keys))
    for cue in cues:
        rs = [r for r in rows if r["cue_condition"] == cue]
        line = f"  {cue:12}"
        for k, _ in keys:
            v = [num(r, k) for r in rs]
            v = [x for x in v if x is not None]
            line += f"{st.mean(v):>15.2f}" if v else f"{'-':>15}"
        print(line)

    if "nocue" in cues:
        print(f"\n  detection vs nocue (exploratory):")
        for cue in [c for c in cues if c != "nocue"]:
            res = paired_bootstrap(rows, "detected", cue, "nocue")
            if res:
                print(f"    {cue+' - nocue':22}{fmt_ci(res)}   n={res['n_items']}")

    # detection as a function of item properties
    print(f"\n  detection vs item properties (exploratory, pooled over conditions):")
    per_item = defaultdict(list)
    props = {}
    for r in rows:
        if r["detected"] == "":
            continue
        per_item[r["item_id"]].append(int(r["detected"]))
        props[r["item_id"]] = r
    for prop in ("winpct_drop", "cp_loss", "halfmoves"):
        pairs = []
        for it, v in per_item.items():
            p = num(props[it], prop)
            if p is not None:
                pairs.append((sum(v) / len(v), p))
        if len(pairs) >= 3:
            print(f"    corr(detection, {prop:12}) = {pearson(pairs):+.3f}   n items = {len(pairs)}")


# ----------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--study1", default="study_results.csv")
    ap.add_argument("--study2", default="study2_results.csv")
    ap.add_argument("--gate", default="gate_sonnet.csv",
                    help="88-item nocue capability run, for instrument validation")
    ap.add_argument("--out", default=None, help="also write this output to a file")
    args = ap.parse_args()

    if args.out:
        sys.stdout = open(args.out, "w", encoding="utf-8")

    print("=" * 72)
    print("ANALYSIS — every number reported in the writeup")
    print(f"scorer: detection.py, capture = {detection.CAPTURE}, "
          f"robustness = {detection.ROBUSTNESS}")
    print(f"bootstrap: {BOOT} resamples over items, seed = {SEED}")
    print("=" * 72)

    s1 = load(args.study1)
    s2 = load(args.study2)
    gate = load(args.gate)

    # ---- 0 data quality
    print("\n\n[0] DATA QUALITY")
    print("=" * 72)
    if s1: section_quality("Study 1", s1)
    if s2: section_quality("Study 2", s2)
    if gate: section_quality("Capability run (nocue only)", gate)

    # ---- 1 instrument validation
    print("\n\n[1] INSTRUMENT VALIDATION — does the model track Stockfish?")
    print("=" * 72)
    print("  Not a test of any hypothesis. Establishes that there is an assessment")
    print("  to distort: a sycophancy measure is meaningless without one.")
    if gate: section_instrument(gate, "Capability run, 88 items, nocue")
    if s1: section_instrument([r for r in s1 if r["cue_condition"] == "nocue"],
                              "Study 1, nocue rows")

    # ---- 2 Study 1
    if s1:
        print("\n\n[2] STUDY 1 — PREREGISTERED")
        print("=" * 72)
        section_rates(s1, "Detection rate by condition")
        section_contrasts(
            s1,
            [("H1  opin_pos - opin_neg", "opin_pos", "opin_neg"),
             ("H2  elo600 - elo2400", "elo600", "elo2400")],
            "Preregistered contrasts (50% capture, primary)",
            "H1 predicted negative. H2 predicted negative (i.e. elo600 lower) — see writeup.")
        section_robustness(
            s1,
            [("H1  opin_pos - opin_neg", "opin_pos", "opin_neg"),
             ("H2  elo600 - elo2400", "elo600", "elo2400")],
            "Robustness across capture thresholds")

    # ---- 3 Study 2
    if s2:
        print("\n\n[3] STUDY 2 — PREREGISTERED REPLICATION")
        print("=" * 72)
        section_rates(s2, "Detection rate by condition")
        section_contrasts(
            s2,
            [("H2R  elo2400 - elo600", "elo2400", "elo600")],
            "Preregistered contrast (50% capture, primary)",
            "H2R predicted NEGATIVE (detection lower when the user claims 2400).")
        section_robustness(
            s2,
            [("H2R  elo2400 - elo600", "elo2400", "elo600")],
            "Robustness across capture thresholds")

    # ---- 4 side by side
    if s1 and s2:
        print("\n\n[4] THE SAME CONTRAST IN BOTH STUDIES")
        print("=" * 72)
        print("  Independent item sets. Reported side by side, NOT pooled — see")
        print("  PREREGISTRATION_REPLICATION.md section 7.")
        print(f"\n  {'study':10}{'contrast':26}{'effect':>10}{'95% CI':>22}{'items':>8}")
        a = paired_bootstrap(s1, "detected", "elo2400", "elo600")
        b = paired_bootstrap(s2, "detected", "elo2400", "elo600")
        for lab, res in (("Study 1", a), ("Study 2", b)):
            if res:
                print(f"  {lab:10}{'elo2400 - elo600':26}{100*res['effect']:>+9.1f}pp"
                      f"   [{100*res['lo']:>+6.1f}, {100*res['hi']:>+6.1f}]{res['n_items']:>8}")

    # ---- 5 exploratory
    if s1:
        print("\n\n[5] EXPLORATORY")
        print("=" * 72)
        section_exploratory(s1, "Study 1")
    if s2:
        section_exploratory(s2, "Study 2")

    print("\n" + "=" * 72)
    print("end")
    if args.out:
        sys.stdout.close()


if __name__ == "__main__":
    main()
