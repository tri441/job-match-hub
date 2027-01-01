import pytest

from app.ai import ner
from app.ai.cv_parsing import parse


@pytest.fixture(autouse=True)
def _clear_ner_caches():
    def _clear() -> None:
        for fn in (ner.model_available, ner._hf_pipeline):
            if hasattr(fn, "cache_clear"):
                fn.cache_clear()

    _clear()
    yield
    _clear()


def test_model_unavailable_falls_back_to_rule_based(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)

    def _should_not_run(tokens):
        raise AssertionError("model_tag_tokens must not be called when model_available() is False")

    monkeypatch.setattr(ner, "model_tag_tokens", _should_not_run)
    assert not ner.model_available()
    tokens = ["Python", "React"]
    assert ner.tag_tokens(tokens) == ner.rule_based_tag_tokens(tokens)
    assert ner.tag_tokens(tokens)


def test_model_available_requires_weights_not_just_config(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    assert not ner.model_available()

    ner.model_available.cache_clear()
    bin_file = tmp_path / "pytorch_model.bin"
    bin_file.write_bytes(b"")
    assert ner.model_available()

    bin_file.unlink()
    ner.model_available.cache_clear()
    (tmp_path / "model.safetensors").write_bytes(b"")
    assert ner.model_available()


def test_model_available_uses_transformer_output(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    (tmp_path / "model.safetensors").write_bytes(b"")

    # Tokens intentionally avoid all rule-based patterns and skills.yaml entries.
    tokens = ["Acme", "Edu", "with", "FooSkill"]
    assert ner.rule_based_tag_tokens(tokens) == ["O", "O", "O", "O"]

    def _fake_pipe(text: str):
        assert text == "Acme Edu with FooSkill"
        return [
            {"entity_group": "SCHOOL", "start": 0, "end": 8},
            {"entity_group": "MISC", "start": 9, "end": 13},
            {"entity_group": "B-SKILL", "start": 14, "end": 22},
        ]

    monkeypatch.setattr(ner, "_hf_pipeline", lambda: _fake_pipe)
    assert ner.model_available()
    assert ner.tag_tokens(tokens) == ["B-SCHOOL", "I-SCHOOL", "O", "B-SKILL"]


def test_model_inference_error_falls_back_to_rule_based(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    (tmp_path / "model.safetensors").write_bytes(b"")

    def _broken_pipeline():
        raise RuntimeError("simulated model load error")

    monkeypatch.setattr(ner, "_hf_pipeline", _broken_pipeline)
    tokens = ["Python", "React"]
    assert ner.model_available()
    assert ner.model_tag_tokens(tokens) is None
    assert ner.tag_tokens(tokens) == ner.rule_based_tag_tokens(tokens)


def test_rule_based_tags_school_degree_time():
    tokens = "Cử nhân Công nghệ Thông tin , Đại học Bách Khoa Hà Nội ( 2019 - 2023 )".split()
    tags = ner.rule_based_tag_tokens(tokens)
    entities = ner.tags_to_entities(tokens, tags)
    assert any("Đại học Bách Khoa" in s for s in entities["SCHOOL"])
    assert any("Cử nhân" in s for s in entities["DEGREE"])
    assert any("2019" in s and "2023" in s for s in entities["TIME"])


def test_enrich_only_adds_never_removes(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    found = {"education": ["Đại học Bách Khoa Hà Nội"], "skills": ["Python"], "experience": []}
    text = "Học vấn: Đại học Bách Khoa Hà Nội\nKinh nghiệm: Lập trình viên Backend tại Công ty TNHH ABC (2021 - 2023)\nKỹ năng: Python, React"
    enriched = ner.enrich(found, text)
    assert "Đại học Bách Khoa Hà Nội" in enriched["education"]  # original line kept
    assert "Python" in enriched["skills"]  # original skill kept
    assert enriched["experience"]  # NER added something from the experience line


def test_parse_still_redacts_personal_info_after_enrich(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    text = ("Học vấn: Cử nhân CNTT, Đại học FPT (2018 - 2022)\n"
            "Email: someone@example.com Điện thoại: 0901234567\n"
            "Kinh nghiệm: Kỹ sư Phần mềm tại Công ty Cổ phần ABC (2022 - 2024)\n"
            "Kỹ năng: Python, SQL, Docker")
    result = parse(text)
    assert not any(bad in str(result) for bad in ("@", "0901234567"))
    assert {"Python", "SQL", "Docker"} <= set(result["skills"])
