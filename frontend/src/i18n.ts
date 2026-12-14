import i18n from "i18next";
import { initReactI18next } from "react-i18next";

// key: [Vietnamese, English]
const text: Record<string, [string, string]> = {
  register: ["Tạo tài khoản", "Create account"], login: ["Đăng nhập", "Log in"], logout: ["Đăng xuất", "Log out"],
  forgot: ["Quên mật khẩu", "Forgot password"], reset: ["Đặt mật khẩu mới", "Set a new password"],
  verify: ["Xác minh email", "Verify email"], email: ["Email", "Email"],
  password: ["Mật khẩu (ít nhất 10 ký tự)", "Password (at least 10 characters)"], role: ["Bạn là", "You are"],
  candidate: ["Người tìm việc", "Job seeker"], employer: ["Nhà tuyển dụng", "Employer"], admin: ["Quản trị viên", "Administrator"],
  consent: ["Tôi đồng ý cho hệ thống lưu email và dữ liệu tài khoản để cung cấp dịch vụ gợi ý việc làm. Đây là bản thử nghiệm của đồ án.",
            "I agree that my email and account data are stored to provide job recommendations. This is a student prototype."],
  send: ["Gửi liên kết", "Send link"], check: ["Kiểm tra email của bạn", "Check your email"],
  checkHint: ["Nếu địa chỉ hợp lệ, liên kết đã được gửi đến hộp thư.", "If the address is eligible, a link has been sent."],
  verified: ["Email đã được xác minh", "Your email is verified"], changed: ["Mật khẩu đã được đổi", "Your password has been changed"],
  signedIn: ["Bạn đã đăng nhập", "You are logged in"],
  bad_credentials: ["Email hoặc mật khẩu không đúng.", "Wrong email or password."],
  not_verified: ["Hãy xác minh email trước khi đăng nhập.", "Verify your email before logging in."],
  token_used: ["Liên kết này đã được dùng.", "This link has already been used."],
  token_expired: ["Liên kết đã hết hạn. Hãy yêu cầu liên kết mới.", "This link has expired. Request a new one."],
  token_invalid: ["Liên kết không hợp lệ.", "This link is not valid."],
  too_many_attempts: ["Bạn thử quá nhiều lần. Hãy đợi 5 phút.", "Too many attempts. Wait 5 minutes."],
  profile: ["Hồ sơ của bạn", "Your profile"], upload: ["Tải CV (PDF hoặc DOCX, tối đa 5 MB)", "Upload a CV (PDF or DOCX, up to 5 MB)"],
  education: ["Học vấn (mỗi dòng một mục)", "Education (one per line)"], skills: ["Kỹ năng (mỗi dòng một mục)", "Skills (one per line)"],
  experience: ["Kinh nghiệm (mỗi dòng một mục)", "Experience (one per line)"], location: ["Địa điểm mong muốn", "Preferred location"],
  salary: ["Lương mong muốn (triệu đồng/tháng)", "Expected salary (million VND per month)"], years: ["Số năm kinh nghiệm", "Years of experience"],
  visible: ["Cho phép nhà tuyển dụng xem hồ sơ", "Let employers see my profile"], save: ["Lưu hồ sơ", "Save profile"], saved: ["Đã lưu hồ sơ.", "Profile saved."],
  draft: ["Bản nháp đọc từ CV, chưa được lưu. Hãy kiểm tra và sửa trước khi lưu.", "Draft read from your CV, not saved yet. Check and edit it before saving."],
  pending: ["CV đang chờ xử lý…", "Your CV is waiting to be processed…"], processing: ["Đang đọc CV…", "Reading your CV…"],
  offline: ["Bộ xử lý CV chưa chạy. CV sẽ được đọc khi bộ xử lý hoạt động lại, bạn vẫn có thể nhập tay.", "The CV processor is not running. Your CV will be read when it is back; you can still type your details."],
  remove: ["Xóa hồ sơ", "Delete profile"], confirmRemove: ["Xóa vĩnh viễn hồ sơ và file CV?", "Permanently delete your profile and CV file?"],
  yes: ["Xóa vĩnh viễn", "Delete permanently"], no: ["Giữ lại", "Keep it"],
  no_text: ["Không đọc được chữ trong file (có thể là bản scan). Hãy nhập tay.", "No text found (it may be a scan). Please type your details."],
  unreadable: ["Không mở được file này.", "This file could not be read."], queue_unavailable: ["Hàng đợi xử lý chưa chạy. Hãy tải lại CV sau.", "The processing queue is down. Upload again later."],
  file_too_large: ["File lớn hơn 5 MB.", "The file is larger than 5 MB."], bad_file_type: ["Chỉ nhận file PDF hoặc DOCX hợp lệ.", "Only valid PDF or DOCX files are accepted."],
  forbidden: ["Trang này chỉ dành cho người tìm việc.", "This page is for job seekers only."],
  recommended: ["Gợi ý cho bạn", "Recommended for you"], all: ["Tất cả việc làm", "All jobs"], savedJobs: ["Việc làm đã lưu", "Saved jobs"],
  saveJob: ["Lưu việc", "Save job"], unsaveJob: ["Bỏ lưu", "Remove from saved"], empty: ["Chưa có việc làm nào ở đây.", "No jobs here yet."],
  noProfile: ["Tạo hồ sơ để xem điểm phù hợp. Đang hiện tin mới nhất.", "Create a profile to see match scores. Showing the newest jobs."],
  analysing: ["Phần ngữ nghĩa đang được tính, tạm tính 0 điểm. Tải lại sau ít phút.", "Semantic similarity is still being computed and counts as 0 for now. Reload shortly."],
  negotiable: ["Lương thỏa thuận", "Negotiable salary"], million: ["triệu đồng/tháng", "million VND/month"], minYears: ["Số năm yêu cầu", "Years required"],
  why: ["Vì sao có điểm này", "Why this score"], semantic: ["Độ tương đồng nội dung", "Content similarity"], skillsPart: ["Kỹ năng", "Skills"],
  experiencePart: ["Kinh nghiệm", "Experience"], locationPart: ["Địa điểm", "Location"], salaryPart: ["Lương", "Salary"], semanticPart: ["Độ tương đồng nội dung", "Content similarity"],
  matched: ["Kỹ năng khớp", "Matched skills"], missing: ["Kỹ năng còn thiếu", "Missing skills"],
  no_requirement: ["Tin không yêu cầu nên đạt tối đa.", "The job sets no requirement, so full points."],
  not_provided: ["Bạn chưa nhập nên không tính; trọng số đã quy về các mục còn lại.", "Not counted because you left it blank; its weight is shared among the others."],
  missing_profile: ["Hồ sơ chưa có thông tin này nên được 0 điểm.", "Your profile has no data for this, so 0 points."],
  job_not_found: ["Không tìm thấy tin này.", "Job not found."],
  failed: ["Chưa thực hiện được. Kiểm tra thông tin rồi thử lại.", "That did not work. Check your details and try again."],
};
const pick = (n: 0 | 1) => ({ translation: Object.fromEntries(Object.entries(text).map(([k, v]) => [k, v[n]])) });
let saved: string | null = null;
try { saved = localStorage.getItem("lang"); } catch { /* storage unavailable */ }
i18n.use(initReactI18next).init({ resources: { vi: pick(0), en: pick(1) }, lng: saved ?? "vi", fallbackLng: "vi" });
export default i18n;
