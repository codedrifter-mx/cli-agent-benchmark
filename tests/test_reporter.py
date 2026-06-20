import io
import pytest

from cli_agent_bench.runner import Result
from cli_agent_bench.reporter import render_table, render_check, render_list


def _make_result(cmd: str, mean_ms: float, exit_code: int = 0) -> Result:
    return Result(
        cmd=cmd,
        args=[],
        times_ms=[mean_ms],
        mean_ms=mean_ms,
        stddev_ms=0.0,
        min_ms=mean_ms,
        max_ms=mean_ms,
        stdout_bytes=0,
        stdout_sample="",
        stderr_sample="",
        exit_code=exit_code,
        timed_out=False,
    )


def test_render_table_contains_category_and_commands(capsys):
    rows = [
        ("search", "classic", "grep", _make_result("grep", 100.0)),
        ("search", "modern",  "rg",   _make_result("rg",   10.0)),
    ]
    out = render_table(rows, use_color=False)
    assert "Category" in out
    assert "search" in out
    assert "grep" in out
    assert "rg" in out


def test_render_table_handles_empty_rows(capsys):
    out = render_table([], use_color=False)
    # Should not raise. May print a "no benchmarks" message.
    assert isinstance(out, str)


def test_render_table_handles_single_classic_only_pair(capsys):
    rows = [("search", "classic", "grep", _make_result("grep", 100.0))]
    out = render_table(rows, use_color=False)
    assert "grep" in out


def test_render_check_marks_installed_and_missing(capsys):
    out = render_check(
        [
            ("grep", "/usr/bin/grep", "3.11"),
            ("__definitely_not_a_tool_987654__", None, None),
        ],
        use_color=False,
    )
    assert "grep" in out
    assert "__definitely_not_a_tool_987654__" in out
    # 'missing' is signaled by an X mark in the rendered output
    assert "✗" in out or "not found" in out.lower()


def test_render_list_shows_registry(capsys):
    from cli_agent_bench.benchmarks import REGISTRY
    out = render_list(REGISTRY, use_color=False)
    assert "Category" in out or "category" in out.lower()
    for b in REGISTRY[:3]:
        assert b.tool in out


def test_render_table_includes_speedup_when_pair_complete(capsys):
    rows = [
        ("search", "classic", "grep", _make_result("grep", 100.0)),
        ("search", "modern",  "rg",   _make_result("rg",   10.0)),
    ]
    out = render_table(rows, use_color=False)
    # 100/10 = 10x
    assert "10" in out or "10.0" in out
