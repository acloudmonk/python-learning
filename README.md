# Python Learning

Learn Python fundamentals, then install, test, and package the Expense Tracker command-line app. New learners should [start with setup](#start-here), then follow the eight-week roadmap. Returning learners can jump to a topic in the [exercise index](COURSE.md).

## Start here

Install Python 3.12 or newer and open PowerShell. If you already have the repository, open its root folder and skip the download commands. With Git installed, you can download the course by running:

```powershell
git clone https://github.com/acloudmonk/python-learning.git
cd python-learning
```

Run the [first exercise](#run-an-exercise), then work through the roadmap at your own pace. For each topic, predict what an example will do, run it, and change one input or part of the code. Use the other examples in the index for more practice. The course examples use PowerShell. On macOS or Linux, use `python3` if needed and look for virtual environment commands under `.venv/bin/`. [Python downloads](https://www.python.org/downloads/) · [Virtual environments](https://docs.python.org/3/tutorial/venv.html)

## Eight-week roadmap

| Week | Study in this order | Move on when you can… |
| --- | --- | --- |
| 1 | [Basics](COURSE.md#basics) | Run a script, enter a value, and change a calculation. |
| 2 | [Conditionals](COURSE.md#conditionals), [loops](COURSE.md#loops), then [patterns](COURSE.md#pattern-printing) | Write a loop with a condition and explain its output for two inputs. |
| 3 | [Strings](COURSE.md#strings), [lists](COURSE.md#lists), [tuples](COURSE.md#tuples), [sets](COURSE.md#sets), then [dictionaries](COURSE.md#dictionaries) | Choose a collection and use it to count or group data. |
| 4 | [Functions and modules](COURSE.md#functions-and-modules), then [exercise tests](#run-the-exercise-tests) | Explain how a function separates logic from input and add one passing `unittest` case. |
| 5 | [Files and exceptions](COURSE.md#files-and-exceptions) | Generate a CSV and a JSON report, then explain what the command does when the input is missing. |
| 6 | [Install and run the Expense Tracker](projects/expense_tracker/README.md#install-and-run) | Add, list, and summarize sample expenses, then reopen the terminal in the same project directory and verify that the records persist. |
| 7 | [Expense Tracker storage](projects/expense_tracker/src/expense_tracker/storage.py) and [integration tests](projects/expense_tracker/README.md#test) | Trace one expense from the [CLI](projects/expense_tracker/src/expense_tracker/cli.py) into SQLite and run the project tests. |
| 8 | [Build and test the wheel](projects/expense_tracker/README.md#build-a-distribution), then read the [CI workflow](.github/workflows/python.yml) | Install the wheel into a fresh virtual environment, run the installed command, and identify where CI builds and tests it. |

You've completed the core course when you can do all eight checks. The [optional practice projects](#optional-practice) are available whenever you want to explore another topic.

## Run an exercise

From the repository root in PowerShell, verify Python and run the first two examples below:

```powershell
python --version
python exercises/01_basics/hello_world_and_syntax.py
python "exercises/01_basics/fahrenheit_to_celsius.py"
```

The first script prints several syntax examples. When the second asks for a temperature, enter `212` to see `100.00 degrees Celsius`. The exercises use the standard library. Project READMEs show how to set up each project's virtual environment.

### Run the exercise tests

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

Use the Python documentation for language and library behavior. Match its version selector to `python --version`. Harvard CS50P's notes and videos are optional references for the topics below. [CS50P course](https://cs50.harvard.edu/python/weeks/) · [Lecture playlist on YouTube](https://www.youtube.com/playlist?list=PLhQjrBD2T3817j24-GogXmWqO5Q5vYy0V) · [CS50P Shorts](https://cs50.harvard.edu/python/shorts/)

| Topic | Official documentation | Recommended videos |
| --- | --- | --- |
| Syntax, types, and basic I/O | [Python basics](https://docs.python.org/3/tutorial/introduction.html), [input and output](https://docs.python.org/3/tutorial/inputoutput.html) | [CS50P Functions and Variables](https://www.youtube.com/watch?v=JP7ITIXGpHk) |
| Conditionals, loops, and patterns | [Control flow](https://docs.python.org/3/tutorial/controlflow.html) | [CS50P Conditionals](https://www.youtube.com/watch?v=_b6NgY_pMdw), [CS50P Loops](https://www.youtube.com/watch?v=-7xg8pGcP6w) |
| Strings and collections | [Built-in types](https://docs.python.org/3/library/stdtypes.html), [data structures](https://docs.python.org/3/tutorial/datastructures.html), [`Counter`](https://docs.python.org/3/library/collections.html#collections.Counter) | [CS50P Loops and collection shorts](https://cs50.harvard.edu/python/weeks/2/) |
| Functions, modules, and exceptions | [Defining functions](https://docs.python.org/3/tutorial/controlflow.html#defining-functions), [modules](https://docs.python.org/3/tutorial/modules.html), [errors and exceptions](https://docs.python.org/3/tutorial/errors.html) | [CS50P Libraries](https://www.youtube.com/watch?v=MztLZWibctI), [CS50P Exceptions lecture and notes](https://cs50.harvard.edu/python/weeks/3/) |
| Testing | [Python `unittest`](https://docs.python.org/3/library/unittest.html) | [CS50P Unit Tests lecture and notes](https://cs50.harvard.edu/python/weeks/5/) use [pytest](https://docs.pytest.org/en/stable/getting-started.html). Use `unittest` for this repository's exercises. |
| File I/O and command-line interfaces | [`pathlib`](https://docs.python.org/3/library/pathlib.html), [`csv`](https://docs.python.org/3/library/csv.html), [`json`](https://docs.python.org/3/library/json.html), [`argparse` tutorial](https://docs.python.org/3/howto/argparse.html) | [CS50P File I/O](https://www.youtube.com/watch?v=KD-Yoel6EVQ) |
| Project layout and CI | [PyPA packaging tutorial](https://packaging.python.org/en/latest/tutorials/packaging-projects/), [GitHub Actions for Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python) | [CS50P Creating Modules and Packages](https://cs50.harvard.edu/python/shorts/creating_modules_and_packages/) |

## Optional practice

Choose a topic that interests you after the core course. The five follow-on projects have a suggested order below, and each has its own setup instructions.

### Expense Tracker extensions

Practice SQL filters with the expense tracker's `list --category` command. Follow the category from the CLI to the parameterized `WHERE` clause in `storage.py`. [Expense tracker](projects/expense_tracker/README.md#install-and-run)

The [monthly reporting milestone](projects/expense_tracker/README.md#monthly-spending-reports) adds a database migration, inclusive date filters, and CSV export. Compare the CLI and CSV totals and trace how older undated expenses stay visible in the all-time report.

The [monthly budgets milestone](projects/expense_tracker/README.md#monthly-budgets) adds a composite SQLite key, budget updates, and a report that compares planned and actual spending by category.

The [CSV import milestone](projects/expense_tracker/README.md#import-expenses-from-csv) adds input validation, a read-only preview, and transaction IDs so a file can be imported again without duplicating expenses.

The [transaction review milestone](projects/expense_tracker/README.md#review-and-correct-expenses) adds expense IDs, local corrections, voids, and a history that preserves original values for re-imports.

The [backup and restore milestone](projects/expense_tracker/README.md#back-up-and-restore-the-database) uses SQLite snapshots, integrity checks, and explicit recovery destinations to recover the complete tracker state.

### HTTP API project

The [GitHub issue reporter](projects/github_issue_reporter/README.md) gives you practice making HTTP requests, following pagination, handling rate limits, and testing with mocked responses. Run it on a public repository and trace how it turns issue records into a Markdown report.

Use the [multi-repository report](projects/github_issue_reporter/README.md#compare-repositories-in-one-report) to study bounded concurrency, stable output order, and partial failures.

### Streaming and performance project

The [streaming log analyzer](projects/streaming_log_analyzer/README.md) uses a generator to process request logs line by line. Run the benchmark to compare streaming and whole-file memory use while checking that both approaches calculate the same totals.

Use the [log regression checker](projects/streaming_log_analyzer/README.md#check-for-an-error-rate-regression) to compare error rates and turn an overall threshold into an exit code a CI job can use.

### Suggested order for follow-on projects

1. [Job Queue API](projects/job_queue_api/README.md) — Submit, process, and inspect a persistent job.
2. [Time-zone meeting planner](projects/timezone_meeting_planner/README.md) — Find overlapping working hours across cities and test daylight-saving changes.
3. [Image contact-sheet generator](projects/image_contact_sheet/README.md) — Batch images into labeled thumbnails and report unreadable files.
4. [Queue simulation](projects/queue_simulation/README.md) — Compare wait times under different staffing levels with a reproducible simulation.
5. [File snapshot and change detector](projects/file_snapshot_detector/README.md) — Hash files in chunks, build a portable manifest, and compare snapshots.

### Integration capstone

First, run a word-count job with the [Job Queue API](projects/job_queue_api/README.md#run-locally) and generate a PNG with the [image contact-sheet CLI](projects/image_contact_sheet/README.md#install-and-run). Then follow a contact-sheet job from HTTP submission through the SQLite queue to a downloadable PNG. [Queued contact-sheet walkthrough](projects/job_queue_api/README.md#queued-contact-sheet-capstone)

## Contributing

Use this workflow when submitting changes to the repository. Study exercises and projects locally as you work through the course.

1. Start a focused feature branch from current `main` for each change.
2. Verify the change locally. Stage only intended paths and review the staged diff for accidental files and sensitive data before committing.
3. Push the feature branch and open a pull request to `main`. Include what changed and how you tested it. Wait for manual review and approval before merging.
4. Keep credentials, tokens, API keys, and private keys outside Git. Use local environment variables or a gitignored `.env` file when an application supports it. An `.env.example` can document variable names with placeholder values. For CI, use GitHub Actions secrets.

Use descriptive `snake_case` filenames for standalone exercises and record their order in the index. Give each installable project a README, `pyproject.toml`, a `src/` package, and its own tests. [PEP 8](https://peps.python.org/pep-0008/) · [Exercism Python exercises](https://github.com/exercism/python/tree/main/exercises) · [PyPA sample project](https://github.com/pypa/sampleproject)

Consider a ruleset for `main` that requires pull requests and human review where a separate reviewer is available. Enable push protection as an additional check where available. [GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow) · [Repository rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets) · [Push protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection) · [GitHub Actions secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)

