import csv
import json
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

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
            source.write_text("Cat, dog. Cat!", encoding="utf-8")
            csv_path = root / "report.csv"
            json_path = root / "report.json"

            self.assertEqual(main([str(source), str(csv_path)]), 0)
            with csv_path.open(encoding="utf-8", newline="") as report:
                self.assertEqual(
                    list(csv.reader(report)),
                    [["word", "count"], ["cat", "2"], ["dog", "1"]],
                )

            self.assertEqual(main([str(source), str(json_path)]), 0)
            self.assertEqual(
                json.loads(json_path.read_text(encoding="utf-8")),
                [{"word": "cat", "count": 2}, {"word": "dog", "count": 1}],
            )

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
            self.assertEqual(errors.getvalue().count("Could not create the report:"), 2)
