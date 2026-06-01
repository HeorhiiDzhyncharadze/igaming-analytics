-- ===========================================================================
-- 99_indexes.sql — secondary indexes, applied AFTER bulk load.
-- Building indexes post-load is much faster than maintaining them per-insert,
-- and these keep the analysis queries (sql/02..09) sub-second on ~4.9M rounds.
-- ===========================================================================

CREATE INDEX IF NOT EXISTS ix_rounds_player ON game_rounds(player_id);
CREATE INDEX IF NOT EXISTS ix_rounds_game   ON game_rounds(game_id);
CREATE INDEX IF NOT EXISTS ix_rounds_ts     ON game_rounds(round_ts);

CREATE INDEX IF NOT EXISTS ix_txn_player ON transactions(player_id);
CREATE INDEX IF NOT EXISTS ix_txn_type   ON transactions(type);
CREATE INDEX IF NOT EXISTS ix_txn_ts     ON transactions(transaction_ts);

CREATE INDEX IF NOT EXISTS ix_bonus_player ON bonuses(player_id);
