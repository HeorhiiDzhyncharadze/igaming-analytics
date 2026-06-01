-- ===========================================================================
-- 02 — Monthly GGR and NGR
--
--   GGR (Gross Gaming Revenue) = total bets - total wins   (what the house keeps
--                                from play, before incentives).
--   NGR (Net Gaming Revenue)   = GGR - bonus cost           (after the cost of
--                                bonuses granted that month).
--
-- Bonuses are recognised as a cost in the month they are GRANTED. Timestamps are
-- ISO-8601 TEXT, so substr(ts,1,7) yields the 'YYYY-MM' month bucket.
-- ===========================================================================
WITH ggr AS (
    SELECT substr(round_ts, 1, 7)            AS ym,
           SUM(bet_amount)                   AS bets,
           SUM(win_amount)                   AS wins,
           SUM(bet_amount - win_amount)      AS ggr
    FROM game_rounds
    GROUP BY ym
),
bonus_cost AS (
    SELECT substr(granted_ts, 1, 7) AS ym,
           SUM(amount)              AS bonus_cost
    FROM bonuses
    GROUP BY ym
)
SELECT g.ym                                              AS month,
       ROUND(g.bets, 2)                                  AS total_bets,
       ROUND(g.wins, 2)                                  AS total_wins,
       ROUND(g.ggr, 2)                                   AS ggr,
       ROUND(COALESCE(b.bonus_cost, 0), 2)               AS bonus_cost,
       ROUND(g.ggr - COALESCE(b.bonus_cost, 0), 2)       AS ngr,
       ROUND(100.0 * (g.ggr - COALESCE(b.bonus_cost, 0)) / g.ggr, 1) AS ngr_margin_pct
FROM ggr g
LEFT JOIN bonus_cost b ON b.ym = g.ym
ORDER BY g.ym;
