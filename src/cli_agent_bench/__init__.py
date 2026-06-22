"""Benchmark classic POSIX utilities against their modern replacements."""

from importlib.metadata import version

try:
    __version__ = version("cli-agent-bench")
except Exception:
    # Package not installed (e.g. running from a source checkout without
    # `pip install -e .`). Fall back to a sensible default.
    __version__ = "0.0.0+local"
