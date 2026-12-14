# Dashboard và các luồng luyện tập · 14/12/2026

Worktree `9fc4` · Nhánh `codex/flow-redesign-handoff` · HEAD `79bec37` · Base `origin/dev` tại `60b97c2`. Thay đổi cục bộ, chưa commit hoặc push.

## Phạm vi hiện tại

Người dùng đã quyết định gỡ Lộ trình học khỏi giao diện, giữ backend và dữ liệu. Tài liệu này thay thế phần giao diện của [lần nghiệm thu trước](FLOW_REDESIGN_VERIFICATION.md). Việc mở rộng chuỗi và huy hiệu sẽ bàn riêng.

- View bỏ trang lập kế hoạch và các liên kết trên trang chủ, thanh điều hướng, Dashboard, mục tiêu, tài khoản, JD, tổng kết và bài ôn. Phân tích JD nằm trong Luyện tập trên desktop và có tab riêng trên mobile. Liên kết cũ về Dashboard. Tệp giao diện cũ được giữ trong mã nguồn, không còn được dùng để dựng trang.
- Service tính số ngày có ít nhất một câu đã nộp từ thứ Hai đến Chủ nhật theo giờ Việt Nam. Có mục tiêu thì chia cho số ngày đã chọn, tối đa 100%. Khi chưa đặt mục tiêu thì chia cho 7, ghi rõ ngày trong tuần và giữ trạng thái chưa thiết lập.
- Controller truyền tỷ lệ qua `progress.week_share_percent`, giữ `progress.percent=null` khi thiếu mục tiêu. Dashboard và các lần làm mới chọn `include_study=false`. [Hợp đồng API](api_contract.md) ghi các trường được giữ lại và cách xử lý biểu mẫu cũ. Không đổi cấu trúc lưu trữ, không chạy thao tác xóa hay chuyển đổi dữ liệu.

## Kiểm tra thực tế

Chạy ứng dụng FastAPI trên loopback bằng CPython 3.11, SQLite riêng và dữ liệu giả lập. Dùng Chrome headless qua Playwright ở chiều rộng 1440, 390 và 320 px. Các lượt kiểm tra mobile dùng khung nhìn thu nhỏ và mô phỏng cảm ứng. Chưa thử trên điện thoại vật lý.

| Thao tác | Kết quả |
| --- | --- |
| Mở `/learning-path?language=java&configure=1` với kế hoạch Python đã áp dụng | Về [Dashboard](evidence/practice-ui/history-1440.png) và mở được bài làm gần đây. So sánh toàn bộ JSON từ `/api/learning-paths/active` trước và sau khi xem các trang và làm mới, kế hoạch và dấu `lesson:PY01` không đổi. Trình duyệt không gọi API Lộ trình. |
| Dùng bàn phím ở Dashboard | Mũi tên phải và Enter chuyển sang [điểm rubric](evidence/practice-ui/rubric-1440.png). Chọn ngày để lọc hoạt động, mở lịch năm và đóng bằng Escape. Giữ số câu, độ khó, điểm cần cải thiện, chuỗi và kỷ lục. |
| Nộp 6 câu trong cùng ngày, chưa chọn mục tiêu | Cùng một ngày luyện, hiển thị 1/7 và 14% ở [1440 px](evidence/practice-ui/week-1440.png), [390 px](evidence/practice-ui/week-390.png) và [320 px](evidence/practice-ui/week-320.png). Hiển thị thiếu bằng chứng khi câu trả lời không đủ để chấm. |
| Chọn mục tiêu tuần và lưu nháp | Một ngày đã luyện hiển thị [1/3 và 33%](evidence/practice-ui/goal-390.png) hoặc [1/1 và 100%](evidence/practice-ui/done-320.png). Trên 320 px, mở một câu, nhập nháp, chọn Lưu và thoát, quay về Dashboard rồi tiếp tục đúng phiên. Nội dung nháp và 100% vẫn còn. |
| Phân tích JD có yêu cầu và điểm cộng | [Trang JD](evidence/practice-ui/jd-390.png) mở thiết lập phỏng vấn mang đúng ID phân tích. Đã kiểm tra cả ba chiều rộng và chạm tab JD trên thanh dưới. |
| Mở [tổng kết](evidence/practice-ui/summary-1440.png) và [bài ôn](evidence/practice-ui/exercise-390.png) | Còn bài ôn, Mô phỏng và liên kết hồ sơ. Khi thiếu bằng chứng, trang ôn cho tự chọn câu trong Kho câu hỏi. Không còn nút lập lịch. |
| Đọc huy hiệu trước và sau khi tạo một phần thưởng cũ trong SQLite tạm | Trang VI và EN cho thấy 9 huy hiệu khi chưa có mốc cũ. Khi đã có `learning-milestone`, vẫn thấy mốc đã nhận, số lượng 1/10 và ngày nhận trong kho dữ liệu không đổi. Không mời thực hiện nhiệm vụ đã ẩn. |

