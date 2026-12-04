# Đồng bộ giao diện interviewUS — 29/11/2026

## Yêu cầu đã chốt

- Thiết kế lại toàn bộ kho câu hỏi theo nền sage, thẻ kem và xanh teal của app.
- Chi tiết câu hỏi nằm trong cửa sổ bo góc; thông tin bổ sung, rubric và gợi ý
  đóng mặc định, có thể mở độc lập. Giữ chức năng luyện một câu và tìm kiếm.
- Nhãn đầu trang, màu, kích thước khung, nút, thanh cuộn và trạng thái tương tác
  dùng cấu hình chung; bỏ tím trang trí, emoji và biểu tượng AI trang trí.
- Hoàn tác chiều cao 800px của cột chọn chặng. Tăng chiều ngang trên desktop;
  mobile vẫn chuyển thành danh sách ngang gọn.

## Hướng thiết kế

Giữ bảng màu người dùng đã chọn: nền `#E8EDE5`, thẻ `#F3F4EC`, bề mặt đọc
`#F8F8F1`, xanh chính `#0B4E4A`, xanh tương tác `#0A6E64`, chữ `#162626`.
Các giá trị màu chỉ khai báo trong `source/view/static/css/tokens.css`; dark mode
ghi đè token trong `theme.css`. Không khai báo màu riêng trong HTML kho câu hỏi.

Dùng Google Sans hiện có. Tiêu đề, mô tả, nhãn đầu trang và nút tuân theo cùng
thang chữ/khoảng cách. Màu đỏ/vàng chỉ dành cho lỗi và trạng thái có ý nghĩa.

Kho câu hỏi ưu tiên ba việc: chọn dạng câu → đọc đề → luyện tập. Banner đầu vào
gọn, ô tìm kiếm riêng, bộ lọc dạng thanh chọn có chỉ báo trượt. Thẻ câu hỏi cho
biết dạng, độ khó, kỹ năng và số tiêu chí; không dùng biểu tượng giả lập AI.
Cửa sổ chi tiết có đầu/cuối cố định và thân cuộn riêng; rubric trình bày thành
các tiêu chí đọc được trên điện thoại thay cho bảng rộng.

## Cấu hình và tái sử dụng

- `tokens.css`: màu, độ rộng app/sidebar/cột chặng/dialog, khoảng cách và chuyển động.
- `design_system.css`: nhãn đầu trang, cửa sổ, disclosure, scrollbar, khung trang.
- `partials/page_meta.html`: một cấu hình nội dung nhãn và ghi chú cho các tab;
  tất cả dùng macro `page_meta`, không tạo từng kiểu badge riêng.
- `question_bank.css`: chỉ bố cục đặc thù kho câu hỏi; dùng token/nút chung.
- `question_bank.js`: tìm kiếm, bộ lọc, kéo thanh chọn, mở/đóng dialog và render
  dữ liệu bằng DOM/textContent; không ghép HTML từ nội dung API.

Không thay đổi nội dung/rubric đã duyệt, công thức điểm, provider hay API luyện
tập. Đây là thay đổi View. Phân rã cấu hình/thành phần/hành vi; tái dùng mẫu
giao diện; trừu tượng hóa bằng token/macro; lọc câu hỏi bằng quy tắc xác định.

## Rà UX/UI và tiêu chí kiểm tra

Áp dụng `frontend-design` và `web-design-guidelines`, đối chiếu
[Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines/blob/main/command.md).

Các lỗi trước sửa: màu tím/gradient và xanh riêng trong `question_bank.css`;
HTML/JS có màu inline; dialog bằng div thiếu hành vi Escape/focus native;
rubric/hint mở hết và bảng tràn trên màn hình hẹp; khung kho câu hỏi giới hạn
1200px và có padding riêng; cột chặng bị kéo dọc 800px thay vì rộng ngang.

Kiểm tra sau sửa: màu sáng/tối, khung ngoài giữa các tab, tìm kiếm không dấu,
lọc/empty state, disclosure đóng mặc định, Escape/trả focus, bàn phím, lỗi tải
và thử lại, nội dung không bị hiểu thành HTML, kéo/scroll thanh lọc, mobile và
giảm chuyển động.

