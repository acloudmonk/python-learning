"""Read issues from GitHub with the Python standard library."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


API_HOST = "api.github.com"
API_VERSION = "2026-03-10"
NEXT_LINK = re.compile(r'<([^>]+)>\s*;\s*rel="next"')


class GitHubError(RuntimeError):
    """GitHub could not return a complete issue report."""


@dataclass(frozen=True)
class Issue:
    number: int
    title: str
    state: str


def validate_repository(repository: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", repository):
        raise ValueError("use a repository in OWNER/REPO format")
    if repository.split("/", 1)[1] in {".", ".."}:
        raise ValueError("use a repository in OWNER/REPO format")
    return repository


def _http_error(error: HTTPError) -> str:
    headers = error.headers or {}
    retry_after = headers.get("Retry-After", "")
    limited = error.code == 429 or (
        error.code == 403 and (retry_after or headers.get("X-RateLimit-Remaining") == "0")
    )
    if limited:
        if retry_after.isascii() and retry_after.isdecimal():
            return f"GitHub rate limit reached. Retry after {retry_after} seconds."
        reset = headers.get("X-RateLimit-Reset")
        if reset is not None:
            try:
                reset_time = datetime.fromtimestamp(int(reset), UTC)
            except (ValueError, OverflowError, OSError):
                pass
            else:
                return f"GitHub rate limit reached. Retry after {reset_time:%Y-%m-%d %H:%M:%S} UTC."
        return "GitHub rate limit reached. Try again later."
    if error.code == 404:
        return "GitHub could not find the public repository or its issues are unavailable."
    return f"GitHub returned HTTP {error.code}."


def _read_page(url: str) -> tuple[list, str | None]:
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "python-learning-github-issue-reporter",
        "X-GitHub-Api-Version": API_VERSION,
    })
    try:
        with urlopen(request, timeout=15) as response:
            rows = json.load(response)
            next_link = NEXT_LINK.search(response.headers.get("Link", ""))
    except HTTPError as error:
        with error:
            raise GitHubError(_http_error(error)) from error
    except (OSError, HTTPException) as error:
        raise GitHubError(f"Could not read the response from GitHub: {error}") from error
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise GitHubError("GitHub returned invalid JSON.") from error

    if not isinstance(rows, list):
        raise GitHubError("GitHub returned an unexpected issue list.")
    next_url = next_link.group(1) if next_link else None
    if next_url is not None:
        try:
            target = urlsplit(next_url)
        except ValueError as error:
            raise GitHubError("GitHub returned an unexpected pagination URL.") from error
        if target.scheme != "https" or target.netloc.lower() != API_HOST or target.fragment:
            raise GitHubError("GitHub returned an unexpected pagination URL.")
    return rows, next_url


def fetch_issues(repository: str, *, state: str, limit: int) -> list[Issue]:
    """Follow GitHub pagination until the requested issue count is reached."""
    validate_repository(repository)
    if state not in {"open", "closed", "all"} or limit < 1:
        raise ValueError("choose an issue state and a positive limit")

    query = urlencode({"state": state, "per_page": 100, "sort": "updated", "direction": "desc"})
    url = f"https://{API_HOST}/repos/{repository}/issues?{query}"
    issues: list[Issue] = []
    visited: set[str] = set()
    seen_numbers: set[int] = set()
    while url is not None:
        if url in visited:
            raise GitHubError("GitHub returned a repeated pagination URL.")
        visited.add(url)
        rows, url = _read_page(url)
        for row in rows:
            if not isinstance(row, dict):
                raise GitHubError("GitHub returned an unexpected issue record.")
            if "pull_request" in row:
                continue
            number, title, issue_state = row.get("number"), row.get("title"), row.get("state")
            if type(number) is not int or number < 1 or not isinstance(title, str) or issue_state not in ("open", "closed"):
                raise GitHubError("GitHub returned an unexpected issue record.")
            if number in seen_numbers:
                continue
            seen_numbers.add(number)
            issues.append(Issue(number, title, issue_state))
            if len(issues) == limit:
                return issues
    return issues
