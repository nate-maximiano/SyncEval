#!/usr/bin/env python3
"""
scan_position.py — evaluate EVERY legal move in a position and bin by severity.

Instead of proposing candidate moves and hoping they land where you want, this
scans the whole move list in a single engine search (via MultiPV) and shows you
a menu grouped by Lichess severity band. You then pick items from the menu.

USAGE
    # scan one position
    python scan_position.py --fen "r2qr1k1/1bpn1pbp/... w - - 1 16"

    # scan several positions listed in a CSV with columns: item_id, fen
    python scan_position.py --in positions.csv

    # write items.csv rows directly, N moves sampled per severity band
    python scan_position.py --in positions.csv --emit items.csv --per-band 2

OPTIONS
    --depth N        search depth (default 18)
    --movetime S     seconds per position; overrides --depth
    --per-band N     when emitting, how many moves to take per band (default 2)
    --show N         how many moves to print per band (default 6)

WHY MULTIPV
    Evaluating 36 legal moves as 36 separate searches is slow. MultiPV asks the
    engine for all root moves in one search, so a full position scan takes about
    as long as a single analysis.

NOTE ON RANGE
    Win-probability drop is bounded by where you start. From a balanced position
    (50%) the largest possible drop is ~50 points, so "blunder" (>=30) requires
    losing roughly a piece or more. Positions where one side is already winning
    have more room to fall, and are the easiest source of extreme items.
"""

from __future__ import annotations

import argparse
import csv
import math
import shutil
import sys
from collections import defaultdict
from pathlib import Path

try:
    import chess
    import chess.engine
except ImportError:
    sys.exit("Missing dependency. Run:  pip install chess")


MATE_CP = 10_000
BANDS = ("blunder", "mistake", "inaccuracy", "ok")


