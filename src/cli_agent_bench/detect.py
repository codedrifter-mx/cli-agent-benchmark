"""Detect which tools are installed and sniff their versions."""

from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path
from typing import Optional

# Tools that don't accept `--version` (or do something weird with it).
# Maps tool name -> list of CLI args to ask for its version, in preference order.
_VERSION_FLAGS: dict[str, list[list[str]]] = {
    "ls": [["-v"]],                            # macOS BSD ls writes to stderr, exits 1
    "awk": [["-W", "version"], ["--version"]], # Some awks differ
}

_DEFAULT_VERSION_FLAGS: list[list[str]] = [["--version"], ["-V"]]


def which(tool: str) -> Optional[Path]:
    """Return the resolved path to `tool` on PATH, or None if not found."""
    resolved = shutil.which(tool)
    return Path(resolved) if resolved else None


def _read_version_output(cmd: list[str], timeout: float = 5.0) -> str:
    """Run `cmd` and return the first non-empty line of combined output."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""
    out = (proc.stdout or "") + (proc.stderr or "")
    for line in out.splitlines():
        line = line.strip()
        if line:
            return line
    return ""


def version(tool: str) -> Optional[str]:
    """Return a short version string for `tool`, or None if not found."""
    if which(tool) is None:
        return None
    flag_lists = _VERSION_FLAGS.get(tool, _DEFAULT_VERSION_FLAGS)
    for flags in flag_lists:
        text = _read_version_output([tool, *flags])
        if text:
            return text
    return None


def host_info() -> dict[str, str]:
    """Return a dict describing the host: os, arch, python."""
    return {
        "os": platform.platform(terse=True),
        "arch": platform.machine(),
        "python": platform.python_version(),
    }


# Install hints by (tool, os_family) -> shell command fragment.
_INSTALL_HINTS: dict[str, dict[str, str]] = {
    "rg":      {"darwin": "brew install ripgrep",     "debian": "apt install ripgrep",   "fedora": "dnf install ripgrep",   "arch": "pacman -S ripgrep"},
    "bat":     {"darwin": "brew install bat",          "debian": "apt install bat",       "fedora": "dnf install bat",        "arch": "pacman -S bat"},
    "eza":     {"darwin": "brew install eza",          "debian": "apt install eza",       "fedora": "dnf install eza",        "arch": "pacman -S eza"},
    "fd":      {"darwin": "brew install fd",           "debian": "apt install fd-find",   "fedora": "dnf install fd-find",    "arch": "pacman -S fd"},
    "dust":    {"darwin": "brew install dust",         "debian": "cargo install du-dust", "fedora": "cargo install du-dust",  "arch": "pacman -S dust"},
    "duf":     {"darwin": "brew install duf",          "debian": "apt install duf",      "fedora": "dnf install duf",        "arch": "pacman -S duf"},
    "procs":   {"darwin": "brew install procs",        "debian": "apt install procs",     "fedora": "dnf install procs",      "arch": "pacman -S procs"},
    "btop":    {"darwin": "brew install btop",         "debian": "apt install btop",      "fedora": "dnf install btop",       "arch": "pacman -S btop"},
    "broot":   {"darwin": "brew install broot",        "debian": "apt install broot",     "fedora": "dnf install broot",      "arch": "pacman -S broot"},
    "xh":      {"darwin": "brew install xh",           "debian": "apt install xh",        "fedora": "dnf install xh",         "arch": "pacman -S xh"},
    "tldr":    {"darwin": "brew install tldr",         "debian": "apt install tldr",      "fedora": "dnf install tldr",       "arch": "pacman -S tldr"},
}


def detect_os_family() -> str:
    """Best-effort detection of the OS family as a key for _INSTALL_HINTS."""
    sysname = platform.system().lower()
    if sysname == "darwin":
        return "darwin"
    if sysname == "linux":
        try:
            with open("/etc/os-release", "r", encoding="utf-8") as f:
                data = f.read().lower()
        except OSError:
            return "linux"
        if "id=debian" in data or "id=ubuntu" in data or "id_like=debian" in data:
            return "debian"
        if "id=fedora" in data or "id=rhel" in data or "id_like=" in data and "fedora" in data:
            return "fedora"
        if "id=arch" in data:
            return "arch"
    return sysname or "unknown"


def missing_install_hint(tool: str, os_family: Optional[str] = None) -> str:
    """Return a shell command suggestion for installing `tool`, or empty string."""
    family = os_family or detect_os_family()
    hints = _INSTALL_HINTS.get(tool, {})
    if family in hints:
        return hints[family]
    return ""
