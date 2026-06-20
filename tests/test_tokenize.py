import pytest

from cli_agent_bench.tokenize import count_tokens, has_tiktoken


def test_count_tokens_heuristic_known_string():
    # Explicitly request the heuristic (don't use tiktoken even if installed).
    assert count_tokens("hello world", prefer_tiktoken=False) == 2
    assert count_tokens("", prefer_tiktoken=False) == 0
    assert count_tokens("  multiple   spaces  collapse?  ", prefer_tiktoken=False) == 3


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
