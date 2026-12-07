# Hướng dẫn thiết kế Effect & Âm thanh (Sound FX)

Tài liệu này tổng hợp đề xuất về hiệu ứng chuyển động (micro-interactions) và âm thanh phản hồi (sound FX) phù hợp với ứng dụng luyện phỏng vấn kỹ thuật tiếng Việt.

---

## 1. Nguyên tắc chung

Ứng dụng luyện phỏng vấn là công cụ **tập trung và học tập**, không phải game giải trí. Mọi hiệu ứng và âm thanh cần tuân thủ 4 nguyên tắc:

1. **Tinh tế & ngắn gọn:** Thời lượng âm thanh từ `70ms – 350ms`, animation ngắn gọn, không che khuất nội dung hoặc chặn thao tác của người dùng.
2. **Không gây áp lực khi đang làm bài:** Không phát tiếng gõ phím, tiếng tích tắc đếm giờ liên tục, hay hiệu ứng nhấp nháy trong lúc người dùng đang viết câu trả lời hoặc code.
3. **Tôn trọng khả năng tiếp cận (Accessibility):**
   - Mọi hiệu ứng chuyển động mới phải tôn trọng `@media (prefers-reduced-motion: reduce)` (như [ux.js](../source/view/static/js/ux.js) và [learning_celebration.js](../source/view/static/js/learning_celebration.js) đang áp dụng).
   - Trạng thái đúng/sai/lỗi phải thể hiện rõ bằng chữ và icon, không phụ thuộc hoàn toàn vào âm thanh hay màu sắc.
4. **Quyền kiểm soát của người dùng:** Luôn có nút **Bật / Tắt âm thanh (Mute/Unmute)** dễ thấy (lưu trạng thái trong `localStorage`) và chỉ phát âm thanh sau khi người dùng đã có tương tác (click/submit) để tránh bị trình duyệt chặn autoplay.

---

## 2. Hiện trạng trong dự án

- **Đã có:**
  - Hiệu ứng pháo hoa canvas không chặn thao tác (`LearningCelebration`) tại [learning_celebration.js](../source/view/static/js/learning_celebration.js) và [learning_effects.css](../source/view/static/css/learning_effects.css), đang được gọi trong [learning_path.js](../source/view/static/js/learning_path.js).
  - Animation chuyển vùng nội dung chính và đánh dấu lỗi form tôn trọng `prefers-reduced-motion` tại [ux.js](../source/view/static/js/ux.js).
  - Toast thông báo lưu nháp (`showServerSaveToast`) và trạng thái hoạt động trong [workspace.js](../source/view/static/js/workspace.js).
- **Chưa có:**
  - Hệ thống âm thanh phản hồi (Web Audio API hoặc file audio tĩnh).
  - Hiệu ứng cho trang kết quả đánh giá, tổng kết phiên và bài tập gợi ý.

---

## 3. Đề xuất vị trí thêm Effect & Âm thanh

### 3.1. Lộ trình học (`learning_path.html` / `learning_path.js`)

| Tình huống | Effect hình ảnh | Âm thanh đề xuất |
| :--- | :--- | :--- |
| Tick hoàn thành 1 mục nhỏ | Thanh tiến độ trượt mượt (`transition`), node vừa hoàn thành pulse/glow nhẹ một nhịp. | Tiếng **pop / gỗ gõ nhẹ** (`~70–90ms`), âm ấm. |
| Hoàn thành cả chặng (`whole: true`) | Giữ nguyên pháo hoa `LearningCelebration` hiện có. | Hợp âm **chime 2–3 nốt đi lên** (ví dụ `C5 → E5 → G5`, `~300–400ms`) phát đồng bộ lúc bung pháo hoa. |

### 3.2. Phòng phỏng vấn (`workspace.html` / `workspace.js`)

| Tình huống | Effect hình ảnh | Âm thanh đề xuất |
| :--- | :--- | :--- |
| Đang gõ câu trả lời / code | **Không thêm hiệu ứng gây nhiễu.** | **Im lặng.** |
| Lưu nháp thành công (`showServerSaveToast`) | Toast slide/fade nhẹ khi xuất hiện. | **Im lặng** (hoặc không cần âm thanh vì auto-save diễn ra thường xuyên). |
| Bấm gửi câu trả lời (`#submit-answer`) | Hiển thị shimmer / pulse nhẹ ở vùng trạng thái chờ AI chấm. | Tiếng **whoosh cực nhẹ** hoặc **soft click** xác nhận đã gửi (`~80ms`). |
| AI chấm xong / trả về câu hỏi nối tiếp | Nội dung mới fade-in mượt vào khung hiển thị. | Một nốt **ping êm dịu** (giống thông báo tin nhắn nhẹ) để người dùng nhận biết đã có phản hồi. |
| Lỗi gửi bài / lỗi validation | Viền đỏ nhẹ + thông báo rõ cách khắc phục. | Một tiếng **thud trầm, ngắn** (`~100ms`). **Không** dùng tiếng "BEEP" chói tai. |

