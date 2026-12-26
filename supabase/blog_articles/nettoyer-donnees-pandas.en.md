Real files are rarely clean. Invisible spaces, dates written three ways, a customer entered twice, an amount stored as text: each flaw is small, but together they distort the totals.

Here is a six-step method with pandas. It follows one simple rule: **never fix anything without measuring the effect of the fix**. The data is fictional and the code runs as is.

# The starting file

```python
import pandas as pd

raw = pd.DataFrame({
    "order": ["C001", "C002", "C002", "C003", "C004", "C005", "C006"],
    "customer": [" Alpha Ltd", "beta", "beta", "ALPHA LTD", "Gamma ", "Beta", None],
    "date": ["03/11/2026", "05/11/2026", "05/11/2026", "2026-11-09",
             "12/11/2026", "31/11/2026", "18/11/2026"],
    "amount": ["1,200.50", "300", "300", "450.00", "n/a", "80", "95.5"],
})
print(raw.to_string(index=False))
```

```text
order   customer       date   amount
 C001  Alpha Ltd 03/11/2026 1,200.50
 C002       beta 05/11/2026      300
 C002       beta 05/11/2026      300
 C003  ALPHA LTD 2026-11-09   450.00
 C004     Gamma  12/11/2026      n/a
 C005       Beta 31/11/2026       80
 C006       None 18/11/2026     95.5
```

Seven rows, and already five problems: a duplicated order, names written differently, two date formats, amounts stored as text, and a 31 November that does not exist.

# Step 1: keep the original untouched

Always work on a copy. The raw file stays the reference if there is any doubt, and lets you replay the whole cleaning process.

```python
clean = raw.copy()
print(clean.dtypes.to_string())
print(clean.isna().sum().to_string())
```

```text
order       object
customer    object
date        object
amount      object
order       0
customer    1
date        0
amount      0
```

The `object` type means text. As long as `amount` is text, no sum is possible. Notice too that pandas only counts one missing value here: the "n/a" is seen as text. When reading a file, `read_csv` recognises some codes like this one, but not "to check", "unknown" or a simple dash.

# Step 2: make text consistent

```python
clean["customer"] = (
    clean["customer"].str.strip().str.replace(r"\s+", " ", regex=True).str.upper()
)
print(clean["customer"].value_counts(dropna=False).to_string())
```

```text
customer
BETA         3
ALPHA LTD    2
GAMMA        1
None         1
```

"Alpha Ltd" and "ALPHA LTD" are now a single customer. For more complex typos, use a small mapping table reviewed by someone who knows the customers. Automatic matching can merge two different companies.

# Step 3: convert the amounts

```python
text = clean["amount"].str.replace(r"[\s,]", "", regex=True)
clean["amount"] = pd.to_numeric(text, errors="coerce")

unreadable = raw.loc[clean["amount"].isna(), ["order", "amount"]]
print(unreadable.to_string(index=False))
```

```text
order amount
 C004    n/a
```

The `errors="coerce"` option replaces anything it cannot convert with a missing value. It is handy but silent, which is why we print the affected rows straight away.

Here the comma separates thousands. In a French file it marks the decimals, so check which convention your export uses before writing this step.

# Step 4: convert the dates

The classic trap is 05/11: 5 November or May 11? Do not let the tool guess. Give it each expected format.

```python
day_first = pd.to_datetime(clean["date"], format="%d/%m/%Y", errors="coerce")
iso = pd.to_datetime(clean["date"], format="%Y-%m-%d", errors="coerce")
clean["date"] = day_first.fillna(iso)

invalid = raw.loc[clean["date"].isna(), ["order", "date"]]
print(invalid.to_string(index=False))
```

```text
order       date
 C005 31/11/2026
```

The 31 November is caught. We do not replace it with the 30th: we report it to the person who can check the order.

# Step 5: remove true duplicates

```python
duplicates = clean.duplicated(subset="order", keep=False)
print(clean[duplicates].to_string(index=False))

clean = clean.drop_duplicates()
assert clean["order"].is_unique, "Same order, different contents"
print(len(raw), "rows ->", len(clean), "rows")
```

```text
order customer       date  amount
 C002     BETA 2026-11-05   300.0
 C002     BETA 2026-11-05   300.0
7 rows -> 6 rows
```

`drop_duplicates()` only removes strictly identical rows. If two rows share a number but have different amounts, the `assert` stops the script. That is no longer a duplicate, it is a question to ask.

# Step 6: separate the good from the doubtful

Deleting incomplete rows gives you a clean table and a wrong total. Two tables are better:

```python
incomplete = clean[["customer", "date", "amount"]].isna().any(axis=1)
valid = clean[~incomplete]
to_check = clean[incomplete]

assert len(valid) + len(to_check) == len(clean)
assert (valid["amount"] > 0).all()

print("Valid:", len(valid), "| Total:", valid["amount"].sum())
print("To check:", ", ".join(to_check["order"]))
```

```text
Valid: 3 | Total: 1950.5
To check: C004, C005, C006
```

The total comes with what is missing from it. Whoever reads the report knows that three orders are waiting for an answer, and can decide with that in mind.

# Should you fill in missing values?

Sometimes, but never by reflex. Before replacing a blank with zero or an average, ask why it is missing:

- **Forgotten entry**: find the real value at the source.
- **A blank that means zero**: replace it with zero, and write that rule down.
- **Unknown information**: keep the blank. A made-up average looks like a measurement, but it is not one.

# The checklist to keep at hand

1. Keep the raw file.
2. Make text consistent.
3. Convert the amounts, then print the failures.
4. Convert the dates with an explicit format.
5. Handle duplicates using an identifier.
6. Separate valid rows from rows to check.

Once written in a script, these steps replay in seconds on next month's file. They are the foundation of an [automatic Excel report](/blog/automatiser-rapport-excel-python) or an [ETL pipeline](/blog/pipeline-etl-python-sql).

To learn step by step, take a look at [the courses](/courses). To hand over a difficult file, [write to me](/contact).
