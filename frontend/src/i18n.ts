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
  failed: ["Chưa thực hiện được. Kiểm tra thông tin rồi thử lại.", "That did not work. Check your details and try again."],
};
const pick = (n: 0 | 1) => ({ translation: Object.fromEntries(Object.entries(text).map(([k, v]) => [k, v[n]])) });
let saved: string | null = null;
try { saved = localStorage.getItem("lang"); } catch { /* storage unavailable */ }
i18n.use(initReactI18next).init({ resources: { vi: pick(0), en: pick(1) }, lng: saved ?? "vi", fallbackLng: "vi" });
export default i18n;
