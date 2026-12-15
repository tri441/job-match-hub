# Quy tắc gán nhãn NER cho AI 1 — AI Job Match Hub

Áp dụng cho dữ liệu tổng hợp (`generate_synthetic.py`) và cho bất kỳ dữ liệu gán nhãn thủ
công nào trong tương lai (CV thật, xem mục 4.3.2 của `proposal-R13.md` — **chưa** thực hiện
ở Gói 6b). Tài liệu này là nguồn tham chiếu duy nhất khi hai người gán nhãn khác nhau.

## 1. Bộ nhãn (BIO)

6 loại thực thể, theo sơ đồ BIO (Begin/Inside/Outside), 13 nhãn:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| `SCHOOL` | Tên trường/cơ sở đào tạo | "Đại học Bách Khoa Hà Nội", "RMIT University Vietnam" |
| `DEGREE` | Tên văn bằng/chuyên ngành | "Cử nhân Công nghệ Thông tin", "Bachelor of Science in Computer Science" |
| `TIME` | Khoảng thời gian (học tập hoặc làm việc) | "2019 - 2023", "Jan 2020 - Present", "Tháng 3/2021 - Hiện tại" |
| `TITLE` | Chức danh công việc | "Lập trình viên Backend", "Software Engineer" |
| `COMPANY` | Tên công ty/tổ chức | "Công ty TNHH Giải pháp Công nghệ Phương Nam", "BlueWave Technology JSC" |
| `SKILL` | Tên kỹ năng/công nghệ | "Python", "React", "SQL" |

Nhãn `O` cho mọi token không thuộc 6 loại trên (liên từ, dấu câu, tiêu đề mục, chữ ký hiệu…).

## 2. Ranh giới đoạn (span boundary)

- **Token hóa theo khoảng trắng.** Một span bắt đầu bằng `B-<LOẠI>` ở token đầu tiên, các
  token tiếp theo thuộc cùng cụm là `I-<LOẠI>`.
- **Chỉ gán phần giá trị**, không gán nhãn chữ thường"'. Ví dụ trong `"Học vấn: Cử nhân CNTT, Đại học X (2019 - 2023)"`:
  `"Học vấn:"` → `O`; `"Cử nhân CNTT"` → `DEGREE`; `","` → `O`; `"Đại học X"` → `SCHOOL`; `"("`, `")"` → `O`; `"2019 - 2023"` → `TIME`.
- **Dấu nối trong khoảng thời gian** (`-`, `–`, `đến`, `to`, `~`) nằm **trong** span `TIME` nếu
  nó nối hai năm/ngày của cùng một khoảng (ví dụ `"2019 - 2023"` là một span `TIME` duy nhất).
  Nếu dấu nối đứng giữa hai thực thể khác loại (ví dụ `"Lập trình viên - Công ty ABC"`), nó
  thuộc `O`.
- **Giới từ nối (`tại`, `at`, `từ`, `from`, `với vai trò`, `as`) luôn là `O`**, không bao giờ
  gộp vào span liền kề, kể cả khi đứng sát thực thể.
- **Danh sách kỹ năng**: mỗi kỹ năng là một span `SKILL` riêng biệt; dấu phân cách (`,`, `;`,
  `|`, `/`, `·`, `•`) là `O`. Cụm kỹ năng ghép (ví dụ "Spring Boot", "REST API", "CI/CD") là
  **một** span `SKILL` duy nhất, không tách thành nhiều span.
- **Không gán lồng nhau (no nested spans).** Nếu một cụm có thể đọc theo hai cách (ví dụ tên
  trường chứa tên một công ty con), chọn cách đọc theo ngữ cảnh câu, chỉ gán một nhãn.
- **Không gán thực thể rỗng hoặc chỉ gồm dấu câu.**

## 3. Loại bỏ thông tin nhạy cảm (bắt buộc, theo phạm vi `proposal-R13.md`)

AI 1 **không** trích xuất và dữ liệu gán nhãn **không** chứa các trường sau — nếu xuất hiện
trong văn bản nguồn, dòng/đoạn chứa chúng phải được loại khỏi dữ liệu huấn luyện, **không**
gán nhãn `O` rồi giữ lại nguyên văn:

- Họ tên người (ứng viên, người tham chiếu).
- Ngày sinh / năm sinh, giới tính, tình trạng hôn nhân.
- Ảnh chân dung, địa chỉ nhà, số điện thoại, email.
- Mọi liên kết mạng xã hội / URL cá nhân.

Quy tắc thực thi: trước khi gán nhãn một văn bản, chạy qua bộ regex loại bỏ thông tin cá nhân
hiện có (`PERSONAL` trong `backend/app/ai/cv_parsing.py`) để lọc dòng; chỉ gán nhãn trên phần
văn bản còn lại. Dữ liệu tổng hợp vốn đã không sinh ra các trường này nên không cần lọc thêm,
nhưng quy tắc trên bắt buộc áp dụng nếu sau này gán nhãn trên CV thật.

## 4. Tách tập train/val/test để tránh rò rỉ

Vì mỗi "layout" (cách trình bày) tạo ra các mẫu câu/khuôn dạng rất giống nhau, việc chia ngẫu
nhiên theo từng CV sẽ khiến mô hình học thuộc khuôn dạng thay vì học thực thể, làm F1 đánh giá
bị lạc quan giả. Do đó:

- 14 layout được chia **không giao nhau** cho 3 tập: train (10 layout), val (2 layout), test
  (2 layout) — xem `LAYOUT_SPLIT` trong `generate_synthetic.py`.
- Khi mở rộng dữ liệu (thêm layout mới hoặc CV thật), layout/nguồn mới phải được gán cố định
  vào một tập duy nhất trước khi sinh mẫu, không được trộn.

## 5. Trường hợp mơ hồ thường gặp

- `"Thực tập sinh"` đứng một mình không kèm lĩnh vực vẫn là `TITLE` hợp lệ.
- Tên viết tắt trường/công ty (`"ĐHBK"`, `"FPT"`) được gán nhãn như tên đầy đủ nếu ngữ cảnh rõ
  ràng là viết tắt của `SCHOOL`/`COMPANY`.
- Số năm kinh nghiệm dạng câu ("có 3 năm kinh nghiệm") không phải là `TIME` theo nghĩa của bộ
  nhãn này (đây là nhãn khoảng thời gian lịch, không phải tổng số năm); để `O`.
