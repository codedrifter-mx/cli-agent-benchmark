"""Command-line interface and top-level orchestration."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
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


def _print_benchmark_header(b) -> None:
    print(f"  → {b.category}/{b.role}/{b.tool}  ({b.description})")


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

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

    # Generate corpus.
    print("Generating synthetic test data...")
    tmpdir = tempfile.mkdtemp(prefix="cli-agent-bench-")
    corpus = generate_all(Path(tmpdir))
    print(f"  corpus root: {corpus.root}")
    print()

    # Measure baseline overhead.
    print("Measuring subprocess baseline overhead...")
    baseline_ns = measure_baseline_overhead(runs=3, timeout=5.0)
    print(f"  baseline: {baseline_ns / 1_000_000:.2f} ms")
    print()

    # Run each benchmark, skipping tools that aren't installed.
    rows: list = []
    skipped: list = []
    family = detect_os_family()
    for b in selected:
        # The `cat+jq` entry's tool is "cat+jq" but the actual required tool
        # is jq. The runner uses b.cmd which is "sh" for this entry, so we
        # need to check that jq is present.
        actual_tool = "jq" if b.tool == "cat+jq" else b.tool
        if which(actual_tool) is None:
            hint = missing_install_hint(actual_tool, family)
            note = f" (install: {hint})" if hint else ""
            print(f"  ✗ {b.tool}: not found{note}")
            skipped.append((b, hint))
            continue
        _print_benchmark_header(b)
        result = run_benchmark(
            cmd=b.cmd,
            args=substitute_args(b.args, corpus),
            runs=args.runs,
            warmup=args.warmup,
            timeout=args.timeout,
            baseline_ns=baseline_ns,
        )
        rows.append((b.category, b.role, b.tool, result))

    print()
    print(render_table(rows, use_color=use_color))

    if skipped:
        print()
        print("Skipped (not installed):", ", ".join(b.tool for b, _ in skipped))
        for b, hint in skipped:
            if hint:
                print(f"  {b.tool}: {hint}")

    if args.json_path:
        json_path = Path(args.json_path)
        json_path.write_text(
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
        print(f"\nJSON written to {json_path}")

    if not rows:
        return 1
    return 0
