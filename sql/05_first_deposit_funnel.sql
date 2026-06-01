-- ===========================================================================
-- 05 — First-deposit funnel: registered -> first deposit -> first bet
--
-- Three stages, each counting DISTINCT players:
--   1. registered        : every player.
--   2. deposited         : >=1 COMPLETED deposit (pending/failed don't count).
--   3. placed_first_bet  : >=1 game round.
-- pct_of_registered = stage / registered ; pct_of_prev = stage / previous stage
-- (the step-to-step conversion). The `ord` column just preserves funnel order.
-- ===========================================================================
WITH f AS (
    SELECT
        (SELECT COUNT(*) FROM players)                                AS registered,
        (SELECT COUNT(DISTINCT player_id) FROM transactions
             WHERE type = 'deposit' AND status = 'completed')         AS deposited,
        (SELECT COUNT(DISTINCT player_id) FROM game_rounds)           AS placed_first_bet
)
SELECT 1 AS ord, 'registered'       AS stage, registered       AS players,
       100.0                                            AS pct_of_registered,
       100.0                                            AS pct_of_prev
FROM f
UNION ALL
SELECT 2, 'deposited', deposited,
       ROUND(100.0 * deposited / registered, 1),
       ROUND(100.0 * deposited / registered, 1)
FROM f
UNION ALL
SELECT 3, 'placed_first_bet', placed_first_bet,
       ROUND(100.0 * placed_first_bet / registered, 1),
       ROUND(100.0 * placed_first_bet / deposited, 1)
FROM f
ORDER BY ord;
