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
        assert 1_000_000 <= size <= 1_001_000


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

        # Hash all five files. big.txt doesn't use rng but we include it for
        # completeness; the others do, and they are what would break first
        # if determinism regressed.
        for p in [c1.big_txt, c1.logs_dir / "app.log", c1.json_file, c1.sort_in]:
            h1 = hashlib.sha256(p.read_bytes()).hexdigest()
            h2 = hashlib.sha256(_corresponding(c2, p, c1).read_bytes()).hexdigest()
            assert h1 == h2, f"non-deterministic output for {p.name}"

        # Tree: same number of files at the same relative paths.
        files1 = sorted(p.relative_to(c1.tree_dir) for p in c1.tree_dir.rglob("*.txt"))
        files2 = sorted(p.relative_to(c2.tree_dir) for p in c2.tree_dir.rglob("*.txt"))
        assert files1 == files2
        assert len(files1) == 1000


def _corresponding(c2: "Corpus", p_in_c1: Path, c1: "Corpus") -> Path:
    """Given a path under c1, return the equivalent path under c2."""
    rel = p_in_c1.relative_to(c1.root)
    return c2.root / rel
