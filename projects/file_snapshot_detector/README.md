# File snapshot and change detector

Capture a directory as a JSON manifest, then compare it with another capture to find added, removed, and changed files. Each entry records a relative path and a SHA-256 digest of the file's bytes.

## Install and run

From the repository root in PowerShell:

```powershell
cd projects/file_snapshot_detector
python -m venv .venv
.\.venv\Scripts\python -m pip install .

$demo = Join-Path ([IO.Path]::GetTempPath()) ("snapshot-demo-" + [guid]::NewGuid())
$files = Join-Path $demo "files"
New-Item -ItemType Directory -Path $files -Force | Out-Null
Set-Content -LiteralPath (Join-Path $files "notes.txt") -Value "first draft"
.\.venv\Scripts\file-snapshot capture $files (Join-Path $demo "before.json")

Set-Content -LiteralPath (Join-Path $files "notes.txt") -Value "revised draft"
Set-Content -LiteralPath (Join-Path $files "tasks.txt") -Value "review changes"
.\.venv\Scripts\file-snapshot capture $files (Join-Path $demo "after.json")
.\.venv\Scripts\file-snapshot compare (Join-Path $demo "before.json") (Join-Path $demo "after.json")
```

```text
ADDED "tasks.txt"
CHANGED "notes.txt"
```

- `capture` scans regular files recursively, including hidden files, and skips symbolic links, Windows junctions, and special files. Use a new manifest path in an existing directory outside the tree being scanned.
- Hashing reads up to 1 MiB at a time. The manifest stores versioned JSON, sorted names with forward-slash separators, and no absolute paths or timestamps. Identical file trees at different locations produce identical manifests.
- Changes are based on bytes at the same case-sensitive relative path. A rename appears as one removal and one addition. Permissions, timestamps, and empty directories do not affect the comparison.
- Capture a directory while its files are stable. A scan stops when it detects an unreadable or changing file. Captures read files sequentially, so each file may reflect a different point in time if other processes are writing to the directory.
- Exit status 0 means capture succeeded or comparison found no difference. Status 1 means differences were found. Status 2 indicates invalid arguments, a malformed manifest, or a file error.

## Practice and references

Try changing a file without changing its size, renaming another file, and touching a third file without editing it. Predict the report, then read how the code compares the paths and digests.

- Read about incremental hashing, directory traversal, and the JSON format. [Python `hashlib`](https://docs.python.org/3/library/hashlib.html) · [Python `pathlib`](https://docs.python.org/3/library/pathlib.html#pathlib.Path.walk) · [Python `json`](https://docs.python.org/3/library/json.html)
- Review file modes and binary input. [Harvard CS50P File I/O lecture](https://www.youtube.com/watch?v=KD-Yoel6EVQ) · [Harvard CS50P Reading and Writing Files short](https://cs50.harvard.edu/python/shorts/reading_writing_files/)

Run the tests in the project directory:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```
