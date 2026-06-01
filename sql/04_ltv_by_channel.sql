-- ===========================================================================
-- 04 — Player lifetime value (LTV) by acquisition channel
--
-- LTV here = net gaming revenue the player has generated to date:
--     player NGR = SUM(bets - wins)  -  SUM(bonuses granted)
-- Aggregated by the channel that acquired the player, so we can compare which
-- channels bring the most valuable players (not just the most players).
--
-- LEFT JOINs keep players who never bet / never got a bonus (LTV contribution 0),
-- which matters for an honest per-player average.
-- ===========================================================================
WITH player_ggr AS (
    SELECT p.player_id,
           p.acquisition_channel,
           COALESCE(SUM(r.bet_amount - r.win_amount), 0) AS ggr
    FROM players p
    LEFT JOIN game_rounds r ON r.player_id = p.player_id
    GROUP BY p.player_id, p.acquisition_channel
),
player_bonus AS (
    SELECT player_id, SUM(amount) AS bonus_cost
    FROM bonuses
    GROUP BY player_id
),
player_ltv AS (
    SELECT g.acquisition_channel,
           g.player_id,
           g.ggr - COALESCE(b.bonus_cost, 0) AS ltv
    FROM player_ggr g
    LEFT JOIN player_bonus b ON b.player_id = g.player_id
)
SELECT acquisition_channel,
       COUNT(*)                              AS players,
       ROUND(SUM(ltv), 2)                    AS total_ltv,
       ROUND(AVG(ltv), 2)                    AS avg_ltv_per_player,
       ROUND(SUM(CASE WHEN ltv > 0 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1)
                                             AS pct_net_positive_players
FROM player_ltv
GROUP BY acquisition_channel
ORDER BY avg_ltv_per_player DESC;
