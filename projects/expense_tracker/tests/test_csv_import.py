import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from expense_tracker.csv_import import ExpenseCSVError, read_expense_csv
from expense_tracker.storage import Expense


HEADER = "transaction_id,date,description,category,amount\n"


class ExpenseCSVTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "expenses.csv"

    def test_reads_utf8_bom_quoted_fields_and_identical_repeats(self):
        self.path.write_text(
            HEADER
            + 'Ref-1,2024-02-29,"Café, lunch", Food ,0.10\n'
            + 'Ref-1,2024-02-29,"Café, lunch",food,.1\n'
            + 'ref-1,2024-02-29,"Café, lunch",food,0.10\n',
            encoding="utf-8-sig",
        )

        rows, duplicates = read_expense_csv(self.path)
        self.assertEqual(duplicates, 1)
        self.assertEqual([row.transaction_id for row in rows], ["Ref-1", "ref-1"])
        self.assertEqual([row.line_number for row in rows], [2, 4])
        self.assertEqual(rows[0].expense, Expense("Café, lunch", "food", 10, date(2024, 2, 29)))
        self.assertEqual(rows[1].expense, rows[0].expense)

    def test_reports_invalid_rows_by_physical_line_number(self):
        self.path.write_text(
            HEADER
            + '1,2024-02-29,"Line one\nline two",Food,1.00\n'
            + "2,2025-02-29,Coffee,Food,1.00\n"
            + "3,2024-02-29,,Food,1.00\n"
            + "4,2024-02-29,Coffee,Food\n"
            + "5,2024-02-29,Coffee,Food,1.001\n",
            encoding="utf-8",
        )

        with self.assertRaises(ExpenseCSVError) as error:
            read_expense_csv(self.path)
        self.assertEqual(
            str(error.exception).splitlines(),
            [
                "Line 4: use a valid date in YYYY-MM-DD format.",
                "Line 5: missing description.",
                "Line 6: expected 5 fields, got 4.",
                "Line 7: use a positive amount with up to two decimal places.",
            ],
        )

    def test_rejects_malformed_headers_and_records(self):
        for contents, message in (
            ("id,date,description,category,amount\n", "Line 1: expected header"),
            (HEADER + '1,2024-02-29,"unclosed', "Line 2: invalid CSV"),
        ):
            with self.subTest(message=message):
                self.path.write_text(contents, encoding="utf-8")
                with self.assertRaises(ExpenseCSVError) as error:
                    read_expense_csv(self.path)
                self.assertIn(message, str(error.exception))

    def test_rejects_conflicting_ids_within_the_file(self):
        self.path.write_text(
            HEADER
            + "1,2024-02-29,Coffee,Food,1.00\n"
            + "1,2024-02-29,Coffee,Food,2.00\n",
            encoding="utf-8",
        )
        with self.assertRaises(ExpenseCSVError) as error:
            read_expense_csv(self.path)
        self.assertIn("Line 3: transaction ID '1' has different details than on line 2.", str(error.exception))
