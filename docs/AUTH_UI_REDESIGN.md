# Thiết kế lại giao diện Đăng nhập & Tạo tài khoản (`auth.html` / `auth.css`)

> **Skill áp dụng:** Đã cài đặt `ui-ux-pro-max` từ [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) vào [`.agents/skills/ui-ux-pro-max/`](../.agents/skills/ui-ux-pro-max/SKILL.md) và chạy trực tiếp công cụ gợi ý (`scripts/search.py --design-system`, `--domain ux`, `--domain style`, `--stack html-tailwind`) kết hợp [wcag-audit-patterns](../.agents/skills/wcag-audit-patterns/SKILL.md), đồng bộ với bộ design tokens của `interviewUS`.

---

## 1. Phân tích vấn đề ở phiên bản trước

Dựa trên ảnh chụp thực tế của người dùng (Dark Mode, EN) và kiểm tra mã nguồn:

1. **Lỗi hiển thị khóa i18n thô (`auth.showcase_title`, `auth.showcase_desc`, ...):** Dùng khóa `t('auth.showcase_*')` mới thêm trong khi server đang chạy chỉ giữ bảng dịch nạp lúc khởi động, khiến người dùng thấy tên khóa thô.
2. **Khoảng trống thừa và mất cân đối chiều cao:** `.auth-layout` ép `min-height: clamp(36rem, 72dvh, 45rem)` (~720px), trong khi biểu mẫu Đăng nhập chỉ gồm 2 ô nhập (`Email`, `Mật khẩu`), tạo khoảng trống lớn phía trên/dưới ở cả hai cột.
3. **Cột minh họa Dark Mode mờ và thiếu hài hòa:** Đặt thêm một hộp tối phụ chứa văn bản mô phỏng lên nền gradient tối `#0D201E -> #081110` cạnh nền `#0C0E0F` khiến tổng thể bị xám đục, thiếu điểm nhấn.
4. **Lặp thông tin điều hướng:** Cùng một hành động chuyển qua lại giữa *Đăng nhập* và *Tạo tài khoản* xuất hiện lặp ở cả thanh tab, tiêu đề `<h1>`, và dòng liên kết dưới nút gửi.
5. **Chưa căn giữa tuyệt đối theo cả hai trục:** `.app-shell` kế thừa `min-height` từ layout có header nên khối `.auth-layout` dễ bị đẩy lệch thay vì nằm cân giữa khung nhìn.

---

## 2. Định hướng thiết kế mới

### 2.1. Bảng màu (Tokens kế thừa `tokens.css` & `theme.css`)

| Vai trò | Light Mode | Dark Mode | Ghi chú tương phản |
| --- | --- | --- | --- |
| Nền trang (`--auth-canvas`) | `#F4F6F5` | `#050607` | Nền tĩnh, thêm ánh glow nhẹ góc trái (`rgb(var(--auth-primary-rgb) / .07)`) |
| Khung biểu mẫu (`--auth-surface`) | `#FFFFFF` | `#0C0E0F` | Bề mặt chính chứa form |
| Ô nhập liệu (`--auth-surface-low`) | `#EFF2F1` | `#090B0C` | Chuyển sang `--auth-surface` + viền `--auth-primary` khi focus |
| Cột minh họa (`.auth-showcase`) | `#EFF2F1` + radial `#0B4E4A` 8% | `#0F1716` + radial `#5FA396` 10% | Tách ranh giới rõ bằng `1px solid var(--auth-border)` |
| Nhấn chính (`--auth-primary-solid`) | `#0B4E4A` (chữ `#FFFFFF`) | `#163B36` (chữ `#FFFFFF`) | Đạt WCAG AAA (> 10:1) |
| Chữ chính / phụ | `#162626` / `#3F4E4D` | `#F3F5F5` / `#C3CACA` | Đạt WCAG AA (>= 4.5:1) |

### 2.2. Typography (`Be Vietnam Pro`)

