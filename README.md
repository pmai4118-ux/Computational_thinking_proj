# Computational_thinking_proj

## Java Backend self-study roadmap (27/11/2026)

Open **`/learning-path`** in the running app. The new link catalog contains
24 lessons, 78 reading units, 48 sourced local practices and 87 resources;
the same data is available as [Markdown](docs/JAVA_BACKEND_ROADMAP.md) and
[JSON](data/learning/java_backend_v1.json). Confirm a goal and time budget to
create a deterministic prerequisite plan. Reading is free by default; paid
Coursera programs and potentially billed cloud labs are clearly distinguished.
Progress checkboxes are self-reported, not mastery scores. See
[implementation and limits](docs/JAVA_BACKEND_IMPLEMENTATION.md).

Computational Thinking class project for **interviewUS** — a Vietnamese technical interview practice web app for **Backend Intern / Fresher** preparation with deterministic rubric scoring, exact answer-evidence quotes, failure/retry preservation, and reviewed exercise recommendations.

Current integrated branch handoff: [NewDemo features, adaptive question rules and verification](docs/NEWDEMO_HANDOFF.md) (merged into `codex/mvp-flow` keeping automatic background `EvaluationQueue` grading and the mandatory 4/4 completion gate). The [Demo handoff](docs/DEMO_HANDOFF.md) retains earlier merge history.

---

## 1. Quick Start (Windows PowerShell, From a Clean Checkout)

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run all commands from the repository root:

```powershell
# 1. Install pinned Python 3.11 and locked dependencies
uv python install 3.11
uv sync --locked
uv pip check

# 2. Run the offline automated test suite (no API key or network required)
uv run --locked python -m pytest -q

# 3. Validate and import the reviewed open-source question & exercise bank into SQLite
uv run --locked python -m source.service.question_bank_service --database .local/interview.sqlite3
```

`uv sync --locked` creates `.venv`, installs the exact dependency versions locked in [uv.lock](uv.lock) (FastAPI, Pydantic, Jinja2, Uvicorn, pytest, httpx), and installs the local `source` package in editable mode.

