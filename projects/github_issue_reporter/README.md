# GitHub Issue Reporter

Generate a UTF-8 Markdown report of issues from one or more public GitHub repositories. This project uses Python 3.12 or later and the standard library at runtime.

## Run the reporter

From this project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\github-issue-report.exe python/cpython --state open --limit 20 --output "$env:TEMP/cpython-issues.md"
```

The command defaults to open issues and includes up to 100 by most recent update. Use `--state closed` or `--state all` to include other states. Use a new output path for each run.

The client follows GitHub's `next` pagination links and skips pull requests. It uses unauthenticated requests for public repositories. On a rate-limit response, it reports GitHub's retry delay or reset time when available. [Repository issues](https://docs.github.com/en/rest/issues/issues#list-repository-issues) · [Pagination](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api) · [Rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)

## Compare repositories in one report

```powershell
.\.venv\Scripts\github-issue-report.exe python/cpython pypa/build --state open --limit 10 --output "$env:TEMP/github-issues.md"
```

Each repository may appear once. The limit applies to each repository. Up to three workers fetch concurrently, and the report uses the order you supplied on the command line. [Python `ThreadPoolExecutor`](https://docs.python.org/3/library/concurrent.futures.html#concurrent.futures.ThreadPoolExecutor)

| Exit code | Result |
| --- | --- |
| `0` | All repositories were fetched and the report was saved. An empty issue list counts as a successful fetch. |
| `1` | Every repository failed or the report could not be saved. Repository or file errors appear on standard error. |
| `2` | A command-line argument was invalid. |
| `3` | Some repositories failed. The saved report includes the successful sections and an error in each failed section. |

## Test offline

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests substitute HTTP responses to cover pagination, rate limits, and malformed data. They also force one repository to finish before another and check that the output still follows input order.
