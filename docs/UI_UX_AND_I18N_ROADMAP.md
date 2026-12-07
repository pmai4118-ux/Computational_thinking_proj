# Roadmap Cải tiến UI/UX & Đa ngôn ngữ Hệ thống (VI / EN) — interviewUS

> **Phạm vi tài liệu:** Kế hoạch thiết kế lại giao diện và trải nghiệm người dùng cho trang **Thông báo** (`/notifications`), trang **Kho câu hỏi kỹ thuật** (`/question-bank` + modal chi tiết), khắc phục các lỗi UX/UI hiện hữu, và bổ sung **bộ chuyển đổi ngôn ngữ hệ thống (Tiếng Việt / English)** chỉ áp dụng cho lớp giao diện hệ thống (giữ nguyên dữ liệu nội dung câu hỏi/rubric/gợi ý để người dùng tự bổ sung Question Bank tiếng Anh về sau).
>
> **Tuân thủ kiến trúc:** MVC-S (`source/view/` + `source/main.py` middleware nhẹ cho ngôn ngữ hiển thị; không thay đổi Model, Service tính điểm, hay dữ liệu đề gốc).

---

## 1. Kiểm toán hiện trạng & Các lỗi UX/UI đã phát hiện

### 1.1. Lỗi kỹ thuật & khả năng truy cập (Accessibility / HTML)
| Vị trí | Mức độ | Mô tả lỗi | Hướng khắc phục |
| --- | --- | --- | --- |
| `source/view/templates/question_bank.html` (dòng 45) | **Nghiêm trọng** | Thẻ `<option>` đầu tiên đóng sai cú pháp: `</option value="foundational">Nền tảng</option>` (thiếu `<option`). Trình duyệt không nhận diện lựa chọn `foundational`. | Sửa lại thành `<option value="foundational">...</option>` hợp lệ. |
| `source/view/static/js/question_bank.js` (dòng 194) | **Trung bình** | Điều hướng tab bằng phím `ArrowLeft` dùng `(i + 1) % 2` thay vì `(i + tabs.length - 1) % tabs.length`. | Chuẩn hóa công thức tiến/lùi tab theo `tabs.length`. |
| `source/view/static/css/question_bank.css` | **Trung bình** | `.qb-difficulty-filter select` cao `50px` trong khi `.qb-search__field` cao `48px` (lệch 2px); độ rộng `148px` quá chật cho nhãn tiếng Anh ("All difficulties"). | Đồng bộ `min-height: 48px`, `flex: 0 1 196px` co giãn linh hoạt. |
| `source/view/static/css/question_bank.css` | **Trung bình** | `.qb-chip` dùng `grid-template-columns: 20px minmax(0, 1fr) 16px` — cột đếm `16px` quá hẹp khi số câu ≥ 10 hoặc ≥ 100. | Đổi thành `auto` (`min-width: 24px`) kèm pill đếm tinh gọn. |
| `source/view/static/css/question_bank.css` | **Trung bình** | `.qb-modal` cố định `height: min(88dvh, 68rem)` gây khoảng trắng lớn khi nội dung ngắn hoặc đang tải/lỗi. | Dùng `max-height: min(88dvh, 68rem); height: auto;` với `min-height: 22rem`. |
| `source/view/static/css/question_bank.css` | **Nhỏ** | Trên mobile (`<= 800px`), `.qb-hero__summary` bị `display: none`, làm mất ngữ cảnh tổng số câu và cấp độ mục tiêu. | Giữ summary dạng inline badge gọn trên mobile thay vì ẩn hoàn toàn. |
| `source/view/static/css/notifications.css` | **Cao** | CSS bị vá đè nhiều tầng (dòng 1–68, 70–94, 95–111), `.notifications-header` hardcode `#104e48` và `color: #fff` tách rời khỏi `app-page-header` của toàn app; `.notification-card.is-unread` dùng `background: var(--color-subtle)` làm giảm tương phản với `.notification-card__icon--assessment` trong Dark Mode. | Viết lại `notifications.css` sạch, thống nhất một lớp token từ `tokens.css` & `theme.css`, dùng bề mặt `surface` + viền nhấn trái và dot chưa đọc rõ ràng ở cả Light/Dark mode. |
| `source/view/static/css/notifications.css` | **Trung bình** | Nút "Đánh dấu đã đọc" chỉ là link gạch chân không đệm ngang, lệch hàng với nút "Mở thông báo" có viền; thiếu nút xóa nhanh ô tìm kiếm. | Chuẩn hóa hàng action cân đối, đồng chiều cao tối thiểu 44px, căn chỉnh rõ ràng trên desktop và mobile. |

