# interviewUS — chỉnh giao diện, logo và UX

Ngày thực hiện: 30/11/2026. Phạm vi: website local trong repository này.

**Điều chỉnh cuối theo người dùng:** khôi phục bố cục và CSS trang chủ từ HEAD
trước vòng thiết kế này. Giữ hero, preview và các thẻ công cụ như cũ; giữ logo
mới, favicon và các sửa lỗi Tổng quan/footer. Hai câu mô tả viết mã trên trang
chủ vẫn được sửa cho đúng phạm vi tự luận. Các mục mô tả phương án trang chủ
mới và ảnh home trong phần audit bên dưới là lịch sử của phương án đã thu hồi.
Trang chủ tiếp tục tải `homepage.colors.css` và `homepage.utilities.css` như cũ.
Kiểm tra lại trực tiếp trên cổng 8000 sau khi khôi phục: hero và 4 thẻ công cụ cũ
hiện đúng, footer 24px, không tràn ngang tại 320/390/768/1440px, không lỗi JS.
Ảnh cuối: `../../outputs/brand-ux/home-restored.png`.

## Định hướng trước khi triển khai

- Sản phẩm: giúp sinh viên Backend Intern/Fresher luyện giải thích kỹ thuật bằng tiếng Việt.
- Tính cách: điềm tĩnh, có căn cứ, dễ tiếp cận.
- Bối cảnh: buổi luyện phỏng vấn, câu trả lời và ghi chú phản hồi.
- Điểm nhấn: ví dụ đối chiếu câu trả lời với tiêu chí; logo hội thoại.
- Dấu hiệu nhận diện: hai nét hội thoại đối đáp tạo khoảng âm chữ U.

Giữ tên interviewUS, màu teal #0B4E4A, font Google Sans hỗ trợ tiếng Việt,
Material Symbols hiện có. Nền #F4F6F5, giấy #FFFFFF, chữ #162626,
chữ phụ #4B5D5B, đường phân cách #D6DFDD; dark mode dùng token tương ứng.
Không dùng ảnh trang trí: nội dung luyện tập là hình minh họa chính.

Trang chủ gồm giới thiệu lệch cột với ví dụ luyện tập, các công cụ hiện có và
hành động bắt đầu. Nội dung canh trái; mobile đọc từ tiêu đề đến hành động rồi
ví dụ. Mỗi màn hình giữ một hành động chính. Điều chỉnh dùng chung nằm ở View,
không thay Controller, Service, Model hay hợp đồng API.

## Audit và các hạng mục cần sửa

| Vị trí | Hiện trạng | Cách sửa |
| --- | --- | --- |
| Header và auth | Chữ iU trong ô màu thay logo | SVG hình học, cùng tài sản dùng ở mọi nơi |
| Head | Chưa có favicon và touch icon | SVG favicon, PNG icon và manifest |
| Trang chủ | Khẩu hiệu chung, nhiều badge, chip và nhãn lặp | Tiêu đề mô tả việc luyện tự luận, ít lớp nhãn |
| Trang chủ | Mô tả viết mã trái đặc tả hiện hành | Nội dung tự luận, không hứa chạy/chấm code |
| Trang chủ | Robot, dấu verified trang trí | Ví dụ câu hỏi, câu trả lời và tiêu chí có nhãn minh họa |
| Thẻ công cụ | Bốn thẻ giống nhau, nhiều gradient và bóng xanh | Phân cấp công cụ chính, mặt phẳng và viền dịu |
| Shell và các trang | Badge trên tiêu đề, nền màu và bóng lặp | Thống nhất khoảng cách, kiểu chữ, các bề mặt trung tính |
| Tương tác | Chuyển động và trạng thái thiếu thống nhất | Phản hồi nhấn, hộp thoại, focus; giảm chuyển động theo hệ điều hành |
| Mở trang | Chưa có dấu hiệu nhận diện mới | Logo có sẵn từ HTML, xuất hiện ngắn cùng nội dung, không chặn thao tác |

## Quy tắc giữ giao diện có chủ đích