### 3.3. Kết quả đánh giá & Tổng kết phiên (`evaluation_result.html`, `summary.html`)

| Tình huống | Effect hình ảnh | Âm thanh đề xuất |
| :--- | :--- | :--- |
| Mở trang kết quả (điểm đạt / hoàn thành phiên) | Số điểm tổng chạy tăng dần (*count-up* trong `~400–500ms`); thanh điểm rubric trượt mượt vào vị trí; thẻ nhận xét hiện lần lượt (*staggered fade-in*). | Hợp âm **marimba / piano điện tử** ấm áp, chững chạc (`~350ms`). |
| Mở trang kết quả (điểm thấp / cần cải thiện nhiều) | Giữ animation hiện số điểm trung tính, không làm nổi bật tiêu cực. | **Im lặng** (tránh tạo cảm giác bị phạt hoặc nản lòng). |

### 3.4. Bài tập gợi ý & Thao tác phụ (`exercise.html`, `notifications.html`)

| Tình huống | Effect hình ảnh | Âm thanh đề xuất |
| :--- | :--- | :--- |
| Hoàn thành bài tập gợi ý | Icon checkmark SVG vẽ nét mượt. | Một tiếng **ding nhẹ** (`~150ms`). |
| Copy code / copy bản nháp (`#copy-draft-btn`) | Icon đổi sang `✓` kèm nhún nhẹ (`scale`). | **Im lặng.** |
| Hover, chuyển tab, đóng/mở menu | Transition CSS nhẹ (`150–180ms`). | **Im lặng** (tránh lạm dụng âm thanh cho thao tác điều hướng). |

---

## 4. Chất liệu âm thanh (Sound Design)

- **Âm sắc (Timbre):** Ưu tiên âm **mộc / điện tử tối giản** (soft synth, marimba, giọt nước) dùng sóng `sine` hoặc `triangle` kết hợp fade-in/fade-out mượt (ADSR envelope).
- **Dải tần:** Tập trung ở khoảng trung–ấm (`300Hz – 900Hz`). Tránh sóng `square` hoặc `sawtooth` (dễ gây chói kiểu game 8-bit).
- **Âm lượng:** Giữ mức nhỏ, tinh tế (`15% – 25%` gain) để người dùng đeo tai nghe không bị giật mình.
- **Cảm giác tham chiếu:** Gọn gàng, chuyên nghiệp kiểu **Linear / Notion**, kết hợp phản hồi tích cực nhẹ nhàng kiểu **Duolingo** ở phần lộ trình học.

---

## 5. Gợi ý triển khai kỹ thuật

### Phương án khuyên dùng: Web Audio API thuần (Zero Asset)

Tạo một module độc lập (ví dụ `source/view/static/js/sound_fx.js`) tự tổng hợp 4–5 âm thanh cơ bản:

- `playTick()` — tick hoàn thành mục nhỏ
- `playCelebrate()` — hợp âm chúc mừng khi hoàn thành chặng / phiên
- `playNotify()` — ping nhẹ khi AI phản hồi xong
- `playSoftError()` — tiếng trầm ngắn khi gặp lỗi

**Ưu điểm:**
- Không cần tải thêm file `.mp3` / `.wav` từ mạng, phản hồi tức thì (`0ms` độ trễ).
- Dễ kiểm soát âm lượng, cao độ và tắt/bật tập trung tại một chỗ.
- Phù hợp với kiến trúc tĩnh hiện tại trong `source/view/static/js/`.

### Phương án thay thế: File audio siêu nhẹ

Nếu muốn âm sắc tự nhiên hơn (ví dụ tiếng gõ gỗ hoặc marimba thu sẵn), có thể đặt các file `.ogg` / `.mp3` dung lượng nhỏ (`< 15KB/file`) tại `source/view/static/audio/` và preload khi người dùng bật âm thanh.

---

## 6. Checklist trước khi đưa vào sử dụng

- [ ] Có nút Mute/Unmute toàn cục và lưu lựa chọn vào `localStorage`.
- [ ] Không phát âm thanh tự động khi vừa tải trang (chỉ phát sau thao tác người dùng).
- [ ] Mọi animation mới đều có nhánh `@media (prefers-reduced-motion: reduce)`.
- [ ] Đã kiểm tra trên giao diện hẹp (mobile) và bàn phím (keyboard navigation) để đảm bảo effect không che nút hoặc làm nhảy layout.