> **Verified locally on Windows x64 (CPython 3.11):** locked install and `uv pip check` at the earlier Demo handoff; on `codex/mvp-flow` (Antigravity `gemini-4-hydrogen-medium` + `fixture`, without Gemini REST API mode, with `/profile`, `/jd`, bounded adaptive follow-up probing, and `/replays`), the seed import validator (`blocked: false`, 4 skills, 9 sources, 8 rubrics, 8 questions, 5 exercises), offline pytest suite (**258 passed, 2 skipped**), and four Node UI suites (**17 passed, 0 failed**) passed. The two opt-in live Antigravity tests (`DEMO_LIVE_TEST=1`, `E09_LIVE_TEST=1`) remain skipped until enabled against an authenticated `agy` session. Clean-machine verification by a separate teammate is tracked in [demo script](docs/demo_script.md#6-clean-machine-verification-checklist-q07-step-3).

The normal application defaults to live `antigravity`; only the offline pytest suite skips two Antigravity calls and one optional Gemini API-key call until explicitly enabled. This keeps the repeatable code tests usable without an authenticated AI account or network. It does not establish grading accuracy; see the [held-out evaluation report](docs/evaluation_report.md) for current evidence and its limits.

Use imports with the existing MVC-S package capitalization (`source.Model`, `source.Control`, `source.service`, `source.view`). When intentionally changing dependencies, edit [pyproject.toml](pyproject.toml), run `uv lock`, re-run `uv sync --locked`, `uv pip check`, and `uv run --locked python -m pytest`, and commit both `pyproject.toml` and `uv.lock`.

---

## 2. Open-Source Content Validation & Import (C08)

All questions, rubrics, and exercises live in `data/seed/` and come from verified open-source repositories with recorded commit SHAs, licenses, and independent reviews (see [docs/QUESTION_PROVENANCE_HANDOFF.md](docs/QUESTION_PROVENANCE_HANDOFF.md) and [docs/THIRD_PARTY_NOTICES.md](docs/THIRD_PARTY_NOTICES.md)).

Validate and import the catalog explicitly before running a demo:

```powershell
uv run --locked python -m source.service.question_bank_service --database .local/interview.sqlite3
```

- Pass `--seed-dir <path>` to validate an alternate seed folder.
- A successful run exits with code `0` and prints a JSON report with `"blocked": false`, `accepted`, `imported`, `excluded`, and `issues` (currently **8 approved questions** across 4 categories and **5 approved exercises**).
- Re-running against the same unchanged database imports `0` new rows safely.
- When the server starts against an empty database (`auto_seed=True` in `source/main.py`), it invokes the same validator automatically.
- **Important SQLite note:** The importer does not overwrite existing question versions already stored in an older SQLite file. If you previously ran an older checkout and want updated seed content without deleting learner history, point `DATABASE_PATH` to a fresh filename under `.local/` (for example `.local/interview-demo.sqlite3`).

See [data/seed/README.md](data/seed/README.md) for full C08 validation and blocking rules.

---

## 3. Configuration & Environment Variables

[.env.example](.env.example) lists every environment variable read by `source.config.load_settings()`. Export variables in the launching PowerShell session (or via an ignored local `.env` loader). **Never commit real keys, `.env`, or `.local/` SQLite files to Git.**

| Variable | Default | Valid Range / Purpose |
| --- | --- | --- |
| `EVALUATION_PROVIDER` | `antigravity` | `antigravity` (live AI via `agy`) or `fixture` (explicit offline deterministic demo/testing, labeled **Dữ liệu minh họa**). |
| `DATABASE_PATH` | `.local/interview.sqlite3` | SQLite file path. Inside the checkout, must be under `.local/` or end with `.sqlite3`. Relative paths resolve from the working directory (launch from repo root). |
| `ANTIGRAVITY_MODEL` | `gemini-4-hydrogen-medium` | Model slug listed by `agy models` (without a `models/` prefix). |
| `ANTIGRAVITY_TIMEOUT_SECONDS` | `120` | Finite number between `1` and `300` seconds per Antigravity evaluation attempt. |
| `ANTIGRAVITY_EXECUTABLE` | `agy` | CLI binary name or full path to `agy.exe` on Windows (`.cmd`/`.bat` shims are rejected). |
| `GEMINI_MAX_RETRIES` | `1` (`0` in `run_demo.ps1`) | `0` or `1` automatic transient retry. `run_demo.ps1` sets `0` so the student explicitly decides whether to retry after a timeout. |
| `GEMINI_REQUEST_BUDGET` | `50` | Cumulative request cap persisted in SQLite (`gemini_budget` table) across restarts; `0` blocks all live calls. |
| `GEMINI_INPUT_BYTES` | `250000` | Maximum UTF-8 request payload size in bytes. |
| `GEMINI_RESPONSE_BYTES` | `1000000` | Maximum response payload size in bytes. |
| `GEMINI_OUTPUT_TOKENS` | `4096` | Reserved shared output limit setting. |
| `AUTH_SECRET_KEY` | generated in `.local/` | Optional secret for account owner tokens. Set a private key of at least 32 bytes when hosting. |
| `DEMO_ACCOUNT_EMAIL` | unset | Optional fixture-only demo login; set together with `DEMO_ACCOUNT_PASSWORD`. |
| `DEMO_ACCOUNT_PASSWORD` | unset | Public demo password; the app hashes it with Argon2id and provisions it only in fixture mode. |

Account registration and sign-in are available at `/auth/register` and `/auth/login`.
Local email/password accounts use Argon2id hashes and require at least 8 characters.
The homepage and read-only question bank are public. Starting practice, profile,
notifications, and other APIs require sign-in; private pages go to login and private
API requests return `401`.
The signed-in profile at `/auth/account` stores candidate contact, education, career-stage,
and target-position details separately from the evidence-based competency profile.
In-app notices for completed interviews, assessment results, and account security are
available at `/notifications`. See [account setup and security limits](docs/ACCOUNT_AUTHENTICATION.md)
and the [notification behavior](docs/NOTIFICATIONS.md).

### Tài khoản demo dùng chung

Chỉ dùng tài khoản này khi chạy chế độ `fixture` trên bản sao local của dự án:

- Email: `demo@interviewus.test`
- Mật khẩu: `Mango-Cedar-Lantern-94!`

Đặt hai biến sau trước khi chạy fixture. Ứng dụng tạo tài khoản một lần trong
database SQLite local nếu tài khoản chưa tồn tại; mật khẩu chỉ được lưu dưới dạng
Argon2id. Tài khoản demo không được tạo trong chế độ live. Mỗi người clone repo có
database riêng trong `.local/`, nên không có hồ sơ hoặc thông tin đăng nhập nào được
đẩy lên GitHub.

---

## 4. Running the Application (Live vs. Offline Modes)

The application **never** silently falls back to `fixture` when live AI fails. On provider failure, the student's original answer stays saved in SQLite (`total_score=null`) and the UI displays an explicit retry action.

### Mode A — Primary Live Demo (`antigravity`, Recommended)

1. Sign in to the local Antigravity CLI once (`agy`) and confirm the configured model is available:
   ```powershell
   agy models
   ```
   *(If `agy` is installed outside your `PATH` on Windows, point to the native binary first: `$env:ANTIGRAVITY_EXECUTABLE = "$env:LOCALAPPDATA\agy\bin\agy.exe"`.)*
2. Optionally set a fresh database for a clean demo run:
   ```powershell
   $env:DATABASE_PATH = ".local/interview-demo.sqlite3"
   ```
3. Start the server from the repository root:
   ```powershell
   .\run_demo.ps1
   ```
4. Open `http://127.0.0.1:8000/` in your browser and verify `http://127.0.0.1:8000/health` returns `{"status":"ok","provider":"antigravity","demo_mode_label":null}`.

### Mode B — Offline Deterministic Mode (`fixture`, Development / Testing Only)

Use this mode when running offline without AI credentials. Every page displays the **Dữ liệu minh họa** badge. **Do not present fixture scores as evidence of live AI grading quality.**

```powershell
$env:EVALUATION_PROVIDER = "fixture"
$env:DATABASE_PATH = ".local/interview-fixture.sqlite3"
$env:DEMO_ACCOUNT_EMAIL = "demo@interviewus.test"
$env:DEMO_ACCOUNT_PASSWORD = "Mango-Cedar-Lantern-94!"
uv run --locked uvicorn source.main:create_app --factory --host 127.0.0.1 --port 8000
```

Verify `http://127.0.0.1:8000/health` returns `{"status":"ok","provider":"fixture","demo_mode_label":"Dữ liệu minh họa"}`.

Static assets under `/static/` use `Cache-Control: no-store` and send the file
instead of a `304 Not Modified` response, including when the browser sends old
cache validators. CSS, JavaScript, and images are downloaded on each request.
Restart the server after changing this configuration and hard-refresh the browser
with **Ctrl+Shift+R** to discard any previously cached assets.

---

## 5. Verification & Opt-In Live Tests

Run all offline automated tests (no network, uses temporary SQLite databases):

```powershell
uv run --locked python -m pytest -q
```

If Node.js is installed, also run the frontend UI and recovery test suites:

```powershell
node --test test/view/workspace_recovery.test.cjs test/view/q05_ui_interactions.test.cjs test/view/q06_recovery.test.cjs
```

Run opt-in live Antigravity end-to-end checks (requires an active `agy` sign-in; each test creates a fresh temporary SQLite DB):

```powershell
$env:DEMO_LIVE_TEST = "1"
uv run --locked python -m pytest -q test/Control/test_demo_live_flow.py
Remove-Item Env:DEMO_LIVE_TEST

$env:E09_LIVE_TEST = "1"
uv run --locked python -m pytest -q test/service/test_evaluation_flow.py::test_live_agy_saved_answer
Remove-Item Env:E09_LIVE_TEST
```

---

## 6. Demo Walkthrough & Troubleshooting

- **Final Computational Thinking & Architecture Report (Q08):** [docs/final_report.md](docs/final_report.md)
- **Release Gate & Rehearsal Checklist (Q06/Q08):** [docs/release_checklist.md](docs/release_checklist.md)
- **Step-by-step live demo guide:** [docs/demo_script.md](docs/demo_script.md)
- **Merged features, test evidence, and current limits:** [docs/DEMO_HANDOFF.md](docs/DEMO_HANDOFF.md)

| Symptom | Cause & Fix |
| --- | --- |
| `PSSecurityException` (`running scripts is disabled`) on `.\run_demo.ps1` | Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\run_demo.ps1`. |
| `Python environment missing. Run uv sync --locked first.` | Run `uv sync --locked` from the repository root to create `.venv`. |
| `Antigravity CLI (agy) is missing` or model unavailable | Install/sign in via `agy`, run `agy models`, or set `$env:ANTIGRAVITY_EXECUTABLE = "$env:LOCALAPPDATA\agy\bin\agy.exe"`. |
| `ConfigurationError: Set EVALUATION_PROVIDER...` | Only `antigravity` and `fixture` are supported (the Gemini REST API mode was removed). Set `EVALUATION_PROVIDER=antigravity` or `fixture`. |
| `504 PROVIDER_TIMEOUT` during evaluation | Live Antigravity calls can take 45–80 seconds. Your answer is already saved (`total_score=null`); click **Thử đánh giá lại** or raise `ANTIGRAVITY_TIMEOUT_SECONDS` (up to `300`). |
| Updated seed questions do not appear | Existing SQLite files keep prior immutable versions. Set `$env:DATABASE_PATH = ".local/interview-fresh.sqlite3"` and restart. |
| Port `8000` already in use | Stop the other process or pass `--port 8001` to `uvicorn`. |

---

## 7. Coding Agent Setup

- [AGENTS.md](AGENTS.md) is the shared rulebook for task scope, MVC-S boundaries, and acceptance checks. Codex reads it directly. [Claude Code](CLAUDE.md) and [Cursor](.cursor/rules/project.mdc) have entry points that refer to it.
- [Project skills](.agents/README.md) include five upstream skills and the repository's `$ct-task-workflow` for sprint tasks and handoffs.
- Codex can use the project profiles [`ct_task_implementer`](.codex/agents/ct_task_implementer.toml) for one scoped implementation task and [`ct_change_reviewer`](.codex/agents/ct_change_reviewer.toml) for an independent review. Ask for a profile by name when you want to delegate. If new profiles do not appear in an existing session, open a new session from the repository root.

Example requests:

- “Use `$ct-task-workflow` to implement E05 and verify its acceptance criteria.”
- “Have `ct_change_reviewer` review the current diff against the E05 acceptance criteria.”

Use [docs/TASK_BREAKDOWN.md](docs/TASK_BREAKDOWN.md) and [docs/TASK_INSTRUCTIONS.md](docs/TASK_INSTRUCTIONS.md) to find task IDs and acceptance criteria.


## 8. UI Stitch và lộ trình Java Backend

Mở `/learning-path` để chọn chặng, đọc lesson và tạo kế hoạch theo quỹ thời gian.
Sidebar có thể thu gọn trên desktop và mở như menu trên mobile.
Font Be Vietnam Pro hỗ trợ tiếng Việt; UI dùng HTML/CSS/JS thật thay cho ảnh mẫu.

Xem [bàn giao UI và kiểm tra](docs/STITCH_UI_IMPLEMENTATION.md),
[nguồn thiết kế gốc](design/stitch-java-backend/README.md) và
[học liệu Java Backend](docs/JAVA_BACKEND_ROADMAP.md).


### Loading và ôn tập

Xem [bàn giao loading UX](docs/LOADING_UX_HANDOFF.md) để chạy lại kiểm tra
AI đang đối chiếu, tiến độ thực, retry và endpoint luyện câu khác đã gỡ (410).


## Việt/Anh cho giao diện và nội dung — 04/12/2026

Chọn **VI / EN** ở header, tài khoản hoặc cài đặt. Ngôn ngữ hiển thị áp dụng cho
trang chủ, kho câu hỏi, đề/ràng buộc trong phiên, học liệu Java/Python, lịch sử,
tổng kết và xem lại kết quả. Khung trả lời mặc định dùng **Luận điểm 1, 2, 3…** /
**Argument 1, 2, 3…**; tiêu đề tự đặt và nội dung người học giữ nguyên.

Kho hiển thị **48 câu logic mỗi ngôn ngữ**, một thẻ cho mỗi family. Seed vẫn có
**88 record: 48 VI, 40 EN**. Tám câu còn thiếu record EN dùng bản dịch trình bày;
đây không phải tám record EN được thẩm định độc lập hoặc ngân hàng 96 record.
`question_language` trong URL cũ không ép kho đi ngược locale nữa.

Đổi ngôn ngữ không thay ID/version đề, rubric, ngôn ngữ phiên đã lưu, revision,
bài nộp, quote/offset hoặc điểm. Workspace flush bản nháp trước khi chuyển; lưu lỗi
thì giữ nguyên editor. Các form và lộ trình đổi tại chỗ, giữ lựa chọn và tiến độ.

Catalog UI: `source/view/locales/{vi,en}.json`. Nội dung hiển thị:
`data/localization/public.json`; phần đánh giá chỉ dùng phía server:
`data/localization/assessment.json`. **Không bootstrap catalog assessment.**
Dùng `t(key, params)` / `data-i18n` cho UI và Service presentation cho nội dung;
không dịch toàn bộ DOM hoặc ghi bản dịch ngược vào repository.

API nội bộ của UI gửi `X-Display-Locale: vi|en`. Consumer không gửi header vẫn nhận
nội dung/record gốc. Catalog học liệu API giữ bản gốc để UI có thể render hai chiều.
Nhận xét AI mới có thể trả cả VI/EN trong lần đánh giá hiện có; bản dịch được giữ
trong sidecar riêng `.local/feedback-translations`. Nhận xét cũ chưa có bản dịch
hiển thị trạng thái rõ ràng và nút xem nguyên bản, không gọi lại AI để đổi ngôn ngữ.

Default SQLite import seed idempotent khi startup; không cần xóa database hoặc
lịch sử. Bản dịch/catalog dùng cache trong process: khởi động lại backend sau khi
cập nhật catalog; asset đã được tăng version để nhận script mới.

Xem [kế hoạch và trạng thái FL01–FL12](docs/FULL_LANGUAGE_LOCALIZATION_PLAN.md),
[bàn giao, giới hạn và lệnh kiểm thử](docs/BILINGUAL_LANGUAGE_HANDOFF.md),
[kết quả máy đọc](docs/FULL_LANGUAGE_LOCALIZATION_CHECKS.json) và
[kiểm thử trình duyệt](scripts/check_bilingual_language.cjs).
