Renaming files, tidying a folder, copying figures from one tool to another: these small jobs take a few minutes, several times a week. Python can handle them, provided you choose the right tasks and build a script that tells you when it fails.

This article follows one complete example: tidy a folder of documents automatically, keep a record, then schedule the job. The files used are fictional.

# First, does the task deserve a script?

A simple estimate is enough: the time saved per year, compared with the time needed to build and maintain it.

```python
def hours_balance(minutes, times_per_year, build_h, upkeep_h_per_year):
    saved = minutes * times_per_year / 60
    return round(saved - build_h - upkeep_h_per_year, 1)

print("Daily tidying:", hours_balance(10, 220, 6, 4), "h")
print("Yearly report:", hours_balance(60, 1, 8, 2), "h")
```

```text
Daily tidying: 26.7 h
Yearly report: -9.0 h
```

Ten minutes per working day is more than 36 hours a year. The first script pays for itself in the first year. The second costs more than it returns.

Do not automate, or not yet, when:

- **the rule changes every time** or depends on human judgement;
- **the process is poorly defined**: a script speeds up a mess too;
- **a mistake is costly and cannot be undone**, such as a payment or a deletion, unless a person approves it first;
- **the tool can already do it**: an email rule or a software option beats a script you have to maintain.

# Write a careful script

The script sorts files by type. It always starts with a dry run, and never overwrites an existing file.

```python
from pathlib import Path

FOLDERS = {
    ".pdf": "Documents",
    ".xlsx": "Spreadsheets",
    ".csv": "Spreadsheets",
    ".jpg": "Images",
    ".png": "Images",
}

def tidy(folder, dry_run=True):
    actions = []
    for file in sorted(Path(folder).iterdir()):
        target = FOLDERS.get(file.suffix.lower())
        if not file.is_file() or target is None:
            continue
        destination = file.parent / target / file.name
        if destination.exists():
            actions.append(f"SKIPPED {file.name}: already exists")
            continue
        if not dry_run:
            destination.parent.mkdir(exist_ok=True)
            file.rename(destination)
        actions.append(f"{file.name} -> {target}/")
    return actions
```

Let's try it on a test folder:

```python
inbox = Path("inbox")
inbox.mkdir()
for name in ["invoice.pdf", "sales.XLSX", "photo.jpg", "notes.txt"]:
    (inbox / name).touch()

for action in tidy(inbox):
    print("[dry run]", action)
```

```text
[dry run] invoice.pdf -> Documents/
[dry run] photo.jpg -> Images/
[dry run] sales.XLSX -> Spreadsheets/
```

`notes.txt` does not appear: its type is not in the list, so the script leaves it alone. When in doubt, doing nothing is the right default.

Happy with the result? Run it for real:

```python
tidy(inbox, dry_run=False)
print(sorted(str(f.relative_to(inbox).as_posix()) for f in inbox.rglob("*") if f.is_file()))
```

```text
['Documents/invoice.pdf', 'Images/photo.jpg', 'Spreadsheets/sales.XLSX', 'notes.txt']
```

# Keep a record

A scheduled script runs with nobody watching. Without a log, a failure can go unnoticed for weeks.

```python
import logging
from logging.handlers import RotatingFileHandler

log = logging.getLogger("tidy")
log.setLevel(logging.INFO)
output = RotatingFileHandler(
    "tidy.log", maxBytes=500_000, backupCount=3, encoding="utf-8"
)
output.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
log.addHandler(output)

def main(folder):
    try:
        actions = tidy(folder, dry_run=False)
        log.info("%s file(s) processed", len(actions))
        return 0
    except Exception:
        log.exception("tidying failed")
        return 1

print("Exit code:", main("inbox"))
print("Exit code:", main("missing_folder"))
```

```text
Exit code: 0
Exit code: 1
```

Three details make the difference:

- the log rotates: four files of 500 KB at most, so the disk does not fill up;
- `log.exception` records the full error, including the line that caused it;
- the exit code is 0 on success and 1 on failure, so the scheduler can spot a problem.

In your `tidy.py` file, finish with `raise SystemExit(main("/path/to/folder"))` to pass that code on.

# Schedule the job

On Linux or macOS, `cron` runs a command at a set time. Open the task list with `crontab -e`, then add a line. This one runs Monday to Friday at 7:30 am:

```text
30 7 * * 1-5 /usr/bin/python3 /home/me/scripts/tidy.py
```

On Windows, Task Scheduler does the same job, through its interface or from the command line:

```text
schtasks /Create /TN "Tidy" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 07:30 /TR "C:\Python\python.exe C:\scripts\tidy.py"
```

Adapt the paths to your machine. Three causes explain most jobs that work by hand but not once scheduled:

1. **Relative paths.** The scheduler does not start in your folder. Write full paths.
2. **The wrong Python.** Give the exact executable, the one where your libraries are installed.
3. **A computer that is off.** With `cron`, a missed run is not caught up. For an important job, use a server.

# Plan for the script's life

An automation is still a small piece of software. Write down in a few lines what it does, where it runs and who watches it. Read the log after a week, then once a month. And keep the manual procedure somewhere: you will need it the day the source tool changes.

A good first project is small, frequent and risk-free. After that, you can move on to a [monthly Excel report](/blog/automatiser-rapport-excel-python) or a [data pipeline](/blog/pipeline-etl-python-sql).

Not sure which task to automate first? [Let's talk](/contact). Would you rather learn to do it yourself? The [courses](/courses) start from practical cases.
