# Thông báo

## Phạm vi

Trang `/notifications` hiển thị thông báo trong ứng dụng cho trình duyệt hiện tại
hoặc tài khoản đã đăng nhập. Dữ liệu nằm trong bảng SQLite `notifications`; bảng
được tạo tự động khi ứng dụng khởi động. Mỗi thông báo thuộc về một owner token
đã băm và có khóa sự kiện duy nhất để các lần xử lý lặp không tạo bản sao.

Thông báo được tạo từ các sự kiện đã xảy ra:

- Người học đăng ký tài khoản hoặc đổi mật khẩu.
- Phiên luyện kết thúc bình thường hoặc được kết thúc sớm.
- Đánh giá câu trả lời hoàn tất hoặc thất bại. Câu trả lời đã lưu vẫn được giữ
  nguyên khi đánh giá lỗi.
- Người học mở khóa một huy hiệu mới trong bộ sưu tập huy hiệu (`/badges`).

Không có nhắc lịch hay dữ liệu thông báo mẫu. Nếu chưa có sự kiện, trang hiển thị
trạng thái trống. Khi đăng ký, lịch sử thông báo ẩn danh được chuyển cùng lịch sử
luyện tập sang tài khoản.

## Hành vi giao diện

- Có bộ lọc theo phỏng vấn, đánh giá, tài khoản, huy hiệu; lọc chưa đọc; tìm trong tiêu đề
  và nội dung; đánh dấu một hoặc tất cả là đã đọc.
- Biểu tượng trên thanh điều hướng đọc số chưa xem từ `/notifications/unread-count`.
  Hai biểu tượng dùng chung một vùng thông báo cho trình đọc màn hình.
  Mảng `celebrations` trong cùng phản hồi được gộp thành một lời chúc.
  Khi có hộp thoại đang mở, giao diện đợi đến lúc đóng mới hiện lời chúc.
  Trang Huy hiệu và chế độ tập trung không hiển thị hoặc xác nhận lời chúc.
  Việc [xác nhận từng cấp](api_contract.md#danh-hiệu-ghim-và-lời-chúc-lên-cấp)
  không đánh dấu thông báo là đã đọc.
- Trang hiển thị tối đa 100 thông báo mới nhất và nêu rõ giới hạn khi có nhiều hơn.
- Thao tác cập nhật trạng thái chỉ nhận biểu mẫu cùng nguồn. Mở thông báo chỉ
  chuyển tới đường dẫn nội bộ đã lưu.
- Giao diện dùng màu, bề mặt, chữ và chế độ tối từ token chung của đồ án; bố cục
  tự xếp một cột trên màn hình hẹp.

## Ranh giới lỗi

Thông báo là dữ liệu phụ trợ. Lỗi ghi thông báo được ghi log và không làm mất kết
quả đánh giá, phiên luyện hay cập nhật tài khoản đã lưu. Lỗi truy vấn thông báo
không được dùng để thay đổi điểm hoặc nội dung câu trả lời.
