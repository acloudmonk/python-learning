"""Write a Markdown report of public GitHub issues."""

import argparse
import string
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from .api import GitHubError, Issue, fetch_issues, validate_repository


MAX_WORKERS = 3
PARTIAL_FAILURE = 3


def markdown_text(value: str) -> str:
    return "".join(
        f"\\{character}" if character in string.punctuation else character
        for character in " ".join(value.split())
    )


def issue_lines(repository: str, issues: list[Issue]) -> list[str]:
    if not issues:
        return ["No matching issues."]
    lines = []
    for issue in issues:
        link = f"https://github.com/{repository}/issues/{issue.number}"
        lines.append(f"- [#{issue.number}]({link}) · **{issue.state}** · {markdown_text(issue.title)}")
    return lines


def render_report(repository: str, state: str, issues: list[Issue]) -> str:
    lines = [
        f"# GitHub issues for {markdown_text(repository)}",
        "",
        f"State: {state} · Issues listed: {len(issues)}",
        "",
        *issue_lines(repository, issues),
    ]
    return "\n".join(lines) + "\n"


def write_report(destination: Path, contents: str) -> None:
    report = destination.open("x", encoding="utf-8", newline="\n")
    try:
        with report:
            report.write(contents)
    except (OSError, UnicodeError, KeyboardInterrupt) as error:
        try:
            destination.unlink(missing_ok=True)
        except OSError as cleanup_error:
            raise OSError(f"{error}. Could not remove the incomplete report: {cleanup_error}") from error
        raise


def fetch_repository(repository: str, *, state: str, limit: int) -> list[Issue] | str:
    try:
        return fetch_issues(repository, state=state, limit=limit)
    except GitHubError as error:
        return str(error)


def report_batch(repositories: list[str], state: str, limit: int, output: Path) -> int:
    fetch = partial(fetch_repository, state=state, limit=limit)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        results = list(pool.map(fetch, repositories))

    failures = sum(isinstance(result, str) for result in results)
    if failures == len(repositories):
        for repository, error in zip(repositories, results, strict=True):
            print(f"{repository}: {error}", file=sys.stderr)
        return 1

    successes = len(repositories) - failures
    lines = [
        "# GitHub issue report",
        "",
        f"State: {state} · Repositories reported: {successes} of {len(repositories)}",
    ]
    for repository, result in zip(repositories, results, strict=True):
        lines.extend(["", f"## {markdown_text(repository)}", ""])
        if isinstance(result, str):
            lines.append(f"Could not fetch issues. {markdown_text(result)}")
        else:
            lines.extend([f"Issues listed: {len(result)}", "", *issue_lines(repository, result)])

    write_report(output, "\n".join(lines) + "\n")
    print(f"Wrote results for {successes} of {len(repositories)} repositories to {output}.")
    if failures:
        print("Some repositories could not be fetched. See their sections in the report.", file=sys.stderr)
        return PARTIAL_FAILURE
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repositories", nargs="+", metavar="OWNER/REPO")
    parser.add_argument("--output", type=Path, required=True, help="New Markdown report file")
    parser.add_argument("--state", choices=("open", "closed", "all"), default="open")
    parser.add_argument("--limit", type=int, default=100, help="Maximum issues per repository (default: 100)")
    args = parser.parse_args(argv)
    try:
        repositories = [validate_repository(repository) for repository in args.repositories]
    except ValueError as error:
        parser.error(str(error))
    if args.limit < 1:
        parser.error("--limit must be positive")
    if len({repository.casefold() for repository in repositories}) != len(repositories):
        parser.error("list each repository once")

    try:
        if len(repositories) > 1:
            return report_batch(repositories, args.state, args.limit, args.output)
        repository = repositories[0]
        issues = fetch_issues(repository, state=args.state, limit=args.limit)
        write_report(args.output, render_report(repository, args.state, issues))
    except (GitHubError, OSError, UnicodeError) as error:
        print(f"Could not create the report: {error}", file=sys.stderr)
        return 1
    print(f"Wrote {len(issues)} issue records to {args.output}.")
    return 0
