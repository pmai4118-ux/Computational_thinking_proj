# Đóng buổi học theo khối lượng, sửa tuần rỗng

- Thay chia đều task/tuần bằng đóng buổi liên tiếp theo quỹ ngày hiện có; nhiều phần đọc/thực hành có thể cùng buổi, giữ thứ tự tiên quyết do LearningPathService cung cấp.
- Thời lượng là tham khảo để đóng buổi, không là số giờ đã học. Hoạt động lớn hơn quỹ ngày được giữ nguyên và đánh dấu focused_activity; không cắt ra phần 1 phút hoặc tạo nhiệm vụ giả.
- Hết nội dung thì dừng, không giãn đến 12 tuần. Theo yêu cầu mới nhất, ẩn hẳn tuần không được giao buổi; tuần đã hoàn thành có nhiệm vụ vẫn hiện để xem lại. Có giải thích kế hoạch được xếp đến tuần nào.
- Nếu việc vượt hạn, hiển thị rõ số tuần vượt mục tiêu và cho xem phần vượt, không giấu nhiệm vụ. Cơ chế chọn phần quan trọng trong hạn thay vì vượt vẫn cần hoàn thiện theo V3.
- Chế độ full_track xét toàn catalog 12 lesson Python / 24 lesson Java; vẫn bảo toàn thứ tự tiên quyết và tiến độ.
- Phiên bản chữ ký mới chứa quỹ ngày. Lịch cũ được đóng lại, giữ task key, trạng thái và chuyển con trỏ đến buổi mới chứa việc đang học; không thêm câu hỏi mới chỉ vì nâng cấp thuật toán.
- Câu phỏng vấn được gán vẫn mở được từ gợi ý học; không buộc nhồi câu hỏi vào buổi đọc đã đầy.

## Kiểm thử

Fixture 90 phút với các hoạt động 20,35,15,30 phút phải có 3 hoạt động trong buổi đầu, 1 trong buổi sau; chỉ dùng tuần 1 dù chọn 12 tuần. Hoạt động dài riêng có lý do, không đặt quy tắc giả hai lesson lớn/buổi. Kiểm tra thay quỹ học, nâng cấp lịch cũ, hoàn thành và chuyển buổi, phạm vi full_catalog, tuần dư không bấm mở rỗng, desktop/mobile.

## Phần còn lại

Tự cập nhật ưu tiên ngày tới sau phỏng vấn; dời ngày bỏ lỡ; chọn phần trong hạn theo ưu tiên thay vì chỉ báo vượt; milestone thật cho nội dung dài. Không coi các phần đó là đã triển khai trong bản sửa này.

Danh sách buổi đổi sang hàng gọn: số thứ tự, tên buổi, số việc hoàn thành/tổng và gạch chân màu theme ở buổi đang chọn.

Bổ sung chống nhồi nội dung: tối đa 3 hoạt động, tối đa 1 thực hành/câu luyện và tối đa 2 lesson/buổi, cùng kiểm tra quỹ tham khảo. Đây là giới hạn chính sách cấu hình hiện tại, không là kết luận tối ưu cho mọi người học. Có regression cho 6 project bị định giá chỉ 5 phút: chúng phải ra 6 buổi khác nhau.
Theo yêu cầu mới nhất, ẩn tuần không có buổi; danh sách buổi dạng hàng gọn có gạch chân xanh ở buổi được chọn.

Form hiện dùng giờ/ngày (0.5–8 giờ) và số ngày học/tuần (1–7). Lưu daily_study_minutes/study_days_per_week riêng; API cũ hours_per_week còn đọc được, quy đổi lúc mở form cũ, không ghi đè mục tiêu số ngày luyện phỏng vấn. Quỹ ngày thật và số ngày này được đưa vào chữ ký để Apply/đọc lại đóng lịch đúng.

Kết quả kiểm tra: 56 test Python trong các nhóm lịch, mục tiêu, chuyển buổi, template/Kho câu hỏi đạt; 92 test JavaScript đạt. Giữ tương thích API cũ chọn target rõ ràng; UI chế độ Toàn bộ không gửi target thu hẹp. Quỹ ngày mới được dùng chính xác ở cấp phút khi lập kế hoạch; hours_per_week chỉ là trường tương thích.

Kiểm tra trình duyệt hoàn tất 8 nhóm luồng, gồm thao tác thật mở Tùy chỉnh, nhập 2 giờ/ngày, chọn 5 ngày/tuần, Xem trước và Áp dụng; API sau lưu trả đúng 120 phút/ngày và 5 ngày, không có ô tuần rỗng hay buổi vượt giới hạn số hoạt động.
