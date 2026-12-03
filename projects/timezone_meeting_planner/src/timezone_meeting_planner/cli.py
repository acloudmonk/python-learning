import argparse
import re
from datetime import date, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from timezone_meeting_planner.planner import WorkingHours, find_overlap


def _parse_time(value: str) -> time:
    if re.fullmatch(r"[0-9]{2}:[0-9]{2}", value):
        try:
            return time.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError(f"Invalid clock time {value!r}. Use 24-hour HH:MM.")


def _parse_hours(zone_name: str, start: str, end: str) -> WorkingHours:
    try:
        zone = ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(
            f"Unknown time zone {zone_name!r}. Use an IANA name such as Asia/Kolkata."
        ) from error
    return WorkingHours(zone, _parse_time(start), _parse_time(end))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find shared working hours.")
    parser.add_argument("day", metavar="YYYY-MM-DD", help="local date in each zone")
    parser.add_argument(
        "--hours",
        nargs=3,
        action="append",
        required=True,
        metavar=("ZONE", "START", "END"),
        help="IANA time zone and working hours in HH:MM (repeat for each person)",
    )
    args = parser.parse_args(argv)

    try:
        day = date.fromisoformat(args.day)
        if day.isoformat() != args.day:
            raise ValueError
    except ValueError:
        parser.error(f"Invalid date {args.day!r}. Use YYYY-MM-DD.")

    try:
        schedules = [_parse_hours(*values) for values in args.hours]
        overlap = find_overlap(day, schedules)
    except ValueError as error:
        parser.error(str(error))

    if overlap is None:
        print("No shared working hours.")
        return 0

    print(f"Shared working hours ({overlap.duration})")
    print(f"UTC: {overlap.start.isoformat(sep=' ')} to {overlap.end.isoformat(sep=' ')}")
    for zone in dict.fromkeys(hours.zone for hours in schedules):
        start = overlap.start.astimezone(zone).isoformat(sep=" ")
        end = overlap.end.astimezone(zone).isoformat(sep=" ")
        print(f"{zone.key}: {start} to {end}")
    return 0
