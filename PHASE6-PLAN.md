# Đề xuất Phase 6 tiếp theo — CHỜ DUYỆT, CHƯA TRIỂN KHAI

## Nguyên tắc và điều kiện bắt đầu

Thứ tự đề xuất theo 4.5: **AI 8 → AI 7 → AI 9**. Đây đều là best-effort, không làm ảnh hưởng UC1–UC15, AI 1–AI 6 hay chạy trước việc hoàn thiện core. Proposal đặt chúng trong phần thời gian còn lại của Sprint 8/buffer sau AI 4–6, không mặc nhiên coi chúng là cam kết Sprint 6. Dừng hoặc chuyển sang future work nếu core có rủi ro, theo quy tắc loại AI 9 → AI 7 → AI 8. Từng bước chỉ thực hiện sau khi bạn duyệt; thay đổi API/backend hoặc schema trong tương lai phải được duyệt riêng, không tự tạo migration. Bản frontend trong ZIP này không chứa code của kế hoạch.

## 1. AI 8 — cảm xúc phản hồi UC10 (ưu tiên đầu tiên)

**Model đề xuất.** Thử offline `cardiffnlp/twitter-xlm-roberta-base-sentiment` cho ba nhãn negative/neutral/positive, so với baseline đơn giản đa số nhãn và baseline TF-IDF + logistic regression nếu có đủ dữ liệu huấn luyện được phép. Đây là model phân tích tweet đa ngôn ngữ: thẻ model liệt kê tám ngôn ngữ fine-tune, không có tiếng Việt; không giả định nó đạt chất lượng trên phản hồi UC10 bằng tiếng Việt. Kiểm tra licence, phiên bản model/tokenizer và ràng buộc sử dụng trước khi tải, ghi hash/version; không kết luận AI 1 NER có thể tự giải quyết sentiment. Tài liệu model: https://huggingface.co/cardiffnlp/twitter-xlm-roberta-base-sentiment

**Dữ liệu và nhãn.** Theo proposal, dùng phản hồi UC10 trong UAT được chấp thuận về đạo đức và đồng ý phù hợp, loại nhận dạng cá nhân, student gán nhãn ba lớp theo hướng dẫn; tuyệt đối không dùng số sao làm ground truth tự động. Không thu thập/đưa phản hồi cá nhân ra dịch vụ ngoài. Viết một dev set để kiểm tra mapping và lựa chọn model/ngưỡng, giữ một test UAT độc lập và khóa trước khi chọn. Nếu số phản hồi UAT quá ít, công bố số lượng từng lớp, không trộn test vào dev và chỉ báo cáo mô tả phi xác nhận; không dựng dữ liệu giả thành kết quả người dùng. Dữ liệu công khai/synthetic có giấy phép rõ có thể dùng bổ trợ development và báo riêng, không thay thế tập UAT của proposal.

**Đánh giá.** Precision, recall, F1 và support từng lớp; thêm macro-F1, confusion matrix, số mẫu và kết quả theo tiếng Việt/Anh nếu đủ dữ liệu. Công bố lớp không có mẫu thay vì diễn giải F1 là đáng tin cậy; dùng bootstrap CI khi đủ n và nêu bất định. Không đặt ngưỡng thành công cố định vì proposal không yêu cầu. Đầu ra chỉ gợi ý cho người quản trị xem phản hồi, không tự chặn hoặc ra quyết định.

**Kiểm tra trên Mac sau khi được duyệt.** Trong môi trường Python backend hiện có: kiểm tra `python3 --version`, tạo venv riêng cho thử nghiệm, cài dependency đúng phiên bản đã chốt, tải model một lần khi online rồi thử `HF_HUB_OFFLINE=1` với weights đã cache. Chạy pytest cho xử lý nhãn/chuỗi rỗng/lỗi model, chạy eval offline trên dev rồi test UAT đã khóa, kiểm tra màn UC10/admin và không lộ PII trong log. Ghi thời gian tải, RAM, CPU/MPS và phiên bản Mac; không kỳ vọng máy thiếu weights vẫn chạy model.

## 2. AI 7 — hỗ trợ soạn tin tuyển dụng (sau AI 8)

