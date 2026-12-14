# Cải thiện phỏng vấn và sidebar từ dev

Nhánh: `codex/dev-interview-sidebar-ux`, nền `origin/dev` (`d15351f`).

## Phạm vi

1. Thoát phỏng vấn: tiếp tục, lưu và thoát, thoát không lưu; trở về `/interview`. Lưu để tiếp tục phiên sau. Không lưu phải bỏ phiên dở: xóa phiên chưa có bài nộp; đóng phiên có bài nộp và bảo toàn các bài đã nộp. Lần bắt đầu sau tạo session ID mới từ câu đầu. Xử lý lỗi trước khi rời trang.
2. Kho câu hỏi: trạng thái đã làm/chưa làm dựa trên bài đã nộp của đúng người dùng, kể cả biến thể VI/EN cùng câu; bộ lọc ở bên phải hàng độ khó, kết hợp các bộ lọc hiện có.
   Bổ sung: tab Lịch sử trả lời trong chi tiết câu hỏi, bài mới nhất trước, nội dung giữ in đậm và link mở bài/kết quả; tải khi chọn tab, có phân trang và thử lại.
3. Chấm bài: dùng tiến độ thực (số câu có kết quả); trạng thái chờ rõ ràng, giữ bài khi lỗi, hỗ trợ thử lại và giảm chuyển động.
4. Cài đặt nhanh: cùng kiểu hàng điều hướng, icon, khoảng cách và trạng thái với thông báo; giữ theme, ngôn ngữ và âm thanh hiện có.
5. Menu người dùng: liên kết tài khoản và nút đăng xuất trình duyệt ở cuối menu; gỡ nút khỏi mật khẩu/bảo mật. Dùng POST đăng xuất hiện có.

## Cách triển khai

- Phân rã: luồng thoát, trạng thái câu hỏi, chấm bài, sidebar/menu.
- Nhận diện mẫu: tái sử dụng dialog, activity và token giao diện hiện có của dev.
- Trừu tượng hóa: trạng thái đã nộp khác bản nháp; trạng thái AI khác điểm rubric.
- Thuật toán: lấy bài nộp theo chủ sở hữu → ánh xạ family câu hỏi → lọc kết hợp; tuần tự hóa lưu nháp trước khi thoát.
- Giữ MVC-S; không thay công thức chấm, seed, dữ liệu bài nộp hoặc cấu hình deploy.

## Kiểm thử nghiệm thu

- Backend: bản nháp không tính đã làm; đã nộp có tính, tách người dùng, biến thể ngôn ngữ; đăng xuất xóa cookie đăng nhập của trình duyệt.
- Browser: lưu/không lưu/lỗi lưu, điểm đến sau thoát, lọc kết hợp và tải lại; chấm đang chờ/hoàn thành/lỗi; menu bàn phím/Escape, mobile, dark mode.
- Chạy các bộ kiểm thử liên quan, sửa lỗi phát hiện và ghi kết quả thực tế bên dưới.

## Kết quả

- Đã triển khai các mục trên, bổ sung lịch sử trả lời theo yêu cầu tiếp theo.
- Bổ sung: đề bài rộng toàn hàng; code/ràng buộc chia 60/40 trên desktop, xếp dọc trên mobile. Dùng chung bộ tô màu cú pháp và số dòng với đề gốc, không đổi văn bản mã.
- Skills đã áp dụng: `technical-interview-assistant`, `ui-ux-pro-max` (feedback/progress), `python-testing-patterns`, `playwright-cli`/Playwright.
- Sau khi đồng bộ dev mới nhất: 70 kiểm thử Python/view đạt; bộ JavaScript 110/110 đạt. Đã sửa fixture Hub thiếu `documentElement`/`FormData.getAll` và kỳ vọng aria-label dashboard cũ (đã tái hiện lỗi trên dev gốc).
- Browser fixture đạt 7 nhóm luồng: lưu/thoát và tạo ID phiên mới sau khi không lưu; lỗi lưu; code 60/40; tag/lọc và lịch sử trả lời; sidebar/menu/đăng xuất; tiến độ chấm; cách ly tài khoản. Kiểm tra 320/390/1440 px, sáng/tối, Escape và trả focus; không có lỗi JavaScript ở các luồng chạy.
- Chạy lại: `uv run --locked python -m pytest -q test/Control/test_interview_sidebar_ux.py test/view/test_u03_workspace.py test/view/test_u04_evidence.py test/view/test_session_history.py test/view/test_js_contracts.py`; browser: `node scripts/check_interview_sidebar_ux.cjs` với `PYTHON_PATH`, `PLAYWRIGHT_MODULE_PATH`, `CHROME_PATH` trỏ tới bộ công cụ cài sẵn.
- Ảnh và báo cáo browser lưu ở `.local/interview-sidebar-ux/`. Kiểm thử dùng SQLite/tài khoản tổng hợp riêng; trạng thái chờ/lỗi được điều khiển để kiểm tra UI. Chưa gọi AI thật, chưa merge/deploy lên dev. Không phát hiện lỗi còn mở trong phạm vi các luồng đã kiểm thử.
