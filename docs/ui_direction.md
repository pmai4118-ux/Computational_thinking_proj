# P06 — Quy chuẩn UI, Wireframe và Design Tokens (trên nền P02)

> Cập nhật 29/11/2026 theo yêu cầu người dùng: dùng sage/kem/teal, bỏ tím trang
> trí và nền trắng chói. Cấu hình nhãn, khung trang, dialog và kết quả rà UX/UI
> nằm tại [UI_UX_UNIFICATION.md](UI_UX_UNIFICATION.md). Các wireframe nghiệp vụ
> dưới đây vẫn là tài liệu tham chiếu; token CSS hiện hành là nguồn chuẩn.

| Thuộc tính | Nội dung |
| --- | --- |
| Mã công việc | P06 — Chốt wireframe và bộ quy chuẩn UI |
| Người thực hiện | Qthynhh (`member-2`, đầu vào P02) · hwngMP (`member-1`, chốt P06 & tokens) |
| Phụ thuộc | [P01 (`scope.md`)](scope.md), [P02 (`user_flow.md`)](user_flow.md), [P04 (`api_contract.md`)](api_contract.md) |
| Đầu ra | `docs/ui_direction.md`, [`docs/user_flow.md`](user_flow.md), [`source/view/static/css/tokens.css`](../source/view/static/css/tokens.css) |

---

## 1. Định hướng thẩm mỹ và nguyên tắc hiển thị

- **Hướng hiện hành (30/11/2026):** Nền trung tính `#F4F6F5`, thẻ `#FFFFFF`, xanh teal `#0B4E4A`. Dùng token chung và nhãn đầu trang từ `partials/page_meta.html` khi cần; tránh nhắc lại tiêu đề. Logo SVG hội thoại dùng chung ở header, auth, footer và favicon. Chi tiết audit và motion: [UNSLOP_UX.md](UNSLOP_UX.md).
- **Bề mặt rõ ràng:** Điều hướng, đề bài, câu trả lời và tiêu chí dùng nền đặc, đường viền dịu; không phủ kính mờ, bóng màu hoặc gradient lên nội dung.
- **Áp dụng theo luồng:** U03 nhấn vào đề bài và vùng nhập; U04 làm nổi bật điểm tổng cùng căn cứ theo từng tiêu chí; U05 trình bày độ phủ và kết quả như báo cáo đầu vào; U06 trình bày điểm thiếu đã xác nhận và bài luyện như lộ trình. Không thêm điểm tổng hợp hay đề xuất nếu API chưa trả dữ liệu đó.
- **Ưu tiên độ đọc cho văn bản kỹ thuật tiếng Việt:**
  - Khung đề bài, ô trả lời, đoạn trích căn cứ và rubric dùng bề mặt đặc từ `--color-surface` / `--color-surface-elevated`; không ép trắng thuần. Kiểm tra tương phản trên nền thực tế.
  - Dùng `"Google Sans"` hiện có kèm fallback hệ thống hỗ trợ tiếng Việt (`--line-height-relaxed: 1.6`, chiều dài đọc tối đa `72ch`).
- **Minh bạch trạng thái:**
  - Không dùng màu sắc đơn lẻ để báo trạng thái tiêu chí; mọi trạng thái (`Đạt`, `Chưa đạt`, `Chưa đủ bằng chứng`, `Lỗi đánh giá`) phải đi kèm nhãn văn bản tiếng Việt tường minh.
  - Khi chạy với `EVALUATION_PROVIDER=fixture`, thanh trạng thái hiển thị huy hiệu **`Dữ liệu minh họa`** để không nhầm với kết quả chấm từ AI thật.

---

## 2. Wireframe Desktop (`>= 768px`) và Màn hình hẹp (`360px` / `200% zoom`)

### 2.1. Màn hình Workspace (`S03`) và Kết quả đối chiếu căn cứ (`S04`) — Desktop

