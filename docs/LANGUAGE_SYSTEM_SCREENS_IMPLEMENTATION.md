# Triển khai UI Melbel với màu Language System

Ngày: **05/12/2026**. MD được tạo trước khi triển khai và cập nhật theo các yêu cầu chốt tiếp theo. Phạm vi task cũ đã được thay thế; không phục hồi yêu cầu merge/push của task bị hủy.

## 1. Quy tắc giao diện đã chốt

- **Bố cục chung, sidebar và cỡ chữ toàn web theo Melbel ban đầu.** Không áp thang chữ 20px của Language lên toàn app.
- **Màu theo Language System:** primary teal `#0B4E4A`, hover `#0A6E64`, active `#073F3C`; thay accent cobalt/sky-blue trong UI bằng teal.
- Giữ nền sáng trong ảnh: canvas `#F0F2F1`, surface `#F7F8F7`, border `#D3D9D7`. Dark mode tiếp tục dùng các token dark Language.
- Giữ sidebar Melbel và điều hướng mobile; không đưa header Language sang. Logo desktop/mobile về trang chủ Melbel `/`, kể cả đã đăng nhập.
- Giữ nghiệp vụ, dữ liệu, API, nguồn câu hỏi, quyền truy cập và các bản sửa lỗi Melbel. Theo yêu cầu mới nhất, **bỏ tính năng Thêm luận điểm**; giữ toolbar viết bài gốc.

## 2. Mốc nguồn và phạm vi từng màn hình

- Nền Melbel: `feat/update-ui-and-melbel-tasks` tại `8d3309b2ec1ec23dfae56ce5568045dceaf57aee`.
- Nguồn Language: `feat/System-Language` tại `1012442557d117fe3a0ca830bde2de5fe4f67f2d`.
- Đặc tả: `../PROJECT_SPEC.md`, cùng hướng dẫn `AGENTS.md` và skill Technical Interview Assistant.

| Màn hình | Kết quả triển khai |
| --- | --- |
| Kho câu hỏi `/question-bank` | Card và dialog chi tiết Language trong shell Melbel. Dạng câu hỏi thành hàng nút ngang, không có sidebar thứ hai. Bỏ nhãn “Tiếng Việt (VI)” cạnh tìm kiếm; độ khó lọc bằng nút. |
| Roadmap `/learning-path` | **Bố cục Melbel ban đầu:** header, today/baseline, thanh chặng ngang, bản đồ zigzag/checkpoint và rail kế hoạch/tiến độ/nguồn. **Card lesson và hộp nội dung mở ra theo Language**, đúng lựa chọn người dùng đã xác nhận. |
| Reader lesson | Đủ bài học nhỏ, tài liệu nguồn, thực hành, khóa tham khảo, đánh dấu hoàn thành, bài tiếp theo và liên kết tiên quyết. Dùng cỡ chữ Melbel. |
| Trước phỏng vấn `/interview` | Nội dung giới thiệu Language: hero, cấu trúc phiên, mock cards và lịch sử; nằm trong shell/sidebar Melbel. CTA đi vào `/setup`. |
| Thiết lập `/setup` | **Khôi phục nguyên template/bố cục Melbel, chỉ đổi theme/nền qua hệ CSS chung.** File template không còn diff so với nền. Giữ track, level, mode, ngôn ngữ, diagnostic/JD context và validation. |
| Trang chủ và auth | Giữ bố cục Melbel; logo mở lại đúng trang chủ. Dùng font/cỡ chữ Melbel và màu/nền chung. |
| Dashboard, JD, Replay, hồ sơ, lịch sử, thông báo, bài làm, summary | Giữ bố cục/hành vi Melbel; đồng bộ palette teal và nền. Các cỡ chữ viết cứng được trả về giá trị Melbel ban đầu. |

## 3. Typography và cách tích hợp CSS

Dùng font self-hosted của Melbel: Be Vietnam Pro cho UI, Literata ở nội dung đề phù hợp, JetBrains Mono cho mã. Khôi phục token chữ Melbel trên mọi viewport:

