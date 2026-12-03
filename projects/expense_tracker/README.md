# Expense Tracker

Record expenses and summarize them by category with an installable Python 3.12+ command-line tool. It uses the standard library at runtime. Amounts are stored as integer cents, and SQLite transactions keep the records consistent across runs.

See the [changelog](CHANGELOG.md) for release details.

## Install and run

From this project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\expense-tracker.exe add "Lunch" 12.50 --category Food
.\.venv\Scripts\expense-tracker.exe add "Bus fare" 2.75 --category Travel
.\.venv\Scripts\expense-tracker.exe list
.\.venv\Scripts\expense-tracker.exe list --category Food
.\.venv\Scripts\expense-tracker.exe summary
```

Amounts use one currency per database. Enter a positive amount with up to two decimal places. Categories are grouped without regard to case. The default database is `expenses.sqlite3` in your working directory. To use a different file, pass `--data-file PATH` before the command. Keep custom expense databases outside the repository.

`add` creates the database on the first expense. `list` and `summary` open existing databases in read-only mode. With no filter, both commands display `No expenses yet.` if the database file is missing.

Use `list --category NAME` to show only expenses from one category, in entry order. The filter ignores capitalization and surrounding spaces and matches the full category name. SQLite binds the name to a `WHERE category = ?` placeholder. [Binding values in SQLite queries](https://docs.python.org/3/library/sqlite3.html#how-to-use-placeholders-to-bind-values-in-sql-queries)

The source in `src/expense_tracker/` keeps command-line input and output in `cli.py` and database operations in `storage.py`. The `Expense` dataclass defines each record. [argparse](https://docs.python.org/3/library/argparse.html) · [dataclasses](https://docs.python.org/3/library/dataclasses.html) · [sqlite3](https://docs.python.org/3/library/sqlite3.html)

## Monthly spending reports

New expenses use today's local date unless you pass `--date YYYY-MM-DD`. When the tracker first writes expense details to an older database, it upgrades the date schema and preserves the existing records. Older expenses display `Unknown` with `list --show-date` and count toward the all-time summary. Date filters and monthly summaries include dated expenses only.

```powershell
.\.venv\Scripts\expense-tracker.exe add "Train fare" 15.20 --category Travel --date 2026-11-28
.\.venv\Scripts\expense-tracker.exe list --category Travel --from 2026-11-01 --to 2026-11-30 --show-date
.\.venv\Scripts\expense-tracker.exe summary --month 2026-11
.\.venv\Scripts\expense-tracker.exe summary --month 2026-11 --csv "$env:TEMP/expenses-2026-11.csv"
```

Both date-range endpoints are inclusive. Either endpoint can be omitted. `--show-date` adds a date column to the listing. The monthly report shows category totals and the overall total, with `0.00` for a month with no dated expenses. CSV export requires a month and a new destination file. Keep expense exports outside the repository. [Python dates](https://docs.python.org/3/library/datetime.html#datetime.date.fromisoformat) · [Python CSV files](https://docs.python.org/3/library/csv.html)

## Monthly budgets

Set a positive budget for each month and category you want to track. Setting the same month and category again updates that limit. Removing it clears the limit for that month.

```powershell
.\.venv\Scripts\expense-tracker.exe budget set 250.00 --month 2026-11 --category Food
.\.venv\Scripts\expense-tracker.exe budget list --month 2026-11
.\.venv\Scripts\expense-tracker.exe budget report --month 2026-11
.\.venv\Scripts\expense-tracker.exe budget remove --month 2026-11 --category Food
```

The report compares dated expenses with the budgets for the selected month. A negative remaining amount means the category is over budget. Budgeted categories with zero spending still appear, and spending without a budget is labeled `Unbudgeted`. Older undated expenses still count in the all-time summary. The SQLite `(month, category)` key keeps budget limits separate, and an upsert updates an existing limit. [SQLite UPSERT](https://sqlite.org/lang_upsert.html)

## Import expenses from CSV

Use a UTF-8 file with the following header and column order. The rows below are sample data.

```csv
transaction_id,date,description,category,amount
sample-001,2026-11-03,"Café, lunch",Food,12.50
sample-002,2026-11-04,Train fare,Travel,15.20
```

Each row needs a transaction ID, a date in `YYYY-MM-DD` format, a description, a category, and a positive amount with up to two decimal places. Keep real statements outside the repository. Use the same `--source` name for files whose transaction IDs come from the same account or feed.

```powershell
.\.venv\Scripts\expense-tracker.exe import "$env:TEMP/sample-expenses.csv" --source "My sample" --dry-run
.\.venv\Scripts\expense-tracker.exe import "$env:TEMP/sample-expenses.csv" --source "My sample"
.\.venv\Scripts\expense-tracker.exe summary --month 2026-11
.\.venv\Scripts\expense-tracker.exe budget report --month 2026-11
```

The dry run reports how many rows would be imported or skipped without writing to SQLite. The importer trims surrounding whitespace, treats source and category names without regard to capitalization, and treats transaction IDs as case-sensitive. An identical transaction under the same source and ID is skipped, including on re-import. The same ID with different details is reported as a conflict. Errors identify the affected CSV lines, and a failed import rolls back the whole batch. [Python CSV files](https://docs.python.org/3/library/csv.html) · [SQLite transactions](https://sqlite.org/lang_transaction.html)

## Review and correct expenses

Use `list --show-id` to find an expense's tracker ID. That ID works with `expense show`, `expense edit`, and `expense void`. Imported expenses also show the source name and the source's transaction ID.

```powershell
.\.venv\Scripts\expense-tracker.exe list --show-id --show-date
.\.venv\Scripts\expense-tracker.exe expense show 1
.\.venv\Scripts\expense-tracker.exe expense edit 1 --description "Station coffee" --category Travel --date 2026-11-04
.\.venv\Scripts\expense-tracker.exe expense void 1
.\.venv\Scripts\expense-tracker.exe list --show-id --include-voided
```

Edits can change the description, category, or date. The tracker records the previous details and a UTC timestamp in the same SQLite transaction as each change. Voided expenses stay visible in `expense show` and in lists with `--include-voided`. Default lists, summaries, exports, and budget reports only count active expenses. Re-import checks the original imported details and preserves local corrections and voids. [SQLite transactions](https://sqlite.org/lang_transaction.html)

## Back up and restore the database

A backup is one standalone SQLite file containing expenses, budgets, imports, and correction history. `backup` reads the current database, or the database selected with `--data-file`. SQLite's backup API includes committed records even when they are still in a write-ahead log.

```powershell
.\.venv\Scripts\expense-tracker.exe backup "$env:TEMP/expenses-backup.sqlite3"
.\.venv\Scripts\expense-tracker.exe restore "$env:TEMP/expenses-backup.sqlite3" --to "$env:TEMP/expenses-restored.sqlite3"
.\.venv\Scripts\expense-tracker.exe --data-file "$env:TEMP/expenses-restored.sqlite3" summary
```

Both commands require an unused destination filename in an existing directory. They check SQLite integrity, foreign keys, and the expense tracker table layout before saving the copy. `restore` requires an explicit `--to` path and leaves the current database and backup file untouched. Use `--data-file` on later commands when you want to work with the recovered copy. Store backups outside the repository with the same care as the original database. [SQLite Backup API](https://sqlite.org/backup.html) · [SQLite integrity checks](https://sqlite.org/pragma.html#pragma_integrity_check)

## Build a distribution

From this project directory, with the virtual environment created above:

```powershell
.\.venv\Scripts\python.exe -m pip install build
.\.venv\Scripts\python.exe -m build
```

`build` creates a source archive (`.tar.gz`), then builds the installable wheel (`.whl`) from that archive. Both files appear in `dist/`. Install the wheel into a fresh environment and run the installed command. Use the wheel filename printed by the build if it differs from the example:

```powershell
$wheelDemo = Join-Path ([IO.Path]::GetTempPath()) ("expense-tracker-wheel-" + [guid]::NewGuid())
python -m venv $wheelDemo
$wheelPython = Join-Path $wheelDemo "Scripts/python.exe"
$wheelTracker = Join-Path $wheelDemo "Scripts/expense-tracker.exe"
& $wheelPython -m pip install .\dist\python_learning_expense_tracker-0.2.0-py3-none-any.whl
& $wheelTracker --help
```

The help output should list commands such as `add`, `list`, and `summary`. [PyPA packaging tutorial](https://packaging.python.org/en/latest/tutorials/packaging-projects/) · [Build documentation](https://build.pypa.io/en/stable/)

## Upgrade from 0.1.0

Install the new wheel into the virtual environment you use for the tracker. Make a snapshot with the new command before your first write to the upgraded database. The following example uses the default database in your working directory. Pass `--data-file PATH` before `backup` or `list` if you use a custom file.

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade .\dist\python_learning_expense_tracker-0.2.0-py3-none-any.whl
.\.venv\Scripts\expense-tracker.exe backup "$env:TEMP/expenses-before-v0.2.sqlite3"
.\.venv\Scripts\expense-tracker.exe list --show-date
```

An original 0.1.0 record has no expense date. It appears as `Unknown` and counts toward the all-time summary. The first command that writes dated expenses upgrades the schema. To go back to 0.1.0, use the pre-upgrade snapshot as the source for recovery and point the old installation at a separate copy of that snapshot.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests run the installed `expense-tracker` command and the `python -m expense_tracker` entry point in separate processes. GitHub Actions builds and tests the wheel on Linux with Python 3.12 and 3.15 and on Windows with Python 3.12. [Python workflow](../../.github/workflows/python.yml)

The workflow also installs the original 0.1.0 tracker, creates a database, then installs the new wheel over it. The release smoke test exercises import, correction, monthly CSV export, backup, and restore against the upgraded database.