```text
┌───────────────────────────────────────────────────────────────────────────────┐
│ interviewUS · Phiên Backend Intern/Fresher · Câu 1/4   [Dữ liệu minh họa]     │
│ Trạng thái lưu: Đã lưu trên máy chủ (rev 1)                  [Kết thúc phiên] │
├─────────────────────────────────────┬─────────────────────────────────────────┤
│ CỘT TRÁI: ĐỀ BÀI & BÀI TRẢ LỜI GỐC  │ CỘT PHẢI: KẾT QUẢ RUBRIC & CĂN CỨ       │
│                                     │                                         │
│ [Tình huống kỹ thuật · Nguồn: MIT]  │ Tổng điểm câu: 5 / 6                    │
│ Kho còn một sản phẩm. Hai yêu cầu   │ (Chỉ hiển thị khi đủ căn cứ mọi tiêu chí)│
│ mua đến đồng thời tới hai instance… │                                         │
│                                     │ ▸ [Đạt · 2/2] c03.race                  │
│ Ràng buộc:                          │   Nhận ra thao tác tranh chấp           │
│ • DB dùng chung giữa các instance   │   [Xem căn cứ trên bài làm (ký tự 0–67)]│
│ • Tạo đơn lỗi phải rollback tồn kho │                                         │
│                                     │ ▸ [Đạt · 2/2] c03.atomicity             │
│ ─────────────────────────────────── │   Giữ bất biến tại dữ liệu chia sẻ      │
│ Bài trả lời đã lưu (chỉ đọc ở S04): │   [Xem căn cứ trên bài làm (193–294)]   │
│                                     │                                         │
│ "Hai yêu cầu có thể cùng đọc        │ ▼ [Chưa đạt · 1/2] c03.concurrent_tests │
│  stock=1 trước khi ghi...           │   Kiểm thử bất biến (ĐANG CHỌN)         │
│  ...==>[Em kiểm thử bằng hai luồng  │   Căn cứ trích dẫn:                     │
│  gửi đồng thời qua hai instance:    │   "Em kiểm thử bằng hai luồng gửi đồng  │
│  chỉ đúng 1 đơn thành công và       │    thời qua hai instance..."            │
│  stock = 0.]<=="                    │   Nhận xét: Có kiểm thử đồng thời nhưng │
│                                     │   chưa nêu kiểm thử chèn lỗi để xác nhận│
│                                     │   rollback tồn kho.                     │
│                                     │                                         │
│                                     │ [Câu tiếp theo]        [Kết thúc phiên] │
└─────────────────────────────────────┴─────────────────────────────────────────┘
```

### 2.2. Màn hình hẹp (`360px` / Mobile / Zoom `200%`)

Ở chiều rộng `< 768px` hoặc khi phóng to `200%`, bố cục chuyển về **một cột dọc** theo thứ tự ưu tiên nhiệm vụ, không cuộn ngang toàn trang và không cắt nút điều khiển:

```text
┌────────────────────────────────────┐
│ Phiên Backend · Câu 1/4            │
│ [Đã lưu trên máy chủ]  [Kết thúc]  │
├────────────────────────────────────┤
│ 1. ĐỀ BÀI & RÀNG BUỘC              │
│ Kho còn một sản phẩm...            │
│ (Khối code cuộn ngang riêng nếu dài)│
├────────────────────────────────────┤
│ 2. CÂU TRẢ LỜI CỦA BẠN             │
│ [Textarea có nhãn rõ ở S03 /       │
│  Văn bản đánh dấu căn cứ ở S04]    │
│ [Gửi câu trả lời] (rộng 100%)      │
├────────────────────────────────────┤
│ 3. KẾT QUẢ TỪNG TIÊU CHÍ (S04)     │
│ Tổng điểm câu: 5 / 6               │
│ ┌────────────────────────────────┐ │
│ │ [Chưa đạt · 1/2] Kiểm thử      │ │
│ │ Bấm "Xem căn cứ" -> cuộn mượt  │ │
│ │ tới đoạn trích trong bài làm   │ │
│ └────────────────────────────────┘ │
│ [Câu tiếp theo] (rộng 100%)        │
└────────────────────────────────────┘
```

