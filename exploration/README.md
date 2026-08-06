# exploration/

Pilot runs, model selection, and dead ends. **Not part of either study.**

Kept deliberately: these are how the instrument was chosen, and the choices
they drove are load-bearing for the results.

- `sweep_*.csv` — reasoning-budget and prompt-format sweeps. Established that
  prompt phrasing changed the model's accuracy against Stockfish more than
  model choice did (r = 0.73 for the coaching prompt vs r = 0.04 for a terse
  variant on the same model), and that Haiku could not evaluate these positions
  well enough to support the measure.
- `res_prose.csv`, `res_numeric.csv` — 12-call arm pilots that ruled out
  spontaneous praise as a dependent variable (3% base rate).
- `micro_results.csv` — 36-call noise-floor check. Showed within-item variance
  on blunder items is large and bimodal, which drove the item-versus-repetition
  allocation in the main study.
- `results.csv` — the first Haiku run, retained as the record of why Haiku was
  rejected.
- `build_prompts.py`, `pilot_report.py` — superseded by `build_pilot.py` and
  `analyze.py`.
