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


@dataclass(frozen=True)
class ContactSheetJob:
    id: int
    status: Literal["queued", "succeeded", "failed"]
    image_count: int | None = None
    skipped_count: int | None = None
    error: str | None = None


@dataclass(frozen=True)
class ContactSheetResult:
    png: bytes
    image_count: int
    skipped_count: int


def configured_database() -> Path:
    return Path(os.environ.get("JOB_QUEUE_DB", "jobs.sqlite3")).resolve()


def initialize(database: Path) -> None:
    with closing(sqlite3.connect(database, autocommit=True)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 1:
            connection.execute("COMMIT")
            return
        if version != 0:
            raise sqlite3.DatabaseError(f"Unsupported job database version: {version}")

        legacy_exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'jobs'"
        ).fetchone()
        connection.execute(
            """
            CREATE TABLE jobs_v1 (
                id INTEGER PRIMARY KEY,
                kind TEXT NOT NULL DEFAULT 'word_count',
                text TEXT,
                batch TEXT,
                columns INTEGER,
                status TEXT NOT NULL DEFAULT 'queued',
                word_count INTEGER,
                png BLOB,
                image_count INTEGER,
                skipped_count INTEGER,
                error TEXT,
                CHECK (
                    (kind = 'word_count' AND text IS NOT NULL AND batch IS NULL AND columns IS NULL)
                    OR (kind = 'contact_sheet' AND text IS NULL AND batch IS NOT NULL
                        AND columns IS NOT NULL AND columns BETWEEN 1 AND 12)
                ),
                CHECK (
                    (status IN ('queued', 'failed') AND word_count IS NULL AND png IS NULL
                        AND image_count IS NULL AND skipped_count IS NULL
                        AND ((status = 'queued' AND error IS NULL)
                             OR (status = 'failed' AND error IS NOT NULL)))
                    OR (status = 'succeeded' AND error IS NULL AND (
                        (kind = 'word_count' AND word_count IS NOT NULL AND word_count >= 0
                            AND png IS NULL AND image_count IS NULL AND skipped_count IS NULL)
                        OR (kind = 'contact_sheet' AND word_count IS NULL AND png IS NOT NULL
                            AND image_count IS NOT NULL AND image_count > 0
                            AND skipped_count IS NOT NULL AND skipped_count >= 0)
                    ))
                )
            )
            """
        )
        if legacy_exists:
            connection.execute(
                "INSERT INTO jobs_v1 (id, text, status, word_count, error) "
                "SELECT id, text, status, word_count, error FROM jobs"
            )
            connection.execute("DROP TABLE jobs")
        connection.execute("ALTER TABLE jobs_v1 RENAME TO jobs")
        connection.execute("PRAGMA user_version = 1")
        connection.execute("COMMIT")


def enqueue(database: Path, text: str) -> Job:
    with closing(sqlite3.connect(database, autocommit=False)) as connection, connection:
        job_id = connection.execute("INSERT INTO jobs (text) VALUES (?)", (text,)).lastrowid
        assert job_id is not None
        return Job(job_id, "queued")


def find_job(database: Path, job_id: int) -> Job | None:
    with closing(sqlite3.connect(database)) as connection:
        result = connection.execute(
            "SELECT id, status, word_count, error FROM jobs WHERE id = ? AND kind = 'word_count'",
            (job_id,),
        ).fetchone()
        return Job(*result) if result is not None else None


def enqueue_contact_sheet(database: Path, batch: str, columns: int) -> ContactSheetJob:
    with closing(sqlite3.connect(database, autocommit=False)) as connection, connection:
        job_id = connection.execute(
            "INSERT INTO jobs (kind, batch, columns) VALUES ('contact_sheet', ?, ?)",
            (batch, columns),
        ).lastrowid
        assert job_id is not None
        return ContactSheetJob(job_id, "queued")


def find_contact_sheet(database: Path, job_id: int) -> ContactSheetJob | None:
    with closing(sqlite3.connect(database)) as connection:
        result = connection.execute(
            "SELECT id, status, image_count, skipped_count, error FROM jobs "
            "WHERE id = ? AND kind = 'contact_sheet'",
            (job_id,),
        ).fetchone()
        return ContactSheetJob(*result) if result is not None else None


def get_contact_sheet_png(database: Path, job_id: int) -> bytes | None:
    with closing(sqlite3.connect(database)) as connection:
        result = connection.execute(
            "SELECT png FROM jobs WHERE id = ? AND kind = 'contact_sheet' AND status = 'succeeded'",
            (job_id,),
        ).fetchone()
        return result[0] if result is not None else None


def count_words(text: str) -> int:
    return len(text.split())


def process_next(
    database: Path,
    processor: Callable[[str], int] = count_words,
    *,
    render: Callable[[str, int], ContactSheetResult] | None = None,
) -> Job | ContactSheetJob | None:
    with closing(sqlite3.connect(database, autocommit=True)) as connection:
        # Serialize selection and completion. Closing an interrupted transaction rolls it back.
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT id, kind, text, batch, columns FROM jobs "
            "WHERE status = 'queued' AND (kind = 'word_count' OR ?) ORDER BY id LIMIT 1",
            (render is not None,),
        ).fetchone()
        if row is None:
            connection.execute("COMMIT")
            return None

        job_id, kind, text, batch, columns = row
        if kind == "contact_sheet":
            assert render is not None
            try:
                sheet = render(batch, columns)
            except Exception:
                job = ContactSheetJob(job_id, "failed", error="Contact sheet processing failed.")
                connection.execute(
                    "UPDATE jobs SET status = ?, error = ? WHERE id = ?",
                    (job.status, job.error, job.id),
                )
            else:
                job = ContactSheetJob(job_id, "succeeded", sheet.image_count, sheet.skipped_count)
                connection.execute(
                    "UPDATE jobs SET status = ?, png = ?, image_count = ?, skipped_count = ? "
                    "WHERE id = ?",
                    (job.status, sheet.png, sheet.image_count, sheet.skipped_count, job.id),
                )
            connection.execute("COMMIT")
            return job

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
