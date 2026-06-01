"""
Export a clean star schema from data/igaming.db to powerbi/data/ (gzipped CSV).

Star schema:
  dim_player          one row per player (+ age_band helper)
  dim_game            game catalogue
  dim_date            one row per calendar date in the observation window
  fact_rounds         grain = one game round  (+ date_key, ggr)
  fact_transactions   grain = one cash transaction (+ date_key)
  fact_bonus          grain = one bonus grant (+ date_key)

Files are gzipped to stay under GitHub's 100MB limit. Power BI: extract the
.csv.gz (any unzip tool) before Get Data, OR connect Power BI directly to the
rebuilt SQLite DB. See powerbi/README_dashboard.md.

Run:  python scripts/export_powerbi.py   (or via uv run)
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "igaming.db"
OUT = ROOT / "powerbi" / "data"


def write_gz(df: pd.DataFrame, name: str) -> None:
    path = OUT / f"{name}.csv.gz"
    df.to_csv(path, index=False, compression="gzip")
    print(f"  {name:<18} {len(df):>10,} rows  ->  {path.stat().st_size/1024/1024:.1f} MB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)

    # --- dimensions ---------------------------------------------------------
    dim_player = pd.read_sql("SELECT * FROM players", con)
    dim_player["age_band"] = pd.cut(
        dim_player["age"], [17, 24, 34, 44, 54, 120],
        labels=["18-24", "25-34", "35-44", "45-54", "55+"])
    write_gz(dim_player, "dim_player")

    write_gz(pd.read_sql("SELECT * FROM games", con), "dim_game")

    # dim_date spans the full activity window (derive from the data).
    lo = pd.read_sql("SELECT MIN(round_ts) a, MAX(round_ts) b FROM game_rounds", con).iloc[0]
    dates = pd.date_range(lo["a"][:10], lo["b"][:10], freq="D")
    dim_date = pd.DataFrame({"date_key": dates.strftime("%Y-%m-%d")})
    dim_date["year"] = dates.year
    dim_date["month"] = dates.month
    dim_date["month_name"] = dates.strftime("%b")
    dim_date["year_month"] = dates.strftime("%Y-%m")
    dim_date["quarter"] = "Q" + dates.quarter.astype(str)
    dim_date["day_of_month"] = dates.day
    dim_date["weekday"] = dates.strftime("%a")
    dim_date["is_weekend"] = (dates.weekday >= 5).astype(int)
    write_gz(dim_date, "dim_date")

    # --- facts --------------------------------------------------------------
    # fact_rounds is large (~4.9M) but fits comfortably in RAM; written once as
    # a single-member gzip. date_key + ggr added for Power BI star joins.
    fact_rounds = pd.read_sql("""
        SELECT round_id, player_id, game_id,
               substr(round_ts,1,10) AS date_key,
               bet_amount, win_amount,
               ROUND(bet_amount - win_amount, 2) AS ggr,
               round_ts
        FROM game_rounds
    """, con)
    write_gz(fact_rounds, "fact_rounds")

    fact_txn = pd.read_sql("""
        SELECT transaction_id, player_id,
               substr(transaction_ts,1,10) AS date_key,
               type, amount, payment_method, status, transaction_ts
        FROM transactions
    """, con)
    write_gz(fact_txn, "fact_transactions")

    # fact_bonus drives the bonus-cost side of NGR.
    fact_bonus = pd.read_sql("""
        SELECT bonus_id, player_id,
               substr(granted_ts,1,10) AS date_key,
               bonus_type, amount, wagering_requirement, status, granted_ts
        FROM bonuses
    """, con)
    write_gz(fact_bonus, "fact_bonus")

    con.close()
    print("done.")


if __name__ == "__main__":
    main()
