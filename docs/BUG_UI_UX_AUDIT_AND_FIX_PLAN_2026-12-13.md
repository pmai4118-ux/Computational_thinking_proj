# Sửa Markdown và lỗi liên quan trên nền dev

**Trạng thái: đã triển khai và kiểm tra ngày 13/12/2026.**

Phạm vi được điều chỉnh theo yêu cầu mới nhất: hoàn tác đợt merge mở rộng, lấy dev làm gốc và chỉ sửa Markdown cùng lỗi seed đang chặn khởi động.

## Nền mã nguồn

- Nhánh làm việc: change_markdown_style.
- Nền: origin/dev tại 6a396fd.
- Khôi phục layout, theme, template, timer, bộ lọc và logic ứng dụng theo dev.
- Trạng thái trước khi hoàn tác được giữ trong nhánh codex/backup-change-md-20261213-rollback và stash fb7b3fa9a3fbcb233aa637d5171de61d40404bf2.

## Sửa Markdown

| Vấn đề | Kết quả |
| --- | --- |
| Hướng dẫn thực hành hiện nguyên backtick | PY04 hiển thị X-API-Key thành inline code. |
| Tiêu đề thực hành hiện nguyên backtick | PY11 hiển thị docker-compose up thành inline code. |
| Lý do chọn lesson và xem trước kế hoạch xuất văn bản thuần | Dùng renderer cho chữ đậm, inline code, đoạn văn, danh sách, heading và liên kết. |
| Renderer thiếu heading và liên kết | Bổ sung cấu trúc DOM an toàn, kiểm tra giao thức URL và giữ nguyên nội dung fenced code. |
| Font của khối nội dung mới cần đồng bộ | Dùng font và token hiện có của dev; chỉ điều chỉnh kiểu hiển thị nội dung Markdown. |

Các điểm render được sửa trong [learning_path.js](../source/view/static/js/learning_path.js). Bộ định dạng nằm trong [markdown.js](../source/view/static/js/markdown.js). Bài làm và trích dẫn bằng chứng tiếp tục dùng cơ chế riêng để bảo toàn nội dung và offset.

HTML trong nội dung được hiển thị như văn bản. Liên kết hỗ trợ HTTP/HTTPS, đường dẫn cùng site và fragment; chặn javascript/data URL và protocol-relative URL. Catalog hiện tại không có bảng hoặc danh sách lồng nhau cần mở rộng.

## Sửa lỗi seed khởi động

Lỗi báo ở rubric.c02.closure_late_binding.en.v1 xảy ra vì nội dung tiêu chí đã thay đổi nhưng vẫn dùng version 1. Bản tiếng Việt đã tăng version, bản tiếng Anh bị bỏ sót.

- Tăng question và rubric tiếng Anh tương ứng lên version 2.
- Đồng bộ version trong question_families.
- Giữ hint version 1 và bổ sung ánh xạ version 2; sửa ký tự điều khiển trong hint hiện tại.
- Giữ nguyên cơ chế từ chối ghi đè nội dung đã có cùng ID/version.
- Bổ sung test khởi động với rubric cũ và kiểm tra bài trả lời cũ vẫn tham chiếu đúng version 1.

Database hiện tại đã có bản sao lưu tại .local/backups/seed-repair-checkpoint-20261213-112750.sqlite3. Đã thử trên bản sao rồi đồng bộ seed thật. Đối chiếu 18 bảng dữ liệu người học giữ nguyên, gồm 51 phiên và 36 bài trả lời tại thời điểm kiểm tra. Rubric version 1 và version 2 cùng được giữ lại; lần đồng bộ tiếp theo là no-op.

## Kiểm thử trên nền dev sau hoàn tác

| Kiểm tra | Kết quả |
| --- | --- |
| Toàn bộ JavaScript test/view/*.test.cjs | 91 đạt, 0 lỗi |
| Python về seed, question bank, bản địa hóa, lộ trình, lịch sử và bằng chứng | 105 đạt, 0 lỗi |
| Luồng trình duyệt chuyên biệt | 4 đạt, 0 JavaScript error |
| Python/Java × VI/EN × sáng/tối × desktop/mobile | 16 tổ hợp mở trang đạt |
| Khởi động bằng bản sao database cũ sau sửa, dùng mã nền dev | Đạt |
| Đối chiếu diff với dev cho layout, theme và logic phỏng vấn | Trùng với dev |

Các module Python được chạy: test_question_bank_import, test_seed_catalog, test_bilingual_question_bank, test_full_content_localization, test_ui_templates, test_session_history, test_u04_evidence, test_u05_summary, test_learning_path ở Service và Controller, test_python_learning_catalog và test_practice_goals.

Kiểm tra trình duyệt dùng tài khoản, database và provider fixture riêng. Nội dung lý do chọn bài có Markdown được đưa vào bằng phản hồi có kiểm soát; chưa xác minh qua provider AI thật.

## Bằng chứng và tái chạy

- [Script kiểm tra Markdown](../scripts/check_markdown_compat.cjs).
- [Kết quả trình duyệt](../../outputs/markdown-dev-2026-12-13/results.json).
- [Inline code trong bài học](../../outputs/markdown-dev-2026-12-13/inline-code-fixed.png).
- [Markdown trong lý do chọn lesson](../../outputs/markdown-dev-2026-12-13/personalized-markdown-fixed.png).

Đặt PLAYWRIGHT_MODULE_PATH tới một bản Playwright đã cài rồi chạy node scripts/check_markdown_compat.cjs. Script tự tạo server fixture trên cổng loopback riêng và dừng khi hoàn tất.
