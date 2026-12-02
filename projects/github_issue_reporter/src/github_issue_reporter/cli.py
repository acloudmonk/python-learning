"""Write a Markdown report of public GitHub issues."""

import argparse
import string
import sys
from pathlib import Path

from .api import GitHubError, Issue, fetch_issues, validate_repository


def markdown_text(value: str) -> str:
    return "".join(
        f"\\{character}" if character in string.punctuation else character
        for character in " ".join(value.split())
    )


def render_report(repository: str, state: str, issues: list[Issue]) -> str:
    lines = [f"# GitHub issues for {markdown_text(repository)}", "", f"State: {state} · Issues listed: {len(issues)}", ""]
    if not issues:
        lines.append("No matching issues.")
    for issue in issues:
        link = f"https://github.com/{repository}/issues/{issue.number}"
        lines.append(f"- [#{issue.number}]({link}) · **{issue.state}** · {markdown_text(issue.title)}")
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", metavar="OWNER/REPO")
    parser.add_argument("--output", type=Path, required=True, help="New Markdown report file")
    parser.add_argument("--state", choices=("open", "closed", "all"), default="open")
    parser.add_argument("--limit", type=int, default=100, help="Maximum issues to include (default: 100)")
    args = parser.parse_args(argv)
    try:
        repository = validate_repository(args.repository)
    except ValueError as error:
        parser.error(str(error))
    if args.limit < 1:
        parser.error("--limit must be positive")

    try:
        issues = fetch_issues(repository, state=args.state, limit=args.limit)
        write_report(args.output, render_report(repository, args.state, issues))
    except (GitHubError, OSError, UnicodeError) as error:
        print(f"Could not create the report: {error}", file=sys.stderr)
        return 1
    print(f"Wrote {len(issues)} issue records to {args.output}.")
    return 0
