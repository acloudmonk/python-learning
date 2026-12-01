"""Store and retrieve expenses using SQLite."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Expense:
    description: str
    category: str
    amount_cents: int


def add_expense(path: Path, expense: Expense) -> None:
    with closing(sqlite3.connect(path.absolute(), autocommit=False)) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents > 0)
            )
            """
        )
        connection.execute(
            "INSERT INTO expenses (description, category, amount_cents) VALUES (?, ?, ?)",
            (expense.description, expense.category, expense.amount_cents),
        )


def read_expenses(path: Path) -> list[Expense]:
    try:
        path.stat()
    except FileNotFoundError:
        return []

    uri = path.absolute().as_uri()
    if not uri.startswith("file:///"):
        # SQLite expects a Windows network share in the path, with an empty URI host.
        uri = uri.replace("file://", "file:///%2F", 1)

    with closing(sqlite3.connect(f"{uri}?mode=ro", uri=True)) as connection:
        rows = connection.execute(
            "SELECT description, category, amount_cents FROM expenses ORDER BY id"
        )
        return [Expense(description, category, cents) for description, category, cents in rows]
