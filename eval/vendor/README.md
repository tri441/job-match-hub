# Vendored backend snapshot

Standalone copy used by `eval/systems.py` only when `backend/app/ai/matching.py` is absent next to `eval/`.

Mirrored files (kept byte-for-byte identical to `backend/`):
- `backend/app/ai/matching.py`
- `backend/config/scoring.yaml`
- `backend/config/skills.yaml`

Minimal offline adapters (vendor-only):
- `backend/app/core.py`
- `backend/app/ai/cv_parsing.py`

Sync from repository root after editing any mirrored file:

```bash
cp backend/app/ai/matching.py eval/vendor/backend/app/ai/matching.py
cp backend/config/scoring.yaml eval/vendor/backend/config/scoring.yaml
cp backend/config/skills.yaml eval/vendor/backend/config/skills.yaml
cd ~/Projects/job-match-hub

cp backend/app/ai/matching.py eval/vendor/backend/app/ai/matching.py
cp backend/config/scoring.yaml eval/vendor/backend/config/scoring.yaml
cp backend/config/skills.yaml eval/vendor/backend/config/skills.yaml

./backend/.venv/bin/python - << 'EOF'
from pathlib import Path

fence = chr(96) * 3
Path("eval/vendor/README.md").write_text(
    f"""# Vendored backend snapshot

Standalone copy used by `eval/systems.py` only when `backend/app/ai/matching.py` is absent next to `eval/`.

Mirrored files (kept byte-for-byte identical to `backend/`):
- `backend/app/ai/matching.py`
- `backend/config/scoring.yaml`
- `backend/config/skills.yaml`

Minimal offline adapters (vendor-only):
- `backend/app/core.py`
- `backend/app/ai/cv_parsing.py`

Sync from repository root after editing any mirrored file:

{fence}bash
cp backend/app/ai/matching.py eval/vendor/backend/app/ai/matching.py
cp backend/config/scoring.yaml eval/vendor/backend/config/scoring.yaml
cp backend/config/skills.yaml eval/vendor/backend/config/skills.yaml
{fence}

Parity and standalone import are enforced automatically by `eval/test_eval.py::test_vendor_parity_and_standalone_import`.
""",
    encoding="utf-8",
)
print("Wrote eval/vendor/README.md")