Đã kiểm tra trang chủ, mục tiêu, cài đặt, hồ sơ, thông báo, huy hiệu và kho câu hỏi. Các màn hình kiểm tra không tràn ngang và không có liên kết tới trang đã ẩn. Ảnh là dữ liệu minh họa.

Kiểm tra bổ sung khi mở liên kết cũ lúc chưa đăng nhập cho thấy đích sau đăng nhập là `/dashboard`. Trên trang đã mở, bấm Làm mới sau khi nộp bài và sau khi đặt mục tiêu cập nhật thanh từ 0% lên 14% rồi 33%. Cả hai yêu cầu đều dùng `/api/dashboard?include_study=false`.

## Kiểm thử

- `node --test` với toàn bộ 14 tệp `test/**/*.test.cjs` đạt 100/100.
- `uv run --locked python -m pytest --assert=plain --tb=short -q` cho nhóm giao diện, ngôn ngữ và đăng nhập đạt 41/41.
- `uv run --locked python -m pytest --tb=short -rs` chạy đủ 523 trường hợp trong 232,87 giây. **520 đạt, 1 lỗi có sẵn, 2 bỏ qua**. Hai kiểm thử cần bật `DEMO_LIVE_TEST` và `E09_LIVE_TEST` để gọi AI thật. Số ca giảm một so với lần trước do bỏ một tham số kiểm thử trang đang được chọn trong menu. Kiểm tra chuyển hướng mới nằm trong `test/Control/test_learning_path.py`.
- [Kiểm thử nhãn demo](../test/test_consolidated_bugfixes.py#L1287) yêu cầu `v2-top-demo-row` trên trang thiết lập tiếng Anh. Chạy riêng `test_setup_context_aware_from_candidate_profile_and_jd_analysis_plus_shell_demo_scope` bằng cùng trình Python ở checkout sạch `958a` tại `60b97c2` cũng thất bại tại phép kiểm tra này ở dòng 1283. Giữ nguyên yêu cầu về nhãn demo.
- `git diff --check` đạt. Nhật ký cục bộ nằm ở `.local/practice-ui-complete.log`, `.local/practice-ui-node.log` và `.local/practice-ui-targeted.log`. Không đưa cơ sở dữ liệu, tài khoản hoặc nhật ký vào Git.

## Tổng kiểm tra sau khi hoàn tất Dashboard, chuỗi và huy hiệu

Báo cáo giao diện này lưu checkpoint ban đầu. Sau đó, nhánh tích hợp
codex/practice-streaks-v4 đã hoàn tất thay đổi và chạy bộ kiểm tra toàn dự án.

- uv run --locked python -m pytest --tb=short -rs: 539 đạt, 2 bỏ qua trong 246,61 giây. Hai trường hợp gọi dịch vụ AI thật cần bật riêng DEMO_LIVE_TEST và E09_LIVE_TEST.
- node --test trên 14 tệp JavaScript: 104 đạt. git diff --check sạch.
- Chrome headless ở 1440, 390 và 320 px: thanh tuần 1/3 ngày, 33%; huy hiệu Sửa bài tiến bộ 1/5; hộp thoại hỗ trợ Enter, Escape và trả tiêu điểm. Không có tràn ngang. /learning-path chuyển về Dashboard.
- [Nghiệm thu chuỗi và huy hiệu](STREAK_BADGES_VERIFICATION.md) · [Nghiệm thu luyện lại](REPRACTICE_VERIFICATION.md).
