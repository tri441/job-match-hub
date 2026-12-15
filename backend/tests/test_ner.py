from app.ai import ner
from app.ai.cv_parsing import parse


def test_model_unavailable_falls_back_to_rule_based(monkeypatch, tmp_path):
    for attr in dir(ner):
        if "MODEL" in attr and "DIR" in attr:
            monkeypatch.setattr(ner, attr, tmp_path)
    if hasattr(ner.model_available, "cache_clear"):
        ner.model_available.cache_clear()
    # No weights are shipped in the repo/CI (see backend/models/ner/README.md).
    assert not ner.model_available()
    assert ner.tag_tokens(["Python", "React"])  # does not raise, returns a tags list


def test_rule_based_tags_school_degree_time():
    tokens = "Cử nhân Công nghệ Thông tin , Đại học Bách Khoa Hà Nội ( 2019 - 2023 )".split()
    tags = ner.rule_based_tag_tokens(tokens)
    entities = ner.tags_to_entities(tokens, tags)
    assert any("Đại học Bách Khoa" in s for s in entities["SCHOOL"])
    assert any("Cử nhân" in s for s in entities["DEGREE"])
    assert any("2019" in s and "2023" in s for s in entities["TIME"])


def test_enrich_only_adds_never_removes():
    found = {"education": ["Đại học Bách Khoa Hà Nội"], "skills": ["Python"], "experience": []}
    text = "Học vấn: Đại học Bách Khoa Hà Nội\nKinh nghiệm: Lập trình viên Backend tại Công ty TNHH ABC (2021 - 2023)\nKỹ năng: Python, React"
    enriched = ner.enrich(found, text)
    assert "Đại học Bách Khoa Hà Nội" in enriched["education"]  # original line kept
    assert "Python" in enriched["skills"]  # original skill kept
    assert enriched["experience"]  # NER added something from the experience line


def test_parse_still_redacts_personal_info_after_enrich():
    text = ("Học vấn: Cử nhân CNTT, Đại học FPT (2018 - 2022)\n"
            "Email: someone@example.com Điện thoại: 0901234567\n"
            "Kinh nghiệm: Kỹ sư Phần mềm tại Công ty Cổ phần ABC (2022 - 2024)\n"
            "Kỹ năng: Python, SQL, Docker")
    result = parse(text)
    assert not any(bad in str(result) for bad in ("@", "0901234567"))
    assert {"Python", "SQL", "Docker"} <= set(result["skills"])
