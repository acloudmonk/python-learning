# Job Queue API

Submit a text job over HTTP, run a separate worker, and read the result from SQLite. This first milestone supports one job type that counts whitespace-separated words.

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

The worker processes jobs in ID order and commits `succeeded` or `failed` in the same transaction as selection. The short word-count task runs inside that transaction. An interruption leaves the job queued for retry. A processing exception records a generic failure message. [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) · [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) · [Python SQLite](https://docs.python.org/3/library/sqlite3.html)

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use temporary databases, exercise the API, and run the installed worker without a live server. [Starlette test client](https://starlette.dev/testclient/)
