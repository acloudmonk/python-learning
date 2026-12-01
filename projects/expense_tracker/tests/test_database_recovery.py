import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from expense_tracker import backup


class DatabaseRecoveryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.live = self.root / "live # expenses.sqlite3"
        self.snapshot = self.root / "backup # expenses.sqlite3"

    def run_tracker(
        self, *arguments: str, database: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        options = ["--data-file", str(database)] if database is not None else []
        return subprocess.run(
            [sys.executable, "-m", "expense_tracker", *options, *arguments],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def add_expense(self, description: str = "Coffee") -> None:
        result = self.run_tracker("add", description, "0.10", "--category", "Food", database=self.live)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_backup_includes_committed_wal_records_in_one_file(self):
        self.add_expense()
        with closing(sqlite3.connect(self.live, autocommit=True)) as connection:
            self.assertEqual(connection.execute("PRAGMA journal_mode = WAL").fetchone(), ("wal",))
            connection.execute("PRAGMA wal_autocheckpoint = 0")
            original_main_file = self.live.read_bytes()
            connection.execute(
                "INSERT INTO expenses (description, category, amount_cents) VALUES ('Toast', 'food', 20)"
            )
            self.assertEqual(self.live.read_bytes(), original_main_file)

            result = self.run_tracker("backup", str(self.snapshot), database=self.live)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.live.read_bytes(), original_main_file)
            listing = self.run_tracker("list", database=self.snapshot)
            self.assertEqual(listing.returncode, 0, listing.stderr)
            self.assertEqual(listing.stdout.splitlines(), ["0.10\tfood\tCoffee", "0.20\tfood\tToast"])
            self.assertFalse(self.snapshot.with_name(self.snapshot.name + "-wal").exists())
            self.assertFalse(self.snapshot.with_name(self.snapshot.name + "-shm").exists())

    def test_backup_requires_an_existing_source_and_a_new_destination(self):
        missing = self.run_tracker("backup", str(self.snapshot), database=self.live)
        self.assertEqual(missing.returncode, 1)
        self.assertIn("Source database was not found", missing.stderr)
        self.assertFalse(self.live.exists())
        self.assertFalse(self.snapshot.exists())

        self.add_expense()
        self.snapshot.write_bytes(b"existing destination")
        for destination in (self.snapshot, self.live):
            with self.subTest(destination=destination.name):
                original = destination.read_bytes()
                result = self.run_tracker("backup", str(destination), database=self.live)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Destination already exists", result.stderr)
                self.assertEqual(destination.read_bytes(), original)

    def test_destination_created_during_validation_is_preserved(self):
        self.add_expense()
        validate = backup._validate_snapshot

        def validate_and_create_destination(connection):
            validate(connection)
            self.snapshot.write_bytes(b"other file")

        with (
            patch.object(backup, "_validate_snapshot", side_effect=validate_and_create_destination),
            self.assertRaises(FileExistsError),
        ):
            backup.copy_database(self.live, self.snapshot)

        self.assertEqual(self.snapshot.read_bytes(), b"other file")
        self.assertEqual(list(self.root.glob(".expense-tracker-copy-*")), [])
