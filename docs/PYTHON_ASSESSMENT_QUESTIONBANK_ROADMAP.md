# BÀI KIỂM TRA ĐẦU VÀO, KHO CÂU HỎI PYTHON VÀ LỘ TRÌNH PYTHON BACKEND
## TÀI LIỆU KIẾN TRÚC & HƯỚNG DẪN HOẠT ĐỘNG (KHOA + PHÚC)

> **Nhánh thực hiện:** `feat/python-assessment-roadmap-hints`  
> **Người thực hiện:** Khoa + Phúc  
> **Trạng thái:** Đã hoàn thành toàn bộ Frontend & Backend, đạt 286 passed / 3 skipped kiểm thử tự động.

---

## I. TỔNG QUAN CÁC CHỨC NĂNG ĐÃ TRIỂN KHAI

### 1. Phân hệ Bài kiểm tra năng lực đầu vào (Diagnostic Assessment)
- **Mục đích:** Đánh giá năng lực ban đầu của ứng viên vị trí **Python Backend Developer** (Intern/Fresher) trước khi bước vào lộ trình học tập.
- **Cơ chế:**
  - Phiên làm bài chuẩn hóa gồm **4 câu hỏi** đo quét 4 trụ cột kỹ thuật:
    1. *Ngữ nghĩa ngôn ngữ (Language Semantics):* Đánh giá hiểu biết sâu về Mutable Default Arguments, LEGB Scope, Closures, Mutability trong Python.
    2. *Tính nhất quán dữ liệu (Data Consistency):* Giải quyết tình huống bán vượt tồn kho (Overselling) do Race Condition, Webhook Idempotency.
    3. *Thuật toán & Độ phức tạp (Algorithms & Complexity):* Thuật toán giới hạn tần suất gọi Sliding Window Log, Two Sum đa tiền tệ.
    4. *Đánh giá và kiểm chứng mã (Code Review & Verification):* Rò rỉ tài nguyên coroutine khi timeout trong Asyncio, Lỗ hổng SQL Injection khi bypass ORM.
  - Sau khi nộp bài, hệ thống chấm điểm đối chiếu theo **Rubric chuẩn 3 mức (0: Chưa đạt, 1: Đạt một phần, 2: Đạt hoàn chỉnh)** dựa trên trích dẫn bằng chứng (`expected_evidence`).
  - Điểm số và bằng chứng được tự động tổng hợp vào **Hồ sơ năng lực (`CompetencyProfile`)**, phân loại kỹ năng đã đạt (`met`) và kỹ năng còn thiếu (`unmet`).

---

### 2. Phân hệ Kho câu hỏi (Question Bank) & AI Hint Generator
- **Mục đích:** Cho phép người dùng chủ động duyệt thư viện câu hỏi, xem trước cấu trúc Rubric đánh giá, và luyện tập từng câu độc lập.
- **Tính năng nổi bật:**
  - **Bộ lọc đa chiều:** Lọc theo 4 nhóm dạng câu hỏi (Kiến thức lập trình, Tình huống kỹ thuật, Giải thích thuật toán, Đánh giá mã nguồn AI), độ khó, kỹ năng.
  - **Tìm kiếm thời gian thực (Real-time Search):** Tra cứu từ khóa tức thì trong đề bài và ghi chú thích nghi.
  - **Xem chi tiết Rubric:** Modal hiển thị toàn bộ tiêu chí đánh giá, bằng chứng kỳ vọng, thang điểm chi tiết và các cách diễn đạt tương đương được chấp nhận.
  - **Luyện tập câu đơn (1-Question Practice):** Nút *"Luyện câu này"* khởi tạo phiên làm bài `session.practice.*` đưa thẳng người dùng vào Workspace để làm bài.
  - **AI Hint Generator (3 tầng gợi ý định hướng):**
    - `HintService` tích hợp sẵn gợi ý tư duy 3 cấp độ cho từng câu hỏi:
      - *Cấp 1 (Khái niệm cốt lõi):* Nhắc lại quy tắc ngôn ngữ hoặc cơ chế nền tảng.
      - *Cấp 2 (Chiến lược tiếp cận):* Đưa ra giải thuật hoặc cấu trúc dữ liệu phù hợp mà không giải hộ.
      - *Cấp 3 (Ca biên & Cú pháp):* Cảnh báo các lỗi biên tinh vi hoặc cú pháp cần cẩn trọng.
    - Tích hợp trực tiếp vào **Workspace làm bài thi**, ứng viên khi bí ý tưởng có thể bấm mở gợi ý tuần tự mà không sợ lộ đáp án.

