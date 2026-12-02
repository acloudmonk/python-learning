import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from streaming_log_analyzer import compare


class CompareTests(unittest.TestCase):
    def compare_logs(self, baseline: bytes, candidate: bytes, *options: str) -> tuple[int, str]:
        with TemporaryDirectory() as folder:
            root = Path(folder)
            old, new = root / "baseline.tsv", root / "candidate.tsv"
            old.write_bytes(baseline)
            new.write_bytes(candidate)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                status = compare.main([str(old), str(new), *options])
            return status, output.getvalue()

    def test_exact_threshold_passes_and_a_smaller_threshold_fails(self):
        baseline = b"200\t/x\n" * 9 + b"500\t/x\n"
        candidate = b"200\t/x\n" * 8 + b"404\t/x\n500\t/x\n"
        for threshold, exit_code, result in (("10.0", 0, "PASS"), ("9.999999999999999999", 3, "REGRESSION")):
            with self.subTest(threshold=threshold):
                status, output = self.compare_logs(baseline, candidate, "--max-increase-pp", threshold)
                self.assertEqual(status, exit_code)
                self.assertIn("Overall\t10\t10.00%\t10\t20.00%\t+10.00", output)
                self.assertIn(f"Overall result\t{result}", output)

    def test_endpoint_rows_cover_query_grouping_new_paths_removed_paths_and_bad_lines(self):
        baseline = b"200\t/api?view=compact\n200\t/gone\nmalformed\n"
        candidate = b"503\t/api?view=full\n404\t/new\n200\t/new\n200\t/\xff\n\n"
        status, output = self.compare_logs(baseline, candidate, "--max-increase-pp", "66.66")
        self.assertEqual(status, 3)
        rows = output.splitlines()
        self.assertEqual(rows[1:5], [
            "Overall\t2\t0.00%\t3\t66.67%\t+66.67",
            "/api\t1\t0.00%\t1\t100.00%\t+100.00",
            "/gone\t1\t0.00%\t0\tn/a\tremoved",
            "/new\t0\tn/a\t2\t50.00%\tnew",
        ])
        self.assertIn("Malformed lines\tBaseline 1\tCandidate 2", rows)

    def test_gate_uses_overall_change_even_if_an_endpoint_regresses(self):
        baseline = b"200\t/x\n500\t/x\n500\t/y\n500\t/y\n"
        candidate = b"500\t/x\n500\t/x\n200\t/y\n200\t/y\n"
        status, output = self.compare_logs(baseline, candidate)
        self.assertEqual(status, 0)
        self.assertIn("Overall\t4\t75.00%\t4\t50.00%\t-25.00", output)
        self.assertIn("/x\t2\t50.00%\t2\t100.00%\t+50.00", output)
        self.assertIn("Overall result\tPASS", output)

    def test_files_without_valid_requests_produce_no_gate_decision(self):
        valid = b"200\t/access\n"
        for baseline, candidate, explanation in (
            (b"", valid, "Overall\t0\tn/a\t1\t0.00%\tn/a"),
            (valid, b"garbage\n", "Overall\t1\t0.00%\t0\tn/a\tn/a"),
            (b"", b"", "Overall\t0\tn/a\t0\tn/a\tn/a"),
        ):
            with self.subTest(baseline=baseline, candidate=candidate):
                status, output = self.compare_logs(baseline, candidate)
                self.assertEqual(status, 1)
                self.assertIn(explanation, output)
                self.assertIn("Overall result\tINSUFFICIENT DATA", output)

    def test_unreadable_paths_and_invalid_thresholds_fail_clearly(self):
        with TemporaryDirectory() as folder:
            path = str(Path(folder) / "missing.tsv")
            output, errors = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(output):
                self.assertEqual(compare.main([path, path]), 1)
                for threshold in ("-1", "101", "NaN", "inf", "invalid"):
                    with self.subTest(threshold=threshold), self.assertRaises(SystemExit) as caught:
                        compare.main([path, path, "--max-increase-pp", threshold])
                    self.assertEqual(caught.exception.code, 2)
            self.assertIn("Could not read the logs", errors.getvalue())
            self.assertIn("number from 0 to 100 in percentage points", errors.getvalue())
            self.assertEqual(output.getvalue(), "")
