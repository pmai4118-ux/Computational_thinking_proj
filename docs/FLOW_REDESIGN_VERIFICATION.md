# Nghiệm thu Dashboard và Lộ trình học · 14/12/2026

> **Thay đổi phạm vi 14/12/2026** · [Nghiệm thu giao diện luyện tập](PRACTICE_UI_VERIFICATION.md) thay thế các yêu cầu và ảnh giao diện Lộ trình bên dưới. Đã gỡ trang này và các lối vào, giữ API và dữ liệu. Dashboard dùng thanh phần trăm theo tuần.

Worktree `9fc4` trên nhánh `codex/flow-redesign-handoff`, HEAD `79bec37`. Sau `git fetch origin dev`, `origin/dev` vẫn ở `60b97c2`. Thay đổi nằm trong working tree, chưa commit. Không sửa các nhánh PR #50–52, không push, mở PR hay merge.

Đọc [bàn giao gốc](FLOW_REDESIGN_HANDOFF.md), [đặc tả F01–F08](INTERVIEW_PRACTICE_REDESIGN_SPEC.md#tests) và [hợp đồng API](api_contract.md#liên-kết-kế-hoạch-học). Quyết định chốt sau bàn giao là Service phân loại yêu cầu từ JD gốc. Với lộ trình, AI chỉ ánh xạ vào danh sách cho phép và trích dẫn. Không gửi bài làm cho AI để lập lịch.

## Thay đổi theo MVC-S

- Model mô tả yêu cầu có trích dẫn, trạng thái bằng chứng và mức yêu cầu. Chế độ lập kế hoạch mặc định là `personalized`.
- Service xác minh vị trí trích dẫn trên JD, phân loại theo mục và mệnh đề, đối chiếu chủ đề với kỹ năng và học liệu đã duyệt. Chỉ tự chọn công nghệ khi JD bắt buộc duy nhất một công nghệ được hỗ trợ. Khi có mục tiêu hoặc kế hoạch do người học đã chọn, có thể trở về lựa chọn đó. Danh mục hiện có Python và Java.
- Service xếp bài, tiên quyết và lịch theo quỹ giờ. Giao diện gợi ý mục tiêu đầu tiên theo thứ tự Service trả về. Người học có thể chọn mục tiêu khác, tất cả mục tiêu phù hợp hoặc bài cụ thể. Nếu chưa có kết quả hay JD, sau khi chọn công nghệ có thể xem trước ba bài nền tảng.
- Controller trả căn cứ theo chủ sở hữu tại `GET /api/learning-paths/basis`. Khi thay kế hoạch, cần xem trước rồi xác nhận. Service kiểm tra lại căn cứ, phiên bản và tiến độ. Thao tác ghi tiến độ cần `language`. Các trang Dashboard, Lộ trình, liên kết từ JD và API client dùng chung dữ liệu này.
- Dashboard giữ các thống kê, ưu tiên phiên dở rồi đến nhiệm vụ của kế hoạch. Lộ trình tách phần việc đang làm, căn cứ và bản xem trước. Tiến độ chỉ tính các bài thuộc kế hoạch hiện tại. Tự đánh dấu hoàn thành không xác nhận năng lực.

## Thao tác trên trình duyệt

Chrome headless qua Playwright với ứng dụng chạy thật trên loopback, SQLite tách riêng, dữ liệu tổng hợp từ `scripts/seed_demo_showcase.py` và tài khoản thử mới. Dùng fixture chấm bài, JD ở chế độ `deterministic_only`. Kiểm tra 1440 × 900, 390 × 900, 320 × 900 px và mô phỏng chạm ở 390 × 844 px. Các bước chụp kiểm tra chiều rộng tài liệu không vượt khung nhìn. Ảnh trước thay đổi được giữ từ lượt đầu. Ảnh sau được chụp trong lượt nghiệm thu này.

| Màn hình | Desktop | Mobile |
| --- | --- | --- |
| Dashboard trước | [1440](evidence/flow-redesign/before-dashboard1440.png) | [390](evidence/flow-redesign/before-dashboard390.png) |
| Dashboard sau | [1440](evidence/flow-redesign/dashboard1440.png) | [390](evidence/flow-redesign/window-dashboard390.png) |
| Lộ trình trước | [1440](evidence/flow-redesign/before-learning-path1440.png) | [390](evidence/flow-redesign/before-learning-path390.png) |
| Lộ trình chưa chọn công nghệ | [1440](evidence/flow-redesign/learning1440.png) | [390](evidence/flow-redesign/window-learning390.png) |
| Có kế hoạch | [1440](evidence/flow-redesign/active1440.png) | [390, thao tác chạm](evidence/flow-redesign/window-touch-plan390.png) |

| Tiêu chí | Thao tác và kết quả đã quan sát |
| --- | --- |
| F01 | Dashboard có 50 bài trả lời mẫu. Đổi từ số câu sang [điểm rubric và độ khó](evidence/flow-redesign/rubric1440.png), chọn ngày, mở lịch năm rồi nhấn Escape. Vẫn có điểm cần cải thiện, dải 7 ngày, chuỗi hiện tại, kỷ lục, lịch bốn tuần và hoạt động. [Dashboard trống](evidence/flow-redesign/empty-dashboard1440.png) có lối mở kho câu hỏi. |
| F02 | [Tài khoản mới](evidence/flow-redesign/empty-learning1440.png) không có công nghệ được chọn. Lưu bản nháp rồi dùng Enter trên [Tiếp tục phiên](evidence/flow-redesign/window-resume390.png) mở cùng ID phiên với Dashboard ở cả ba chiều rộng. |
| F03 | Từ “Xếp lịch theo kết quả”, tiêu chí phân tích lỗi về tính nhất quán dữ liệu dẫn tới PY05. Hủy giữ ID, lịch và dấu hoàn thành cũ. Với 6 câu trả lời viện dẫn tệp đính kèm không có, [Dashboard](evidence/flow-redesign/no-proof-dashboard1440.png) hiển thị dấu “—”, [Lộ trình](evidence/flow-redesign/window-no-proof-plan390.png) giữ 12 tiêu chí chưa đủ bằng chứng. Chọn Python vẫn không có bài tự xếp và không thể áp dụng kế hoạch trống. |
| F04 | [JD có nhiều mức cùng dòng](evidence/flow-redesign/mixed1440.png) cho Python và SQL bắt buộc, Java và Redis ưu tiên, Docker chưa rõ khi có phủ định. Kubernetes thiếu học liệu. [JD chỉ ưu tiên Java](evidence/flow-redesign/window-neutral-jd390.png) giữ lựa chọn trống. JD ngoài quyền truy cập trả 404, vẫn mở được kế hoạch đã áp dụng. |
| F05 | Chọn Python, PY02, 1 giờ/tuần trong 1 tuần. [Bản xem trước](evidence/flow-redesign/focus-preview390.png) cần 410 phút, có 60 phút, thiếu 350 phút gồm 75 phút PY01 và 275 phút PY02. Có lý do học tiên quyết. [Tên bài đầy đủ ở 320 px](evidence/flow-redesign/window-title320.png). |
| F06 | Hủy bằng Escape hoặc nút hủy rồi tải lại, kiểm tra ID, lịch và tiến độ qua API. Hai tab xem trước 5 và 7 giờ/tuần. Áp dụng 7 giờ trước rồi gửi bản 5 giờ nhận [409](evidence/flow-redesign/conflict1440.png). Tab và Enter mở kế hoạch mới nhất, vẫn là 7 giờ. |
| F07 | Dashboard mở đúng mục đọc `unit:PY01-u1`. Đánh dấu PY01 đạt [1/2](evidence/flow-redesign/window-marked390.png). Áp dụng bản mới tạo ID khác, PY01 [vẫn được lưu](evidence/flow-redesign/window-retained390.png). Bản mới còn một bài PY02 nên hiển thị 0/1 và hai trang trỏ đến cùng việc tiếp theo. Trên màn hình cảm ứng giả lập, đổi JD hiện lời mời xem trước. Hủy giữ JD, ID và lịch ban đầu. |
| F08 | Thử Tab, Enter, Space, Escape, focus sau xem trước, mở bài, hủy, lỗi và tải lại. Kiểm tra chạm từ JD đến áp dụng, qua Dashboard mở bài và quay lại. Không thấy tràn ngang ở các bước đo. Chưa kiểm tra trên điện thoại vật lý hoặc trình đọc màn hình. |

## Kiểm thử tự động

- `uv run --locked python -m pytest --tb=short -rs` trên CPython 3.11.14 thu thập 524 test. **521 đạt, 1 lỗi, 2 bỏ qua**. Hai test gọi dịch vụ thật cần bật riêng `DEMO_LIVE_TEST` và `E09_LIVE_TEST`. Không gọi AI trực tuyến. Log ở `.local/redesign-full-python.log`.
- Lỗi tại [test_consolidated_bugfixes.py dòng 1283](../test/test_consolidated_bugfixes.py#L1283) kiểm tra lớp `v2-top-demo-row` trên trang thiết lập phỏng vấn tiếng Anh. Chạy riêng `test_setup_context_aware_from_candidate_profile_and_jd_analysis_plus_shell_demo_scope` bằng cùng Python trên checkout sạch `958a` tại `60b97c2` cũng thất bại ở cùng dòng. Giữ nguyên trang thiết lập và phép kiểm tra này.
- Chạy `node --test` với toàn bộ 14 tệp `*.test.cjs` trong `test/`. **100/100 đạt**. Log ở `.local/redesign-full-node.log`. `node --check` đạt cho `api_client.js`, `dashboard.js`, `learning_path.js`. `git diff --check` đạt.
- [Test API](../test/Control/test_learning_path.py) xác minh truy cập JD theo chủ sở hữu, cùng đầu vào cho cùng lịch và khóa xem trước, căn cứ đổi làm bản cũ hết hiệu lực và từ chối thay kế hoạch chưa xem trước. Giả lập danh mục mới có bài bị gỡ, chỉ giữ ID bài còn tương thích, loại dấu đọc và thực hành của phiên bản cũ. Thử thay phiên bản danh mục ở tầng API, không sửa danh mục đang dùng của trình duyệt.
- [Test Service](../test/service/test_learning_path.py) kiểm tra công nghệ, câu phủ định, nhiều mức yêu cầu, điểm mạnh, tiêu chí thiếu căn cứ và tiên quyết. [Test JD](../test/service/test_jd_analysis_pipeline.py) kiểm tra mã lạ và trích dẫn sai. Cấu trúc đầu ra ánh xạ từ AI từ chối trường mức yêu cầu và ID bài học.

Các tệp SQLite, log và ảnh bổ sung nằm cục bộ trong `.local`. Ảnh minh họa được chọn trong tài liệu này chỉ dùng dữ liệu giả lập.
