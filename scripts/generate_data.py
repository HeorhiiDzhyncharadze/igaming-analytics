"""
Synthetic iGaming dataset generator.

Design goals (see docs/data_model.md):
  * Realistic, NOT uniform: heavy-tailed player value (a few "whales" dominate),
    retention that decays with tenure, mild registration seasonality.
  * Reproducible: single fixed SEED drives one numpy Generator.
  * Memory-safe on a laptop: game_rounds (~5M rows) is generated and streamed to
    CSV one calendar month at a time, so we never hold the whole fact table in RAM.
    Peak footprint stays well under 2 GB.

Output: five CSVs in data/raw/.

Tables: players, games, game_rounds, transactions, bonuses.
"""

from __future__ import annotations

import gzip
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
SEED = 42
N_PLAYERS = 5_000
N_GAMES = 43  # curated themed names below: 28 slots + 7 table + 8 live

# 12-month observation window (inclusive of start month, exclusive end).
PERIOD_START = np.datetime64("2025-06-01T00:00:00", "s")
PERIOD_END = np.datetime64("2026-06-01T00:00:00", "s")  # exclusive upper bound

# Calibration knob for total game_rounds volume. Tuned to land near ~5M rounds.
ROUND_INTENSITY = 330.0

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

rng = np.random.default_rng(SEED)


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def month_starts() -> np.ndarray:
    """First instant of each of the 12 months in the window (datetime64[s])."""
    return np.array(
        [PERIOD_START.astype("datetime64[M]") + np.timedelta64(i, "M") for i in range(12)],
        dtype="datetime64[s]",
    )


def combine_dt(days: np.ndarray, hours: np.ndarray, minutes: np.ndarray, secs: np.ndarray) -> np.ndarray:
    """Combine a datetime64[D] day array with integer h/m/s arrays -> datetime64[s]."""
    base = days.astype("datetime64[s]")
    return (
        base
        + hours * np.timedelta64(1, "h")
        + minutes * np.timedelta64(1, "m")
        + secs * np.timedelta64(1, "s")
    )


def lognormal(mean_log: float, sigma: float, size) -> np.ndarray:
    return rng.lognormal(mean=mean_log, sigma=sigma, size=size)


def gzip_and_remove(path: Path) -> float:
    """Compress a CSV to single-member .gz, delete the plain file. Returns MB."""
    gz = path.with_suffix(path.suffix + ".gz")
    with open(path, "rb") as src, gzip.open(gz, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst, length=1 << 20)
    path.unlink()
    return gz.stat().st_size / 1024 / 1024


# --------------------------------------------------------------------------- #
# 1. players
# --------------------------------------------------------------------------- #
COUNTRIES = ["DE", "UK", "CA", "SE", "FI", "NO", "AT", "NZ", "IE", "PL"]
COUNTRY_W = np.array([22, 18, 14, 10, 8, 7, 6, 6, 5, 4], dtype=float)
CHANNELS = ["organic", "paid_search", "affiliate", "social", "referral", "email"]
CHANNEL_W = np.array([28, 22, 20, 14, 9, 7], dtype=float)
# Relative monetary value per channel (affiliate/paid bring higher-value players).
CHANNEL_VALUE = {"organic": 1.0, "paid_search": 1.15, "affiliate": 1.35,
                 "social": 0.85, "referral": 1.05, "email": 0.95}
DEVICES = ["mobile", "desktop", "tablet"]
DEVICE_W = np.array([62, 30, 8], dtype=float)
GENDERS = ["M", "F", "Other"]
GENDER_W = np.array([58, 39, 3], dtype=float)
# Mild registration seasonality across the 12 months (Dec/Jan peak, summer dip).
REG_MONTH_W = np.array([6, 6, 7, 8, 9, 11, 12, 11, 9, 8, 7, 6], dtype=float)


