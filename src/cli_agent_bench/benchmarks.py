"""The benchmark registry: 12 classic-vs-modern pairs + 4 solo benchmarks."""

from __future__ import annotations

from dataclasses import dataclass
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
