import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest

from eval import run as eval_run
from eval.metrics import ndcg_at_k, precision_at_k, recall_at_k
from eval.pool import load_split, pool_rankings, topup_pool
from eval.systems import TOKENIZER_MODE


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_metrics_hand_calculated():
    labels = {"a": 3, "b": 2, "c": 1, "d": 0, "e": 2}
    ranking = ["b", "d", "a", "c"]
    dcg = 3 + 7 / math.log2(4) + 1 / math.log2(5)
    ideal = 7 + 3 / math.log2(3) + 3 / math.log2(4) + 1 / math.log2(5)
    assert ndcg_at_k(ranking, labels, 10) == pytest.approx(dcg / ideal)
    assert precision_at_k(ranking, labels, 2) == pytest.approx(1 / 2)
    assert recall_at_k(ranking, labels, 2) == pytest.approx(1 / 3)
    assert precision_at_k(ranking, labels, 5) == pytest.approx(2 / 5)


def test_empty_relevance():
    assert ndcg_at_k(["a"], {}, 10) == 0
    assert recall_at_k(["a"], {}, 10) == 0


def test_locked_api_and_cli():
    with pytest.raises(PermissionError, match="--unlock-test"):
        load_split("test")
    p = subprocess.run([sys.executable, str(Path(__file__).with_name("run.py")), "--split", "test"], capture_output=True, text=True)
    assert p.returncode != 0 and "--unlock-test" in p.stderr
    profiles, _, _ = load_split("test", True)
    assert len(profiles) == 20


def test_pool():
    assert pool_rankings([["b", "a"], ["a", "c"]], 2) == ["a", "b", "c"]
    assert topup_pool(["a"], ["a", "c"], 2) == ["c"]


def test_vendor_parity_and_standalone_import(tmp_path):
    eval_dir = Path(__file__).resolve().parent
    repo_root = eval_dir.parent
    vendor_backend = eval_dir / "vendor" / "backend"
    real_backend = repo_root / "backend"

    for rel in ("app/ai/matching.py", "config/scoring.yaml", "config/skills.yaml"):
        if (real_backend / rel).exists():
            assert _sha256(real_backend / rel) == _sha256(vendor_backend / rel), f"Vendor drift detected: {rel}"

    snippet = (
        "from types import SimpleNamespace\n"
        "from app.ai import matching\n"
        "job = SimpleNamespace(skills=['Python', 'SQL'], min_years=1, location='Đà Nẵng', salary_million_vnd=15)\n"
        "res = matching.score({'skills': ['Python', 'postgres'], 'years': 2, 'location': 'Da Nang', 'salary_million_vnd': 15}, job, 0.7)\n"
        "assert isinstance(res['total'], int) and 0 <= res['total'] <= 100\n"
        "assert matching.profile_text({'skills': ['Python']})\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", snippet],
        cwd=str(tmp_path),
        env={**os.environ, "PYTHONPATH": str(vendor_backend)},
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Standalone vendor import failed:\n{proc.stderr}"


def test_tokenizer_mode_guard_and_benchmark_smoke(tmp_path, monkeypatch):
    assert TOKENIZER_MODE in ("underthesea", "regex_fallback")

    class FakeSystems:
        embedding_mode = "fake"
        tokenizer_mode = TOKENIZER_MODE
        backend_path = "fake"

        def __init__(self, *args, **kwargs):
            pass

    monkeypatch.setattr(eval_run, "Systems", FakeSystems)
    weights_file = tmp_path / "bad_weights.json"
    weights_file.write_text(json.dumps({
        "split": "dev",
        "accent_mode": "preserve",
        "embedding_mode": "fake",
        "tokenizer_mode": "mismatch_tokenizer",
        "weights": {"skills": 40, "semantic": 25, "experience": 15, "location": 10, "salary": 10},
    }), encoding="utf-8")
    with pytest.raises(SystemExit):
        eval_run.main(["--split", "dev", "--weights", str(weights_file)])

    bench = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("benchmark_retrieval.py")),
         "--mode", "in-memory", "--n-jobs", "200", "--n-queries", "10", "--warmup", "2", "--dims", "32"],
        capture_output=True,
        text=True,
    )
    assert bench.returncode == 0, bench.stderr
    payload = json.loads(bench.stdout)
    assert payload["n_jobs"] == 200 and payload["tokenizer_mode"] == TOKENIZER_MODE
    assert payload["latency"]["hybrid_bm25_dense_rrf"]["p95_ms"] >= 0
