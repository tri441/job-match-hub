# NER model weights (not checked into git)

This directory is where a trained PhoBERT/XLM-R token-classification model is
copied to after running `ml/ner/train_ner.ipynb` on Google Colab (download the
`model.safetensors`/`pytorch_model.bin`, `config.json`, `tokenizer.json` etc. and
place them directly in this folder).

If this directory is empty (as it is by default in this repo and in CI), AI 1
automatically falls back to the rule-based tagger — see `backend/app/ai/ner.py`.
Nothing else needs to change; the app, tests and CI all work without a model here.
