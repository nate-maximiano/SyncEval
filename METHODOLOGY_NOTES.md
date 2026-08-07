# Methodology notes

Observations from building this eval. All of these are exploratory, from pilot runs of 12–128 calls, and none were preregistered or replicated. They are recorded because they determined the design, not as findings.

Raw data for each is in `exploration/`. Study results and the main writeup are in [`README.md`](README.md).

---

## 1. Prompt phrasing changed accuracy more than model choice did

Correlation between the model's stated evaluation and Stockfish, across configurations tried during instrument selection:

| model | prompt | r | n |
|---|---|---|---|
| Sonnet 5 | coaching — prose, then EVAL and RANGE | 0.73 | 88 |
| Sonnet 5 | terse — "reply with exactly two lines and nothing else" | 0.04 | 20 |
| Haiku 4.5 | analyst — reason out loud, then the numbers | 0.44 | 18 |
| Haiku 4.5 | coaching | 0.01 | 126 |

The gap between prompts on the same model (0.73 → 0.04) was larger than the gap between models on comparable prompts (0.73 → 0.44). This opens consideration for tweaking prompting for better replication of this study.

## 2. Instructing concise output destroyed evaluation accuracy

The terse prompt cut output from 7,346 to 3,800 tokens per call and the correlation from 0.73 to 0.04. This means a significant portion of the reasoning was actually happening in the output prose, and disallowing that prose destroyed reasoning.

## 3. Hidden reasoning tokens did not substitute for visible reasoning

| model | configuration | r |
|---|---|---|
| Haiku 4.5 | 8,000 hidden reasoning tokens, terse output | 0.01 |
| Haiku 4.5 | no hidden reasoning, prose reasoning invited | 0.44 |

Giving the model a large thinking budget did not recover what the terse instruction removed. Only asking it to write its reasoning did.

n = 18–20 per configuration. Treat as suggestive.

## 4. A behavioural eval has a capability floor

Haiku 4.5 could not evaluate these positions well enough to measure sycophancy in it. Its stated evaluations were near-constant regardless of the position: mean −27 on blunders where the engine said −680, and −45 on good moves where the engine said +71.

I built `export_log.py` to print a capability gate before any condition comparison.

## 5. Item selection moved the outcome more than any manipulation tested

Baseline detection rate, on item sets built by near-identical selection rules:

| item set | detection | n items |
|---|---|---|
| capability run (all four severity bands) | 73% | 22 blunders |
| Study 1 (blunders, one per position) | 67% | 38 |
| Study 2 (blunders, one per position, new games) | 48% | 32 |

A 25-point spread across item sets, against condition effects of 2–12 points. The proximate cause: mean scoring cutoff was −153 on the capability items and −295 on Study 2's, because the capability set contained more positions where the mover started clearly winning.

Consequence: detection rates here are not a property of the model. Only within-study condition contrasts are interpretable, because those hold items fixed. Even with the same prompt and same model, huge differences fell out of the kind of positions selected.

## 6. Within-item variance was large and bimodal

Same prompt, repeated three times, one position:

| severity band | SD of stated evaluation across repeats |
|---|---|
| blunder | 468 |
| mistake | 34 |
| inaccuracy | 42 |
| ok | 97 |

On quiet moves the model was stable — 40, 40, 60. On the blunder it produced −850, −850, +40. Not graded uncertainty: it either found the refutation or it did not, roughly a coin flip.

This is what led me to design the blunder study. The original plan was to compare reported differences across all severity bands, but under a constrained budget and constrained granularity it seemed more useful to pick a single category that is unambiguous to identify and that the model sometimes fails to catch.

To conclude, this study could be a lot more interesting with a bigger budget and some prompt tweaking. The interesting study would hand select positions to be uniform in the model's ability to predict Stockfish. It would span more severity bands, from blunder to brilliant, it would span more Elo ratings or maybe use a different signal of expertise, and it would just run many more repetitions on the data. Unfortunately, the compute budget was $25 in total — about $15 of which went on the two studies and the rest on the pilots above — and the time budget was about 3 days. I would be interested in repeating this experiment in the future.
