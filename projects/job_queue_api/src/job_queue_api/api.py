"""Expose job submission and status as a local FastAPI service."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Response
from fastapi import Path as RoutePath
from pydantic import BaseModel, StringConstraints

from . import storage


class JobInput(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]


def create_app(database: Path | None = None) -> FastAPI:
    database = database if database is not None else storage.configured_database()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        storage.initialize(database)
        yield

    app = FastAPI(title="Python Learning Job Queue", lifespan=lifespan)

    @app.post("/jobs", status_code=202)
    def submit_job(payload: JobInput, response: Response) -> storage.Job:
        job = storage.enqueue(database, payload.text)
        response.headers["Location"] = f"/jobs/{job.id}"
        return job

    @app.get("/jobs/{job_id}")
    def read_job(job_id: Annotated[int, RoutePath(ge=1, le=2**63 - 1)]) -> storage.Job:
        job = storage.find_job(database, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found.")
        return job

    return app