---

### 3. Phân hệ Lộ trình Python Backend (`data/learning/python_backend_v1.json`)
- **Mục đích:** Cung cấp bản đồ học tập Python Backend chuẩn mực tương tự lộ trình Java mẫu, kết nối tài liệu lý thuyết chính thống với bài tập thực hành trên các nền tảng ngoài.
- **Quy mô & Cấu trúc dữ liệu:**
  - **38 Tài nguyên học tập chính thống (`resources`):** Python 3.11/3.12 Official Docs, PEP 8, PEP 484, PEP 557, FastAPI Docs, SQLAlchemy 2.0 Docs, Pydantic v2, Pytest Docs, PostgreSQL MVCC, Docker Docs.
  - **5 Khóa học & Bộ bài tập tham khảo (`courses`):** Exercism Python Track (bài tập mã nguồn mở miễn phí), LeetCode Problem Set, TestDriven.io Microservices, FastAPI Tutorial, Python Developer Guide.
  - **12 Bài học chia làm 4 chặng (`lessons`):**
    - *Chặng 1: Python nền tảng & Cấu trúc ngôn ngữ* (`PY01`, `PY02`, `PY03`): Virtualenv, LEGB Scope, Dunder Methods, Dataclasses, Pydantic.
    - *Chặng 2: Web & Dữ liệu Backend* (`PY04`, `PY05`, `PY06`): RESTful FastAPI, SQLAlchemy ORM, Migrations, N+1 Query, Transactions, MVCC.
    - *Chặng 3: Bất đồng bộ & Hiệu năng* (`PY07`, `PY08`, `PY09`): Asyncio TaskGroup, Python GIL, Threading vs Multiprocessing, Redis Caching.
    - *Chặng 4: Kiểm thử, Vận hành & Hệ thống* (`PY10`, `PY11`, `PY12`): Pytest Fixtures & Asyncio, Docker Multi-stage, JWT Security & Code Review.
  - **Đầy đủ bài đọc & Thực hành:** Mỗi lesson gồm tối thiểu 3 bài đọc lý thuyết (`units`) và 2 bài lab thực hành máy cá nhân (`practices`) với môi trường local, không tốn phí.
  - **Cầu nối hồ sơ năng lực (`profile_bridges`):** Tự động liên kết các kỹ năng `unmet` từ bài kiểm tra đầu vào sang bài học Python tương ứng để sinh "Lịch cần làm hôm nay".
  - **Trình chuyển đổi Lộ trình (Track Switcher):** Hỗ trợ chuyển đổi mượt mà giữa **🐍 Python Backend** và **☕ Java Backend** ngay trên giao diện `/learning-path`.

---

## II. SƠ ĐỒ LUỒNG HOẠT ĐỘNG (FLOW DIAGRAMS)

