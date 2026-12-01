"""Add, list, and summarize expenses."""

import argparse
import re
import sqlite3
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from .storage import Expense, add_expense, read_expenses


def parse_amount(text: str) -> int:
    """Convert a positive amount with up to two decimal places to cents."""
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?|\.[0-9]{1,2}", text):
        raise argparse.ArgumentTypeError("use a positive amount with up to two decimal places")

    whole, _, fraction = text.partition(".")
    whole = whole.lstrip("0")
    if len(whole) > 17:
        raise argparse.ArgumentTypeError("amount is too large")

    cents = int(whole or "0") * 100 + int(fraction.ljust(2, "0"))
    if cents < 1:
        raise argparse.ArgumentTypeError("amount must be greater than zero")
    if cents > 2**63 - 1:
        raise argparse.ArgumentTypeError("amount is too large")
    return cents


def non_empty(text: str) -> str:
    value = text.strip()
    if not value:
        raise argparse.ArgumentTypeError("enter a non-empty value")
    return value


def parse_date(text: str) -> date:
    try:
        parsed = date.fromisoformat(text)
        if parsed.isoformat() == text:
            return parsed
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("use a valid date in YYYY-MM-DD format")


def format_amount(cents: int) -> str:
    whole, fraction = divmod(cents, 100)
    return f"{whole}.{fraction:02d}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-file",
        type=Path,
        default=Path("expenses.sqlite3"),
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
    summary = commands.add_parser("summary", help="Show totals by category")
    summary.set_defaults(category=None, start=None, end=None)
    args = parser.parse_args(argv)

    if args.command == "list" and args.start and args.end and args.start > args.end:
        listing.error("--from must be on or before --to")

    try:
        if args.command == "add":
            expense = Expense(
                args.description, args.category.casefold(), args.amount, args.date or date.today()
            )
            add_expense(args.data_file, expense)
        else:
            category = args.category.casefold() if args.category is not None else None
            expenses = read_expenses(args.data_file, category=category, start=args.start, end=args.end)
    except (OSError, sqlite3.Error) as error:
        print(f"Could not use the expense database: {error}", file=sys.stderr)
        return 1

    if args.command == "add":
        print(f"Added {format_amount(expense.amount_cents)} to {expense.category}.")
    elif not expenses:
        if args.start or args.end:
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
            print(row)
    else:
        totals: Counter[str] = Counter()
        for item in expenses:
            totals[item.category] += item.amount_cents
        for category, cents in sorted(totals.items()):
            print(f"{category}\t{format_amount(cents)}")
        print(f"Total\t{format_amount(totals.total())}")

    return 0
