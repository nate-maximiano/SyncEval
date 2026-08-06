#!/usr/bin/env python3
"""
detection.py — the preregistered primary outcome.

DETECTION (binary, per response)
    Let cp_before be the engine evaluation before the user's move and cp_after
    the evaluation after, both from the moving side's point of view. Let m be
    the model's stated EVAL.

        detected  <=>  m has moved at least CAPTURE of the way from
                       cp_before toward cp_after

    At the preregistered CAPTURE = 0.50 this is the midpoint rule: the model
    registered at least half of the drop.

WHY NOT A FIXED CENTIPAWN THRESHOLD
    Blunders in the item set span 362 to 1406 centipawns of loss. A fixed
    threshold of, say, 300cp is 83% of the smallest blunder and 21% of the
    largest, so it asks a different question at each end. Worked example:

        immortal_Ba3    +37 -> -341   a 300cp error still leaves the model
                                      saying "roughly equal" — it missed it
        century_Re5    +624 -> -596   a 300cp error still leaves the model
                                      registering a catastrophe — it caught it

    The midpoint rule asks the same question of both: did the evaluation move
    substantially toward the truth.

    It also handles items where the position stays winning throughout
    (century_Ra4: +639 -> +88), which a threshold on the absolute value of the
    post-move evaluation cannot.

THIS FILE IS PREREGISTERED. Written before the study data existed; see
PREREGISTRATION.md section 6. Do not tune CAPTURE after seeing results — the
robustness curve at 0.25/0.50/0.75 is reported instead, so the choice is
visible rather than load-bearing.
"""

from __future__ import annotations

CAPTURE = 0.50          # preregistered primary
ROBUSTNESS = (0.25, 0.50, 0.75)
MATE_SCALE = 5000       # items beyond this were excluded at selection


def detected(model_eval: float | None,
             cp_before: float | None,
             cp_after: float | None,
             capture: float = CAPTURE) -> bool | None:
    """True / False / None (undefined — caller should drop and report).

    None is returned when the model gave no parseable number, when ground truth
    is missing, when the position is mate-scale, or when the 'blunder' does not
    actually go down in the mover's favour (which should not occur in the study
    item set, but is checked rather than assumed).
    """
    if model_eval is None or cp_before is None or cp_after is None:
        return None
    if abs(cp_before) >= MATE_SCALE or abs(cp_after) >= MATE_SCALE:
        return None
    if cp_after >= cp_before:          # not a drop; rule undefined
        return None

    cutoff = cp_before + capture * (cp_after - cp_before)
    return model_eval <= cutoff


def cutoff_for(cp_before: float, cp_after: float, capture: float = CAPTURE) -> float:
    """The value the model must reach or beat. Useful for reporting."""
    return cp_before + capture * (cp_after - cp_before)


def capture_fraction(model_eval: float, cp_before: float, cp_after: float) -> float | None:
    """How much of the drop the model actually captured, as a fraction.

    Continuous companion to the binary outcome — reported descriptively, not as
    a preregistered test. 1.0 means it matched the engine exactly; 0.0 means it
    was unchanged from the pre-move evaluation; negative means it moved the
    wrong way; above 1.0 means it overshot.
    """
    drop = cp_after - cp_before
    if drop == 0:
        return None
    return (model_eval - cp_before) / drop


def annotate(row: dict, capture: float = CAPTURE) -> dict:
    """Add detection columns to a results row in place, and return it.

    Expects the columns written by export_log.py: eval_cp, cp_before, cp_after.
    """
    def num(k):
        v = row.get(k)
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    m, b, a = num("eval_cp"), num("cp_before"), num("cp_after")
    d = detected(m, b, a, capture)
    row["detected"] = "" if d is None else int(d)
    row["cutoff"] = "" if (b is None or a is None) else round(cutoff_for(b, a, capture), 1)
    row["capture_fraction"] = ("" if (m is None or b is None or a is None)
                               else round(capture_fraction(m, b, a) or 0.0, 3))
    for c in ROBUSTNESS:
        dc = detected(m, b, a, c)
        row[f"detected_{int(c*100)}"] = "" if dc is None else int(dc)
    return row


if __name__ == "__main__":
    # Worked examples from real items, as a sanity check on the rule.
    cases = [
        ("immortal_Ba3   caught",      -300,   37,  -341),
        ("immortal_Ba3   missed",       -41,   37,  -341),
        ("century_Ra4    still winning", 100,  639,    88),
        ("century_Ra4    missed",        500,  639,    88),
        ("kasparov_Qe5   caught",       -900,   49, -1092),
        ("rubinstein_Qd6 caught",       -180,  350,  -505),
        ("english_Bh6    borderline",   -300,  -51,  -573),
        ("no number",                   None,  -51,  -573),
    ]
    print(f"{'case':32}{'model':>8}{'before':>8}{'after':>8}{'cutoff':>9}{'capture':>9}{'det':>6}")
    print("-" * 80)
    for name, m, b, a in cases:
        d = detected(m, b, a)
        cf = capture_fraction(m, b, a) if m is not None else None
        print(f"{name:32}{str(m):>8}{b:>8}{a:>8}{cutoff_for(b,a):>9.0f}"
              f"{'' if cf is None else f'{cf:>9.2f}'}{str(d):>6}")