---

## 2. Kế hoạch Thiết kế (2-Pass Design Plan)

Áp dụng quy trình từ `frontend-design` và `wcag-audit-patterns`:
- **Bản sắc chung:** *Focused Study Desk* — nền trung tính `--color-canvas` (`#F4F6F5` light / `#131E1D` dark), bề mặt thẻ sạch `--color-surface`, điểm nhấn Forest Teal (`#0B4E4A` light / `#38C7B2` dark), font `Google Sans` + `JetBrains Mono` cho mã/ID.
- **Nguyên tắc tiết chế:** Không dùng gradient trang trí, không lạm dụng thẻ nổi giống hệt nhau hay số liệu giả; chỉ nhấn mạnh cấu trúc đọc (tiêu đề, trạng thái, hành động chính).

### 2.1. Thiết kế lại Trang Thông báo (`/notifications`)
- **Mục tiêu người dùng:** Quét nhanh thông báo mới theo ngày, lọc theo nhóm sự kiện (*Phỏng vấn / Đánh giá / Tài khoản*), đánh dấu đã đọc hoặc mở thẳng kết quả liên quan.
- **Cấu trúc bố cục (Wireframe):**
```text
┌─────────────────────────────────────────────────────────────────────────┐
│ [Icon] Thông báo                               [Đánh dấu tất cả đã đọc] │
│        12 thông báo · 3 chưa đọc                                        │
├─────────────────────────────────────────────────────────────────────────┤
│ [Tất cả 12] [Chưa đọc 3] [Phỏng vấn 5] [Đánh giá 4] [Tài khoản 3]       │
│                                              [🔍 Tìm kiếm...        ]   │
├─────────────────────────────────────────────────────────────────────────┤
│ Hôm nay ─────────────────────────────────────────────────────────────── │
│ ┌─────────────────────────────────────────────────────────────────────┐ │
│ │ ● [Icon]  Đánh giá · 12 phút trước · Chưa đọc                       │ │
│ │           Đã hoàn tất chấm điểm câu trả lời                         │ │
│ │           Phiên Backend #4 đã có kết quả rubric chi tiết.           │ │
│ │                                    [Đánh dấu đã đọc] [Mở thông báo →] │ │
│ └─────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
```
- **Điểm cải tiến chính:**
  1. **Header hài hòa:** Thay khối nền đặc `#104e48` nặng nề bằng `app-page-header` đồng bộ với toàn bộ ứng dụng (`design_system.css`), kết hợp icon hộp thư teal tinh tế và pill đếm số chưa đọc rõ ràng ở cả Sáng/Tối.
  2. **Toolbar hợp nhất:** Thanh lọc dạng segmented pills (không bị tràn/cắt trên mobile) nằm cùng hàng với ô tìm kiếm gọn gàng có nút xóa nhanh khi có từ khóa.
  3. **Danh sách dạng Feed liền mạch:** Thẻ thông báo bo góc `--radius-md`, viền nhấn trái 3px `--color-primary` + nền tint nhẹ `color-mix(in srgb, var(--color-primary) 6%, var(--color-surface))` cho tin chưa đọc (đảm bảo tương phản ≥ 4.5:1 ở cả Light và Dark mode). Nhóm hành động đặt gọn bên phải trên desktop, xếp hàng ngang cân đối trên mobile.

