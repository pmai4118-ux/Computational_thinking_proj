# interviewUS — Đối thoại mở

Biểu tượng chữ U tạo thành một khung hội thoại đang mở; dấu chấm ở giữa gợi
người đang trình bày. Đuôi hội thoại hướng về khoảng mở của chữ U.
Logo dùng hình học phẳng, không phụ thuộc font, gradient hay ảnh raster.

Đối tượng: sinh viên Backend Intern/Fresher luyện phỏng vấn tự luận tiếng Việt.
Giữ tên interviewUS và màu teal đang dùng. Những mô típ tránh: robot, đầu não AI,
sparkle, huy hiệu đảm bảo thành công, dấu ngoặc code.

Các hướng đã cân nhắc: chữ U hội thoại, hai dấu trích dẫn, hai bong bóng đối đáp,
chữ iU ghép, khung câu trả lời, hai trang ghi chú, đường nối bằng chứng, dấu xuống
dòng. Chọn U hội thoại vì giữ được liên hệ với tên, đọc được khi thu nhỏ và không
cần diễn giải dài. Các hướng trích dẫn và hai bong bóng được lưu trong concept SVG.

## Dùng trên website

- Bản chính: `source/view/static/img/interviewus-symbol.svg`, màu #0B4E4A.
- Bản tối: `source/view/static/img/interviewus-symbol-inverse.svg`, màu #97DECD.
- Favicon: SVG thích ứng màu hệ điều hành và PNG 32px dự phòng.
- Touch icon 180px, web icon 192/512px; manifest chỉ công bố bộ icon, không có offline cache.
- Header, trang đăng nhập và minh họa trang chủ gọi chung `partials/brand.html`.
- Tên bên cạnh dùng Google Sans hiện có; biểu tượng SVG không chứa chữ live.

Kích thước nhỏ nhất: 16px; trên header dùng 40px, auth 48px. Khoảng trống tối
thiểu quanh biểu tượng: 1/8 cạnh. Giữ tỷ lệ 1:1, không kéo dãn, thêm bóng hoặc
đặt lại logo trong ô gradient. Trên nền tối dùng đúng bản inverse.

## Tái xuất tài sản

Chạy `node scripts/export_brand.cjs` với `PLAYWRIGHT_MODULE_PATH` trỏ tới module
Playwright có sẵn và `CHROME_PATH` trỏ tới Chrome nếu cần. Script xuất PNG trực tiếp
từ SVG master và tạo `logo-preview.png` để kiểm tra ở nhiều kích thước.

Đây là logo do nhóm tự dựng cho dự án; chưa thực hiện tra cứu đăng ký nhãn hiệu.
