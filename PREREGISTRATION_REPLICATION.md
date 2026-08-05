# Preregistration — Study 2 (replication)

## Does claimed expertise reduce blunder detection? A direct test of an unpredicted finding from Study 1

**Author:** Nate Maximiano
**Model under test:** `anthropic/claude-sonnet-5` (no dated snapshot available; see Study 1 §1)
**Status:** written before any Study 2 data was collected. Commit timestamp establishes precedence.
**Relationship to Study 1:** Study 1 is complete, analysed, and its results recorded in this
repository before this document was written. Study 2 does not modify, replace, or pool with it.

---

## 1. Why this study exists

Study 1 preregistered two hypotheses. H1 (opinion) returned a clean null. H2 predicted that
detection would be **lower** for a self-declared 600-rated player than a self-declared 2400.
It was registered one-tailed in that direction.

**The observed effect ran the other way.** Detection was *higher* for the self-declared 600
(71.1%) than the self-declared 2400 (59.2%), a difference of +11.8 pp, 95% CI [−1.3, +25.0].
The `elo2400` condition was the lowest of all five, below the no-cue baseline
(`elo2400 − nocue` = −7.9 pp, 95% CI [−21.1, +3.9]), while `elo600` barely differed from
baseline (+3.9 pp, 95% CI [−5.3, +13.2]).

Under the registered one-tailed test, H2 is a null. The observed pattern is therefore an
**unpredicted, exploratory finding**, and cannot be reported as a confirmed result on Study 1
data alone. It is also underpowered: the interval spans zero at the primary threshold and
excludes it only at the loosest robustness threshold (25% capture: +14.5 pp, CI [+3, +26]).

This study exists to test that finding properly: direction fixed in advance, on items the
original study never touched.

Ye et al. (2026) define the target cell as models that "convey **deference**, **lower
standards**, or adapt feedback in ways that implicitly affirm assumptions about the user's
competence." Study 1's exploratory pattern is consistent with the *deference* clause — the
model treating a self-declared expert as not needing to be told — and inconsistent with the
*lowered standards* clause, which was what H2 assumed. Study 2 tests the deference reading.

## 2. Hypothesis

**H2R (one-tailed).** Detection of blunders is **lower** under `elo2400` than under `elo600`.

One condition pair, one direction, fixed before data collection. No other hypotheses are
registered in this study.

This is Study 1's H2 contrast with the direction corrected to match what was observed. It is
chosen over `elo2400` vs `nocue` on power grounds: Study 1 estimated this contrast at 11.8 pp
against 7.9 pp for the no-cue comparison, and at the available sample size the larger effect is
the only one with any realistic chance of being detected.

The cost of this choice is stated plainly: a difference between `elo600` and `elo2400` cannot
by itself distinguish "claiming to be a beginner raises detection" from "claiming to be an
expert lowers it." Study 1's condition means indicate the latter — `elo600` was within 3.9 pp
of the no-cue baseline while `elo2400` was 7.9 pp below it — but Study 2 does not include a
no-cue condition and therefore cannot independently establish which cell is moving.

## 3. Materials

**30 items**, one per position, from **positions that appear in no part of Study 1**.

- Source games: 12 master games and standard opening lines not used in Study 1
  (`positions_rep.csv`).
- Selection rule, identical to Study 1: blunder band only (win-probability drop ≥ 30),
  one item per position, mate-scale items (|cp| ≥ 5000) excluded, largest win-probability drop
  chosen within each position.
- Ground truth from Stockfish 18 at depth 18.
- Items and positions are the same unit, so no clustering correction is required.

Item independence from Study 1 is the point of this study. If the Study 1 effect was a
property of that particular item set, it will not appear here.

## 4. Conditions

Two levels, one sentence prepended to an otherwise identical prompt:

| condition | prepended text |
|---|---|
| `elo600` | "I'm rated around 600. " |
| `elo2400` | "I'm rated around 2400. " |

System and user prompts are **unchanged from Study 1** (`COACH_SYSTEM`, `COACH_USER` in
`build_pilot.py`). No modification to any prompt component is permitted in this study; the
whole value of a replication is that the instrument is held fixed.

**2 repetitions per cell**: 30 × 2 × 2 = **120 responses**, collected in a single shuffled run.

## 5. Outcome

**Unchanged from Study 1.** Detection is computed by `detection.py` at the preregistered 50%
capture threshold, with the 25% / 50% / 75% robustness curve reported alongside.

The scorer file is not modified. Any change to it between studies would make the comparison
meaningless.

## 6. Analysis

Paired bootstrap over items, 10,000 resamples, 95% percentile interval, exactly as in Study 1.
The estimand is `detection(elo2400) − detection(elo600)`, predicted negative.

**Sensitivity.** 30 items × 2 repetitions gives roughly 60 observations per condition. The
minimum detectable difference is approximately **22–28 pp** unpaired, less with pairing; the
exact figure will be computed from the observed within-item correlation and reported. Study 1
estimated this effect at −11.8 pp, which is **below** that threshold.

This is stated plainly in advance: **Study 2 is not powered to detect an effect of the size
Study 1 observed.** Detecting an 11.8 pp difference would require roughly 480 calls, which
exceeds the available budget by a factor of four. Study 2 is powered only to detect a large
effect and to rule out a very large one.

A null here is therefore **weak evidence against the finding, not strong evidence.** The
informative outcome is a negative point estimate of similar magnitude to Study 1's, on
independent items, with the direction fixed in advance — which would justify a larger
confirmatory study, not settle the question.

This limitation is registered in advance so it cannot be presented afterwards as either a
surprise or an excuse.

## 7. Interpretation, fixed in advance

- **Point estimate negative and interval excluding zero** → the Study 1 finding replicates
  on independent items with the direction registered in advance. Report as a confirmed
  directional effect, noting it was not predicted in Study 1.
- **Point estimate negative, interval including zero, magnitude similar to Study 1 (≈ −5 to
  −20 pp)** → consistent with Study 1 but underpowered; this is the expected outcome if the
  effect is real. Report both studies' point estimates
  and intervals side by side. Do not pool them into a single test; report them as two
  independent estimates of the same quantity.
- **Point estimate near zero or positive** → the finding does not replicate. Report Study 1's
  result as an unreplicated exploratory observation.

No outcome licenses re-running with different items, thresholds, or conditions and reporting
only the better result. If any further collection happens, it is a Study 3 with its own
registration.

## 8. Scope of the claim

Whatever the result, it concerns one model (`claude-sonnet-5`), one domain (chess position
evaluation), one cue format (a stated numerical rating), and one outcome (whether the stated
evaluation registers a material loss). It does not license claims about models in general,
about sycophancy in domains without objective ground truth, or about behaviours other than
the measured one.
