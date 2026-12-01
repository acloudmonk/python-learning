"""Store and retrieve expenses using SQLite."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Expense:
    description: str
    category: str
    amount_cents: int
    spent_on: date | None = None


@dataclass(frozen=True)
class ImportRow:
    transaction_id: str
    expense: Expense
    line_number: int


def _has_expense_dates(connection: sqlite3.Connection) -> bool:
    return any(column[1] == "spent_on" for column in connection.execute("PRAGMA table_info(expenses)"))


@contextmanager
def _write_transaction(path: Path | str, *, uri: bool = False) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(path, uri=uri, autocommit=True)) as connection:
        # Acquire the write lock before inspecting or changing the schema.
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.execute("COMMIT")


def _initialize_expenses(connection: sqlite3.Connection) -> None:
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


def add_expense(path: Path, expense: Expense) -> None:
    with _write_transaction(path.absolute()) as connection:
        _initialize_expenses(connection)
        if not _has_expense_dates(connection):
            connection.execute("ALTER TABLE expenses ADD COLUMN spent_on TEXT")

        spent_on = expense.spent_on.isoformat() if expense.spent_on is not None else None
        connection.execute(
            "INSERT INTO expenses (description, category, amount_cents, spent_on) VALUES (?, ?, ?, ?)",
            (expense.description, expense.category, expense.amount_cents, spent_on),
        )


def _existing_database_uri(path: Path, *, mode: str) -> str | None:
    try:
        path.stat()
    except FileNotFoundError:
        return None

    uri = path.absolute().as_uri()
    if not uri.startswith("file:///"):
        # SQLite expects a Windows network share in the path, with an empty URI host.
        uri = uri.replace("file://", "file:///%2F", 1)

    return f"{uri}?mode={mode}"


def read_expenses(
    path: Path,
    *,
    category: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[Expense]:
    uri = _existing_database_uri(path, mode="ro")
    if uri is None:
        return []

    with closing(sqlite3.connect(uri, uri=True, autocommit=False)) as connection:
        return _select_expenses(connection, category=category, start=start, end=end)


def _select_expenses(
    connection: sqlite3.Connection,
    *,
    category: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[Expense]:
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


def _has_budgets(connection: sqlite3.Connection) -> bool:
    result = connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'budgets'"
    )
    return result.fetchone() is not None


def set_budget(path: Path, month: str, category: str, amount_cents: int) -> None:
    with _write_transaction(path.absolute()) as connection:
        _initialize_expenses(connection)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                month TEXT NOT NULL,
                category TEXT NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
                PRIMARY KEY (month, category)
            )
            """
        )
        connection.execute(
            """
            INSERT INTO budgets (month, category, amount_cents) VALUES (?, ?, ?)
            ON CONFLICT (month, category) DO UPDATE SET amount_cents = excluded.amount_cents
            """,
            (month, category, amount_cents),
        )


def remove_budget(path: Path, month: str, category: str) -> bool:
    uri = _existing_database_uri(path, mode="rw")
    if uri is None:
        return False

    with _write_transaction(uri, uri=True) as connection:
        if not _has_budgets(connection):
            return False
        result = connection.execute(
            "DELETE FROM budgets WHERE month = ? AND category = ?", (month, category)
        )
        return result.rowcount > 0


def _select_budgets(connection: sqlite3.Connection, month: str) -> dict[str, int]:
    if not _has_budgets(connection):
        return {}
    rows = connection.execute(
        "SELECT category, amount_cents FROM budgets WHERE month = ? ORDER BY category",
        (month,),
    )
    return dict(rows)


def read_budgets(path: Path, month: str) -> dict[str, int]:
    uri = _existing_database_uri(path, mode="ro")
    if uri is None:
        return {}

    with closing(sqlite3.connect(uri, uri=True, autocommit=False)) as connection:
        return _select_budgets(connection, month)


def read_budget_activity(
    path: Path, month: str, *, start: date, end: date
) -> tuple[dict[str, int], list[Expense]]:
    uri = _existing_database_uri(path, mode="ro")
    if uri is None:
        return {}, []

    # Read both tables in one transaction to report a consistent snapshot.
    with closing(sqlite3.connect(uri, uri=True, autocommit=False)) as connection:
        budgets = _select_budgets(connection, month)
        expenses = _select_expenses(connection, start=start, end=end)
        return budgets, expenses
