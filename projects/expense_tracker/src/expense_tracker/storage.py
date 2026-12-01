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
    id: int | None = None


@dataclass(frozen=True)
class ExpenseDetails:
    expense: Expense
    import_origin: tuple[str, str] | None


@dataclass(frozen=True)
class ImportRow:
    transaction_id: str
    expense: Expense
    line_number: int


class ImportConflictError(ValueError):
    """An imported transaction ID is already associated with different details."""


def _has_expense_dates(connection: sqlite3.Connection) -> bool:
    return any(column[1] == "spent_on" for column in connection.execute("PRAGMA table_info(expenses)"))


@contextmanager
def _write_transaction(path: Path | str, *, uri: bool = False) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(path, uri=uri, autocommit=True)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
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
        _ensure_dated_expenses(connection)
        _insert_expense(connection, expense)


def _ensure_dated_expenses(connection: sqlite3.Connection) -> None:
    _initialize_expenses(connection)
    if not _has_expense_dates(connection):
        connection.execute("ALTER TABLE expenses ADD COLUMN spent_on TEXT")


def _expense_values(expense: Expense) -> tuple[str, str, int, str | None]:
    spent_on = expense.spent_on.isoformat() if expense.spent_on is not None else None
    return expense.description, expense.category, expense.amount_cents, spent_on


def _insert_expense(connection: sqlite3.Connection, expense: Expense) -> int:
    result = connection.execute(
        "INSERT INTO expenses (description, category, amount_cents, spent_on) VALUES (?, ?, ?, ?)",
        _expense_values(expense),
    )
    assert result.lastrowid is not None
    return result.lastrowid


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
    expense_id: int | None = None,
) -> list[Expense]:
    # Older databases can be viewed without running a write migration.
    date_column = "spent_on" if _has_expense_dates(connection) else "NULL"
    query = f"SELECT description, category, amount_cents, {date_column}, id FROM expenses"
    filters: list[str] = []
    parameters: list[str | int] = []
    if expense_id is not None:
        filters.append("id = ?")
        parameters.append(expense_id)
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
            id=record_id,
        )
        for description, stored_category, cents, spent_on, record_id in rows
    ]


def _has_table(connection: sqlite3.Connection, table: str) -> bool:
    result = connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = ?", (table,)
    )
    return result.fetchone() is not None


def read_expense_details(path: Path, expense_id: int) -> ExpenseDetails | None:
    uri = _existing_database_uri(path, mode="ro")
    if uri is None:
        return None

    with closing(sqlite3.connect(uri, uri=True, autocommit=False)) as connection:
        matches = _select_expenses(connection, expense_id=expense_id)
        if not matches:
            return None
        origin = None
        if _has_table(connection, "expense_imports"):
            origin = connection.execute(
                "SELECT source, transaction_id FROM expense_imports WHERE expense_id = ?",
                (expense_id,),
            ).fetchone()
        return ExpenseDetails(matches[0], origin)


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
        if not _has_table(connection, "budgets"):
            return False
        result = connection.execute(
            "DELETE FROM budgets WHERE month = ? AND category = ?", (month, category)
        )
        return result.rowcount > 0


def _select_budgets(connection: sqlite3.Connection, month: str) -> dict[str, int]:
    if not _has_table(connection, "budgets"):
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


def _find_new_imports(
    connection: sqlite3.Connection, source: str, rows: list[ImportRow]
) -> list[ImportRow]:
    if not _has_table(connection, "expense_imports"):
        return rows

    pending: list[ImportRow] = []
    for row in rows:
        existing = connection.execute(
            """
            SELECT expenses.description, expenses.category, expenses.amount_cents, expenses.spent_on
            FROM expense_imports
            JOIN expenses ON expenses.id = expense_imports.expense_id
            WHERE expense_imports.source = ? AND expense_imports.transaction_id = ?
            """,
            (source, row.transaction_id),
        ).fetchone()
        if existing is None:
            pending.append(row)
        elif existing != _expense_values(row.expense):
            raise ImportConflictError(
                f"Line {row.line_number}: transaction ID {row.transaction_id!r} "
                f"already exists for source {source!r} with different details."
            )
    return pending


def import_expenses(path: Path, source: str, rows: list[ImportRow], *, dry_run: bool) -> int:
    if not rows:
        return 0

    if dry_run:
        uri = _existing_database_uri(path, mode="ro")
        if uri is None:
            return len(rows)
        with closing(sqlite3.connect(uri, uri=True, autocommit=False)) as connection:
            return len(_find_new_imports(connection, source, rows))

    with _write_transaction(path.absolute()) as connection:
        # Recheck under the write lock so concurrent retries cannot add the same IDs twice.
        pending = _find_new_imports(connection, source, rows)
        if not pending:
            return 0

        _ensure_dated_expenses(connection)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS expense_imports (
                source TEXT NOT NULL,
                transaction_id TEXT NOT NULL,
                expense_id INTEGER NOT NULL UNIQUE REFERENCES expenses(id),
                PRIMARY KEY (source, transaction_id)
            )
            """
        )
        for row in pending:
            expense_id = _insert_expense(connection, row.expense)
            connection.execute(
                "INSERT INTO expense_imports (source, transaction_id, expense_id) VALUES (?, ?, ?)",
                (source, row.transaction_id, expense_id),
            )
        return len(pending)