### 2.3. Tương tác chọn tiêu chí để xem đúng căn cứ (`Evidence Navigation`)
- Mỗi thẻ tiêu chí trong `S04` là một nút/khối có thể focus bằng bàn phím (`Tab` / `Enter` / `Space`).
- Khi người học chọn một tiêu chí:
  1. Nếu tiêu chí có `quote` kèm `start_offset` và `end_offset`: làm nổi bật đúng đoạn `answer_text[start_offset:end_offset]` bằng `--color-evidence-highlight-active-bg` (`#A7F3D0`) và `--color-evidence-highlight-border` (`#059669`), đồng thời cuộn đoạn đó vào vùng nhìn thấy.
  2. Nếu tiêu chí chỉ có `observation` (ví dụ: ghi nhận phần nội dung bị bỏ qua hoặc viện dẫn tệp đính kèm vắng mặt): hiển thị hộp thông báo `"Quan sát trên toàn bài trả lời"` ngay dưới tiêu chí và giải thích lý do (`unresolved_reason` nếu `insufficient_evidence`), không tô sáng giả một đoạn văn bản không liên quan.

---

## 3. Hệ thống Design Tokens ([`source/view/static/css/tokens.css`](../source/view/static/css/tokens.css))

| Nhóm | Biến CSS | Giá trị | Mục đích sử dụng |
| --- | --- | --- | --- |
| **Bề mặt** | `--color-canvas` | `#F4F6F5` | Nền trung tính dùng chung |
| | `--color-surface` | `#FFFFFF` | Nền thẻ đề bài, ô trả lời, rubric |
| | `--color-subtle` | `#DEEBE2` | Nền chip và vùng nhấn phụ |
| | `--color-border` / `--color-border-strong` | `#CAD6C6` / `#B3C3AE` | Viền nhẹ, giữ phân cấp |
| **Thương hiệu** | `--brand-main-rgb` → `--color-primary` | `11 78 74` (`#0B4E4A`) | Một cấu hình xanh chính; dùng qua alias |
| | `--color-primary-hover` | `#0A6E64` | Trạng thái hover |
| **Văn bản** | `--color-text` | `#162626` | Văn bản chính |
| | `--color-text-secondary` | `#3F4E4D` | Nhãn phụ và metadata |
| **Trạng thái tiêu chí** | `--color-status-met-*` | `#ECFDF5` / `#047857` | Đạt, đi kèm nhãn chữ |
| | `--color-status-unmet-*` | `#FEF2F2` / `#DC2626` / `#B91C1C` | Chưa đạt |
| | `--color-status-unresolved-*` | `#FFFBEB` / `#D97706` / `#92400E` | Tiêu chí `insufficient_evidence` (`Chưa đủ bằng chứng`) |
| | `--color-status-error-*` | `#FFF1F2` / `#E11D48` / `#9F1239` | Lỗi lưu bài hoặc provider |
| **Đánh dấu căn cứ** | `--color-evidence-highlight-active-bg` | `#A7F3D0` | Đoạn trích nguyên văn đang chọn |

---

## 4. Từ điển nhãn giao diện tiếng Việt chuẩn hóa

Mọi màn hình (`U01–U08`) dùng thống nhất một tên cho cùng một hành động và trạng thái:

