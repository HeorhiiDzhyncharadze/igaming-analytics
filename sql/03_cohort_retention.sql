-- ===========================================================================
-- 03 — New-player monthly cohort retention
--
-- Cohort = the calendar month a player registered. For each cohort we measure,
-- at month-offset N after signup, the share of that cohort who placed >=1 bet.
--   month_offset 0 = registration month (activation; < 100% because not everyone
--                    deposits & plays right away)
--   month_offset N = N months later.
--
-- Month index trick: year*12 + month gives a contiguous integer per month, so
-- the offset is a simple subtraction. The result is the classic retention
-- triangle that the Excel/Power BI heatmaps render.
-- ===========================================================================
WITH cohort AS (
    SELECT player_id,
           substr(registration_date, 1, 7) AS cohort_month,
           CAST(substr(registration_date, 1, 4) AS INTEGER) * 12
               + CAST(substr(registration_date, 6, 2) AS INTEGER) AS reg_idx
    FROM players
),
activity AS (   -- distinct months in which each player was active
    SELECT DISTINCT player_id,
           CAST(substr(round_ts, 1, 4) AS INTEGER) * 12
               + CAST(substr(round_ts, 6, 2) AS INTEGER) AS act_idx
    FROM game_rounds
),
cohort_size AS (
    SELECT cohort_month, COUNT(*) AS players
    FROM cohort
    GROUP BY cohort_month
),
retained AS (
    SELECT c.cohort_month,
           a.act_idx - c.reg_idx          AS month_offset,
           COUNT(DISTINCT c.player_id)     AS active_players
    FROM cohort c
    JOIN activity a ON a.player_id = c.player_id
    WHERE a.act_idx >= c.reg_idx          -- ignore the rare pre-reg edge
    GROUP BY c.cohort_month, month_offset
)
SELECT r.cohort_month,
       s.players                                          AS cohort_size,
       r.month_offset,
       r.active_players,
       ROUND(100.0 * r.active_players / s.players, 1)      AS retention_pct
FROM retained r
JOIN cohort_size s ON s.cohort_month = r.cohort_month
ORDER BY r.cohort_month, r.month_offset;
