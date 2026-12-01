"""Store and retrieve expenses using SQLite."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Expense:
    description: str
    category: str
    amount_cents: int
    spent_on: date | None = None


def _has_expense_dates(connection: sqlite3.Connection) -> bool:
    return any(column[1] == "spent_on" for column in connection.execute("PRAGMA table_info(expenses)"))


def add_expense(path: Path, expense: Expense) -> None:
    with closing(sqlite3.connect(path.absolute(), autocommit=True)) as connection:
        # Acquire the write lock before inspecting the schema so upgrades serialize.
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
                spent_on TEXT
            )
            """
        )
        if not _has_expense_dates(connection):
            connection.execute("ALTER TABLE expenses ADD COLUMN spent_on TEXT")

        spent_on = expense.spent_on.isoformat() if expense.spent_on is not None else None
        connection.execute(
            "INSERT INTO expenses (description, category, amount_cents, spent_on) VALUES (?, ?, ?, ?)",
            (expense.description, expense.category, expense.amount_cents, spent_on),
        )
        connection.execute("COMMIT")


def read_expenses(
    path: Path,
    *,
    category: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[Expense]:
    try:
        path.stat()
    except FileNotFoundError:
        return []

    uri = path.absolute().as_uri()
    if not uri.startswith("file:///"):
        # SQLite expects a Windows network share in the path, with an empty URI host.
        uri = uri.replace("file://", "file:///%2F", 1)

    with closing(sqlite3.connect(f"{uri}?mode=ro", uri=True, autocommit=False)) as connection:
        # Older databases can be viewed without running a write migration.
        date_column = "spent_on" if _has_expense_dates(connection) else "NULL"
        query = f"SELECT description, category, amount_cents, {date_column} FROM expenses"
        filters: list[str] = []
        parameters: list[str] = []
        if category is not None:
            filters.append("category = ?")
            parameters.append(category)
        if start is not None:
            filters.append(f"{date_column} >= ?")
            parameters.append(start.isoformat())
        if end is not None:
            filters.append(f"{date_column} <= ?")
            parameters.append(end.isoformat())
        if filters:
            query += " WHERE " + " AND ".join(filters)
        rows = connection.execute(query + " ORDER BY id", parameters)
        return [
            Expense(
                description, stored_category, cents,
                date.fromisoformat(spent_on) if spent_on is not None else None,
            )
            for description, stored_category, cents, spent_on in rows
        ]
