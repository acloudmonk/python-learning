# Streaming Log Analyzer

Analyze synthetic HTTP request logs with Python 3.12 or later. The analyzer reads one line at a time and reports request counts, errors, malformed lines, and the busiest paths.

## Run the analyzer

From this project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\log-analyze.exe examples/sample.tsv --top 3
```

The [synthetic fixture](examples/sample.tsv) uses UTF-8 with no header. Each line contains a three-digit HTTP status from 100 through 599, a tab, and a path starting with `/`. The analyzer groups paths without their query strings. Blank lines, invalid UTF-8, and invalid records count as malformed. The error rate is the share of valid rows with a 4xx or 5xx status. Ties among the busiest paths use alphabetical path order.

## Compare peak memory

```powershell
.\.venv\Scripts\python.exe -m streaming_log_analyzer.benchmark --sizes 10000 100000
```

The benchmark generates each input before measuring, then compares file iteration with `readlines()`. Both calls use the same parser and counters, and the benchmark checks that all totals match. It reports peak traced Python allocations. The synthetic logs reuse a fixed set of paths so the comparison isolates the input-reading strategy. The streaming analyzer still keeps one counter per distinct path. [Python generators](https://docs.python.org/3/tutorial/classes.html#generators) · [Python `tracemalloc`](https://docs.python.org/3/library/tracemalloc.html)

One local run on Windows with Python 3.12 produced these results. The exact peaks can vary by Python build and input.

| Synthetic lines | Streaming peak (KiB) | Whole-file peak (KiB) |
| ---: | ---: | ---: |
| 10,000 | 11.0 | 571.1 |
| 100,000 | 11.0 | 5,562.1 |

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests cover the parser, generator, counts, rankings, CLI, and equivalence with the whole-file baseline. CI checks the results without enforcing a machine-specific memory threshold.
