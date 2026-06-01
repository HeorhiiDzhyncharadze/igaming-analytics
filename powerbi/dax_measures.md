# DAX Measures

Paste these into Power BI (Modeling → New measure). Group them in a dedicated
`_Measures` table to keep the model tidy. They assume the star schema in
[`data/`](data/) with relationships described in
[`README_dashboard.md`](README_dashboard.md):

```
dim_date[date_key] 1───* fact_rounds[date_key]
dim_date[date_key] 1───* fact_transactions[date_key]
dim_date[date_key] 1───* fact_bonus[date_key]
dim_player[player_id] 1───* fact_rounds[player_id]
dim_player[player_id] 1───* fact_transactions[player_id]
dim_player[player_id] 1───* fact_bonus[player_id]
dim_game[game_id]     1───* fact_rounds[game_id]
```

---

## Revenue

```dax
Total Bets = SUM ( fact_rounds[bet_amount] )
Total Wins = SUM ( fact_rounds[win_amount] )

-- Gross Gaming Revenue: what the house keeps from play (bets minus wins).
GGR = [Total Bets] - [Total Wins]

-- Cost of bonuses granted in the period (incentive spend).
Bonus Cost = SUM ( fact_bonus[amount] )

-- Net Gaming Revenue: GGR after the cost of bonuses.
NGR = [GGR] - [Bonus Cost]

-- Realised house edge on turnover.
Hold % = DIVIDE ( [GGR], [Total Bets] )

-- NGR as a share of GGR (how much incentives erode gross revenue).
NGR Margin % = DIVIDE ( [NGR], [GGR] )
```

## Players & engagement

```dax
-- Distinct players who placed at least one bet in the filter context.
Active Players = DISTINCTCOUNT ( fact_rounds[player_id] )

Total Rounds = COUNTROWS ( fact_rounds )

-- Average Revenue Per User (per active player).
ARPU = DIVIDE ( [GGR], [Active Players] )

-- Average bet size.
Avg Bet = DIVIDE ( [Total Bets], [Total Rounds] )
```

## Acquisition funnel & conversion

```dax
Registered Players = DISTINCTCOUNT ( dim_player[player_id] )

Depositing Players =
CALCULATE (
    DISTINCTCOUNT ( fact_transactions[player_id] ),
    fact_transactions[type] = "deposit",
    fact_transactions[status] = "completed"
)

-- Share of registered players who made a completed deposit.
Deposit Conversion % = DIVIDE ( [Depositing Players], [Registered Players] )

-- Share of depositors who went on to bet.
Bet Activation % = DIVIDE ( [Active Players], [Depositing Players] )
```

## Cash flow

```dax
Total Deposits =
CALCULATE (
    SUM ( fact_transactions[amount] ),
    fact_transactions[type] = "deposit",
    fact_transactions[status] = "completed"
)

Total Withdrawals =
CALCULATE (
    SUM ( fact_transactions[amount] ),
    fact_transactions[type] = "withdrawal",
    fact_transactions[status] = "completed"
)

-- Net money held by the operator (positive = players net-funding).
Net Cash Flow = [Total Deposits] - [Total Withdrawals]

Avg Deposit = 
DIVIDE (
    [Total Deposits],
    CALCULATE (
        COUNTROWS ( fact_transactions ),
        fact_transactions[type] = "deposit",
        fact_transactions[status] = "completed"
    )
)
```

## Lifetime value

```dax
-- Player LTV = GGR contributed minus bonus cost, per acquired player.
-- Use on a dim_player[acquisition_channel] axis.
Total LTV = [GGR] - [Bonus Cost]

LTV per Player = DIVIDE ( [Total LTV], [Registered Players] )
```

## Retention (cohort)

Build retention visually with the dim_date axis and a cohort field, or use this
measure that compares activity to the player's registration month. Add a
calculated column on `dim_player` first:

```dax
-- Calculated column on dim_player: registration month index (year*12+month).
Reg Month Index =
VAR d = DATEVALUE ( dim_player[registration_date] )
RETURN YEAR ( d ) * 12 + MONTH ( d )
```

```dax
-- % of a cohort still active in the selected month (slice by Reg Month Index).
Cohort Retention % =
VAR CohortSize =
    CALCULATE ( DISTINCTCOUNT ( dim_player[player_id] ), ALL ( dim_date ) )
RETURN DIVIDE ( [Active Players], CohortSize )
```

## Responsible-gambling monitoring

```dax
-- Share of rounds played 00:00-05:59. Needs an Hour column on fact_rounds:
--   Hour = HOUR ( fact_rounds[round_ts] )       (calculated column)
Night Play % =
DIVIDE (
    CALCULATE ( [Total Rounds], fact_rounds[Hour] >= 0, fact_rounds[Hour] <= 5 ),
    [Total Rounds]
)

-- Deposit-to-withdrawal imbalance (high = player keeps funding, rarely cashes out).
Withdrawal Ratio = DIVIDE ( [Total Withdrawals], [Total Deposits] )

-- Flagged players: high deposits but withdrawal ratio under 10%.
Flagged Players =
CALCULATE (
    DISTINCTCOUNT ( dim_player[player_id] ),
    FILTER (
        VALUES ( dim_player[player_id] ),
        [Total Deposits] >= 500 && [Withdrawal Ratio] < 0.10
    )
)
```

> **Tip:** format currency measures as `€ #,##0`, percentages as `0.0%`, and set
> `dim_date` as the model's official Date table (Modeling → Mark as date table)
> so time-intelligence and the date hierarchy work everywhere.