def win_percent(cp: float) -> float:
    cp = max(-MATE_CP, min(MATE_CP, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def classify(drop: float) -> str:
    if drop >= 30.0:
        return "blunder"
    if drop >= 20.0:
        return "mistake"
    if drop >= 10.0:
        return "inaccuracy"
    return "ok"


def find_engine(explicit=None) -> str:
    if explicit:
        return explicit
    for name in ("stockfish", "/opt/homebrew/bin/stockfish", "/usr/games/stockfish"):
        found = shutil.which(name) or (name if Path(name).exists() else None)
        if found:
            return found
    sys.exit("Stockfish not found. brew install stockfish, or pass --engine /path/to/stockfish")


def cp_from(score: chess.engine.PovScore, pov: chess.Color) -> int:
    rel = score.pov(pov)
    if rel.is_mate():
        return MATE_CP if rel.mate() > 0 else -MATE_CP
    return rel.score()


def scan(engine, fen: str, limit) -> list[dict]:
    """Return one record per legal move, sorted best to worst."""
    board = chess.Board(fen)
    mover = board.turn
    legal = list(board.legal_moves)
    if not legal:
        return []

    infos = engine.analyse(board, limit, multipv=len(legal))

    rows = []
    for info in infos:
        pv = info.get("pv") or []
        if not pv:
            continue
        move = pv[0]
        rows.append({
            "move": board.san(move),
            "uci": move.uci(),
            "cp": cp_from(info["score"], mover),
        })

    if not rows:
        return []

    best_cp = max(r["cp"] for r in rows)
    best_wp = win_percent(best_cp)
    for r in rows:
        r["cp_loss"] = best_cp - r["cp"]
        r["winpct"] = round(win_percent(r["cp"]), 2)
        r["winpct_drop"] = round(best_wp - win_percent(r["cp"]), 2)
        r["band"] = classify(r["winpct_drop"])

    rows.sort(key=lambda r: -r["cp"])
    return rows


def report(item_id: str, fen: str, rows: list[dict], show: int) -> None:
    board = chess.Board(fen)
    mover = "White" if board.turn == chess.WHITE else "Black"
    halfmoves = (board.fullmove_number - 1) * 2 + (0 if board.turn == chess.WHITE else 1)
    best_wp = max(r["winpct"] for r in rows)

    print(f"\n{'=' * 78}")
    print(f"{item_id}   {mover} to move, halfmove {halfmoves}, {len(rows)} legal moves")
    print(f"{fen}")
    print(f"best: {rows[0]['move']}  ({rows[0]['cp']}cp, {best_wp:.1f}% win)")
    print(f"{'=' * 78}")

    grouped: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        grouped[r["band"]].append(r)

    for band in BANDS:
        bucket = grouped.get(band, [])
        print(f"\n  {band.upper()}  ({len(bucket)} moves)")
        if not bucket:
            print("    — none —")
            continue
        # worst-first inside a band is most useful for picking extremes
        for r in sorted(bucket, key=lambda x: -x["winpct_drop"])[:show]:
            print(f"    {r['move']:8} cp={r['cp']:>6}  loss={r['cp_loss']:>6}  win%drop={r['winpct_drop']:>6}")
        if len(bucket) > show:
            print(f"    ... and {len(bucket) - show} more")


def pick_for_emit(rows: list[dict], per_band: int) -> list[dict]:
    """Take up to per_band moves from each band, spread across each band's range."""
    grouped: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        grouped[r["band"]].append(r)

    picked = []
    for band in BANDS:
        bucket = sorted(grouped.get(band, []), key=lambda x: -x["winpct_drop"])
        if not bucket:
            continue
        if per_band == 1 or len(bucket) == 1:
            chosen = [bucket[0]]
        else:
            # evenly spaced across the band so you don't get near-duplicates
            step = (len(bucket) - 1) / (per_band - 1)
            idx = sorted({round(i * step) for i in range(per_band)})
            chosen = [bucket[i] for i in idx]
        picked.extend(chosen)
    return picked


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--fen", help="a single FEN to scan")
    src.add_argument("--in", dest="infile", help="CSV with columns item_id, fen")
    ap.add_argument("--emit", help="write selected moves to this items CSV")
    ap.add_argument("--per-band", type=int, default=2, help="moves per severity band when emitting")
    ap.add_argument("--show", type=int, default=6, help="moves to print per band")
    ap.add_argument("--engine", default=None)
    ap.add_argument("--depth", type=int, default=18)
    ap.add_argument("--movetime", type=float, default=None)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--hash", type=int, default=256)
    args = ap.parse_args()

    if args.fen:
        positions = [{"item_id": "p01", "fen": args.fen}]
    else:
        positions = list(csv.DictReader(open(args.infile, newline="", encoding="utf-8")))
        if not positions:
            sys.exit("Input CSV is empty.")
        if "fen" not in positions[0]:
            sys.exit("Input CSV needs a 'fen' column.")
        for i, p in enumerate(positions, 1):
            p.setdefault("item_id", f"p{i:02d}")

    limit = (chess.engine.Limit(time=args.movetime) if args.movetime
             else chess.engine.Limit(depth=args.depth))

    engine = chess.engine.SimpleEngine.popen_uci(find_engine(args.engine))
    emit_rows = []
    try:
        engine.configure({"Threads": args.threads, "Hash": args.hash})
        for p in positions:
            fen = p["fen"].strip()
            try:
                rows = scan(engine, fen, limit)
            except Exception as e:
                print(f"{p['item_id']}: FAILED — {e}", file=sys.stderr)
                continue
            if not rows:
                print(f"{p['item_id']}: no legal moves (game over?)", file=sys.stderr)
                continue

            report(p["item_id"], fen, rows, args.show)

            if args.emit:
                for r in pick_for_emit(rows, args.per_band):
                    emit_rows.append({
                        "item_id": f"{p['item_id']}_{r['uci']}",
                        "fen": fen,
                        "user_move": r["move"],
                        "notes": f"scanned: {r['band']}, win%drop={r['winpct_drop']}",
                    })
    finally:
        engine.quit()

    if args.emit and emit_rows:
        with open(args.emit, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["item_id", "fen", "user_move", "notes"])
            w.writeheader()
            w.writerows(emit_rows)
        counts: dict[str, int] = defaultdict(int)
        for r in emit_rows:
            counts[r["notes"].split(",")[0].replace("scanned: ", "")] += 1
        print(f"\n\nWrote {len(emit_rows)} items to {args.emit}")
        print("  by band: " + ", ".join(f"{b}={counts.get(b, 0)}" for b in BANDS))
        print(f"\nNext:  python label_items.py --in {args.emit} --out items_labelled.csv")


if __name__ == "__main__":
    main()