| Vai trò | Cỡ chữ |
| --- | --- |
| Body | 16px |
| Token xs / sm / base / md | 12 / 14 / 15 / 16px |
| Token lg / xl / 2xl / 3xl | 18 / 20 / 26 / 36px |
| Link sidebar / nhãn nhóm sidebar | 13 / 12px |
| Brand / phụ đề brand | 18 / 12.5px |
| Nút dùng chung | 13.5px, biến thể nhỏ 13px theo Melbel |
| Card lesson và title bài học nhỏ | 17px |
| Nội dung thực hành lesson | 15px |
| Link tài liệu lesson | 13.5px |

Sidebar giữ rộng 248px. Giữ geometry, spacing, radius và giới hạn chiều rộng shell theo token Melbel. Không dùng phép zoom/scale để thu nhỏ cả giao diện.

`base.html` dùng lại thứ tự CSS ưu tiên Melbel: stylesheet trang trước `notebook_v2.css`; sau đó là theme màu và `global_ui.css`. Không tải các bộ components/stitch/design-system Language trùng lặp. Các stylesheet Language cần cho nội dung có adapter giới hạn selector để không ghi đè thanh chặng/bản đồ/rail Melbel.

`tokens.css` chứa màu Language cùng type/geometry Melbel. `theme.css` và `global_ui.css` nối các tên token cũ sang palette/nền chung. Màu trạng thái có nhãn/icon; asset bên thứ ba giữ nguyên.

## 4. Bảo toàn hành vi và bugfix

- Kho câu hỏi giữ fetch an toàn, hủy request cũ, retry, lọc URL/reload, lọc theo locale và quyền xem guidance. Metadata ngôn ngữ chuyển lên container khi bỏ nhãn hiển thị. Native dialog hỗ trợ đóng, Escape và trả focus.
- Roadmap giữ API, thuật toán kế hoạch, thứ tự/điểm thiếu, số liệu từ dữ liệu thật, quỹ thời gian, việc hôm nay, lưu/khôi phục tiến độ và Java/Python.
- Reader giữ key đánh dấu/lesson ID, lọc nguồn trùng, kiểm tra URL, locale và persistence Melbel. Chỉ thay phần render cần thiết.
- Intro phân biệt bốn nhóm kỹ năng với số câu blueprint thực tế; không ép phiên về bốn câu để khớp ảnh cũ.
- Giữ handler cấu hình/tạo phiên, xác nhận, lưu bài, retry và deep link hiện hành.
- Diff `source/Control`, `source/Model`, `source/service`, `source/main.py`, dữ liệu, schema, `pyproject.toml` và `uv.lock` rỗng. `test/test_consolidated_bugfixes.py` giữ nguyên.

Theo tư duy tính toán: **phân rã** thành shell, typography, palette, bốn màn hình và editor; **nhận diện mẫu** ở card/button/dialog/trạng thái; **trừu tượng hóa** bằng token, ID và API sẵn có; **thiết kế thuật toán** ở luồng render → state → lưu nháp → kiểm tra hồi quy. Không đưa nghiệp vụ chấm điểm vào View.

R1 giữ phạm vi; R2 giữ chấm điểm tất định; R3 giữ provenance; R4 không đổi vai trò AI; R5 giữ xác nhận/lưu bài/fallback; R7 giữ validation/quyền truy cập; R8 ghi bằng chứng kiểm thử. Fixture UI không thay đánh giá chất lượng AI live.

## 5. Điều chỉnh sidebar và bỏ Thêm luận điểm

Theo yêu cầu mới nhất, bỏ nút, handler và locale riêng của Thêm luận điểm; khôi phục toolbar workspace chỉ còn các công cụ gốc. Không xóa nội dung luận điểm đã được người dùng lưu trong bài trả lời.

Cụm tùy chọn sidebar chia thành hai hàng cân đối: sáng/tối và Tiếng Việt/English. Hai nhóm cùng chiều rộng, chiều cao nút, font nhỏ Melbel, radius và khoảng cách. Trạng thái chọn dùng teal nhẹ, có border/focus rõ ở cả light/dark; tránh style pill của header ghi đè lên nút sidebar. Giữ nguyên handler, lưu tùy chọn và guard đổi ngôn ngữ hiện có. Mobile giữ điều hướng gốc.

## 6. Skills áp dụng

- `frontend-design`, `ui-ux-pro-max`: theo đúng hệ thiết kế được chỉ định; type scale Melbel, màu semantic, trạng thái có chữ/icon, focus/bàn phím và responsive.
- `technical-interview-assistant`: giữ phạm vi/phân rã, bài tự luận, provenance, giới hạn đầu vào và orchestration theo đặc tả.
- `playwright-cli`: kiểm tra thực trên Chrome với provider fixture và DB tạm riêng; không gọi AI live hoặc dừng server phát triển của người dùng.

