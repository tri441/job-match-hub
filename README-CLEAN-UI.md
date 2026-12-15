# Frontend sạch theo phạm vi proposal

## Mốc so sánh

Mốc là thư mục `frontend/` trong `frontend_and_api.zip` mà bạn đã xác nhận là phase 5c + ui-polish. Đây là bản frontend đầy đủ, không phải patch; gói không bao gồm backend, migration, database, node_modules hoặc file build. Không tạo hay sửa branch Git nào; bản extras và các ZIP Phase 7 trước vẫn được giữ riêng.

## Tệp thay đổi so với ui-polish

Tệp sửa:

- `frontend/src/App.tsx` — gắn shortcut việc đã lưu vào shell.
- `frontend/src/pages/Jobs.tsx` — phân trang 8 việc mặc định / 10 theo ngành, reset trang khi đổi lọc, phát sự kiện sau khi lưu/bỏ lưu và gắn minh họa lọc tỉnh/thành.
- `frontend/src/pages/Profile.tsx` — minh họa trạng thái chờ/đang đọc, giữ nguyên logic upload/polling.
- `frontend/src/i18n.ts` — nhãn phân trang và thông báo vị trí tiếng Việt/Anh.
- `frontend/src/global.css` — CSS cho bốn thay đổi, kể cả reduced motion.

Tệp mới:

- `frontend/src/components/SavedJobsDock.tsx`
- `frontend/src/components/Pagination.tsx`
- `frontend/src/components/LocationIllustration.tsx`
- `frontend/src/components/CvProcessingIllustration.tsx`

Không thay đổi `frontend/src/api.ts` (SHA-256 mốc và bản sạch đều là `013505da5a721133a713d250670ec05e877830c9ce6e2b25d3b547bca2f67a00`), package.json hoặc lockfile. Không có route `/templates`, `/tools` hay thư mục `phase7/tools`. Bộ lọc địa điểm ban đầu đã có ở ui-polish, nên được giữ nguyên; hình tuyến đường chỉ minh họa, không lấy GPS. Dải danh mục và các chức năng có sẵn của ui-polish được giữ nguyên, không mang chatbot, dashboard hay công cụ extras sang bản này.

## Kết quả kiểm tra

- `npm ci`: thành công.
- `npm run build`: TypeScript `tsc --noEmit` và Vite thành công; 72 modules transformed.
- Môi trường chạy: Linux, Node v20.20.2; chưa chạy trên macOS hoặc kiểm thử E2E với API, worker và Safari.
- Kiểm tra source: không thấy route `/templates`, `/tools`, hoặc tham chiếu `phase7/tools`; đối chiếu hash `api.ts` khớp với ui-polish.
- `npm ci` báo 3 cảnh báo bảo mật dependency hiện có (2 moderate, 1 high). Không nâng dependency vì yêu cầu không thêm/đổi thư viện; chạy `npm audit` và xem xét bản sửa riêng trước khi triển khai.

## Cập nhật trên Mac

Sao lưu **cả thư mục** trước khi giải nén: ghi đè bằng `unzip -o` không xóa các tệp extras cũ. Thao tác sau để bản chính sạch mà không xóa extras (nhớ lưu thay đổi Git trước):

```bash
cd /duong-dan/toi/AI-Job-Match-Hub
git status --short
mv frontend frontend-extras-backup
unzip ~/Downloads/job-match-hub-clean-ui.zip 'frontend/*' -d .
cd frontend
npm ci
npm run build
npm run dev
```

Nếu `frontend-extras-backup` đã tồn tại, chọn tên backup khác. Không commit backup vào main. Kiểm tra `git status`/`git diff` kỹ trước khi commit, kể cả các tệp extras bị xóa khỏi main; backup/nhánh extras vẫn giữ riêng. Với backend và worker đang chạy, kiểm tra đăng nhập, lưu/bỏ lưu và huy hiệu, chuyển trang, đổi tỉnh/thành, upload CV trạng thái pending/processing, Việt/Anh, bàn phím và Reduce Motion. Số trang được chặn trong phạm vi hợp lệ khi số kết quả giảm.

`PHASE6-PLAN.md` đi kèm chỉ là kế hoạch AI 8 → AI 7 → AI 9, chưa triển khai code cho các AI đó.
