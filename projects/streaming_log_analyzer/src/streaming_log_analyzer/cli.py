"""Report request counts and the busiest endpoints in a synthetic TSV log."""

import argparse
import sys
from pathlib import Path

from .analyzer import analyze_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="UTF-8 log file")
    parser.add_argument("--top", type=int, default=5, metavar="N", help="Maximum endpoints (default: 5)")
    args = parser.parse_args(argv)
    if args.top < 1:
        parser.error("--top must be positive")

    try:
        summary = analyze_file(args.log)
    except OSError as error:
        print(f"Could not read the log: {error}", file=sys.stderr)
        return 1

    print(f"Requests\t{summary.requests}")
    print(f"Malformed lines\t{summary.malformed}")
    print(f"Client errors (4xx)\t{summary.client_errors}")
    print(f"Server errors (5xx)\t{summary.server_errors}")
    print(f"Error rate\t{summary.error_rate:.2%}")
    print("Busiest endpoints")
    for endpoint, count in summary.busiest(args.top):
        print(f"{endpoint}\t{count}")
    return 0
