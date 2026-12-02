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

    def test_restore_recovers_reports_history_and_import_identity(self):
        statement = self.root / "sample.csv"
        statement.write_text(
            "transaction_id,date,description,category,amount\n"
            "ref-1,2024-02-29,Coffee,Food,0.10\n"
            "ref-2,2024-03-02,Toast,Food,0.20\n",
            encoding="utf-8",
        )
        import_args = ("import", str(statement), "--source", "Sample")
        for arguments in (
            import_args,
            ("expense", "edit", "1", "--category", "Travel", "--date", "2024-03-01"),
            ("expense", "void", "2"),
            ("budget", "set", "0.50", "--month", "2024-03", "--category", "Travel"),
        ):
            result = self.run_tracker(*arguments, database=self.live)
            self.assertEqual(result.returncode, 0, result.stderr)

        expected = {}
        for arguments in (
            ("list", "--show-id", "--show-date", "--include-voided"),
            ("summary", "--month", "2024-03"),
            ("budget", "report", "--month", "2024-03"),
            ("expense", "show", "1"),
            ("expense", "show", "2"),
        ):
            result = self.run_tracker(*arguments, database=self.live)
            self.assertEqual(result.returncode, 0, result.stderr)
            expected[arguments] = result.stdout
        self.assertEqual(
            expected["summary", "--month", "2024-03"].splitlines(),
            ["travel\t0.10", "Total\t0.10"],
        )
        self.assertIn("\tEdited\t2024-02-29\tfood\tCoffee", expected["expense", "show", "1"])
        self.assertIn("Status\tVoided", expected["expense", "show", "2"])

        saved = self.run_tracker("backup", str(self.snapshot), database=self.live)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        original_snapshot = self.snapshot.read_bytes()
        self.add_expense("Later expense")
        current_live = self.live.read_bytes()

        restored = self.root / "restored # expenses.sqlite3"
        recovery = self.run_tracker("restore", str(self.snapshot), "--to", str(restored))
        self.assertEqual(recovery.returncode, 0, recovery.stderr)
        self.assertEqual(self.live.read_bytes(), current_live)
        self.assertEqual(self.snapshot.read_bytes(), original_snapshot)

        retry = self.run_tracker(*import_args, database=restored)
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(retry.stdout.strip(), "Import complete: 0 added, 2 skipped.")
        for arguments, output in expected.items():
            with self.subTest(arguments=arguments):
                actual = self.run_tracker(*arguments, database=restored)
                self.assertEqual(actual.returncode, 0, actual.stderr)
                self.assertEqual(actual.stdout, output)

    def test_restore_requires_an_explicit_unused_destination(self):
        self.add_expense()
        saved = self.run_tracker("backup", str(self.snapshot), database=self.live)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        default = self.root / "expenses.sqlite3"
        missing = self.run_tracker("restore", str(self.snapshot))
        self.assertEqual(missing.returncode, 2)
        self.assertFalse(default.exists())

        ambiguous = self.run_tracker(
            "restore", str(self.snapshot), "--to", str(default), database=self.live
        )
        self.assertEqual(ambiguous.returncode, 2)
        self.assertIn("use --to", ambiguous.stderr)
        self.assertFalse(default.exists())

        for destination in (self.live, self.snapshot):
            with self.subTest(destination=destination.name):
                original = destination.read_bytes()
                result = self.run_tracker("restore", str(self.snapshot), "--to", str(destination))
                self.assertEqual(result.returncode, 1)
                self.assertIn("Destination already exists", result.stderr)
                self.assertEqual(destination.read_bytes(), original)

    def test_restore_rejects_corrupt_and_unrelated_databases(self):
        restored = self.root / "restore.sqlite3"
        self.add_expense()
        damaged = self.root / "damaged.sqlite3"
        damaged.write_bytes(self.live.read_bytes()[:100])
        corrupt = self.run_tracker("restore", str(damaged), "--to", str(restored))
        self.assertEqual(corrupt.returncode, 1)
        self.assertIn("Could not complete the restore", corrupt.stderr)
        self.assertFalse(restored.exists())

        unrelated = self.root / "unrelated.sqlite3"
        with closing(sqlite3.connect(unrelated, autocommit=True)) as connection:
            connection.execute("CREATE TABLE notes (message TEXT)")
        result = self.run_tracker("restore", str(unrelated), "--to", str(restored))
        self.assertEqual(result.returncode, 1)
        self.assertIn("no expense tracker table", result.stderr)
        self.assertFalse(restored.exists())
        self.assertEqual(list(self.root.glob(".expense-tracker-copy-*")), [])

    def test_restore_rejects_broken_import_references(self):
        statement = self.root / "sample.csv"
        statement.write_text(
            "transaction_id,date,description,category,amount\nref-1,2024-03-01,Coffee,Food,0.10\n",
            encoding="utf-8",
        )
        imported = self.run_tracker("import", str(statement), "--source", "Sample", database=self.live)
        self.assertEqual(imported.returncode, 0, imported.stderr)
        with closing(sqlite3.connect(self.live, autocommit=True)) as connection:
            connection.execute("PRAGMA foreign_keys = OFF")
            connection.execute("UPDATE expense_imports SET expense_id = 999")

        original = self.live.read_bytes()
        restored = self.root / "restore.sqlite3"
        result = self.run_tracker("restore", str(self.live), "--to", str(restored))
        self.assertEqual(result.returncode, 1)
        self.assertIn("broken foreign key reference", result.stderr)
        self.assertFalse(restored.exists())
        self.assertEqual(self.live.read_bytes(), original)

    def test_restore_accepts_legacy_expenses_and_preserves_unknown_dates(self):
        with closing(sqlite3.connect(self.snapshot, autocommit=True)) as connection:
            connection.execute(
                """
                CREATE TABLE expenses (
                    id INTEGER PRIMARY KEY, description TEXT NOT NULL,
                    category TEXT NOT NULL, amount_cents INTEGER NOT NULL
                )
                """
            )
            connection.execute("INSERT INTO expenses VALUES (7, 'Old coffee', 'food', 150)")

        restored = self.root / "restore.sqlite3"
        result = self.run_tracker("restore", str(self.snapshot), "--to", str(restored))
        self.assertEqual(result.returncode, 0, result.stderr)
        added = self.run_tracker(
            "add", "New coffee", "2.25", "--category", "Food", "--date", "2024-03-01",
            database=restored,
        )
        self.assertEqual(added.returncode, 0, added.stderr)
        listing = self.run_tracker("list", "--show-date", "--show-id", database=restored)
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(listing.stdout.splitlines(), [
            "7\tUnknown\t1.50\tfood\tOld coffee", "8\t2024-03-01\t2.25\tfood\tNew coffee"
        ])
