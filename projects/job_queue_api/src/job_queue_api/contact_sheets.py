"""Render contact sheets from folders staged by the local operator."""

import os
import re
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

from .storage import ContactSheetResult

BATCH_NAME = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"


def configured_batch_root() -> Path | None:
    configured = os.environ.get("JOB_QUEUE_BATCH_ROOT")
    return Path(configured).resolve() if configured else None


def renderer(batch_root: Path) -> Callable[[str, int], ContactSheetResult]:
    from image_contact_sheet.sheet import build_contact_sheet

    root = batch_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Batch root must be a directory.")

    def render(batch: str, columns: int) -> ContactSheetResult:
        if not re.fullmatch(BATCH_NAME, batch):
            raise ValueError("Invalid batch name.")
        folder = root / batch
        if folder.is_symlink() or folder.is_junction() or not folder.is_dir():
            raise ValueError("Batch must be a directory directly inside the batch root.")
        if any(path.is_symlink() or path.is_junction() for path in folder.iterdir()):
            raise ValueError("Batch entries must not be symbolic links or junctions.")

        result = build_contact_sheet(folder, columns)
        if result.image is None:
            raise ValueError("Batch contains no readable images.")

        with result.image, BytesIO() as buffer:
            result.image.save(buffer, format="PNG")
            return ContactSheetResult(buffer.getvalue(), result.count, len(result.skipped))

    return render
