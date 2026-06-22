"""Command-line interface and top-level orchestration."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from cli_agent_bench import __version__
from cli_agent_bench.benchmarks import (
    REGISTRY,
    filter_benchmarks,
    substitute_args,
    unique_tools,
)
from cli_agent_bench.data_gen import generate_all
from cli_agent_bench.detect import (
    detect_os_family,
    host_info,
    missing_install_hint,
    version,
    which,
)
from cli_agent_bench.reporter import render_check, render_list, render_table
from cli_agent_bench.runner import measure_baseline_overhead, run_benchmark
from cli_agent_bench.tokenize import has_tiktoken


_INSTALL_URL = (
    "git+https://github.com/codedrifter-mx/cli-agent-benchmark@v0.2.0"
)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bench",
        description="Benchmark classic POSIX utilities against their modern replacements.",
    )
    p.add_argument("--only", help="Comma-separated categories or tool names to run.")
    p.add_argument("--runs", type=int, default=5, help="Number of timed runs per command. (default: 5)")
    p.add_argument("--warmup", type=int, default=1, help="Warmup runs discarded before timing. (default: 1)")
    p.add_argument("--timeout", type=float, default=30.0, help="Per-command timeout, in seconds. (default: 30)")
    p.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")
    p.add_argument("--json", dest="json_path", help="Also write JSON results to PATH.")
    p.add_argument("--check", action="store_true", help="Detect installed tools and exit.")
    p.add_argument("--list", action="store_true", help="Print the benchmark registry and exit.")
    p.add_argument("--version", action="store_true", help="Show bench version and exit.")
    sub = p.add_subparsers(dest="command", required=False)
    sub.add_parser("update").set_defaults(func=_cmd_update)
    sub.add_parser("uninstall").set_defaults(func=_cmd_uninstall)
    return p


def _print_header(args: argparse.Namespace) -> None:
    info = host_info()
    print(f"cli-agent-bench v{__version__}  ·  {info['os']}  ·  Python {info['python']}")
    if has_tiktoken():
        print("Tokenization: tiktoken cl100k_base")
    else:
        print("Tokenization: word-count heuristic (install tiktoken for real tokens)")
    print(f"Runs: {args.runs}  Warmup: {args.warmup}  Timeout: {args.timeout}s")
    print()


def _run_all_benchmarks(
    selected: list,
    runs: int,
    warmup: int,
    timeout: float,
    family: str,
) -> tuple[list, list]:
    """Generate corpus, measure baseline, run each selected benchmark.

    Returns (rows, skipped) where rows is a list of (category, role, tool, Result)
    tuples and skipped is a list of (benchmark, install_hint) tuples.
    """
    import tempfile
    rows: list = []
    skipped: list = []
    unique = {b.tool if b.tool != "cat+jq" else "jq" for b in selected}
    tool_paths = {t: which(t) for t in unique}
    with tempfile.TemporaryDirectory(prefix="cli-agent-bench-") as tmpdir:
        print("Generating synthetic test data...")
        corpus = generate_all(Path(tmpdir))
        print(f"  corpus root: {corpus.root}")
        print()
        print("Measuring subprocess baseline overhead...")
        baseline_ns = measure_baseline_overhead(runs=3, timeout=5.0)
        print(f"  baseline: {baseline_ns / 1_000_000:.2f} ms")
        print()
        for b in selected:
            actual_tool = "jq" if b.tool == "cat+jq" else b.tool
            if tool_paths.get(actual_tool) is None:
                hint = missing_install_hint(actual_tool, family)
                note = f" (install: {hint})" if hint else ""
                print(f"  ✗ {b.tool}: not found{note}")
                skipped.append((b, hint))
                continue
            print(f"  → {b.category}/{b.role}/{b.tool}  ({b.description})")
            result = run_benchmark(
                cmd=b.cmd,
                args=substitute_args(b.args, corpus),
                runs=runs,
                warmup=warmup,
                timeout=timeout,
                baseline_ns=baseline_ns,
            )
            rows.append((b.category, b.role, b.tool, result))
    return rows, skipped


def _write_json_results(rows: list, json_path: str) -> None:
    """Write benchmark rows to a JSON file at `json_path`."""
    import json
    Path(json_path).write_text(
        json.dumps(
            [
                {
                    "category": cat,
                    "role": role,
                    "tool": tool,
                    "result": result.to_dict(),
                }
                for cat, role, tool, result in rows
            ],
            indent=2,
        )
    )


def _cmd_update(_args) -> int:
    """Re-run `uv tool install --upgrade` to pick up the latest pinned version."""
    if shutil.which("uv") is None:
        print("error: uv not found on PATH. Re-run the installer:", file=sys.stderr)
        print("  curl -fsSL alfredoflores.dev/bench | sh", file=sys.stderr)
        return 1
    print("upgrading cli-agent-bench...")
    subprocess.run(
        ["uv", "tool", "install", "--upgrade", "--quiet", _INSTALL_URL],
        check=True,
    )
    print("ok.")
    return 0


def _cmd_uninstall(_args) -> int:
    """Remove the tool's venv and the bench symlink."""
    if shutil.which("uv") is None:
        print("error: uv not found on PATH.", file=sys.stderr)
        return 1
    subprocess.run(["uv", "tool", "uninstall", "cli-agent-bench"], check=True)
    print("ok.")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if getattr(args, "command", None) is not None:
        return args.func(args)

    if args.version:
        print(f"bench {__version__}")
        return 0

    if args.list:
        print(render_list(REGISTRY, use_color=False))
        return 0

    if args.check:
        tools = unique_tools(REGISTRY)
        items = [(t, str(p) if (p := which(t)) else None, version(t)) for t in tools]
        print(render_check(items, use_color=False))
        return 0

    selectors = [s for s in (args.only.split(",") if args.only else []) if s]
    selected = filter_benchmarks(REGISTRY, selectors)

    if not selected:
        print("No benchmarks matched the given --only filter.", file=sys.stderr)
        return 1

    _print_header(args)
    use_color = not args.no_color and sys.stdout.isatty()

    family = detect_os_family()
    rows, skipped = _run_all_benchmarks(
        selected=selected,
        runs=args.runs,
        warmup=args.warmup,
        timeout=args.timeout,
        family=family,
    )

    print()
    print(render_table(rows, use_color=use_color))

    if skipped:
        print()
        print("Skipped (not installed):", ", ".join(b.tool for b, _ in skipped))
        for b, hint in skipped:
            if hint:
                print(f"  {b.tool}: {hint}")

    if args.json_path:
        _write_json_results(rows, args.json_path)
        print(f"\nJSON written to {args.json_path}")

    if not rows:
        return 1
    return 0
