# Tài khoản và đăng nhập

## Phạm vi đã triển khai

- Đăng ký với họ tên/email/mật khẩu và đăng nhập tại `/auth/register` và `/auth/login`.
- Trang chủ `/` và kho câu hỏi `/question-bank` được xem công khai. API công khai chỉ
  gồm `GET /api/questions` và `GET /api/questions/{question_id}/preview`, không trả
  Rubric hay gợi ý. Người chưa đăng nhập không thể mở chi tiết đánh giá, tạo phiên,
  gọi API gợi ý hoặc xem hồ sơ, lịch sử, thông báo, phân tích JD và lộ trình học.
  Trang đăng nhập, đăng ký, trạng thái `/auth/me`, health và static assets cũng công khai.
  Trang riêng tư chuyển hướng `303` về đăng nhập; API riêng tư trả `401` với `login_url`.
- Cookie `interview_owner_id` tiếp tục là định danh sở hữu phiên; token tài khoản được
  ký HMAC để các lần đăng nhập sau nhận lại cùng dữ liệu trên thiết bị khác.
- Nếu trình duyệt đã có dữ liệu ẩn danh từ phiên bản cũ, đăng ký mới chuyển các phiên
  và hồ sơ năng lực gắn với cookie đó sang tài khoản. Đăng nhập tài khoản có sẵn không
  nhập dữ liệu ẩn danh của máy dùng chung.
- Trang `/auth/account` cho phép lưu tên hiển thị, số điện thoại, liên kết LinkedIn/GitHub,
  trường học, chuyên ngành, năm tốt nghiệp, kỳ học, kinh nghiệm và vị trí mục tiêu.
  Email đăng nhập chỉ đọc. Hồ sơ ứng viên nằm trong bảng `candidate_profiles`, tách
  khỏi `competency_profiles` được tính từ câu trả lời phỏng vấn.
- Liên kết LinkedIn chỉ nhận hồ sơ `/in/...`; GitHub chỉ nhận trang hồ sơ cá nhân.
  Số điện thoại, năm tốt nghiệp và kỳ học được kiểm tra tại Service trước khi ghi SQLite.
- Trang tài khoản hỗ trợ đổi mật khẩu sau khi xác minh mật khẩu hiện tại. Mật khẩu mới
  dùng chung chính sách độ dài 8–256 ký tự, blocklist và điểm dễ đoán; mật khẩu mới
  không được trùng mật khẩu hiện tại.
- Khi tạo tài khoản hoặc đổi mật khẩu thành công, ứng dụng thêm thông báo bảo mật
  trong [hộp thông báo](NOTIFICATIONS.md). Ghi thông báo không quyết định kết quả
  lưu tài khoản.
- Số chưa đọc và nội dung thông báo chỉ được truy vấn sau khi middleware xác thực owner token.
  Phản hồi chứa dữ liệu người dùng được đặt `Cache-Control: private, no-store`.

## Mục tiêu sau khi đăng ký

- Luồng đăng ký thông thường dẫn đến `/goals`. Nếu người học đang đi theo một
  liên kết cụ thể, ví dụ một câu trong kho, ứng dụng giữ đích đến an toàn đó.
  Đăng nhập lại không bắt người học thiết lập từ đầu. Người đã bỏ qua có thể
  đặt mục tiêu ở **Hôm nay** hoặc **Cài đặt & mục tiêu**.
- Người học chọn hướng Backend, bậc ứng tuyển và số ngày luyện mỗi tuần.
  Chỉ thao tác **Lưu mục tiêu** ghi vào bảng `practice_goals`, mỗi tài khoản
  có tối đa một dòng. Hướng và bậc ứng tuyển độc lập với kinh nghiệm hiện tại
  và ghi chú vị trí trong `candidate_profiles`. Không tự sửa hồ sơ hoặc phiên cũ.
- Sau lần lưu đầu tiên, người học có thể làm bài kiểm tra đầu vào 6 câu
  hoặc chọn **Để sau**. Việc bỏ qua giữ mục tiêu và không tạo phiên.
  Khi mở thiết lập phiên mới, lựa chọn tường minh có ưu tiên cao nhất,
  sau đó là phân tích JD hợp lệ, mục tiêu đã lưu và cuối cùng là hồ sơ ứng viên.
