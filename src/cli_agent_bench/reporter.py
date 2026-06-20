"""Render benchmark results as a pretty terminal table."""

from __future__ import annotations

import shutil
from typing import Iterable, List, Optional, Sequence, Tuple

from cli_agent_bench.benchmarks import Benchmark
from cli_agent_bench.runner import Result

Row = Tuple[str, str, str, Result]  # (category, role, tool, result)


def _try_rich_table_class():
    """Return rich.table.Table if rich is importable, else None."""
    try:
        from rich.table import Table
        return Table
    except Exception:
        return None


def _hr() -> str:
    try:
        width = shutil.get_terminal_size((100, 20)).columns
    except Exception:
        width = 100
    return "─" * min(width, 120)


def _cell(s: str, width: int) -> str:
    s = str(s)
    if len(s) >= width:
        return s[: max(0, width - 1)] + "…"
    return s + " " * (width - len(s))


def _format_row_plain(row: Row, speedup_str: str) -> List[str]:
    category, role, tool, result = row
    mean = f"{result.mean_ms:.2f} ± {result.stddev_ms:.2f}" if result.times_ms else "-"
    mn = f"{result.min_ms:.2f}" if result.times_ms else "-"
    mx = f"{result.max_ms:.2f}" if result.times_ms else "-"
    by = str(result.stdout_bytes) if result.stdout_bytes else "-"
    speedup = speedup_str if row[1] in ("classic", "modern") else "-"
    return [category, role, tool, mean, mn, mx, by, speedup]


def render_table(rows: Sequence[Row], use_color: bool = False) -> str:
    """Render benchmark rows grouped by category as a table."""
    if not rows:
        return "No benchmarks to display.\n"

    headers = ["Category", "Role", "Tool", "Mean ± σ (ms)", "Min", "Max", "Bytes", "Speedup"]
    widths = [12, 8, 12, 22, 10, 10, 10, 10]

    lines: List[str] = []
    lines.append(_hr())
    lines.append(" ".join(_cell(h, w) for h, w in zip(headers, widths)))
    lines.append(_hr())

    # Group by category in input order
    by_cat: dict[str, List[Row]] = {}
    for r in rows:
        by_cat.setdefault(r[0], []).append(r)

    for cat, items in by_cat.items():
        classic = next((r for r in items if r[1] == "classic"), None)
        modern = next((r for r in items if r[1] == "modern"), None)
        speedup_str = "-"
        if classic and modern and modern[3].mean_ms > 0:
            speedup = classic[3].mean_ms / modern[3].mean_ms
            speedup_str = f"{speedup:.2f}x"

        for r in items:
            cells = _format_row_plain(r, speedup_str)
            lines.append(" ".join(_cell(v, w) for v, w in zip(cells, widths)))
        lines.append(_hr())

    Table = _try_rich_table_class() if use_color else None
    if Table is not None:
        import io
        from rich.console import Console
        buf = io.StringIO()
        console = Console(file=buf, force_terminal=True, color_system="truecolor", width=sum(widths) + 16)
        t = Table(show_header=True, header_style="bold")
        for h in headers:
            t.add_column(h)
        for cat, items in by_cat.items():
            classic = next((r for r in items if r[1] == "classic"), None)
            modern = next((r for r in items if r[1] == "modern"), None)
            speedup_str = "-"
            if classic and modern and modern[3].mean_ms > 0:
                speedup = classic[3].mean_ms / modern[3].mean_ms
                speedup_str = f"{speedup:.2f}x"
            for r in items:
                cells = _format_row_plain(r, speedup_str)
                t.add_row(*cells)
        console.print(t)
        return buf.getvalue()

    return "\n".join(lines) + "\n"


def render_check(
    items: Sequence[Tuple[str, Optional[str], Optional[str]]],
    use_color: bool = False,
) -> str:
    """Render the output of `--check`.

    Each item is (tool_name, resolved_path_or_None, version_or_None).
    """
    lines: List[str] = ["Tool detection:", ""]
    for tool, path, ver in items:
        if path:
            lines.append(f"  ✓ {tool:20s} {path}  ({ver or 'unknown version'})")
        else:
            lines.append(f"  ✗ {tool:20s} (not found)")
    return "\n".join(lines) + "\n"


def render_list(benchmarks: Iterable[Benchmark], use_color: bool = False) -> str:
    """Render the output of `--list`."""
    headers = ["Category", "Role", "Tool", "Description"]
    widths = [12, 8, 12, 60]
    lines: List[str] = [_hr()]
    lines.append(" ".join(_cell(h, w) for h, w in zip(headers, widths)))
    lines.append(_hr())
    for b in benchmarks:
        lines.append(" ".join(_cell(v, w) for v, w in zip(
            [b.category, b.role, b.tool, b.description], widths
        )))
    lines.append(_hr())
    return "\n".join(lines) + "\n"
