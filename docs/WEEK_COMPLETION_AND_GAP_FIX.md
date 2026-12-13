# Sửa tuần trống xen kẽ và giữ nhiệm vụ đã hoàn thành

Ngày: 13/12/2026. Phạm vi lượt triển khai này: tuần có việc liền nhau, trạng thái hoàn thành nhìn thấy được, giữ dữ liệu bài đã làm và báo các vấn đề V3 chưa giải quyết.

## Cách sửa

- Không trải ít nhiệm vụ ra toàn bộ thời hạn. Số tuần dùng cho nội dung không vượt số tuần cấu hình và được giới hạn bởi số nhiệm vụ/số ngày học hiện có; không tạo bài giả để lấp tuần dư.
- Sau khi gom các hoạt động khởi đầu, chuẩn hóa các tuần có việc thành dãy liên tục từ tuần 1; không còn tuần 2 trống nhưng tuần 4/5/6 có việc.
- Kế hoạch tasks-v2 cũ được đọc tương thích: chuẩn hóa nhãn tuần, giữ task ID, thứ tự buổi, trạng thái và con trỏ buổi. Ghi tuần cũ trong metadata khi cần; chỉ lưu bản chiếu sửa khi có thao tác ghi hợp lệ tiếp theo. Không sửa lịch sử bài nộp.
- Bài đã xong vẫn nằm trong lịch. Đổi số ngày của mục tiêu luyện mà làm dựng lại kế hoạch hiện tại không được loại các task đã xong khỏi lần dựng lại.
- Thêm tổng kết buổi/tuần/kế hoạch. Chỉ tuần có nhiệm vụ và tất cả đã xong mới được gọi Đã hoàn thành; tuần chưa từng được giao việc là Chưa xếp nhiệm vụ. Nếu đã xong toàn bộ phần được giao, vẫn hiển thị để xem lại.
- Đây là sửa có giới hạn, không coi toàn bộ thiết kế V3 đã được triển khai.

## Kiểm thử cần thực hiện

- Ít task hơn số tuần; có câu hỏi được gom về buổi đầu; tuần có việc không bị đứt đoạn.
- Kế hoạch cũ có việc tại tuần 1,4,5,7, có task đã xong và đang ở buổi giữa: đọc lại không mất task hoặc nhảy buổi.
- Xong hết một tuần/xong hết kế hoạch: task và nhãn hoàn thành còn hiển thị sau reload; không có nút sang buổi mới khi không còn việc.
- Đổi số ngày học sau khi đã hoàn thành bài: task đã xong không bị xóa.
- Desktop/mobile, nút Mở/Xem lại, trạng thái trống và những luồng chuyển buổi hiện có.

## Các vấn đề logic và phần V3 còn lại cần báo rõ

1. Chưa có thiết lập giờ/ngày + số ngày học riêng trong form; vẫn còn hours_per_week và dùng ngày từ mục tiêu luyện phỏng vấn.
2. Đóng buổi vẫn chưa xét khối lượng hoạt động/quỹ ngày đủ tốt; có thể còn một task trong một buổi. Bản sửa này chỉ xử lý tuần thưa/đứt đoạn, không nhận là scheduler V3 hoàn chỉnh.
3. Chưa tự ghi note cải thiện và replan ngày học tiếp theo sau mỗi phiên phỏng vấn có kết quả.
4. Chưa dời ngày từng buổi bị bỏ lỡ; hiện vẫn là week/day và con trỏ buổi.
5. Phạm vi toàn bộ còn theo track hiện có, chưa nâng thành xét đủ 12 lesson Python / 24 lesson Java.
6. Chưa thống nhất lịch cũ theo thời lượng với lịch nhiệm vụ; select_study_day vẫn có chỗ ép trạng thái lesson thành scheduled. Chưa có danh sách phần chưa xếp theo ưu tiên/thời hạn đúng thiết kế V3.
7. Chưa có milestone/progress riêng cho hoạt động dài; chưa có cơ chế note, fingerprint hồ sơ và coordinator replan bền vững.
8. Bỏ đánh dấu toàn lesson hiện chỉ gửi thay đổi lesson key, trong khi các unit/practice key đã đánh dấu riêng có thể vẫn ở server. UI và trạng thái sau reload có thể chưa thống nhất; cần test/xử lý riêng ở luồng tiến độ.
9. Áp dụng một kế hoạch mới là một lần chọn lại phạm vi/việc còn lại; chưa có cơ chế đưa nguyên lịch sử tuần đã hoàn thành của kế hoạch trước vào lịch tuần mới. Tiến độ bài vẫn ở repository/bản đồ, nhưng cần thiết kế lịch sử riêng thay vì ghép việc đã xong vào hôm nay.
10. Kế hoạch cũ đã bị bản code trước xóa nhiệm vụ mà không còn snapshot thì không thể khôi phục đúng tuần lịch sử chỉ từ điểm hoàn thành; không tạo ra lịch sử giả.

