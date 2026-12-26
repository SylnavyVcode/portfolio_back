At the start of every month, the same scene plays out in many companies: export the sales, copy the rows into a workbook, redo the totals, fix a broken formula, then send the file. That work follows fixed rules, which is exactly what a Python script is good at.

In this article we build a complete monthly report: read a CSV export, calculate the totals, produce a formatted Excel file with a chart, then check the result. **The data is fictional**, so you can copy the code and run it as is.

# Before coding: describe the report

A good script starts with three written answers:

- **Where does the data come from?** Here, a `sales.csv` file exported from the business software.
- **What must the report contain?** The month's revenue by branch, and the detailed sales.
- **How do we know it is right?** The report total must equal the source file total for the same month.

The third question is often forgotten. Yet it is the one that lets you trust the file without recounting everything by hand.

# Step 1: set up the environment

Two libraries are enough: pandas for the calculations and openpyxl for the Excel file. Install them with `pip install pandas openpyxl`.

First, let's create a small sample export:

```python
import pandas as pd

pd.DataFrame({
    "date": ["2026-10-28", "2026-11-03", "2026-11-12",
             "2026-11-12", "2026-11-20", "2026-11-27"],
    "branch": ["North", "North", "South", "North", "South", "East"],
    "product": ["Keyboard", "Keyboard", "Screen", "Screen", "Mouse", "Keyboard"],
    "quantity": [10, 12, 4, 3, 20, 8],
    "unit_price": [25, 25, 150, 150, 15, 25],
}).to_csv("sales.csv", index=False)
```

The first row is from October. It is there on purpose: the November report must ignore it.

# Step 2: read and calculate

```python
def load_month(path, month):
    sales = pd.read_csv(path, parse_dates=["date"])
    sales["amount"] = sales["quantity"] * sales["unit_price"]
    return sales[sales["date"].dt.to_period("M") == month]

def summarise(sales):
    return (
        sales.groupby("branch", as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
    )

november = load_month("sales.csv", "2026-11")
summary = summarise(november)
print(summary.to_string(index=False))
print("Total:", summary["amount"].sum())
```

Result:

```text
branch  amount
 South     900
 North     750
  East     200
Total: 1850
```

The month is a parameter, not a value buried in the calculation. The same script will work in December without any change.

# Step 3: produce a readable Excel file

A raw table is not a report. A few lines are enough to add bold headers, a currency format, sensible column widths and a chart.

```python
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font

def write_report(summary, details, output):
    with pd.ExcelWriter(output, engine="openpyxl") as workbook:
        summary.to_excel(workbook, sheet_name="Summary", index=False)
        details.to_excel(workbook, sheet_name="Details", index=False)

        sheet = workbook.sheets["Summary"]
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for (cell,) in sheet.iter_rows(min_row=2, min_col=2, max_col=2):
            cell.number_format = '"€"#,##0'
        sheet.column_dimensions["A"].width = 18
        sheet.column_dimensions["B"].width = 14
        workbook.sheets["Details"].column_dimensions["A"].width = 20

        last = sheet.max_row
        chart = BarChart()
        chart.title = "Revenue by branch"
        chart.legend = None
        chart.add_data(
            Reference(sheet, min_col=2, min_row=1, max_row=last),
            titles_from_data=True,
        )
        chart.set_categories(
            Reference(sheet, min_col=1, min_row=2, max_row=last)
        )
        sheet.add_chart(chart, "D2")

write_report(summary, november, "report_2026-11.xlsx")
```

The workbook has two sheets: a summary for deciding, and details for checking. The chart is a real Excel chart, so your team can still edit it.

# Step 4: check before sending

The script reads the file back and compares the totals. If something does not match, it stops with a clear message instead of sending a wrong number.

```python
def check(output, sales):
    reread = pd.read_excel(output, sheet_name="Summary")
    expected = sales["amount"].sum()
    actual = reread["amount"].sum()
    if sales.empty:
        raise ValueError("No sales this month: incomplete export?")
    if expected != actual:
        raise ValueError(f"Mismatch: expected {expected}, got {actual}")
    print(f"Check OK: {len(sales)} sales, €{actual}")

check("report_2026-11.xlsx", november)
```

```text
Check OK: 5 sales, €1850
```

> An automatic report without a check simply reaches the wrong answer faster.

With decimal amounts, compare using a small tolerance, such as `abs(expected - actual) < 0.01`. Decimal numbers are not always stored exactly.

# The most common mistakes

- **Overwriting last month's file.** Put the month in the file name, as we do here.
- **Editing the export by hand before running the script.** If a correction comes back every month, write it in the code. The article on [cleaning data with pandas](/blog/nettoyer-donnees-pandas) shows how.
- **Leaving paths that only exist on one computer.** Group them at the top of the script.
- **Automating everything at once.** Start with a single report, compare it with the manual version for a month or two, then move on to the next.

# What next?

Once the script is reliable, it only has to run by itself on the first of each month. That is the subject of the article on [automating repetitive tasks](/blog/automatiser-taches-repetitives-python).

Do you spend time on the same Excel file every month? See what I offer in [data analysis](/services/data), or [tell me about your report](/contact).
