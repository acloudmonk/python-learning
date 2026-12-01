import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from sysconfig import get_path
from tempfile import TemporaryDirectory


class ExpenseTrackerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_file = Path(folder.name) / "test # expenses.sqlite3"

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

    def test_installed_console_command_uses_the_default_database(self):
        command_name = "expense-tracker.exe" if sys.platform == "win32" else "expense-tracker"
        command = Path(get_path("scripts")) / command_name
        self.assertTrue(command.is_file(), f"Installed command is missing: {command}")

        for arguments, expected in (
            (("add", "Coffee", "0.10", "--category", "Food"), "Added 0.10 to food."),
            (("summary",), "food\t0.10\nTotal\t0.10"),
        ):
            with self.subTest(command=arguments[0]):
                result = subprocess.run(
                    [str(command), *arguments],
                    cwd=self.data_file.parent,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)

        self.assertTrue(self.data_file.with_name("expenses.sqlite3").is_file())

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

    def test_views_do_not_create_a_missing_database(self):
        for command in ("list", "summary"):
            with self.subTest(command=command):
                result = self.run_tracker(command)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), "No expenses yet.")
                self.assertFalse(self.data_file.exists())

    def test_list_filters_by_category_in_entry_order(self):
        for description, amount, category in (
            ("Coffee", "0.10", "Food"),
            ("Bus fare", "2.50", "Travel"),
            ("Toast", "0.20", "food"),
            ("Supplies", "1.00", "Maker's club"),
        ):
            result = self.run_tracker("add", description, amount, "--category", category)
            self.assertEqual(result.returncode, 0, result.stderr)

        for category, expected in (
            ("  FOOD  ", ["0.10\tfood\tCoffee", "0.20\tfood\tToast"]),
            ("MAKER'S CLUB", ["1.00\tmaker's club\tSupplies"]),
            ("Books", ["No expenses found in category: Books."]),
        ):
            with self.subTest(category=category):
                result = self.run_tracker("list", "--category", category)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), expected)

    def test_list_filter_does_not_create_a_missing_database(self):
        result = self.run_tracker("list", "--category", "Food")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "No expenses found in category: Food.")
        self.assertFalse(self.data_file.exists())

        invalid = self.run_tracker("list", "--category", "  ")
        self.assertEqual(invalid.returncode, 2)
        self.assertIn("--category", invalid.stderr)
        self.assertFalse(self.data_file.exists())

    def test_views_leave_an_unrelated_database_unchanged(self):
        with closing(sqlite3.connect(self.data_file)) as connection, connection:
            connection.execute("CREATE TABLE notes (text TEXT)")
        original = self.data_file.read_bytes()

        for command in ("list", "summary"):
            with self.subTest(command=command):
                result = self.run_tracker(command)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Could not use the expense database:", result.stderr)
                self.assertEqual(self.data_file.read_bytes(), original)

    def test_concurrent_adds_keep_both_records(self):
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(self.run_tracker, "add", "Coffee", "0.10", "--category", "Food")
            second = executor.submit(self.run_tracker, "add", "Toast", "0.20", "--category", "Food")
            for pending in (first, second):
                result = pending.result()
                self.assertEqual(result.returncode, 0, result.stderr)

        summary = self.run_tracker("summary")
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertEqual(summary.stdout.splitlines(), ["food\t0.30", "Total\t0.30"])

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
