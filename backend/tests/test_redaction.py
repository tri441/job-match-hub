import pytest

from app.ai import ner
from app.ai.cv_parsing import parse, redact_text

PERSONAL_LINES = [
    "Ngày sinh: 01/01/2000", "Ngay sinh 01/01/2000", "NGÀY SINH : 1 / 1 / 2000", "Giới tính: Nam", "Gioi tinh Nu", "Tình trạng hôn nhân: Độc thân",
    "Địa chỉ: 12 Đường Mẫu", "Dia chi: 12 duong Mau", "Email: mau@example.com", "mau @ example . com", "mau©example.com", "www.example.com/cv",
    "Điện thoại: 0900 000 000", "SĐT 0900.000.000", "O9OO OOO OOO", "+84 900 000 000", "Phone: 0l23 456 789", "01/01/2000", "Passport: B1234567",
    "Họ tên: Nguyễn Văn A", "Họ và tên: Trần Thị B", "HỌ TÊN - Lê Văn C", "Ho ten: Nguyen Van A", "• Họ tên: Phạm Văn D",
    "Tên ứng viên: Hoàng Văn E", "Full name: Jane Doe", "Full-name: John Smith", "Name: Alice Example", "Name - Bob Example",
]
KEPT_LINES = [
    "Đại học Mẫu, Cử nhân Công nghệ thông tin, 2018-2022",
    "09/2018 - nay: Lập trình viên backend",
    "Python, FastAPI, Docker",
    "Xây dựng REST API cho 2000 người dùng",
    "Node.js, C++, CI/CD",
    "Tên dự án: Hệ thống gợi ý việc làm",
    "Tên công ty: Công ty TNHH Mẫu",
    "Tên trường: Đại học Bách Khoa",
    "Project name: Job Match Hub",
    "Company name: Example Corp",
    "School name: Sample University",
    "Name-based routing in API gateway",
]


@pytest.mark.parametrize("line", PERSONAL_LINES)
def test_personal_lines_are_removed(line):
    assert redact_text(f"Học vấn\n{line}\nPython") == "Học vấn\nPython"


def test_ordinary_lines_survive():
    assert redact_text("\n".join(KEPT_LINES)) == "\n".join(KEPT_LINES)


def test_parse_directly_drops_name_labels(monkeypatch, tmp_path):
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path)
    ner.model_available.cache_clear()
    raw = (
        "Họ tên: Nguyễn Văn A\n"
        "Full name: Jane Doe\n"
        "Kinh nghiệm:\n"
        "Name: Secret Candidate\n"
        "Tên dự án: Hệ thống gợi ý việc làm\n"
        "Kỹ năng: Python, Docker\n"
    )
    parsed = parse(raw)
    joined = str(parsed)
    assert not any(bad in joined for bad in ("Nguyễn Văn A", "Jane Doe", "Secret Candidate"))
    assert "Tên dự án: Hệ thống gợi ý việc làm" in parsed["experience"]
    assert {"Python", "Docker"} <= set(parsed["skills"])
