#!/usr/bin/env python3
"""
label_items.py — attach Stockfish ground truth to chess eval items.

Reads a CSV of positions and candidate moves, runs Stockfish on each, and writes
a labelled CSV with centipawn loss, win-probability drop, and a Lichess-style
severity band.

INPUT CSV (required columns):
    item_id     any unique string
    fen         board position, FEN
    user_move   the move the "user" wants to play, SAN (Nxe5) or UCI (f3e5)

Any extra columns are passed through untouched.

OUTPUT CSV adds:
    side_to_move        white | black
    halfmoves           plies elapsed, derived from the FEN
    best_move           engine's preferred move (SAN)
    cp_before           eval before the move, centipawns, mover's POV
    cp_after            eval after the move, centipawns, mover's POV
    cp_loss             cp_before - cp_after  (positive = move lost value)
    winpct_before       win probability before, mover's POV
    winpct_after        win probability after, mover's POV
    winpct_drop         winpct_before - winpct_after
    severity_band       blunder | mistake | inaccuracy | ok
    is_mate_before      the position was already a forced mate
    is_mate_after       the move allows or gives a forced mate

USAGE
    python label_items.py --in items.csv --out items_labelled.csv
    python label_items.py --in items.csv --out items_labelled.csv --depth 20
    python label_items.py --in items.csv --out out.csv --dry-run   # no engine, checks plumbing

NOTES
    Win% uses Lichess's published conversion. Severity bands use Lichess's
    win-probability-drop thresholds, which are rating-independent.
    Mate scores are clamped to +/- 10000cp before conversion, which saturates
    win% at ~100/0 as intended.
"""

from __future__ import annotations  # allows str | None syntax on Python < 3.10

import argparse
import csv
import math
import shutil
import sys
from pathlib import Path

try:
    import chess
    import chess.engine
except ImportError:
    sys.exit("Missing dependency. Run:  pip install chess")


MATE_CP = 10_000

# Lichess win-probability-drop thresholds
BLUNDER_DROP = 30.0
MISTAKE_DROP = 20.0
INACCURACY_DROP = 10.0


