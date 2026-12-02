"""Store queued jobs and process each job in its own transaction."""

import os
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass(frozen=True)
class Job:
    id: int
    status: Literal["queued", "succeeded", "failed"]
    word_count: int | None = None
    error: str | None = None


def configured_database() -> Path:
    return Path(os.environ.get("JOB_QUEUE_DB", "jobs.sqlite3")).resolve()


def initialize(database: Path) -> None:
    with closing(sqlite3.connect(database, autocommit=False)) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY,
                text TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                word_count INTEGER,
                error TEXT,
                CHECK (
                    (status = 'queued' AND word_count IS NULL AND error IS NULL)
                    OR (status = 'succeeded' AND word_count IS NOT NULL AND word_count >= 0 AND error IS NULL)
                    OR (status = 'failed' AND word_count IS NULL AND error IS NOT NULL)
                )
            )
            """
        )


def enqueue(database: Path, text: str) -> Job:
    with closing(sqlite3.connect(database, autocommit=False)) as connection, connection:
        job_id = connection.execute("INSERT INTO jobs (text) VALUES (?)", (text,)).lastrowid
        assert job_id is not None
        return Job(job_id, "queued")


def find_job(database: Path, job_id: int) -> Job | None:
    with closing(sqlite3.connect(database)) as connection:
        result = connection.execute(
            "SELECT id, status, word_count, error FROM jobs WHERE id = ?", (job_id,)
        ).fetchone()
        return Job(*result) if result is not None else None


def count_words(text: str) -> int:
    return len(text.split())


def process_next(database: Path, processor: Callable[[str], int] = count_words) -> Job | None:
    with closing(sqlite3.connect(database, autocommit=True)) as connection:
        # Serialize selection and completion. Closing an interrupted transaction rolls it back.
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT id, text FROM jobs WHERE status = 'queued' ORDER BY id LIMIT 1"
        ).fetchone()
        if row is None:
            connection.execute("COMMIT")
            return None

        job_id, text = row
        try:
            word_count = processor(text)
        except Exception:
            job = Job(job_id, "failed", error="Job processing failed.")
        else:
            job = Job(job_id, "succeeded", word_count=word_count)
        connection.execute(
            "UPDATE jobs SET status = ?, word_count = ?, error = ? WHERE id = ?",
            (job.status, job.word_count, job.error, job.id),
        )
        connection.execute("COMMIT")
        return job
