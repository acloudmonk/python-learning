# Expense Tracker

Record expenses and summarize them by category with an installable Python 3.12+ command-line tool. It uses the standard library at runtime. Amounts are stored as integer cents, and SQLite transactions keep the records consistent across runs.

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

## Build a distribution

From this project directory, with the virtual environment created above:

```powershell
.\.venv\Scripts\python.exe -m pip install build
.\.venv\Scripts\python.exe -m build
```

`build` creates a source archive (`.tar.gz`), then builds the installable wheel (`.whl`) from that archive. Both files appear in `dist/`. To test the wheel yourself, install it in a fresh virtual environment with `python -m pip install` followed by the wheel's path. [PyPA packaging tutorial](https://packaging.python.org/en/latest/tutorials/packaging-projects/) · [Build documentation](https://build.pypa.io/en/stable/)

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests run the installed `expense-tracker` command and the `python -m expense_tracker` entry point in separate processes. GitHub Actions builds and tests the wheel on Linux with Python 3.12 and 3.15 and on Windows with Python 3.12. [Python workflow](../../.github/workflows/python.yml)
