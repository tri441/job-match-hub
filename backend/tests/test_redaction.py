import pytest

from app.ai.cv_parsing import redact_text

PERSONAL_LINES = [
    "Ngày sinh: 01/01/2000", "Ngay sinh 01/01/2000", "NGÀY SINH : 1 / 1 / 2000", "Giới tính: Nam", "Gioi tinh Nu", "Tình trạng hôn nhân: Độc thân",
    "Địa chỉ: 12 Đường Mẫu", "Dia chi: 12 duong Mau", "Email: mau@example.com", "mau @ example . com", "mau©example.com", "www.example.com/cv",
    "Điện thoại: 0900 000 000", "SĐT 0900.000.000", "O9OO OOO OOO", "+84 900 000 000", "Phone: 0l23 456 789", "01/01/2000", "Passport: B1234567",
]
KEPT_LINES = ["Đại học Mẫu, Cử nhân Công nghệ thông tin, 2018-2022", "09/2018 - nay: Lập trình viên backend", "Python, FastAPI, Docker",
              "Xây dựng REST API cho 2000 người dùng", "Node.js, C++, CI/CD"]


@pytest.mark.parametrize("line", PERSONAL_LINES)
def test_personal_lines_are_removed(line):
    assert redact_text(f"Học vấn\n{line}\nPython") == "Học vấn\nPython"


def test_ordinary_lines_survive():
    assert redact_text("\n".join(KEPT_LINES)) == "\n".join(KEPT_LINES)
