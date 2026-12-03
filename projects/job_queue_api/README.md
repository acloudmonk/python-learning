# Job Queue API

Submit work over HTTP, run a separate worker, and read the result from SQLite. Start with a word-count job, then generate a PNG from a local batch of images.

## Run locally

From this project directory in PowerShell, set up a virtual environment and start the API on loopback:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install '.[test]'
$env:JOB_QUEUE_DB = Join-Path (Get-Location) 'jobs.sqlite3'
.\.venv\Scripts\python.exe -m uvicorn job_queue_api.api:create_app --factory --host 127.0.0.1 --port 8011
```

In a second PowerShell session in the same directory:

```powershell
$body = @{ text = 'one two three' } | ConvertTo-Json
$job = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8011/jobs' -ContentType 'application/json' -Body $body
.\.venv\Scripts\job-worker.exe --database jobs.sqlite3
Invoke-RestMethod "http://127.0.0.1:8011/jobs/$($job.id)"
```

The worker drains pending jobs and exits when the queue is empty. Use the same database path for both processes. Jobs and results survive an API restart. Browse the interactive API schema at [localhost:8011/docs](http://127.0.0.1:8011/docs).

## Job lifecycle

`POST /jobs` validates nonblank text up to 20,000 characters and returns `202 Accepted` with a `Location` header. `GET /jobs/{id}` returns the current state and result, or `404` for an unknown job.

The worker processes supported jobs in ID order and commits `succeeded` or `failed` in the same transaction as selection. An interruption leaves the job queued for retry. A processing exception records a generic failure message. [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) · [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) · [Python SQLite](https://docs.python.org/3/library/sqlite3.html)

## Queued contact-sheet capstone

From this project directory, use the virtual environment from [Run locally](#run-locally) to install both local projects. If the word-count demo is still running, stop its server with Ctrl+C before starting the capstone server. Stage a batch of synthetic images and start the API in the same shell:

```powershell
.\.venv\Scripts\python.exe -m pip install ../image_contact_sheet '.[test]'
$env:JOB_QUEUE_DB = Join-Path (Get-Location) 'jobs.sqlite3'
$env:JOB_QUEUE_BATCH_ROOT = Join-Path $env:TEMP 'python-learning-image-batches'
$batch = Join-Path $env:JOB_QUEUE_BATCH_ROOT 'sample'
New-Item -ItemType Directory -Path $batch -Force | Out-Null
@'
import sys
from pathlib import Path
from PIL import Image

batch = Path(sys.argv[1])
Image.new("RGB", (240, 100), "navy").save(batch / "wide.png")
Image.new("RGB", (100, 240), "teal").save(batch / "tall.png")
(batch / "broken.jpg").write_bytes(b"synthetic unreadable image")
'@ | .\.venv\Scripts\python.exe - $batch
.\.venv\Scripts\python.exe -m uvicorn job_queue_api.api:create_app --factory --host 127.0.0.1 --port 8011
```

In the second shell, submit a job, run the worker, and download the sheet:

```powershell
$queue = 'http://127.0.0.1:8011/contact-sheet-jobs'
$body = @{ batch = 'sample'; columns = 2 } | ConvertTo-Json
$job = Invoke-RestMethod -Method Post -Uri $queue -ContentType 'application/json' -Body $body
.\.venv\Scripts\job-worker.exe --database jobs.sqlite3 --batch-root (Join-Path $env:TEMP 'python-learning-image-batches')
Invoke-RestMethod "$queue/$($job.id)"
Invoke-WebRequest "$queue/$($job.id)/png" -OutFile (Join-Path $env:TEMP "contact-sheet-$($job.id).png")
```

The completed job reports two images and one skipped file. To exercise the failure path, submit a batch name that has no directory and run the worker again. The status becomes `failed`, and the PNG endpoint returns HTTP 409. It also returns 409 while processing is pending and 404 for an unknown job.

The API accepts a batch name and optional column count from 1 to 12. The name selects a direct child of the operator's batch root. Run on loopback with trusted, stable local batches. Keep the API and worker on the same SQLite database and use the same batch root in both processes. A worker started without a batch root only processes word counts.

SQLite stores the PNG bytes and the final job status in the same transaction. The initial database upgrade preserves existing word-count jobs and results. This local design holds SQLite's write lock while rendering and keeps generated PNGs in the database. It suits a small batch demo with short jobs. Trace what happens when a second worker tries to take a job during a render. [SQLite transactions](https://www.sqlite.org/lang_transaction.html) · [FastAPI response types](https://fastapi.tiangolo.com/advanced/custom-response/) · [Pillow tutorial](https://pillow.readthedocs.io/en/stable/handbook/tutorial.html) · [CS50P testing video](https://www.youtube.com/watch?v=tIrcxwLqzjQ)

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Install both projects as shown in the capstone before running the full suite. The tests use temporary databases, exercise the API, and run the installed worker without a live server. [Starlette test client](https://starlette.dev/testclient/)