1. Phân rã: sửa shell, nội dung trang chủ, logo và tương tác thành các phần rõ ràng.
2. Nhận diện mẫu: dùng chung trạng thái nút, focus, dialog và các bề mặt trên toàn app.
3. Trừu tượng hóa: màu và motion dùng token; logo là một asset, không vẽ lại từng trang.
4. Thiết kế thuật toán: hiệu ứng phản hồi theo thao tác thật; không mô phỏng tiến độ AI.

Khoảng cách theo bội số 4px. Nút 8px, thẻ 12px, panel 16px. Chữ 400/500/600,
sentence case. Hiệu ứng chỉ opacity/transform, feedback 140ms, dialog 200ms,
mở trang 360ms. Tôn trọng `prefers-reduced-motion`, giữ nội dung khi JS lỗi,
không thêm splash che trang hoặc thời gian chờ giả. Không làm thay đổi bài làm,
retry, điểm rubric, provenance và bước làm rõ mục tiêu.

## Skills và nguồn

Cài vào `../.agents/skills` của workspace bằng Codex skill-installer:

| Thư mục | Nguồn | Commit |
| --- | --- | --- |
| un-slop (tên upstream: unslop) | https://github.com/heydamir/unslop/tree/620163eedb3529d9cd23a3994ed8d287d06f760d/skills/unslop | 620163eedb3529d9cd23a3994ed8d287d06f760d |
| logo-design | https://github.com/kaankiziltug/logo-design-skill/tree/e9eaddc07895575253d6663320354a708f53e955/skills/logo-design | e9eaddc07895575253d6663320354a708f53e955 |
| ux-design | https://github.com/flitzrrr/frontend-design-skills/tree/d607ba305bf606605de9382609864a69ad92699b/skills-src/ux-design | d607ba305bf606605de9382609864a69ad92699b |

Unslop: Damir Sokolovsky (@heydamir), CC BY 4.0. Giữ ghi công trong bản skill
đã tải. Các nguồn là hướng dẫn thiết kế, không phải phụ thuộc runtime.
Áp dụng luồng làm nhanh theo yêu cầu “triển khai luôn”; không tạo quy trình
nghiên cứu người dùng giả và không tuyên bố đã phỏng vấn người học.

## Kiểm tra và bàn giao

Đã triển khai vào app local có sẵn tại **http://127.0.0.1:8000**. Health trả
`status=ok`, `provider=antigravity`. GET trang chủ và SVG logo trả 200; trang chứa
tiêu đề, logo và favicon mới. Chỉ xác minh provider đang cấu hình, không thực hiện
đánh giá trả phí để thử một thay đổi giao diện.

### Các thay đổi đã thực hiện

- Khoảng cách: giảm nhiều lớp nhãn; đầu trang dùng chung có phân cách và khoảng đệm;
  riêng Tổng quan dùng grid với padding 24px desktop, 20px mobile.
- Màu: chuyển bề mặt sáng sang dải trung tính, giữ teal cho thao tác và semantic
  colors cho trạng thái; bỏ gradient trang trí ở tổng kết, học tập và dashboard.
- Icon: dùng bộ Material Symbols sẵn có; bỏ robot, huy hiệu và mã iU giả logo ở auth.
- Nội dung: trang chủ nói rõ luyện tự luận; thay lời hứa Big Tech và khẩu hiệu chung;
  ví dụ hội thoại ghi rõ minh họa, không gán điểm cho câu trả lời mẫu.
- Kiểu chữ: giảm các weight 700–900 về 600; giữ font và tiếng Việt; bỏ uppercase
  bằng CSS. Màu chữ theo vai trò, không dùng gradient text ở số liệu tổng kết.
- Bố cục: trang chủ dùng ví dụ câu trả lời làm điểm nhấn, danh sách công cụ phân cấp;
  các trang auth dùng nhận diện mới và nội dung học tập thay ảnh AI trang trí.
