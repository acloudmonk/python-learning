"""Process queued jobs and exit when there are no supported jobs left."""

import argparse
import sqlite3
import sys
from pathlib import Path

from . import storage
from .contact_sheets import configured_batch_root, renderer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, help="SQLite file shared with the API")
    parser.add_argument("--batch-root", type=Path, help="folder containing local image batches")
    args = parser.parse_args(argv)
    database = args.database if args.database is not None else storage.configured_database()
    processed = 0
    try:
        batch_root = args.batch_root if args.batch_root is not None else configured_batch_root()
        render = renderer(batch_root) if batch_root is not None else None
        storage.initialize(database)
        while (job := storage.process_next(database, render=render)) is not None:
            print(f"Job {job.id}\t{job.status}")
            processed += 1
    except sqlite3.Error as error:
        print(f"Could not process the queue: {error}", file=sys.stderr)
        return 1
    except ImportError:
        print("Install the image contact-sheet project to enable image jobs.", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"Could not configure the batch root: {error}", file=sys.stderr)
        return 1
    print(f"Processed {processed} jobs.")
    return 0
