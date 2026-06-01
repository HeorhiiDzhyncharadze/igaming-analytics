-- ===========================================================================
-- 01_schema.sql — physical schema for igaming.db (SQLite)
--
-- SQLite has no native DATE/DATETIME type; timestamps are stored as ISO-8601
-- TEXT (e.g. '2025-06-01T13:22:05') and queried with date()/strftime().
-- Tables are created empty here; scripts/load_to_sqlite.py appends the data
-- from data/raw/*.csv.gz and then builds the indexes at the bottom.
-- ===========================================================================

DROP TABLE IF EXISTS game_rounds;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS bonuses;
DROP TABLE IF EXISTS players;
DROP TABLE IF EXISTS games;

-- Dimension: one row per registered player.
CREATE TABLE players (
    player_id           INTEGER PRIMARY KEY,
    registration_date   TEXT    NOT NULL,
    country             TEXT,              -- nullable: a few exports miss it
    age                 INTEGER,
    gender              TEXT,              -- nullable
    device              TEXT,              -- nullable
    acquisition_channel TEXT,
    vip_level           INTEGER NOT NULL
);

-- Dimension: game catalogue.
CREATE TABLE games (
    game_id   INTEGER PRIMARY KEY,
    game_name TEXT NOT NULL,
    game_type TEXT NOT NULL,              -- slot | table | live
    provider  TEXT NOT NULL,
    rtp       REAL NOT NULL               -- theoretical return-to-player, 0-1
);

-- Fact: one row per played round (~4.9M).
CREATE TABLE game_rounds (
    round_id   INTEGER PRIMARY KEY,
    player_id  INTEGER NOT NULL REFERENCES players(player_id),
    game_id    INTEGER NOT NULL REFERENCES games(game_id),
    bet_amount REAL    NOT NULL,
    win_amount REAL    NOT NULL,
    round_ts   TEXT    NOT NULL
);

-- Fact: cash movements (deposits & withdrawals).
CREATE TABLE transactions (
    transaction_id INTEGER PRIMARY KEY,
    player_id      INTEGER NOT NULL REFERENCES players(player_id),
    type           TEXT    NOT NULL,      -- deposit | withdrawal
    amount         REAL    NOT NULL,
    payment_method TEXT,
    status         TEXT    NOT NULL,      -- completed | pending | failed
    transaction_ts TEXT    NOT NULL
);

-- Fact: bonuses granted to players.
CREATE TABLE bonuses (
    bonus_id             INTEGER PRIMARY KEY,
    player_id            INTEGER NOT NULL REFERENCES players(player_id),
    bonus_type           TEXT    NOT NULL, -- welcome | reload | free_spins | cashback
    amount               REAL    NOT NULL,
    wagering_requirement INTEGER,
    status               TEXT    NOT NULL, -- completed | active | expired | forfeited
    granted_ts           TEXT    NOT NULL
);
