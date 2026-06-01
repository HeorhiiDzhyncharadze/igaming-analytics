-- ===========================================================================
-- 09 — Responsible-gambling risk flags (per player)
--
-- Three independent behavioural signals, combined into a 0-3 risk_score:
--   flag_night       : >50% of rounds played 00:00-05:59 (and >=200 rounds), a
--                      proxy for compulsive late-night play.
--   flag_escalation  : a week where COMPLETED deposits jumped to >=3x the prior
--                      week AND >=200 currency units (sharp week-over-week spike).
--   flag_imbalance   : deposits >=500 but withdrawals < 10% of deposits (player
--                      keeps funding, almost never cashes out).
--
-- Hour is parsed from chars 12-13 of the ISO timestamp; weekly buckets use
-- strftime('%Y-%W'); LAG() gives the previous week's deposits for the WoW ratio.
-- Output: only flagged players, highest risk first.
-- ===========================================================================
WITH night AS (
    SELECT player_id,
           COUNT(*) AS rounds,
           SUM(CASE WHEN CAST(substr(round_ts, 12, 2) AS INTEGER) BETWEEN 0 AND 5
                    THEN 1 ELSE 0 END) AS night_rounds
    FROM game_rounds
    GROUP BY player_id
),
weekly_dep AS (
    SELECT player_id,
           strftime('%Y-%W', transaction_ts) AS wk,
           SUM(amount)                        AS dep
    FROM transactions
    WHERE type = 'deposit' AND status = 'completed'
    GROUP BY player_id, wk
),
weekly_lag AS (
    SELECT player_id, wk, dep,
           LAG(dep) OVER (PARTITION BY player_id ORDER BY wk) AS prev_dep
    FROM weekly_dep
),
escalation AS (
    SELECT player_id,
           MAX(CASE WHEN prev_dep > 0 AND dep >= 3 * prev_dep AND dep >= 200
                    THEN 1 ELSE 0 END)                          AS flag_escalation,
           ROUND(MAX(CASE WHEN prev_dep > 0 THEN dep / prev_dep END), 1) AS max_wow_growth
    FROM weekly_lag
    GROUP BY player_id
),
dep_tot AS (
    SELECT player_id, SUM(amount) AS deposits
    FROM transactions WHERE type = 'deposit' AND status = 'completed'
    GROUP BY player_id
),
wd_tot AS (
    SELECT player_id, SUM(amount) AS withdrawals
    FROM transactions WHERE type = 'withdrawal' AND status = 'completed'
    GROUP BY player_id
),
scored AS (
    SELECT p.player_id,
           p.vip_level,
           p.country,
           n.rounds,
           ROUND(100.0 * n.night_rounds / n.rounds, 1)            AS night_pct,
           ROUND(COALESCE(d.deposits, 0), 2)                      AS deposits,
           ROUND(COALESCE(w.withdrawals, 0), 2)                   AS withdrawals,
           e.max_wow_growth,
           CASE WHEN n.rounds >= 200 AND 1.0 * n.night_rounds / n.rounds > 0.5
                THEN 1 ELSE 0 END                                 AS flag_night,
           COALESCE(e.flag_escalation, 0)                         AS flag_escalation,
           CASE WHEN COALESCE(d.deposits, 0) >= 500
                     AND COALESCE(w.withdrawals, 0) < 0.1 * COALESCE(d.deposits, 0)
                THEN 1 ELSE 0 END                                 AS flag_imbalance
    FROM players p
    JOIN night   n ON n.player_id = p.player_id
    LEFT JOIN escalation e ON e.player_id = p.player_id
    LEFT JOIN dep_tot    d ON d.player_id = p.player_id
    LEFT JOIN wd_tot     w ON w.player_id = p.player_id
)
SELECT player_id, vip_level, country, rounds, night_pct,
       deposits, withdrawals, max_wow_growth,
       flag_night, flag_escalation, flag_imbalance,
       (flag_night + flag_escalation + flag_imbalance) AS risk_score
FROM scored
WHERE (flag_night + flag_escalation + flag_imbalance) > 0
ORDER BY risk_score DESC, deposits DESC
LIMIT 50;
