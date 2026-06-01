# iGaming Analytics — Player & Revenue Analytics (synthetic data)

An end-to-end analytics portfolio project on a realistic **synthetic online-casino
(iGaming)** dataset, demonstrating **Excel · SQL · Power BI** skills across the
full pipeline: data generation → SQLite warehouse → SQL analysis → Excel
reporting → Power BI star schema and dashboard design.

> ⚠️ **All data is synthetic** and generated with a fixed seed. It models
> realistic patterns (heavy-tailed player value, retention decay, RTP-consistent
> wins) but represents no real people or operator. See the [ethics note](#responsible-gambling--ethics).

## Headline results

| Metric | Value |
|--------|------:|
| Gross Gaming Revenue (GGR) | €685k |
| Net Gaming Revenue (NGR) | €587k (86% margin) |
| Net cash flow held | €405k |
| Players / active players | 5,000 / 2,917 |
| Game rounds | ~4.9M |
| GGR from the top 1% of players | **49.9%** |

Full write-up: [`docs/insights.md`](docs/insights.md).

## Skills demonstrated

- **SQL** — 8 analytical queries using CTEs and window functions: GGR/NGR, cohort
  retention, LTV by channel, acquisition funnel, top games, segment cash flow,
  churn, and responsible-gambling flags. See [`sql/`](sql).
- **Excel** — a generated `.xlsx` with **live formulas** (not pre-computed
  values), a conditional-formatting **retention heatmap**, and data bars. See
  [`excel/`](excel).
- **Power BI** — a clean **star schema**, ready-to-paste **DAX measures**, and a
  4-page **dashboard build guide**. See [`powerbi/`](powerbi).
- **Python / data engineering** — vectorized, reproducible, memory-safe data
  generation (~4.9M rows streamed month-by-month) and a chunked SQLite loader.

## Repository structure

```
igaming-analytics/
├── data/
│   ├── raw/                 # generated CSVs (gzipped)
│   └── igaming.db           # SQLite warehouse (rebuilt by the loader; git-ignored)
├── scripts/
│   ├── generate_data.py     # synthetic data generator (fixed seed)
│   ├── load_to_sqlite.py    # builds igaming.db from the CSVs
│   └── export_powerbi.py    # exports the star schema for Power BI
├── sql/                     # 01_schema + 02..09 analyses + 99_indexes
├── excel/
│   ├── build_excel.py
│   └── igaming_summary.xlsx
├── powerbi/
│   ├── data/                # star-schema CSVs (gzipped)
│   ├── dax_measures.md
│   └── README_dashboard.md
└── docs/
    ├── data_model.md        # ERD + table descriptions
    └── insights.md          # 1-page analyst report
```

## How to run

Requires Python 3.12+. Using [uv](https://docs.astral.sh/uv/) (recommended):

```bash
uv sync                                   # create .venv + install deps
uv run python scripts/generate_data.py    # (optional) regenerate the dataset
uv run python scripts/load_to_sqlite.py   # build data/igaming.db from the CSVs
uv run python excel/build_excel.py        # build excel/igaming_summary.xlsx
uv run python scripts/export_powerbi.py   # export powerbi/data/ star schema
```

Or with pip: `python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt`.

Run a SQL analysis (example):

```bash
sqlite3 data/igaming.db < sql/02_monthly_ggr_ngr.sql
```

> The committed CSVs are **gzipped** to stay under GitHub's 100MB/file limit.
> The scripts read `.gz` directly. The ~450MB SQLite DB is **not** committed —
> rebuild it in ~30s with `load_to_sqlite.py`.

## Dashboard screenshots

> Build the Power BI report from [`powerbi/README_dashboard.md`](powerbi/README_dashboard.md),
> then add screenshots here.

| Executive Overview | Player Behavior |
|---|---|
| _screenshot placeholder_ | _screenshot placeholder_ |

| Game Performance | Responsible Gambling |
|---|---|
| _screenshot placeholder_ | _screenshot placeholder_ |

## Metric glossary

| Term | Definition |
|------|------------|
| **GGR** | Gross Gaming Revenue = total bets − total wins. |
| **NGR** | Net Gaming Revenue = GGR − bonus cost. |
| **ARPU** | Average Revenue Per User = GGR / active players. |
| **LTV** | Lifetime Value = GGR contributed − bonus cost, per player. |
| **RTP** | Return To Player = theoretical % of stakes returned as wins. |
| **Hold %** | Realised house edge = GGR / total bets. |
| **Active player** | A player who placed ≥1 bet in the period. |
| **Cohort retention** | % of a registration cohort active N months after signup. |
| **VIP level** | 0 (casual) – 5 (whale), derived from player value. |

## Responsible gambling & ethics

iGaming analytics carries real-world responsibility. This project deliberately
includes a **Responsible Gambling** workstream ([`sql/09_responsible_gambling.sql`](sql/09_responsible_gambling.sql),
Power BI Page 4) that flags late-night play, sharp deposit escalation, and
deposit/withdrawal imbalance — the kind of harm indicators a real operator is
obligated to monitor and act on. The dataset is **synthetic**; nothing here
profiles real individuals. The intent is to show that revenue analytics and
player protection belong in the same report.
