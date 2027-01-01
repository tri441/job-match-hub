from __future__ import annotations

def _wrap_slow_tok(tok):
    if getattr(tok, "is_fast", False):
        return tok
    import torch
    from transformers.tokenization_utils_base import BatchEncoding
    class _SlowWrap:
        def __call__(self, tokens, **kw):
            max_len = min(getattr(tok, "model_max_length", 256), 256)
            cls_id = tok.cls_token_id if tok.cls_token_id is not None else 0
            sep_id = tok.sep_token_id if tok.sep_token_id is not None else 2
            unk_id = tok.unk_token_id if tok.unk_token_id is not None else 3
            ids, wids = [cls_id], [None]
            for wi, w in enumerate(tokens):
                sub = tok.encode(w, add_special_tokens=False) or [unk_id]
                if len(ids) + len(sub) >= max_len:
                    sub = sub[: max(0, max_len - 1 - len(ids))]
                    if not sub:
                        break
                ids.extend(sub)
                wids.extend([wi] * len(sub))
                if len(ids) >= max_len - 1:
                    break
            ids.append(sep_id)
            wids.append(None)
            enc = BatchEncoding({"input_ids": torch.tensor([ids]), "attention_mask": torch.tensor([[1] * len(ids)])})
            enc.word_ids = lambda batch_index=0: wids
            return enc
    return _SlowWrap()

