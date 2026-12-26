ETL stands for *extract, transform, load*: take data out, transform it, then load it into a database. It is the route a CSV export follows before becoming a reliable dashboard.

A useful ETL does not need a large platform. We are going to write one with Python's standard library and SQLite, a database that fits in a single file. **Nothing to install, fictional data**, and it all runs on an ordinary computer.

# What we expect from a good pipeline

- **Re-runnable**: running it twice gives the same result as running it once.
- **All or nothing**: a failure halfway does not leave a half-filled database.
- **Talkative**: we know how many rows came in, were loaded and were rejected.

The first quality is called idempotence. It is what prevents sales from being counted twice because someone re-ran the script "just to be sure".

# The starting data

```python
from pathlib import Path

Path("orders.csv").write_text(
    "number,date,customer,amount\n"
    "C001,2026-11-03,Alpha,1200.50\n"
    "C002,2026-11-05,Beta,300\n"
    "C003,2026-11-09,Alpha,abc\n"
    "C004,2026-11-12,,450\n",
    encoding="utf-8",
)
```

Two rows are a problem: one amount is not a number, and one customer is missing. A real pipeline meets cases like these every week.

# Extract

```python
import csv

def extract(path):
    with open(path, newline="", encoding="utf-8") as file:
        yield from csv.DictReader(file)
```

The function reads the file row by row. Even a large export does not fill the memory.

# Transform

```python
from datetime import date

def transform(row):
    customer = row["customer"].strip()
    if not customer:
        raise ValueError("missing customer")
    return {
        "number": row["number"].strip(),
        "date": date.fromisoformat(row["date"]).isoformat(),
        "customer": customer,
        "cents": round(float(row["amount"]) * 100),
    }
```

Two choices deserve an explanation. An invalid row raises an error, it is not silently corrected. And amounts are stored in cents, as whole numbers, to avoid the small rounding errors of decimal numbers.

# Load without creating duplicates

```python
import sqlite3

CREATE = """
CREATE TABLE IF NOT EXISTS orders (
    number   TEXT PRIMARY KEY,
    date     TEXT NOT NULL,
    customer TEXT NOT NULL,
    cents    INTEGER NOT NULL
)
"""

UPSERT = """
INSERT INTO orders (number, date, customer, cents)
VALUES (:number, :date, :customer, :cents)
ON CONFLICT (number) DO UPDATE SET
    date = excluded.date,
    customer = excluded.customer,
    cents = excluded.cents
"""

def load(connection, rows):
    with connection:
        connection.execute(CREATE)
        connection.executemany(UPSERT, rows)
```

Everything rests on the primary key, `number`. If the order is new, it is added. If it already exists, it is updated. PostgreSQL accepts the same `ON CONFLICT` syntax.

The `with connection` block opens a transaction: it is committed if all goes well, and rolled back if there is an error.

# Put it together, with a log

```python
import logging

logging.basicConfig(
    filename="etl.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8",
)

def run(source, database):
    valid, rejected = [], 0
    for line_number, row in enumerate(extract(source), start=2):
        try:
            valid.append(transform(row))
        except ValueError as error:
            rejected += 1
            logging.warning("line %s rejected: %s", line_number, error)

    connection = sqlite3.connect(database)
    try:
        load(connection, valid)
        total = connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    finally:
        connection.close()

    report = f"{len(valid)} loaded, {rejected} rejected, {total} in database"
    logging.info(report)
    return report

print(run("orders.csv", "sales.db"))
print(run("orders.csv", "sales.db"))
```

```text
2 loaded, 2 rejected, 2 in database
2 loaded, 2 rejected, 2 in database
```

The script ran twice and the database still holds two orders. The log keeps track of the rejected rows:

```python
for line in Path("etl.log").read_text(encoding="utf-8").splitlines()[:3]:
    print(line.split(" ", 2)[2])
```

```text
WARNING line 4 rejected: could not convert string to float: 'abc'
WARNING line 5 rejected: missing customer
INFO 2 loaded, 2 rejected, 2 in database
```

The number shown is the line number in the CSV file, header included. Whoever fixes the source finds it straight away.

# Test a corrected order

Suppose order C002 goes from 300 to 320 euros in the next export:

```python
text = Path("orders.csv").read_text(encoding="utf-8")
Path("orders.csv").write_text(text.replace("Beta,300", "Beta,320"), encoding="utf-8")
print(run("orders.csv", "sales.db"))

connection = sqlite3.connect("sales.db")
for row in connection.execute("SELECT number, cents / 100.0 FROM orders"):
    print(row)
connection.close()
```

```text
2 loaded, 2 rejected, 2 in database
('C001', 1200.5)
('C002', 320.0)
```

The value is updated, with no extra row.

# Before going to production

- **Set an alert threshold.** If more than 5% of rows are rejected, stop the load: the export format has probably changed.
- **Archive the source files** with their date, so you can replay a whole month.
- **Back up the database** before any change to its structure.
- **Keep passwords out of the code**, in environment variables.
- **Think about deletions.** This pipeline adds and updates. An order removed from the export stays in the database.

Move to a heavier tool when the need is real: many sources, dependencies between jobs, several people to coordinate. Until then, a clear and tested script is easier to maintain.

The next step is to [schedule it to run by itself](/blog/automatiser-taches-repetitives-python), then turn it into [useful indicators](/blog/tableau-de-bord-kpi-utiles). To connect your own tools, see [my data services](/services/data).
