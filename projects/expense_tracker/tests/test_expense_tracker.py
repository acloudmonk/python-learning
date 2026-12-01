import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class ExpenseTrackerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_file = Path(folder.name) / "test.sqlite3"

    def run_tracker(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "expense_tracker",
                "--data-file",
                str(self.data_file),
                *arguments,
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_persists_expenses_and_totals_across_launches(self):
        for description, amount, category in (
            ("Coffee", "0.10", "Food"),
            ("Toast", ".20", "food"),
            ("Bus fare", "2.50", "Travel"),
        ):
            result = self.run_tracker("add", description, amount, "--category", category)
            self.assertEqual(result.returncode, 0, result.stderr)

        listing = self.run_tracker("list")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(
            listing.stdout.splitlines(),
            ["0.10\tfood\tCoffee", "0.20\tfood\tToast", "2.50\ttravel\tBus fare"],
        )

        summary = self.run_tracker("summary")
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertEqual(
            summary.stdout.splitlines(),
            ["food\t0.30", "travel\t2.50", "Total\t2.80"],
        )

    def test_empty_database(self):
        for command in ("list", "summary"):
            with self.subTest(command=command):
                result = self.run_tracker(command)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), "No expenses yet.")

    def test_invalid_amounts_do_not_create_database(self):
        for amount in ("0", "-1", "1.234", "nan", "1e2", "92233720368547758.08"):
            with self.subTest(amount=amount):
                result = self.run_tracker("add", "Lunch", amount, "--category", "Food")
                self.assertEqual(result.returncode, 2)
                self.assertIn("amount", result.stderr)
                self.assertFalse(self.data_file.exists())

    def test_reports_database_errors(self):
        self.data_file.write_text("not a database", encoding="utf-8")
        result = self.run_tracker("list")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Could not use the expense database:", result.stderr)
        self.assertEqual(self.data_file.read_text(encoding="utf-8"), "not a database")
