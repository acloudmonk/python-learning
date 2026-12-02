"""Process queued word-count jobs and exit when the queue is empty."""

import argparse
import sqlite3
import sys
from pathlib import Path

from . import storage


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, help="SQLite file shared with the API")
    args = parser.parse_args(argv)
    database = args.database if args.database is not None else storage.configured_database()
    processed = 0
    try:
        storage.initialize(database)
        while (job := storage.process_next(database)) is not None:
            print(f"Job {job.id}\t{job.status}")
            processed += 1
    except sqlite3.Error as error:
        print(f"Could not process the queue: {error}", file=sys.stderr)
        return 1
    print(f"Processed {processed} jobs.")
    return 0
