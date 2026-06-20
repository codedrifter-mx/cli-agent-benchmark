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
