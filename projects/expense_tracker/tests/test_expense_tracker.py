import csv
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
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

    def write_import(self, transactions: str) -> Path:
        path = self.data_file.with_name("import.csv")
        path.write_text(
            "transaction_id,date,description,category,amount\n" + transactions,
            encoding="utf-8",
        )
        return path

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

    def test_add_defaults_to_the_local_date(self):
        before = date.today().isoformat()
        result = self.run_tracker("add", "Coffee", "2.50", "--category", "Food")
        after = date.today().isoformat()
        self.assertEqual(result.returncode, 0, result.stderr)

        listing = self.run_tracker("list", "--show-date")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertIn(
            listing.stdout.strip(),
            {f"{day}\t2.50\tfood\tCoffee" for day in (before, after)},
        )

    def test_date_range_includes_both_bounds_and_combines_with_category(self):
        for description, day, category in (
            ("Before the range", "2024-01-31", "Food"),
            ("First day", "2024-02-01", "Food"),
            ("Another category", "2024-02-15", "Travel"),
            ("Leap day", "2024-02-29", "Food"),
            ("After the range", "2024-03-01", "Food"),
        ):
            result = self.run_tracker(
                "add", description, "1.00", "--category", category, "--date", day
            )
            self.assertEqual(result.returncode, 0, result.stderr)

        listing = self.run_tracker(
            "list", "--category", "FOOD", "--from", "2024-02-01", "--to", "2024-02-29",
            "--show-date",
        )
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(
            listing.stdout.splitlines(),
            ["2024-02-01\t1.00\tfood\tFirst day", "2024-02-29\t1.00\tfood\tLeap day"],
        )
        single_bound = self.run_tracker("list", "--from", "2024-02-29")
        self.assertEqual(single_bound.returncode, 0, single_bound.stderr)
        self.assertEqual(
            single_bound.stdout.splitlines(),
            ["1.00\tfood\tLeap day", "1.00\tfood\tAfter the range"],
        )

    def test_rejects_invalid_dates_and_reversed_ranges(self):
        for arguments, message in (
            (("add", "Coffee", "1", "--category", "Food", "--date", "2025-02-29"), "YYYY-MM-DD"),
            (("list", "--to", "20250201"), "YYYY-MM-DD"),
            (("list", "--from", "2025-02-02", "--to", "2025-02-01"), "--from must be on or before --to"),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_tracker(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.data_file.exists())

    def test_upgrades_an_existing_database_without_guessing_old_dates(self):
        with closing(sqlite3.connect(self.data_file)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE expenses (
                    id INTEGER PRIMARY KEY,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0)
                )
                """
            )
            connection.execute("INSERT INTO expenses VALUES (7, 'Old coffee', 'food', 150)")

        original = self.data_file.read_bytes()
        listing = self.run_tracker("list", "--show-date")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(listing.stdout.strip(), "Unknown\t1.50\tfood\tOld coffee")
        monthly = self.run_tracker("summary", "--month", "2025-02")
        self.assertEqual(monthly.returncode, 0, monthly.stderr)
        self.assertEqual(monthly.stdout.strip(), "Total\t0.00")
        self.assertEqual(self.data_file.read_bytes(), original)

        budget = self.run_tracker("budget", "set", "4.00", "--month", "2025-02", "--category", "Food")
        self.assertEqual(budget.returncode, 0, budget.stderr)
        with closing(sqlite3.connect(self.data_file)) as connection:
            columns = [column[1] for column in connection.execute("PRAGMA table_info(expenses)")]
        self.assertNotIn("spent_on", columns)

        report = self.run_tracker("budget", "report", "--month", "2025-02")
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(report.stdout.splitlines()[1:], ["food\t4.00\t0.00\t4.00\tWithin budget"])

        for description in ("Fresh coffee", "Toast"):
            result = self.run_tracker(
                "add", description, "2.50", "--category", "Food", "--date", "2025-02-01"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        with closing(sqlite3.connect(self.data_file)) as connection:
            rows = connection.execute(
                "SELECT id, description, spent_on FROM expenses ORDER BY id"
            ).fetchall()
        self.assertEqual(
            rows,
            [(7, "Old coffee", None), (8, "Fresh coffee", "2025-02-01"), (9, "Toast", "2025-02-01")],
        )

        monthly = self.run_tracker("summary", "--month", "2025-02")
        all_time = self.run_tracker("summary")
        self.assertEqual(monthly.returncode, 0, monthly.stderr)
        self.assertEqual(all_time.returncode, 0, all_time.stderr)
        self.assertEqual(monthly.stdout.splitlines(), ["food\t5.00", "Total\t5.00"])
        self.assertEqual(all_time.stdout.splitlines(), ["food\t6.50", "Total\t6.50"])
        report = self.run_tracker("budget", "report", "--month", "2025-02")
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(report.stdout.splitlines()[1:], ["food\t4.00\t5.00\t-1.00\tOver budget"])

    def test_monthly_csv_matches_displayed_totals_and_preserves_existing_output(self):
        for description, amount, category, day in (
            ("January", "50.00", "Food", "2024-01-31"),
            ("Coffee", "0.10", "Food", "2024-02-01"),
            ("Toast", "0.20", "food", "2024-02-29"),
            ("Bus fare", "2.50", "Travel", "2024-02-15"),
            ("March", "50.00", "Travel", "2024-03-01"),
        ):
            result = self.run_tracker(
                "add", description, amount, "--category", category, "--date", day
            )
            self.assertEqual(result.returncode, 0, result.stderr)

        report_path = self.data_file.with_name("monthly report.csv")
        arguments = ("summary", "--month", "2024-02", "--csv", str(report_path))
        result = self.run_tracker(*arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["food\t0.30", "travel\t2.50", "Total\t2.80"])
        with report_path.open(encoding="utf-8", newline="") as report:
            self.assertEqual(
                list(csv.reader(report)),
                [["category", "total"], ["food", "0.30"], ["travel", "2.50"], ["Total", "2.80"]],
            )

        original = report_path.read_bytes()
        retry = self.run_tracker(*arguments)
        self.assertEqual(retry.returncode, 1)
        self.assertIn("Could not export the summary:", retry.stderr)
        self.assertEqual(report_path.read_bytes(), original)

    def test_empty_month_can_be_exported_without_creating_database(self):
        report_path = self.data_file.with_name("empty month.csv")
        result = self.run_tracker("summary", "--month", "2024-02", "--csv", str(report_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "Total\t0.00")
        with report_path.open(encoding="utf-8", newline="") as report:
            self.assertEqual(list(csv.reader(report)), [["category", "total"], ["Total", "0.00"]])
        self.assertFalse(self.data_file.exists())

    def test_summary_rejects_invalid_months_and_requires_a_month_for_export(self):
        report_path = self.data_file.with_name("report.csv")
        for arguments, message in (
            (("--month", "2024-2"), "YYYY-MM"),
            (("--month", "2024-13"), "YYYY-MM"),
            (("--csv", str(report_path)), "--csv requires --month"),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_tracker("summary", *arguments)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertFalse(report_path.exists())
                self.assertFalse(self.data_file.exists())

    def test_budget_can_be_updated_and_removed_without_affecting_other_months(self):
        for month, category, amount in (
            ("2026-12", "Food", "80"),
            ("2027-01", "Food", "100"),
            ("2026-12", " FOOD ", "95.10"),
            ("2026-12", "Travel", "10"),
        ):
            result = self.run_tracker(
                "budget", "set", amount, "--month", month, "--category", category
            )
            self.assertEqual(result.returncode, 0, result.stderr)

        listing = self.run_tracker("budget", "list", "--month", "2026-12")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(listing.stdout.splitlines(), ["food\t95.10", "travel\t10.00"])

        removal = self.run_tracker("budget", "remove", "--month", "2026-12", "--category", "FOOD")
        self.assertEqual(removal.returncode, 0, removal.stderr)
        self.assertEqual(removal.stdout.strip(), "Removed the 2026-12 budget for food.")
        december = self.run_tracker("budget", "list", "--month", "2026-12")
        january = self.run_tracker("budget", "list", "--month", "2027-01")
        self.assertEqual(december.returncode, 0, december.stderr)
        self.assertEqual(january.returncode, 0, january.stderr)
        self.assertEqual(december.stdout.strip(), "travel\t10.00")
        self.assertEqual(january.stdout.strip(), "food\t100.00")

    def test_budget_reads_and_missing_removals_do_not_create_a_database(self):
        for arguments, expected in (
            (("list", "--month", "2026-12"), "No budgets set for 2026-12."),
            (("report", "--month", "2026-12"), "No budgets or expenses for 2026-12."),
            (
                ("remove", "--month", "2026-12", "--category", "Food"),
                "No budget set for food in 2026-12.",
            ),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_tracker("budget", *arguments)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)
                self.assertFalse(self.data_file.exists())

    def test_rejects_invalid_budget_inputs_before_opening_database(self):
        for amount, month, category, message in (
            ("0", "2026-12", "Food", "greater than zero"),
            ("10", "2026-13", "Food", "YYYY-MM"),
            ("10", "2026-12", " ", "non-empty"),
        ):
            with self.subTest(amount=amount, month=month, category=category):
                result = self.run_tracker(
                    "budget", "set", amount, "--month", month, "--category", category
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.data_file.exists())

    def test_budget_report_compares_one_month_and_keeps_totals_exact(self):
        for month, category, amount in (
            ("2026-12", "Food", "0.29"),
            ("2026-12", "Home", "1.50"),
            ("2026-12", "Travel", "30"),
            ("2027-01", "Gifts", "25"),
        ):
            result = self.run_tracker(
                "budget", "set", amount, "--month", month, "--category", category
            )
            self.assertEqual(result.returncode, 0, result.stderr)

        for day, category, amount in (
            ("2026-11-30", "Food", "100"),
            ("2026-12-01", "Food", "0.10"),
            ("2026-12-31", "Food", "0.20"),
            ("2026-12-15", "Home", "1.50"),
            ("2026-12-15", "Books", "2.00"),
            ("2027-01-01", "Food", "100"),
        ):
            result = self.run_tracker(
                "add", "Sample expense", amount, "--category", category, "--date", day,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

        report = self.run_tracker("budget", "report", "--month", "2026-12")
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(
            report.stdout.splitlines(),
            [
                "Category\tBudget\tSpent\tRemaining\tStatus",
                "books\t-\t2.00\t-\tUnbudgeted",
                "food\t0.29\t0.30\t-0.01\tOver budget",
                "home\t1.50\t1.50\t0.00\tAt budget",
                "travel\t30.00\t0.00\t30.00\tWithin budget",
            ],
        )

    def test_import_previews_retries_and_updates_monthly_reports(self):
        path = self.write_import(
            "01,2024-02-01,Coffee,Food,0.10\n"
            "02,2024-02-01,Coffee,Food,0.10\n"
            "01,2024-02-01,Coffee,food,.1\n"
            "03,2024-02-29,Bus fare,Travel,2.50\n"
            "04,2024-01-31,Dinner,Food,10.00\n"
        )
        arguments = ("import", str(path), "--source", "Sample statement")

        fresh_preview = self.run_tracker(*arguments, "--dry-run")
        self.assertEqual(fresh_preview.returncode, 0, fresh_preview.stderr)
        self.assertEqual(fresh_preview.stdout.strip(), "Dry run: 4 to import, 1 to skip.")
        self.assertFalse(self.data_file.exists())

        budget = self.run_tracker("budget", "set", "0.19", "--month", "2024-02", "--category", "Food")
        self.assertEqual(budget.returncode, 0, budget.stderr)
        original = self.data_file.read_bytes()
        existing_preview = self.run_tracker(*arguments, "--dry-run")
        self.assertEqual(existing_preview.returncode, 0, existing_preview.stderr)
        self.assertEqual(existing_preview.stdout, fresh_preview.stdout)
        self.assertEqual(self.data_file.read_bytes(), original)

        applied = self.run_tracker(*arguments)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertEqual(applied.stdout.strip(), "Import complete: 4 added, 1 skipped.")

        renamed = path.with_name("statement copy.csv")
        path.rename(renamed)
        retry = self.run_tracker("import", str(renamed), "--source", " SAMPLE STATEMENT ")
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(retry.stdout.strip(), "Import complete: 0 added, 5 skipped.")

        summary = self.run_tracker("summary", "--month", "2024-02")
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertEqual(summary.stdout.splitlines(), ["food\t0.20", "travel\t2.50", "Total\t2.70"])
        report = self.run_tracker("budget", "report", "--month", "2024-02")
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(
            report.stdout.splitlines()[1:],
            ["food\t0.19\t0.20\t-0.01\tOver budget", "travel\t-\t2.50\t-\tUnbudgeted"],
        )

        other = self.run_tracker("import", str(renamed), "--source", "Another sample")
        self.assertEqual(other.returncode, 0, other.stderr)
        self.assertEqual(other.stdout.strip(), "Import complete: 4 added, 1 skipped.")

    def test_invalid_import_does_not_create_a_database(self):
        path = self.write_import(
            "1,2024-02-01,Coffee,Food,0.10\n"
            "2,2024-02-30,Dinner,Food,10.00\n"
        )
        for options in ((), ("--dry-run",)):
            with self.subTest(options=options):
                result = self.run_tracker("import", str(path), "--source", "Sample", *options)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Line 3: use a valid date", result.stderr)
                self.assertFalse(self.data_file.exists())

        path.write_bytes(b"\xff")
        result = self.run_tracker("import", str(path), "--source", "Sample")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Input file is not valid UTF-8", result.stderr)
        self.assertFalse(self.data_file.exists())

    def test_conflicting_import_leaves_existing_database_unchanged(self):
        path = self.write_import("existing,2024-02-01,Coffee,Food,0.10\n")
        arguments = ("import", str(path), "--source", "Sample")
        applied = self.run_tracker(*arguments)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        original = self.data_file.read_bytes()
        self.write_import(
            "new,2024-02-02,Toast,Food,0.20\n"
            "existing,2024-02-01,Coffee,Food,0.15\n"
        )

        for options in (("--dry-run",), ()):
            with self.subTest(options=options):
                result = self.run_tracker(*arguments, *options)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Line 3: transaction ID 'existing'", result.stderr)
                self.assertIn("different details", result.stderr)
                self.assertEqual(self.data_file.read_bytes(), original)

    def test_write_failure_rolls_back_entire_import_and_legacy_upgrade(self):
        with closing(sqlite3.connect(self.data_file)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE expenses (
                    id INTEGER PRIMARY KEY,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0)
                )
                """
            )
            connection.execute("INSERT INTO expenses VALUES (7, 'Legacy expense', 'food', 150)")
            connection.execute(
                """
                CREATE TRIGGER reject_sample BEFORE INSERT ON expenses
                WHEN NEW.description = 'Rejected expense'
                BEGIN
                    SELECT RAISE(ABORT, 'simulated storage failure');
                END
                """
            )

        path = self.write_import(
            "1,2024-02-01,First expense,Food,0.10\n"
            "2,2024-02-01,Rejected expense,Food,0.20\n"
        )
        arguments = ("import", str(path), "--source", "Sample")
        result = self.run_tracker(*arguments)
        self.assertEqual(result.returncode, 1)
        self.assertIn("simulated storage failure", result.stderr)

        with closing(sqlite3.connect(self.data_file)) as connection, connection:
            self.assertEqual(
                connection.execute("SELECT * FROM expenses").fetchall(),
                [(7, "Legacy expense", "food", 150)],
            )
            self.assertIsNone(connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'expense_imports'"
            ).fetchone())
            connection.execute("DROP TRIGGER reject_sample")

        retry = self.run_tracker(*arguments)
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(retry.stdout.strip(), "Import complete: 2 added, 0 skipped.")
        listing = self.run_tracker("list", "--show-date")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(
            listing.stdout.splitlines(),
            [
                "Unknown\t1.50\tfood\tLegacy expense",
                "2024-02-01\t0.10\tfood\tFirst expense",
                "2024-02-01\t0.20\tfood\tRejected expense",
            ],
        )

    def test_concurrent_imports_store_each_id_once(self):
        path = self.write_import("1,2024-02-01,Coffee,Food,0.10\n")
        arguments = ("import", str(path), "--source", "Sample")
        with ThreadPoolExecutor(max_workers=2) as executor:
            pending = [executor.submit(self.run_tracker, *arguments) for _ in range(2)]
            results = [call.result() for call in pending]

        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertCountEqual(
            [result.stdout.strip() for result in results],
            ["Import complete: 1 added, 0 skipped.", "Import complete: 0 added, 1 skipped."],
        )
        listing = self.run_tracker("list")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(listing.stdout.splitlines(), ["0.10\tfood\tCoffee"])

    def test_expense_ids_allow_inspecting_import_origin(self):
        path = self.write_import("external-42,2024-02-29,Coffee,Food,0.10\n")
        imported = self.run_tracker("import", str(path), "--source", "Sample statement")
        self.assertEqual(imported.returncode, 0, imported.stderr)
        listing = self.run_tracker("list", "--show-id", "--show-date")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(listing.stdout.strip(), "1\t2024-02-29\t0.10\tfood\tCoffee")

        details = self.run_tracker("expense", "show", "1")
        self.assertEqual(details.returncode, 0, details.stderr)
        for field in (
            "ID\t1", "Date\t2024-02-29", "Amount\t0.10", "Category\tfood",
            "Description\tCoffee", "Import source\tsample statement", "Transaction ID\texternal-42",
        ):
            self.assertIn(field, details.stdout.splitlines())

    def test_unknown_and_invalid_expense_ids_do_not_create_database(self):
        for expense_id, status, message in (
            ("1", 1, "Expense 1 was not found."),
            ("0", 2, "positive expense ID"),
            ("9223372036854775808", 2, "SQLite's integer range"),
        ):
            with self.subTest(expense_id=expense_id):
                result = self.run_tracker("expense", "show", expense_id)
                self.assertEqual(result.returncode, status)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.data_file.exists())

    def test_edits_move_spending_and_reimports_compare_the_original_values(self):
        original = "ref-1,2024-02-29,Coffee,Food,0.10\n"
        path = self.write_import(original)
        import_args = ("import", str(path), "--source", "Sample")
        imported = self.run_tracker(*import_args)
        self.assertEqual(imported.returncode, 0, imported.stderr)

        correction = (
            "expense", "edit", "1", "--description", "Station coffee",
            "--category", "Travel", "--date", "2024-03-01",
        )
        for expected in ("Updated expense 1.", "Expense 1 already has those details."):
            result = self.run_tracker(*correction)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), expected)
        latest = self.run_tracker("expense", "edit", "1", "--description", "Station cafe")
        self.assertEqual(latest.returncode, 0, latest.stderr)

        preview = self.run_tracker(*import_args, "--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(preview.stdout.strip(), "Dry run: 0 to import, 1 to skip.")
        retry = self.run_tracker(*import_args)
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(retry.stdout.strip(), "Import complete: 0 added, 1 skipped.")

        self.write_import("ref-1,2024-03-01,Station cafe,Travel,0.10\n")
        conflict = self.run_tracker(*import_args)
        self.assertEqual(conflict.returncode, 1)
        self.assertIn("Line 2: transaction ID 'ref-1'", conflict.stderr)

        february = self.run_tracker("summary", "--month", "2024-02")
        march = self.run_tracker("summary", "--month", "2024-03")
        self.assertEqual(february.returncode, 0, february.stderr)
        self.assertEqual(march.returncode, 0, march.stderr)
        self.assertEqual(february.stdout.strip(), "Total\t0.00")
        self.assertEqual(march.stdout.splitlines(), ["travel\t0.10", "Total\t0.10"])

        details = self.run_tracker("expense", "show", "1")
        self.assertEqual(details.returncode, 0, details.stderr)
        self.assertIn("Description\tStation cafe", details.stdout.splitlines())
        self.assertIn("Transaction ID\tref-1", details.stdout.splitlines())
        edits = [line.split("\t", 1)[1] for line in details.stdout.splitlines() if "\tEdited\t" in line]
        self.assertEqual(
            edits, ["Edited\t2024-02-29\tfood\tCoffee", "Edited\t2024-03-01\ttravel\tStation coffee"]
        )

    def test_voids_stay_visible_in_history_without_counting_toward_reports(self):
        path = self.write_import("ref-1,2024-02-29,Coffee,Food,0.10\n")
        import_args = ("import", str(path), "--source", "Sample")
        for arguments in (
            import_args,
            ("add", "Toast", "0.20", "--category", "Food", "--date", "2024-02-29"),
            ("budget", "set", "0.30", "--category", "Food", "--month", "2024-02"),
        ):
            result = self.run_tracker(*arguments)
            self.assertEqual(result.returncode, 0, result.stderr)

        for expected in ("Voided expense 1.", "Expense 1 is already voided."):
            result = self.run_tracker("expense", "void", "1")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), expected)
        edit = self.run_tracker("expense", "edit", "1", "--category", "Travel")
        self.assertEqual(edit.returncode, 1)
        self.assertIn("voided and cannot be edited", edit.stderr)

        retry = self.run_tracker(*import_args)
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(retry.stdout.strip(), "Import complete: 0 added, 1 skipped.")

        default_list = self.run_tracker("list")
        listing = self.run_tracker("list", "--show-id", "--include-voided")
        summary = self.run_tracker("summary")
        budget = self.run_tracker("budget", "report", "--month", "2024-02")
        for result in (default_list, listing, summary, budget):
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(default_list.stdout.strip(), "0.20\tfood\tToast")
        self.assertEqual(
            listing.stdout.splitlines(),
            ["1\t0.10\tfood\tCoffee\tVoided", "2\t0.20\tfood\tToast\tActive"],
        )
        self.assertEqual(summary.stdout.splitlines(), ["food\t0.20", "Total\t0.20"])
        self.assertEqual(
            budget.stdout.splitlines()[1:], ["food\t0.30\t0.20\t0.10\tWithin budget"]
        )
        details = self.run_tracker("expense", "show", "1")
        self.assertEqual(details.returncode, 0, details.stderr)
        self.assertIn("Status\tVoided", details.stdout.splitlines())
        self.assertEqual(details.stdout.count("\tVoided\t2024-02-29\tfood\tCoffee"), 1)

    def test_failed_legacy_edit_rolls_back_the_schema_and_history(self):
        with closing(sqlite3.connect(self.data_file)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE expenses (
                    id INTEGER PRIMARY KEY,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL
                )
                """
            )
            connection.execute("INSERT INTO expenses VALUES (7, 'Legacy coffee', 'food', 150)")
            connection.execute(
                """
                CREATE TRIGGER reject_category BEFORE UPDATE ON expenses
                WHEN NEW.category = 'blocked'
                BEGIN
                    SELECT RAISE(ABORT, 'simulated update failure');
                END
                """
            )

        attempted = self.run_tracker("expense", "edit", "7", "--category", "Blocked")
        self.assertEqual(attempted.returncode, 1)
        self.assertIn("simulated update failure", attempted.stderr)
        with closing(sqlite3.connect(self.data_file)) as connection:
            self.assertEqual(connection.execute("SELECT * FROM expenses").fetchall(), [
                (7, "Legacy coffee", "food", 150)
            ])
            self.assertIsNone(connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'expense_history'"
            ).fetchone())

        update = self.run_tracker("expense", "edit", "7", "--category", "Travel")
        self.assertEqual(update.returncode, 0, update.stderr)
        details = self.run_tracker("expense", "show", "7")
        self.assertEqual(details.returncode, 0, details.stderr)
        self.assertIn("Date\tUnknown", details.stdout.splitlines())
        self.assertIn("\tEdited\tUnknown\tfood\tLegacy coffee", details.stdout)

    def test_expense_mutations_validate_before_creating_files(self):
        for arguments, status, message in (
            (("edit", "1"), 2, "provide at least one"),
            (("edit", "1", "--date", "2025-02-29"), 2, "YYYY-MM-DD"),
            (("edit", "1", "--category", "Food"), 1, "Expense 1 was not found."),
            (("void", "1"), 1, "Expense 1 was not found."),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_tracker("expense", *arguments)
                self.assertEqual(result.returncode, status)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.data_file.exists())
