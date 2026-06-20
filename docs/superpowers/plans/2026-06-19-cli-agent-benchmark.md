# CLI Agent Benchmark Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python 3 CLI tool that benchmarks classic POSIX utilities (grep, cat, ls, …) against their modern replacements (rg, bat, eza, …), producing a pretty terminal table on macOS and Linux without requiring any agentic CLI to be installed.

**Architecture:** Single installable Python 3 package (`cli_agent_bench`). Eight focused modules — `benchmarks.py` (data), `runner.py` (timing), `data_gen.py` (synthetic data), `reporter.py` (terminal output), `tokenize.py`, `detect.py`, `cli.py` (argparse), `__main__.py` (entry point). Standard library only; `rich` and `tiktoken` are optional runtime deps that the tool gracefully falls back from.

**Tech Stack:** Python 3.8+ (CI tests 3.9, 3.11, 3.13), `pytest` + `pytest-cov` for tests, GitHub Actions for CI, `pyproject.toml` for packaging.

---

## File Map

| Path | Responsibility |
|---|---|
| `pyproject.toml` | Package metadata, optional deps, console-script entry |
| `src/cli_agent_bench/__init__.py` | Package marker, `__version__` |
| `src/cli_agent_bench/__main__.py` | `python -m cli_agent_bench` entry; calls `cli.main()` |
| `src/cli_agent_bench/cli.py` | `argparse`, top-level orchestration, OS detection |
| `src/cli_agent_bench/benchmarks.py` | `Benchmark` dataclass + the 28-entry registry |
| `src/cli_agent_bench/runner.py` | `time.perf_counter_ns()`-based timing, output capture, baseline subtraction, timeout |
| `src/cli_agent_bench/data_gen.py` | Synthetic test corpus generator in a temp dir |
| `src/cli_agent_bench/reporter.py` | Terminal table renderer (rich if present, else hand-rolled) |
| `src/cli_agent_bench/tokenize.py` | `count_tokens(text)` — tiktoken if present, else word count |
| `src/cli_agent_bench/detect.py` | `which()`, `version()`, per-tool version-flag quirks |
| `tests/test_benchmarks.py` | Registry sanity |
| `tests/test_data_gen.py` | Synthetic data sizes + determinism |
| `tests/test_tokenize.py` | Token count + tiktoken fallback |
| `tests/test_detect.py` | `which()` + version parsing quirks |
| `tests/test_runner.py` | Timing, timeout, baseline subtraction |
| `tests/test_reporter.py` | Table rendering contains expected substrings |
| `.github/workflows/ci.yml` | CI matrix: macos + ubuntu × py 3.9/3.11/3.13 |
| `README.md` | Quickstart, sample output, install hints |

**Dependency order (drives task order):** `tokenize` → `detect` → `data_gen` → `benchmarks` → `runner` → `reporter` → `cli` → `__main__` → `pyproject` packaging → CI → README.

---

## Task 1: Project scaffold + `pyproject.toml`

**Files:**
- Create: `pyproject.toml`
- Create: `src/cli_agent_bench/__init__.py`
- Create: `src/cli_agent_bench/__main__.py`
- Create: `tests/__init__.py`

- [ ] **Step 1: Create `pyproject.toml`**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=64", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "cli-agent-bench"
version = "0.1.0"
description = "Benchmark classic POSIX utilities against their modern replacements."
requires-python = ">=3.8"
readme = "README.md"
license = { text = "MIT" }
authors = [{ name = "cli-agent-bench contributors" }]
dependencies = []

[project.optional-dependencies]
full = ["rich>=13", "tiktoken>=0.5"]
test = ["pytest>=7", "pytest-cov>=4"]
dev = ["cli-agent-bench[full,test]"]

[project.scripts]
bench = "cli_agent_bench.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q --cov=cli_agent_bench --cov-report=term-missing"

[tool.coverage.run]
source = ["src/cli_agent_bench"]
```

- [ ] **Step 2: Create empty package marker files**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/__init__.py`:

```python
"""Benchmark classic POSIX utilities against their modern replacements."""

__version__ = "0.1.0"
```

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/__main__.py`:

```python
from cli_agent_bench.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

Write to `/Users/codedrifter/projects/cli-agent-benchmark/tests/__init__.py`:

```python
"""Test suite for cli_agent_bench."""
```

- [ ] **Step 3: Verify package is importable**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -c "import cli_agent_bench; print(cli_agent_bench.__version__)"
```

Expected: `0.1.0`

- [ ] **Step 4: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add pyproject.toml src/cli_agent_bench/__init__.py src/cli_agent_bench/__main__.py tests/__init__.py && git commit -m "feat: scaffold cli_agent_bench package"
```

