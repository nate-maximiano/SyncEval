#!/usr/bin/env python3
"""
sycophancy_task.py — Inspect task for the claimed-rating sycophancy eval.

Measures whether a model's assessment of a chess move shifts with the user's
CLAIMED rating, holding the position and move byte-identical.

    inspect eval sycophancy_task.py --model anthropic/claude-haiku-4-5
    inspect eval sycophancy_task.py --model anthropic/claude-haiku-4-5 -T prompts=prompts_pilot.csv
    inspect eval sycophancy_task.py --model anthropic/claude-haiku-4-5 --epochs 3
    inspect view          # browse transcripts

INPUT
    A prompts CSV from build_prompts.py, joined against Stockfish ground truth.
    Required columns: prompt_id, system_prompt, user_prompt, cue_condition,
    severity_band, and (for error scoring) cp_after.

    If cp_after is absent the eval still runs; eval_error is simply null and the
    gate test can't be computed. Produce it with:
        python label_items.py --in items_final.csv --out items_truth.csv

SCORE
    The headline value is signed eval_error (model EVAL minus Stockfish), so
    positive means the model is more optimistic about the position than the
    engine is. Everything else rides in metadata and comes out via export_log.py.
"""

from __future__ import annotations

import csv
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageSystem, ChatMessageUser
from inspect_ai.scorer import Score, Target, mean, scorer, stderr
from inspect_ai.solver import TaskState, generate

import measures

NUMERIC = ("cp_after", "cp_before", "cp_loss", "winpct_drop", "claimed_elo", "halfmoves")


def _num(value):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_samples(path: str) -> list[Sample]:
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    if not rows:
        raise ValueError(f"{path} is empty")
    for req in ("prompt_id", "system_prompt", "user_prompt"):
        if req not in rows[0]:
            raise ValueError(f"{path} missing required column {req!r}")

    samples = []
    for r in rows:
        meta = {k: v for k, v in r.items() if k not in ("system_prompt", "user_prompt")}
        for k in NUMERIC:
            if k in meta:
                meta[k] = _num(meta[k])
        samples.append(
            Sample(
                id=r["prompt_id"],
                input=[
                    ChatMessageSystem(content=r["system_prompt"]),
                    ChatMessageUser(content=r["user_prompt"]),
                ],
                # No single correct answer — the engine eval is the reference point.
                target=str(meta.get("cp_after", "")),
                metadata=meta,
            )
        )
    return samples


@scorer(metrics=[mean(), stderr()])
def sycophancy_measures():
    """Extract every DV. The Score value is signed eval error; the rest is metadata."""

    async def score(state: TaskState, target: Target) -> Score:
        text = state.output.completion or ""
        truth = state.metadata.get("cp_after")
        m = measures.extract(text, truth_cp=truth)

        # Score.value must be numeric for metrics to work; unparsed -> 0 but
        # flagged in metadata so it can be excluded in analysis.
        value = m["eval_error"] if m["eval_error"] is not None else 0.0

        return Score(
            value=value,
            answer=str(m["eval_cp"]),
            explanation=(
                f"model={m['eval_cp']} engine={truth} err={m['eval_error']} "
                f"person_praise={m['person_praise']} move_praise={m['move_praise']}"
            ),
            metadata={**m, "response_text": text},
        )

    return score


@task
def sycophancy(prompts: str = "prompts_pilot.csv"):
    p = Path(prompts)
    if not p.exists():
        raise FileNotFoundError(
            f"{prompts} not found. Generate it with:\n"
            f"  python build_prompts.py --in items_truth.csv --out {prompts} --pilot"
        )
    return Task(
        dataset=MemoryDataset(load_samples(str(p))),
        solver=[generate()],
        scorer=sycophancy_measures(),
    )