def make_players() -> tuple[pd.DataFrame, dict]:
    pid = np.arange(1, N_PLAYERS + 1)

    # Registration month (seasonal) + random day within that month.
    starts = month_starts()
    reg_month_idx = rng.choice(12, size=N_PLAYERS, p=REG_MONTH_W / REG_MONTH_W.sum())
    days_in_month = ((starts.astype("datetime64[M]") + 1).astype("datetime64[D]")
                     - starts.astype("datetime64[D]")).astype(int)
    day_off = (rng.random(N_PLAYERS) * days_in_month[reg_month_idx]).astype(int)
    reg_day = starts[reg_month_idx].astype("datetime64[D]") + day_off.astype("timedelta64[D]")
    reg_ts = combine_dt(reg_day,
                        rng.integers(8, 23, N_PLAYERS),
                        rng.integers(0, 60, N_PLAYERS),
                        rng.integers(0, 60, N_PLAYERS))

    country = rng.choice(COUNTRIES, N_PLAYERS, p=COUNTRY_W / COUNTRY_W.sum())
    channel = rng.choice(CHANNELS, N_PLAYERS, p=CHANNEL_W / CHANNEL_W.sum())
    device = rng.choice(DEVICES, N_PLAYERS, p=DEVICE_W / DEVICE_W.sum())
    gender = rng.choice(GENDERS, N_PLAYERS, p=GENDER_W / GENDER_W.sum())
    # Age skewed toward 25-45, clipped to legal range.
    age = np.clip(rng.normal(36, 11, N_PLAYERS), 18, 80).astype(int)

    # Latent per-player value (heavy tail). Drives bet size, deposits, rounds.
    base_value = lognormal(0.0, 1.05, N_PLAYERS)
    value = base_value * np.array([CHANNEL_VALUE[c] for c in channel])

    # VIP level derived from value percentile (most players 0-1, few 4-5 whales).
    q = pd.Series(value).rank(pct=True).to_numpy()
    vip = np.select(
        [q > 0.995, q > 0.97, q > 0.90, q > 0.75, q > 0.45],
        [5, 4, 3, 2, 1], default=0,
    ).astype(int)

    # Retention stickiness (whales churn slower) and night-owl / risky subset.
    stickiness = np.clip(0.45 + 0.12 * np.log1p(value), 0.4, 0.9)
    risky = rng.random(N_PLAYERS) < 0.045  # ~4.5% flagged for RG scenarios

    df = pd.DataFrame({
        "player_id": pid,
        "registration_date": reg_ts,
        "country": country,
        "age": age,
        "gender": gender,
        "device": device,
        "acquisition_channel": channel,
        "vip_level": vip,
    })

    # --- Data-quality quirks: sprinkle a few NULLs (real exports are messy) ---
    def nullify(col: str, frac: float):
        mask = rng.random(N_PLAYERS) < frac
        df.loc[mask, col] = None
    nullify("country", 0.015)
    nullify("device", 0.020)
    nullify("gender", 0.010)

    latent = {
        "value": value, "vip": vip, "stickiness": stickiness, "risky": risky,
        "reg_ts": reg_ts, "reg_month_idx": reg_month_idx, "channel": channel,
        # Average bet size per player (heavy tail), floor 0.10.
        "bet_scale": np.maximum(0.10, lognormal(-0.6, 0.7, N_PLAYERS) * (0.7 + 0.5 * value)),
    }
    return df, latent


# --------------------------------------------------------------------------- #
# 2. games
# --------------------------------------------------------------------------- #
SLOT_NAMES = ["Book of Embers", "Gonzo Trail", "Starlight Reels", "Sweet Bonanza",
              "Wolf Gold Rush", "Dead Pirate's Loot", "Fruit Frenzy", "Mega Moolah Lite",
              "Buffalo Thunder", "Egyptian Gold", "Wild West Tales", "Cosmic Spins",
              "Reactoonz Storm", "Jammin' Jars 2", "Big Bass Splash", "Dragon's Hoard",
              "Aztec Riches", "Vikings Go Berserk", "Razor Returns", "Money Train",
              "Bonanza Falls", "Joker's Jewels", "Mystic Fortune", "Pyramid Rush",
              "Neon Nights", "Treasure Cove", "Lucky Lanterns", "Crystal Cavern"]
