import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

CHUNK_BYTES = 1024 * 1024
MANIFEST_VERSION = 1
ALGORITHM = "sha256"


@dataclass(frozen=True)
class Changes:
    added: tuple[str, ...]
    removed: tuple[str, ...]
    changed: tuple[str, ...]


def _hash_file(path: Path, initial: os.stat_result) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        opened = os.fstat(source.fileno())
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(initial, opened):
            raise ValueError(f"File changed while being opened: {path}")
        while chunk := source.read(CHUNK_BYTES):
            digest.update(chunk)
        finished = os.fstat(source.fileno())

    current = path.lstat()
    if (
        not os.path.samestat(opened, current)
        or (initial.st_size, initial.st_mtime_ns) != (finished.st_size, finished.st_mtime_ns)
        or (finished.st_size, finished.st_mtime_ns) != (current.st_size, current.st_mtime_ns)
    ):
        raise ValueError(f"File changed while being read: {path}")
    return digest.hexdigest()


def _raise_walk_error(error: OSError) -> None:
    raise error


def capture(root: Path) -> dict[str, str]:
    """Recursively hash regular files using paths relative to the root."""
    files = {}
    for folder, directories, names in root.walk(on_error=_raise_walk_error):
        directories[:] = [
            name for name in directories
            if not (folder / name).is_junction() and not (folder / name).is_symlink()
        ]
        for name in names:
            path = folder / name
            metadata = path.lstat()
            if stat.S_ISREG(metadata.st_mode):
                files[path.relative_to(root).as_posix()] = _hash_file(path, metadata)
    return files


def write_manifest(destination: Path, files: dict[str, str]) -> None:
    payload = {"version": MANIFEST_VERSION, "algorithm": ALGORITHM, "files": files}
    content = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    # Exclusive creation protects existing manifests and unrelated files.
    stream = destination.open("x", encoding="utf-8", newline="\n")
    try:
        with stream:
            stream.write(content)
    except OSError:
        destination.unlink()
        raise


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate manifest key: {key!r}")
        result[key] = value
    return result


def read_manifest(source: Path) -> dict[str, str]:
    with source.open(encoding="utf-8") as stream:
        try:
            payload = json.load(stream, object_pairs_hook=_unique_keys)
        except RecursionError as error:
            raise ValueError(f"Manifest is nested too deeply: {source}") from error

    if not isinstance(payload, dict) or set(payload) != {"version", "algorithm", "files"}:
        raise ValueError(f"Invalid snapshot manifest: {source}")
    if type(payload["version"]) is not int or payload["version"] != MANIFEST_VERSION:
        raise ValueError(f"Unsupported manifest version: {source}")
    if payload["algorithm"] != ALGORITHM or not isinstance(payload["files"], dict):
        raise ValueError(f"Expected a SHA-256 file map: {source}")

    files = payload["files"]
    for name, digest in files.items():
        if (
            "\0" in name
            or any(part in {"", ".", ".."} for part in name.split("/"))
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
        ):
            raise ValueError(f"Invalid manifest entry {name!r} in {source}")
    return files


def compare(before: dict[str, str], after: dict[str, str]) -> Changes:
    shared = before.keys() & after.keys()
    return Changes(
        added=tuple(sorted(after.keys() - before.keys())),
        removed=tuple(sorted(before.keys() - after.keys())),
        changed=tuple(sorted(name for name in shared if before[name] != after[name])),
    )
