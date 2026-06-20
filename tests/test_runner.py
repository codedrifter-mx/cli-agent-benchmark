import time

import pytest

from cli_agent_bench.runner import (
    Result,
    run_benchmark,
    measure_baseline_overhead,
)


def test_measure_baseline_overhead_returns_positive_float():
    ns = measure_baseline_overhead(runs=3, timeout=5.0)
    assert ns > 0
    assert ns < 5_000_000_000  # < 5s in nanoseconds


def test_run_benchmark_true_is_fast():
    result = run_benchmark(
        cmd="true",
        args=[],
        runs=3,
        warmup=0,
        timeout=5.0,
    )
    assert isinstance(result, Result)
    assert result.timed_out is False
    assert result.exit_code == 0
    assert result.mean_ms > 0
    assert result.mean_ms < 1000  # should be way under 1s
    assert len(result.times_ms) == 3


def test_run_benchmark_warmup_runs_excluded_from_times():
    result = run_benchmark(
        cmd="true",
        args=[],
        runs=2,
        warmup=3,
        timeout=5.0,
    )
    assert len(result.times_ms) == 2  # only the timed runs


def test_run_benchmark_timeout_kills_long_command():
    result = run_benchmark(
        cmd="sleep",
        args=["60"],
        runs=3,
        warmup=0,
        timeout=1.0,
    )
    assert result.timed_out is True
    assert result.exit_code != 0


def test_run_benchmark_captures_stdout_bytes_and_lines():
    result = run_benchmark(
        cmd="printf",
        args=["hello\\nworld\\n"],
        runs=1,
        warmup=0,
        timeout=5.0,
    )
    assert result.stdout_bytes > 0
    assert "hello" in result.stdout_sample


def test_run_benchmark_missing_tool_returns_error_result():
    result = run_benchmark(
        cmd="__definitely_not_a_tool_987654__",
        args=[],
        runs=1,
        warmup=0,
        timeout=5.0,
    )
    # Should not raise; should record an error state.
    assert result.timed_out is False
    assert result.error is not None
    assert result.times_ms == []


def test_run_benchmark_uses_baseline_subtraction():
    """If a baseline is provided, mean_ms should be smaller than raw wall time."""
    raw = run_benchmark(cmd="true", args=[], runs=3, warmup=0, timeout=5.0, baseline_ns=0)
    baseline = measure_baseline_overhead(runs=3, timeout=5.0)
    corrected = run_benchmark(
        cmd="true", args=[], runs=3, warmup=0, timeout=5.0,
        baseline_ns=baseline,
    )
    assert corrected.mean_ms < raw.mean_ms
