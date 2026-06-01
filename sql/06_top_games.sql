-- ===========================================================================
-- 06 — Top games by revenue and by unique players
--
-- Per game: GGR (bets - wins), total rounds, and distinct players. RANK() window
-- functions give two independent leaderboards in one pass, so we can see games
-- that are big earners vs. games that are merely popular (high reach, low GGR).
-- Hold % = GGR / bets, i.e. the realised house edge for that game.
-- ===========================================================================
WITH game_stats AS (
    SELECT g.game_id,
           g.game_name,
           g.game_type,
           g.provider,
           g.rtp,
           SUM(r.bet_amount - r.win_amount) AS ggr,
           SUM(r.bet_amount)                AS bets,
           COUNT(*)                         AS rounds,
           COUNT(DISTINCT r.player_id)      AS unique_players
    FROM games g
    JOIN game_rounds r ON r.game_id = g.game_id
    GROUP BY g.game_id
)
SELECT game_name,
       game_type,
       provider,
       ROUND(ggr, 2)                                   AS ggr,
       rounds,
       unique_players,
       ROUND(100.0 * ggr / bets, 2)                    AS hold_pct,
       RANK() OVER (ORDER BY ggr DESC)                 AS rank_by_revenue,
       RANK() OVER (ORDER BY unique_players DESC)      AS rank_by_players
FROM game_stats
ORDER BY ggr DESC
LIMIT 15;
