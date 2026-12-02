"""Compare two request logs and check for an overall error-rate regression."""

import argparse
import re
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from .analyzer import analyze_file


REGRESSION = 3


def parse_threshold(text: str) -> Decimal:
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+", text):
        value = Decimal(text)
        if value <= 100:
            return value
    raise argparse.ArgumentTypeError("enter a number from 0 to 100 in percentage points")


def format_rate(requests: int, errors: int) -> str:
    return f"{errors / requests:.2%}" if requests else "n/a"


def comparison_row(
    label: str,
    baseline: tuple[int, int],
    candidate: tuple[int, int],
    *,
    missing: str = "n/a",
) -> tuple[str, Fraction | None]:
    old_requests, old_errors = baseline
    new_requests, new_errors = candidate
    delta = None
    change = missing
    if old_requests and new_requests:
        delta = (Fraction(new_errors, new_requests) - Fraction(old_errors, old_requests)) * 100
        change = f"{float(delta):+.2f}" if delta else "0.00"
    row = "\t".join((
        label, str(old_requests), format_rate(*baseline),
        str(new_requests), format_rate(*candidate), change,
    ))
    return row, delta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument(
        "--max-increase-pp", type=parse_threshold, default=Decimal(0), metavar="PP",
        help="Allowed increase in the overall error rate, in percentage points (default: 0)",
    )
    args = parser.parse_args(argv)

    try:
        baseline = analyze_file(args.baseline)
        candidate = analyze_file(args.candidate)
    except OSError as error:
        print(f"Could not read the logs: {error}", file=sys.stderr)
        return 1

    print("Scope\tBaseline requests\tBaseline error rate\tCandidate requests\tCandidate error rate\tChange (pp)")
    overall, delta = comparison_row(
        "Overall", (baseline.requests, baseline.errors), (candidate.requests, candidate.errors)
    )
    print(overall)
    for endpoint in sorted(baseline.endpoints.keys() | candidate.endpoints.keys()):
        old_requests = baseline.endpoints[endpoint]
        new_requests = candidate.endpoints[endpoint]
        missing = "new" if not old_requests else "removed"
        row, _ = comparison_row(
            endpoint, (old_requests, baseline.endpoint_errors[endpoint]),
            (new_requests, candidate.endpoint_errors[endpoint]), missing=missing,
        )
        print(row)

    print(f"Malformed lines\tBaseline {baseline.malformed}\tCandidate {candidate.malformed}")
    print(f"Maximum overall increase (pp)\t{args.max_increase_pp:f}")
    if delta is None:
        print("Overall result\tINSUFFICIENT DATA")
        return 1
    if delta > Fraction(args.max_increase_pp):
        print("Overall result\tREGRESSION")
        return REGRESSION
    print("Overall result\tPASS")
    return 0
