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

"""Compare Rule-based, PhoBERT and XLM-R on the synthetic NER test split.

Usage (after `python generate_synthetic.py` and, optionally, after training in
`train_ner.ipynb` and downloading the weights locally):

    python ml/ner/evaluate_ner.py \
        --test ml/ner/data/test.jsonl \
        --phobert-dir ml/ner/runs/phobert \
        --xlmr-dir ml/ner/runs/xlmr

Any `--*-dir` that does not exist (or has no model weights) is skipped with a
message instead of failing, so this script also runs with *no* trained models —
in that case it reports the Rule-based micro-F1 only, which is the number that
matters for the "chưa huấn luyện trên CV thật" baseline check in Gói 6b.

Scoring is done with `seqeval`'s exact span-and-type match (the "khớp chính xác
cả đoạn văn bản lẫn loại thực thể" requirement) so all 3 methods are compared on
the same metric, not loosely by substring.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))  # import app.ai.ner like the backend does

from app.ai.ner import rule_based_tag_tokens  # noqa: E402


def load_split(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def eval_rule_based(examples: list[dict]) -> tuple[list[list[str]], list[list[str]]]:
    gold = [ex["ner_tags"] for ex in examples]
    pred = [rule_based_tag_tokens(ex["tokens"]) for ex in examples]
    return gold, pred


def eval_transformer(examples: list[dict], model_dir: Path) -> tuple[list[list[str]], list[list[str]]] | None:
    if not (model_dir / "config.json").exists():
        print(f"  [skip] {model_dir} has no config.json — not trained/downloaded yet")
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


def report(name: str, gold: list[list[str]], pred: list[list[str]]) -> None:
    from seqeval.metrics import classification_report, f1_score
    f1 = f1_score(gold, pred)
    print(f"\n=== {name} — micro-F1 (exact span+type match): {f1:.4f} ===")
    print(classification_report(gold, pred, digits=3, zero_division=0))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", type=Path, default=Path(__file__).parent / "data" / "test.jsonl")
    ap.add_argument("--phobert-dir", type=Path, default=Path(__file__).parent / "runs" / "phobert")
    ap.add_argument("--xlmr-dir", type=Path, default=Path(__file__).parent / "runs" / "xlmr")
    args = ap.parse_args()

    examples = load_split(args.test)
    print(f"Loaded {len(examples)} test examples from {args.test}")

    report("Rule-based (regex + skills.yaml)", *eval_rule_based(examples))

    for name, model_dir in [("PhoBERT", args.phobert_dir), ("XLM-R", args.xlmr_dir)]:
        result = eval_transformer(examples, model_dir)
        if result:
            report(name, *result)


if __name__ == "__main__":
    main()
