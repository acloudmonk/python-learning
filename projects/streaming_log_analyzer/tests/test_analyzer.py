import contextlib
import io
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from streaming_log_analyzer import benchmark, cli
from streaming_log_analyzer.analyzer import analyze_file, iter_records, summarize


SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample.tsv"


class AnalyzerTests(unittest.TestCase):
    def test_sample_metrics_and_query_grouping(self):
        report = analyze_file(SAMPLE)
        self.assertEqual((report.requests, report.malformed), (6, 1))
        self.assertEqual((report.client_errors, report.server_errors), (1, 1))
        self.assertAlmostEqual(report.error_rate, 1 / 3)
        self.assertEqual(report.busiest(2), [("/api/tickets", 3), ("/health", 2)])

    def test_ties_use_path_order_and_invalid_rows_do_not_interrupt_processing(self):
        report = summarize(iter((
            b"299\t/z\r\n", b"200\t/a\n", b"600\t/invalid\n", b"two hundred\t/a\n",
            b"200\tno-leading-slash\n", b"200\t/extra\tcolumn\n", b"200\t/has space\n",
            b"200\t/\xff\n", b"\n", b"599\t/final",
        )))
        self.assertEqual((report.requests, report.malformed, report.server_errors), (3, 7, 1))
        self.assertEqual(report.endpoints, Counter({"/a": 1, "/z": 1, "/final": 1}))
        self.assertEqual(report.busiest(2), [("/a", 1), ("/final", 1)])

    def test_generator_reads_one_line_at_a_time(self):
        consumed = []

        def lines():
            for index in range(3):
                consumed.append(index)
                yield b"200\t/health\n"

        records = iter_records(lines())
        self.assertEqual(consumed, [])
        self.assertEqual(next(records), (200, "/health"))
        self.assertEqual(consumed, [0])
        self.assertEqual(len(list(records)), 2)

    def test_no_valid_requests_have_zero_error_rate(self):
        for lines, malformed in (([], 0), ([b"bad row\n"], 1)):
            with self.subTest(malformed=malformed):
                report = summarize(lines)
                self.assertEqual(report.requests, 0)
                self.assertEqual(report.malformed, malformed)
                self.assertEqual(report.error_rate, 0.0)
                self.assertEqual(report.busiest(5), [])

    def test_whole_file_baseline_matches_streaming_results(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "synthetic.tsv"
            benchmark.write_synthetic_log(path, 120)
            streamed, streaming_peak = benchmark.measure(analyze_file, path)
            buffered, buffered_peak = benchmark.measure(benchmark.analyze_in_memory, path)
        self.assertEqual(streamed, buffered)
        self.assertEqual((streamed.requests, streamed.malformed), (100, 20))
        self.assertGreater(streaming_peak, 0)
        self.assertGreater(buffered_peak, 0)

    def test_cli_prints_summary_and_honors_top(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(cli.main([str(SAMPLE), "--top", "1"]), 0)
        self.assertEqual(output.getvalue().splitlines(), [
            "Requests\t6", "Malformed lines\t1", "Client errors (4xx)\t1",
            "Server errors (5xx)\t1", "Error rate\t33.33%", "Busiest endpoints", "/api/tickets\t3",
        ])

    def test_cli_reports_an_unreadable_path_and_rejects_invalid_limits(self):
        with TemporaryDirectory() as folder:
            missing = str(Path(folder) / "missing.tsv")
            output, errors = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(output):
                self.assertEqual(cli.main([missing]), 1)
                with self.assertRaises(SystemExit) as invalid:
                    cli.main([missing, "--top", "0"])
            self.assertEqual(invalid.exception.code, 2)
            self.assertIn("Could not read the log", errors.getvalue())
            self.assertIn("--top must be positive", errors.getvalue())
            self.assertEqual(output.getvalue(), "")
