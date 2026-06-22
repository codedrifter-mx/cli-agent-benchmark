# cli-agent-bench

Benchmark classic POSIX utilities (`grep`, `cat`, `ls`, `find`, …) against their modern replacements (`rg`, `bat`, `eza`, `fd`, …).

Cross-platform: macOS and Linux. Runs anywhere with Python 3.8+. No agentic CLI required.

## Why?

Modern agentic CLIs (opencode, Claude Code, Codex, Pi) all shell out to the same small set of POSIX utilities. This tool benchmarks them — both the classics and their modern replacements — so you can see at a glance which tools are present, how fast they run, and how much output they produce.

## Install

The recommended way (works on macOS and Linux, no Python knowledge required):

```bash
curl -fsSL alfredoflores.dev/bench | sh
bench
```

The script bootstraps [uv](https://github.com/astral-sh/uv) (if needed), then installs `cli-agent-bench` into an isolated environment and adds `bench` to your `~/.local/bin`. If `~/.local/bin` is not on your PATH, follow the on-screen instructions.

If you already have Python and want to install from a clone:

```bash
git clone https://github.com/codedrifter-mx/cli-agent-benchmark
cd cli-agent-benchmark
python3 -m venv .venv
.venv/bin/pip install -e ".[full]"   # adds rich + tiktoken
.venv/bin/bench
```

If you already have `uv` or `pipx` and prefer them:

```bash
uv tool install "git+https://github.com/codedrifter-mx/cli-agent-benchmark@v0.2.0"
# or
pipx install "git+https://github.com/codedrifter-mx/cli-agent-benchmark@v0.2.0"
```

## Update / Uninstall

```bash
bench update     # upgrade to the latest version
bench uninstall  # remove the tool entirely
```

## Try without installing

If you just want to try `bench` once without installing anything:

```bash
curl -fsSL alfredoflores.dev/bench | sh -s -- --check
```

The `sh -s --` flags tell `sh` to read the script from stdin and pass everything after `--` as arguments. The script detects the args and runs `uvx` ephemerally — no install, no `~/.local/bin` changes, no leftovers. The exit code is the bench command's exit code, so this works in scripts and CI:

```bash
# Use bench ephemerally in a script
if ! curl -fsSL alfredoflores.dev/bench | sh -s -- --only view --runs 1; then
    echo "bench failed"
    exit 1
fi
```

## Usage

```bash
bench                              # run all 10 pairs + 4 solo benchmarks
bench --only listing,search        # filter by category
bench --only rg                    # filter by tool name
bench --only solo                  # the awk / sed / xargs / wc solo benchmarks
bench --runs 10                    # 10 timed runs per command (default 5)
bench --warmup 2                   # 2 warmup runs discarded (default 1)
bench --timeout 60                 # per-command timeout in seconds (default 30)
bench --no-color                   # disable ANSI colors (CI mode)
bench --json results.json          # also dump machine-readable JSON
bench --check                      # just print which tools are installed
bench --list                       # print the benchmark registry
```

## What it measures

For every command, the table shows:

- **Latency** — mean, stddev, min, max over N runs (default 5). Subprocess startup overhead is subtracted.
- **Output size** — bytes of stdout.
- **Speedup** — `classic.mean / modern.mean` for each pair (only when both are present).

Additional data captured per command (not in the main table, available via `--json`):

- **Exit code** — including non-zero exits from tools like `grep` that signal "no match" that way.
- **Output sample** — first ~240 characters of stdout.
- **Tool version** — printed by `--check` (not per-benchmark).

Missing tools are skipped, not fatal. The exit code is `1` only if zero benchmarks ran.

## Default benchmark set

| Category   | Classic           | Modern             |
|------------|-------------------|--------------------|
| listing    | `ls -laR`         | `eza -laR --tree`  |
| view       | `cat`             | `bat`              |
| search     | `grep -r`         | `rg`               |
| find       | `find`            | `fd`               |
| disk-usage | `du -sh`          | `dust`             |
| disk-free  | `df -h`           | `duf`              |
| processes  | `ps aux`          | `procs`            |
| json       | `cat` + `jq`      | `jq` (alone)       |
| sort       | `sort`            | `sort -S 256M`     |
| http       | `curl`            | `xh`               |
| solo       | `awk`, `sed`, `xargs`, `wc` | (no modern replacement) |

Pairs involving interactive TUI tools (`btop`, `broot`) are not included because they can't be benchmarked headlessly.

## Reproducing results

```bash
git clone https://github.com/your-org/cli-agent-benchmark
cd cli-agent-benchmark
pip install -e ".[full]"
bench --runs 5
bench update   # upgrade to a newer version
```

For best results, install the modern replacements so the comparison is meaningful:

```bash
# macOS
brew install ripgrep fd bat eza dust duf procs xh

# Debian / Ubuntu
apt install ripgrep fd-find bat xh
# (others: see the install hints printed by `bench --check`)
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

CI runs on macOS and Ubuntu across Python 3.9, 3.11, and 3.13.

## License

MIT.
