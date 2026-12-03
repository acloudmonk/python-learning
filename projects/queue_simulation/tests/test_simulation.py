import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from queue_simulation.cli import main
from queue_simulation.simulation import (
    Customer,
    WaitSummary,
    customer_waits,
    generate_workload,
    summarize_waits,
)


class SimulationTests(unittest.TestCase):
    def test_hand_calculated_single_server(self):
        customers = [Customer(0, 4), Customer(1, 3), Customer(2, 2)]
        self.assertEqual(customer_waits(customers, servers=1), [0, 3, 5])

    def test_hand_calculated_two_servers(self):
        customers = [Customer(0, 4), Customer(1, 3), Customer(2, 2)]
        self.assertEqual(customer_waits(customers, servers=2), [0, 0, 2])

    def test_tied_arrivals_follow_input_order_and_idle_server_starts_immediately(self):
        customers = [Customer(0, 2), Customer(0, 5), Customer(9, 1)]
        self.assertEqual(customer_waits(customers, servers=1), [0, 2, 0])

    def test_more_servers_than_customers_give_no_wait(self):
        customers = [Customer(0, 5), Customer(0, 5)]
        self.assertEqual(customer_waits(customers, servers=200), [0, 0])

    def test_summarizes_unsorted_waits_with_nearest_rank_percentile(self):
        summary = summarize_waits([*range(19, -1, -1), 0])
        self.assertEqual(summary, WaitSummary(mean=190 / 21, p95=18, maximum=19, waited=19))
        self.assertEqual(summarize_waits([3]), WaitSummary(mean=3, p95=3, maximum=3, waited=1))

    def test_workload_is_reproducible_and_reusable(self):
        parameters = {"mean_interarrival": 2, "mean_service": 4}
        customers = generate_workload(100, **parameters, seed=42)
        self.assertEqual(customers, generate_workload(100, **parameters, seed=42))
        self.assertNotEqual(customers, generate_workload(100, **parameters, seed=43))
        waits_one = customer_waits(customers, servers=1)
        waits_two = customer_waits(customers, servers=2)
        self.assertTrue(all(two <= one for one, two in zip(waits_one, waits_two, strict=True)))
        self.assertTrue(any(two < one for one, two in zip(waits_one, waits_two, strict=True)))

    def test_reports_invalid_workload(self):
        invalid = [
            ([Customer(-1, 2)], "Arrivals"),
            ([Customer(2, 1), Customer(1, 1)], "Arrivals"),
            ([Customer(0, float("inf"))], "Service times"),
            ([Customer(0, -1)], "Service times"),
            ([Customer(1e308, 1e308)], "numeric range"),
        ]
        for customers, message in invalid:
            with self.subTest(customers=customers), self.assertRaisesRegex(ValueError, message):
                customer_waits(customers, servers=1)


class CliTests(unittest.TestCase):
    def test_reports_unique_staffing_levels_in_order(self):
        output = StringIO()
        with redirect_stdout(output):
            status = main(["--customers", "1", "--staff", "3", "1", "3", "--seed", "7"])
        self.assertEqual(status, 0)
        title, columns, *rows = output.getvalue().splitlines()
        self.assertEqual(title, "Customers: 1 | Seed: 7 | Time unit: minutes")
        self.assertIn("P95 wait", columns)
        self.assertEqual([row.split() for row in rows], [
            ["1", "0.00", "0.00", "0.00", "0.0%"],
            ["3", "0.00", "0.00", "0.00", "0.0%"],
        ])

    def test_invalid_arguments_report_usage_errors(self):
        for flag, value, message in [
            ("--customers", "0", "Customers"),
            ("--staff", "0", "Staffing"),
            ("--mean-service", "inf", "Mean service"),
            ("--mean-interarrival", "nan", "Mean interarrival"),
        ]:
            output = StringIO()
            with self.subTest(flag=flag), redirect_stderr(output), self.assertRaises(SystemExit) as error:
                main([flag, value])
            self.assertEqual(error.exception.code, 2)
            self.assertIn(message, output.getvalue())
