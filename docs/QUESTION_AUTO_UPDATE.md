# Quy trình Tự động Cập nhật Kho Câu hỏi (Phase 1 & Phase 2)

Tài liệu này mô tả luồng tự động tạo, kiểm định 5 lớp (kèm chấm thử AI thật),
duyệt và đồng bộ các cặp câu hỏi song ngữ (`vi` + `en`) cùng rubric riêng vào
kho câu hỏi `data/seed/`.

## 1. Kiến trúc dữ liệu tách rời (Không cần sửa code khi thêm câu mới)

| File dữ liệu | Vai trò |
| :--- | :--- |
| `data/seed/source_whitelist.json` | Danh sách nguồn mã nguồn mở đã xác minh giấy phép (SPDX allowlist) cho 4 nhóm câu hỏi. |
| `data/seed/question_catalog_meta.json` | Tiêu đề/mô tả thẻ hiển thị (`/question-bank`), liên kết chủ đề JD (`jd_topic_ids`), và cờ `python_runtime_specific`. |
| `data/seed/java_overrides.json` | Bản chuyển đổi chuẩn Java 17 / Spring Boot / JDBC được `java_track_adapter.py` tự động nạp. |
| `data/seed/question_hints.json` | Gợi ý 3 cấp (`concept`, `approach`, `syntax_edge_case`) tự động hợp nhất cho câu mới. |
| `data/staging/*.json` | Hàng đợi bản nháp đã vượt qua 5 lớp kiểm định (`verified_draft`), chờ người kiểm duyệt độc lập. |

## 2. 5 lớp Cổng Kiểm định Tự động (Automated Quality Gate)

Mỗi gói câu hỏi (Question Pack = 1 câu `vi` + 1 câu `en` + rubric riêng + hints + Java override + 3 đáp án kiểm chuẩn)
đều phải vượt qua toàn bộ 5 lớp trước khi vào `data/staging/`:

1. **Lớp 1 — Schema, Provenance & Blueprint**: Chạy trực tiếp `QuestionBankService.validate()` trên sandbox (commit SHA 40 ký tự, license `verified`, rubric 0–2, `coding_config`, bắt buộc `replay_grounding` cho `technical_case`, khớp `session_blueprints.json`).
2. **Lớp 2 — Chống trùng lặp & Khớp song ngữ VI/EN**: Chặn trùng ID/rubric/code, chặn câu hỏi trùng ý (Jaccard >= 0.70) và bảo đảm `vi`/`en` đồng nhất cấu trúc tiêu chí.
3. **Lớp 3 — Cú pháp Code & Chống rò rỉ Track Java**: Kiểm tra `ast.parse()` cho mọi đoạn Python và chặn rò rỉ cú pháp Python sang track Java.
4. **Lớp 4 — Chấm thử Rubric bằng AI thật**: Chạy 3 đáp án kiểm chuẩn (`strong`, `partial`, `nonsense`) qua `EvidenceValidator` + `RubricScoringService` + AI evaluator thật; bắt buộc `Strong >= 70%`, `Nonsense <= 20%`, và `Strong > Partial >= Nonsense`.
5. **Lớp 5 — Bảo toàn phiên bản & SQLite Dry-Run**: Chạy `QuestionBankService.import_seed()` trên SQLite tạm đã có sẵn 96 câu cũ để chứng minh nạp thêm đúng +2 câu / +2 rubric mà không xung đột phiên bản cũ.

## 3. Lệnh vận hành cục bộ (Chặng 1 — CLI)

```powershell
# Sinh 3 cặp câu hỏi (vi + en) cân bằng 4 nhóm, chạy đủ 5 lớp kiểm định với AI thật (agy/gemini)
uv run --locked python -m source.service.question_ingestion_service generate --count 3 --category all --generator auto --evaluator auto --pr-summary-out .local/pr_summary.md

# Hoặc truyền URL file GitHub cụ thể (có license mở hợp lệ)
uv run --locked python -m source.service.question_ingestion_service generate --count 1 --category ai_code_review --source-url https://github.com/OWASP/CheatSheetSeries/blob/master/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.md

# Xem danh sách các gói đang chờ duyệt trong data/staging/
uv run --locked python -m source.service.question_ingestion_service list

# Kiểm định lại các gói đang ở data/staging/
uv run --locked python -m source.service.question_ingestion_service validate --evaluator auto

# Duyệt & hợp nhất an toàn vào data/seed/ (reviewer phải khác auto-ingestion-bot)
uv run --locked python -m source.service.question_ingestion_service approve --all-verified --reviewer <ten-reviewer>
```

## 4. Tự động cập nhật hàng tuần trên GitHub Actions (Chặng 2)

- Workflow: `.github/workflows/weekly-question-bank-update.yml`
  - **Lịch tự động**: 1 lần/tuần vào **Thứ Hai 02:00 UTC (09:00 sáng giờ Việt Nam)** (`cron: "0 2 * * 1"`).
  - **Số lượng mặc định**: **3 cặp câu hỏi song ngữ (`vi` + `en`)** = 6 câu/đợt.
  - **Hỗ trợ chạy tay**: Vào tab **Actions -> Weekly Question Bank Auto-Update -> Run workflow** để chạy ngay với số lượng/nhóm/URL tùy chọn.
  - **Cơ chế PR an toàn**: Tự tạo nhánh `content/auto-questions-*` và mở Pull Request vào `dev` kèm bảng điểm chấm thử AI (Strong / Partial / Nonsense).
- Workflow bảo vệ PR: `.github/workflows/validate-question-bank.yml` tự động chạy kiểm định kho câu hỏi và `pytest` mỗi khi có PR sửa `data/seed/` hoặc `data/staging/`.

### Thiết lập cần có trên GitHub Repository (1 lần duy nhất)
1. Vào **Settings -> Secrets and variables -> Actions -> New repository secret**:
   - Thêm `GEMINI_API_KEY` (khóa API Google AI Studio / Gemini để workflow sinh gói câu hỏi và chạy Layer-4 calibration).
   - *(Tùy chọn)* Thêm `AUTO_PR_TOKEN` (Fine-grained PAT có quyền `Contents: Read and write` và `Pull requests: Read and write` cho repo) nếu bạn là Collaborator và chưa bật được quyền tự mở PR ở mục 2.
   - *(Tùy chọn)* Thêm repository variable `GEMINI_INGESTION_MODEL` (mặc định `gemini-3.5-flash-lite`).
2. *(Nếu có quyền chủ repo)* Vào **Settings -> Actions -> General -> Workflow permissions**:
   - Bật **Read and write permissions** và tích **Allow GitHub Actions to create and approve pull requests**.
   - Nếu mục 2 chưa bật và chưa có `AUTO_PR_TOKEN`, workflow vẫn tự đẩy nhánh `content/auto-questions-*` thành công và in sẵn link **Compare & pull request** 1-click ngay trong Summary của lượt chạy Actions.