| Ngữ cảnh | Nhãn chuẩn phải dùng | Nhãn/hành vi bị cấm |
| --- | --- | --- |
| Mở phiên mới ở `S01` / `S02` | `Bắt đầu luyện tập` / `Xác nhận bắt đầu` | Không thu thập CV hoặc thông tin cá nhân ngoài role/level |
| Ô nhập bài ở `S03` | `Câu trả lời của bạn` (có `<label for="...">`) | Không dùng `placeholder` thay cho `<label>` |
| Trạng thái bản nháp | `Bản nháp trên trình duyệt (chưa lưu máy chủ)` | Không báo `Đã lưu` khi mới lưu ở `sessionStorage` |
| Trạng thái lưu máy chủ | `Đã lưu câu trả lời trên máy chủ` | — |
| Nút gửi bài | `Gửi câu trả lời` (khi đang xử lý: `Đang gửi và đánh giá…`, khóa bấm trùng) | Không chặn phím `Enter` xuống dòng trong `textarea` |
| Tiêu chí thiếu căn cứ | `Chưa đủ bằng chứng` (hiển thị điểm: `Chưa xác định`) | Không hiển thị `0/2` khi `score: null` |
| Tổng điểm câu có tiêu chí `null` | `Chưa tính tổng điểm (còn tiêu chí chưa đủ bằng chứng)` | Không tự cộng các tiêu chí còn lại thành tổng điểm |
| Lỗi đánh giá từ provider | `Bài trả lời đã lưu. Chưa đánh giá được — bấm "Thử đánh giá lại"` | Không xóa nội dung bài hoặc biến lỗi mạng thành điểm `0` |
| Điều hướng sau kết quả | `Câu tiếp theo` / `Kết thúc phiên` / `Xem căn cứ trên bài làm` | Không tự động chuyển câu khi vừa chấm xong |

---

## 5. Quy tắc bàn phím, Focus và Trạng thái giao diện (`U01` / `Q04`)

1. **Điều hướng bàn phím:** Thứ tự `Tab` đi tuần tự: `Thanh tiến độ / Kết thúc phiên` → `Đề bài & Ràng buộc` → `Ô nhập câu trả lời` → `Gửi câu trả lời` → `Danh sách tiêu chí & Nút Xem căn cứ` → `Câu tiếp theo`.
2. **Focus rõ ràng:** Mọi phần tử tương tác hiển thị viền `--focus-ring: 2px solid #6D28D9` với `outline-offset: 2px` qua `:focus-visible`.
3. **Thông báo trạng thái động:** Vùng thông báo lưu bài, đang đánh giá và báo lỗi gắn `role="status"` hoặc `role="alert"` (`aria-live="polite"` / `"assertive"`), chuyển focus về thông báo lỗi hoặc trường cần sửa sau khi request thất bại.
4. **Tôn trọng giảm chuyển động:** Tự động tắt hiệu ứng chuyển cảnh và cuộn mượt khi hệ điều hành bật `prefers-reduced-motion: reduce`.

## 6. Bổ sung hướng thiết kế cho U05–U06

- **U05 — Tổng kết phiên:** thứ tự nội dung là trạng thái/độ phủ, kết quả từng câu, rồi điểm thiếu đã xác nhận và liên kết hành động tiếp theo. Dùng các thẻ một cột thay cho bảng rộng để câu hỏi dài vẫn đọc được ở màn hình hẹp. Không tạo điểm năng lực chung; `total_score: null` phải giữ nguyên ý nghĩa chưa đủ căn cứ.
- **U06 — Bài tập:** đặt lý do khớp điểm thiếu lên trước, sau đó mới tới nội dung bài, tiên quyết, thời lượng ước tính và nguồn. Dùng cùng nền trắng, nhãn trạng thái có chữ và màu từ design token; trên màn hình hẹp xếp theo một cột.
- **Phạm vi sprint:** bảng việc U06 yêu cầu có trang bài tập, dù luồng demo P02 trước đây hoãn CTA S06. Giao diện chỉ cho bắt đầu biến thể khi API xác nhận khả dụng và cung cấp thao tác bắt đầu gắn đúng kỹ năng. Hợp đồng P04 hiện mới có cờ `eligible_alternate_question_available`, chưa có endpoint bắt đầu lượt luyện; trong thời gian chờ I06, nút được giữ vô hiệu và nêu rõ lý do. Không dùng endpoint chuyển câu thường để giả làm biến thể theo kỹ năng.
