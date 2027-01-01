"""Offline rankers. Real backend preferred; included matching snapshot is a standalone fallback."""
import copy
import importlib
import os
import re
import sys
import unicodedata
from pathlib import Path
from types import SimpleNamespace

from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:
    from underthesea import word_tokenize

    TOKENIZER_MODE = "underthesea"
except ImportError:
    TOKENIZER_MODE = "regex_fallback"

    def word_tokenize(text: str, format: str = ""):
        toks = re.findall(r"\w+", text.lower())
        return " ".join(toks) if format == "text" else toks


ROOT = Path(__file__).resolve().parent
COMPONENTS = ("skills", "semantic", "experience", "location", "salary")


def backend_module():
    backend = ROOT.parent / "backend"
    if not (backend / "app/ai/matching.py").exists():
        backend = ROOT / "vendor/backend"
    backend_str = str(backend)
    if backend_str not in sys.path:
        sys.path.insert(0, backend_str)
    try:
        return importlib.import_module("app.ai.matching"), backend_str
    except Exception as e:
        raise RuntimeError(f"Cannot import backend matching from {backend}; install backend dependencies: {e}") from e


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower().replace("đ", "d")) if unicodedata.category(c) != "Mn")


def tokens(text, accent_mode):
    text = text.lower()
    if accent_mode == "strip":
        text = strip_accents(text)
    return [x for x in word_tokenize(text, format="text").split() if re.search(r"\w", x)]


def query_text(p):
    return " ".join(p.get("education", []) + p.get("skills", []) + p.get("experience", []))


def job_text(j):
    return " ".join([j["title"], j["description"], *j["skills"]])


def order(ids, scores):
    return sorted(ids, key=lambda j: (-float(scores[j]), j))


def rrf(rankings, k=60):
    result = {}
    for rank in rankings:
        for i, j in enumerate(rank, 1):
            result[j] = result.get(j, 0) + 1 / (k + i)
    return order(result, result)


class Systems:
    def __init__(self, jobs, profiles, accent_mode="preserve", weights=None):
        self.jobs = jobs
        self.ids = [j["id"] for j in jobs]
        self.matching, self.backend_path = backend_module()
        self.weights = weights
        self.accent_mode = accent_mode
        self.tokenizer_mode = TOKENIZER_MODE
        docs = [job_text(j) for j in jobs]
        self.tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit(docs)
        self.tfidf_docs = self.tfidf.transform(docs)
        self.bm = BM25Okapi([tokens(t, accent_mode) for t in docs])
        # Hugging Face offline mode is enforced even if a library version ignores local_files_only.
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        self.e5 = None
        try:
            from sentence_transformers import SentenceTransformer

            self.e5 = SentenceTransformer("intfloat/multilingual-e5-base", local_files_only=True, device="cpu")
            self.emb_docs = self.e5.encode(["passage: " + x for x in docs], normalize_embeddings=True, show_progress_bar=False)
            self.embedding_mode = "multilingual-e5-base (local weights)"
            self.embedding_backend = "e5"
        except Exception as e:
            self.embedding_mode = f"deterministic hashing fallback (NOT E5): {type(e).__name__}"
            self.embedding_backend = "hashing_fallback"
            self.e5 = None
            self.hash = HashingVectorizer(
                analyzer="char", ngram_range=(2, 4), n_features=2**15, alternate_sign=False, norm="l2", lowercase=True
            )
            self.emb_docs = self.hash.transform(docs)

    def embedding_scores(self, p):
        q = self.matching.profile_text(p)
        if self.e5 is not None:
            v = self.e5.encode(["query: " + q], normalize_embeddings=True, show_progress_bar=False)
            return cosine_similarity(v, self.emb_docs)[0]
        return cosine_similarity(self.hash.transform([q]), self.emb_docs)[0]

    def proposed(self, p, em, drop=None):
        # Backend score calls its own load_config; temporary override is local and restored.
        original = self.matching.load_config
        config = copy.deepcopy(original())
        if self.weights is not None:
            config["weights"] = dict(self.weights)
        self.matching.load_config = lambda: config
        keys = tuple(k for k in COMPONENTS if k != drop)
        try:
            scores = {
                j["id"]: self.matching.score(p, SimpleNamespace(**j), float(c), keys=keys)["total"]
                for j, c in zip(self.jobs, em)
            }
        finally:
            self.matching.load_config = original
        return order(self.ids, scores)

    def rank(self, p):
        q = query_text(p)
        tf = cosine_similarity(self.tfidf.transform([q]), self.tfidf_docs)[0]
        bm = self.bm.get_scores(tokens(q, self.accent_mode))
        em = self.embedding_scores(p)
        tf_rank = order(self.ids, dict(zip(self.ids, tf)))
        bm_rank = order(self.ids, dict(zip(self.ids, bm)))
        em_rank = order(self.ids, dict(zip(self.ids, em)))
        ranks = {
            "TF-IDF": tf_rank,
            "BM25": bm_rank,
            "Multilingual E5": em_rank,
            "BM25 + E5 Fusion": rrf([bm_rank, em_rank]),
            "Proposed System": self.proposed(p, em),
        }
        return ranks, em
