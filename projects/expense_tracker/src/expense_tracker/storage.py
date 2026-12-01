"""Store and retrieve expenses using SQLite."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from pathlib import Path


@dataclass(frozen=True)
class Expense:
    description: str
    category: str
    amount_cents: int
    spent_on: date | None = None
    id: int | None = None
    voided_at: str | None = None


@dataclass(frozen=True)
class ExpenseChange:
    action: str
    changed_at: str
    previous_description: str
    previous_category: str
    previous_spent_on: str | None


@dataclass(frozen=True)
class ExpenseDetails:
    expense: Expense
    import_origin: tuple[str, str] | None
    history: list[ExpenseChange]


@dataclass(frozen=True)
class ImportRow:
    transaction_id: str
    expense: Expense
    line_number: int


class ImportConflictError(ValueError):
    """An imported transaction ID is already associated with different details."""


class ExpenseChangeError(ValueError):
    """The expense cannot be edited or voided."""


def _expense_columns(connection: sqlite3.Connection) -> set[str]:
    return {column[1] for column in connection.execute("PRAGMA table_info(expenses)")}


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
    if "spent_on" not in _expense_columns(connection):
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
    include_voided: bool = False,
) -> list[Expense]:
    uri = _existing_database_uri(path, mode="ro")
    if uri is None:
        return []

    with closing(sqlite3.connect(uri, uri=True, autocommit=False)) as connection:
        return _select_expenses(
            connection, category=category, start=start, end=end, include_voided=include_voided
        )


def _select_expenses(
    connection: sqlite3.Connection,
    *,
    category: str | None = None,
    start: date | None = None,
    end: date | None = None,
    expense_id: int | None = None,
    include_voided: bool = False,
) -> list[Expense]:
    # Treat missing optional columns as NULL when reading earlier schemas.
    columns = _expense_columns(connection)
    date_column = "spent_on" if "spent_on" in columns else "NULL"
    void_column = "voided_at" if "voided_at" in columns else "NULL"
    query = (
        f"SELECT description, category, amount_cents, {date_column}, id, {void_column} "
        "FROM expenses"
    )
    filters: list[str] = []
    parameters: list[str | int] = []
    if not include_voided and "voided_at" in columns:
        filters.append("voided_at IS NULL")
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
            voided_at=voided_at,
        )
        for description, stored_category, cents, spent_on, record_id, voided_at in rows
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
        matches = _select_expenses(connection, expense_id=expense_id, include_voided=True)
        if not matches:
            return None
        origin = None
        if _has_table(connection, "expense_imports"):
            origin = connection.execute(
                "SELECT source, transaction_id FROM expense_imports WHERE expense_id = ?",
                (expense_id,),
            ).fetchone()
        history: list[ExpenseChange] = []
        if _has_table(connection, "expense_history"):
            rows = connection.execute(
                """
                SELECT action, changed_at, previous_description, previous_category, previous_spent_on
                FROM expense_history WHERE expense_id = ? ORDER BY id
                """,
                (expense_id,),
            )
            history = [ExpenseChange(*row) for row in rows]
        return ExpenseDetails(matches[0], origin, history)


@contextmanager
def _change_expense(path: Path, expense_id: int) -> Iterator[tuple[sqlite3.Connection, Expense]]:
    uri = _existing_database_uri(path, mode="rw")
    if uri is None:
        raise ExpenseChangeError(f"Expense {expense_id} was not found.")

    with _write_transaction(uri, uri=True) as connection:
        matches = _select_expenses(connection, expense_id=expense_id, include_voided=True)
        if not matches:
            raise ExpenseChangeError(f"Expense {expense_id} was not found.")
        yield connection, matches[0]


def _record_change(
    connection: sqlite3.Connection, expense_id: int, expense: Expense, action: str, changed_at: str
) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS expense_history (
            id INTEGER PRIMARY KEY,
            expense_id INTEGER NOT NULL REFERENCES expenses(id),
            action TEXT NOT NULL CHECK (action IN ('edited', 'voided')),
            changed_at TEXT NOT NULL,
            previous_description TEXT NOT NULL,
            previous_category TEXT NOT NULL,
            previous_spent_on TEXT
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS expense_history_by_expense ON expense_history(expense_id, id)"
    )
    previous_date = expense.spent_on.isoformat() if expense.spent_on is not None else None
    connection.execute(
        """
        INSERT INTO expense_history
            (expense_id, action, changed_at, previous_description, previous_category, previous_spent_on)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (expense_id, action, changed_at, expense.description, expense.category, previous_date),
    )


def edit_expense(
    path: Path,
    expense_id: int,
    *,
    description: str | None,
    category: str | None,
    spent_on: date | None,
) -> bool:
    with _change_expense(path, expense_id) as (connection, expense):
        if expense.voided_at is not None:
            raise ExpenseChangeError(f"Expense {expense_id} is voided and cannot be edited.")
        revised = replace(
            expense,
            description=description if description is not None else expense.description,
            category=category if category is not None else expense.category,
            spent_on=spent_on if spent_on is not None else expense.spent_on,
        )
        if revised == expense:
            return False

        _ensure_dated_expenses(connection)
        _record_change(connection, expense_id, expense, "edited", datetime.now(UTC).isoformat(timespec="seconds"))
        revised_date = revised.spent_on.isoformat() if revised.spent_on is not None else None
        connection.execute(
            "UPDATE expenses SET description = ?, category = ?, spent_on = ? WHERE id = ?",
            (revised.description, revised.category, revised_date, expense_id),
        )
        return True


def void_expense(path: Path, expense_id: int) -> bool:
    with _change_expense(path, expense_id) as (connection, expense):
        if expense.voided_at is not None:
            return False
        if "voided_at" not in _expense_columns(connection):
            connection.execute("ALTER TABLE expenses ADD COLUMN voided_at TEXT")
        timestamp = datetime.now(UTC).isoformat(timespec="seconds")
        _record_change(connection, expense_id, expense, "voided", timestamp)
        connection.execute("UPDATE expenses SET voided_at = ? WHERE id = ?", (timestamp, expense_id))
        return True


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

    has_history = _has_table(connection, "expense_history")
    pending: list[ImportRow] = []
    for row in rows:
        existing = connection.execute(
            """
            SELECT expenses.id, expenses.description, expenses.category, expenses.amount_cents,
                expenses.spent_on
            FROM expense_imports
            JOIN expenses ON expenses.id = expense_imports.expense_id
            WHERE expense_imports.source = ? AND expense_imports.transaction_id = ?
            """,
            (source, row.transaction_id),
        ).fetchone()
        if existing is None:
            pending.append(row)
            continue

        expense_id, description, category, amount_cents, spent_on = existing
        if has_history:
            # The first history row records the values before any local change.
            original = connection.execute(
                """
                SELECT previous_description, previous_category, previous_spent_on
                FROM expense_history WHERE expense_id = ? ORDER BY id LIMIT 1
                """,
                (expense_id,),
            ).fetchone()
            if original is not None:
                description, category, spent_on = original
        if (description, category, amount_cents, spent_on) != _expense_values(row.expense):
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
