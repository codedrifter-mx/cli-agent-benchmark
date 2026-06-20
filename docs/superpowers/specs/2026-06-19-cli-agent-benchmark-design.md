# CLI Agent Benchmark — Design

**Date:** 2026-06-19
**Status:** Approved (pending spec review)
**Author:** brainstorm session

## 1. Problem

Modern agentic CLIs (opencode, Claude Code, Codex, Pi, …) all shell out to the same small set of POSIX utilities on macOS and Linux. We want a tool that benchmarks those utilities — both the classic versions (`grep`, `cat`, `find`, `du`, `df`, `ps`, …) and their modern replacements (`rg`, `bat`, `fd`, `dust`, `duf`, `procs`, …) — to understand:

- Which tools are actually faster on a real workload
- How much output they produce (bytes, words, real tokens)
- What versions are installed
- Which tools are missing on a given machine

The output is a pretty terminal table that fits in a README, plus an optional JSON dump for automation. The tool itself runs anywhere with Python 3.8+ — no agentic CLI required, and no `pip install` required to use it (`python -m cli_agent_bench` works from a clone). It is also a real installable package so users can `pip install -e .` and get a `bench` command on their PATH.

## 2. Goals & Non-Goals

**Goals**
- Run identically on macOS and Linux with no platform-specific code paths beyond a couple of `os`/`platform` checks.
- Produce a clean terminal table in <30 s on a typical machine.
- Handle missing tools gracefully — skip and warn, never hard-fail.
- Be a single Python package, no compile step, no Rust toolchain, no shell-script complexity.
- Be auditable: every command that gets run is visible in the source.