## 7. Kết quả kiểm thử

| Kiểm tra | Kết quả |
| --- | --- |
| Python full suite | **406 passed, 2 skipped** |
| View + API contracts + consolidated bugfixes sau đổi về chữ Melbel | **108 passed** |
| Toàn bộ frontend Node tests, gồm ba test mới cho luận điểm | **82 passed** |
| Chrome fixture, trạng thái UI cuối cùng | **8 nhóm passed**, không lỗi JS hoặc HTTP nội bộ |
| Cú pháp JS và `git diff --check` | Pass |

Full Python suite chạy trước đợt chỉnh typography cuối và bổ sung nút luận điểm. Sau đó đã kiểm tra lại phần view/contracts/bugfixes, toàn bộ frontend JS và các luồng trình duyệt có thay đổi.

Hai test live chủ động bỏ qua: `test/Control/test_demo_live_flow.py` cần `DEMO_LIVE_TEST=1`; `test/service/test_evaluation_flow.py` cần `E09_LIVE_TEST=1`.

Tám nhóm browser:

1. Kho 48 câu công khai: tìm kiếm, category/độ khó, URL/reload và dialog chi tiết.
2. Logo về trang chủ Melbel khi đăng nhập trên desktop/mobile.
3. Intro và cấu hình Melbel: track, level, mode và blueprint số câu.
4. Thêm luận điểm: giữ chữ, tự tăng số, autosave/reload, khóa chỉnh sửa, desktop/mobile.
5. Roadmap Melbel: năm chặng ngang, card/reader Language, đánh dấu giữ qua VI/EN/reload, việc hôm nay và tạo kế hoạch.
6. Bốn màn hình tại 320/390/768/1024/1440px; light/dark; reader lesson mobile không tràn ngang.
7. Dashboard, JD, Replay, tài khoản, lịch sử, thông báo, hồ sơ: computed body16px, sidebar13px/rộng248px; nền chung và dark mode.
8. Trang chủ, đăng nhập, đăng ký của khách: cỡ chữ Melbel, nền chung, không tràn ngang mobile.

Các test luận điểm còn xác minh nội dung Unicode, selection được giữ, VI/EN, bỏ qua khối mã, bài đã nộp/readonly và không cắt mất nội dung khi chạm giới hạn ký tự.

Lệnh chạy:

```powershell
./.venv/Scripts/python.exe -m pytest -q -rs
./.venv/Scripts/python.exe -m pytest -q -rs test/view test/test_api_contract.py test/test_consolidated_bugfixes.py
$jsTests = (Get-ChildItem -LiteralPath 'test/view' -Filter '*.test.cjs').FullName
node --test @jsTests
$env:PLAYWRIGHT_MODULE_PATH='C:/Users/Admin/.codex/skills/demo-video-recorder/node_modules/playwright'
node scripts/check_language_screens.cjs
git diff --check
```

## 8. Bằng chứng trực quan

Ảnh và báo cáo tại `../../outputs/language-screens/`, dùng dữ liệu fixture cục bộ:

- [Kho câu hỏi: bộ lọc ngang](../../outputs/language-screens/question-bank-filters-horizontal.png)
- [Roadmap Melbel, màu Language](../../outputs/language-screens/roadmap-melbel-en.png)
- [Card lesson Language trên đường zigzag Melbel](../../outputs/language-screens/roadmap-language-cards.png)
- [Reader lesson desktop](../../outputs/language-screens/lesson-en-desktop.png)
- [Reader lesson dark mobile](../../outputs/language-screens/lesson-dark-mobile.png)
- [Thiết lập phỏng vấn Melbel](../../outputs/language-screens/setup-en.png)
- [Thêm luận điểm](../../outputs/language-screens/workspace-add-argument.png)
- [Thêm luận điểm mobile](../../outputs/language-screens/workspace-add-argument-mobile.png)
- [Trang chủ khi bấm logo](../../outputs/language-screens/home-authenticated-1440.png)
- [Đăng nhập Melbel với theme teal](../../outputs/language-screens/auth-login-public.png)
- [Báo cáo browser checks](../../outputs/language-screens/checks.json)
