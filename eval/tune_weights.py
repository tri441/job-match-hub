"""Dev-only deterministic coordinate search; saves recommendations, never edits backend YAML."""
import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval.metrics import ndcg_at_k
from eval.pool import load_split
from eval.systems import COMPONENTS, Systems


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", default="eval/results/dev_weights.json")
    ap.add_argument("--accent-mode", choices=["preserve", "strip"], default="preserve")
    args = ap.parse_args()
    profiles, jobs, labels = load_split("dev")
    sysm = Systems(jobs, profiles, args.accent_mode)
    weights = dict(sysm.matching.load_config()["weights"])
    vectors = {p["id"]: sysm.embedding_scores(p) for p in profiles}

    def objective(w):
        sysm.weights = w
        return sum(ndcg_at_k(sysm.proposed(p, vectors[p["id"]]), labels[p["id"]]) for p in profiles) / len(profiles)

    best = objective(weights)
    # One deterministic pass, transfers five points; preserve strictly positive weights.
    for src in COMPONENTS:
        for dst in COMPONENTS:
            if src == dst or weights[src] <= 5:
                continue
            candidate = dict(weights)
            candidate[src] -= 5
            candidate[dst] += 5
            score = objective(candidate)
            if score > best + 1e-12:
                weights, best = candidate, score
    out = {
        "split": "dev",
        "weights": weights,
        "dev_ndcg_at_10": best,
        "accent_mode": args.accent_mode,
        "tokenizer_mode": sysm.tokenizer_mode,
        "embedding_mode": sysm.embedding_mode,
        "method": "one-pass ordered 5-point coordinate transfers",
    }
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf8")
    print(json.dumps(out, indent=2))
    print("Saved recommendations; backend scoring.yaml unchanged.")


if __name__ == "__main__":
    main()
