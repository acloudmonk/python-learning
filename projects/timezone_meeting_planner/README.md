# Time-zone meeting planner

Find the time when everyone is working. This CLI practices parsing local times, converting them to UTC, intersecting time intervals, and testing daylight-saving transitions.

## Install and run

From the repository root in PowerShell:

```powershell
cd projects/timezone_meeting_planner
python -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\meeting-plan 2026-01-15 --hours Europe/London 09:00 17:00 --hours Asia/Kolkata 09:00 18:00
```

```text
Shared working hours (3:30:00)
UTC: 2026-01-15 09:00:00+00:00 to 2026-01-15 12:30:00+00:00
Europe/London: 2026-01-15 09:00:00+00:00 to 2026-01-15 12:30:00+00:00
Asia/Kolkata: 2026-01-15 14:30:00+05:30 to 2026-01-15 18:00:00+05:30
```

- Repeat `--hours ZONE START END` for each person, including people in the same zone who work different hours.
- The supplied date is the local start date in every zone. Use IANA names such as `America/New_York` and clock times from `00:00` through `23:59`. An end earlier than the start means the shift ends the next day. Equal start and end times are invalid.
- Skipped or repeated clock times at a window boundary produce an error. Choose another boundary when a clock change makes a local time nonexistent or ambiguous. A window with valid boundaries can span the change, and its duration reflects elapsed time in UTC.
- Windows that touch at a single instant have no overlap. The CLI prints `No shared working hours.` and exits successfully when no overlap exists. Invalid input exits with status 2.

The project uses Python's `zoneinfo`. The `tzdata` dependency supplies the database when it is missing from the system, as on typical Windows installations. [Python `zoneinfo` documentation](https://docs.python.org/3/library/zoneinfo.html) · [`tzdata` on PyPI](https://pypi.org/project/tzdata/)

## Practice and references

Try the same London and Kolkata hours for `2026-07-15` and explain why the overlap changes. Then trace how the planner tries both `fold` values and round-trips them through UTC. [Python `datetime` documentation](https://docs.python.org/3/library/datetime.html) · [PEP 495](https://peps.python.org/pep-0495/) · [PyCon US talk on `zoneinfo` and clock changes](https://www.youtube.com/watch?v=rYzgroaK8_Q)

Run the tests in the project directory:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```