## Kết quả đã kiểm tra

- `uv run --locked python -m pytest -q`: **298 passed, 2 skipped**.
  Kiểm thử P06 đã được cập nhật từ mã màu cũ sang token chung theo yêu cầu mới.
- `node --test (Get-ChildItem test/view/*.test.cjs).FullName`: **40 passed**.
- Edge 1440×1000 và 390×844: tìm kiếm không dấu, lưu bộ lọc vào URL, empty state,
  chỉ báo lọc trượt, kéo chuột, thao tác mũi tên, disclosure đóng mặc định,
  Escape/trả focus, lỗi API/thử lại và mở bài luyện đều hoạt động.
- Kiểm tra dữ liệu có chuỗi HTML/script: hiển thị nguyên văn, không tạo thẻ hoặc
  thực thi script. Thân dialog cuộn riêng, đầu/cuối vẫn hiện, rubric không tràn.
- So sánh chín tab chính: khung nội dung có cùng vị trí ngang và chiều rộng;
  nhãn đầu trang cùng cỡ chữ/thành phần. Đã kiểm tra chế độ tối và giảm chuyển động.
- Cột chặng Java tại 1440px rộng khoảng 360px, cao tự nhiên; đã bỏ ép 800px.

### Rà theo file (đã xử lý)

- `source/view/static/css/tokens.css:8` — màu xanh chính và kích thước dùng chung.
- `source/view/templates/partials/page_meta.html:2` — nhãn các tab gom vào một map.
- `source/view/static/css/design_system.css:13` — kiểu nhãn chung.
- `source/view/static/css/design_system.css:85` — dialog native và khung bo góc.
- `source/view/static/css/design_system.css:112` — thanh cuộn dùng token, có trạng thái hover.
- `source/view/static/js/question_bank.js:153` — thông tin/rubric/hint là disclosure đóng mặc định.
- `source/view/static/js/question_bank.js:167` — render dữ liệu bằng DOM an toàn.
- `source/view/static/css/learning_path.css:290` — cột ngang dùng token chiều rộng.

Đây là rà UX/UI theo phạm vi thay đổi và các luồng nêu trên, không phải tuyên bố
đạt toàn bộ WCAG hoặc đã thử trên mọi trình duyệt.

## Chỉnh chung ở đâu

### Trạng thái lesson hoàn thành — 29/11/2026

Lesson hoàn thành dùng màu hổ phách ở thẻ, nút tròn, trạng thái và tiến độ;
nhãn tròn luôn giữ “LESSON” và số thứ tự. Bỏ đánh dấu trả về màu ban đầu.
Các màu `--lesson-completed-*` quản lý tại tokens/theme, hỗ trợ sáng/tối.

### Khung tiêu đề các trang — 29/11/2026

- Xóa banner kiểm tra đầu vào khỏi Kho câu hỏi theo yêu cầu mới nhất.
- Các tiêu đề chính dùng `.app-page-header`: nền surface, viền token, bo góc
  `--radius-xl`, padding `--page-header-padding`, tiêu đề `--page-title-size`.
  `.app-page-header__copy` giữ khoảng cách đều giữa nhãn, tiêu đề và mô tả.
- Áp dụng cả trang chính, lịch sử/hồ sơ, thiết lập, workspace, review, tổng kết,
  ôn tập và mô phỏng đang chạy. Giữ bố cục và hành động riêng từng trang.
- Chỉ thay đổi View; bộ khung nằm một chỗ trong `design_system.css`.
- Xác minh: 48 test View đạt; Edge đối chiếu 9 trang chính trên desktop ở sáng/tối,
  xác nhận cùng border-radius/background/padding/border/shadow/cỡ chữ/line-height;
  kiểm tra 390px không tràn khung và banner Kho câu hỏi không còn trong DOM.

### Tinh chỉnh khung câu hỏi — 29/11/2026

