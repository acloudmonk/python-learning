import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from sysconfig import get_path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from job_queue_api import storage
from job_queue_api.api import create_app


class JobQueueTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "test jobs.sqlite3"

    def test_installed_worker_result_survives_an_api_restart(self):
        with TestClient(create_app(self.database)) as client:
            queued = client.post("/jobs", json={"text": "  one\ttwo\nthree  "})
            self.assertEqual(queued.status_code, 202)
            self.assertEqual(queued.headers["Location"], "/jobs/1")
            self.assertEqual(queued.json(), {"id": 1, "status": "queued", "word_count": None, "error": None})
            self.assertEqual(client.get("/jobs/1").json(), queued.json())

        script = "job-worker.exe" if sys.platform == "win32" else "job-worker"
        executable = Path(get_path("scripts")) / script
        worker = subprocess.run(
            [str(executable), "--database", str(self.database)],
            check=True, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(worker.stdout.splitlines(), ["Job 1\tsucceeded", "Processed 1 jobs."])

        with TestClient(create_app(self.database)) as restarted:
            finished = restarted.get("/jobs/1")
            self.assertEqual(finished.status_code, 200)
            self.assertEqual(finished.json(), {"id": 1, "status": "succeeded", "word_count": 3, "error": None})
        self.assertIsNone(storage.process_next(self.database))

    def test_validates_jobs_and_lookup_ids(self):
        with TestClient(create_app(self.database)) as client:
            for payload in ({}, {"text": "   "}, {"text": "a" * 20_001}, {"text": 123}):
                with self.subTest(payload_type=type(payload.get("text"))):
                    self.assertEqual(client.post("/jobs", json=payload).status_code, 422)
            self.assertEqual(client.get("/jobs/1").status_code, 404)
            for job_id in ("0", "bad", "9223372036854775808"):
                self.assertEqual(client.get(f"/jobs/{job_id}").status_code, 422)

    def test_worker_failure_is_persisted_without_exposing_error_details(self):
        def fail(_text):
            raise ValueError("internal test detail")

        with TestClient(create_app(self.database)) as client:
            submitted = client.post("/jobs", json={"text": "test failure"})
            self.assertEqual(submitted.status_code, 202)
            storage.process_next(self.database, fail)
            self.assertEqual(client.get("/jobs/1").json(), {
                "id": 1, "status": "failed", "word_count": None, "error": "Job processing failed.",
            })
        self.assertIsNone(storage.process_next(self.database))

    def test_interrupted_job_remains_queued(self):
        def interrupt(_text):
            raise KeyboardInterrupt

        storage.initialize(self.database)
        queued = storage.enqueue(self.database, "try again")
        with self.assertRaises(KeyboardInterrupt):
            storage.process_next(self.database, interrupt)
        self.assertEqual(storage.find_job(self.database, queued.id), queued)
        result = storage.process_next(self.database)
        self.assertEqual(result, storage.Job(queued.id, "succeeded", word_count=2))

    def test_workers_take_distinct_jobs_and_respect_queue_order(self):
        storage.initialize(self.database)
        for text in ("first", "second job", "third queued job"):
            storage.enqueue(self.database, text)
        self.assertEqual(storage.process_next(self.database), storage.Job(1, "succeeded", word_count=1))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(storage.process_next, (self.database, self.database)))
        self.assertCountEqual(results, [
            storage.Job(2, "succeeded", word_count=2), storage.Job(3, "succeeded", word_count=3),
        ])
        self.assertIsNone(storage.process_next(self.database))