### 1. User Flow: Toàn bộ chu trình từ Bài kiểm tra đầu vào đến Lộ trình học
```mermaid
flowchart TD
    A([Người học truy cập]) --> B{Chọn thao tác ban đầu}

    %% Nhánh 1: Bài kiểm tra đầu vào
    B -->|Bài test đầu vào| C["Khởi tạo Bài kiểm tra năng lực đầu vào (4 câu chuẩn)"]
    C --> D["Workspace: Trả lời 4 câu hỏi thuộc 4 lĩnh vực"]
    D --> E["Nộp bài & Chấm điểm trì hoãn bằng AI theo Rubric 3 mức"]
    E --> F["Sinh Báo cáo: Điểm số, Bằng chứng trích dẫn & Nhận xét"]
    F --> G["Cập nhật Hồ sơ năng lực (Competency Profile)"]
    G --> H{"Phát hiện kỹ năng unmet?"}
    H -->|Có điểm thiếu| I["Tự động ánh xạ điểm thiếu sang Lộ trình Python Backend"]
    H -->|Đạt xuất sắc| J["Khuyên dùng Lộ trình Nâng cao (Advanced Track)"]
    I --> K["Sinh danh sách 'Lịch cần làm hôm nay' (Bài đọc + Lab)"]
    J --> K

    %% Nhánh 2: Kho câu hỏi & AI Hints
    B -->|Tra cứu Kho câu hỏi| L["Màn hình Kho câu hỏi (/question-bank)"]
    L --> M["Lọc theo dạng / Tìm kiếm từ khóa"]
    M --> N["Xem trước chi tiết đề bài & Tiêu chí Rubric"]
    N --> O["Bấm 'Luyện câu này'"]
    O --> P["Vào Workspace làm bài 1 câu đơn"]
    P --> Q{"Gặp khó khăn khi code?"}
    Q -->|Có| R["Bấm '💡 Gợi ý tư duy từ AI'"]
    R --> S["Mở tuần tự Hint Cấp 1 -> Cấp 2 -> Cấp 3"]
    S --> T["Hoàn thiện câu trả lời dựa trên định hướng"]
    Q -->|Không| T
    T --> U["Nộp bài & Đối chiếu Rubric"]

    %% Nhánh 3: Khám phá Lộ trình
    B -->|Xem Lộ trình học| V["Màn hình Lộ trình học (/learning-path)"]
    V --> W["Chuyển đổi Track: 🐍 Python Backend / ☕ Java Backend"]
    W --> X["Xem các chặng học, bài đọc lý thuyết & link bài tập thực hành"]
    K --> V
```

---

### 2. Sequence Flow 1: Kiểm tra năng lực đầu vào & Khởi tạo Hồ sơ cá nhân
```mermaid
sequenceDiagram
    autonumber
    actor Learner as Người học
    participant UI as Giao diện Setup / Workspace
    participant Ctrl as InterviewController
    participant Svc as InterviewService
    participant Eval as EvaluationService
    participant AI as EvidenceInterpreter (AI Provider)
    participant Prof as CompetencyProfileService
    participant DB as SQLite Storage

    Learner->>UI: Bấm "Làm bài kiểm tra năng lực đầu vào (4 câu)"
    UI->>Ctrl: POST /api/sessions {role: "backend_developer", level: "intern_fresher", evaluation_timing: "after_session"}
    Ctrl->>Svc: open_session(blueprint=fixed_four)
    Svc->>DB: Truy vấn 4 câu hỏi đại diện cho 4 dạng
    DB-->>Svc: 4 QuestionRecords kèm Rubric & Criteria
    Svc->>DB: Lưu Session mới (state=in_progress)
    DB-->>Svc: Session đã lưu
    Svc-->>Ctrl: SessionSnapshot (4 câu hỏi)
    Ctrl-->>UI: Điều hướng vào Workspace (/sessions/{id})

    loop Lần lượt 4 câu hỏi
        Learner->>UI: Soạn câu trả lời tự luận
        Learner->>UI: Bấm "Gửi bài & Tiếp tục"
        UI->>Ctrl: POST /api/sessions/{id}/answers
        Ctrl->>DB: Lưu nguyên văn AnswerRevision & chống gửi trùng
    end

    Learner->>UI: Hoàn tất 4 câu -> Bấm "Chấm điểm toàn phiên"
    UI->>Eval: Yêu cầu chấm điểm sau phiên
    loop Từng câu trả lời
        Eval->>AI: Gửi đề bài, bài làm & Rubric (Expected Evidence)
        AI-->>Eval: Trích dẫn Evidence, Điểm tiêu chí (0, 1, 2)
        Eval->>DB: Lưu EvaluationResult
    end

    Eval->>Prof: update_profile_from_evaluation(owner_token)
    Prof->>DB: Lưu bảng `competency_profiles` (các điểm met và unmet)
    DB-->>Prof: Hồ sơ năng lực đã cập nhật
    Prof-->>UI: Hiển thị Báo cáo tổng quan & Đề xuất bài học Lộ trình Python
```

