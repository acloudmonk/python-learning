import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, date, datetime, time, timedelta
from io import StringIO
from zoneinfo import ZoneInfo

from timezone_meeting_planner.cli import main
from timezone_meeting_planner.planner import WorkingHours, find_overlap


def hours(zone, start, end):
    return WorkingHours(ZoneInfo(zone), time.fromisoformat(start), time.fromisoformat(end))


class PlannerTests(unittest.TestCase):
    def test_fractional_offset_and_seasonal_change(self):
        schedules = [
            hours("Europe/London", "09:00", "17:00"),
            hours("Asia/Kolkata", "09:00", "18:00"),
        ]
        for month, expected_start in [(1, 9), (7, 8)]:
            with self.subTest(month=month):
                window = find_overlap(date(2026, month, 15), schedules)
                self.assertEqual(window.start, datetime(2026, month, 15, expected_start, tzinfo=UTC))
                self.assertEqual(window.end, datetime(2026, month, 15, 12, 30, tzinfo=UTC))

    def test_overnight_intersection_crosses_utc_midnight(self):
        window = find_overlap(
            date(2026, 1, 15),
            [hours("UTC", "22:00", "03:00"), hours("America/New_York", "18:00", "20:00")],
        )
        self.assertEqual(window.start, datetime(2026, 1, 15, 23, tzinfo=UTC))
        self.assertEqual(window.end, datetime(2026, 1, 16, 1, tzinfo=UTC))

    def test_touching_or_disjoint_windows_have_no_overlap(self):
        for start in ("12:00", "13:00"):
            with self.subTest(start=start):
                self.assertIsNone(find_overlap(
                    date(2026, 1, 15),
                    [hours("UTC", "09:00", "12:00"), hours("UTC", start, "17:00")],
                ))

    def test_window_duration_uses_elapsed_time_across_clock_changes(self):
        for day, expected_hours in [(date(2024, 3, 10), 3), (date(2024, 11, 3), 5)]:
            with self.subTest(day=day):
                window = find_overlap(day, [hours("America/New_York", "00:00", "04:00")])
                self.assertEqual(window.duration, timedelta(hours=expected_hours))

    def test_nonexistent_and_ambiguous_boundaries_are_rejected(self):
        cases = [
            (date(2024, 3, 10), "02:30", "does not exist"),
            (date(2024, 11, 3), "01:30", "ambiguous"),
        ]
        for day, start, message in cases:
            with self.subTest(day=day), self.assertRaisesRegex(ValueError, message):
                find_overlap(day, [hours("America/New_York", start, "04:00")])

    def test_overnight_boundary_uses_the_following_days_offset_rules(self):
        with self.assertRaisesRegex(ValueError, "2024-03-10 .* does not exist"):
            find_overlap(date(2024, 3, 9), [hours("America/New_York", "22:00", "02:30")])

    def test_overnight_on_maximum_date_reports_range_error(self):
        with self.assertRaisesRegex(ValueError, "outside the supported date range"):
            find_overlap(date.max, [hours("UTC", "22:00", "02:00")])


class CliTests(unittest.TestCase):
    def test_prints_utc_and_local_time_for_all_three_zones(self):
        output = StringIO()
        with redirect_stdout(output):
            status = main([
                "2026-01-15",
                "--hours", "Europe/London", "09:00", "17:00",
                "--hours", "Asia/Kolkata", "09:00", "18:00",
                "--hours", "Africa/Johannesburg", "12:00", "16:00",
            ])
        self.assertEqual(status, 0)
        result = output.getvalue()
        self.assertIn("Shared working hours (2:30:00)", result)
        self.assertIn("UTC: 2026-01-15 10:00:00+00:00 to 2026-01-15 12:30:00+00:00", result)
        self.assertIn("Europe/London: 2026-01-15 10:00:00+00:00", result)
        self.assertIn("Asia/Kolkata: 2026-01-15 15:30:00+05:30", result)
        self.assertIn("Africa/Johannesburg: 2026-01-15 12:00:00+02:00", result)

    def test_no_overlap_is_a_successful_result(self):
        output = StringIO()
        with redirect_stdout(output):
            status = main([
                "2026-01-15", "--hours", "UTC", "09:00", "12:00",
                "--hours", "UTC", "12:00", "17:00",
            ])
        self.assertEqual(status, 0)
        self.assertEqual(output.getvalue(), "No shared working hours.\n")

    def test_bad_input_exits_with_usage_error(self):
        cases = [
            ("2026-02-30", "UTC", "09:00", "17:00", "Invalid date"),
            ("20260115", "UTC", "09:00", "17:00", "Invalid date"),
            ("2026-01-15", "Mars/Olympus", "09:00", "17:00", "Unknown time zone"),
            ("2026-01-15", "UTC", "9:00", "17:00", "Invalid clock time"),
            ("2026-01-15", "UTC", "09:00", "24:00", "Invalid clock time"),
            ("2026-01-15", "UTC", "09:00", "09:00", "start and end must be different"),
        ]
        for day, zone, start, end, message in cases:
            error = StringIO()
            with self.subTest(day=day, zone=zone, start=start, end=end):
                with redirect_stderr(error), self.assertRaises(SystemExit) as raised:
                    main([day, "--hours", zone, start, end])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn(message, error.getvalue())
