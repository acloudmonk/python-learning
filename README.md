# Python Learning

Practice Python fundamentals, then turn those skills into a tested command-line project. The [exercise index](COURSE.md) lists every existing exercise in study order. Start at the first topic you need to review.

## Run an exercise

For a new setup, install the latest stable Python 3. Use the documentation version selector to match the interpreter shown by `python --version`. The existing exercises have also been smoke-tested with Python 3.12. [Python downloads](https://www.python.org/downloads/) · [Python version support](https://devguide.python.org/versions/)

From the repository root in PowerShell:

```powershell
python --version
python "exercises/01_basics/fahrenheit_to_celsius.py"
```

The existing exercises use the standard library. For later projects with dependencies, create a `.venv` in the project directory and declare the dependencies in `pyproject.toml`. [Virtual environments](https://docs.python.org/3/tutorial/venv.html) · [Writing `pyproject.toml`](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)

Run the exercise tests from the repository root with Python's built-in test runner. [Test discovery](https://docs.python.org/3/library/unittest.html#test-discovery)

```powershell
python -m unittest discover -s exercises/02_control_flow -v
python -m unittest discover -s exercises/04_functions_and_modules -v
python -m unittest discover -s exercises/05_files_and_exceptions -v
```

## Repository layout

| Path | Contents |
| --- | --- |
| `exercises/01_basics/` | Syntax, input, and arithmetic |
| `exercises/02_control_flow/` | Conditionals, loops, and patterns |
| `exercises/03_collections/` | Strings, lists, tuples, sets, and dictionaries |
| `exercises/04_functions_and_modules/` | Importable palindrome and calculator exercises with tests |
| `exercises/05_files_and_exceptions/` | Word frequencies, file input, and CSV and JSON reports |
| `projects/expense_tracker/` | An installable CLI with SQLite storage and integration tests |
| `projects/github_issue_reporter/` | An installable CLI for public GitHub issues and Markdown reports |
| `projects/streaming_log_analyzer/` | A request log CLI and a peak-memory benchmark |
| `projects/job_queue_api/` | A FastAPI service and a SQLite-backed worker for text and contact-sheet jobs |
| `projects/timezone_meeting_planner/` | A CLI for finding shared working hours across time zones |
| `projects/image_contact_sheet/` | A Pillow CLI for turning a folder of photos into a labeled thumbnail grid |
| `projects/queue_simulation/` | A seeded simulation that compares customer wait times across staffing levels |
| `projects/file_snapshot_detector/` | A CLI that records SHA-256 manifests and compares directory snapshots |

## Course references

Use the Python documentation for language and library behavior. Harvard's current CS50P course pages include lecture notes, videos, and problem sets. Start with the linked topics and use the shorter videos for review. [CS50P course](https://cs50.harvard.edu/python/weeks/) · [Lecture playlist on YouTube](https://www.youtube.com/playlist?list=PLhQjrBD2T3817j24-GogXmWqO5Q5vYy0V) · [CS50P Shorts](https://cs50.harvard.edu/python/shorts/)

| Topic | Official documentation | Recommended videos |
| --- | --- | --- |
| Syntax, types, and basic I/O | [Python basics](https://docs.python.org/3/tutorial/introduction.html), [input and output](https://docs.python.org/3/tutorial/inputoutput.html) | [CS50P Functions and Variables](https://www.youtube.com/watch?v=JP7ITIXGpHk) |
| Conditionals, loops, and patterns | [Control flow](https://docs.python.org/3/tutorial/controlflow.html) | [CS50P Conditionals](https://www.youtube.com/watch?v=_b6NgY_pMdw), [CS50P Loops](https://www.youtube.com/watch?v=-7xg8pGcP6w) |
| Strings and collections | [Built-in types](https://docs.python.org/3/library/stdtypes.html), [data structures](https://docs.python.org/3/tutorial/datastructures.html), [`Counter`](https://docs.python.org/3/library/collections.html#collections.Counter) | [CS50P Loops and collection shorts](https://cs50.harvard.edu/python/weeks/2/) |
| Functions, modules, and exceptions | [Defining functions](https://docs.python.org/3/tutorial/controlflow.html#defining-functions), [modules](https://docs.python.org/3/tutorial/modules.html), [errors and exceptions](https://docs.python.org/3/tutorial/errors.html) | [CS50P Libraries](https://www.youtube.com/watch?v=MztLZWibctI), [CS50P Exceptions lecture and notes](https://cs50.harvard.edu/python/weeks/3/) |
| Testing | [pytest getting started](https://docs.pytest.org/en/stable/getting-started.html) | [CS50P Unit Tests lecture and notes](https://cs50.harvard.edu/python/weeks/5/) |
| File I/O and command-line interfaces | [`pathlib`](https://docs.python.org/3/library/pathlib.html), [`csv`](https://docs.python.org/3/library/csv.html), [`json`](https://docs.python.org/3/library/json.html), [`argparse` tutorial](https://docs.python.org/3/howto/argparse.html) | [CS50P File I/O](https://www.youtube.com/watch?v=KD-Yoel6EVQ) |
| Project layout and CI | [PyPA packaging tutorial](https://packaging.python.org/en/latest/tutorials/packaging-projects/), [GitHub Actions for Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python) | [CS50P Creating Modules and Packages](https://cs50.harvard.edu/python/shorts/creating_modules_and_packages/) |

## Eight-week roadmap

| Weeks | Milestone |
| --- | --- |
| 1-2 | Use the [number palindrome](exercises/04_functions_and_modules/number_palindrome.py) and [dictionary calculator](exercises/04_functions_and_modules/dictionary_calculator.py) to practice separating logic from input and output. Run the tests and add one case of your own. |
| 3 | Trace how the [word-frequency function](exercises/05_files_and_exceptions/word_frequency.py) uses `Counter` to group words and sort ties. Try predicting the output for mixed case, punctuation, and accented words. |
| 4 | Use the same tool to read a UTF-8 text file and write CSV and JSON reports. Try a missing input file and compare the two report formats. |
| 5-6 | Install the [expense tracker](projects/expense_tracker/README.md). Add, list, and summarize expenses. Close the terminal and open a new one in the same directory to check that the records persist. |
| 7-8 | Follow the expense record from the CLI to its `dataclass` and SQLite storage. [Build the source distribution and wheel](projects/expense_tracker/README.md#build-a-distribution), then see how [GitHub Actions](.github/workflows/python.yml) installs and tests the wheel on pull requests. |

Use descriptive `snake_case` filenames for standalone exercises and record their order in the index. Give each installable project a README, `pyproject.toml`, a `src/` package, and its own tests. [PEP 8](https://peps.python.org/pep-0008/) · [Exercism Python exercises](https://github.com/exercism/python/tree/main/exercises) · [PyPA sample project](https://github.com/pypa/sampleproject)

## Beyond the eight-week roadmap

Practice SQL filters with the expense tracker's `list --category` command. Follow the category from the CLI to the parameterized `WHERE` clause in `storage.py`. [Expense tracker](projects/expense_tracker/README.md#install-and-run)

The [monthly reporting milestone](projects/expense_tracker/README.md#monthly-spending-reports) adds a database migration, inclusive date filters, and CSV export. Compare the CLI and CSV totals and trace how older undated expenses stay visible in the all-time report.

The [monthly budgets milestone](projects/expense_tracker/README.md#monthly-budgets) adds a composite SQLite key, budget updates, and a report that compares planned and actual spending by category.

The [CSV import milestone](projects/expense_tracker/README.md#import-expenses-from-csv) adds input validation, a read-only preview, and transaction IDs so a file can be imported again without duplicating expenses.

The [transaction review milestone](projects/expense_tracker/README.md#review-and-correct-expenses) adds expense IDs, local corrections, voids, and a history that preserves original values for re-imports.

The [backup and restore milestone](projects/expense_tracker/README.md#back-up-and-restore-the-database) uses SQLite snapshots, integrity checks, and explicit recovery destinations to recover the complete tracker state.

## HTTP API project

The [GitHub issue reporter](projects/github_issue_reporter/README.md) gives you practice making HTTP requests, following pagination, handling rate limits, and testing with mocked responses. Run it on a public repository and trace how it turns issue records into a Markdown report.

Use the [multi-repository report](projects/github_issue_reporter/README.md#compare-repositories-in-one-report) to study bounded concurrency, stable output order, and partial failures.

## Streaming and performance project

The [streaming log analyzer](projects/streaming_log_analyzer/README.md) uses a generator to process request logs line by line. Run the benchmark to compare streaming and whole-file memory use while checking that both approaches calculate the same totals.

Use the [log regression checker](projects/streaming_log_analyzer/README.md#check-for-an-error-rate-regression) to compare error rates and turn an overall threshold into an exit code a CI job can use.

## Next project sequence

Work through these projects in order, one milestone pull request at a time.

1. [Job Queue API](projects/job_queue_api/README.md) — Submit, process, and inspect a persistent job.
2. [Time-zone meeting planner](projects/timezone_meeting_planner/README.md) — Find overlapping working hours across cities and test daylight-saving changes.
3. [Image contact-sheet generator](projects/image_contact_sheet/README.md) — Batch images into labeled thumbnails and report unreadable files.
4. [Queue simulation](projects/queue_simulation/README.md) — Compare wait times under different staffing levels with a reproducible simulation.
5. [File snapshot and change detector](projects/file_snapshot_detector/README.md) — Hash files in chunks, build a portable manifest, and compare snapshots.

## Integration capstone

Follow a contact-sheet job from HTTP submission through the SQLite queue to a downloadable PNG. The worker uses the same renderer as the standalone image contact-sheet project. [Queued contact-sheet walkthrough](projects/job_queue_api/README.md#queued-contact-sheet-capstone)

## GitHub workflow

1. Start a focused feature branch from current `main` for each change.
2. Verify the change locally. Stage only intended paths and review the staged diff for accidental files and sensitive data before committing.
3. Push the feature branch and open a pull request to `main`. Include what changed and how you tested it. Wait for manual review and approval before merging.
4. Keep credentials, tokens, API keys, and private keys outside Git. Use local environment variables or a gitignored `.env` file when an application supports it. An `.env.example` can document variable names with placeholder values. For CI, use GitHub Actions secrets.

Consider a ruleset for `main` that requires pull requests and human review where a separate reviewer is available. Enable push protection as an additional check where available. [GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow) · [Repository rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets) · [Push protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection) · [GitHub Actions secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)

