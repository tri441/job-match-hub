import pytest

from app.ai import ner
from app.ai.cv_parsing import parse


@pytest.fixture(autouse=True)
def _clear_ner_caches():
    def _clear() -> None:
        for fn in (ner.model_available, ner._hf_pipeline, ner._load_config_cached):
            if hasattr(fn, "cache_clear"):
                fn.cache_clear()

    _clear()
    yield
    _clear()


def test_config_loads_expected_routing():
    cfg = ner.load_config()
    assert cfg["min_confidence"] == pytest.approx(0.50)
    assert cfg["merge"]["conflict_strategy"] == "primary_then_length_then_confidence"
    entities = cfg["entities"]
    assert set(entities.keys()) == set(ner.ENTITY_TYPES)
    for etype in ("SCHOOL", "DEGREE", "TITLE", "COMPANY"):
        assert entities[etype]["primary"] == "transformer"
        assert entities[etype]["fallback"] == "rule_based"
    assert entities["TIME"]["primary"] == "rule_based"
    assert entities["TIME"]["fallback"] == "transformer"
    assert entities["SKILL"]["primary"] == "rule_based"
    assert entities["SKILL"]["fallback"] == "none"


def test_model_unavailable_falls_back_to_rule_based(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)

    def _should_not_run(tokens, groups=None):
        raise AssertionError("model_candidate_spans must not be called when model_available() is False")

    monkeypatch.setattr(ner, "model_candidate_spans", _should_not_run)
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


