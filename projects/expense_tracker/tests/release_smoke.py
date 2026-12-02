"""Exercise an installed wheel against a database made by the original v0.1.0 package."""

import argparse
import subprocess
import sys
import tomllib
import venv
from pathlib import Path
from tempfile import TemporaryDirectory


PROJECT = Path(__file__).resolve().parents[1]
VERSION_COMMAND = 'from importlib.metadata import version; print(version("python-learning-expense-tracker"))'


def run(executable: Path, directory: Path, *arguments: str) -> str:
    result = subprocess.run(
        [str(executable), *arguments], cwd=directory, capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if result.returncode:
        raise RuntimeError(f"{executable.name} {' '.join(arguments)} failed:\n{result.stderr}\n{result.stdout}")
    return result.stdout.strip()


def expect(actual: str, expected: str) -> None:
    if actual != expected:
        raise AssertionError(f"Expected {expected!r}, got {actual!r}")


def smoke_upgrade(baseline: Path, wheel: Path, current_version: str) -> None:
    with TemporaryDirectory() as folder:
        directory = Path(folder)
        environment = directory / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        if sys.platform == "win32":
            python = environment / "Scripts" / "python.exe"
            tracker = environment / "Scripts" / "expense-tracker.exe"
        else:
            python = environment / "bin" / "python"
            tracker = environment / "bin" / "expense-tracker"

        run(python, directory, "-m", "pip", "install", "--no-deps", str(baseline))
        expect(run(python, directory, "-c", VERSION_COMMAND), "0.1.0")
        run(tracker, directory, "add", "Legacy coffee", "1.25", "--category", "Food")
        expect(run(tracker, directory, "summary"), "food\t1.25\nTotal\t1.25")

        run(python, directory, "-m", "pip", "install", "--no-index", "--no-deps", str(wheel))
        expect(run(python, directory, "-c", VERSION_COMMAND), current_version)
        expect(run(tracker, directory, "list", "--show-date"), "Unknown\t1.25\tfood\tLegacy coffee")

        statement = directory / "sample.csv"
        statement.write_text(
            "transaction_id,date,description,category,amount\n"
            "release-1,2024-02-29,Sample fare,Food,2.50\n",
            encoding="utf-8",
        )
        import_args = ("import", str(statement), "--source", "Release sample")
        expect(run(tracker, directory, *import_args, "--dry-run"), "Dry run: 1 to import, 0 to skip.")
        expect(run(tracker, directory, *import_args), "Import complete: 1 added, 0 skipped.")
        run(tracker, directory, "expense", "edit", "2", "--category", "Travel", "--date", "2024-03-01")

        monthly = "travel\t2.50\nTotal\t2.50"
        all_time = "food\t1.25\ntravel\t2.50\nTotal\t3.75"
        expect(run(tracker, directory, "summary", "--month", "2024-02"), "Total\t0.00")
        expect(run(tracker, directory, "summary", "--month", "2024-03", "--csv", "march.csv"), monthly)
        expect((directory / "march.csv").read_text(encoding="utf-8").strip(), "category,total\ntravel,2.50\nTotal,2.50")
        expect(run(tracker, directory, "summary"), all_time)

        run(tracker, directory, "backup", "snapshot.sqlite3")
        run(tracker, directory, "add", "After backup", "1.00", "--category", "Food")
        run(tracker, directory, "restore", "snapshot.sqlite3", "--to", "restored.sqlite3")
        restored = ("--data-file", "restored.sqlite3")
        expect(run(tracker, directory, *restored, *import_args), "Import complete: 0 added, 1 skipped.")
        expect(run(tracker, directory, *restored, "summary", "--month", "2024-03"), monthly)
        expect(run(tracker, directory, *restored, "summary"), all_time)
        expect(run(tracker, directory, "summary"), "food\t2.25\ntravel\t2.50\nTotal\t4.75")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Original tracker project directory")
    parser.add_argument("wheel", type=Path, help="Wheel to install over v0.1.0")
    args = parser.parse_args()
    version = tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    smoke_upgrade(args.baseline.resolve(strict=True), args.wheel.resolve(strict=True), version)
    print(f"Validated the expense tracker upgrade from 0.1.0 to {version}.")
