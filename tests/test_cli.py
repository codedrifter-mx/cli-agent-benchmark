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


import unittest.mock as mock


def test_bench_update_calls_uv_tool_install_upgrade():
    """`bench update` should shell out to `uv tool install --upgrade` with the pinned URL."""
    from cli_agent_bench.cli import _cmd_update
    with mock.patch("shutil.which", return_value="/usr/local/bin/uv"), \
         mock.patch("subprocess.run") as mock_run:
        rc = _cmd_update(None)
    assert rc == 0
    mock_run.assert_called_once()
    args = mock_run.call_args[0][0]
    assert args[0] == "uv"
    assert args[1] == "tool"
    assert args[2] == "install"
    assert "--upgrade" in args
    assert "git+https://github.com/codedrifter-mx/cli-agent-benchmark@v0.2.0" in args[-1]


def test_bench_uninstall_calls_uv_tool_uninstall():
    """`bench uninstall` should shell out to `uv tool uninstall cli-agent-bench`."""
    from cli_agent_bench.cli import _cmd_uninstall
    with mock.patch("shutil.which", return_value="/usr/local/bin/uv"), \
         mock.patch("subprocess.run") as mock_run:
        rc = _cmd_uninstall(None)
    assert rc == 0
    mock_run.assert_called_once()
    args = mock_run.call_args[0][0]
    assert args[0:4] == ["uv", "tool", "uninstall", "cli-agent-bench"]


def test_bench_update_when_uv_missing_errors(capsys):
    """`bench update` should print a clear error and exit 1 when uv is not on PATH."""
    from cli_agent_bench.cli import _cmd_update
    with mock.patch("shutil.which", return_value=None):
        rc = _cmd_update(None)
    assert rc == 1
    captured = capsys.readouterr()
    assert "uv not found" in captured.err
    assert "alfredoflores.dev/bench" in captured.err


def test_bench_uninstall_when_uv_missing_errors(capsys):
    """`bench uninstall` should print a clear error and exit 1 when uv is not on PATH."""
    from cli_agent_bench.cli import _cmd_uninstall
    with mock.patch("shutil.which", return_value=None):
        rc = _cmd_uninstall(None)
    assert rc == 1
    captured = capsys.readouterr()
    assert "uv not found" in captured.err
