# Expense Tracker changelog

## 0.2.0

- Record expense dates, filter lists by category and date, and export monthly totals as CSV.
- Set monthly category budgets and compare them with actual spending.
- Import expenses from CSV with a dry run, line-level validation, and transaction IDs that make retries safe.
- Inspect, correct, and void expenses while retaining their original import details and change history.
- Back up the full SQLite database and validate it before restoring to an explicit new path.
- Open the original 0.1.0 database and preserve undated expenses and their all-time totals. See the [upgrade guide](README.md#upgrade-from-010).

## 0.1.0

- Record and list expenses in a local SQLite file and summarize spending by category.
- Install the `expense-tracker` command on Python 3.12 or later.