**Non-Goals (v1)**
- Comparing agentic CLIs themselves (Claude Code vs opencode vs Codex). That's a different project.
- Benchmarking across machines / network-distributed runs. Local only.
- HTML reports, web dashboards, or interactive exploration.
- Auto-installing missing tools (we hint at install commands, we don't run them).
- Tracking benchmark results over time / regression detection (could be a v2).

## 3. Architecture

### File layout

```
cli-agent-benchmark/
├── pyproject.toml
├── README.md
├── src/
│   └── cli_agent_bench/
│       ├── __init__.py
│       ├── __main__.py     # python -m cli_agent_bench entry
│       ├── cli.py          # argparse, top-level orchestration
│       ├── benchmarks.py   # benchmark registry (the data)
│       ├── runner.py       # timing + output capture
│       ├── data_gen.py     # synthetic test data generation
│       ├── reporter.py     # pretty terminal table
│       ├── tokenize.py     # token counting (heuristic + tiktoken)
│       └── detect.py       # tool-presence detection + version sniffing
├── tests/
│   ├── test_runner.py
│   ├── test_data_gen.py
│   ├── test_tokenize.py
│   ├── test_benchmarks.py
│   └── test_reporter.py
└── .github/
    └── workflows/
        └── ci.yml
```

### Module responsibilities

- **`cli.py`** — `argparse` setup, calls into the registry and runner, hands results to the reporter. The only file that knows about CLI flags.
- **`benchmarks.py`** — a flat list of `Benchmark` dataclass instances. Each one says: category, role (`classic` or `modern`), tool name, command, args, and a one-line description. No logic, just data. Adding a benchmark is one line.
- **`runner.py`** — given a `Benchmark` and a number of runs, executes it, measures latency, captures stdout/stderr/exit-code/version/output-size. Subtracts a `true` baseline so the numbers reflect work, not subprocess startup.
- **`data_gen.py`** — generates the synthetic test corpus in a `tempfile.TemporaryDirectory`. Deterministic (seeded `random`). Cleans up on exit.
- **`reporter.py`** — renders the result set as a pretty terminal table. Auto-detects TTY for color. Falls back to plain text if `rich` is not installed.
- **`tokenize.py`** — `count_tokens(text) -> int`. Uses `tiktoken` (`cl100k_base`) if installed, else `len(text.split())`. Single function, two implementations behind one signature.
- **`detect.py`** — `which(tool) -> Path | None`, `version(tool) -> str | None`. The only module that knows the quirks of how different tools report versions (e.g., `ls --version` exits non-zero on macOS but writes to stderr).

### Data flow

```
cli.py
  ↓ parses args, prints header
benchmarks.py → list[Benchmark]
  ↓ filtered by --only
data_gen.py → temp dir with test files
  ↓ paths injected into benchmark args
runner.py → Result (latency, output, version, …) per benchmark
  ↓ collected
reporter.py → table to stdout
  ↓ if --json
json file on disk
```

## 4. Benchmark Registry (v1 defaults)

### The 12 default pairs

| # | Category | Classic | Modern | What it tests |
|---|----------|---------|--------|---------------|
| 1 | listing | `ls -laR` | `eza -laR --tree` | Recursive directory listing |
| 2 | view | `cat` | `bat` | Read a 1 MB file |
| 3 | search | `grep -r` | `rg` | Recursive text search |
| 4 | find | `find` | `fd` | Find files by pattern |
| 5 | disk-usage | `du -sh` | `dust` | Summarize dir sizes |
| 6 | disk-free | `df -h` | `duf` | Show filesystem usage |
| 7 | processes | `ps aux` | `procs` | List all processes |
| 8 | json | `cat` + `jq` | `jq` (alone) | Parse JSON |
| 9 | sort | `sort` | `sort --parallel=N` | Sort large file |
| 10 | top | `top -bn1` | `btop -bn1` | Process snapshot |
| 11 | http | `curl` | `xh` | Fetch a small local URL |
| 12 | tree | `tree` | `broot` | Directory tree |

Plus four solo benchmarks (no modern replacement): `awk`, `sed`, `xargs`, `wc`. Each gets its own row in the table, with the metric columns filled in for that single tool. They appear in their own "solo" category so `--only` filtering works.

### Synthetic test data

Generated on the fly in a temp dir by `data_gen.py`:

- `big.txt` — 1 MB of lorem-ipsum-ish text, seeded for determinism
- `tree/` — 1,000 files in 50 directories
- `logs/` — 10,000 log lines (mix of INFO/WARN/ERROR patterns)
- `data.json` — a 500 KB JSON document
- `sort_in.txt` — 100 MB of random lines for `sort`

Cleanup happens via `tempfile.TemporaryDirectory` + `atexit`.

## 5. Metrics

For every command run, we capture:

1. **Latency** — mean, stddev, min, max over N runs (default N=5, configurable via `--runs`). Measured with `time.perf_counter_ns()`. A `true` baseline is subtracted so numbers reflect work, not subprocess startup overhead.
2. **Output size** — bytes, lines, words.
3. **Token count** — one column in the table plus a footer note:
   - Table column shows "words" = `len(output.split())` (always available, fast).
   - If `tiktoken` is installed, an additional "tokens" column is shown using `cl100k_base` encoding. Otherwise the footer notes "tiktoken not installed — install with `pip install tiktoken` for real token counts".
4. **Exit code** — 0 / non-zero.
5. **Version** — captured once per tool, before the benchmark loop, by running `<tool> --version` (or `--version`/`-V`/other flag the tool prefers; per-tool override list lives in `detect.py`).
6. **Output sample** — first 3 lines (truncated to 80 chars) for sanity checking.

## 6. CLI Surface

A single command, `bench`, with flags for the common dials. No subcommands in v1.

```
bench                              # run all 12 pairs + 4 solo benchmarks
bench --only listing,search        # run only specific categories
bench --only rg                    # run only benchmarks that involve rg
bench --only solo                  # run only the awk/sed/xargs/wc solo benchmarks
bench --runs 10                    # 10 timing runs per command (default 5)
bench --warmup 2                   # 2 warmup runs discarded before timing
bench --timeout 30                 # kill any command that runs > 30s
bench --no-color                   # disable ANSI colors
bench --json results.json          # also dump machine-readable results
bench --check                      # just print which tools are installed, exit
bench --list                       # print the benchmark registry, exit
bench --version                    # print bench's own version
bench --help                       # usage
```

### Argument parsing

`argparse` with grouped help text:

```
bench [OPTIONS]

Options:
  --only CATEGORIES     Comma-separated list of categories or tool names to run.
                        Use --list to see available values. (default: all)
  --runs N              Number of timed runs per command. (default: 5)
  --warmup N            Number of warmup runs discarded before timing. (default: 1)
  --timeout SECONDS     Per-command timeout, in seconds. (default: 30)
  --no-color            Disable ANSI colors. Auto-enabled when stdout is not a TTY.
  --json PATH           Also write JSON results to PATH.
  --check               Detect installed tools and exit.
  --list                Print the benchmark registry and exit.
  --version             Show bench version and exit.
  -h, --help            Show this help and exit.
```

### Behavior details

- **`--only`** matches by category name (`listing`, `search`, `view`, …) or by tool name (`rg`, `eza`, `grep`, …). One unified matcher.
- **`--check`** enumerates each tool and prints `✓ path/to/grep (GNU grep 3.11)` / `✗ rg (not found)`. Exits 0.
- **`--list`** prints the registry as a small table. Exits 0.
- **`--json`** writes the same data the table shows, in structured form (one record per command: name, category, role, mean_ms, stddev_ms, min_ms, max_ms, bytes, lines, words, tokens, exit_code, version, sample). Schema documented in `README.md`.
- **No progress bar by default.** Spinner only appears when stderr is a TTY. CI runs are silent.
- **Exit code**: 0 if at least one benchmark ran, 1 if every benchmark was skipped (nothing installed).
- **Color auto-detection** via `sys.stdout.isatty()`. `--no-color` overrides.

### Cross-platform

- Header always prints the detected OS (`macOS 14.5 (arm64)` / `Ubuntu 24.04 (x86_64)`) and Python version.
- On macOS, missing-tool hints use `brew install …`. On Linux, we inspect `/etc/os-release` and point at `apt` / `dnf` / `pacman` accordingly.
- Shebang on `__main__.py` is `#!/usr/bin/env python3`. The `bench` console-script entry comes from `pyproject.toml`'s `[project.scripts]`.

## 7. Dependencies

### Required (always)

- Python 3.8+ standard library only.

### Optional (auto-detected, used if present)

- `rich` — prettier terminal tables and colors. Falls back to a hand-rolled `str.ljust` table if missing.
- `tiktoken` — real GPT-4-ish tokenization. Falls back to word count if missing.

### Test-only

- `pytest>=7` — unit tests.
- `pytest-cov` — coverage badge.

No `hyperfine` subprocess dependency. We measure with `time.perf_counter_ns()` directly; the math is simple enough that we don't need hyperfine's adaptive-run logic for v1.

## 8. Testing Strategy

### Test layers

**1. Pure-Python unit tests (run in CI on every PR)**

- `test_benchmarks.py` — registry has the expected entries; every entry has non-empty `cmd`, `args`, and a valid category.
- `test_data_gen.py` — `generate_all(temp_dir)` creates the expected files at expected sizes (±10%); cleanup happens; running it twice produces identical output (seeded determinism).
- `test_tokenize.py` — `count_tokens("hello world")` returns 2 for the heuristic; if `tiktoken` is available, returns the expected count for a known string (compared against a hard-coded reference).
- `test_detect.py` — `which("python3")` returns a real path; `which("__definitely_not_a_tool_12345__")` returns `None`. Version parsing handles multi-line (`grep --version`), single-line (`rg --version`), and exits-non-zero-on-macOS (`ls --version`).
- `test_reporter.py` — given a fixed result set, the rendered table contains the expected column headers and every command name. Substring assertions, not exact spacing.
- `test_runner.py` — `time("true") < 1s`; `--timeout` kills a 60 s sleep within 1 s; baseline subtraction gives `time("true") < time("sleep 0.1")`.

**2. Integration smoke test (CI, gated by env var)**

- One test that runs `python -m cli_agent_bench --check` end-to-end. Asserts exit 0 and at least one `✓` line. Skipped unless `RUN_BENCH_INTEGRATION=1` so unit tests stay fast.

**3. Manual validation (README docs only, not in CI)**

- `README.md` includes a "Reproducing results" section: run `bench` on macOS, then on Linux, paste both tables, visually compare. Only way to validate the *output* is sensible.
- A `BENCH_RESULTS.md` captures a known-good run for the maintainer's setup as a baseline. Updated manually when the registry changes.

### CI matrix

`.github/workflows/ci.yml`:

```yaml
name: ci
on: [push, pull_request]
jobs:
  test:
    strategy:
      matrix:
        os: [macos-latest, ubuntu-latest]
        python-version: ["3.9", "3.11", "3.13"]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: ${{ matrix.python-version }} }
      - run: pip install -e ".[test]"
      - run: pytest -q
      - run: python -m cli_agent_bench --check
```

Python 3.8 is supported in code (we use `from __future__ import annotations` and avoid 3.9+ syntax outside type hints) but not tested in CI to keep the matrix small.

### Coverage

`pytest --cov=cli_agent_bench` runs in CI. Target: **>80% line coverage**. Not enforced as a hard fail, but the badge goes in the README.

## 9. Error Handling

- **Missing tool** → skip the benchmark, log `✗ rg (not found)`, continue. The exit code is 0 as long as at least one benchmark ran.
- **All tools missing** → exit 1 with a friendly message: "Nothing to benchmark. Install at least one of: …" (this only triggers if *every* benchmark's required tools are absent, not just one)
- **Command timeout** → kill the subprocess, mark the benchmark as `TIMEOUT`, continue.
- **Non-zero exit code** → still capture stdout (some tools exit non-zero on success, e.g. `grep` when no match). Report `exit=N` in the table.
- **Empty stdout** → record `bytes=0`, `lines=0`, show a `-` in the table instead of a misleading `0.00 ms`.
- **OS detection fails** (e.g. exotic Linux distro) → fall back to "unknown Linux, check `/etc/os-release`" in the install hints.

## 10. Out of Scope (for v1)

- Comparing agentic CLIs (Claude Code vs opencode vs Codex) — different project
- Network-distributed benchmarking
- HTML / web dashboards
- Auto-installing missing tools
- Historical result tracking / regression detection
- Plugins / user-defined benchmarks (registry is hard-coded in v1; flag-based filtering is the only customization)

These are noted as candidates for v2, not commitments.
