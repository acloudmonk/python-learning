"""Read and validate the expense import CSV format."""

import argparse
import csv
from pathlib import Path

from .storage import Expense, ImportRow
from .validation import parse_amount, parse_date


COLUMNS = ("transaction_id", "date", "description", "category", "amount")


class ExpenseCSVError(ValueError):
    """The input file does not conform to the expense CSV format."""


def read_expense_csv(path: Path) -> tuple[list[ImportRow], int]:
    """Return unique rows in file order and the number of repeated rows."""
    transactions: dict[str, ImportRow] = {}
    duplicates = 0
    errors: list[str] = []
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        line = 1
        try:
            if tuple(next(reader, ())) != COLUMNS:
                raise ExpenseCSVError(f"Line 1: expected header {','.join(COLUMNS)}.")

            while True:
                line = reader.line_num + 1
                fields = next(reader, None)
                if fields is None:
                    break
                if not fields:
                    continue
                if len(fields) != len(COLUMNS):
                    errors.append(f"Line {line}: expected {len(COLUMNS)} fields, got {len(fields)}.")
                    continue

                values = [field.strip() for field in fields]
                empty = [name for name, value in zip(COLUMNS, values) if not value]
                if empty:
                    errors.append(f"Line {line}: missing {', '.join(empty)}.")
                    continue

                transaction_id, day, description, category, amount = values
                try:
                    expense = Expense(
                        description, category.casefold(), parse_amount(amount), parse_date(day)
                    )
                except argparse.ArgumentTypeError as error:
                    errors.append(f"Line {line}: {error}.")
                    continue

                previous = transactions.get(transaction_id)
                if previous is None:
                    transactions[transaction_id] = ImportRow(transaction_id, expense, line)
                elif previous.expense == expense:
                    duplicates += 1
                else:
                    errors.append(
                        f"Line {line}: transaction ID {transaction_id!r} has different details "
                        f"than on line {previous.line_number}."
                    )
        except csv.Error as error:
            errors.append(f"Line {line}: invalid CSV: {error}.")

    if errors:
        raise ExpenseCSVError("\n".join(errors))
    return list(transactions.values()), duplicates
