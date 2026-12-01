import csv
import json
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from word_frequency import main, word_frequencies


class WordFrequencyTests(unittest.TestCase):
    def test_case_punctuation_numbers_and_ties(self):
        self.assertEqual(
            word_frequencies("Pear, apple! PEAR. Apple42 banana's."),
            [("apple", 2), ("pear", 2), ("banana", 1), ("s", 1)],
        )

    def test_normalizes_unicode_and_handles_no_words(self):
        self.assertEqual(word_frequencies("Café CAFE\u0301"), [("café", 2)])
        self.assertEqual(word_frequencies("42 --"), [])

    def test_writes_csv_and_json(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "words.txt"
            source.write_text("Élan, café. CAFE\u0301! Kiwi, élan.", encoding="utf-8")
            csv_path = root / "report.csv"
            json_path = root / "report.json"

            self.assertEqual(main([str(source), str(csv_path)]), 0)
            with csv_path.open(encoding="utf-8", newline="") as report:
                self.assertEqual(
                    list(csv.reader(report)),
                    [["word", "count"], ["café", "2"], ["élan", "2"], ["kiwi", "1"]],
                )

            self.assertEqual(main([str(source), str(json_path)]), 0)
            self.assertEqual(
                json.loads(json_path.read_text(encoding="utf-8")),
                [
                    {"word": "café", "count": 2},
                    {"word": "élan", "count": 2},
                    {"word": "kiwi", "count": 1},
                ],
            )

    def test_top_limit_breaks_a_tie_at_the_cutoff_in_csv_and_json(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "words.txt"
            source.write_text("zebra zebra zebra pear pear apple apple", encoding="utf-8")
            csv_path = root / "top.csv"
            json_path = root / "top.json"

            self.assertEqual(main([str(source), str(csv_path), "--top", "2"]), 0)
            with csv_path.open(encoding="utf-8", newline="") as report:
                self.assertEqual(
                    list(csv.reader(report)),
                    [["word", "count"], ["zebra", "3"], ["apple", "2"]],
                )

            self.assertEqual(main([str(source), str(json_path), "--top", "2"]), 0)
            self.assertEqual(
                json.loads(json_path.read_text(encoding="utf-8")),
                [{"word": "zebra", "count": 3}, {"word": "apple", "count": 2}],
            )

    def test_top_limit_rejects_invalid_values_before_creating_a_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "words.txt"
            source.write_text("Cat, dog. Cat!", encoding="utf-8")
            report = root / "top.csv"

            for value in ("0", "-1", "many"):
                with self.subTest(value=value):
                    errors = StringIO()
                    with redirect_stderr(errors), self.assertRaises(SystemExit) as error:
                        main([str(source), str(report), "--top", value])
                    self.assertEqual(error.exception.code, 2)
                    self.assertIn("--top", errors.getvalue())
                    self.assertFalse(report.exists())

    def test_missing_source_and_existing_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "words.txt"
            report = root / "report.csv"
            errors = StringIO()

            with redirect_stderr(errors):
                self.assertEqual(main([str(source), str(report)]), 1)
            self.assertFalse(report.exists())

            source.write_text("One two", encoding="utf-8")
            report.write_text("original", encoding="utf-8")
            with redirect_stderr(errors):
                self.assertEqual(main([str(source), str(report)]), 1)
            self.assertEqual(report.read_text(encoding="utf-8"), "original")
            self.assertIn("Could not read the input file:", errors.getvalue())
            self.assertIn("Could not create the report:", errors.getvalue())

    def test_invalid_utf8_does_not_create_a_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "words.txt"
            source.write_bytes(b"valid text\n\xff")
            report = root / "report.csv"
            errors = StringIO()

            with redirect_stderr(errors):
                self.assertEqual(main([str(source), str(report)]), 1)

            self.assertIn("Input file is not valid UTF-8:", errors.getvalue())
            self.assertFalse(report.exists())

    def test_write_failure_removes_partial_report_and_allows_retry(self):
        def fail_after_writing(_rows, report, **_options):
            report.write("[\n")
            report.flush()
            raise OSError("simulated write failure")

        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "words.txt"
            source.write_text("One two", encoding="utf-8")
            report = root / "report.json"
            errors = StringIO()

            with (
                patch("word_frequency.json.dump", side_effect=fail_after_writing),
                redirect_stderr(errors),
            ):
                self.assertEqual(main([str(source), str(report)]), 1)

            self.assertIn("simulated write failure", errors.getvalue())
            self.assertFalse(report.exists())
            self.assertEqual(main([str(source), str(report)]), 0)
            self.assertEqual(
                json.loads(report.read_text(encoding="utf-8")),
                [{"word": "one", "count": 1}, {"word": "two", "count": 1}],
            )
