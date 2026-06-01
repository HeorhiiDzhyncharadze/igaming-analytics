# Analyst Report — Key Findings

*Period: Jun 2025 – May 2026 · 5,000 players · ~4.9M rounds · **synthetic data**.*

Headline: the operator generated **€685k GGR** and **€587k NGR** (86% margin)
over the year, holding **€405k** in net cash flow. Below are the five findings
that most affect revenue and player protection, each with a recommendation.

---

### 1. Revenue is dangerously concentrated in a handful of whales
The **top 1% of players generate 49.9% of GGR**, and the **top 10% generate
87.3%**. ARPU across active players is **€234.91**, but that average hides a
extreme tail — most players contribute very little.

**So what:** revenue is fragile to the churn of a few accounts. Build a VIP
retention program and an early-warning alert for whale inactivity; do not manage
these players on blended averages.

### 2. Two channels punch far above their weight on value
Average LTV per player by acquisition channel:

| Channel | Players | Avg LTV |
|---------|--------:|--------:|
| referral | 423 | €220 |
| affiliate | 957 | €209 |
| paid_search | 1,123 | €94 |
| organic | 1,399 | €83 |
| social | 763 | €77 |
| email | 335 | €44 |

**Referral and affiliate players are worth ~2.5–5× an email-acquired player.**

**So what:** shift acquisition budget toward referral and affiliate; the cheap
"volume" channels (organic, social) and email bring low-value players. Reassess
email as an *acquisition* channel — it may work better for retention.

### 3. The deposit funnel is healthy; activation is the smaller leak
Of 5,000 registered players, **62.6% made a completed first deposit**, and
**93.3% of depositors went on to bet**. The bigger drop-off is registration →
first deposit, not deposit → first bet.

**So what:** the product converts depositors into players well. Focus
optimisation on the first-deposit step — onboarding friction, payment-method
coverage, and welcome-offer clarity — where ~37% of registrations stall.

### 4. Retention decays fast — 68% of players are already lapsed
**68.4% of players who ever bet were inactive for 30+ days** by period end, and
cohort retention falls from ~30% activation to low-teens within a few months.

**So what:** this is a leaky bucket — acquisition spend is wasted without
lifecycle marketing. Stand up reactivation journeys (day-7/day-30 triggers) and
measure incremental reactivation, especially for mid-value players where the
upside is largest.

### 5. Responsible-gambling signals flag ~150 accounts for review
**97 players** play >50% of their rounds between 00:00–05:59, and **82 players**
deposit €500+ while withdrawing under 10% of it (a deposit/withdrawal imbalance).
Several accounts also show sharp week-over-week deposit escalation.

**So what:** these are the highest-priority accounts for player-protection
outreach (deposit-limit prompts, reality checks, affordability review). Operating
a casino responsibly — and staying compliant — requires acting on these signals,
not just reporting revenue. See [`../sql/09_responsible_gambling.sql`](../sql/09_responsible_gambling.sql).

---

*All figures are reproducible from `data/igaming.db` via the queries in
[`../sql/`](../sql). Numbers are illustrative of analysis technique on synthetic
data, not real player behaviour.*
