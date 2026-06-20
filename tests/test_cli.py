import subprocess
import sys


def test_module_runs_with_help():
    proc = subprocess.run(
        [sys.executable, "-m", "cli_agent_bench", "--help"],
        capture_output=True, text=True, timeout=10,
    )
    assert proc.returncode == 0
    assert "--only" in proc.stdout
    assert "--runs" in proc.stdout
    assert "--check" in proc.stdout
    assert "--list" in proc.stdout


def test_module_check_exits_zero():
    proc = subprocess.run(
        [sys.executable, "-m", "cli_agent_bench", "--check"],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0
    assert "Tool detection" in proc.stdout


def test_module_list_exits_zero():
    proc = subprocess.run(
        [sys.executable, "-m", "cli_agent_bench", "--list"],
        capture_output=True, text=True, timeout=10,
    )
    assert proc.returncode == 0
    assert "search" in proc.stdout
    assert "rg" in proc.stdout
