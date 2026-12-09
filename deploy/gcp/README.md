# Triển khai interviewUS trên GCP VM (Phương án B)

Hướng dẫn vận hành ngắn gọn để triển khai **interviewUS** trên máy ảo Google Cloud Compute Engine (Ubuntu 22.04/24.04 LTS) sử dụng **Nginx + Let's Encrypt/DuckDNS + systemd + Antigravity CLI (`agy`)**.

> **Lưu ý kiến trúc:** Ứng dụng dùng SQLite tại `/var/lib/interviewus/interview.sqlite3` nên `uvicorn` chạy cố định `--workers 1` để tránh tranh chấp ghi đồng thời.

---

## 1. Tạo GCP VM (Compute Engine)

1. Mở **Google Cloud Console → Compute Engine → VM instances → Create instance**.
2. Cấu hình khuyến nghị:
   - **Region / Zone:** `asia-southeast1` (Singapore) cho độ trễ thấp từ Việt Nam.
   - **Machine type:** `e2-small` (2 vCPU, 2 GB RAM) hoặc `e2-medium` (4 GB RAM nếu nhiều người dùng thử cùng lúc).
   - **Boot disk:** Ubuntu `22.04 LTS` hoặc `24.04 LTS`, dung lượng `20–30 GB` (Standard persistent disk).
   - **Firewall:** Tích chọn **Allow HTTP traffic** (`http-server`) và **Allow HTTPS traffic** (`https-server`).
   - **Networking (khuyến nghị):** Gán **Static External IP** để địa chỉ IP không đổi khi khởi động lại VM.
3. Sau khi VM chạy, SSH vào VM và ghi lại **External IP**.

---

## 2. Trỏ tên miền (DuckDNS hoặc Domain riêng)

### Cách A — DuckDNS miễn phí (nhanh nhất cho demo/nhóm học phần)

1. Truy cập [duckdns.org](https://www.duckdns.org/), đăng nhập và tạo subdomain (ví dụ: `interviewus.duckdns.org`).
2. Dán **External IP** của GCP VM vào ô `current ip` và bấm **update ip**.

### Cách B — Tên miền riêng

Tạo bản ghi DNS dạng **A**:
- **Host / Name:** `@` hoặc `interview` (ví dụ `interview.example.com`)
- **Value:** `<External IP của GCP VM>`

Kiểm tra DNS đã phân giải đúng IP trước khi chạy Certbot:

```bash
dig +short interviewus.duckdns.org
```

---

## 3. Chạy script cài đặt tự động (`setup_vm.sh`)

SSH vào VM, tải script (hoặc clone repo tạm) và chạy với `--domain`:

```bash
git clone --branch dev https://github.com/pmai4118-ux/Computational_thinking_proj.git /tmp/interviewus-bootstrap
sudo bash /tmp/interviewus-bootstrap/deploy/gcp/setup_vm.sh --domain interviewus.duckdns.org
rm -rf /tmp/interviewus-bootstrap
```

Script `setup_vm.sh` có tính **idempotent** (chạy lại an toàn) và sẽ tự động:
- Cài `git`, `curl`, `nginx`, `certbot`, `python3-certbot-nginx`, `sqlite3`, `cron`, `openssl`.
- Cài `uv`, Python `3.11` và Antigravity CLI (`agy`) cho tài khoản chạy ứng dụng.
- Clone/cập nhật nhánh `dev` vào `/opt/interviewus` và chạy `uv sync --locked`.
- Tạo `/etc/interviewus.env` (tự sinh `AUTH_SECRET_KEY` 64 ký tự hex, quyền `600`, không ghi đè nếu đã tồn tại).
- Validate và nạp bộ câu hỏi nguồn mở vào `/var/lib/interviewus/interview.sqlite3` qua `source.service.question_bank_service`.
- Cài `interviewus.service` (`systemd`), cấu hình Nginx reverse proxy (`proxy_read_timeout 300s`) và cron sao lưu SQLite mỗi ngày lúc `03:15` vào `/var/backups/interviewus/` (giữ 14 ngày).

---

## 4. Đăng nhập `agy` OAuth qua SSH

Vì VM không có giao diện đồ họa, đăng nhập `agy` bằng đúng user chạy dịch vụ (mặc định là user SSH hiện tại):

1. Nếu trình duyệt OAuth cần callback về `localhost` trên VM, mở phiên SSH kèm port forwarding từ máy cá nhân (ví dụ cổng callback mà `agy` hiển thị, hoặc dùng chế độ dán mã/URL trên terminal):
   ```bash
   ssh -L <port>:127.0.0.1:<port> <user>@<VM_EXTERNAL_IP>
   ```
2. Trên VM, chạy `agy` dưới đúng user chạy dịch vụ:
   ```bash
   export PATH="$HOME/.local/bin:$PATH"
   agy
   ```
3. Mở đường dẫn OAuth hiển thị trên terminal bằng trình duyệt ở máy cá nhân, đăng nhập tài khoản Google có gói Antigravity, sau đó hoàn tất xác thực trên terminal và thoát `agy` (`Ctrl+D` hai lần hoặc `/exit`).
4. Kiểm tra model khả dụng và khởi động lại dịch vụ để nạp phiên đăng nhập:
   ```bash
   agy models
   sudo systemctl restart interviewus
   ```

---

## 5. Bật HTTPS với Let's Encrypt

Sau khi tên miền đã trỏ đúng về External IP của VM:

```bash
sudo certbot --nginx -d interviewus.duckdns.org
```

Certbot sẽ tự cấp chứng chỉ TLS, cấu hình chuyển hướng HTTP → HTTPS trong `/etc/nginx/sites-available/interviewus` và bật gia hạn tự động.

---

## 6. Kiểm tra xác nhận

```bash
# 1. Kiểm tra trạng thái systemd
sudo systemctl status interviewus --no-pager

# 2. Kiểm tra health endpoint nội bộ
curl -fsS http://127.0.0.1:8000/health
# Kỳ vọng: {"status":"ok","provider":"antigravity","demo_mode_label":null}

# 3. Kiểm tra qua HTTPS công khai
curl -fsS https://interviewus.duckdns.org/health

# 4. Xem log ứng dụng khi cần gỡ lỗi
sudo journalctl -u interviewus -f
```

Mở `https://interviewus.duckdns.org/` trên trình duyệt, đăng ký tài khoản tại `/auth/register`, bắt đầu một phiên luyện tập và nộp câu trả lời để xác nhận AI chấm điểm hoạt động bình thường.

---

## 7. Cập nhật ứng dụng & Sao lưu dữ liệu

### Cập nhật bản mới từ `origin/dev`

```bash
sudo /opt/interviewus/deploy/gcp/update_app.sh
```

Script sẽ kéo `origin/dev`, chạy `uv sync --locked`, khởi động lại `interviewus` và kiểm tra `http://127.0.0.1:8000/health`.

### Sao lưu và khôi phục SQLite

- Bản sao lưu hằng ngày nằm tại `/var/backups/interviewus/interview-YYYYMMDD.sqlite3` (tạo bằng lệnh `.backup` nguyên tử của `sqlite3`).
- Khôi phục thủ công khi cần:
  ```bash
  sudo systemctl stop interviewus
  sudo cp /var/backups/interviewus/interview-YYYYMMDD.sqlite3 /var/lib/interviewus/interview.sqlite3
  sudo chown <app-user>:<app-user> /var/lib/interviewus/interview.sqlite3
  sudo systemctl start interviewus
  ```