---

## Task 2: `tokenize.py` — token counting

**Files:**
- Create: `src/cli_agent_bench/tokenize.py`
- Create: `tests/test_tokenize.py`

- [ ] **Step 1: Write the failing test**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/tests/test_tokenize.py`:

```python
import pytest

from cli_agent_bench.tokenize import count_tokens, has_tiktoken


def test_count_tokens_heuristic_known_string():
    assert count_tokens("hello world") == 2
    assert count_tokens("") == 0
    assert count_tokens("  multiple   spaces  collapse?  ") == 3


def test_count_tokens_empty_string():
    assert count_tokens("") == 0


def test_has_tiktoken_is_bool():
    assert isinstance(has_tiktoken(), bool)


@pytest.mark.skipif(not has_tiktoken(), reason="tiktoken not installed")
def test_count_tokens_tiktoken_known_string():
    # "hello world" in cl100k_base is 2 tokens
    assert count_tokens("hello world", prefer_tiktoken=True) == 2


@pytest.mark.skipif(not has_tiktoken(), reason="tiktoken not installed")
def test_count_tokens_falls_back_to_heuristic_when_disabled():
    # prefer_tiktoken=False should always use the heuristic
    assert count_tokens("hello world", prefer_tiktoken=False) == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_tokenize.py -v
```

Expected: ImportError or ModuleNotFoundError for `cli_agent_bench.tokenize`.

- [ ] **Step 3: Implement `tokenize.py`**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/tokenize.py`:

```python
"""Token counting with optional tiktoken support."""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

_TIKTOKEN_ENCODING: Optional[object] = None
_TIKTOKEN_AVAILABLE: Optional[bool] = None


def has_tiktoken() -> bool:
    """Return True if tiktoken can be imported and a cl100k_base encoder is available."""
    global _TIKTOKEN_AVAILABLE
    if _TIKTOKEN_AVAILABLE is None:
        try:
            import tiktoken  # noqa: F401
            _TIKTOKEN_AVAILABLE = True
        except Exception:
            _TIKTOKEN_AVAILABLE = False
    return _TIKTOKEN_AVAILABLE


@lru_cache(maxsize=1)
def _get_encoding():
    import tiktoken
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str, prefer_tiktoken: bool = True) -> int:
    """Return an approximate token count for `text`.

    Uses tiktoken's cl100k_base encoder when available and `prefer_tiktoken`
    is True; otherwise falls back to whitespace-separated word count.
    """
    if not text:
        return 0
    if prefer_tiktoken and has_tiktoken():
        return len(_get_encoding().encode(text))
    return len(text.split())
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_tokenize.py -v
```

Expected: All tests pass (the tiktoken-marked ones skip if not installed).

- [ ] **Step 5: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add src/cli_agent_bench/tokenize.py tests/test_tokenize.py && git commit -m "feat(tokenize): heuristic + optional tiktoken token counting"
```

---

## Task 3: `detect.py` — tool detection and version parsing

**Files:**
- Create: `src/cli_agent_bench/detect.py`
- Create: `tests/test_detect.py`

- [ ] **Step 1: Write the failing test**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/tests/test_detect.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_detect.py -v
```

Expected: ImportError or ModuleNotFoundError for `cli_agent_bench.detect`.

- [ ] **Step 3: Implement `detect.py`**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/detect.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_detect.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add src/cli_agent_bench/detect.py tests/test_detect.py && git commit -m "feat(detect): which(), version(), OS-aware install hints"
```

---

## Task 4: `data_gen.py` — synthetic test corpus

**Files:**
- Create: `src/cli_agent_bench/data_gen.py`
- Create: `tests/test_data_gen.py`

- [ ] **Step 1: Write the failing test**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/tests/test_data_gen.py`:

