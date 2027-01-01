# Phase 6c: offline evaluation (demonstration fixture)

This folder evaluates five rankers from local JSON, without PostgreSQL, Redis, the frontend, or network access during evaluation. Run commands **from the project root** (the directory containing `eval/`). Python 3.11 is recommended. The included dev output was generated using the fallback, not E5.

## Important scope and provenance

* The attachments contained source excerpts, **not the repository**. `vendor/backend/app/ai/matching.py` is an unchanged copy of the supplied `matching.py`; its minimal `core.py` and `cv_parsing.py` adapters expose only the interfaces needed by that file. If `backend/app/ai/matching.py` exists next to `eval/`, it is imported instead, after prepending `backend/` to `sys.path`; install that backend's dependencies. No scoring logic is reimplemented in this suite. Verify and commit against the real project before claiming integration with commit `phase-6b-ner`.
* All 30 profiles and 24 postings are synthetic examples, with 10 dev and 20 test profiles and disjoint posting IDs. Repeated occupation templates make the splits related and unsuitable for a generalization claim. The complete example judgments are **hand-authored role-template heuristics**, not independent relevance annotations. Never present these numbers as the final project results or satisfaction of its targets.
* The proposal also requires ~1,500 licensed, deduplicated real jobs, two blinded independent annotators, adjudication, quadratic-weighted kappa, top-up judgments, frozen configurations, and the specified final experiment. None of those real-world data collection and approval steps have occurred. The acceptance, integration, performance, OWASP, and usability work in the rest of section 4.6 is not covered by this offline suite. No participant or ethics approval is implied.
* File locking is a procedural guard, not encryption/security: the test JSON is in the archive. Only explicitly unlock for the final, pre-registered experiment after dev selection and freezing; avoid repeated test runs. This code cannot technically prevent direct file access, repeated runs, or dishonestly edited weight files.

## macOS ARM64 setup

```bash
cd /path/to/project                  # place extracted eval/ here
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r eval/requirements.txt
python -m pytest -q eval/test_eval.py
python eval/run.py --split dev
python eval/run.py --split dev --accent-mode strip --output-dir eval/results/strip
python eval/tune_weights.py --output eval/results/dev_weights.json
python eval/run.py --split dev --weights eval/results/dev_weights.json
```

Installation requires connectivity (or a pre-populated wheel cache). Underthesea and rank-bm25 are required; no substitute BM25 is silently used. `--accent-mode preserve` is the default; `strip` removes combining marks and maps đ to d **before** segmentation. Each run's BM25 and RRF use the selected mode. Compare both on dev and preselect one for test.

**Optional genuine E5:** install `python -m pip install 'sentence-transformers>=3,<6'`, then, while online and before the offline run, cache the model:

```bash
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-base')"
```

All evaluation calls force Hugging Face offline mode and load with `local_files_only=True`. If the library or weights cannot load, an explicitly labelled deterministic character-hashing cosine fallback is used instead. It is **not E5** and does not support an E5 effectiveness claim. The genuine model uses `query:` and `passage:` prefixes and normalized cosine. Metadata records which mode was used. Retune weights after changing embedding mode; the runner rejects a mismatched tuning artifact.

When dev choices are frozen, an explicitly authorized final run is:

```bash
python eval/run.py --split test --unlock-test --weights eval/results/dev_weights.json
```

Use the same `--accent-mode` and embedding environment as tuning; without `--unlock-test` both the CLI and the data-loading API reject test access. Default is `dev`. `--weights` is optional (otherwise backend defaults apply); save and version a frozen artifact and the full configuration before final test use. Tuning is dev-only, changes weights in memory, and never modifies backend config. Its ordered five-point coordinate search is deliberately small and not a global optimizer. Generate the frozen test pool only after selecting/fixing the systems. `pool_rankings` unions top-10 lists, `topup_pool` identifies new dev judgments needed after tuning. The fixtures are fully judged, so no top-up is required for them. Independent annotation and pool creation are manual activities, not simulated as actual peer review.

## Interpretation

* All rankers sort the same full corpus; ties break by job ID. TF-IDF fits job texts only. RRF combines selected BM25 and embedding rankings with k=60. Proposed scores come from `matching.score`, including its integer rounding and missing-field reweighting; semantic similarity is computed over the backend's `profile_text`. One-at-a-time ablations call the backend with the corresponding `keys` removed and its normal reweighting.
* NDCG@10 uses gain `2^grade - 1`, discount `log2(rank+1)`; binary relevance is precommitted to grade >=2. Precision divides by K even if fewer than K results; recall divides by all known relevant judgments for that query. Unjudged results count as non-relevant; `judged@10` exposes coverage. For two annotators, adjudicate >=2-point disagreements and store the agreed mean grade; this implementation applies exponential gain to that mean. Clarify the gain convention with the supervisor before the final study.
* Tables (`comparison`, `ablation`, `pvalues`, `per_query`, `language`, `cold_start`, `fairness`) are CSV and Markdown in `eval/results/<split>/`. Metadata records weights, backend, embedding mode, etc. The cold-start rerun withholds optional preferences and history; the current scorer has no collaborative signal, so this is not an evaluation of a trained collaborative recommender. Fairness compares synthetic variants in metadata and textual proxy cues (names, gender, pronouns, graduation year; photo filenames are not processed). This narrow check is not evidence of real-world fairness.
* P-values compare per-query NDCG@10 with each baseline using two-sided paired t and Wilcoxon tests; they are exploratory, unadjusted for multiple comparisons and low-powered. Paired bootstrap intervals (10,000 query resamples; seed 1682) are for **absolute** mean NDCG differences; paired standardized effect `d_z` is included. These synthetic runs cannot establish the proposal's relative-improvement targets. Select the strongest baseline on dev, document the choice, and report final relative improvements and intervals under the approved protocol. No automatic pass claim is made.
* IDs are unique within each split; labels are query/job/grade triples. Use real curated datasets only with consent/licensing and maintain the split lock and documentation. Avoid including personal data in version control.

## P7 notes: tokenizer provenance, vendor parity, and 10k-job benchmark

* `eval/systems.py` exposes `TOKENIZER_MODE` (`"underthesea"` when installed, or `"regex_fallback"` on environments where `underthesea` is unavailable such as Python 3.13 macOS ARM64). `eval/tune_weights.py` and `eval/run.py` record `tokenizer_mode` in artifacts, and `eval/run.py` rejects `--weights` tuned under a different `tokenizer_mode`.
* `eval/test_eval.py::test_vendor_parity_and_standalone_import` checks byte-for-byte SHA-256 parity between `backend/` and `eval/vendor/backend/` for `matching.py`, `scoring.yaml`, and `skills.yaml`, and verifies standalone import outside `backend/`. See `eval/vendor/README.md`.
* `eval/benchmark_retrieval.py` benchmarks synthetic 10,000-job retrieval latency (`p50`/`p95`/`p99`, QPS). Default `--mode in-memory` needs no DB; `--mode postgres` uses `TEMP TABLE`s with `ON COMMIT DROP` and rollback so persistent tables are never modified.
