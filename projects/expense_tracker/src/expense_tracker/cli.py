"""Add, list, and summarize expenses."""

import argparse
import csv
import sqlite3
import sys
from calendar import monthrange
from collections import Counter
from datetime import date
from pathlib import Path

from .backup import DatabaseSnapshotError, copy_database
from .csv_import import ExpenseCSVError, read_expense_csv
from .storage import (
    Expense,
    ExpenseChangeError,
    ImportConflictError,
    add_expense,
    edit_expense,
    import_expenses,
    read_budget_activity,
    read_budgets,
    read_expense_details,
    read_expenses,
    remove_budget,
    set_budget,
    void_expense,
)
from .validation import parse_amount, parse_date


def non_empty(text: str) -> str:
    value = text.strip()
    if not value:
        raise argparse.ArgumentTypeError("enter a non-empty value")
    return value


def parse_month(text: str) -> tuple[date, date]:
    try:
        first = parse_date(f"{text}-01")
    except argparse.ArgumentTypeError:
        raise argparse.ArgumentTypeError("use a valid month in YYYY-MM format") from None
    return first, first.replace(day=monthrange(first.year, first.month)[1])


def format_amount(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    return f"{sign}{whole}.{fraction:02d}"


def parse_expense_id(text: str) -> int:
    try:
        expense_id = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("use a positive expense ID") from None
    if not 1 <= expense_id <= 2**63 - 1:
        raise argparse.ArgumentTypeError("use a positive expense ID within SQLite's integer range")
    return expense_id


def show_expense(path: Path, expense_id: int) -> int:
    details = read_expense_details(path, expense_id)
    if details is None:
        print(f"Expense {expense_id} was not found.", file=sys.stderr)
        return 1

    item = details.expense
    print(f"ID\t{item.id}")
    print(f"Status\t{'Voided' if item.voided_at is not None else 'Active'}")
    print(f"Date\t{item.spent_on.isoformat() if item.spent_on is not None else 'Unknown'}")
    print(f"Amount\t{format_amount(item.amount_cents)}")
    print(f"Category\t{item.category}")
    print(f"Description\t{item.description}")
    if details.import_origin is not None:
        source, transaction_id = details.import_origin
        print(f"Import source\t{source}")
        print(f"Transaction ID\t{transaction_id}")
    if details.history:
        print("History (previous date, category, description)")
        for change in details.history:
            print(
                f"{change.changed_at}\t{change.action.title()}\t{change.previous_spent_on or 'Unknown'}"
                f"\t{change.previous_category}\t{change.previous_description}"
            )
    return 0


def run_expense_command(args: argparse.Namespace) -> int:
    expense_id = args.expense_id
    if args.expense_command == "show":
        return show_expense(args.data_file, expense_id)

    if args.expense_command == "edit":
        category = args.category.casefold() if args.category is not None else None
        if edit_expense(
            args.data_file, expense_id, description=args.description, category=category,
            spent_on=args.date,
        ):
            print(f"Updated expense {expense_id}.")
        else:
            print(f"Expense {expense_id} already has those details.")
    elif void_expense(args.data_file, expense_id):
        print(f"Voided expense {expense_id}.")
    else:
        print(f"Expense {expense_id} is already voided.")
    return 0


def write_summary_csv(path: Path, rows: list[tuple[str, str]]) -> None:
    report = path.open("x", encoding="utf-8", newline="")
    try:
        with report:
            writer = csv.writer(report)
            writer.writerow(("category", "total"))
            writer.writerows(rows)
    except (OSError, csv.Error, UnicodeError, KeyboardInterrupt) as error:
        try:
            path.unlink(missing_ok=True)
        except OSError as cleanup_error:
            raise OSError(
                f"{error}. Could not remove the incomplete report: {cleanup_error}"
            ) from error
        raise


def run_budget_command(args: argparse.Namespace) -> int:
    start, end = args.month
    month = start.isoformat()[:7]
    if args.budget_command == "report":
        budgets, expenses = read_budget_activity(args.data_file, month, start=start, end=end)
        print_budget_report(month, budgets, expenses)
        return 0

    if args.budget_command == "list":
        budgets = read_budgets(args.data_file, month)
        if not budgets:
            print(f"No budgets set for {month}.")
        for category, cents in budgets.items():
            print(f"{category}\t{format_amount(cents)}")
        return 0

    category = args.category.casefold()
    if args.budget_command == "set":
        set_budget(args.data_file, month, category, args.amount)
        print(f"Set the {month} budget for {category} to {format_amount(args.amount)}.")
    elif remove_budget(args.data_file, month, category):
        print(f"Removed the {month} budget for {category}.")
    else:
        print(f"No budget set for {category} in {month}.")
    return 0


def print_budget_report(month: str, budgets: dict[str, int], expenses: list[Expense]) -> None:
    spent: Counter[str] = Counter()
    for expense in expenses:
        spent[expense.category] += expense.amount_cents

    categories = sorted(budgets.keys() | spent.keys())
    if not categories:
        print(f"No budgets or expenses for {month}.")
        return

    print("Category\tBudget\tSpent\tRemaining\tStatus")
    for category in categories:
        budget = budgets.get(category)
        amount_spent = spent[category]
        if budget is None:
            print(f"{category}\t-\t{format_amount(amount_spent)}\t-\tUnbudgeted")
            continue

        remaining = budget - amount_spent
        if remaining < 0:
            status = "Over budget"
        elif remaining == 0:
            status = "At budget"
        else:
            status = "Within budget"
        print(
            f"{category}\t{format_amount(budget)}\t{format_amount(amount_spent)}"
            f"\t{format_amount(remaining)}\t{status}"
        )


def run_import_command(args: argparse.Namespace) -> int:
    try:
        rows, repeated = read_expense_csv(args.csv_file)
    except ExpenseCSVError as error:
        print(f"Invalid expense CSV:\n{error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError as error:
        print(f"Input file is not valid UTF-8: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Could not read the expense CSV: {error}", file=sys.stderr)
        return 1

    try:
        added = import_expenses(
            args.data_file, args.source.casefold(), rows, dry_run=args.dry_run
        )
    except ImportConflictError as error:
        print(f"Import conflict: {error}", file=sys.stderr)
        return 1

    skipped = repeated + len(rows) - added
    if args.dry_run:
        print(f"Dry run: {added} to import, {skipped} to skip.")
    else:
        print(f"Import complete: {added} added, {skipped} skipped.")
    return 0


def run_database_copy(action: str, source: Path, destination: Path) -> int:
    try:
        copy_database(source, destination)
    except (DatabaseSnapshotError, OSError, sqlite3.Error) as error:
        print(f"Could not complete the {action}: {error}", file=sys.stderr)
        return 1

    label = "Backup" if action == "backup" else "Restored database"
    print(f"{label} saved to {destination}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-file",
        type=Path,
        help="SQLite file (default: expenses.sqlite3 in the working directory)",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="Record an expense")
    add.add_argument("description", type=non_empty)
    add.add_argument("amount", type=parse_amount)
    add.add_argument("--category", type=non_empty, required=True)
    add.add_argument("--date", type=parse_date, metavar="YYYY-MM-DD", help="Expense date (default: today)")
    listing = commands.add_parser("list", help="Show expenses in entry order")
    listing.add_argument("--category", type=non_empty, help="Show only this category")
    listing.add_argument("--from", dest="start", type=parse_date, metavar="YYYY-MM-DD", help="Earliest date")
    listing.add_argument("--to", dest="end", type=parse_date, metavar="YYYY-MM-DD", help="Latest date")
    listing.add_argument("--show-date", action="store_true", help="Include a date column")
    listing.add_argument("--show-id", action="store_true", help="Include the tracker expense ID")
    listing.add_argument(
        "--include-voided", action="store_true", help="Include voided expenses and a status column"
    )
    summary = commands.add_parser("summary", help="Show totals by category")
    summary.set_defaults(category=None)
    summary.add_argument("--month", type=parse_month, metavar="YYYY-MM", help="Report on this month")
    summary.add_argument("--csv", type=Path, metavar="PATH", help="Export a monthly summary as CSV")

    budget = commands.add_parser("budget", help="Manage monthly category budgets")
    budget_commands = budget.add_subparsers(dest="budget_command", required=True)
    budget_set = budget_commands.add_parser("set", help="Set or update a category budget")
    budget_set.add_argument("amount", type=parse_amount)
    budget_list = budget_commands.add_parser("list", help="Show the budgets for a month")
    budget_remove = budget_commands.add_parser("remove", help="Remove a category budget")
    budget_report = budget_commands.add_parser("report", help="Compare budgets with spending")
    for command in (budget_set, budget_list, budget_remove, budget_report):
        command.add_argument("--month", type=parse_month, metavar="YYYY-MM", required=True)
    for command in (budget_set, budget_remove):
        command.add_argument("--category", type=non_empty, required=True)

    importer = commands.add_parser("import", help="Import expenses from a CSV file")
    importer.add_argument("csv_file", type=Path, metavar="CSV_FILE")
    importer.add_argument("--source", type=non_empty, required=True, help="Stable name for the source")
    importer.add_argument("--dry-run", action="store_true", help="Validate and preview without writing")

    expense_parser = commands.add_parser("expense", help="Review or correct an expense")
    expense_commands = expense_parser.add_subparsers(dest="expense_command", required=True)
    expense_show = expense_commands.add_parser("show", help="Show expense details and import source")
    expense_edit = expense_commands.add_parser("edit", help="Correct an expense's details")
    expense_edit.add_argument("--description", type=non_empty)
    expense_edit.add_argument("--category", type=non_empty)
    expense_edit.add_argument("--date", type=parse_date, metavar="YYYY-MM-DD")
    expense_void = expense_commands.add_parser("void", help="Exclude an expense from reports")
    for command in (expense_show, expense_edit, expense_void):
        command.add_argument("expense_id", type=parse_expense_id, metavar="ID")

    backup = commands.add_parser("backup", help="Save a standalone copy of the expense database")
    backup.add_argument("destination", type=Path, metavar="DESTINATION")
    restore = commands.add_parser("restore", help="Validate and restore a backup to a new file")
    restore.add_argument("backup_file", type=Path, metavar="BACKUP_FILE")
    restore.add_argument("--to", type=Path, required=True, metavar="DESTINATION")

    args = parser.parse_args(argv)

    if args.command == "restore":
        if args.data_file is not None:
            restore.error("use --to to choose the restored database path")
        return run_database_copy("restore", args.backup_file, args.to)

    if args.data_file is None:
        args.data_file = Path("expenses.sqlite3")

    if args.command == "list" and args.start and args.end and args.start > args.end:
        listing.error("--from must be on or before --to")
    if args.command == "summary" and args.csv is not None and args.month is None:
        summary.error("--csv requires --month")
    if args.command == "expense" and args.expense_command == "edit":
        if args.description is None and args.category is None and args.date is None:
            expense_edit.error("provide at least one of --description, --category, or --date")

    try:
        if args.command == "backup":
            return run_database_copy("backup", args.data_file, args.destination)
        if args.command == "expense":
            return run_expense_command(args)
        if args.command == "import":
            return run_import_command(args)
        if args.command == "budget":
            return run_budget_command(args)
        if args.command == "add":
            expense = Expense(
                args.description, args.category.casefold(), args.amount, args.date or date.today()
            )
            add_expense(args.data_file, expense)
        else:
            category = args.category.casefold() if args.category is not None else None
            if args.command == "summary":
                start, end = args.month or (None, None)
            else:
                start, end = args.start, args.end
            expenses = read_expenses(
                args.data_file, category=category, start=start, end=end,
                include_voided=args.command == "list" and args.include_voided,
            )
    except ExpenseChangeError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error) as error:
        print(f"Could not use the expense database: {error}", file=sys.stderr)
        return 1

    if args.command == "add":
        print(f"Added {format_amount(expense.amount_cents)} to {expense.category}.")
    elif not expenses and (args.command != "summary" or args.month is None):
        if start is not None or end is not None:
            print("No expenses found for the selected dates.")
        elif category is None:
            print("No expenses yet.")
        else:
            print(f"No expenses found in category: {args.category}.")
    elif args.command == "list":
        for item in expenses:
            row = f"{format_amount(item.amount_cents)}\t{item.category}\t{item.description}"
            if args.show_date:
                spent_on = item.spent_on.isoformat() if item.spent_on is not None else "Unknown"
                row = f"{spent_on}\t{row}"
            if args.show_id:
                row = f"{item.id}\t{row}"
            if args.include_voided:
                row += "\tVoided" if item.voided_at is not None else "\tActive"
            print(row)
    else:
        totals: Counter[str] = Counter()
        for item in expenses:
            totals[item.category] += item.amount_cents
        rows = [(label, format_amount(cents)) for label, cents in sorted(totals.items())]
        rows.append(("Total", format_amount(totals.total())))
        if args.csv is not None:
            try:
                write_summary_csv(args.csv, rows)
            except (OSError, csv.Error, UnicodeError) as error:
                print(f"Could not export the summary: {error}", file=sys.stderr)
                return 1
        for label, amount in rows:
            print(f"{label}\t{amount}")

    return 0
