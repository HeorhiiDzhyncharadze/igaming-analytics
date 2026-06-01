-- ===========================================================================
-- 07 — Average deposit/withdrawal & net cash flow per player segment
--
-- Segment = VIP level (0 = casual ... 5 = whale). Only COMPLETED transactions
-- count as real cash movement. Net cash flow per player = deposits - withdrawals
-- (positive = money the operator is holding, i.e. player is net-funding).
-- Per-player averages use the full segment population (LEFT JOIN), so players
-- with no transactions correctly contribute 0.
-- ===========================================================================
WITH deposits AS (
    SELECT player_id, SUM(amount) AS dep_total, COUNT(*) AS dep_cnt
    FROM transactions
    WHERE type = 'deposit' AND status = 'completed'
    GROUP BY player_id
),
withdrawals AS (
    SELECT player_id, SUM(amount) AS wd_total, COUNT(*) AS wd_cnt
    FROM transactions
    WHERE type = 'withdrawal' AND status = 'completed'
    GROUP BY player_id
)
SELECT p.vip_level,
       COUNT(*)                                                     AS players,
       ROUND(AVG(COALESCE(d.dep_total, 0)), 2)                      AS avg_deposits_per_player,
       ROUND(AVG(COALESCE(w.wd_total, 0)), 2)                       AS avg_withdrawals_per_player,
       ROUND(SUM(COALESCE(d.dep_total, 0)) / NULLIF(SUM(COALESCE(d.dep_cnt, 0)), 0), 2)
                                                                    AS avg_deposit_amount,
       ROUND(AVG(COALESCE(d.dep_total, 0) - COALESCE(w.wd_total, 0)), 2)
                                                                    AS avg_net_cashflow,
       ROUND(SUM(COALESCE(d.dep_total, 0) - COALESCE(w.wd_total, 0)), 2)
                                                                    AS total_net_cashflow
FROM players p
LEFT JOIN deposits   d ON d.player_id = p.player_id
LEFT JOIN withdrawals w ON w.player_id = p.player_id
GROUP BY p.vip_level
ORDER BY p.vip_level;
