"""Expose job submission and status as a local FastAPI service."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Response
from fastapi import Path as RoutePath
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import storage
from .contact_sheets import BATCH_NAME, configured_batch_root

JobID = Annotated[int, RoutePath(ge=1, le=2**63 - 1)]


class JobInput(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]


class ContactSheetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    batch: Annotated[str, StringConstraints(pattern=f"^{BATCH_NAME}$")]
    columns: Annotated[int, Field(strict=True, ge=1, le=12)] = 4


def create_app(database: Path | None = None, *, batch_root: Path | None = None) -> FastAPI:
    database = database if database is not None else storage.configured_database()
    batch_root = batch_root if batch_root is not None else configured_batch_root()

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
    def read_job(job_id: JobID) -> storage.Job:
        job = storage.find_job(database, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found.")
        return job

    @app.post("/contact-sheet-jobs", status_code=202)
    def submit_contact_sheet(payload: ContactSheetInput, response: Response) -> storage.ContactSheetJob:
        if batch_root is None:
            raise HTTPException(status_code=503, detail="Contact sheet jobs are disabled.")
        job = storage.enqueue_contact_sheet(database, payload.batch, payload.columns)
        response.headers["Location"] = f"/contact-sheet-jobs/{job.id}"
        return job

    @app.get("/contact-sheet-jobs/{job_id}")
    def read_contact_sheet(job_id: JobID) -> storage.ContactSheetJob:
        job = storage.find_contact_sheet(database, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Contact sheet job not found.")
        return job

    @app.get(
        "/contact-sheet-jobs/{job_id}/png",
        response_class=Response,
        responses={200: {"content": {"image/png": {}}}},
    )
    def download_contact_sheet(job_id: JobID) -> Response:
        job = read_contact_sheet(job_id)
        if job.status != "succeeded":
            raise HTTPException(status_code=409, detail="Contact sheet is unavailable.")
        png = storage.get_contact_sheet_png(database, job_id)
        assert png is not None
        return Response(png, media_type="image/png", headers={
            "Content-Disposition": f'attachment; filename="contact-sheet-{job_id}.png"',
        })

    return app