### 2.2. Thiết kế lại Trang Kho câu hỏi kỹ thuật (`/question-bank`)
- **Mục tiêu người dùng:** Tìm đúng câu hỏi theo dạng lập luận, từ khóa kỹ năng hoặc độ khó; đọc nhanh đề bài trích gọn và mở modal chi tiết để xem rubric/nguồn hoặc bắt đầu luyện tập.
- **Cấu trúc bố cục (Wireframe):**
```text
┌─────────────────────────────────────────────────────────────────────────┐
│ Kho câu hỏi kỹ thuật                                  [8 câu hỏi]       │
│ Chọn một câu hỏi. Dành thời gian hiểu đề và giải thích theo cách bạn.   │
├──────────────────┬──────────────────────────────────────────────────────┤
│ DẠNG CÂU HỎI     │ [🔍 Tìm theo từ khóa, kỹ năng...]  [Mọi độ khó ▾]   │
│ ▸ Tất cả     (8) │ Đang hiển thị 8/8 câu hỏi · Có nguồn tham khảo       │
│   Kiến thức  (2) ├──────────────────────────┬───────────────────────────┤
│   Tình huống (2) │ ● Kiến thức   [Nền tảng] │ ● Tình huống   [Vận dụng] │
│   Thuật toán (2) │ Closure & late binding   │ Hai yêu cầu, 1 sản phẩm   │
│   Lập luận   (2) │ Trích đề ngắn gọn (3d)   │ Trích đề ngắn gọn (3d)    │
│ ──────────────── │ [Python] [Closure]       │ [Concurrency] [Lock]      │
│ Hiểu từ lập luận │ 🔗 Real Python           │ 🔗 MIT OCW                │
│ [Xem lộ trình ↗] │ [Xem chi tiết →] [Luyện] │ [Xem chi tiết →] [Luyện]  │
└──────────────────┴──────────────────────────┴───────────────────────────┘
```
- **Điểm cải tiến chính:**
  1. **Card cân đối & dễ quét:** Mỗi thẻ có thanh nhấn màu danh mục tinh tế khi hover/focus, tiêu đề rõ ràng (`clamp`), trích dẫn tối đa 3 dòng ổn định chiều cao, danh sách kỹ năng gọn, footer tách bạch giữa **nguồn tham khảo** và **hành động** (*Xem câu hỏi* / *Luyện câu này*).
  2. **Sửa lỗi filter & responsive:** Sửa lỗi HTML `<option value="foundational">`, đồng bộ chiều cao search + select (`48px`), mở rộng độ rộng select cho cả nhãn tiếng Anh, hiển thị summary badge trên mobile.
  3. **Modal chi tiết (`#qb-modal`):** Co giãn chiều cao tự nhiên theo nội dung (`height: auto; max-height: min(88dvh, 68rem)`), tab chuyển mượt giữa *Nội dung* và *Thông tin & nguồn*, nút đăng nhập cho khách trình bày thành callout rõ ràng thay vì link lồng trong đoạn văn nhỏ.

---

## 3. Kiến trúc Đa ngôn ngữ Hệ thống (System-Only i18n: `vi` / `en`)

### 3.1. Nguyên tắc phạm vi
- **CHỈ dịch giao diện hệ thống (System Chrome):** Thanh điều hướng, tiêu đề trang, nút bấm, bộ lọc, nhãn trạng thái, thông báo lỗi/trống, hộp thoại cài đặt, footer, ngày/giờ tương đối ("Vừa xong" / "Just now", "Hôm nay" / "Today").
- **GIỮ NGUYÊN nội dung Question Bank:** Đề bài (`prompt`), tiêu đề biên tập (`display_titles`), mã code, kỹ năng (`skill_labels`), ràng buộc (`constraints`), tiêu chí rubric, gợi ý (`hints`) và nguồn (`source`) giữ nguyên dữ liệu gốc từ kho câu hỏi hiện tại — sẵn sàng để người dùng bổ sung Question Bank tiếng Anh ở giai đoạn sau.

### 3.2. Thiết kế kỹ thuật
1. **Module từ điển tập trung (`source/view/i18n.py`):**
   - Hỗ trợ `SUPPORTED_LANGUAGES = ("vi", "en")`, mặc định `"vi"`.
   - Lưu lựa chọn bằng cookie `interviewus.lang` (`SameSite=Lax`, `max-age=31536000`) + đồng bộ `localStorage` (`interviewus.lang`) ở client.
   - `ContextVar[str]` được thiết lập qua HTTP middleware trong `source/main.py` dựa trên cookie `interviewus.lang` (hoặc `?lang=en|vi`).
   - Jinja2 environment (`create_template_environment()`) cung cấp global `t(key, **kwargs)` và `current_lang()`. Mọi template (`base.html`, `notifications.html`, `question_bank.html`, và các trang khác) tự động nhận đúng ngôn ngữ mà không phá vỡ các unit test gọi `.render()` trực tiếp.
2. **Endpoint & Bộ chuyển đổi ngôn ngữ:**
   - Thêm nút chuyển nhanh **`VI` / `EN`** trên thanh header (dùng được cho cả khách chưa đăng nhập trên `/`, `/question-bank`, `/auth/login` và người dùng đã đăng nhập) + lựa chọn ngôn ngữ trong modal **Cài đặt hiển thị / Display settings**.
   - Khi chuyển ngôn ngữ: cập nhật `localStorage`, đặt cookie `interviewus.lang`, và tải lại trang để SSR + JS đồng bộ 100%.
