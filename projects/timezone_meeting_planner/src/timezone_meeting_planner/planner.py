from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class WorkingHours:
    zone: ZoneInfo
    start: time
    end: time


@dataclass(frozen=True)
class MeetingWindow:
    start: datetime
    end: datetime

    @property
    def duration(self) -> timedelta:
        return self.end - self.start


def _to_utc(day: date, clock: time, zone: ZoneInfo) -> datetime:
    wall_time = datetime.combine(day, clock)
    candidates = set()

    # Round-trip both interpretations to detect skipped and repeated wall times.
    for fold in (0, 1):
        instant = wall_time.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if instant.astimezone(zone).replace(tzinfo=None) == wall_time:
            candidates.add(instant)

    label = f"{wall_time.isoformat(sep=' ')} in {zone.key}"
    if not candidates:
        raise ValueError(f"{label} does not exist. Choose another boundary.")
    if len(candidates) > 1:
        raise ValueError(f"{label} is ambiguous. Choose another boundary.")
    return candidates.pop()


def _working_window(day: date, hours: WorkingHours) -> MeetingWindow:
    if hours.start.tzinfo is not None or hours.end.tzinfo is not None:
        raise ValueError("Working hours must be local clock times without offsets.")
    if hours.start == hours.end:
        raise ValueError(f"{hours.zone.key}: start and end must be different.")

    end_day = day + timedelta(days=1) if hours.end < hours.start else day
    start = _to_utc(day, hours.start, hours.zone)
    end = _to_utc(end_day, hours.end, hours.zone)
    if end <= start:
        raise ValueError(f"{hours.zone.key}: the end must occur after the start.")
    return MeetingWindow(start, end)


def find_overlap(day: date, schedules: Sequence[WorkingHours]) -> MeetingWindow | None:
    """Intersect working hours on the UTC timeline."""
    if not schedules:
        raise ValueError("Provide at least one working window.")

    try:
        windows = [_working_window(day, hours) for hours in schedules]
    except OverflowError as error:
        raise ValueError("Working hours fall outside the supported date range.") from error

    start = max(window.start for window in windows)
    end = min(window.end for window in windows)
    return MeetingWindow(start, end) if start < end else None
