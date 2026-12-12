# Thiết kế Tổng quan và Thông báo

## Hôm nay và mục tiêu luyện tập — 12/12/2026

Sau đăng ký, màn hình đặt mục tiêu trình bày một quyết định mỗi bước. Cột xanh
thể hiện tiến trình, vùng trắng dành cho lựa chọn và nút tiếp tục. Màn hình nhỏ
dùng chỉ báo bước gọn phía trên. Lời mời làm bài đầu vào xuất hiện sau khi lưu.

Trang Hôm nay đặt việc cần làm tiếp theo lên đầu, ưu tiên phiên đang làm dở.
Vòng tiến độ đếm các câu riêng biệt. Cạnh đó là thanh tiến độ tuần, chuỗi hiện tại
và kỷ lục. Lịch bốn tuần chỉ xuất hiện trong Hoạt động luyện tập, chọn một ngày
để lọc danh sách bài nộp. Lịch cả năm mở khi được yêu cầu. Trên điện thoại, mục
tiêu tuần nằm trên vòng tiến độ để người học thấy ngay số ngày còn thiếu.

Giữ kiểu chữ hỗ trợ dấu tiếng Việt và các màu chung của ứng dụng. Dùng số lớn
cho kết quả, xanh đậm cho hành động chính và dấu kiểm kèm chữ khi đạt mục tiêu.
Hôm nay và Tài khoản dùng chung biểu mẫu chỉnh sửa. Quy tắc đếm ngày nằm trong
[hợp đồng dashboard](api_contract.md#practice-goals).

## Việc tiếp theo trong kế hoạch

Sau phiên đang làm dở, ưu tiên việc chưa xong trong kế hoạch cùng hướng.
Nút Học tiếp đi đến đúng mục đọc hoặc bài thực hành. Nếu chưa nộp hôm nay,
hiện thêm Luyện nhanh theo bài khi có câu phù hợp hoặc liên kết tới kho câu hỏi.
Hoàn thành tuần chỉ thay đổi ô mục tiêu. Học tiếp vẫn mở được sau khi đạt mục tiêu.

Trang Lộ trình dùng một dòng tiến độ tuần dẫn về Hôm nay. Người học xác nhận sau
khi xem trước quỹ giờ, bài đầu tiên và phần phải hoãn. Đánh dấu tự học chỉ thay đổi
lịch học. Tổng kết có đường về bài nếu câu vừa nộp khớp nhiệm vụ.

## Thiết kế trước khi có mục tiêu tuần

1. Thay ô chuỗi ngày ở hàng chỉ số bằng EXP. Mỗi câu hỏi riêng biệt đã trả lời tính 10 EXP. Nộp lại cùng câu không cộng thêm.
2. Gộp mục tiêu chuỗi ngày với chuỗi hiện tại và kỷ lục ngay dưới lịch hoạt động.
3. Đặt avatar chữ cái và tên tài khoản bên tiêu đề Tổng quan. Dùng nền xanh họa tiết và viền kép. Bấm avatar để mở hồ sơ.
4. Thiết kế Thông báo như hộp thư. Tiêu đề nền xanh đậm, bộ lọc cùng thanh tìm kiếm, nhóm theo ngày. Ưu tiên tiêu đề thông báo và làm rõ trạng thái chưa đọc.
5. Kiểm tra trên điện thoại và desktop ở chế độ sáng/tối. Dò tràn ngang, trạng thái lọc, đánh dấu đã đọc và cập nhật chỉ số.

## Kết quả triển khai và kiểm tra

- Khối kiểm tra nền tảng Backend đã trở lại màu xanh gốc từ Git, gồm cả nút và nhãn.
- Trang chi tiết đặt đề bài cạnh ô điểm trên desktop, xếp dọc trên điện thoại. Bỏ khung điểm mạnh trùng với danh sách tiêu chí bên dưới.
- Đã kiểm tra 8 bố cục hộp thư, 12 bố cục tổng kết và chi tiết, cùng 8 trang chính ở 390 và 1440 px. Các trang đã kiểm tra nằm trong chiều rộng màn hình.
- 18 kiểm tra dashboard và template đạt, gồm EXP sau câu đầu tiên và dữ liệu hai tài khoản độc lập.

## Vòng kiểm tra trình duyệt sau triển khai

Chạy Chrome với dữ liệu fixture trên localhost ngày 03/12/2026.

| Phạm vi | Cấu hình và kết quả |
| --- | --- |
| 8 trang chính | 32 lượt ở 320, 390, 768, 1440 px. Tải thành công, không tràn ngang. Tên và EXP ban đầu hiển thị đúng trên Tổng quan. |
| Thông báo | 8 bố cục sáng/tối. Tìm kiếm, xóa bộ lọc, chọn loại, đánh dấu một hoặc tất cả đã đọc đều đạt. |
| Tổng kết | 8 bố cục. Bốn thẻ câu hỏi, đóng mở nhận xét và nội dung dài đều đạt. |
| Chi tiết và căn cứ | 12 bố cục. Vị trí ô điểm, căn cứ, trích dẫn, điều hướng bằng bàn phím và hiển thị bài đã nộp đều đạt. |
| Lộ trình | 24 cấu hình Java/Python và sáng/tối. Thẻ bài học vừa khung, nút hôm nay căn phải, mở bài thành công. Màu banner đúng bảng màu sáng và tối. |

Phạm vi là kiểm tra trình duyệt tự động bằng dữ liệu thử trên máy local.

## Hồ sơ và hộp thư sau khi đối chiếu ảnh mẫu
- Ảnh bìa ngang phủ hết chiều rộng phần hồ sơ. Avatar tròn chồng lên mép bìa. Hai nút đổi bìa hoặc avatar mở trình chỉnh sửa có xem trước, đổi viền, chọn nền, lưu, hủy và khôi phục mặc định.
- Tùy chỉnh lưu theo tài khoản trong trình duyệt. Ảnh được thu nhỏ trước khi lưu.
- Trang Thông báo đưa bộ lọc lên trước ô tìm kiếm, làm rõ mục đang chọn và tách các thông báo theo ngày với trạng thái chưa đọc có màu nền riêng.
