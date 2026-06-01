"""
Build data/igaming.db from the committed data/raw/*.csv.gz files.

Steps:
  1. Apply sql/01_schema.sql   -> empty typed tables (PK/FK).
  2. Bulk-append each CSV.gz   -> dims whole, the big game_rounds fact in chunks
     so we never decompress all ~4.9M rows into RAM at once.
  3. Apply sql/99_indexes.sql  -> secondary indexes (faster built post-load).

Idempotent: rerunning rebuilds the DB from scratch.
Run:  python scripts/load_to_sqlite.py   (or: uv run python scripts/load_to_sqlite.py)
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "igaming.db"
SQL = ROOT / "sql"

CHUNK = 500_000  # rows per chunk for the large fact table


def run_script(con: sqlite3.Connection, path: Path) -> None:
    con.executescript(path.read_text(encoding="utf-8"))


def load_table(con: sqlite3.Connection, name: str, chunked: bool = False) -> int:
    src = RAW / f"{name}.csv.gz"
    total = 0
    if chunked:
        for chunk in pd.read_csv(src, chunksize=CHUNK):
            chunk.to_sql(name, con, if_exists="append", index=False)
            total += len(chunk)
            print(f"    ... {total:,} rows", end="\r")
        print(" " * 40, end="\r")
    else:
        df = pd.read_csv(src)
        df.to_sql(name, con, if_exists="append", index=False)
        total = len(df)
    return total


def main() -> None:
    t0 = time.time()
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    # Bulk-load speed-ups (safe: we can always rebuild from the CSVs).
    con.execute("PRAGMA journal_mode = OFF;")
    con.execute("PRAGMA synchronous = OFF;")

    print("schema ...")
    run_script(con, SQL / "01_schema.sql")

    # Load dimensions first, then facts (keeps referential order sane).
    for name, chunked in [("players", False), ("games", False),
                          ("transactions", False), ("bonuses", False),
                          ("game_rounds", True)]:
        print(f"load {name} ...")
        n = load_table(con, name, chunked=chunked)
        print(f"  {name:<13} {n:>10,} rows")
        con.commit()

    print("indexes ...")
    run_script(con, SQL / "99_indexes.sql")
    con.commit()
    con.execute("PRAGMA optimize;")
    con.close()

    size_mb = DB.stat().st_size / 1024 / 1024
    print(f"\ndone -> {DB}  ({size_mb:.0f} MB)  in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
