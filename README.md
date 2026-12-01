# Python Learning

Practice Python fundamentals, then turn those skills into a tested command-line project. The [exercise index](COURSE.md) lists every existing exercise in study order. Start at the first topic you need to review.

## Run an exercise

For a new setup, install the latest stable Python 3. Use the documentation version selector to match the interpreter shown by `python --version`. The existing exercises have also been smoke-tested with Python 3.12. [Python downloads](https://www.python.org/downloads/) · [Python version support](https://devguide.python.org/versions/)

From the repository root in PowerShell:

```powershell
python --version
python "Python-Basic/Stage-1 Initial/fahrenheit_to_celsius.py"
```

The existing exercises use the standard library. For later projects with dependencies, create a `.venv` in the project directory and declare the dependencies in `pyproject.toml`. [Virtual environments](https://docs.python.org/3/tutorial/venv.html) · [Writing `pyproject.toml`](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)

Run the palindrome and calculator tests from the repository root with Python's built-in test runner. [Test discovery](https://docs.python.org/3/library/unittest.html#test-discovery)

```powershell
python -m unittest discover -s "Python-Basic/Stage-3 loops" -v
```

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
| 1-2 | Use the [number palindrome](Python-Basic/Stage-3%20loops/number_palindrome.py) and [dictionary calculator](Python-Basic/Stage-3%20loops/dictionary_calculator.py) to practice separating logic from input and output. Run the existing tests for ordinary inputs, zero, and invalid input, then try adding a case of your own. |
| 3 | Build a word-frequency function using dictionaries or `Counter`. Define how it handles punctuation, capitalization, and ties. |
| 4 | Read a text file with `pathlib`, write a CSV report, and handle missing files. Practice reading and writing JSON before starting the tracker. |
| 5-6 | Build an expense tracker CLI with `argparse`. Add, list, and summarize expenses, and verify that they persist between runs. |
| 7-8 | Add type hints and a `dataclass`, package the tracker, and run its tests on pull requests with GitHub Actions. |

Use descriptive `snake_case` filenames for standalone exercises and record their order in the index. Give the expense tracker its own directory under `projects/` with a README, `pyproject.toml`, `src/expense_tracker/`, and `tests/`. [PEP 8](https://peps.python.org/pep-0008/) · [Exercism Python exercises](https://github.com/exercism/python/tree/main/exercises) · [PyPA sample project](https://github.com/pypa/sampleproject)

## GitHub workflow

1. Start a focused feature branch from current `main` for each change.
2. Verify the change locally. Stage only intended paths and review the staged diff for accidental files and sensitive data before committing.
3. Push the feature branch and open a pull request to `main`. Include what changed and how you tested it. Wait for manual review and approval before merging.
4. Keep credentials, tokens, API keys, and private keys outside Git. Use local environment variables or a gitignored `.env` file when an application supports it. An `.env.example` can document variable names with placeholder values. For CI, use GitHub Actions secrets.

Consider a ruleset for `main` that requires pull requests and human review where a separate reviewer is available. Enable push protection as an additional check where available. [GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow) · [Repository rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets) · [Push protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection) · [GitHub Actions secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)