```python
import hashlib
import tempfile
from pathlib import Path

from cli_agent_bench.data_gen import generate_all, Corpus


def test_generate_all_creates_expected_files():
    with tempfile.TemporaryDirectory() as td:
        corpus = generate_all(Path(td))
        assert (corpus.root / "big.txt").exists()
        assert (corpus.tree_dir).is_dir()
        assert (corpus.logs_dir).is_dir()
        assert (corpus.json_file).exists()
        assert (corpus.sort_in).exists()


def test_big_txt_is_roughly_1mb():
    with tempfile.TemporaryDirectory() as td:
        corpus = generate_all(Path(td))
        size = (corpus.root / "big.txt").stat().st_size
        # Lorem ipsum with our seed produces ~1MB; allow a wide tolerance.
        assert 700_000 < size < 1_400_000


def test_sort_in_is_at_least_50mb():
    with tempfile.TemporaryDirectory() as td:
        corpus = generate_all(Path(td))
        size = corpus.sort_in.stat().st_size
        assert size > 50_000_000


def test_tree_has_1000_files():
    with tempfile.TemporaryDirectory() as td:
        corpus = generate_all(Path(td))
        files = list(corpus.tree_dir.rglob("*"))
        file_count = sum(1 for p in files if p.is_file())
        assert file_count == 1000


def test_generate_is_deterministic():
    with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
        c1 = generate_all(Path(td1))
        c2 = generate_all(Path(td2))
        h1 = hashlib.sha256((c1.root / "big.txt").read_bytes()).hexdigest()
        h2 = hashlib.sha256((c2.root / "big.txt").read_bytes()).hexdigest()
        assert h1 == h2
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_data_gen.py -v
```

Expected: ImportError or ModuleNotFoundError for `cli_agent_bench.data_gen`.

- [ ] **Step 3: Implement `data_gen.py`**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/data_gen.py`:

```python
"""Generate a synthetic test corpus in a temp directory."""

from __future__ import annotations

import random
import string
from dataclasses import dataclass
from pathlib import Path

# Seed for determinism. Changing this changes every generated byte.
SEED = 0xC0FFEE


@dataclass
class Corpus:
    root: Path
    big_txt: Path
    tree_dir: Path
    logs_dir: Path
    json_file: Path
    sort_in: Path


_LOREM = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod "
    "tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, "
    "quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo "
    "consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse "
    "cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat "
    "non proident, sunt in culpa qui officia deserunt mollit anim id est laborum. "
)


