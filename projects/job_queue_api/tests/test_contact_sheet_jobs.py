import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from io import BytesIO
from pathlib import Path
from sysconfig import get_path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from PIL import Image

from job_queue_api import storage
from job_queue_api.api import create_app


class ContactSheetJobTests(unittest.TestCase):
    def setUp(self):
        self.workspace = Path(self.enterContext(TemporaryDirectory()))
        self.database = self.workspace / "jobs.sqlite3"
        self.batches = self.workspace / "operator batches"
        self.batches.mkdir()

    def test_installed_worker_processes_both_job_types_and_serves_png_after_restart(self):
        batch = self.batches / "sample"
        batch.mkdir()
        with Image.new("RGB", (60, 40), "blue") as photo:
            photo.save(batch / "good.png")
        (batch / "unreadable.jpg").write_bytes(b"invalid JPEG")

        with TestClient(create_app(self.database, batch_root=self.batches)) as client:
            text = client.post("/jobs", json={"text": "a test"})
            submitted = client.post("/contact-sheet-jobs", json={"batch": "sample", "columns": 2})
            self.assertEqual(submitted.status_code, 202)
            location = submitted.headers["Location"]
            artifact = f"{location}/png"
            self.assertEqual(client.get(location).json()["status"], "queued")
            self.assertEqual(client.get(artifact).status_code, 409)
            self.assertEqual(client.get(f"/jobs/{submitted.json()['id']}").status_code, 404)
            self.assertEqual(client.get(f"/contact-sheet-jobs/{text.json()['id']}").status_code, 404)

        script = "job-worker.exe" if sys.platform == "win32" else "job-worker"
        worker = subprocess.run(
            [str(Path(get_path("scripts")) / script), "--database", str(self.database),
             "--batch-root", str(self.batches)],
            check=True, capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(worker.stdout.splitlines()[:2], ["Job 1\tsucceeded", "Job 2\tsucceeded"])

        with TestClient(create_app(self.database, batch_root=self.batches)) as client:
            self.assertEqual(client.get("/jobs/1").json()["word_count"], 2)
            self.assertEqual(client.get(location).json(), {
                "id": 2, "status": "succeeded", "image_count": 1,
                "skipped_count": 1, "error": None,
            })
            downloaded = client.get(artifact)
            self.assertEqual(downloaded.status_code, 200)
            self.assertEqual(downloaded.headers["Content-Type"], "image/png")
            with Image.open(BytesIO(downloaded.content)) as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.getpixel((112, 82)), (0, 0, 255))

    def test_failed_batch_does_not_publish_png_or_expose_file_paths(self):
        from job_queue_api.contact_sheets import renderer

        with TestClient(create_app(self.database, batch_root=self.batches)) as client:
            submitted = client.post("/contact-sheet-jobs", json={"batch": "missing"})
            location = submitted.headers["Location"]
            storage.process_next(self.database, render=renderer(self.batches))
            self.assertEqual(client.get(location).json(), {
                "id": 1, "status": "failed", "image_count": None,
                "skipped_count": None, "error": "Contact sheet processing failed.",
            })
            self.assertEqual(client.get(f"{location}/png").status_code, 409)
            self.assertIsNone(storage.get_contact_sheet_png(self.database, 1))

    def test_validates_batch_names_and_columns(self):
        with TestClient(create_app(self.database, batch_root=self.batches)) as client:
            for payload in [
                {"batch": "../outside"}, {"batch": "nested/folder"},
                {"batch": r"C:\outside"}, {"batch": "sample\n"},
                {"batch": "sample", "columns": 13}, {"batch": "sample", "columns": True},
                {"batch": "sample", "output": "output.png"},
            ]:
                with self.subTest(payload=payload):
                    response = client.post("/contact-sheet-jobs", json=payload)
                    self.assertEqual(response.status_code, 422)
            self.assertEqual(client.get("/contact-sheet-jobs/1/png").status_code, 404)

    def test_word_only_worker_leaves_image_jobs_for_an_image_worker(self):
        storage.initialize(self.database)
        pending = storage.enqueue_contact_sheet(self.database, "sample", 4)
        word = storage.enqueue(self.database, "text")
        self.assertEqual(storage.process_next(self.database), storage.Job(word.id, "succeeded", 1))
        self.assertIsNone(storage.process_next(self.database))
        self.assertEqual(storage.find_contact_sheet(self.database, pending.id), pending)

    def test_interrupted_render_keeps_the_job_queued(self):
        def interrupt(_batch, _columns):
            raise KeyboardInterrupt

        storage.initialize(self.database)
        pending = storage.enqueue_contact_sheet(self.database, "sample", 4)
        with self.assertRaises(KeyboardInterrupt):
            storage.process_next(self.database, render=interrupt)
        self.assertEqual(storage.find_contact_sheet(self.database, pending.id), pending)
        self.assertIsNone(storage.get_contact_sheet_png(self.database, pending.id))

    def test_migrates_legacy_jobs_and_preserves_results(self):
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "CREATE TABLE jobs (id INTEGER PRIMARY KEY, text TEXT NOT NULL, "
                "status TEXT NOT NULL DEFAULT 'queued', word_count INTEGER, error TEXT)"
            )
            connection.executemany("INSERT INTO jobs VALUES (?, ?, ?, ?, ?)", [
                (2, "word", "succeeded", 1, None),
                (7, "retry this", "queued", None, None),
                (8, "failure", "failed", None, "Job processing failed."),
            ])

        storage.initialize(self.database)
        storage.initialize(self.database)
        self.assertEqual(storage.find_job(self.database, 2), storage.Job(2, "succeeded", 1))
        self.assertEqual(storage.find_job(self.database, 8), storage.Job(
            8, "failed", error="Job processing failed.",
        ))
        self.assertEqual(storage.process_next(self.database), storage.Job(7, "succeeded", 2))
        self.assertEqual(storage.enqueue_contact_sheet(self.database, "sample", 4).id, 9)