- Số ngày ban đầu áp dụng ngay cho tuần hiện tại. Thay đổi số ngày có hiệu lực
  vào thứ Hai kế tiếp theo giờ Việt Nam. Chọn lại số ngày đang áp dụng để hủy
  lịch đã hẹn. Các ngày đã luyện trong tuần vẫn được tính.

Xem [hợp đồng mục tiêu và tiến độ](api_contract.md#practice-goals) để biết
cách tính chuỗi ngày, xử lý biểu mẫu và dữ liệu trả về.

## Mật khẩu và phiên

- Mật khẩu dài 8–256 ký tự; Unicode được chuẩn hóa NFC. Cho phép khoảng trắng,
  cụm từ dài, dán và tự động điền; không áp quy tắc bắt buộc chữ hoa/chữ số/ký tự đặc biệt.
- Chặn mật khẩu phổ biến, mật khẩu chứa tên email và mật khẩu có điểm dễ đoán theo
  ước lượng cục bộ zxcvbn. Lưu hash Argon2id với
  19 MiB bộ nhớ, 2 lượt và salt riêng; không ghi password vào log hoặc database.
- Giới hạn 10 lần đăng nhập sai trong 15 phút theo email và địa chỉ kết nối. Bản ghi
  chỉ chứa fingerprint HMAC, được xóa sau một ngày.
- Cookie HttpOnly, SameSite=Lax, hết hạn sau 30 ngày, bật Secure khi ứng dụng nhận
  yêu cầu HTTPS. Khóa HMAC ngẫu nhiên được tạo tại `.local/.auth_signing.key` cho
  chạy local nếu không đặt biến môi trường; `.local/` nằm trong `.gitignore`.
- Với hosting, đặt `AUTH_SECRET_KEY` thành khóa ngẫu nhiên riêng tư (ít nhất 32 byte),
  bật HTTPS và cấu hình proxy để ứng dụng nhận đúng scheme HTTPS.

## Tài khoản demo cho fixture

README cung cấp một cặp thông tin đăng nhập công khai chỉ dành cho chạy fixture local.
Đặt `DEMO_ACCOUNT_EMAIL` và `DEMO_ACCOUNT_PASSWORD` cùng với
`EVALUATION_PROVIDER=fixture`. Ứng dụng chỉ khởi tạo tài khoản nếu email đó chưa có
trong database hiện tại; chế độ live từ chối cấu hình này. Database local bị loại khỏi
Git, vì vậy mỗi bản clone có tài khoản riêng và không chia sẻ hồ sơ người học.

## Giới hạn cần biết

Email/mật khẩu hiện chưa có xác minh hộp thư, khôi phục mật khẩu hoặc MFA. Vì vậy
đây là luồng tài khoản MVP cho chạy local; trước khi mở ứng dụng cho người dùng
thật hoặc lưu dữ liệu nhạy cảm cần bổ sung các luồng đó, dùng HTTPS và vận hành
blocklist mật khẩu vi phạm rộng hơn. Danh sách từ chối cục bộ và ước lượng zxcvbn
không thay thế việc tra cứu kho mật khẩu vi phạm mới nhất.

Vị trí mục tiêu hiện được lưu trong hồ sơ để hiển thị cho người học. Nó chưa điều
khiển bộ lọc câu hỏi hoặc lộ trình học; các tích hợp đó cần một contract nghề nghiệp
và bộ nội dung đã được duyệt riêng.

Ứng dụng không còn hỗ trợ Google Sign-In. Tài khoản chỉ tạo bằng Google ở phiên
bản cũ không thể đăng nhập bằng mật khẩu; cần một quy trình khôi phục có xác minh
email trước khi chuyển những tài khoản đó sang đăng nhập email/mật khẩu.

Các lựa chọn mật khẩu theo hướng dẫn NIST SP 800-63B-4 (độ dài, passphrase, cho
phép dán và không ép quy tắc thành phần) và khuyến nghị OWASP về Argon2id:
[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) và
[OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