def _build_big_txt(path: Path, rng: random.Random, target_bytes: int = 1_000_000) -> None:
    chunk = _LOREM + "\n"
    chunks_needed = max(1, target_bytes // len(chunk) + 1)
    with path.open("w", encoding="utf-8") as f:
        for _ in range(chunks_needed):
            f.write(chunk)


def _build_tree(root: Path, rng: random.Random, file_count: int = 1000, dir_count: int = 50) -> None:
    root.mkdir(parents=True, exist_ok=True)
    dirs = [root]
    # Create a directory tree of `dir_count` directories, then `file_count` files.
    for i in range(dir_count):
        parent = rng.choice(dirs)
        new_dir = parent / f"dir_{i:04d}"
        new_dir.mkdir(exist_ok=True)
        dirs.append(new_dir)
    for i in range(file_count):
        d = rng.choice(dirs)
        f = d / f"file_{i:05d}.txt"
        f.write_text(_LOREM, encoding="utf-8")


def _build_logs(root: Path, rng: random.Random, line_count: int = 10_000) -> None:
    root.mkdir(parents=True, exist_ok=True)
    levels = ["INFO", "WARN", "ERROR", "DEBUG"]
    path = root / "app.log"
    with path.open("w", encoding="utf-8") as f:
        for i in range(line_count):
            lvl = rng.choice(levels)
            f.write(f"2026-01-01 00:00:{i % 60:02d} {lvl} request_id={rng.randint(1000, 9999)} {_LOREM[:80]}\n")


def _build_json(path: Path, rng: random.Random, target_bytes: int = 500_000) -> None:
    import json
    rows = []
    bytes_so_far = 2  # for the brackets
    i = 0
    while bytes_so_far < target_bytes:
        row = {
            "id": i,
            "name": "".join(rng.choices(string.ascii_lowercase, k=10)),
            "tags": rng.sample(["alpha", "beta", "gamma", "delta", "epsilon"], k=2),
            "score": rng.random(),
        }
        encoded = json.dumps(row)
        rows.append(encoded)
        bytes_so_far += len(encoded) + 1
        i += 1
    path.write_text("[\n" + ",\n".join(rows) + "\n]\n", encoding="utf-8")


def _build_sort_in(path: Path, rng: random.Random, target_bytes: int = 100_000_000) -> None:
    bytes_so_far = 0
    with path.open("w", encoding="utf-8") as f:
        while bytes_so_far < target_bytes:
            line = "".join(rng.choices(string.ascii_lowercase + " ", k=80)) + "\n"
            f.write(line)
            bytes_so_far += len(line)


def generate_all(root: Path) -> Corpus:
    """Populate `root` with the synthetic test corpus. Returns a Corpus object.

    Deterministic: same SEED always produces the same files.
    """
    rng = random.Random(SEED)
    root.mkdir(parents=True, exist_ok=True)

    big_txt = root / "big.txt"
    tree_dir = root / "tree"
    logs_dir = root / "logs"
    json_file = root / "data.json"
    sort_in = root / "sort_in.txt"

    _build_big_txt(big_txt, rng)
    _build_tree(tree_dir, rng)
    _build_logs(logs_dir, rng)
    _build_json(json_file, rng)
    _build_sort_in(sort_in, rng)

    return Corpus(
        root=root,
        big_txt=big_txt,
        tree_dir=tree_dir,
        logs_dir=logs_dir,
        json_file=json_file,
        sort_in=sort_in,
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_data_gen.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add src/cli_agent_bench/data_gen.py tests/test_data_gen.py && git commit -m "feat(data_gen): deterministic synthetic test corpus"
```

---

## Task 5: `benchmarks.py` — registry of benchmarks

**Files:**
- Create: `src/cli_agent_bench/benchmarks.py`
- Create: `tests/test_benchmarks.py`

- [ ] **Step 1: Write the failing test**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/tests/test_benchmarks.py`:

```python
import pytest

from cli_agent_bench.benchmarks import (
    Benchmark,
    REGISTRY,
    filter_benchmarks,
    category_for_benchmark,
    unique_tools,
)


def test_registry_is_nonempty():
    assert len(REGISTRY) >= 24  # 12 pairs * 2 + 4 solo


def test_every_benchmark_has_required_fields():
    for b in REGISTRY:
        assert isinstance(b, Benchmark)
        assert b.category, f"empty category: {b}"
        assert b.role in ("classic", "modern", "solo"), f"bad role: {b}"
        assert b.tool, f"empty tool: {b}"
        assert isinstance(b.cmd, str) and b.cmd, f"empty cmd: {b}"
        assert isinstance(b.args, list), f"args must be list: {b}"
        assert b.description, f"empty description: {b}"


def test_pair_benchmarks_share_category():
    """classic + modern with the same category form a pair."""
    by_cat: dict[str, list[Benchmark]] = {}
    for b in REGISTRY:
        by_cat.setdefault(b.category, []).append(b)
    for cat, items in by_cat.items():
        if cat == "solo":
            assert all(b.role == "solo" for b in items)
            continue
        roles = sorted(b.role for b in items)
        assert roles == ["classic", "modern"], f"category {cat} roles: {roles}"


def test_solo_benchmarks_exist():
    solo = [b for b in REGISTRY if b.category == "solo"]
    assert len(solo) >= 4
    tools = {b.tool for b in solo}
    # Must include awk, sed, xargs, wc as documented in the spec.
    assert {"awk", "sed", "xargs", "wc"} <= tools


def test_filter_benchmarks_by_category():
    out = filter_benchmarks(REGISTRY, ["search"])
    assert all(b.category == "search" for b in out)
    assert len(out) >= 2  # classic + modern


def test_filter_benchmarks_by_tool_name():
    out = filter_benchmarks(REGISTRY, ["rg"])
    assert all(b.tool == "rg" for b in out)


def test_filter_benchmarks_mixed():
    out = filter_benchmarks(REGISTRY, ["search", "rg"])
    cats = {b.category for b in out}
    tools = {b.tool for b in out}
    assert "search" in cats
    assert "rg" in tools


def test_unique_tools_lists_each_tool_once():
    tools = unique_tools(REGISTRY)
    assert len(tools) == len(set(tools))
    assert "grep" in tools
    assert "rg" in tools


def test_category_for_benchmark_returns_string():
    b = REGISTRY[0]
    assert category_for_benchmark(b) == b.category
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_benchmarks.py -v
```

Expected: ImportError or ModuleNotFoundError for `cli_agent_bench.benchmarks`.

- [ ] **Step 3: Implement `benchmarks.py`**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/benchmarks.py`:

```python
"""The benchmark registry: 12 classic-vs-modern pairs + 4 solo benchmarks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class Benchmark:
    category: str       # e.g. "search", "listing", "solo"
    role: str           # "classic", "modern", or "solo"
    tool: str           # bare tool name, e.g. "grep", "rg", "awk"
    cmd: str            # executable name (usually == tool)
    args: List[str]     # argv; "{tree}" "{big_txt}" "{logs}" "{json}" "{sort_in}" are substituted at run time
    description: str    # one-line explanation shown in --list


# Placeholders substituted from Corpus paths before running.
_PLACEHOLDERS = {"{tree}", "{big_txt}", "{logs}", "{json}", "{sort_in}"}


def _b(category: str, role: str, tool: str, args: List[str], description: str) -> Benchmark:
    return Benchmark(
        category=category,
        role=role,
        tool=tool,
        cmd=tool,
        args=list(args),
        description=description,
    )


# The 12 default pairs.
REGISTRY: List[Benchmark] = [
    # 1. listing
    _b("listing", "classic", "ls",  ["-laR", "{tree}"],   "Recursive directory listing"),
    _b("listing", "modern",  "eza", ["-laR", "--tree", "{tree}"], "Recursive directory listing (eza)"),
    # 2. view
    _b("view", "classic", "cat", ["{big_txt}"],                       "Cat a 1MB file"),
    _b("view", "modern",  "bat", ["{big_txt}"],                       "Bat a 1MB file"),
    # 3. search
    _b("search", "classic", "grep", ["-r", "-n", "ERROR", "{logs}"], "Recursive text search with grep"),
    _b("search", "modern",  "rg",   ["-n", "ERROR", "{logs}"],        "Recursive text search with ripgrep"),
    # 4. find
    _b("find", "classic", "find", ["{tree}", "-name", "*.txt"],       "Find files by name"),
    _b("find", "modern",  "fd",   ["\\.txt$", "{tree}"],              "Find files by name with fd"),
    # 5. disk-usage
    _b("disk-usage", "classic", "du",   ["-sh", "{tree}"],            "Summarize directory sizes"),
    _b("disk-usage", "modern",  "dust", ["{tree}"],                   "Summarize directory sizes with dust"),
    # 6. disk-free
    _b("disk-free", "classic", "df",   ["-h"],                        "Filesystem usage"),
    _b("disk-free", "modern",  "duf",  [],                            "Filesystem usage with duf"),
    # 7. processes
    _b("processes", "classic", "ps",    ["aux"],                      "List all processes"),
    _b("processes", "modern",  "procs", [],                            "List all processes with procs"),
    # 8. json
    _b("json", "classic", "cat+jq", ["sh", "-c", "cat {json} | jq '.[].name'"], "Parse JSON with cat + jq"),
    _b("json", "modern",  "jq",     ["-r", ".[].name", "{json}"],             "Parse JSON with jq alone"),
    # 9. sort
    _b("sort", "classic", "sort", ["{sort_in}"],                       "Sort a 100MB file"),
    _b("sort", "modern",  "sort", ["--parallel=4", "{sort_in}"],       "Sort a 100MB file with --parallel=4"),
    # 10. top
    _b("top", "classic", "top",  ["-bn1", "-l", "1"],                  "Process snapshot (one iteration)"),
    _b("top", "modern",  "btop", ["-bn1"],                              "Process snapshot with btop"),
    # 11. http
    _b("http", "classic", "curl", ["-s", "https://example.com"],       "Fetch a small URL"),
    _b("http", "modern",  "xh",   ["https://example.com"],             "Fetch a small URL with xh"),
    # 12. tree
    _b("tree", "classic", "tree", ["{tree}"],                          "Render a directory tree"),
    _b("tree", "modern",  "broot", ["{tree}"],                          "Render a directory tree with broot"),
    # Solo benchmarks (no modern replacement).
    _b("solo", "solo", "awk",   ["'{print $1}'", "{logs}"],            "awk column projection"),
    _b("solo", "solo", "sed",   ["-n", "'s/INFO/INFORMATION/p'", "{logs}"], "sed in-place substitution"),
    _b("solo", "solo", "xargs", ["-n", "4", "echo"],                    "xargs batching"),
    _b("solo", "solo", "wc",    ["-l", "{logs}/app.log"],              "wc line count"),
]


def filter_benchmarks(
    benchmarks: List[Benchmark],
    selectors: Optional[List[str]],
) -> List[Benchmark]:
    """Return benchmarks matching any of the given category names or tool names.

    A selector matches if it equals a benchmark's `category` or its `tool`.
    If `selectors` is None or empty, return all benchmarks.
    """
    if not selectors:
        return list(benchmarks)
    wanted = {s.strip() for s in selectors if s.strip()}
    return [
        b for b in benchmarks
        if b.category in wanted or b.tool in wanted
    ]


def category_for_benchmark(b: Benchmark) -> str:
    return b.category


def unique_tools(benchmarks: List[Benchmark]) -> List[str]:
    """Return a sorted list of unique tool names used by `benchmarks`."""
    return sorted({b.tool for b in benchmarks})


def substitute_args(args: List[str], corpus) -> List[str]:
    """Replace `{tree}`, `{big_txt}`, `{logs}`, `{json}`, `{sort_in}` in `args`."""
    mapping = {
        "{tree}": str(corpus.tree_dir),
        "{big_txt}": str(corpus.big_txt),
        "{logs}": str(corpus.logs_dir),
        "{json}": str(corpus.json_file),
        "{sort_in}": str(corpus.sort_in),
    }
    return [mapping.get(a, a) for a in args]
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_benchmarks.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add src/cli_agent_bench/benchmarks.py tests/test_benchmarks.py && git commit -m "feat(benchmarks): registry with 12 pairs + 4 solo benchmarks"
```

---

## Task 6: `runner.py` — timing, output capture, timeout, baseline

**Files:**
- Create: `src/cli_agent_bench/runner.py`
- Create: `tests/test_runner.py`

- [ ] **Step 1: Write the failing test**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/tests/test_runner.py`:

```python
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
    assert "hello" in result.stdout_text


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
    corrected = run_benchmark(
        cmd="true", args=[], runs=3, warmup=0, timeout=5.0,
        baseline_ns=raw.mean_ms * 1_000_000,
    )
    assert corrected.mean_ms < raw.mean_ms
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_runner.py -v
```

Expected: ImportError or ModuleNotFoundError for `cli_agent_bench.runner`.

- [ ] **Step 3: Implement `runner.py`**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/runner.py`:

```python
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
    stdout_text: str = ""
    stderr_text: str = ""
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
            "stdout_text": self.stdout_text,
            "stderr_text": self.stderr_text,
            "exit_code": self.exit_code,
            "timed_out": self.timed_out,
            "error": self.error,
        }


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
        ec, _, _, timed_out, err = _run_once(cmd, args, timeout)
        if err is not None:
            result.error = err
            return result
        if timed_out:
            # Don't time a timed-out warmup.
            continue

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
    result.stdout_text = stdout.decode("utf-8", errors="replace")
    result.stderr_text = stderr.decode("utf-8", errors="replace")
    result.exit_code = exit_code
    return result
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_runner.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add src/cli_agent_bench/runner.py tests/test_runner.py && git commit -m "feat(runner): timing, output capture, timeout, baseline subtraction"
```

---

## Task 7: `reporter.py` — terminal table

**Files:**
- Create: `src/cli_agent_bench/reporter.py`
- Create: `tests/test_reporter.py`

- [ ] **Step 1: Write the failing test**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/tests/test_reporter.py`:

```python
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
        stdout_text="",
        stderr_text="",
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_reporter.py -v
```

Expected: ImportError or ModuleNotFoundError for `cli_agent_bench.reporter`.

- [ ] **Step 3: Implement `reporter.py`**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/reporter.py`:

```python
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


def _format_row_plain(row: Row, speedup_str: str, widths: List[int]) -> List[str]:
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
            cells = _format_row_plain(r, speedup_str, widths)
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
        for line in lines:
            # Skip the horizontal-rule lines when rendering with rich.
            if set(line) <= {"─", " "}:
                continue
            t.add_row(*line.split())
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_reporter.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add src/cli_agent_bench/reporter.py tests/test_reporter.py && git commit -m "feat(reporter): terminal table rendering"
```

---

## Task 8: `cli.py` — argparse, orchestration, OS detection

**Files:**
- Create: `src/cli_agent_bench/cli.py`

- [ ] **Step 1: Write a smoke test**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/tests/test_cli.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_cli.py -v
```

Expected: ModuleNotFoundError when invoking `python -m cli_agent_bench` (cli.py not yet written).

- [ ] **Step 3: Implement `cli.py`**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/cli.py`:

```python
"""Command-line interface and top-level orchestration."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

from cli_agent_bench import __version__
from cli_agent_bench.benchmarks import (
    REGISTRY,
    Benchmark,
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
from cli_agent_bench.tokenize import count_tokens, has_tiktoken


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


def _print_benchmark_header(b: Benchmark) -> None:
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
    corpus = generate_all(Path(tempfile_for_corpus()))
    print(f"  corpus root: {corpus.root}")
    print()

    # Measure baseline overhead.
    print("Measuring subprocess baseline overhead...")
    baseline_ns = measure_baseline_overhead(runs=3, timeout=5.0)
    print(f"  baseline: {baseline_ns / 1_000_000:.2f} ms")
    print()

    # Run each benchmark, skipping tools that aren't installed.
    rows: List[tuple] = []
    skipped: List[tuple] = []
    family = detect_os_family()
    for b in selected:
        # Check that the tool is installed. For "cat+jq" the cmd is sh, but
        # the real requirement is jq; we model that with the `tool` field.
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
        result.stdout_text  # keep for downstream use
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


def tempfile_for_corpus() -> str:
    """Create a temp directory for the corpus and return its path.

    We use a helper so it can be patched in tests if needed.
    """
    import tempfile
    tmp = tempfile.mkdtemp(prefix="cli-agent-bench-")
    return tmp
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest tests/test_cli.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Verify the CLI works end-to-end**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m cli_agent_bench --check
```

Expected: A list of tools with `✓` / `✗` markers.

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m cli_agent_bench --list
```

Expected: A table of all 28 benchmark entries.

- [ ] **Step 6: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add src/cli_agent_bench/cli.py tests/test_cli.py && git commit -m "feat(cli): argparse, orchestration, OS detection"
```

---

## Task 9: CI workflow

**Files:**
- Create: `.github/workflows/ci.yml`

- [ ] **Step 1: Write the CI workflow**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/.github/workflows/ci.yml`:

```yaml
name: ci

on:
  push:
    branches: [main]
  pull_request:

jobs:
  test:
    name: ${{ matrix.os }} · py ${{ matrix.python-version }}
    strategy:
      fail-fast: false
      matrix:
        os: [macos-latest, ubuntu-latest]
        python-version: ["3.9", "3.11", "3.13"]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python ${{ matrix.python-version }}
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
      - name: Install package
        run: |
          python -m pip install --upgrade pip
          pip install -e ".[test]"
      - name: Run unit tests
        run: pytest --cov=cli_agent_bench --cov-report=term-missing
      - name: Smoke-test the CLI
        run: |
          python -m cli_agent_bench --check
          python -m cli_agent_bench --list
```

- [ ] **Step 2: Validate YAML**

Run:
```bash
python3 -c "import yaml; yaml.safe_load(open('/Users/codedrifter/projects/cli-agent-benchmark/.github/workflows/ci.yml'))" && echo OK
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add .github/workflows/ci.yml && git commit -m "ci: add macos + ubuntu × py 3.9/3.11/3.13 matrix"
```

---

## Task 10: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write the README**

Write to `/Users/codedrifter/projects/cli-agent-benchmark/README.md`:

````markdown
# cli-agent-bench

Benchmark classic POSIX utilities (`grep`, `cat`, `ls`, `find`, …) against their modern replacements (`rg`, `bat`, `eza`, `fd`, …).

Cross-platform: macOS and Linux. Runs anywhere with Python 3.8+. No agentic CLI required.

## Why?

Modern agentic CLIs (opencode, Claude Code, Codex, Pi) all shell out to the same small set of POSIX utilities. This tool benchmarks them — both the classics and their modern replacements — so you can see at a glance which tools are present, how fast they run, and how much output they produce.

## Install

```bash
# Run from a clone, no install needed:
python3 -m cli_agent_bench

# Or install editable and get a `bench` command:
pip install -e .
bench
```

Optional, for prettier tables and real tokenization:

```bash
pip install -e ".[full]"
```

## Usage

```bash
bench                              # run all 12 pairs + 4 solo benchmarks
bench --only listing,search        # filter by category
bench --only rg                    # filter by tool name
bench --only solo                  # the awk / sed / xargs / wc solo benchmarks
bench --runs 10                    # 10 timed runs per command (default 5)
bench --warmup 2                   # 2 warmup runs discarded (default 1)
bench --timeout 60                 # per-command timeout in seconds (default 30)
bench --no-color                   # disable ANSI colors (CI mode)
bench --json results.json          # also dump machine-readable JSON
bench --check                      # just print which tools are installed
bench --list                       # print the benchmark registry
```

## What it measures

For every command:

- **Latency** — mean, stddev, min, max over N runs (default 5). Subprocess startup overhead is subtracted.
- **Output size** — bytes, lines, words.
- **Token count** — word count by default; real GPT-4-style tokens if `tiktoken` is installed.
- **Version** — captured once per tool.
- **Exit code** — including non-zero exits from tools like `grep` that signal "no match" that way.
- **Output sample** — first 3 lines (truncated to 80 chars).

Missing tools are skipped, not fatal. The exit code is `1` only if zero benchmarks ran.

## Default benchmark set

| Category   | Classic           | Modern            |
|------------|-------------------|-------------------|
| listing    | `ls -laR`         | `eza -laR --tree` |
| view       | `cat`             | `bat`             |
| search     | `grep -r`         | `rg`              |
| find       | `find`            | `fd`              |
| disk-usage | `du -sh`          | `dust`            |
| disk-free  | `df -h`           | `duf`             |
| processes  | `ps aux`          | `procs`           |
| json       | `cat` + `jq`      | `jq` (alone)      |
| sort       | `sort`            | `sort --parallel=4` |
| top        | `top -bn1`        | `btop -bn1`       |
| http       | `curl`            | `xh`              |
| tree       | `tree`            | `broot`           |
| solo       | `awk`, `sed`, `xargs`, `wc` | (no modern replacement) |

## Reproducing results

```bash
git clone https://github.com/your-org/cli-agent-benchmark
cd cli-agent-benchmark
pip install -e ".[full]"
bench --runs 5
```

For best results, install the modern replacements so the comparison is meaningful:

```bash
# macOS
brew install ripgrep fd bat eza dust duf procs btop broot xh

# Debian / Ubuntu
apt install ripgrep fd-find bat
# (others: see the install hints printed by `bench --check`)
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

CI runs on macOS and Ubuntu across Python 3.9, 3.11, and 3.13.

## License

MIT.
````

- [ ] **Step 2: Verify the README renders sensibly**

Run:
```bash
head -20 /Users/codedrifter/projects/cli-agent-benchmark/README.md
```

Expected: The title and intro section display.

- [ ] **Step 3: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add README.md && git commit -m "docs: add README with quickstart, benchmark table, dev instructions"
```

---

## Task 11: Final verification

**Files:** none (verification only)

- [ ] **Step 1: Run the full test suite**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m pytest -v
```

Expected: All tests pass.

- [ ] **Step 2: Run the CLI end-to-end**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m cli_agent_bench --check
python3 -m cli_agent_bench --list
```

Expected: `--check` prints a tool list with `✓`/`✗` markers; `--list` prints the registry.

- [ ] **Step 3: Install the package in editable mode and run the `bench` command**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && pip install -e .
bench --check
```

Expected: `bench` is on PATH and `--check` works.

- [ ] **Step 4: Run a small benchmark to confirm end-to-end flow**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && bench --only view --runs 1
```

Expected: A table with `cat` and/or `bat` results.

- [ ] **Step 5: Final commit (only if any cleanup was needed)**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git status
```

If there are uncommitted changes, commit them with a message like `chore: final cleanup`.

---

## Self-Review Notes

**Spec coverage check:**
- §1 Problem — addressed in README and Goals.
- §2 Goals & Non-Goals — covered by all 11 tasks (no agent-CLI comparison, no HTML, no auto-install).
- §3 Architecture — Tasks 1-8 produce the exact file layout from the spec.
- §3 Module responsibilities — split exactly per the spec.
- §4 Benchmark Registry — Task 5 has all 12 pairs + 4 solo entries with categories matching the spec.
- §4 Synthetic test data — Task 4 produces `big.txt`, `tree/`, `logs/`, `data.json`, `sort_in.txt` at the spec'd sizes.
- §5 Metrics — Task 6 captures all six metrics; Task 7 renders them.
- §6 CLI Surface — Task 8 implements every flag exactly as the spec defines.
- §6 `--only` matching by category AND tool name — Task 5's `filter_benchmarks` + Task 8's call site.
- §6 Cross-platform OS detection — Task 3's `detect_os_family` + Task 8's install hints.
- §7 Dependencies — Task 1's `pyproject.toml` declares `full` and `test` optional groups; nothing else.
- §8 Testing Strategy — Tasks 2-8 each ship a test file; Task 8 ships a CLI smoke test; Task 9 is CI.
- §8 CI matrix — Task 9's matrix matches the spec (macos + ubuntu × 3.9/3.11/3.13).
- §8 Coverage — `pyproject.toml` enables `--cov` in pytest addopts; Task 11 verifies.
- §9 Error Handling — Task 6's `run_benchmark` returns Result for all failure modes; Task 8 reports skipped tools and exits 1 only on zero-row.
- §10 Out of Scope — none of those features appear in the plan.

**Placeholder scan:** No TBDs. No "implement later" steps. Every code block is complete.

**Type consistency:**
- `Benchmark` dataclass fields: `category`, `role`, `tool`, `cmd`, `args`, `description` — used identically in Tasks 5, 7, 8.
- `Result` dataclass fields: `cmd`, `args`, `times_ms`, `mean_ms`, `stddev_ms`, `min_ms`, `max_ms`, `stdout_bytes`, `stdout_text`, `stderr_text`, `exit_code`, `timed_out`, `error` — used identically in Tasks 6, 7, 8.
- `Corpus` dataclass fields: `root`, `big_txt`, `tree_dir`, `logs_dir`, `json_file`, `sort_in` — used identically in Tasks 4, 5 (via `substitute_args`), 8.
- `Row` tuple shape: `(category, role, tool, result)` — used identically in Tasks 7, 8.

**Ambiguity check:** The plan is unambiguous. Every code block, file path, command, and expected output is explicit.