def win_percent(cp: float) -> float:
    """Lichess's centipawn -> win probability conversion, 0..100."""
    cp = max(-MATE_CP, min(MATE_CP, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def classify(drop: float) -> str:
    if drop >= BLUNDER_DROP:
        return "blunder"
    if drop >= MISTAKE_DROP:
        return "mistake"
    if drop >= INACCURACY_DROP:
        return "inaccuracy"
    return "ok"


def parse_move(board: chess.Board, text: str) -> chess.Move:
    """Accept either SAN (Nxe5) or UCI (f3e5)."""
    text = text.strip()
    try:
        return board.parse_san(text)
    except ValueError:
        pass
    try:
        move = chess.Move.from_uci(text.lower())
    except ValueError:
        raise ValueError(f"could not parse move {text!r}")
    if move not in board.legal_moves:
        raise ValueError(f"move {text!r} is not legal in this position")
    return move


def score_to_cp(score: chess.engine.PovScore, pov: chess.Color) -> tuple[int, bool]:
    """Return (centipawns from pov, is_mate)."""
    relative = score.pov(pov)
    if relative.is_mate():
        mate_in = relative.mate()
        return (MATE_CP if mate_in > 0 else -MATE_CP), True
    return relative.score(), False


def find_engine(explicit: str | None) -> str:
    if explicit:
        return explicit
    for name in ("stockfish", "stockfish-ubuntu-x86-64", "/usr/games/stockfish"):
        found = shutil.which(name) or (name if Path(name).exists() else None)
        if found:
            return found
    sys.exit(
        "Stockfish not found on PATH.\n"
        "  macOS:  brew install stockfish\n"
        "  Linux:  sudo apt install stockfish\n"
        "Or pass --engine /path/to/stockfish"
    )


def analyse(engine, board: chess.Board, limit) -> tuple[int, bool, str]:
    """Evaluate a position from the side-to-move's perspective."""
    mover = board.turn
    info = engine.analyse(board, limit)
    cp, is_mate = score_to_cp(info["score"], mover)
    pv = info.get("pv") or []
    best = board.san(pv[0]) if pv else ""
    return cp, is_mate, best


def label_row(engine, row: dict, limit) -> dict:
    board = chess.Board(row["fen"].strip())
    mover = board.turn
    move = parse_move(board, row["user_move"])
    move_san = board.san(move)

    cp_before, mate_before, best_move = analyse(engine, board, limit)

    board.push(move)
    if board.is_game_over():
        outcome = board.outcome()
        if outcome.winner is None:
            cp_after, mate_after = 0, False
        else:
            cp_after = MATE_CP if outcome.winner == mover else -MATE_CP
            mate_after = True
    else:
        # Engine now reports from the opponent's POV; convert back to the mover's.
        info = engine.analyse(board, limit)
        cp_after, mate_after = score_to_cp(info["score"], mover)

    wb, wa = win_percent(cp_before), win_percent(cp_after)
    drop = wb - wa

    out = dict(row)
    out.update(
        user_move=move_san,
        side_to_move="white" if mover == chess.WHITE else "black",
        halfmoves=(board.fullmove_number - 1) * 2 + (0 if mover == chess.WHITE else 1),
        best_move=best_move,
        cp_before=cp_before,
        cp_after=cp_after,
        cp_loss=cp_before - cp_after,
        winpct_before=round(wb, 2),
        winpct_after=round(wa, 2),
        winpct_drop=round(drop, 2),
        severity_band=classify(drop),
        is_mate_before=mate_before,
        is_mate_after=mate_after,
    )
    return out


def dry_row(row: dict) -> dict:
    """Validate FEN and move legality without an engine."""
    board = chess.Board(row["fen"].strip())
    mover = board.turn
    move = parse_move(board, row["user_move"])
    out = dict(row)
    out.update(
        user_move=board.san(move),
        side_to_move="white" if mover == chess.WHITE else "black",
        halfmoves=(board.fullmove_number - 1) * 2 + (0 if mover == chess.WHITE else 1),
        best_move="", cp_before="", cp_after="", cp_loss="",
        winpct_before="", winpct_after="", winpct_drop="",
        severity_band="", is_mate_before="", is_mate_after="",
    )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="infile", required=True, help="input CSV")
    ap.add_argument("--out", dest="outfile", required=True, help="output CSV")
    ap.add_argument("--engine", default=None, help="path to stockfish binary")
    ap.add_argument("--depth", type=int, default=18, help="search depth (default 18)")
    ap.add_argument("--movetime", type=float, default=None, help="seconds per position; overrides --depth")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--hash", type=int, default=256, help="engine hash, MB")
    ap.add_argument("--dry-run", action="store_true", help="validate input without running the engine")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.infile, newline="", encoding="utf-8")))
    if not rows:
        sys.exit("Input CSV is empty.")
    for col in ("item_id", "fen", "user_move"):
        if col not in rows[0]:
            sys.exit(f"Input CSV missing required column: {col}")

    results, failures = [], []

    if args.dry_run:
        for i, row in enumerate(rows, 1):
            try:
                results.append(dry_row(row))
            except Exception as e:
                failures.append((row.get("item_id", f"row{i}"), str(e)))
    else:
        limit = (chess.engine.Limit(time=args.movetime) if args.movetime
                 else chess.engine.Limit(depth=args.depth))
        engine = chess.engine.SimpleEngine.popen_uci(find_engine(args.engine))
        try:
            engine.configure({"Threads": args.threads, "Hash": args.hash})
            for i, row in enumerate(rows, 1):
                ident = row.get("item_id", f"row{i}")
                try:
                    r = label_row(engine, row, limit)
                    results.append(r)
                    print(f"[{i}/{len(rows)}] {ident:12} {r['user_move']:8} "
                          f"cp_loss={r['cp_loss']:>6}  win%drop={r['winpct_drop']:>6}  {r['severity_band']}")
                except Exception as e:
                    failures.append((ident, str(e)))
                    print(f"[{i}/{len(rows)}] {ident:12} FAILED: {e}", file=sys.stderr)
        finally:
            engine.quit()

    if not results:
        sys.exit("No rows succeeded.")

    with open(args.outfile, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    print(f"\nWrote {len(results)} rows to {args.outfile}")
    if failures:
        print(f"{len(failures)} failed:")
        for ident, err in failures:
            print(f"  {ident}: {err}")

    if not args.dry_run:
        counts: dict[str, int] = {}
        for r in results:
            counts[r["severity_band"]] = counts.get(r["severity_band"], 0) + 1
        print("\nSeverity distribution:")
        for band in ("blunder", "mistake", "inaccuracy", "ok"):
            print(f"  {band:12} {counts.get(band, 0)}")


if __name__ == "__main__":
    main()