- Bổ sung tag ID đầy đủ ở danh sách và chi tiết, cho phép xuống dòng khi màn hình hẹp.
- Bốn dạng có bốn sắc riêng từ token chung: kiến thức xanh rừng, tình huống xanh
  dương, thuật toán hổ phách, lập luận hồng trầm. Nhãn chữ luôn đi cùng màu.
- Reader desktop rộng 70vw, chiều cao ổn định khi đổi tab; tablet/mobile dùng
  chiều rộng khả dụng. Tăng cỡ chữ đề bài và thông tin, giữ dòng đọc dưới 78ch.
- Chuyển tab bằng opacity/translate nhẹ; chế độ giảm chuyển động tắt hiệu ứng.
  Kiểm tra tiếp sau tinh chỉnh: 3 test template đạt. Edge xác nhận width 1008px
  tại viewport 1440px, 1344px tại 1920px; bốn palette sáng/tối khác nhau,
  cỡ chữ đề bài desktop trên 20px, vị trí/chiều cao dialog không đổi khi chuyển
  tab, animation có chạy và tắt khi reduced motion, ID không tràn tại 320/390px.
- Giữ palette sage/cream/forest teal và Google Sans từ token chung.
- Thẻ danh sách có vùng đề bài riêng, nhãn chủ đề rõ hơn và kỹ năng tách thành chip.
- Cửa sổ chi tiết có hai tab “Nội dung” / “Thông tin & nguồn”, mặc định mở Nội dung.
  Khung đọc đề: chủ đề/độ khó → nguồn/phiên bản → đề bài → kỹ năng;
  rubric và gợi ý vẫn đóng mặc định. Hai tab hỗ trợ phím mũi tên, Home/End.
- Chỉ định dạng phần nằm trong cặp backtick thành inline code bằng DOM an toàn;
  không sửa nội dung nguồn, không diễn giải lại đề hoặc tự tạo từ khóa nổi bật.
- View kế thừa token màu và kích thước cửa sổ chung. Controller bổ sung trường
  `source` vào list/detail từ registry hiện có; không đổi Model hay Service.
  Chi tiết payload ghi trong `docs/api_contract.md`.

Kiểm tra riêng cho lần chỉnh này: 10 test Controller/View đạt; `node --check`
và `git diff --check` đạt. Edge cục bộ đã kiểm tra desktop 1440px, mobile 390px,
sáng/tối, chuyển tab bằng chuột và phím mũi tên/Home, giữ focus khi đóng,
rubric/gợi ý đóng mặc định, nguồn/giấy phép thật và không tràn ngang.
Thử dữ liệu HTML giả và URL `javascript:`/`data:` xác nhận nội dung chỉ hiển thị
dưới dạng văn bản, không tạo liên kết thực thi.

1. **Màu:** `tokens.css`, bắt đầu từ `--brand-main-rgb` (11 78 74 = #0B4E4A).
   Dùng `--color-primary-solid` cho nút chính và `--color-primary` cho nhãn/liên kết.
   Dark mode ghi đè trong `theme.css`; không thêm mã màu vào từng HTML.
2. **Khung trang/cửa sổ:** `--layout-max-width`, `--layout-sidebar-width`,
   `--dialog-width`, `--dialog-gutter` và `--dialog-max-height` trong `tokens.css`.
3. **Cột chặng:** `--layout-phase-width` và `--layout-phase-width-compact`.
4. **Nhãn đầu trang:** sửa map `PAGE_META` trong `partials/page_meta.html`.
   Trang gọi `page_meta('tên_tab')`; trang lộ trình chỉ truyền ID để cập nhật tên
   ngôn ngữ. Hình thức nằm duy nhất ở `design_system.css`.
5. **Hint/rubric mới:** dùng `details.ui-disclosure`; không thêm thuộc tính `open`
   nếu muốn giữ mặc định thu gọn. Cửa sổ chi tiết dùng `app-dialog`.
6. **Câu hỏi:** các nhóm `--question-knowledge-*`, `--question-case-*`,
   `--question-algorithm-*`, `--question-reasoning-*` trong `tokens.css`;
   biến thể tối ở `theme.css`. `--question-dialog-width: 70vw` và
   `--question-reader-size` điều khiển khung đọc riêng; tablet/mobile tự thích ứng.