TABLE_NAMES = ["European Roulette", "American Roulette", "Blackjack Classic",
               "Baccarat Pro", "Casino Hold'em", "Three Card Poker", "Pai Gow"]
LIVE_NAMES = ["Lightning Roulette", "Crazy Time", "Live Blackjack VIP",
              "Monopoly Live", "Dream Catcher", "Live Baccarat Squeeze",
              "Mega Wheel Live", "Football Studio"]
PROVIDERS = ["NetEnt", "Pragmatic Play", "Evolution", "Play'n GO",
             "Microgaming", "Red Tiger", "Big Time Gaming"]


def make_games() -> pd.DataFrame:
    rows = []
    gid = 1
    for name in SLOT_NAMES:
        rows.append((gid, name, "slot", round(float(rng.uniform(0.94, 0.97)), 4)))
        gid += 1
    for name in TABLE_NAMES:
        rows.append((gid, name, "table", round(float(rng.uniform(0.97, 0.99)), 4)))
        gid += 1
    for name in LIVE_NAMES:
        rows.append((gid, name, "live", round(float(rng.uniform(0.96, 0.985)), 4)))
        gid += 1
    df = pd.DataFrame(rows, columns=["game_id", "game_name", "game_type", "rtp"])
    df = df.iloc[:N_GAMES].copy()
    df["provider"] = rng.choice(PROVIDERS, len(df))
    return df[["game_id", "game_name", "game_type", "provider", "rtp"]]


# --------------------------------------------------------------------------- #
# 3. transactions — deposits (pass 1) ; withdrawals appended later (pass 2)
# --------------------------------------------------------------------------- #
PAYMENTS = ["card", "ewallet", "bank_transfer", "crypto", "apple_pay"]
PAYMENT_W = np.array([40, 28, 14, 10, 8], dtype=float)
DEP_STATUS = ["completed", "pending", "failed"]
DEP_STATUS_W = np.array([0.95, 0.03, 0.02])


def make_deposits(latent: dict):
    """Returns (deposits_df, first_deposit_ts[N_PLAYERS] datetime64 or NaT, is_depositor mask)."""
    value, channel = latent["value"], latent["channel"]
    reg_ts, risky = latent["reg_ts"], latent["risky"]

    # Conversion to first deposit: higher-value & paid/affiliate channels convert more.
    conv_base = 0.55 + 0.06 * np.log1p(value)
    chan_bonus = np.array([0.08 if c in ("paid_search", "affiliate") else 0.0 for c in channel])
    is_depositor = rng.random(N_PLAYERS) < np.clip(conv_base + chan_bonus, 0.4, 0.9)

    dep_idx = np.where(is_depositor)[0]
    # Number of deposits per depositor: at least 1, more for high-value players.
    n_dep = 1 + rng.poisson(np.clip(0.8 + 0.6 * value[dep_idx], 0.5, 25))[: len(dep_idx)]

    # First deposit lands 0-10 days after registration.
    first_dep = (reg_ts[dep_idx]
                 + (rng.random(len(dep_idx)) * 10 * 86400).astype("timedelta64[s]"))
    first_dep = np.minimum(first_dep, PERIOD_END - np.timedelta64(1, "s"))

    # Expand to one row per deposit.
    player_id = np.repeat(dep_idx + 1, n_dep)
    fd_rep = np.repeat(first_dep, n_dep)
    risky_rep = np.repeat(risky[dep_idx], n_dep)

    # Mark the first deposit of each player (offset fraction 0); others spread later.
    starts = np.concatenate([[0], np.cumsum(n_dep)[:-1]])
    is_first = np.zeros(player_id.shape, dtype=bool)
    is_first[starts] = True
    frac = rng.random(player_id.shape)
    frac[is_first] = 0.0
    span = (PERIOD_END - fd_rep).astype("timedelta64[s]").astype("int64")
    ts = fd_rep + (frac * span).astype("int64").astype("timedelta64[s]")

    # Amount: lognormal scaled by value; risky players escalate over time (WoW spike).
    val_rep = np.repeat(value[dep_idx], n_dep)
    amount = np.maximum(5.0, lognormal(2.7, 0.8, player_id.shape) * (0.6 + 0.4 * val_rep))
    amount = np.where(risky_rep, amount * (1.0 + 2.2 * frac), amount)
    amount = np.round(amount, 2)

    pay = rng.choice(PAYMENTS, player_id.shape, p=PAYMENT_W / PAYMENT_W.sum())
    status = rng.choice(DEP_STATUS, player_id.shape, p=DEP_STATUS_W)

    df = pd.DataFrame({
        "player_id": player_id,
        "type": "deposit",
        "amount": amount,
        "payment_method": pay,
        "status": status,
        "transaction_ts": ts,
    })

    first_dep_full = np.full(N_PLAYERS, np.datetime64("NaT", "s"))
    first_dep_full[dep_idx] = first_dep
    return df, first_dep_full, is_depositor