---

### 3. Sequence Flow 2: Kho câu hỏi, Tạo phiên luyện tập & AI Hint Generator
```mermaid
sequenceDiagram
    autonumber
    actor Learner as Người học
    participant QBank as Question Bank View (/question-bank)
    participant QCtrl as QuestionController
    participant HintSvc as HintService
    participant WS as Workspace View (/sessions/{id})
    participant Repo as Content & Session Repository

    Learner->>QBank: Truy cập Kho câu hỏi kỹ thuật
    QBank->>QCtrl: GET /api/questions?category=...&search=...
    QCtrl->>Repo: list_approved_questions()
    Repo-->>QCtrl: Danh sách câu hỏi Python Backend
    QCtrl-->>QBank: Trả về danh sách thẻ câu hỏi + số lượng tiêu chí Rubric
    QBank-->>Learner: Hiển thị Grid thẻ câu hỏi

    opt Xem chi tiết & Rubric
        Learner->>QBank: Bấm "Chi tiết & Rubric"
        QBank->>QCtrl: GET /api/questions/{id}
        QCtrl->>Repo: Lấy đề bài, code, constraints & rubric criteria
        QCtrl->>HintSvc: get_hints_for_question(id)
        HintSvc-->>QCtrl: Danh sách 3 tầng gợi ý
        QCtrl-->>QBank: Dữ liệu chi tiết câu hỏi & bảng Rubric 3 mức
        QBank-->>Learner: Mở modal hiển thị đầy đủ thông tin
    end

    Learner->>QBank: Bấm "Luyện câu này" (Practice Single Question)
    QBank->>QCtrl: POST /api/questions/{id}/practice
    QCtrl->>Repo: Tạo Session luyện tập 1 câu (session.practice.*)
    Repo-->>QCtrl: SessionId mới
    QCtrl-->>QBank: 200 OK {session_id, redirect_url}
    QBank-->>Learner: Điều hướng thẳng vào Workspace làm bài

    opt Sử dụng gợi ý khi bí ý tưởng
        Learner->>WS: Bấm "💡 Gợi ý Cấp 1 (Khái niệm)"
        WS->>QCtrl: GET /api/questions/{id}/hints?level=1
        QCtrl->>HintSvc: get_hint(id, level=1)
        HintSvc-->>QCtrl: HintDTO (Khái niệm cốt lõi)
        QCtrl-->>WS: JSON Hint
        WS-->>Learner: Hiển thị hộp gợi ý màu hổ phách trang nhã
    end
```

---

### 4. Sequence Flow 3: Lộ trình Python Backend & Sinh Lịch cần làm hôm nay
```mermaid
sequenceDiagram
    autonumber
    actor Learner as Người học
    participant RoadUI as Lộ trình View (/learning-path)
    participant RoadCtrl as LearningPathController
    participant RoadSvc as LearningPathService
    participant ProfSvc as CompetencyProfileService

    Learner->>RoadUI: Truy cập trang Lộ trình học
    RoadUI->>RoadCtrl: GET /api/learning-paths/catalog?track=python
    RoadCtrl->>RoadSvc: get_catalog("python")
    RoadSvc-->>RoadCtrl: Python LearningCatalog (12 lessons, 38 resources, 5 courses)
    RoadCtrl-->>RoadUI: JSON catalog Python Backend

    RoadUI->>RoadCtrl: POST /api/learning-paths/plan (mode="confirmed_gaps")
    RoadCtrl->>ProfSvc: refresh(owner_token_hash)
    ProfSvc-->>RoadCtrl: Danh sách kỹ năng unmet từ bài kiểm tra
    RoadCtrl->>RoadSvc: plan(request, entries, technology="python")
    RoadSvc->>RoadSvc: Tìm các bài học qua profile_bridges (PY02, PY06, PY07...)
    RoadSvc->>RoadSvc: Sắp xếp topo theo prerequisite_ids
    RoadSvc->>RoadSvc: Phân bổ giờ học theo quỹ thời gian tuần
    RoadSvc-->>RoadCtrl: Kế hoạch học tập có thứ tự ưu tiên
    RoadCtrl-->>RoadUI: Trả về kết quả phân bổ bài học

    RoadUI-->>Learner: Hiển thị 4 chặng học Python, link bài đọc lý thuyết, link lab thực hành & Widget Lịch hôm nay
```

