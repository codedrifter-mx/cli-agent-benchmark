import pytest

from cli_agent_bench.detect import which, version, host_info, missing_install_hint


def test_which_python3_finds_something():
    p = which("python3")
    assert p is not None
    assert p.exists()
    assert p.is_file()


def test_which_missing_tool_returns_none():
    assert which("__definitely_not_a_tool_987654__") is None


def test_version_python3_is_string():
    v = version("python3")
    assert v is not None
    assert isinstance(v, str)
    assert len(v) > 0


def test_version_missing_tool_returns_none():
    assert version("__definitely_not_a_tool_987654__") is None


def test_version_grep_handles_multiline_output():
    v = version("grep")
    assert v is not None
    # GNU grep prints "grep (GNU grep) 3.x" on first line
    assert "grep" in v.lower()


def test_version_ls_handles_nonzero_exit_on_macos():
    # `ls --version` exits non-zero on macOS BSD ls but still writes to stderr.
    # Our helper should still return a version string in that case.
    v = version("ls")
    assert v is not None


def test_host_info_has_os_and_arch():
    info = host_info()
    assert "os" in info
    assert "arch" in info
    assert "python" in info


def test_missing_install_hint_macos():
    hint = missing_install_hint("rg", "darwin")
    assert "brew" in hint.lower()


def test_missing_install_hint_debian():
    hint = missing_install_hint("rg", "debian")
    assert "apt" in hint.lower()


def test_missing_install_hint_fedora():
    hint = missing_install_hint("rg", "fedora")
    assert "dnf" in hint.lower()
