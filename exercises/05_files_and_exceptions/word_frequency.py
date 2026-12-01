"""Count words in a UTF-8 text file and export a CSV or JSON report."""

import argparse
import csv
import json
import sys
from collections import Counter
from itertools import groupby
from pathlib import Path
from unicodedata import normalize


def word_frequencies(text: str) -> list[tuple[str, int]]:
    """Count letter runs without regard to case, breaking ties alphabetically."""
    words = (
        "".join(letters).casefold()
        for is_word, letters in groupby(normalize("NFC", text), str.isalpha)
        if is_word
    )
    return sorted(Counter(words).items(), key=lambda item: (-item[1], item[0]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="UTF-8 text file to read")
    parser.add_argument("report", type=Path, help="New .csv or .json file to write")
    parser.add_argument(
        "--top", type=int, metavar="N", help="Report at most N words (default: all)"
    )
    args = parser.parse_args(argv)
    if args.top is not None and args.top < 1:
        parser.error("--top must be a positive integer")
    extension = args.report.suffix.lower()
    if extension not in {".csv", ".json"}:
        parser.error("the report filename must end in .csv or .json")

    try:
        counts = word_frequencies(args.source.read_text(encoding="utf-8"))[:args.top]
        with args.report.open("x", encoding="utf-8", newline="") as report:
            if extension == ".csv":
                writer = csv.writer(report)
                writer.writerow(("word", "count"))
                writer.writerows(counts)
            else:
                rows = [{"word": word, "count": count} for word, count in counts]
                json.dump(rows, report, ensure_ascii=False, indent=2)
                report.write("\n")
    except (OSError, UnicodeError) as error:
        print(f"Could not create the report: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