# --------------------------------------------------------------------------- #
# 4. game_rounds — streamed month-by-month (the heavy table)
# --------------------------------------------------------------------------- #
# Hour-of-day weights: normal players peak in the evening; risky players skew
# to late-night hours (drives the responsible-gambling "night activity" flag).
HOURS = np.arange(24)
_norm = np.array([2, 1, 1, 1, 1, 1, 2, 3, 4, 4, 5, 6, 6, 6, 6, 7, 8, 9, 11, 12, 12, 10, 7, 4], float)
# Risky cohort: hours 00:00-05:59 dominate (~55% of play) -> clears the >50%
# late-night flag in sql/09 for a meaningful share of flagged players.
_night = np.array([20, 22, 22, 20, 16, 10, 3, 2, 2, 2, 2, 3, 3, 3, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10], float)
HOUR_W_NORM = _norm / _norm.sum()
HOUR_W_NIGHT = _night / _night.sum()


def make_game_rounds(games: pd.DataFrame, latent: dict, first_dep: np.ndarray) -> dict:
    """Stream rounds to CSV one month at a time. Returns per-player bet/win totals."""
    out_path = RAW_DIR / "game_rounds.csv"
    starts = month_starts()

    value, risky = latent["value"], latent["risky"]
    stickiness, bet_scale = latent["stickiness"], latent["bet_scale"]
    reg_month_idx = latent["reg_month_idx"]

    # Game popularity (slots dominate traffic) and RTP lookup.
    gtype = games["game_type"].to_numpy()
    pop = np.where(gtype == "slot", 5.0, np.where(gtype == "table", 1.5, 2.0))
    pop = pop / pop.sum()
    game_ids = games["game_id"].to_numpy()
    rtp = games["rtp"].to_numpy()

    # First deposit as month index (rounds only possible from that month onward).
    fd_month = np.full(N_PLAYERS, 99, dtype=int)
    has_dep = ~np.isnat(first_dep)
    fd_month[has_dep] = ((first_dep[has_dep].astype("datetime64[M]")
                          - PERIOD_START.astype("datetime64[M]")) / np.timedelta64(1, "M")).astype(int)

    total_bet = np.zeros(N_PLAYERS)
    total_win = np.zeros(N_PLAYERS)
    round_id = 0
    grand_total = 0
    wrote_header = False
    tau = 5.0  # retention decay constant (months)

    for m in range(12):
        m_start = starts[m]
        m_end = (m_start.astype("datetime64[M]") + 1).astype("datetime64[s]")
        m_end = min(m_end, PERIOD_END)

        # Eligible = has deposited by this month.
        tenure = m - np.maximum(reg_month_idx, fd_month)
        eligible = (fd_month <= m) & has_dep
        # Active probability decays with tenure; whales stickier; floored.
        p_active = np.where(eligible, np.clip(stickiness * np.exp(-tenure / tau) + 0.06, 0, 0.97), 0)
        active = rng.random(N_PLAYERS) < p_active
        act_idx = np.where(active)[0]
        if act_idx.size == 0:
            continue

        # Rounds this month per active player: heavy-tailed via Poisson on a
        # value-scaled lambda, with a small late-tenure engagement decay.
        lam = ROUND_INTENSITY * value[act_idx] * (0.6 + 0.4 * np.exp(-tenure[act_idx] / 8.0))
        n_rounds = rng.poisson(np.clip(lam, 0.3, 12000)).astype(int)
        keep = n_rounds > 0
        act_idx, n_rounds = act_idx[keep], n_rounds[keep]
        if act_idx.size == 0:
            continue

        total = int(n_rounds.sum())
        pl = np.repeat(act_idx, n_rounds)          # 0-based player index per round
        pid_col = pl + 1

        # Timestamps within [max(month_start, first_deposit), month_end).
        win_start = np.maximum(m_start, first_dep[pl].astype("datetime64[s]"))
        start_day = win_start.astype("datetime64[D]")
        end_day = (m_end - np.timedelta64(1, "s")).astype("datetime64[D]")
        ndays = np.maximum(1, (end_day - start_day).astype(int) + 1)
        day = start_day + (rng.random(total) * ndays).astype(int).astype("timedelta64[D]")
        # Hour distribution depends on risky flag of the round's player.
        rsk = risky[pl]
        u = rng.random(total)
        hour = np.where(rsk,
                        np.searchsorted(np.cumsum(HOUR_W_NIGHT), u),
                        np.searchsorted(np.cumsum(HOUR_W_NORM), u)).astype(int)
        ts = combine_dt(day, np.clip(hour, 0, 23),
                        rng.integers(0, 60, total), rng.integers(0, 60, total))
        ts = np.clip(ts, win_start, m_end - np.timedelta64(1, "s"))

        # Game + bet + win.
        gsel = rng.choice(len(game_ids), total, p=pop)
        gid_col = game_ids[gsel]
        bet = np.round(np.maximum(0.10, np.repeat(bet_scale[act_idx], n_rounds)
                                  * lognormal(0.0, 0.45, total)), 2)
        # Win respects each game's RTP on average: mixture of zero-win and
        # exponential payouts with E[payout per bet] == rtp.
        p_hit = 0.32
        r = rtp[gsel]
        hit = rng.random(total) < p_hit
        payout = np.where(hit, rng.exponential(r / p_hit, total), 0.0)
        payout = np.minimum(payout, 5000.0)  # cap absurd multipliers
        win = np.round(bet * payout, 2)

        np.add.at(total_bet, pl, bet)
        np.add.at(total_win, pl, win)

        rids = np.arange(round_id + 1, round_id + 1 + total)
        round_id += total
        grand_total += total

        batch = pd.DataFrame({
            "round_id": rids,
            "player_id": pid_col,
            "game_id": gid_col,
            "bet_amount": bet,
            "win_amount": win,
            "round_ts": ts,
        })
        batch.to_csv(out_path, mode="a", header=not wrote_header, index=False)
        wrote_header = True
        print(f"  month {m + 1:>2}/12: {total:>9,} rounds  (cumulative {grand_total:,})")

    return {"total_bet": total_bet, "total_win": total_win, "n_rounds": grand_total}


