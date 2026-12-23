# Trace sampling lab

A five-recording comparison of two ways to pick spans after an agent finishes.
[Read the investigation and try the replay on DEV](https://dev.to/xuefengzhu/my-sentry-waterfall-showed-one-failed-tool-call-my-agent-had-35-28l6).

## Reproduce the tables

Use Python 3.10 or newer. The standard library is enough. These commands work offline.

```sh
python3 sampling.py
python3 -m unittest -v
```

The first command prints CSV. The tests compare that output with [results.csv](results.csv) and exercise the selection rules. No Sentry credentials are needed.

## What to check

In Solo M4 the original export kept the 30 longest tools and just one failure.
Would adding slots alone fix that? Both new policies get 64 tools and 68 model calls out of 1,385 calls, with ties broken by row order.

| Policy | Failed tools retained | With both adjacent model calls | Summed tool duration retained |
| --- | ---: | ---: | ---: |
| Longest per kind | 9/35 | 0/35 | 91.44% |
| Failure-aware | 35/35 | 35/35 | 74.99% |

The second policy reserves failed tools and the nearest model calls before and after each in start order. It deduplicates shared neighbors, then fills any free slots with the longest remaining calls of the same kind. The budget comes from M4's original 30 tools plus that required evidence, after deduplication. This is a retrospective comparison. All failures fit by construction. If the required set exceeds either budget, the code raises an error. It makes no guarantee for a future run.

The data rows are 1-based in the article. In Python, inspect the fast failure at index 73.

```python
from sampling import load, select
rows = load("m4")
a, b = select(rows)
for i in range(70, 75):
    print(i + 1, rows[i], i in a, i in b)
```

## Data and limitations

Each file under `data/` contains only call kind, duration in microseconds and a binary failure flag. Rows are ordered by start. The denominator for duration coverage is the sum of all tool durations in that file. Overlapping calls contribute separately. Neighbors establish temporal context only.

* **m4** contains 666 model and 719 tool calls recorded with Mistral Vibe hooks. Failed tool statuses and nonzero Bash exits count as failures. Model rows have a zero flag by convention.
* **run28, run38, run39, run40** are separate four-seat Band/Codex runs. Each file pools paired tool calls across seats. Duration is observed time from call to result, and the flag comes from the result's `is_error`. These recordings support only the tool comparison, with 64 slots per run. Model context is unavailable (NA). Runs 28 and 38 finished. Run 39 is a checkpoint with one open call excluded. Run 40 stopped early.

Across the four tool-only files, longest first retained 17/85 failures and prioritizing errors retained 85/85. Restricting to completed runs gives 8/52 and 52/52. This measures evidence retention. It does not measure task quality or time saved debugging.