Thiết kế và 12 work item V3 đầy đủ: [ROADMAP_SCHEDULER_V3_PLAN.md](ROADMAP_SCHEDULER_V3_PLAN.md).

## Kết quả triển khai và giới hạn

- Đã sửa trên kế hoạch đang dùng: tuần có việc liền nhau, giữ trạng thái/task khi đọc kế hoạch cũ và khi dựng lại do số ngày mục tiêu thay đổi; giữ con trỏ buổi khi chỉ sửa nhãn tuần.
- Đã thêm plan_completed, completion_summary và week_summaries. UI giữ card/tile/buổi/nhiệm vụ đã xong với nhãn Đã hoàn thành và nút Xem lại, vẫn hiển thị sau reload. Không gọi tuần chưa giao việc là đã hoàn thành.
- Kế hoạch cũ tasks-v2 được đọc tương thích và giữ original_week khi nhãn tuần được sửa. Ngày hiển thị của các tuần được gán lại theo nhãn mới; metadata tuần cũ được giữ, lịch sử bài nộp không thay đổi. Bản chiếu chỉ được lưu qua thao tác ghi hợp lệ kế tiếp, không ghi DB tùy tiện trong GET.
- Không tuyên bố đã giải quyết toàn bộ 12 work item V3. Các mục còn lại phía trên được tách rõ với sửa đã làm.

Bằng chứng trình duyệt: [kế hoạch đã hoàn thành](../../outputs/daily-exit-2026-12-13/completed-plan-visible.png), [tuần đã hoàn thành](../../outputs/daily-exit-2026-12-13/completed-week-visible.png), [mobile](../../outputs/daily-exit-2026-12-13/completed-week-mobile.png).

## Kết quả kiểm thử

- 52 test Python đạt trong các nhóm daily schedule, chuyển buổi, mục tiêu luyện tập, learning path, template và Kho câu hỏi.
- 92 test JavaScript đạt. Sau chỉnh bảo toàn revision câu hỏi đã giao, chạy lại 9 test daily schedule/chuyển buổi đạt.
- Kiểm tra trình duyệt gồm 7 nhóm luồng: lịch theo nhiệm vụ; tuần có việc liên tiếp và đủ ô cấu hình; cập nhật mục tiêu; bài hoàn thành trước lịch và chuyển buổi; kế hoạch/tuần/buổi đã hoàn thành vẫn hiện sau reload; thoát không lưu; lưu và thoát. Có ảnh desktop/mobile và kiểm tra không tràn ngang.
- Không có lỗi JavaScript trong các luồng trình duyệt được kiểm tra. Các kết quả này không chứng minh những phần V3 chưa triển khai đã được xử lý.

Cập nhật sau bản này: xem [PACKED_STUDY_SCHEDULE_FIX.md](PACKED_STUDY_SCHEDULE_FIX.md). Đã thêm giờ/ngày và ngày học riêng, đóng buổi có giới hạn số hoạt động/thực hành, full catalog 12/24 và ẩn tuần dư. Danh sách vấn đề phía trên mô tả trạng thái tại thời điểm bản sửa tuần, không phải toàn bộ trạng thái mới nhất.