---

## III. CHI TIẾT KỸ THUẬT & CÁCH THỨC HOẠT ĐỘNG CỦA TỪNG LAYER (MVC-S)

| Layer | Module / File | Trách nhiệm cụ thể |
| :--- | :--- | :--- |
| **Model** | `source/Model/learning_path.py` | Định nghĩa schema `python-roadmap/1.0`, các mô hình `LearningResource`, `CourseReference`, `LearningLesson`, `ReadingUnit`, `LearningPractice`, `ProfileBridge`. |
| **Model** | `data/learning/python_backend_v1.json` | Bộ dữ liệu lộ trình Python Backend hoàn chỉnh (38 tài nguyên, 5 khóa học, 12 bài học 4 chặng, các cầu nối hồ sơ). |
| **Service** | `source/service/hint_service.py` | Quản lý kho gợi ý tư duy 3 cấp độ (Khái niệm, Chiến lược, Ca biên), tích hợp provider AI để sinh gợi ý thích ứng theo câu trả lời của người học. |
| **Service** | `source/service/learning_path_service.py` | Kiểm định tính toàn vẹn của Lộ trình Python (chống chu trình, xác minh ID), hỗ trợ đa ngôn ngữ (Python/Java), thuật toán lập lịch học dựa trên điểm yếu hồ sơ. |
| **Controller** | `source/Control/question_controller.py` | Cung cấp RESTful API: lọc & tìm kiếm câu hỏi (`/api/questions`), xem chi tiết đề & rubric, lấy AI hints (`/hints`), tạo phiên luyện tập câu đơn (`/practice`). |
| **Controller** | `source/Control/learning_path_controller.py` | Cung cấp API lộ trình học: xuất catalog theo ngôn ngữ (`?track=python`), tạo kế hoạch học tập cá nhân hóa (`/plan`). |
| **View** | `source/view/templates/question_bank.html` | Màn hình Kho câu hỏi & Banner Bài kiểm tra đầu vào, thanh tìm kiếm từ khóa, chip lọc dạng bài, modal hiển thị bảng Rubric chi tiết & gợi ý AI. |
| **View** | `source/view/templates/learning_path.html` | Màn hình Lộ trình học tích hợp Trình chuyển đổi `🐍 Python Backend` / `☕ Java Backend`, bản đồ chặng học, widget Lịch hôm nay. |
| **View** | `source/view/static/js/question_bank.js` | Xử lý lọc thời gian thực, gọi API lấy chi tiết câu hỏi & rubric, kích hoạt phiên luyện tập. |
| **View** | `source/view/static/js/workspace.js` | Tích hợp bộ tải gợi ý thông minh thông qua `window.InterviewApi.getHints()`, hiển thị mượt mà trong giao diện làm bài. |

---

## IV. BẰNG CHỨNG KIỂM THỬ & CHẤT LƯỢNG MÃ NGUỒN

Toàn bộ hệ thống đã được kiểm thử tự động với Pytest (CPython 3.11):
- `test/Control/test_question_controller.py`: 7 passed (lọc câu hỏi, tìm kiếm, xem rubric, lấy hint cấp 1-3, tạo phiên luyện tập).
- `test/service/test_python_learning_catalog.py`: 3 passed (tính toàn vẹn catalog Python, thuật toán topo, kiểm tra ràng buộc tiên quyết).
- `test/view/test_question_bank_page.py`: 1 passed (smoke test trang `/question-bank` render chuẩn 200 OK).
- **Tổng toàn bộ dự án:** **286 passed, 3 skipped** (không có bất kỳ lỗi hồi quy nào).