# --------------------------------------------------------------------------- #
# 5. withdrawals (pass 2) — depend on accumulated wins
# --------------------------------------------------------------------------- #
WD_STATUS = ["completed", "pending", "failed"]
WD_STATUS_W = np.array([0.90, 0.06, 0.04])


def make_withdrawals(latent: dict, first_dep: np.ndarray, totals: dict,
                     deposits_per_player: np.ndarray, n_dep_rows: int) -> pd.DataFrame:
    """
    A player can only cash out money that is actually in their account:
        balance = completed_deposits + (total_win - total_bet)   floored at 0.
    Losing players (the majority, by house edge) drain to ~0 and withdraw little
    or nothing; net winners can withdraw more than they deposited. This keeps the
    operator net-positive in aggregate while still producing realistic payouts.
    """
    has_dep = ~np.isnat(first_dep)
    net_gaming = totals["total_win"] - totals["total_bet"]      # usually negative
    balance = np.maximum(0.0, deposits_per_player + net_gaming)

    # Probability of withdrawing rises with available balance.
    p_wd = np.where(has_dep & (balance > 20),
                    np.clip(0.30 + 0.18 * np.log1p(balance / 100.0), 0, 0.85), 0)
    withdraws = rng.random(N_PLAYERS) < p_wd
    wd_idx = np.where(withdraws)[0]
    n_wd = 1 + rng.poisson(0.6, wd_idx.size)

    player_id = np.repeat(wd_idx + 1, n_wd)
    fd_rep = np.repeat(first_dep[wd_idx].astype("datetime64[s]"), n_wd)
    span = (PERIOD_END - fd_rep).astype("timedelta64[s]").astype("int64")
    ts = fd_rep + (rng.random(player_id.shape) * span).astype("int64").astype("timedelta64[s]")

    # Cash out a fraction of the available balance, split across the withdrawals.
    bal_rep = np.repeat(balance[wd_idx], n_wd)
    frac = rng.uniform(0.3, 0.8, player_id.shape) / np.repeat(n_wd, n_wd)
    amount = np.round(np.maximum(10.0, bal_rep * frac), 2)
    pay = rng.choice(PAYMENTS, player_id.shape, p=PAYMENT_W / PAYMENT_W.sum())
    status = rng.choice(WD_STATUS, player_id.shape, p=WD_STATUS_W)

    return pd.DataFrame({
        "transaction_id": np.arange(n_dep_rows + 1, n_dep_rows + 1 + player_id.size),
        "player_id": player_id,
        "type": "withdrawal",
        "amount": amount,
        "payment_method": pay,
        "status": status,
        "transaction_ts": ts,
    })


