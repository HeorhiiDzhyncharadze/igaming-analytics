# Power BI Dashboard — Build Guide

This folder is a ready-to-build Power BI package. A `.pbix` file can't be
generated programmatically, so instead you get the **clean star-schema data**
([`data/`](data/)), the **measures** ([`dax_measures.md`](dax_measures.md)), and
the step-by-step build + layout below. Following it reproduces a 4-page report.

---

## 1. Load the data

The CSVs are gzipped to fit GitHub's 100MB limit. Two options:

- **Recommended:** extract the six `.csv.gz` files in [`data/`](data/) (7-Zip,
  WinRAR, or `gzip -d`) and *Get Data → Text/CSV* each one.
- **Or** connect Power BI directly to the rebuilt SQLite DB
  (`data/igaming.db` after running `scripts/load_to_sqlite.py`) via an ODBC
  SQLite driver.

Tables: `dim_player`, `dim_game`, `dim_date`, `fact_rounds`,
`fact_transactions`, `fact_bonus`.

## 2. Model (star schema)

Create these relationships (all single-direction, one-to-many from dim to fact):

| From (1) | To (many) |
|----------|-----------|
| `dim_date[date_key]` | `fact_rounds[date_key]` |
| `dim_date[date_key]` | `fact_transactions[date_key]` |
| `dim_date[date_key]` | `fact_bonus[date_key]` |
| `dim_player[player_id]` | `fact_rounds[player_id]` |
| `dim_player[player_id]` | `fact_transactions[player_id]` |
| `dim_player[player_id]` | `fact_bonus[player_id]` |
| `dim_game[game_id]` | `fact_rounds[game_id]` |

Then: select `dim_date` → **Modeling → Mark as date table** (`date_key`).
Add the calculated columns noted in `dax_measures.md` (`Hour` on `fact_rounds`,
`Reg Month Index` on `dim_player`).

## 3. Add measures

Create a `_Measures` table (Enter Data → blank) and paste every measure from
[`dax_measures.md`](dax_measures.md). Set currency/percent formats.

## 4. Theme

Dark-blue accent (`#1F3864`) to match the Excel deliverable; consistent KPI card
style; one accent colour for highlights. Keep each page to a single message.

---

## Page 1 — Executive Overview

| Visual | Measure(s) | Chart type |
|--------|-----------|------------|
| KPI cards (row) | `GGR`, `NGR`, `Active Players`, `ARPU`, `Net Cash Flow` | Card |
| GGR & NGR trend | `GGR`, `NGR` by `dim_date[year_month]` | Line chart |
| Revenue by channel | `Total LTV` by `dim_player[acquisition_channel]` | Bar (horizontal) |
| Player mix | `Active Players` by `dim_player[device]` | Donut |
| Month slicer | `dim_date[year_month]` | Slicer |

Message: *Is the business growing and where does revenue come from?*

## Page 2 — Player Behavior

| Visual | Measure(s) | Chart type |
|--------|-----------|------------|
| Cohort retention | `Cohort Retention %` by Reg Month (rows) × month (cols) | Matrix + colour-scale background |
| LTV by channel | `LTV per Player`, `Total LTV` by `acquisition_channel` | Clustered bar |
| Acquisition funnel | `Registered Players`, `Depositing Players`, `Active Players` | Funnel |
| ARPU by VIP | `ARPU` by `dim_player[vip_level]` | Column |
| Age / gender split | `Active Players` by `age_band`, `gender` | Stacked column |

Message: *Who are the players, do they stick, and what are they worth?*

## Page 3 — Game Performance

| Visual | Measure(s) | Chart type |
|--------|-----------|------------|
| Top games by GGR | `GGR` by `dim_game[game_name]` (Top 15) | Bar |
| Game-type mix | `GGR`, `Total Rounds` by `dim_game[game_type]` | Donut + column |
| Hold % vs RTP | `Hold %` and avg `rtp` by `game_type` | Clustered column |
| Provider breakdown | `GGR` by `dim_game[provider]` | Treemap |
| Reach vs revenue | `Active Players` (x) vs `GGR` (y) per game | Scatter |

Message: *Which games and providers drive revenue vs. just reach?*

## Page 4 — Responsible Gambling

| Visual | Measure(s) | Chart type |
|--------|-----------|------------|
| Flagged players | `Flagged Players` | Card (alert styling) |
| Night-play share | `Night Play %` by `dim_player[player_id]` (top) | Bar |
| Deposit vs withdrawal | `Total Deposits`, `Total Withdrawals` by `vip_level` | Clustered column |
| Withdrawal ratio | `Withdrawal Ratio` by player segment | Gauge / column |
| Deposit escalation | `Total Deposits` by `dim_date[year_month]` for flagged cohort | Line |
| Risk table | player_id, deposits, withdrawal ratio, night % | Table w/ conditional format |

Message: *Where are the player-protection risks, and who needs intervention?*

---

### Notes
- The Page-4 flags mirror the logic in [`../sql/09_responsible_gambling.sql`](../sql/09_responsible_gambling.sql);
  use that query to validate the Power BI numbers.
- All figures are **synthetic** — see the ethics note in the project README.
