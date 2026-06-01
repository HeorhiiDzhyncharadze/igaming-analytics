-- ===========================================================================
-- 08 — Churn indicators: previously-active players now inactive 30+ days
--
-- "Now" = the latest round timestamp in the dataset (data end). A player is
-- churned if their last bet was more than 30 days before that reference date.
-- We compare on the date portion (substr(ts,1,10)) so the 'T'-separated round
-- timestamps and SQLite's date() output line up as 'YYYY-MM-DD' strings.
-- Broken out by VIP segment because losing a whale matters more than a casual.
-- ===========================================================================
WITH last_activity AS (
    SELECT player_id,
           MAX(round_ts) AS last_ts,
           COUNT(*)      AS lifetime_rounds
    FROM game_rounds
    GROUP BY player_id
),
ref AS (
    SELECT date(MAX(round_ts), '-30 days') AS cutoff
    FROM game_rounds
),
flagged AS (
    SELECT la.player_id,
           p.vip_level,
           substr(la.last_ts, 1, 10) AS last_active_date,
           CASE WHEN substr(la.last_ts, 1, 10) < (SELECT cutoff FROM ref)
                THEN 1 ELSE 0 END     AS churned
    FROM last_activity la
    JOIN players p ON p.player_id = la.player_id
)
SELECT vip_level,
       COUNT(*)                                          AS active_players,
       SUM(churned)                                      AS churned_30d,
       ROUND(100.0 * SUM(churned) / COUNT(*), 1)         AS churn_rate_pct
FROM flagged
GROUP BY vip_level

UNION ALL

SELECT NULL                                              AS vip_level,
       COUNT(*),
       SUM(churned),
       ROUND(100.0 * SUM(churned) / COUNT(*), 1)
FROM flagged
ORDER BY vip_level;
