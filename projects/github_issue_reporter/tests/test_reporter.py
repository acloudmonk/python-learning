import contextlib
import io
import json
import unittest
from http.client import IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
from urllib.error import HTTPError

from github_issue_reporter import api, cli
from github_issue_reporter.api import GitHubError, Issue, fetch_issues


def response(records, link=""):
    page = io.BytesIO(json.dumps(records).encode("utf-8"))
    page.headers = {"Link": link}
    return page


def record(number):
    return {"number": number, "title": f"Issue {number}", "state": "open"}


class GitHubTests(unittest.TestCase):
    def test_follows_next_link_and_counts_issues_after_excluding_pull_requests(self):
        next_page = "https://api.github.com/repositories/123/issues?state=open&page=2"
        pages = [
            response([{"pull_request": {}}, record(3)], f'<{next_page}>; rel="next"'),
            response([record(3), record(4), record(5)]),
        ]
        with patch.object(api, "urlopen", side_effect=pages) as request:
            issues = fetch_issues("example/project", state="open", limit=2)
        self.assertEqual(issues, [Issue(3, "Issue 3", "open"), Issue(4, "Issue 4", "open")])
        self.assertEqual(request.call_count, 2)
        first = request.call_args_list[0].args[0]
        self.assertIn("state=open", first.full_url)
        self.assertIn("sort=updated", first.full_url)
        self.assertEqual(first.get_header("X-github-api-version"), api.API_VERSION)
        self.assertEqual(request.call_args_list[1].args[0].full_url, next_page)

    def test_reports_rate_limits_and_missing_public_repository(self):
        for code, headers, message in (
            (429, {"Retry-After": "30"}, "Retry after 30 seconds"),
            (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1700000000"}, "2023-11-14 22:13:20 UTC"),
            (404, {}, "could not find the public repository"),
        ):
            with self.subTest(code=code):
                error = HTTPError("https://api.github.com", code, "Synthetic error", headers, io.BytesIO())
                with patch.object(api, "urlopen", side_effect=error), self.assertRaises(GitHubError) as caught:
                    fetch_issues("example/project", state="all", limit=5)
                self.assertIn(message, str(caught.exception))

    def test_rejects_unexpected_pagination_destinations_and_repeated_links(self):
        with patch.object(api, "urlopen", return_value=response([], '<https://example.test/page2>; rel="next"')):
            with self.assertRaisesRegex(GitHubError, "unexpected pagination URL"):
                fetch_issues("example/project", state="open", limit=2)

        page = "https://api.github.com/repositories/123/issues?page=2"
        link = f'<{page}>; rel="next"'
        with patch.object(api, "urlopen", side_effect=[response([], link), response([], link)]) as request:
            with self.assertRaisesRegex(GitHubError, "repeated pagination URL"):
                fetch_issues("example/project", state="open", limit=2)
        self.assertEqual(request.call_count, 2)

    def test_rejects_unexpected_issue_data(self):
        for payload in ({"message": "wrong shape"}, [{"number": True, "title": "Bad ID", "state": "open"}]):
            with self.subTest(payload=payload), patch.object(api, "urlopen", return_value=response(payload)):
                with self.assertRaisesRegex(GitHubError, "unexpected issue"):
                    fetch_issues("example/project", state="open", limit=2)

    def test_incomplete_http_response_is_a_reportable_failure(self):
        with patch.object(api, "urlopen", side_effect=IncompleteRead(b"[", 10)):
            with self.assertRaisesRegex(GitHubError, "Could not read the response from GitHub"):
                fetch_issues("example/project", state="open", limit=2)


class ReporterTests(unittest.TestCase):
    def test_writes_markdown_with_escaped_issue_titles_and_canonical_links(self):
        with TemporaryDirectory() as folder:
            destination = Path(folder) / "report.md"
            issue = Issue(7, "Café [link](https://example.test)\n# Header <em> @someone", "closed")
            with patch.object(cli, "fetch_issues", return_value=[issue]) as fetch, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["example/project", "--state", "all", "--output", str(destination)]), 0)
            fetch.assert_called_once_with("example/project", state="all", limit=100)
            report = destination.read_text(encoding="utf-8")
            self.assertIn("[#7](https://github.com/example/project/issues/7) · **closed**", report)
            self.assertIn(r"Café \[link\]\(https\:\/\/example\.test\) \# Header \<em\> \@someone", report)
            self.assertNotIn("\n# Header", report)

    def test_fetch_failure_and_output_collision_preserve_files(self):
        with TemporaryDirectory() as folder:
            destination = Path(folder) / "report.md"
            arguments = ["example/project", "--output", str(destination)]
            with patch.object(cli, "fetch_issues", side_effect=GitHubError("Rate limit")), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(arguments), 1)
            self.assertFalse(destination.exists())
            destination.write_text("previous report", encoding="utf-8")
            with patch.object(cli, "fetch_issues", return_value=[]), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(arguments), 1)
            self.assertEqual(destination.read_text(encoding="utf-8"), "previous report")

    def test_invalid_inputs_are_rejected_before_fetching(self):
        for repository, limit in (("https://example.test/repo", "10"), ("owner/..", "10"), ("owner/repo", "0")):
            with self.subTest(repository=repository, limit=limit):
                with patch.object(cli, "fetch_issues") as fetch, contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as error:
                        cli.main([repository, "--output", "report.md", "--limit", limit])
                self.assertEqual(error.exception.code, 2)
                fetch.assert_not_called()

    def test_reports_an_empty_result(self):
        self.assertEqual(
            cli.render_report("example/project", "open", []),
            "# GitHub issues for example\\/project\n\nState: open · Issues listed: 0\n\nNo matching issues.\n",
        )

    def test_batch_fetches_concurrently_and_keeps_input_order(self):
        completed_second = Event()
        completed = []

        def fetch(repository, *, state, limit):
            self.assertEqual((state, limit), ("all", 2))
            if repository == "example/zeta":
                self.assertTrue(completed_second.wait(5), "The second repository never ran")
                completed.append(repository)
                return [Issue(3, "First issue", "closed")]

            completed.append(repository)
            completed_second.set()
            return [Issue(4, "Second issue", "open")]

        with TemporaryDirectory() as folder:
            destination = Path(folder) / "batch.md"
            with patch.object(cli, "fetch_issues", side_effect=fetch), contextlib.redirect_stdout(io.StringIO()):
                status = cli.main([
                    "example/zeta", "example/alpha", "--state", "all", "--limit", "2",
                    "--output", str(destination),
                ])
            self.assertEqual(status, 0)
            self.assertEqual(completed, ["example/alpha", "example/zeta"])
            report = destination.read_text(encoding="utf-8")
            self.assertLess(report.index(r"## example\/zeta"), report.index(r"## example\/alpha"))
            self.assertIn("https://github.com/example/zeta/issues/3", report)
            self.assertIn("https://github.com/example/alpha/issues/4", report)

    def test_batch_keeps_successes_and_reports_repository_failures(self):
        def request(url, *, timeout):
            if "/missing/" in url.full_url:
                raise HTTPError(url.full_url, 404, "Missing", {}, io.BytesIO())
            if "/limited/" in url.full_url:
                raise HTTPError(url.full_url, 429, "Limited", {"Retry-After": "30"}, io.BytesIO())
            return response([record(3)])

        with TemporaryDirectory() as folder:
            destination = Path(folder) / "batch.md"
            errors = io.StringIO()
            with (
                patch.object(api, "urlopen", side_effect=request) as fetch,
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(errors),
            ):
                status = cli.main(["example/missing", "example/good", "example/limited", "--output", str(destination)])
            self.assertEqual(status, 3)
            self.assertEqual(fetch.call_count, 3)
            self.assertIn("See their sections in the report", errors.getvalue())
            report = destination.read_text(encoding="utf-8")
            self.assertIn("Repositories reported: 1 of 3", report)
            self.assertIn("https://github.com/example/good/issues/3", report)
            self.assertIn("could not find the public repository", report)
            self.assertIn("Retry after 30 seconds", report)

    def test_batch_with_no_successes_does_not_create_report(self):
        with TemporaryDirectory() as folder:
            destination = Path(folder) / "batch.md"
            errors = io.StringIO()
            with (
                patch.object(cli, "fetch_issues", side_effect=[GitHubError("Missing"), GitHubError("Timed out")]),
                contextlib.redirect_stderr(errors),
            ):
                status = cli.main(["example/one", "example/two", "--output", str(destination)])
            self.assertEqual(status, 1)
            self.assertFalse(destination.exists())
            self.assertIn("example/one:", errors.getvalue())
            self.assertIn("example/two:", errors.getvalue())

    def test_duplicate_repositories_are_rejected_before_network_requests(self):
        with (
            patch.object(cli, "fetch_issues") as fetch,
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as caught,
        ):
            cli.main(["example/project", "EXAMPLE/Project", "--output", "report.md"])
        self.assertEqual(caught.exception.code, 2)
        fetch.assert_not_called()
