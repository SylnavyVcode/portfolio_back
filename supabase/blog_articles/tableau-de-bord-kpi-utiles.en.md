Many dashboards show twenty charts and change no decision at all. The tool is rarely to blame. The starting question is: someone asked "what can we measure?" instead of "what do we need to decide?".

A KPI, or key performance indicator, is a number tied to a goal and followed over time. Here is how to choose a few, calculate them properly and link them to an action. The example data is fictional.

# Start from the decision

For each indicator you are considering, complete this sentence:

> If this number drops below this level, then this person takes this action.

If you cannot finish the sentence, the number may be interesting, but it does not belong on the main dashboard.

Take a small service company that sends quotes:

- **Quote acceptance rate.** If it falls, review the offer or the follow-up.
- **Average payment time.** If it grows, send reminders earlier.
- **Share of revenue from the largest customer.** If it is too high, look for other customers.

By contrast, the total number of visitors since the website was created can only go up. It feels good, but it does not help you decide anything.

# Write the definition before the calculation

One name can hide several calculations. Does the acceptance rate include quotes still waiting for an answer? Put the rule in writing:

- **Name**: acceptance rate.
- **Formula**: accepted quotes divided by quotes that received an answer.
- **Period**: the month the quote was sent.
- **Source**: the `quotes` table.
- **Owner**: the person who acts when the threshold is crossed.

# Calculate with SQL

```python
import sqlite3
import pandas as pd

quotes = pd.DataFrame([
    ("2026-10-05", "Alpha", 1200, "accepted", 20),
    ("2026-10-14", "Beta", 800, "declined", None),
    ("2026-10-22", "Gamma", 500, "accepted", 35),
    ("2026-11-03", "Alpha", 3000, "accepted", 48),
    ("2026-11-10", "Delta", 700, "declined", None),
    ("2026-11-18", "Beta", 900, "declined", None),
    ("2026-11-25", "Gamma", 600, "pending", None),
], columns=["sent_on", "customer", "amount", "status", "payment_days"])

connection = sqlite3.connect(":memory:")
quotes.to_sql("quotes", connection, index=False)

query = """
SELECT
    substr(sent_on, 1, 7) AS month,
    COUNT(*) AS sent,
    ROUND(
        100.0 * SUM(status = 'accepted')
        / NULLIF(SUM(status IN ('accepted', 'declined')), 0)
    , 1) AS acceptance_rate,
    ROUND(AVG(payment_days), 1) AS payment_time
FROM quotes
GROUP BY month
ORDER BY month
"""
kpi = pd.read_sql(query, connection)
print(kpi.to_string(index=False))
```

```text
  month  sent  acceptance_rate  payment_time
2026-10     3             66.7          27.5
2026-11     4             33.3          48.0
```

Two precautions are hidden in this query. `NULLIF` avoids a division by zero when no quote has received an answer yet. And `100.0` forces a decimal calculation: with `100`, SQLite and PostgreSQL would use whole-number division and return 66 instead of 66.7.

Summing a condition, as in `SUM(status = 'accepted')`, works in SQLite and MySQL. In PostgreSQL, write `COUNT(*) FILTER (WHERE status = 'accepted')`.

# Check with pandas

An important indicator deserves a second calculation, written differently:

```python
answered = quotes[quotes["status"] != "pending"]
rate = (
    answered.assign(month=answered["sent_on"].str[:7])
    .groupby("month")["status"]
    .apply(lambda s: round(100 * (s == "accepted").mean(), 1))
)
assert rate.tolist() == kpi["acceptance_rate"].tolist()

accepted = quotes[quotes["status"] == "accepted"]
share = accepted.groupby("customer")["amount"].sum() / accepted["amount"].sum()
print(f"Largest customer: {share.idxmax()}, {share.max():.0%} of accepted amount")
```

```text
Largest customer: Alpha, 89% of accepted amount
```

Both methods agree. And a real issue appears: in this example, a single customer carries most of the business. No chart of website visits would have shown that.

# Read a number with care

The rate goes from 66.7% to 33.3%. Should we worry? Not so fast: the calculation rests on three answers per month. One more quote changes everything.

- **Always show the volume** next to the percentage.
- **Compare with a similar period**, such as the same month last year if the business is seasonal.
- **Look at the trend** over several months before reacting.
- **Be wary of averages.** A single very late payment can distort them. The article on [mean, median and standard deviation](/blog/statistiques-moyenne-mediane-ecart-type) explains why.

# Link the number to an action

```python
PAYMENT_LIMIT = 30

latest = kpi.iloc[-1]
if latest["payment_time"] > PAYMENT_LIMIT:
    print(f"{latest['month']}: {latest['payment_time']:.0f} days "
          f"(limit {PAYMENT_LIMIT}) -> send reminders on the due date")
```

```text
2026-11: 48 days (limit 30) -> send reminders on the due date
```

The threshold must come from your own situation: cash flow, contracts, industry habits. A threshold copied from elsewhere triggers alerts that nobody follows.

# Lay it out

1. **Three to five indicators at the top**, with their value, change and threshold.
2. **One line chart per indicator**, to see the trend.
3. **The details below**, for those who want to understand.
4. **The date of the last update**, always visible.

Avoid pie charts with ten slices and decorative gauges. A sorted horizontal bar is quicker to read.

After a month, ask the team a simple question: which decision did this dashboard help us make? Remove whatever nobody used. A good dashboard shrinks over time.

To feed these numbers without copying and pasting, read [how to build a small ETL pipeline](/blog/pipeline-etl-python-sql). To define your own indicators, see [my data services](/services/data) or [contact me](/contact).
