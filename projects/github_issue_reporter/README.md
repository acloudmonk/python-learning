# GitHub Issue Reporter

Generate a UTF-8 Markdown report of issues from a public GitHub repository. This project uses Python 3.12 or later and the standard library at runtime.

## Run the reporter

From this project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\github-issue-report.exe python/cpython --state open --limit 20 --output "$env:TEMP/cpython-issues.md"
```

The command defaults to open issues and includes up to 100 by most recent update. Use `--state closed` or `--state all` to include other states. Use a new output path for each run.

The client follows GitHub's `next` pagination links and skips pull requests. It uses unauthenticated requests for public repositories. On a rate-limit response, it reports GitHub's retry delay or reset time when available. [Repository issues](https://docs.github.com/en/rest/issues/issues#list-repository-issues) · [Pagination](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api) · [Rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)

## Test offline

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests substitute HTTP responses so you can practice handling multiple pages, rate limits, and malformed data without accessing GitHub.