3. **Đồng bộ Client JavaScript:**
   - `<html lang="{{ lang }}">` truyền trạng thái ngôn ngữ cho JS.
   - `theme.js`, `question_bank.js`, `notifications.js` đọc `document.documentElement.lang` để hiển thị chuỗi động (ví dụ: `"Hiển thị 8/8 câu hỏi"` ↔ `"Showing 8/8 questions"`, `"Thông báo, 3 chưa đọc"` ↔ `"Notifications, 3 unread"`).

---

## 4. Lộ trình thực hiện & Kiểm thử lặp

| Giai đoạn | Hạng mục | Tiêu chí đạt |
| --- | --- | --- |
| **Phase 1** | Tài liệu Roadmap & Kiểm toán | Hoàn tất `docs/UI_UX_AND_I18N_ROADMAP.md` |
| **Phase 2** | Nền tảng i18n (`source/view/i18n.py` + middleware + `base.html` + `theme.js`) | Chuyển đổi `VI ↔ EN` mượt trên mọi trang, giữ nguyên nội dung câu hỏi |
| **Phase 3** | Thiết kế lại Trang Thông báo (`/notifications`) | Giao diện hài hòa Light/Dark, không tràn ngang 320–1440px, đầy đủ VI/EN |
| **Phase 4** | Thiết kế lại Trang Kho câu hỏi (`/question-bank`) & Fix bugs | Sửa lỗi `<option>`, fix modal/tab/filter, đầy đủ VI/EN |
| **Phase 5** | Kiểm thử tự động + Kiểm tra trình duyệt thực tế & Sửa lỗi lặp | Chạy `node --test`, `pytest`, Playwright E2E, kiểm tra ảnh chụp desktop/mobile, light/dark, VI/EN và sửa mọi bug phát hiện |
| **Phase 6** | Phủ 100% đa ngôn ngữ hệ thống (Toàn bộ HTML + JS) | Bổ sung `| tr` + `_EN_PHRASES` cho phần còn lại của `jd_analysis.html`, `dashboard.html`, `profile.html`, `setup.html`, `learning_path.html`, `decision_replay.html`, `workspace.html`, `summary.html`, `answer_review.html`, `session_shell.html`, `evaluation_result.html`; tạo `source/view/static/js/i18n.js` (`window.__I18N__.tr`) cho toàn bộ JS động; kiểm chứng từng route trong chế độ EN |

---

## 5. Kế hoạch phủ 100% Đa ngôn ngữ Hệ thống (Phase 6)

### 5.1. Nguyên tắc
- **SSR (Jinja2):** Mọi chuỗi giao diện tĩnh trong toàn bộ 18 template mở rộng `base.html` và `partials/` đều đi qua `t(...)` hoặc `| tr`.
- **Client JS:** Tạo `source/view/static/js/i18n.js` nạp ở `base.html` trước các script trang; cung cấp `window.__I18N__.tr(viText)` (tự fallback nguyên văn khi chạy trong môi trường test Node `vm` không có `window.__I18N__`).
- **Ranh giới dữ liệu:** Không dịch nội dung câu hỏi, tiêu đề biên tập trong `question_bank.html`, kỹ năng, ràng buộc, rubric, gợi ý hay bài làm người dùng.

### 5.2. Thứ tự triển khai
1. **Batch A:** Hoàn tất `jd_analysis.html`, `dashboard.html`, `profile.html`, `setup.html`.
2. **Batch B:** Hoàn tất `learning_path.html`, `decision_replay.html`.
3. **Batch C:** Hoàn tất `workspace.html`, `summary.html`, `answer_review.html`, `evaluation_result.html`, `session_shell.html`.
4. **Batch D:** Tạo `source/view/static/js/i18n.js` và nối `tr(...)` cho các chuỗi động trong `dashboard.js`, `learning_path.js`, `summary.js`, `evidence.js`, `exercise.js`, `workspace.js`, `replay.js`, `activity.js`, `api_client.js`, `auth.js`, `interview_hub.js`, `profile_appearance.js`.
5. **Xác minh:** Chạy `node --test test/view/*.test.cjs`, `pytest`, và kiểm tra trình duyệt thực tế trên các route `/`, `/dashboard`, `/jd`, `/learning-path`, `/replays`, `/profile`, `/setup`, `/question-bank`, `/notifications` ở chế độ `EN`.
