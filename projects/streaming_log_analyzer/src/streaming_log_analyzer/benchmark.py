"""Compare Python memory allocations for streaming and whole-file analysis."""

import argparse
import gc
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from .analyzer import Summary, analyze_file, summarize


SAMPLE_ROWS = (
    b"200\t/health\n",
    b"200\t/api/items?view=compact\n",
    b"503\t/api/items\n",
    b"404\t/missing\n",
    b"302\t/account\n",
    b"malformed row\n",
)


def write_synthetic_log(path: Path, rows: int) -> None:
    with path.open("wb") as log:
        for index in range(rows):
            log.write(SAMPLE_ROWS[index % len(SAMPLE_ROWS)])


def analyze_in_memory(path: Path) -> Summary:
    with path.open("rb") as log:
        return summarize(log.readlines())


def measure(analyze: Callable[[Path], Summary], path: Path) -> tuple[Summary, int]:
    gc.collect()
    tracemalloc.start()
    try:
        result = analyze(path)
        _, peak_bytes = tracemalloc.get_traced_memory()
        return result, peak_bytes
    finally:
        tracemalloc.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[10_000, 100_000], metavar="N")
    args = parser.parse_args(argv)
    if any(size < 1 for size in args.sizes):
        parser.error("--sizes must contain positive line counts")

    with TemporaryDirectory() as folder:
        path = Path(folder) / "synthetic.tsv"
        print("Lines\tStreaming peak (KiB)\tWhole-file peak (KiB)")
        for size in args.sizes:
            write_synthetic_log(path, size)
            streamed, streaming_peak = measure(analyze_file, path)
            buffered, buffered_peak = measure(analyze_in_memory, path)
            if streamed != buffered:
                raise RuntimeError(f"Analysis results differed at {size} lines.")
            print(f"{size}\t{streaming_peak / 1024:.1f}\t{buffered_peak / 1024:.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
