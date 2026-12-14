# Chuỗi luyện tập và huy hiệu v4

Ngày 14/12/2026 · `codex/practice-streaks-v4` · nền `origin/dev` tại `9581259`.
Ảnh lấy từ ứng dụng đang chạy với dữ liệu tổng hợp trong SQLite riêng.

Các ảnh và kết quả dưới đây ghi lại bản v4. Bản cập nhật giao diện sau đó
giữ nguyên các ngưỡng, thay thanh phần trăm khi chưa có mục tiêu bằng số ngày
đã luyện và thêm [danh hiệu ghim cùng lời chúc lên cấp](BADGE_PROGRESS.md).

## Quy tắc và tiêu chí nghiệm thu

- Dùng ngày nộp bài theo giờ Việt Nam. Nộp nhiều câu trong ngày tính một ngày. Lưu nháp, mở phiên và xem kết quả không cộng ngày.
- Chuỗi tuần nằm trong khối thanh phần trăm. Mỗi tuần từ thứ Hai đến Chủ nhật chỉ cần một ngày nộp bài. Tuần này chưa luyện thì còn đến hết Chủ nhật để duy trì chuỗi trước đó.
- Thanh phần trăm lấy số ngày luyện trong tuần chia cho số ngày mục tiêu, tối đa 100%. Khi chưa đặt mục tiêu, mẫu số là 7 và giao diện ghi rõ chưa đặt mục tiêu.
- Chuỗi ngày nằm trên lịch. Chỉ những ngày đã nộp thuộc chuỗi đang duy trì có vạch cam và nhãn tương ứng. Nếu lần cuối là hôm qua, chuỗi còn hiệu lực đến hết hôm nay. Không có lượt bảo vệ chuỗi.
- Huy hiệu căn cứ vào kỷ lục hoặc tổng tích lũy. Đứt chuỗi không thu hồi cấp. Bốn cấp có tên, màu, số sao và ngưỡng. Mỗi huy hiệu được tính một lần. Giữ ngày nhận cũ, không phát lại thông báo khi tải lại.
- Chỉ tính tuần đạt cam kết khi biết mục tiêu có hiệu lực. Lần đặt đầu tính từ tuần hiện tại. Đổi số ngày có hiệu lực từ thứ Hai kế tiếp. Tài khoản cũ thiếu lịch sử mục tiêu bắt đầu theo dõi từ tuần nâng cấp. Chuỗi tuần vẫn dùng toàn bộ lịch sử nộp bài.
- Huy hiệu chặng Lộ trình đã nhận giữ liên kết cũ và hiển thị riêng như kỷ niệm. Không mở lại giao diện Lộ trình.

## Ngưỡng đang áp dụng

Bốn hàng đầu theo mẫu v4 đã duyệt. Các mốc còn lại là lựa chọn triển khai để mở rộng bốn cấp cho danh mục hiện tại. Có thể điều chỉnh tại [BADGE_TARGETS](../source/Model/badge.py). Mốc cao nhất của Khám phá chủ đề dùng 4 nhóm trong kho hiện tại.

| Huy hiệu | Đơn vị | Đồng | Bạc | Vàng | Kim cương |
|---|---|---:|---:|---:|---:|
| Ngọn lửa bền bỉ | ngày | 3 | 7 | 14 | 30 |
| Bền bỉ mỗi tuần | tuần | 2 | 4 | 8 | 16 |
| Giữ lời cam kết | tuần | 1 | 4 | 8 | 16 |
| Chăm chỉ luyện tập | ngày | 5 | 15 | 30 | 100 |
| Chinh phục câu hỏi | câu hỏi | 5 | 15 | 30 | 50 |
| Khám phá quyết định | lượt | 1 | 5 | 10 | 20 |
| Bắt đầu hành trình | câu trả lời | 1 | 10 | 30 | 100 |
| Được đánh giá | kết quả | 1 | 5 | 15 | 30 |
| Hoàn thành phiên đầu | phiên | 1 | 5 | 15 | 30 |
| Giữ nhịp học | ngày | 3 | 4 | 5 | 7 |
| Trả lời có căn cứ | câu trả lời | 1 | 5 | 15 | 30 |
| Sửa bài tiến bộ | bài gốc | 1 | 5 | 15 | 30 |
| Khám phá chủ đề | nhóm chủ đề | 1 | 2 | 3 | 4 |
| Năng lực đang lên | kỹ năng | 1 | 2 | 3 | 4 |