- **Thương hiệu (`interviewUS`)**: `1.1875rem` (19px), `font-weight: 700`, `letter-spacing: -0.03em`.
- **Tiêu đề trang (`h1`)**: `clamp(1.5rem, 2vw, 1.75rem)` (24–28px), `font-weight: 700`, `line-height: 1.24`.
- **Phụ đề & nhãn ô nhập**: `0.9375rem` (15px), `font-weight: 600` cho nhãn, `400` cho input.
- **Văn bản phụ / gợi ý mật khẩu**: `0.8125rem` (13px), rõ nét, không dùng `ALL-CAPS` trang trí.

### 2.3. Bố cục & Wireframe

```text
Desktop (>= 781px) — max-width: 960px, căn giữa cả 2 trục, chiều cao ôm sát nội dung:
┌─────────────────────────────────────┬───────────────────────────────────┐
│ [Logo interviewUS]        [VI | EN] │                                   │
│                                     │      ┌─────────────────────┐      │
│ [ Đăng nhập ]  [ Tạo tài khoản ]    │      │   Minh họa 3D       │      │
│                                     │      │   Teal Glass        │      │
│ Đăng nhập                           │      │   (260px × 260px)   │      │
│ Tiếp tục hành trình luyện tập…      │      └─────────────────────┘      │
│                                     │                                   │
│ Email                               │   Không gian luyện phỏng vấn      │
│ [ mail ] name@example.com           │   của bạn.                        │
│                                     │   Câu hỏi có nguồn. Phản hồi      │
│ Mật khẩu                            │   theo tiêu chí rõ ràng.          │
│ [ lock ] Nhập mật khẩu      [ eye ] │                                   │
│                                     │   (✓) Lưu bài làm, xem lại phản   │
│ [         Đăng nhập ->            ] │       hồi và theo dõi tiến độ.    │
│ ─────────────────────────────────── │                                   │
│ <- Khám phá trang chủ               │                                   │
└─────────────────────────────────────┴───────────────────────────────────┘

Mobile / Màn hình hẹp (<= 780px) — max-width: 480px, 1 cột gọn, ẩn cột minh họa:
┌─────────────────────────────┐
│ [Logo interviewUS] [VI | EN]│
│ [ Đăng nhập ] [ Tạo TK ]    │
│ Tiêu đề + Form + Nút CTA    │
│ <- Khám phá trang chủ       │
└─────────────────────────────┘
```

### 2.4. Nguyên tắc tinh gọn & Tiếp cận (WCAG 2.2 AA)

1. **Không lặp điều khiển:** Bỏ dòng *"Chưa có tài khoản? Tạo tài khoản"* dưới chân form vì thanh tab chuyển chế độ ở đầu form đã làm rõ việc này; giữ 1 lối thoát sạch là *"Khám phá trang chủ"*.
2. **An toàn i18n tức thì:** Dùng các cụm từ chuẩn đã có sẵn trong `vi.json` / `en.json` qua filter `| tr` và `data-i18n-phrase` để không bao giờ hiển thị key thô.
3. **Vùng chạm >= 44px:** Mọi tab, nút ẩn/hiện mật khẩu, ô nhập liệu (`46px`), nút chính (`48px`) và liên kết chân trang (`44px`) đều đạt kích thước thao tác chuẩn.
4. **Hỗ trợ bàn phím & trình đọc màn hình:** Giữ nguyên `id`/`name`/`aria-describedby`/`aria-invalid`/`role="alert"` và `prefers-reduced-motion: reduce` để tương thích tuyệt đối với `auth.js` và `AuthController`.

---

## 3. Kế hoạch triển khai & kiểm chứng

1. Cập nhật [auth.html](../source/view/templates/auth.html) theo cấu trúc 2 cột gọn, dùng 100% phrase i18n có sẵn và placeholder trung tính `name@example.com`.
2. Cập nhật [auth.css](../source/view/static/css/auth.css) với căn giữa `grid; place-items: center`, kích thước `max-width: 960px`, `min-height >= 44px` cho toàn bộ điều khiển tương tác, Dark/Light mode cân bằng, và giữ nguyên style trang tài khoản (`/auth/account`).
3. Dọn các khóa thừa chưa dùng khỏi `vi.json` / `en.json`.
4. Chạy lại bộ test template/i18n/auth (`pytest`) và kiểm tra render cả `/auth/login` và `/auth/register` ở `vi` và `en`.