**Model/dữ liệu đề xuất.** Thử local `Qwen/Qwen2.5-1.5B-Instruct` (bản quantized phù hợp Mac ARM64 nếu cần), có baseline mẫu biểu dựa trên thông tin nhà tuyển dụng đã nhập. Kiểm tra licence, phiên bản, checksum và bộ nhớ thực tế trước khi dùng; chỉ gửi văn bản tin do employer cung cấp, không gửi CV hay dữ liệu ứng viên. Chỉ triển khai thử sau khi có mẫu tin được phép dùng và/hoặc tin tổng hợp; không fine-tune nếu dữ liệu chưa đủ quyền hoặc số lượng. Tham khảo model runner: [3](https://ollama.com/library/qwen2.5:1.5b-instruct).

**Đánh giá theo proposal.** Trên mẫu vacancy tách biệt khỏi phần xây dựng prompt, student đối chiếu auto-tags với tin gốc và báo tỷ lệ tag đúng (đúng/tổng, cả mẫu và quy tắc tính), kiểm tra thông tin tự bịa, ngôn ngữ, nội dung phân biệt đối xử, PII và prompt injection. Employer đánh giá tính hữu ích bằng Likert khi có sự đồng ý/ethics phù hợp, báo n và phân phối; nếu chưa có participant, ghi chưa thực hiện, không tự nhận đánh giá employer. Không gán mục tiêu cố định. Employer luôn chỉnh sửa và xác nhận trước đăng; không xuất bản tự động.

**Kiểm tra trên Mac sau khi được duyệt.** Tải và cache model một lần sau khi kiểm licence, thử local inference với một tin synthetic, đo RAM/thời gian, kiểm tra tắt mạng và fallback mẫu biểu khi model vắng mặt. Chạy unit tests cho giới hạn input/output, kiểm thử endpoint/UI UC8 chỉ khi thiết kế API đã duyệt; kiểm tra người dùng sửa/hủy và chỉ gửi dữ liệu employer chủ động nhập. Ghi lại model digest và prompt cố định; không ghi văn bản nhạy cảm vào log.

## 3. AI 9 — gắn cờ tin đáng ngờ (cuối cùng)

**Model/dữ liệu đề xuất.** Baseline TF-IDF + logistic regression có class weighting, huấn luyện **chỉ trên dữ liệu tiếng Anh EMSCAD**; có thể so sánh model khác nếu còn thời gian nhưng không dùng tiếng Việt làm tuyên bố hiệu năng. Nguồn gốc: [1](http://emscad.samos.aegean.gr/). Trước khi tải/huấn luyện/phân phối phải xác minh giấy phép và quyền dùng dữ liệu từ nguồn chủ sở hữu; không giả định bản mirror có quyền phân phối. Kiểm tra mất cân bằng, nội dung liên hệ đã ẩn và hạn chế dữ liệu cũ. Chuẩn hóa và loại near-duplicate, nhóm các bài cùng nguồn/nội dung để tránh rò rỉ, chia train/dev/test cố định trước huấn luyện; vocabulary và mọi tiền xử lý học được chỉ fit train. Chỉ dev dùng chọn ngưỡng, báo test một lần. Không dùng dữ liệu UC9 thật khi chưa được duyệt và chưa có nhãn được phép.

**Đánh giá.** Precision, recall, F1 cho lớp fraudulent trên test; báo support, confusion matrix, PR-AUC và sai số/CI khi khả thi; không báo accuracy đơn lẻ do mất cân bằng. Kiểm tra false positives và false negatives thủ công, báo giới hạn dữ liệu và không khái quát sang Việt Nam/tiếng Việt. Đầu ra chỉ gắn cờ kèm điểm cho admin UC9; không tự xóa tin, khóa tài khoản hoặc từ chối người dùng.

**Kiểm tra trên Mac sau khi được duyệt.** Sau khi cấp quyền dữ liệu, chạy tiền xử lý, tách nhóm, unit tests tránh trùng train/test, huấn luyện trên CPU, lưu vectorizer/model và versions; chạy eval trên test khóa và thử inference offline. Kiểm tra input rỗng, posting dài, không có model, quyền admin, và không tự áp dụng hành động. Kiểm tra hiệu năng và bộ nhớ thực tế trên Mac; không upload nội dung tin hay dữ liệu cá nhân sang dịch vụ ngoài.

## Quyết định cần bạn duyệt

1. Đồng ý model AI 8 đề xuất hay chọn model khác đã được cấp phép và kiểm chứng tốt hơn cho tiếng Việt?
2. Có ethics/consent và đủ phản hồi UC10 cho tập dev/test độc lập không? Nếu không, chỉ làm prototype non-confirmatory.
3. Có cho phép thử Qwen local và điều kiện RAM/dung lượng Mac nào? Có nguồn vacancy được phép đánh giá AI 7 không?
4. Nguồn EMSCAD và quyền sử dụng/đóng gói dữ liệu đã được xác nhận chưa?