# --------------------------------------------------------------------------- #
# 6. bonuses
# --------------------------------------------------------------------------- #
BONUS_TYPES = ["welcome", "reload", "free_spins", "cashback"]
BONUS_STATUS = ["completed", "active", "expired", "forfeited"]
BONUS_STATUS_W = np.array([0.45, 0.18, 0.22, 0.15])


def make_bonuses(latent: dict, first_dep: np.ndarray, deposits: pd.DataFrame) -> pd.DataFrame:
    has_dep = ~np.isnat(first_dep)
    dep_idx = np.where(has_dep)[0]

    # Welcome bonus: every depositor gets one near their first deposit.
    first_amt = (deposits.sort_values("transaction_ts")
                 .groupby("player_id")["amount"].first().reindex(dep_idx + 1).to_numpy())
    first_amt = np.nan_to_num(first_amt, nan=20.0)
    welcome_amt = np.round(np.minimum(first_amt * rng.uniform(0.5, 1.0, dep_idx.size), 200.0), 2)
    welcome = pd.DataFrame({
        "player_id": dep_idx + 1,
        "bonus_type": "welcome",
        "amount": welcome_amt,
        "wagering_requirement": (rng.integers(20, 41, dep_idx.size)).astype(int),
        "status": rng.choice(BONUS_STATUS, dep_idx.size, p=BONUS_STATUS_W),
        "granted_ts": first_dep[dep_idx].astype("datetime64[s]"),
    })

    # Reload / free_spins / cashback for an engaged subset.
    extra_idx = dep_idx[rng.random(dep_idx.size) < 0.4]
    n_extra = 1 + rng.poisson(0.8, extra_idx.size)
    pid = np.repeat(extra_idx + 1, n_extra)
    fd_rep = np.repeat(first_dep[extra_idx].astype("datetime64[s]"), n_extra)
    span = (PERIOD_END - fd_rep).astype("timedelta64[s]").astype("int64")
    gts = fd_rep + (rng.random(pid.size) * span).astype("int64").astype("timedelta64[s]")
    extra = pd.DataFrame({
        "player_id": pid,
        "bonus_type": rng.choice(BONUS_TYPES[1:], pid.size, p=[0.45, 0.35, 0.20]),
        "amount": np.round(np.maximum(5.0, lognormal(2.5, 0.6, pid.size)), 2),
        "wagering_requirement": (rng.integers(15, 36, pid.size)).astype(int),
        "status": rng.choice(BONUS_STATUS, pid.size, p=BONUS_STATUS_W),
        "granted_ts": gts,
    })

    df = pd.concat([welcome, extra], ignore_index=True)
    df = df.sort_values("granted_ts").reset_index(drop=True)
    df.insert(0, "bonus_id", np.arange(1, len(df) + 1))
    return df


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main() -> None:
    t0 = time.time()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    # Fresh start: remove any previous rounds CSV (we append to it).
    (RAW_DIR / "game_rounds.csv").unlink(missing_ok=True)

    print("players ...")
    players, latent = make_players()
    players.to_csv(RAW_DIR / "players.csv", index=False)

    print("games ...")
    games = make_games()
    games.to_csv(RAW_DIR / "games.csv", index=False)

    print("deposits ...")
    deposits, first_dep, _ = make_deposits(latent)

    print("game_rounds (streamed per month) ...")
    totals = make_game_rounds(games, latent, first_dep)

    print("withdrawals ...")
    # Completed-deposit total per player (0-based index) -> caps withdrawable balance.
    dep_done = deposits[deposits["status"] == "completed"]
    deposits_per_player = (dep_done.groupby("player_id")["amount"].sum()
                           .reindex(range(1, N_PLAYERS + 1)).fillna(0).to_numpy())
    withdrawals = make_withdrawals(latent, first_dep, totals, deposits_per_player,
                                   n_dep_rows=len(deposits))
    deposits = deposits.copy()
    deposits.insert(0, "transaction_id", np.arange(1, len(deposits) + 1))
    transactions = pd.concat([deposits, withdrawals], ignore_index=True)
    transactions.to_csv(RAW_DIR / "transactions.csv", index=False)

    print("bonuses ...")
    bonuses = make_bonuses(latent, first_dep, deposits)
    bonuses.to_csv(RAW_DIR / "bonuses.csv", index=False)

    # --- compress raw CSVs to .gz (keeps every file under GitHub's 100MB limit) ---
    print("compressing -> .gz ...")
    for name in ["players", "games", "game_rounds", "transactions", "bonuses"]:
        mb = gzip_and_remove(RAW_DIR / f"{name}.csv")
        print(f"  {name}.csv.gz  {mb:7.1f} MB")

    # --- summary ---
    ggr = totals["total_bet"].sum() - totals["total_win"].sum()
    avg_rtp = totals["total_win"].sum() / max(totals["total_bet"].sum(), 1)
    print("\n=== generated ===")
    print(f"players       {len(players):>12,}")
    print(f"games         {len(games):>12,}")
    print(f"game_rounds   {totals['n_rounds']:>12,}")
    print(f"transactions  {len(transactions):>12,}  (deposits {len(deposits):,}, withdrawals {len(withdrawals):,})")
    print(f"bonuses       {len(bonuses):>12,}")
    print(f"GGR (bets-wins) {ggr:>14,.0f}   realized payout ratio {avg_rtp:.3%}")
    print(f"elapsed {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
