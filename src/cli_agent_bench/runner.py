"""Timing + output capture for benchmark commands."""

from __future__ import annotations

import statistics
import subprocess
import time
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Result:
    cmd: str
    args: List[str]
    times_ms: List[float] = field(default_factory=list)
    mean_ms: float = 0.0
    stddev_ms: float = 0.0
    min_ms: float = 0.0
    max_ms: float = 0.0
    stdout_bytes: int = 0
    stdout_sample: str = ""
    stderr_sample: str = ""
    exit_code: int = 0
    timed_out: bool = False
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "cmd": self.cmd,
            "args": self.args,
            "times_ms": self.times_ms,
            "mean_ms": self.mean_ms,
            "stddev_ms": self.stddev_ms,
            "min_ms": self.min_ms,
            "max_ms": self.max_ms,
            "stdout_bytes": self.stdout_bytes,
            "stdout_sample": self.stdout_sample,
            "stderr_sample": self.stderr_sample,
            "exit_code": self.exit_code,
            "timed_out": self.timed_out,
            "error": self.error,
        }


_SAMPLE_MAX_CHARS = 240  # 3 lines × 80 chars


def _truncate_for_sample(text: str, max_chars: int = _SAMPLE_MAX_CHARS) -> str:
    """Return the first `max_chars` characters of `text`, suitable for display."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "…"


def _run_once(cmd: str, args: List[str], timeout: float) -> tuple[int, bytes, bytes, bool, Optional[str]]:
    """Run `cmd` with `args` once. Returns (exit_code, stdout, stderr, timed_out, error)."""
    try:
        proc = subprocess.run(
            [cmd, *args],
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr, False, None
    except FileNotFoundError as e:
        return 127, b"", b"", False, f"command not found: {cmd}"
    except subprocess.TimeoutExpired:
        return 124, b"", b"", True, None
    except OSError as e:
        return 126, b"", b"", False, f"OS error: {e}"


def measure_baseline_overhead(runs: int = 5, timeout: float = 5.0) -> float:
    """Measure the median wall-clock cost of running `true`, in nanoseconds.

    This is the subprocess + Python overhead we subtract from every benchmark.
    """
    times_ns: List[float] = []
    for _ in range(max(1, runs)):
        start = time.perf_counter_ns()
        _run_once("true", [], timeout)
        times_ns.append(time.perf_counter_ns() - start)
    return statistics.median(times_ns) if times_ns else 0.0


def run_benchmark(
    cmd: str,
    args: List[str],
    runs: int = 5,
    warmup: int = 1,
    timeout: float = 30.0,
    baseline_ns: float = 0.0,
) -> Result:
    """Run `cmd` with `args` for `warmup` + `runs` iterations. Returns a Result."""
    result = Result(cmd=cmd, args=list(args))

    # Warmup
    for _ in range(max(0, warmup)):
        _, _, _, timed_out, err = _run_once(cmd, args, timeout)
        if err is not None:
            result.error = err
            return result
        if timed_out:
            # A timed-out warmup means the command can't complete in the
            # allotted time; record it and stop. Don't proceed to the
            # timed loop — it would just time out again and waste runs * timeout seconds.
            result.timed_out = True
            result.exit_code = 124
            return result

    # Timed runs
    times_ns: List[float] = []
    stdout = b""
    stderr = b""
    exit_code = 0
    for _ in range(max(1, runs)):
        start = time.perf_counter_ns()
        ec, out, err, timed_out, run_err = _run_once(cmd, args, timeout)
        elapsed_ns = time.perf_counter_ns() - start

        if run_err is not None:
            result.error = run_err
            return result
        if timed_out:
            result.timed_out = True
            result.exit_code = ec
            return result

        # Keep the last iteration's output as the canonical captured output.
        stdout = out
        stderr = err
        exit_code = ec
        adjusted_ns = max(0, elapsed_ns - baseline_ns)
        times_ns.append(adjusted_ns)

    result.times_ms = [t / 1_000_000.0 for t in times_ns]
    result.mean_ms = statistics.mean(result.times_ms) if result.times_ms else 0.0
    result.stddev_ms = statistics.pstdev(result.times_ms) if len(result.times_ms) > 1 else 0.0
    result.min_ms = min(result.times_ms) if result.times_ms else 0.0
    result.max_ms = max(result.times_ms) if result.times_ms else 0.0
    result.stdout_bytes = len(stdout)
    result.stdout_sample = _truncate_for_sample(stdout.decode("utf-8", errors="replace"))
    result.stderr_sample = _truncate_for_sample(stderr.decode("utf-8", errors="replace"))
    result.exit_code = exit_code
    return result
