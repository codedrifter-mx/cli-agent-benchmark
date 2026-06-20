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
