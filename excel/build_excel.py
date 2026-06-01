"""
Build excel/igaming_summary.xlsx from data/igaming.db using openpyxl.

Three sheets:
  * KPI       — monthly base aggregates (bets, wins, bonus, active players,
                deposits) as values; GGR / NGR / ARPU / margins computed with
                REAL Excel formulas so the workbook recalculates if edited.
  * Cohort    — new-player retention triangle with a green->red colour-scale
                heatmap (conditional formatting).
  * Channel   — LTV-by-acquisition-channel summary with data-bar formatting.

Run:  python excel/build_excel.py   (or: uv run python excel/build_excel.py)
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "igaming.db"
OUT = ROOT / "excel" / "igaming_summary.xlsx"

# --- shared styles ---------------------------------------------------------- #
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
HEAD_FONT = Font(bold=True, color="FFFFFF", size=11)
TITLE_FONT = Font(bold=True, size=14, color="1F3864")
TOTAL_FONT = Font(bold=True)
CENTER = Alignment(horizontal="center", vertical="center")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
EUR = '#,##0;[Red]-#,##0'
EUR2 = '#,##0.00;[Red]-#,##0.00'


def style_header(ws, row: int, first_col: int, last_col: int) -> None:
    for c in range(first_col, last_col + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = CENTER
        cell.border = BORDER


def autosize(ws, widths: dict[int, int]) -> None:
    for col, w in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = w


# --------------------------------------------------------------------------- #
# KPI sheet
# --------------------------------------------------------------------------- #
def build_kpi(wb: Workbook, con: sqlite3.Connection) -> None:
    rows = con.execute("""
        WITH ggr AS (
            SELECT substr(round_ts,1,7) ym, SUM(bet_amount) bets, SUM(win_amount) wins,
                   COUNT(DISTINCT player_id) active
            FROM game_rounds GROUP BY ym),
        bon AS (SELECT substr(granted_ts,1,7) ym, SUM(amount) bonus FROM bonuses GROUP BY ym),
        dep AS (SELECT substr(transaction_ts,1,7) ym, COUNT(*) deposits
                FROM transactions WHERE type='deposit' AND status='completed' GROUP BY ym)
        SELECT g.ym, ROUND(g.bets,2), ROUND(g.wins,2), ROUND(COALESCE(b.bonus,0),2),
               g.active, COALESCE(d.deposits,0)
        FROM ggr g LEFT JOIN bon b ON b.ym=g.ym LEFT JOIN dep d ON d.ym=g.ym
        ORDER BY g.ym
    """).fetchall()

    ws = wb.active
    ws.title = "KPI"
    ws["A1"] = "iGaming KPI Summary — Monthly"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = "GGR = bets − wins · NGR = GGR − bonus cost · ARPU = GGR / active players"
    ws["A2"].font = Font(italic=True, color="808080")

    headers = ["Month", "Total Bets", "Total Wins", "Bonus Cost", "Active Players",
               "Deposits", "GGR", "NGR", "ARPU", "NGR Margin %"]
    hrow = 4
    for j, h in enumerate(headers, start=1):
        ws.cell(row=hrow, column=j, value=h)
    style_header(ws, hrow, 1, len(headers))

    first_data = hrow + 1
    for i, (ym, bets, wins, bonus, active, deposits) in enumerate(rows):
        r = first_data + i
        ws.cell(r, 1, ym)
        ws.cell(r, 2, bets).number_format = EUR
        ws.cell(r, 3, wins).number_format = EUR
        ws.cell(r, 4, bonus).number_format = EUR
        ws.cell(r, 5, active)
        ws.cell(r, 6, deposits)
        # --- real formulas (recalculate in Excel) ---
        ws.cell(r, 7, f"=B{r}-C{r}").number_format = EUR              # GGR
        ws.cell(r, 8, f"=G{r}-D{r}").number_format = EUR              # NGR
        ws.cell(r, 9, f"=G{r}/E{r}").number_format = EUR2            # ARPU
        ws.cell(r, 10, f"=H{r}/G{r}").number_format = "0.0%"         # NGR margin
        for c in range(1, len(headers) + 1):
            ws.cell(r, c).border = BORDER

    # totals row with SUM formulas
    last = first_data + len(rows) - 1
    tot = last + 1
    ws.cell(tot, 1, "TOTAL").font = TOTAL_FONT
    for col in (2, 3, 4, 6, 7, 8):
        L = get_column_letter(col)
        ws.cell(tot, col, f"=SUM({L}{first_data}:{L}{last})").number_format = EUR
    ws.cell(tot, 5, f"=SUM(E{first_data}:E{last})")
    ws.cell(tot, 9, f"=G{tot}/E{tot}").number_format = EUR2
    ws.cell(tot, 10, f"=H{tot}/G{tot}").number_format = "0.0%"
    for c in range(1, len(headers) + 1):
        ws.cell(tot, c).font = TOTAL_FONT
        ws.cell(tot, c).border = BORDER

    autosize(ws, {1: 10, 2: 13, 3: 13, 4: 12, 5: 14, 6: 11, 7: 13, 8: 13, 9: 11, 10: 13})
    ws.freeze_panes = "A5"


# --------------------------------------------------------------------------- #
# Cohort retention heatmap
# --------------------------------------------------------------------------- #
def build_cohort(wb: Workbook, con: sqlite3.Connection) -> None:
    data = con.execute(Path(ROOT / "sql" / "03_cohort_retention.sql").read_text(encoding="utf-8")).fetchall()
    # data: cohort_month, cohort_size, month_offset, active, retention_pct
    cohorts, sizes = [], {}
    grid: dict[tuple[str, int], float] = {}
    max_off = 0
    for cm, size, off, _act, pct in data:
        if cm not in sizes:
            cohorts.append(cm); sizes[cm] = size
        grid[(cm, off)] = pct
        max_off = max(max_off, off)

    ws = wb.create_sheet("Cohort")
    ws["A1"] = "New-Player Retention by Cohort (% of cohort active, month N)"
    ws["A1"].font = TITLE_FONT

    hrow = 3
    ws.cell(hrow, 1, "Cohort")
    ws.cell(hrow, 2, "Size")
    for off in range(max_off + 1):
        ws.cell(hrow, 3 + off, f"M{off}")
    style_header(ws, hrow, 1, 3 + max_off)

    first = hrow + 1
    for i, cm in enumerate(cohorts):
        r = first + i
        ws.cell(r, 1, cm).font = Font(bold=True)
        ws.cell(r, 2, sizes[cm]).alignment = CENTER
        for off in range(max_off + 1):
            v = grid.get((cm, off))
            cell = ws.cell(r, 3 + off)
            if v is not None:
                cell.value = v / 100.0
                cell.number_format = "0.0%"
            cell.alignment = CENTER
            cell.border = BORDER

    # Heatmap: green (high retention) -> red (low) across the triangle.
    last = first + len(cohorts) - 1
    rng = f"{get_column_letter(3)}{first}:{get_column_letter(3 + max_off)}{last}"
    ws.conditional_formatting.add(rng, ColorScaleRule(
        start_type="num", start_value=0, start_color="F8696B",
        mid_type="percentile", mid_value=50, mid_color="FFEB84",
        end_type="num", end_value=0.6, end_color="63BE7B"))

    autosize(ws, {1: 10, 2: 7, **{3 + o: 7 for o in range(max_off + 1)}})
    ws.freeze_panes = "C4"


# --------------------------------------------------------------------------- #
# Channel LTV summary
# --------------------------------------------------------------------------- #
def build_channel(wb: Workbook, con: sqlite3.Connection) -> None:
    data = con.execute(Path(ROOT / "sql" / "04_ltv_by_channel.sql").read_text(encoding="utf-8")).fetchall()
    ws = wb.create_sheet("Channel")
    ws["A1"] = "Player LTV by Acquisition Channel"
    ws["A1"].font = TITLE_FONT

    headers = ["Channel", "Players", "Total LTV", "Avg LTV / Player", "% Net-Positive"]
    hrow = 3
    for j, h in enumerate(headers, start=1):
        ws.cell(hrow, j, h)
    style_header(ws, hrow, 1, len(headers))

    first = hrow + 1
    for i, (chan, players, total, avg, pct) in enumerate(data):
        r = first + i
        ws.cell(r, 1, chan)
        ws.cell(r, 2, players)
        ws.cell(r, 3, total).number_format = EUR
        ws.cell(r, 4, avg).number_format = EUR2
        ws.cell(r, 5, pct / 100.0).number_format = "0.0%"
        for c in range(1, len(headers) + 1):
            ws.cell(r, c).border = BORDER
    last = first + len(data) - 1

    # Data bars on Avg LTV column for quick visual ranking.
    ws.conditional_formatting.add(
        f"D{first}:D{last}",
        DataBarRule(start_type="min", end_type="max", color="5B9BD5"))

    autosize(ws, {1: 14, 2: 9, 3: 13, 4: 16, 5: 14})
    ws.freeze_panes = "A4"


def main() -> None:
    con = sqlite3.connect(DB)
    wb = Workbook()
    build_kpi(wb, con)
    build_cohort(wb, con)
    build_channel(wb, con)
    con.close()
    wb.save(OUT)
    print(f"wrote {OUT}  ({OUT.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