- Chi tiết: logo SVG master có bản sáng/tối, favicon, PNG 32/180/192/512 và manifest;
  mỗi instance có kích thước rõ ràng, **footer cố định 24px**.
- Visual: ảnh sản phẩm thật được thay bằng ví dụ HTML có nhãn, văn bản vẫn chọn được.
- Motion: một hiệu ứng vào trang 360ms, phản hồi nhấn 140ms, mở dialog 200ms;
  invalid field được đánh dấu theo native validation. Không thêm request nền,
  thay đổi bài làm hoặc thời gian chờ giả.

Theo phản hồi ảnh chụp của người dùng, đã sửa riêng: footer bị phóng logo theo
kích thước SVG gốc; đầu trang Tổng quan bị trải rộng và thiếu khoảng đệm. Tiêu đề
mới là “Tổng quan luyện tập”; không còn câu chào dài chiếm hai dòng.

### Kiểm tra giao diện

`node scripts/check_brand_ux.cjs` **PASS** trên server fixture riêng, database
`.local/brand-preview.sqlite3`, tài khoản thử dùng email `example.test`:

- 38 lượt kiểm tra trang/viewport: public ở 320/390/768/1440px; 11 trang đã đăng
  nhập ở 390/1440px. Không tràn ngang, không có ảnh hỏng hay lỗi JavaScript.
- SVG favicon, icon PNG và manifest đều trả 200.
- Logo footer đúng 24px; đầu trang Tổng quan có padding và cao dưới 220px desktop.
- Skip link hoạt động; dialog mở/đóng bằng Escape; dark mode giữ qua reload;
  chế độ giảm chuyển động không chạy entrance; entrance bình thường tự kết thúc.
- `node --test test/view/*.test.cjs`: **40 passed**.
- `python -m pytest -q test/test_api_contract.py test/Model test/service/test_learning_path.py`:
  **27 passed**. Cập nhật test token hiện có theo palette mới.
- `node --check source/view/static/js/ux.js` và `git diff --check`: đạt.

Ảnh trước: `../../outputs/brand-before.png`. Ảnh sau và báo cáo JSON:
`../../outputs/brand-ux/` gồm home sáng/tối/mobile, login, dashboard, learning-path,
`footer-dark.png`, `dashboard-header-dark.png`, `checks.json`.

### Kiểm tra toàn bộ Python và giới hạn

Đã chạy cùng bộ pytest trên bản HEAD gốc trong `.local/brand-baseline` và bản sửa:

| Phiên bản | Passed | Failed | Errors | Skipped |
| --- | ---: | ---: | ---: | ---: |
| HEAD gốc | 201 | 92 | 16 | 3 |
| Bản sửa UI | 202 | 92 | 16 | 2 |

So sánh theo từng test ID: **không có failure/error mới**. Một ca kiểm tra Git
ignore được skip ở bản tạm vì bản tạm không có `.git`, nhưng pass ở checkout thật.
Nhiều lỗi cũ là fixture chưa đăng nhập khi gọi API riêng tư (401); các lỗi này
không được coi là đã khắc phục trong lần sửa UI. Không tắt bảo vệ đăng nhập để
làm xanh bộ test. Bằng chứng: `../../outputs/brand-ux/python-comparison.json`;
JUnit đầy đủ nằm trong `.local/brand-final-results.xml` và thư mục baseline.

Logo đã render và quan sát ở 16/24/32/48/96px, sáng/tối; SVG audit không có lỗi
chặn xuất bản. Thư mục `docs/brand` chứa preview, hai hướng thay thế và hướng dẫn
sử dụng. Chưa thực hiện nghiên cứu người dùng hoặc xác minh nhãn hiệu.

Các tài sản homepage CSS `homepage.colors.css` và `homepage.utilities.css` tiếp
tục được tải sau khi khôi phục giao diện theo yêu cầu cuối của người dùng.
Các hiệu ứng loading có căn cứ và hiệu ứng hoàn thành bài vẫn được giữ. Đây là
vòng chỉnh giao diện đã kiểm tra, không phải cam kết mọi vấn đề UX đều đã hết.