"""Compare Rule-based, PhoBERT and XLM-R on synthetic NER splits (val or test).

Usage:

    # Validation run (use this split to choose hybrid routing / thresholds):
    python ml/ner/evaluate_ner.py \
        --split val \
        --phobert-dir ml/ner/runs/phobert \
        --xlmr-dir ml/ner/runs/xlmr

    # Final held-out test run (do not use to tune routing or thresholds):
    python ml/ner/evaluate_ner.py \
        --split test \
        --phobert-dir ml/ner/runs/phobert \
        --xlmr-dir ml/ner/runs/xlmr

Any `--*-dir` that lacks `config.json` or weight files is skipped with a
message instead of failing, so this script also runs with no trained models.

Scoring uses `seqeval`'s exact span-and-type match so all methods are compared
on identical Precision, Recall, and F1 definitions.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(__file__).parent / "data"
sys.path.insert(0, str(ROOT / "backend"))  # import app.ai.ner like the backend does

from app.ai.ner import ENTITY_TYPES, rule_based_tag_tokens  # noqa: E402


def load_split(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def eval_rule_based(examples: list[dict]) -> tuple[list[list[str]], list[list[str]]]:
    gold = [ex["ner_tags"] for ex in examples]
    pred = [rule_based_tag_tokens(ex["tokens"]) for ex in examples]
    return gold, pred


def _has_model_weights(model_dir: Path) -> bool:
    if not (model_dir / "config.json").exists():
        return False
    return (model_dir / "pytorch_model.bin").exists() or any(model_dir.glob("*.safetensors"))


def eval_transformer(examples: list[dict], model_dir: Path) -> tuple[list[list[str]], list[list[str]]] | None:
    if not _has_model_weights(model_dir):
        print(f"  [skip] {model_dir} has no config.json/weights — not trained/downloaded yet")
        return None
    from transformers import AutoModelForTokenClassification, AutoTokenizer
    import torch

    tokenizer = AutoTokenizer.from_pretrained(model_dir)
    tokenizer = _wrap_slow_tok(tokenizer)
    model = AutoModelForTokenClassification.from_pretrained(model_dir)
    model.eval()
    id2label = model.config.id2label

    gold, pred = [], []
    for ex in examples:
        enc = tokenizer(ex["tokens"], is_split_into_words=True, return_tensors="pt", truncation=True)
        with torch.no_grad():
            logits = model(**enc).logits[0]
        pred_ids = logits.argmax(-1).tolist()
        word_ids = enc.word_ids(0)
        tags, seen = [], set()
        for wid, pid in zip(word_ids, pred_ids):
            if wid is None or wid in seen:
                continue
            seen.add(wid)
            tags.append(id2label[pid])
        # pad/truncate to the gold length defensively (sub-token edge cases)
        tags = (tags + ["O"] * len(ex["tokens"]))[: len(ex["tokens"])]
        gold.append(ex["ner_tags"])
        pred.append(tags)
    return gold, pred


def report(name: str, gold: list[list[str]], pred: list[list[str]]) -> dict[str, dict[str, float | int]]:
    from seqeval.metrics import classification_report, f1_score, precision_score, recall_score

    p = precision_score(gold, pred, zero_division=0)
    r = recall_score(gold, pred, zero_division=0)
    f1 = f1_score(gold, pred, zero_division=0)
    print(f"\n=== {name} — micro-P: {p:.4f} | micro-R: {r:.4f} | micro-F1: {f1:.4f} (exact span+type match) ===")
    print(classification_report(gold, pred, digits=4, zero_division=0))
    return classification_report(gold, pred, output_dict=True, zero_division=0)


def _fmt_prf(row: dict[str, float | int] | None) -> str:
    if not row:
        return "0.0000 / 0.0000 / 0.0000"
    return f"{float(row['precision']):.4f} / {float(row['recall']):.4f} / {float(row['f1-score']):.4f}"


def print_comparison_table(
    split_label: str,
    results: list[tuple[str, dict[str, dict[str, float | int]]]],
) -> None:
    if not results:
        return
    ref = results[0][1]
    headers = ["Entity", "Support", *(f"{name} (P / R / F1)" for name, _ in results)]
    print(f"\n=== Per-entity comparison (split={split_label}, exact span+type match) ===")
    print("| " + " | ".join(headers) + " |")
    print("| " + " | ".join(["---", "---:", *("---:" for _ in results)]) + " |")
    for key in [*ENTITY_TYPES, "micro avg", "macro avg"]:
        support = int(ref.get(key, {}).get("support", 0))
        cells = [_fmt_prf(details.get(key)) for _, details in results]
        print("| " + " | ".join([key, str(support), *cells]) + " |")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--split",
        choices=["val", "test"],
        default=None,
        help="Dataset split under ml/ner/data/ (default: val)",
    )
    ap.add_argument(
        "--data",
        type=Path,
        default=None,
        help="Optional explicit JSONL path (cannot be combined with --split or --test)",
    )
    ap.add_argument(
        "--test",
        type=Path,
        default=None,
        help="Deprecated alias for --data (kept for backwards compatibility)",
    )
    ap.add_argument("--phobert-dir", type=Path, default=Path(__file__).parent / "runs" / "phobert")
    ap.add_argument("--xlmr-dir", type=Path, default=Path(__file__).parent / "runs" / "xlmr")
    args = ap.parse_args()

    if args.data is not None and args.test is not None:
        ap.error("Pass only one of --data or --test.")
    explicit_path = args.data or args.test
    if args.split is not None and explicit_path is not None:
        ap.error("Pass either --split or --data/--test, not both.")

    if explicit_path is not None:
        data_path = explicit_path
        split_label = explicit_path.stem
    else:
        split_label = args.split or "val"
        data_path = DATA_DIR / f"{split_label}.jsonl"

    if not data_path.exists():
        ap.error(f"Dataset file not found: {data_path}")

    examples = load_split(data_path)
    if not examples:
        ap.error(f"No examples found in {data_path}")

    layouts = sorted({ex["layout"] for ex in examples if "layout" in ex})
    langs = Counter(ex.get("lang", "unknown") for ex in examples)
    print(
        f"Loaded {len(examples)} {split_label} examples from {data_path} "
        f"(layouts={layouts}, langs={dict(sorted(langs.items()))})"
    )
    if split_label == "test":
        print("[note] Test split is for final evaluation only — do not use it to tune routing or thresholds.")

    results: list[tuple[str, dict[str, dict[str, float | int]]]] = []
    results.append(("Rule-based", report("Rule-based (regex + skills.yaml)", *eval_rule_based(examples))))

    for name, model_dir in [("PhoBERT", args.phobert_dir), ("XLM-R", args.xlmr_dir)]:
        result = eval_transformer(examples, model_dir)
        if result:
            results.append((name, report(name, *result)))

    print_comparison_table(split_label, results)


if __name__ == "__main__":
    main()
