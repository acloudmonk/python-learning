"""Create and validate standalone SQLite copies of expense databases."""

import errno
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .storage import existing_database_uri


REQUIRED_COLUMNS = {
    "expenses": {"id", "description", "category", "amount_cents"},
    "budgets": {"month", "category", "amount_cents"},
    "expense_imports": {"source", "transaction_id", "expense_id"},
    "expense_history": {
        "id", "expense_id", "action", "changed_at", "previous_description",
        "previous_category", "previous_spent_on",
    },
}


class DatabaseSnapshotError(ValueError):
    """The database copy could not be validated as expense tracker data."""


def _validate_snapshot(connection: sqlite3.Connection) -> None:
    result = connection.execute("PRAGMA integrity_check").fetchall()
    if result != [("ok",)]:
        raise DatabaseSnapshotError("The SQLite integrity check failed.")

    tables = {
        name for (name,) in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")
    }
    if "expenses" not in tables:
        raise DatabaseSnapshotError("The database has no expense tracker table.")

    for table, required in REQUIRED_COLUMNS.items():
        if table in tables:
            columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
            if not required <= columns:
                raise DatabaseSnapshotError(f"The {table} table has an unsupported schema.")

    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise DatabaseSnapshotError("The database contains a broken foreign key reference.")


def _publish_snapshot(snapshot: Path, destination: Path) -> None:
    if os.name == "nt":
        # Windows rename fails if a destination appeared during validation.
        snapshot.rename(destination)
        return

    snapshot.chmod(0o600)
    try:
        os.link(snapshot, destination)
        return
    except OSError as error:
        if error.errno not in {errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS, errno.EXDEV}:
            raise

    # Filesystems without hard links still support exclusive creation.
    target = open(destination, "xb", opener=lambda path, flags: os.open(path, flags, 0o600))
    try:
        with target, snapshot.open("rb") as source:
            shutil.copyfileobj(source, target)
    except (OSError, KeyboardInterrupt) as error:
        try:
            destination.unlink(missing_ok=True)
        except OSError as cleanup_error:
            raise OSError(f"{error}. Could not remove the incomplete copy: {cleanup_error}") from error
        raise


def copy_database(source: Path, destination: Path) -> None:
    source_uri = existing_database_uri(source, mode="ro")
    if source_uri is None:
        raise FileNotFoundError(f"Source database was not found: {source}")
    if os.path.lexists(destination):
        raise FileExistsError(f"Destination already exists: {destination}")

    with TemporaryDirectory(dir=destination.absolute().parent, prefix=".expense-tracker-copy-") as folder:
        snapshot = Path(folder) / "snapshot.sqlite3"
        with (
            closing(sqlite3.connect(source_uri, uri=True, autocommit=False)) as source_db,
            closing(sqlite3.connect(snapshot, autocommit=True)) as snapshot_db,
        ):
            # Pin the source snapshot so concurrent writes cannot restart the copy.
            source_db.execute("SELECT name FROM sqlite_schema LIMIT 1").fetchone()
            source_db.backup(snapshot_db)
            journal = snapshot_db.execute("PRAGMA journal_mode = DELETE").fetchone()
            if journal != ("delete",):
                raise DatabaseSnapshotError("The database copy could not be made standalone.")
            _validate_snapshot(snapshot_db)

        _publish_snapshot(snapshot, destination)
