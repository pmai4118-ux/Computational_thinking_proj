# Nghiệm thu huy hiệu Sửa bài tiến bộ

Ngày 14/12/2026 · `codex/practice-streaks-v4` · nền `9581259`.

## Cách tính

Từ **Tổng kết → Điểm cần cải thiện**, mở một tiêu chí rồi chọn **Luyện lại câu này**. Có thể bắt đầu từ trang xem căn cứ hoặc từ đề xuất có bài gốc trên Dashboard. Phiên đơn hiển thị tiêu chí đã chọn. Sau khi nộp, tổng kết hiển thị điểm trước và sau cùng liên kết về đúng bản đã chọn.

- Khi người học mở từ A, hệ thống so A với lượt mới. Khi mở tiếp từ B, hệ thống so B với lượt mới. Luyện nhiều lần từ A chỉ đóng góp một lần. B có thể đóng góp riêng khi được chọn làm bài gốc. Các mốc Đồng, Bạc, Vàng và Kim cương lần lượt cần 1, 5, 15 và 30 bản nộp gốc.
- Chỉ cộng khi tiêu chí đã chọn tăng điểm, có căn cứ ở cả hai kết quả hoàn tất và hai bài dùng cùng phiên bản câu hỏi, rubric, hướng và ngôn ngữ. Điểm 0 có căn cứ khác với chưa đủ căn cứ. Chỉ tăng ở tiêu chí khác không được cộng.
- Ưu tiên nội dung gốc còn hoạt động. Nếu chỉ còn phiên bản cập nhật, người học vẫn được làm và lưu bài, có thông báo chấm riêng. Nếu không còn nội dung đã duyệt để luyện, thao tác dừng và bài gốc vẫn đọc được.
- Phiên độc lập từ kho câu hỏi và các phiên cũ thiếu liên kết không được ghép tự động. Giữ cách xét hai bản sửa cũ của cùng bài và các cấp đã trao. API luyện bằng câu hỏi khác vẫn ngừng hoạt động.

## Kiểm tra trên trình duyệt

Chrome headless qua Playwright trên Windows, dữ liệu minh họa và bộ chấm fixture trong SQLite riêng. Bản gốc được tạo với điểm 0 và có căn cứ. Bài mới được nhập và nộp qua giao diện. Màn hình hẹp được mô phỏng, chưa thử trên điện thoại vật lý.

| Luồng | Kết quả |
|---|---|
| [Tổng kết desktop](evidence/repractice/result-1440.png) | Mở tiêu chí bằng Enter, bắt đầu luyện lại bằng bàn phím, nộp câu trả lời. Tiêu chí khởi tạo đối số mặc định tăng từ 0/2 lên 2/2. Liên kết quay về đúng bản nộp và tiêu chí. |
| [Chọn tiêu chí](evidence/repractice/select-390.png) → [Làm bài](evidence/repractice/practice-390.png) → [Kết quả](evidence/repractice/result-390.png) | Ở 390 px, chạm để mở căn cứ, luyện lại rồi nộp tiếp từ cùng nguồn. Điểm vẫn tăng từ 0/2 lên 2/2. |
| [Huy hiệu trên mobile](evidence/repractice/badge-390.png) | Huy hiệu đạt Đồng và vẫn ghi 1/5 bài gốc sau nhiều lần tăng điểm từ cùng một nguồn. |
| [Dashboard](evidence/repractice/dashboard-1440.png) → [Thiếu căn cứ](evidence/repractice/missing-1440.png) | Gợi ý mở đúng bài và đúng tiêu chí. Bài mới nhắc đến tệp đính kèm không có trong phiên. Trạng thái `missing`, không tăng huy hiệu. |
| [Tổng kết tiếng Anh 320 px](evidence/repractice/result-en-320.png) | Đọc lại kết quả đã lưu sau khi khởi động lại, điểm 0/2 và 2/2 còn nguyên. Không tràn ngang. |

## Kiểm thử

[Xem hợp đồng API](api_contract.md) và [kiểm thử tích hợp](../test/Control/test_repractice.py). Các tình huống tự động gồm mở đồng thời, chọn lại A, luyện tiếp từ B, tăng sai tiêu chí, quyền sở hữu, phiên bản không khớp, thiếu bằng chứng, bản gốc còn hoạt động và chuyển sang bản mới khi bản cũ đã ngừng.

- `uv run --locked python -m pytest --tb=short -rs` có 539 kiểm thử đạt, 2 bỏ qua trong 246,61 giây ở toàn bộ dự án, sau review vòng cuối.. Hai kiểm thử dùng dịch vụ thật chỉ chạy khi bật `DEMO_LIVE_TEST` hoặc `E09_LIVE_TEST`.
- `node --test` với 14 tệp `*.test.cjs` dưới `test/` có 104 kiểm thử đạt.
- `git diff --check` không phát hiện lỗi khoảng trắng.