Hai bản dịch của cùng một câu chỉ đóng góp một lần cho Chinh phục câu hỏi. Một lượt Mô phỏng cần đi qua ít nhất một nhánh ngoài nút gốc. Năng lực đang lên cần ít nhất hai quan sát có thể đối chiếu. Thiếu bằng chứng không được quy thành điểm 0.

**Sửa bài tiến bộ** đã hỗ trợ luyện lại từ bài được chọn, với điều kiện điểm tiêu chí đích tăng. Mỗi bản nộp gốc chỉ được tính một lần. Xem [quy tắc và ảnh mới](REPRACTICE_VERIFICATION.md) thay cho ghi chú giới hạn và ảnh cũ của huy hiệu này.

## Kiểm tra ứng dụng

Chrome headless qua Playwright trên Windows, cả trình duyệt rộng và màn hình hẹp mô phỏng. Chưa kiểm tra trên điện thoại vật lý.

| Tình huống | Kết quả quan sát |
|---|---|
| [Dashboard 1440 px](evidence/streak-badges/home-1440.png) và [390 px](evidence/streak-badges/home-390.png) | 1/3 ngày, 33%, chuỗi 6 tuần. Mở tab rubric và chọn ngày bằng phím mũi tên rồi Enter. |
| [Lịch 390 px](evidence/streak-badges/calendar-mobile.png) | 5 vạch cam khớp 5 ngày liên tiếp trên lịch bốn tuần, lịch năm và API. Còn 2 ngày để đạt Bạc. |
| [Huy hiệu 1440 px](evidence/streak-badges/badges-1440.png) và [390 px](evidence/streak-badges/badges-390.png) | Từ Dashboard mở đúng huy hiệu ngày. Mở đủ 14 hộp chi tiết ở 1440, 390 và 320 px. Mỗi hộp có 4 hình, không tràn ngang. |
| [Chi tiết 1440 px](evidence/streak-badges/dialog-1440.png) và [320 px](evidence/streak-badges/dialog-320.png) | Đã đạt Đồng ngày và Bạc tuần. Escape trả tiêu điểm về nút mở. Nút đóng và đường dẫn đến cài đặt mục tiêu hoạt động. Kiểm tra thêm tiếng Anh ở 320 px. |
| [Tài khoản mới](evidence/streak-badges/nogoal.png) và [giao diện tối](evidence/streak-badges/touch-dark.png) | Cảm ứng mô phỏng 390 px. Tạo tài khoản, nộp 6 câu cùng ngày qua API, từ 0% lên 1/7 (14%). Lưu mục tiêu 1 ngày đạt 100%. Chuỗi vẫn là 1 ngày và 1 tuần. Tải lại vẫn có một cấp cam kết. |
| Mô phỏng | Chỉ mở cây chưa được huy hiệu. Chọn hai nhánh trong cùng lượt vẫn tính đúng một lượt, đạt Đồng. |

## Kiểm thử và mã liên quan

- `uv run --locked python -m pytest --tb=short -rs` trên Python 3.11.14 có 539 đạt, 2 bỏ qua sau 246,61 giây. Hai bài gọi AI thật cần bật riêng `DEMO_LIVE_TEST` và `E09_LIVE_TEST`.
- `node --test` với toàn bộ 14 tệp `*.test.cjs` dưới `test/` có 104 đạt, 0 lỗi.
- `git diff --check` không phát hiện lỗi khoảng trắng.
- [Kiểm thử chuỗi](../test/service/test_streak_tiers.py) bao gồm giao tuần và năm, đứt chuỗi, lịch mục tiêu cũ, đổi lịch và hủy thay đổi, trao cấp đồng thời và tách tài khoản.
- [Hợp đồng Dashboard](api_contract.md) mô tả các trường bổ sung. [Service mục tiêu](../source/service/practice_goal_service.py) tính chuỗi, [Service huy hiệu](../source/service/badge_service.py) xét cấp. Hai trang dùng [cùng mẫu SVG](../source/view/templates/partials/badge_v4.html).