def test_hybrid_uses_transformer_for_school_and_blocks_skill_override(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    (tmp_path / "model.safetensors").write_bytes(b"")

    tokens = ["Acme", "Edu", "with", "FooSkill"]
    assert ner.rule_based_tag_tokens(tokens) == ["O", "O", "O", "O"]

    def _fake_pipe(text: str):
        assert text == "Acme Edu with FooSkill"
        return [
            {"entity_group": "SCHOOL", "start": 0, "end": 8, "score": 0.90},
            {"entity_group": "MISC", "start": 9, "end": 13, "score": 0.99},
            {"entity_group": "B-SKILL", "start": 14, "end": 22, "score": 0.95},
        ]

    monkeypatch.setattr(ner, "_hf_pipeline", lambda: _fake_pipe)
    assert ner.model_available()
    assert ner.model_tag_tokens(tokens) == ["B-SCHOOL", "I-SCHOOL", "O", "B-SKILL"]
    assert ner.tag_tokens(tokens) == ["B-SCHOOL", "I-SCHOOL", "O", "O"]


def test_hybrid_confidence_threshold_drops_low_score_headers(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    (tmp_path / "model.safetensors").write_bytes(b"")

    tokens = ["HỌC", "TẬP", "VIỆC", "Northstar", "Systems"]
    # "HỌC TẬP" (0..7), "VIỆC" (8..12), "Northstar Systems" (13..30)
    def _fake_pipe(text: str):
        return [
            {"entity_group": "DEGREE", "start": 0, "end": 7, "score": 0.34},
            {"entity_group": "TITLE", "start": 8, "end": 12, "score": 0.32},
            {"entity_group": "COMPANY", "start": 13, "end": 30, "score": 0.91},
        ]

    monkeypatch.setattr(ner, "_hf_pipeline", lambda: _fake_pipe)
    spans = ner.hybrid_tag_spans(tokens)
    assert [(s.entity_type, s.text, s.source) for s in spans] == [
        ("COMPANY", "Northstar Systems", "transformer")
    ]
    assert ner.tag_tokens(tokens) == ["O", "O", "O", "B-COMPANY", "I-COMPANY"]


def test_model_candidate_spans_fails_closed_when_score_missing():
    tokens = ["Acme", "Edu"]
    spans = ner.model_candidate_spans(
        tokens,
        groups=[{"entity_group": "SCHOOL", "start": 0, "end": 8}],
    )
    assert spans is not None
    assert spans[0].confidence == 0.0
    assert ner.merge_spans(tokens, [], spans) == []


def test_hybrid_overlap_prefers_primary_over_greedy_rule_based_degree():
    tokens = "Kỹ sư DevOps đến tại Công ty TNHH ABC".split()
    rb_spans = ner.rule_based_candidate_spans(tokens)
    assert any(s.entity_type == "DEGREE" for s in rb_spans)

    tr_spans = [
        ner.EntitySpan(0, 3, "TITLE", "transformer", 0.82, "Kỹ sư DevOps"),
        ner.EntitySpan(5, 9, "COMPANY", "transformer", 0.92, "Công ty TNHH ABC"),
    ]
    merged = ner.merge_spans(tokens, rb_spans, tr_spans)
    assert [(s.entity_type, s.text, s.source) for s in merged] == [
        ("TITLE", "Kỹ sư DevOps", "transformer"),
        ("COMPANY", "Công ty TNHH ABC", "transformer"),
    ]


def test_hybrid_overlap_prefers_longer_primary_span_over_shorter_skill():
    tokens = ["Machine", "Learning", "Engineer"]
    rb_spans = [
        ner.EntitySpan(0, 2, "SKILL", "rule_based", 1.0, "Machine Learning"),
    ]
    tr_spans = [
        ner.EntitySpan(0, 3, "TITLE", "transformer", 0.88, "Machine Learning Engineer"),
    ]
    merged = ner.merge_spans(tokens, rb_spans, tr_spans)
    assert [(s.entity_type, s.text, s.source) for s in merged] == [
        ("TITLE", "Machine Learning Engineer", "transformer")
    ]


def test_hybrid_deduplicates_same_span_keeping_primary_source():
    tokens = ["Đại", "học", "FPT"]
    rb_spans = [ner.EntitySpan(0, 3, "SCHOOL", "rule_based", 1.0, "Đại học FPT")]
    tr_spans = [ner.EntitySpan(0, 3, "SCHOOL", "transformer", 0.85, "Đại học FPT")]
    merged = ner.merge_spans(tokens, rb_spans, tr_spans)
    assert len(merged) == 1
    assert merged[0].source == "transformer"
    assert merged[0].confidence == pytest.approx(0.85)


def test_hybrid_fallback_fills_non_overlapping_when_primary_misses():
    tokens = "Đại học FPT 03/2021 - 08/2023".split()
    rb_spans = ner.rule_based_candidate_spans(tokens)
    tr_spans = [ner.EntitySpan(3, 6, "TIME", "transformer", 0.93, "03/2021 - 08/2023")]
    merged = ner.merge_spans(tokens, rb_spans, tr_spans)
    assert [(s.entity_type, s.text, s.source) for s in merged] == [
        ("SCHOOL", "Đại học FPT", "rule_based"),
        ("TIME", "03/2021 - 08/2023", "transformer"),
    ]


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


def test_extract_entity_spans_skips_personal_info_lines(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    (tmp_path / "model.safetensors").write_bytes(b"")

    def _fake_pipe(text: str):
        return [{"entity_group": "COMPANY", "start": 0, "end": len(text), "score": 0.95}]

    monkeypatch.setattr(ner, "_hf_pipeline", lambda: _fake_pipe)
    spans = ner.extract_entity_spans("Email: someone@example.com\nNorthstar Systems")
    assert [(s.entity_type, s.text, s.source) for s in spans] == [
        ("COMPANY", "Northstar Systems", "transformer")
    ]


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
    assert "Đại học Bách Khoa Hà Nội" in enriched["education"]
    assert "Python" in enriched["skills"]
    assert enriched["experience"]


def test_parse_still_redacts_personal_info_after_enrich(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    text = ("Học vấn: Cử nhân CNTT, Đại học FPT (2018 - 2022)\n"
            "Email: someone@example.com Điện thoại: 0901234567\n"
            "Kinh nghiệm: Kỹ sư Phần mềm tại Công ty Cổ phần ABC (2022 - 2024)\n"
            "Kỹ năng: Python, SQL, Docker")
    result = parse(text)
    assert not any(bad in str(result) for bad in ("@", "0901234567"))
    assert {"Python", "SQL", "Docker"} <= set(result["skills"])
