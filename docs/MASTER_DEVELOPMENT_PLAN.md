# KẾ HOẠCH TỔNG THỂ PHÁT TRIỂN ỨNG DỤNG LUYỆN PHỎNG VẤN KỸ THUẬT (MASTER DEVELOPMENT PLAN)

> **Nhánh cơ sở:** `ChangeInterviewUI` (Đã chuyển nhánh thành công, không đụng vào `decision replay` của MelBel).  
> **Kiến trúc:** Model-View-Controller-Service (MVC-S) tuân thủ `AGENTS.md`.  
> **Bộ phân công phụ trách:** Khoa + Phúc (Bộ câu hỏi Python, Rubric, AI Hint, Lộ trình Python, Lịch hôm nay) & Toàn đội (Header/Sidebar, Dashboard, Profile, Thông báo, Voice/Chatbot).

---

## I. HIỆN TRẠNG & TÁI CẤU TRÚC ĐIỀU HƯỚNG WEBSITE

### 1. Hiện trạng nhánh `ChangeInterviewUI`
- **Bộ kiểm thử:** Đạt 275 passed, 3 skipped (Python 3.11, Pytest).
- **Giao diện hiện có:** Đã cập nhật Stitch UI tông xanh Slate/Indigo, luồng chấm điểm trì hoãn (`after_session`), báo cáo 3 phần (Tổng quan, Chi tiết, Đề xuất cải thiện), hồ sơ năng lực sơ bộ (`CompetencyProfileService`), lộ trình Java Backend mẫu (`data/learning/java_backend_v1.json`).
- **Điểm khuyết cần bổ sung ngay:**
  - Header & Sidebar chưa đồng bộ với đầy đủ 6 phân hệ cốt lõi.
  - Chưa có trang Kho câu hỏi (Question Bank) để người dùng chủ động duyệt và chọn câu.
  - Chưa có Lộ trình Python Backend (hiện mới có Java).
  - Chưa có tính năng "Lịch cần làm hôm nay" (Today's Tasks) sinh từ điểm yếu thực tế.
  - Chưa có màn hình Dashboard tổng quan & Hồ sơ cá nhân (User Profile) trực quan hóa Radar Chart.
  - Chưa có Hệ thống thông báo (Notifications).
  - Chưa có AI Hint Generator, Voice Mode và Chatbot làm rõ ràng buộc phỏng vấn.

### 2. Tái cấu trúc Hệ thống Điều hướng (Header & Sidebar)
Cập nhật `source/view/templates/base.html` và CSS liên quan với **6 mục chính**:

| STT | Mục điều hướng | URL Route | Icon Material | Vai trò & Trách nhiệm |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Dashboard tổng quan** | `/dashboard` (hoặc `/`) | `space_dashboard` | Trung tâm theo dõi tiến độ, số phiên đã làm, điểm trung bình, radar chart kỹ năng, nhiệm vụ cần làm hôm nay. |
| **2** | **Kho câu hỏi** | `/question-bank` | `quiz` | Thư viện câu hỏi phân loại theo dạng (Programming, Cases, Algorithms, AI Review), độ khó, kỹ năng. Cho phép xem trước và chọn câu luyện tập ngay. |
| **3** | **Phiên phỏng vấn** | `/interview` (setup: `/setup`) | `forum` | Không gian thiết lập phiên phỏng vấn mới, làm bài kiểm tra đầu vào, workspace trả lời câu hỏi, chấm điểm rubric AI, xem báo cáo chi tiết. |
| **4** | **Lộ trình cá nhân hóa** | `/learning-path` | `route` | Bản đồ học tập chia chặng (hỗ trợ chuyển đổi **Java Backend** / **Python Backend**), kết nối bài đọc lý thuyết, lab thực hành và **Lịch cần làm hôm nay**. |
| **5** | **Hồ sơ cá nhân** | `/profile` | `account_circle` | Quản lý thông tin ứng viên, cấp độ mục tiêu, biểu đồ năng lực (Competency Profile), danh sách điểm mạnh (`met`) và điểm cần luyện (`unmet`). |
| **6** | **Thông báo** | `/notifications` (hoặc popover) | `notifications` | Nhắc nhở lịch học hôm nay, thông báo phiên phỏng vấn đã chấm xong, gợi ý bài tập khắc phục điểm yếu. |

---

## II. SƠ ĐỒ LUỒNG HOẠT ĐỘNG TOÀN DIỆN (SYSTEM FLOWS)

### 1. User Flow tổng thể của ứng dụng
```mermaid
flowchart TD
    Start([Người dùng truy cập]) --> HeaderNav{Chọn khu vực chức năng}

    %% Nhánh 1: Dashboard
    HeaderNav -->|1. Dashboard| DashboardView["Màn hình Dashboard Tổng quan"]
    DashboardView --> WidgetSchedule["Widget Lịch học hôm nay"]
    DashboardView --> WidgetRadar["Radar Chart Năng lực"]
    DashboardView --> WidgetRecent["Lịch sử phiên gần đây"]

    %% Nhánh 2: Kho câu hỏi
    HeaderNav -->|2. Kho câu hỏi| QuestionBankView["Màn hình Kho câu hỏi (Question Bank)"]
    QuestionBankView --> FilterQuestions["Lọc theo: Category, Level, Skill, Tech (Python/Java)"]
    FilterQuestions --> SelectQuestion["Chọn 1 câu hỏi cụ thể"]
    SelectQuestion --> StartSinglePractice["Bắt đầu Phiên luyện tập câu đơn (1-Question Session)"]

    %% Nhánh 3: Phiên phỏng vấn & Kiểm tra đầu vào
    HeaderNav -->|3. Phiên phỏng vấn| InterviewSetup["Màn hình Setup / Bài kiểm tra đầu vào"]
    InterviewSetup --> ChooseMode{"Chọn chế độ"}
    ChooseMode -->|Kiểm tra đầu vào| DiagnosticTest["Bộ 4 câu chuẩn hóa (Đo 4 khía cạnh)"]
    ChooseMode -->|Tự chọn / Thích ứng| AdaptiveSession["Tạo phiên 4 câu thích ứng theo Hồ sơ năng lực"]
    DiagnosticTest --> Workspace["Không gian Phỏng vấn (Workspace)"]
    AdaptiveSession --> Workspace
    StartSinglePractice --> Workspace

    %% Tương tác trong Workspace
    Workspace --> InteractionMode{"Hỗ trợ trong khi làm bài"}
    InteractionMode -->|Voice Mode| SpeechInput["Chuyển đổi Giọng nói sang Văn bản (STT)"]
    InteractionMode -->|Hỏi Tech Lead| ClarificationBot["Chatbot giải đáp & làm rõ ràng buộc đề bài"]
    InteractionMode -->|Bí ý tưởng| AIHints["AI Hint Generator (3 tầng gợi ý không lộ code)"]
    SpeechInput --> DraftAnswer["Ghi nhận câu trả lời vào Textarea"]
    ClarificationBot --> DraftAnswer
    AIHints --> DraftAnswer

    DraftAnswer --> SubmitAnswer["Nộp bài (Lưu Answer Revision & Chống trùng)"]
    SubmitAnswer --> MoreQuestions{"Còn câu hỏi trong phiên?"}
    MoreQuestions -->|Còn câu| Workspace
    MoreQuestions -->|Hết / Kết thúc sớm| CompleteSession["Hoàn tất phiên -> Chuyển sang chấm điểm"]

    CompleteSession --> AIScoring["Hệ thống chấm điểm AI theo Rubric chuẩn"]
    AIScoring --> SummaryReport["Báo cáo 3 phần (Tổng quan, Chi tiết, Đề xuất cải thiện)"]
    SummaryReport --> ProfileSync["Cập nhật Hồ sơ năng lực (Competency Profile)"]
    ProfileSync --> RewardEXP["Cộng điểm thưởng EXP & Duy trì Streak (Tùy chọn)"]
    ProfileSync --> GenSchedule["Cập nhật Lộ trình & Lịch cần làm hôm nay"]

    %% Nhánh 4: Lộ trình & Lịch hôm nay
    HeaderNav -->|4. Lộ trình học| LearningPathView["Lộ trình cá nhân hóa (Python / Java)"]
    GenSchedule --> LearningPathView
    LearningPathView --> TodaySchedule["Tab: Lịch cần làm hôm nay (Daily Tasks)"]
    LearningPathView --> RoadmapGraph["Tab: Bản đồ lộ trình & Khóa học thực hành"]

    %% Nhánh 5: Hồ sơ cá nhân
    HeaderNav -->|5. Hồ sơ cá nhân| ProfileView["Trang Hồ sơ cá nhân & Năng lực (Radar Chart)"]
    ProfileSync --> ProfileView

    %% Nhánh 6: Thông báo
    HeaderNav -->|6. Thông báo| NotificationView["Trung tâm Thông báo (Nhắc lịch, Điểm thi)"]
    GenSchedule -.->|Bắn thông báo| NotificationView
    AIScoring -.->|Bắn thông báo| NotificationView
```

---

### 2. Sequence Flow 1: Duyệt Kho câu hỏi & Tạo phiên luyện tập
```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant View as Question Bank View (/question-bank)
    participant Ctrl as QuestionController / InterviewController
    participant Svc as InterviewService / SeedCatalog
    participant DB as SQLite ContentRepository

    User->>View: Truy cập trang Kho câu hỏi
    View->>Ctrl: GET /api/questions?category=...&skill=...&language=vi
    Ctrl->>Svc: list_questions(filters)
    Svc->>DB: Query questions & approved rubrics
    DB-->>Svc: Danh sách QuestionRecords (có Rubric & Evidence)
    Svc-->>Ctrl: Danh sách câu hỏi hợp lệ
    Ctrl-->>View: JSON danh sách câu hỏi + Facets (Tags, Skills)
    View-->>User: Hiển thị bộ lọc, thanh tìm kiếm & thẻ câu hỏi

    User->>View: Bấm "Luyện câu này" (Practice this question)
    View->>Ctrl: POST /api/sessions (mode=practice_single, question_id=...)
    Ctrl->>Svc: create_single_question_session(owner_token, question_id)
    Svc->>DB: Tạo SessionId & liên kết Question
    DB-->>Svc: Session đã lưu
    Svc-->>Ctrl: SessionDTO (session_id)
    Ctrl-->>View: 303 Redirect hoặc JSON session_id
    View-->>User: Điều hướng vào Workspace (/sessions/{id})
```

---

### 3. Sequence Flow 2: Làm bài thi, Tương tác Voice, Chatbot làm rõ ràng buộc & AI Hint
```mermaid
sequenceDiagram
    autonumber
    actor User as Ứng viên
    participant WS as Workspace View (/sessions/{id})
    participant ClarifyCtrl as ClarificationController
    participant HintCtrl as HintController
    participant AI as Gemini / EvidenceInterpreter
    participant AnsCtrl as AnswerController
    participant Repo as SessionRepository (SQLite)

    %% Luồng Chatbot làm rõ yêu cầu
    opt Làm rõ yêu cầu ràng buộc (Clarifying Questions)
        User->>WS: Gửi câu hỏi: "API này có cần hỗ trợ idempotency không?"
        WS->>ClarifyCtrl: POST /api/sessions/{id}/clarify {question_id, query}
        ClarifyCtrl->>AI: Prompt: Đóng vai Tech Lead phỏng vấn, giải đáp ràng buộc đề bài
        AI-->>ClarifyCtrl: "Có, hệ thống yêu cầu idempotency key trong header."
        ClarifyCtrl-->>WS: Phản hồi từ Tech Lead
        WS-->>User: Hiển thị câu trả lời trong hộp chat phỏng vấn
    end

    %% Luồng AI Hint Generator
    opt Yêu cầu gợi ý (AI Hint Generator)
        User->>WS: Bấm "Xin gợi ý (Hint Level 1)"
        WS->>HintCtrl: POST /api/questions/{id}/hints {level: 1}
        HintCtrl->>AI: Sinh gợi ý cấp độ 1 (Khái niệm & Ràng buộc cốt lõi, không giải hộ)
        AI-->>HintCtrl: "Hãy chú ý đến thời điểm khởi tạo giá trị default argument trong Python."
        HintCtrl-->>WS: Trả về Hint Level 1
        WS-->>User: Hiển thị gợi ý trong Accordion
    end

    %% Luồng Voice input
    opt Nhập liệu bằng giọng nói (Voice Mode)
        User->>WS: Bật mic & nói câu trả lời
        WS->>WS: Web Speech API (STT) chuyển giọng nói thành văn bản
        WS-->>User: Cập nhật text vào ô trả lời
    end

    %% Nộp bài
    User->>WS: Bấm "Gửi bài & Tiếp tục"
    WS->>AnsCtrl: POST /api/sessions/{id}/answers {question_id, answer_text, submission_id}
    AnsCtrl->>Repo: Lưu nguyên văn AnswerRevision & chống gửi trùng
    Repo-->>AnsCtrl: Xác nhận đã lưu
    AnsCtrl-->>WS: 200 OK (answer_id)
    WS-->>User: Chuyển câu tiếp theo hoặc chuyển màn hình Chấm điểm
```

---

### 4. Sequence Flow 3: Chấm điểm Rubric, Cập nhật Hồ sơ năng lực & Sinh Lịch hôm nay
```mermaid
sequenceDiagram
    autonumber
    actor User as Người học
    participant Summary as Summary View (/sessions/{id}/summary)
    participant EvalSvc as EvaluationService
    participant AI as EvidenceInterpreter (AI Provider)
    participant ProfSvc as CompetencyProfileService
    participant RoadSvc as LearningPathService
    participant DB as SQLite Repositories

    User->>Summary: Truy cập trang Tổng kết phiên
    Summary->>EvalSvc: evaluate_session_answers(session_id)
    loop Từng câu trả lời trong phiên
        EvalSvc->>AI: Đối chiếu bài làm với Rubric Criteria & Expected Evidence
        AI-->>EvalSvc: Trích dẫn Evidence, Điểm tiêu chí (0, 1, 2), Nhận xét
        EvalSvc->>DB: Lưu EvaluationResult vào SQLite
    end

    EvalSvc->>ProfSvc: update_profile_from_evaluation(owner_token, evaluation_results)
    ProfSvc->>DB: Cập nhật bảng `competency_profiles` (ghi nhận `met`, `unmet`, scores)
    DB-->>ProfSvc: Hồ sơ năng lực mới nhất

    EvalSvc->>RoadSvc: generate_today_schedule(owner_token)
    RoadSvc->>ProfSvc: Lấy danh sách kỹ năng `unmet` gần nhất
    ProfSvc-->>RoadSvc: Danh sách skill_id cần cải thiện
    RoadSvc->>DB: Lọc bài học & bài tập tương ứng trong Roadmap (Python/Java)
    RoadSvc->>DB: Lưu lịch học hôm nay (Today's Tasks)
    DB-->>RoadSvc: Lịch học đã tạo

    EvalSvc-->>Summary: Trả về Báo cáo 3 phần (Overview, Breakdown, Recommendations) + Today Tasks
    Summary-->>User: Hiển thị kết quả điểm số, biểu đồ, nhận xét và danh sách nhiệm vụ hôm nay!
```

---

## III. KẾ HOẠCH PHÂN CHIA TASK & NHÁNH LÀM VIỆC ĐỘC LẬP

Mỗi task sẽ được thực hiện trên một nhánh Git riêng biệt, có kiểm thử đơn vị, kiểm thử tích hợp và nghiệm thu độc lập trước khi tạo PR.

```
                    ChangeInterviewUI (Nhánh cơ sở)
                            │
    ┌───────────────────────┼────────────────────────┬──────────────────────┐
    ▼                       ▼                        ▼                      ▼
[Task 1]                [Task 2]                 [Task 3]               [Task 4]
feat/header-sidebar     feat/question-bank-      feat/python-question-   feat/python-roadmap-
-navigation             diagnostic               bank-hints (Khoa+Phúc) schedule (Khoa+Phúc)
    │                       │                        │                      │
    ├───────────────────────┴────────────────────────┴──────────────────────┤
    ▼                                                                       ▼
[Task 5]                                                                [Task 6]
feat/dashboard-user-profile                                             feat/notifications-system
    │                                                                       │
    ├───────────────────────────────────────────────────────────────────────┤
    ▼                                                                       ▼
[Task 7 - Hướng phát triển]                                            [Task 8 - Tùy chọn]
feat/interview-voice-chatbot                                            feat/gamification-exp-rewards
```

---

### TASK 1: Tái cấu trúc Header & Sidebar Toàn diện
- **Tên nhánh đề xuất:** `feat/header-sidebar-navigation`
- **Phụ trách:** Toàn đội (UI/UX)
- **Mục tiêu:**
  - Đồng bộ hóa thanh Header và Sidebar trên toàn bộ các trang trong hệ thống.
  - Cập nhật đúng 6 mục: (1) Dashboard, (2) Kho câu hỏi, (3) Phiên phỏng vấn, (4) Lộ trình cá nhân hóa, (5) Hồ sơ cá nhân, (6) Thông báo.
  - Hỗ trợ trạng thái `active` chính xác theo từng URL route (`/dashboard`, `/question-bank`, `/interview`, `/learning-path`, `/profile`, `/notifications`).
  - Đảm bảo tương thích Responsive (Mobile Drawer Navigation & Desktop Collapsible Sidebar).
- **Files tác động:**
  - `source/view/templates/base.html`
  - `source/view/static/css/components.css`, `source/view/static/css/tokens.css`
  - `source/view/pages.py` (cập nhật biến `nav_active` cho các route).
- **Tiêu chuẩn nghiệm thu:**
  - Chuyển đổi giữa 6 trang mượt mà, menu highlight đúng trang hiện tại.
  - Thu gọn / mở rộng sidebar không bị lỗi layout.
  - Không làm gãy giao diện Workspace phỏng vấn hiện tại.

---

### TASK 2: Kho câu hỏi (Question Bank) & Bài kiểm tra năng lực đầu vào
- **Tên nhánh đề xuất:** `feat/question-bank-diagnostic`
- **Phụ trách:** Khoa + Phúc (Backend & Data) + UI Team
- **Mục tiêu:**
  - Xây dựng phân hệ **Kho câu hỏi** cho phép người dùng tự do tra cứu, lọc và chọn câu hỏi theo mong muốn.
  - Xây dựng chế độ **Bài kiểm tra năng lực đầu vào (Diagnostic Test)** gồm 4 câu hỏi chuẩn hóa bao quát 4 nhóm kiến thức:
    1. *Programming Knowledge* (Ngữ nghĩa ngôn ngữ, quản lý bộ nhớ, biến đổi đối tượng)
    2. *Technical Cases* (Xử lý lỗi hệ thống, concurrency, kết nối cơ sở dữ liệu)
    3. *Algorithms* (Giải thích thuật toán, phân tích độ phức tạp Big-O, tối ưu)
    4. *AI Code Review* (Đánh giá mã nguồn do AI sinh, phát hiện bug bảo mật & logic)
  - Đảm bảo tuân thủ cấu trúc Rubric nghiêm ngặt (0, 1, 2 điểm, `expected_evidence`, `equivalent_answers`).
  - Hỗ trợ nút "Luyện tập ngay câu này" -> Sinh phiên luyện tập 1 câu (`practice_single`).
- **Files tác động:**
  - `source/Model/question.py`, `source/Model/repositories/sqlite_repository.py`
  - `source/Control/question_controller.py`, `source/service/question_service.py`
  - `source/view/templates/question_bank.html`, `source/view/static/js/question_bank.js`
  - `source/view/templates/setup.html` (Thêm toggle: "Bài kiểm tra đầu vào chuẩn hóa" vs "Phiên phỏng vấn tùy chỉnh").
- **Tiêu chuẩn nghiệm thu:**
  - API `GET /api/questions` trả về danh sách có filter theo category, skill, difficulty.
  - Nút "Luyện tập câu này" tạo session thành công và đưa vào Workspace.
  - Chạy `pytest` kiểm tra logic lọc câu hỏi và kiểm tra đầu vào đạt 100%.

---

### TASK 3: Bộ câu hỏi Python Backend Chuẩn Rubric & AI Hint Generator
- **Tên nhánh đề xuất:** `feat/python-question-bank-hints`
- **Phụ trách:** **Khoa + Phúc**
- **Mục tiêu chi tiết:**
  1. **Bộ câu hỏi Python Backend:**
     - Soạn thảo và chuẩn hóa bộ câu hỏi chuyên sâu cho vị trí **Python Backend Developer** (Intern/Fresher/Junior).
     - Đặt tại `data/seed/questions/python_backend.json` (hoặc mở rộng các file seed hiện có).
     - Chủ đề: GIL & Multithreading/Asyncio, Context Managers, Generators, Memory Leak & Garbage Collection, FastAPI/Django ORM N+1 problem, Data validation với Pydantic, Database connection pooling.
     - **BẮT BUỘC ĐÚNG CẤU TRÚC RUBRIC:**
       ```json
       {
         "id": "prog.py.asyncio_concurrency.v1",
         "category": "programming_knowledge",
         "role": "backend_developer",
         "level": "intern_fresher",
         "prompt": "...",
         "rubric": {
           "criteria": [
             {
               "id": "py.async.semantics",
               "label": "Hiểu bản chất Event Loop và non-blocking I/O",
               "expected_evidence": ["Giải thích single-thread event loop...", "Không dùng time.sleep trong async func..."],
               "levels": [
                 {"score": 0, "description": "Không nêu được khái niệm..."},
                 {"score": 1, "description": "Nêu được nhưng nhầm lẫn giữa CPU-bound và I/O-bound..."},
                 {"score": 2, "description": "Giải thích chính xác cơ chế coroutine..."}
               ],
               "equivalent_answers": "Chấp nhận các cách diễn đạt tương đương về cooperative multitasking..."
             }
           ]
         }
       }
       ```
  2. **AI Hint Generator (Gợi ý thông minh cho từng câu hỏi):**
     - Xây dựng Service gọi AI (hoặc cache định sẵn) để tạo **Hint 3 cấp độ** cho mọi câu hỏi trong ngân hàng:
       - *Level 1 (Concept Hint):* Gợi ý từ khóa và khái niệm cốt lõi cần nhớ lại (ví dụ: "Hãy nhớ lại cơ chế Mutable Default Argument").
       - *Level 2 (Approach Hint):* Gợi ý hướng tiếp cận giải quyết vấn đề hoặc cấu trúc giải thuật (ví dụ: "Nên dùng `None` làm sentinel value và gán danh sách mới trong thân hàm").
       - *Level 3 (Syntax & Edge Case Hint):* Cảnh báo các ca biên (edge cases) hoặc gợi ý cú pháp chuẩn (ví dụ: "Cần kiểm tra `events is None` thay vì `not events` để không ghi đè list rỗng `[]` được truyền vào").
     - **Tích hợp UI trong Workspace:** Nút "Cần gợi ý?" có hiệu ứng mở accordion tuần tự, không hiện hết một lúc để kích thích tư duy người học.
- **Files tác động:**
  - `data/seed/questions/python_backend.json`
  - `source/service/hint_service.py`, `source/Control/hint_controller.py`
  - `source/view/templates/workspace.html`, `source/view/static/js/workspace.js`
  - `test/service/test_python_rubrics_and_hints.py`
- **Tiêu chuẩn nghiệm thu:**
  - Bộ câu hỏi vượt qua validation seed loader `load_seed_catalog_into_repository` không có issue nào.
  - Nút Hint hoạt động mượt mà, gọi API `/api/questions/{id}/hints` trả về đúng tầng gợi ý mà không tiết lộ đáp án trực tiếp.

---

### TASK 4: Lộ trình Python Backend & Lịch cần làm hôm nay
- **Tên nhánh đề xuất:** `feat/python-roadmap-schedule`
- **Phụ trách:** **Khoa + Phúc**
- **Mục tiêu chi tiết:**
  1. **Lộ trình Python Backend (`data/learning/python_backend_v1.json`):**
     - Xây dựng theo cấu trúc chuẩn tương tự `java_backend_v1.json` (hơn 3000 dòng dữ liệu chất lượng cao).
     - Phân chia làm 4 chặng:
       - *Chặng 1:* Python Nền tảng (PEP 8, Typing, OOP, Functional, Data structures, GIL).
       - *Chặng 2:* Web Framework & Dữ liệu (FastAPI, ASGI, SQLAlchemy, Alembic, PostgreSQL, Redis).
       - *Chặng 3:* Microservices & Performance (Docker, Celery, RabbitMQ, Pytest, Asyncio tuning).
       - *Chặng 4:* Triển khai & Hệ thống phân tán (CI/CD, Monitoring, Gunicorn/Uvicorn, Cache invalidation).
     - Tích hợp link bài học lý thuyết chính thống (Python Docs, Real Python, FastAPI official tutorial) + Link bài tập thực hành/Lab trên LeetCode, HackerRank, Exercism, TestDriven.io.
  2. **Chức năng "Lịch cần làm hôm nay" (Today's Tasks / Daily Schedule):**
     - Đọc dữ liệu từ `CompetencyProfile` của người dùng (các kỹ năng có trạng thái `unmet`).
     - Tự động map điểm thiếu sang các bài học và bài tập thực hành tương ứng trong lộ trình Python/Java.
     - Sinh ra danh sách việc cần làm trong ngày gồm:
       - 1 bài đọc lý thuyết củng cố (15-20 phút).
       - 1 bài lab thực hành code trên platform ngoài (30-45 phút).
       - 1 câu hỏi phỏng vấn luyện lại (Review Session) trên hệ thống.
     - Có checkbox hoàn thành tiến độ lưu vào session/database.
- **Files tác động:**
  - `data/learning/python_backend_v1.json`
  - `source/Model/learning_path.py` (hỗ trợ track Python + Daily Schedule)
  - `source/service/learning_path_service.py` (thuật toán trích xuất task hôm nay từ `unmet` profile)
  - `source/Control/learning_path_controller.py`
  - `source/view/templates/learning_path.html`, `source/view/static/js/learning_path.js`
  - `source/view/static/css/learning_path.css`
- **Tiêu chuẩn nghiệm thu:**
  - Chuyển đổi qua lại giữa Lộ trình Java và Lộ trình Python trơn tru.
  - Link bài đọc và bài tập đều hợp lệ, có chú thích nguồn rõ ràng.
  - Nếu user vừa có một câu phỏng vấn điểm kém về `asyncio`, Lịch hôm nay lập tức đề xuất bài học về `asyncio` và bài tập thực hành liên quan.

---

### TASK 5: Dashboard Tổng quan & Trang Hồ sơ cá nhân (User Profile)
- **Tên nhánh đề xuất:** `feat/dashboard-user-profile`
- **Phụ trách:** UI/UX & Integration Team
- **Mục tiêu:**
  1. **Dashboard tổng quan (`/dashboard` hoặc `/`):**
     - Thống kê tóm tắt: Tổng số phiên phỏng vấn, Điểm đánh giá trung bình, Tỷ lệ đạt tiêu chí (Met Rate %).
     - **Radar Chart (Biểu đồ mạng nhện) Năng lực:** Trực quan hóa 4 nhóm năng lực: Kiến thức cốt lõi, Phân tích vấn đề, Thiết kế giải pháp, Kiểm thử & Đánh giá mã.
     - Khung "Lịch cần làm hôm nay" trực tiếp trên Dashboard để người dùng vào là thấy ngay nhiệm vụ.
     - Danh sách các phiên phỏng vấn gần nhất kèm nút xem lại chi tiết báo cáo.
  2. **Hồ sơ cá nhân người dùng (`/profile`):**
     - Hiển thị danh tính phiên (Ẩn danh / Cookie ID hash).
     - Cấp độ mục tiêu (Intern / Fresher Backend Python/Java).
     - Chi tiết bảng năng lực: Phân tách rõ ràng nhóm **Kỹ năng đã đạt vững vàng (`met`)** và **Kỹ năng cần tập trung luyện tập (`unmet`)**.
     - Lịch sử tiến bộ qua các lần phỏng vấn (Trend: Đang cải thiện, Ổn định, Cần chú ý).
- **Files tác động:**
  - `source/view/templates/dashboard.html`, `source/view/templates/profile.html`
  - `source/view/static/js/dashboard.js`, `source/view/static/js/profile.js`
  - `source/view/static/css/dashboard.css`, `source/view/static/css/profile.css`
  - `source/Control/profile_controller.py`, `source/view/pages.py`
- **Tiêu chuẩn nghiệm thu:**
  - Biểu đồ năng lực tự động vẽ chính xác từ API `/api/profile`.
  - Hiển thị đầy đủ bằng chứng đã trích dẫn và các khuyến nghị cải thiện.

---

### TASK 6: Hệ thống Thông báo (Notification System)
- **Tên nhánh đề xuất:** `feat/notifications-system`
- **Phụ trách:** Backend & Frontend
- **Mục tiêu:**
  - Xây dựng cơ chế thông báo trong ứng dụng (In-app Notifications):
    - *Thông báo 1 (Kết quả chấm):* "Phiên phỏng vấn #X đã có kết quả đánh giá chi tiết từ AI. Bấm để xem báo cáo!"
    - *Thông báo 2 (Nhắc lịch học):* "Hôm nay bạn còn 2 nhiệm vụ trong Lộ trình Python Backend chưa hoàn thành."
    - *Thông báo 3 (Gợi ý bài tập):* "Hệ thống phát hiện kỹ năng X cần cải thiện, đã chuẩn bị bài tập phù hợp cho bạn."
  - Giao diện: Icon chuông trên Header kèm badge đếm số lượng thông báo mới, menu xổ xuống (Dropdown Popover) và trang quản lý `/notifications`.
  - Trạng thái thông báo: `unread`, `read`, lưu trữ theo `owner_token`.
- **Files tác động:**
  - `source/Model/notification.py`, `source/Model/repositories/sqlite_repository.py`
  - `source/service/notification_service.py`, `source/Control/notification_controller.py`
  - `source/view/templates/base.html` (thêm Bell icon & dropdown)
  - `source/view/templates/notifications.html`
- **Tiêu chuẩn nghiệm thu:**
  - Sau khi kết thúc phiên phỏng vấn và chấm điểm xong, chuông thông báo nhảy số `+1`.
  - Bấm vào thông báo điều hướng chính xác về báo cáo phiên hoặc lịch học hôm nay.

---

### TASK 7 (Hướng phát triển): Chế độ Voice & Chatbot làm rõ yêu cầu phỏng vấn
- **Tên nhánh đề xuất:** `feat/interview-voice-chatbot`
- **Phụ trách:** AI & Frontend Specialist
- **Mục tiêu:**
  1. **Chế độ Voice Mode (Speech-to-Text & Text-to-Speech):**
     - Tận dụng Web Speech API chuẩn trình duyệt (không phụ thuộc external paid API).
     - Cho phép ứng viên bấm nút Mic để trả lời phỏng vấn bằng giọng nói -> Tự động chuyển thành văn bản trong khung bài làm.
     - Nút "Đọc đề bằng giọng nói" (Text-to-Speech) mô phỏng giọng điệu của người phỏng vấn thật.
  2. **Chatbot làm rõ yêu cầu ràng buộc (Clarification Chatbot):**
     - Trong các buổi phỏng vấn kỹ thuật thực tế, ứng viên giỏi luôn đặt câu hỏi làm rõ đề bài (Ví dụ: "Dữ liệu đầu vào có thể âm không?", "Có cần xử lý race condition không?").
     - Tích hợp khung chat nhỏ "Hỏi người phỏng vấn":
       - AI đóng vai Lead Interviewer.
       - Cung cấp câu trả lời ngắn gọn về các ràng buộc bổ sung (constraints) dựa trên context của câu hỏi hiện tại.
       - Chatbot KHÔNG giải đề, chỉ làm rõ phạm vi đề bài.
- **Files tác động:**
  - `source/view/templates/workspace.html` (Thêm voice controls & chat drawer)
  - `source/view/static/js/voice_interviewer.js`, `source/view/static/js/clarification_chat.js`
  - `source/service/clarification_service.py`, `source/Control/clarification_controller.py`
- **Tiêu chuẩn nghiệm thu:**
  - Nhận diện giọng nói tiếng Việt mượt mà trên Chrome/Edge.
  - Chatbot trả lời lịch sự, đúng vai phỏng vấn viên kỹ thuật, không làm lộ đáp án câu hỏi.

---

### TASK 8 (Hướng phát triển - Tùy chọn): Hệ thống Thưởng EXP & Streak
- **Tên nhánh đề xuất:** `feat/gamification-exp-rewards`
- **Phụ trách:** Gamification Specialist
- **Lưu ý đặc biệt:** Người dùng ghi chú *(rethink có thể bỏ)*. Do đó, thiết kế hệ thống này dưới dạng **Module tách rời (Decoupled Module) có Feature Flag**:
  - Cấu hình trong `source/config.py`: `ENABLE_GAMIFICATION: bool = False` (mặc định tắt hoặc bật tùy ý mà không làm vỡ bất kỳ luồng chính nào).
  - Cơ chế tính điểm:
    - Hoàn tất 1 phiên phỏng vấn: `+50 EXP`.
    - Đạt điểm tối đa (Level 2) ở mỗi tiêu chí rubric: `+20 EXP`.
    - Hoàn thành bài tập trong Lịch hôm nay: `+30 EXP`.
    - Chuỗi ngày liên tục (Daily Streak): Duy trì khi đăng nhập và làm bài mỗi ngày.
  - Hiển thị thanh tiến độ cấp độ (Level 1: Novice, Level 2: Apprentice, Level 3: Practitioner, Level 4: Senior Aspirant).
- **Tiêu chuẩn nghiệm thu:**
  - Bật flag `ENABLE_GAMIFICATION=True` thì hiển thị EXP và thanh cấp độ.
  - Đặt `ENABLE_GAMIFICATION=False` thì ẩn toàn bộ UI liên quan, hệ thống hoạt động như một nền tảng phỏng vấn học thuật thuần túy.

---

## IV. LỘ TRÌNH THỰC HIỆN & TIÊU CHÍ HOÀN THÀNH (TIMELINE & ACCEPTANCE)

| Giai đoạn | Nhánh Git | Nhiệm vụ chính | Trách nhiệm | Kết quả đầu ra |
| :--- | :--- | :--- | :--- | :--- |
| **Giai đoạn 1** | `feat/header-sidebar-navigation` | Tái cấu trúc Header & Sidebar chuẩn 6 mục | Toàn đội | Điều hướng thống nhất trên toàn app, UI responsive |
| **Giai đoạn 2** | `feat/question-bank-diagnostic` | Kho câu hỏi & Bài kiểm tra đầu vào 4 câu | Khoa + Phúc + UI | Duyệt câu hỏi, chọn câu luyện, test năng lực ban đầu |
| **Giai đoạn 3** | `feat/python-question-bank-hints` | Ngân hàng Python Backend chuẩn Rubric + AI Hints | **Khoa + Phúc** | Bộ câu hỏi Python chất lượng cao, AI hint 3 tầng |
| **Giai đoạn 4** | `feat/python-roadmap-schedule` | Lộ trình Python Backend + Lịch cần làm hôm nay | **Khoa + Phúc** | File `python_backend_v1.json`, lịch học cá nhân hóa |
| **Giai đoạn 5** | `feat/dashboard-user-profile` | Màn hình Dashboard tổng quan & Hồ sơ cá nhân | UI Team | Radar chart năng lực, bảng điểm mạnh/yếu |
| **Giai đoạn 6** | `feat/notifications-system` | Hệ thống Thông báo in-app | Backend + UI | Icon chuông, nhắc lịch học, báo kết quả chấm |
| **Giai đoạn 7** | `feat/interview-voice-chatbot` | Chế độ Voice Mode & Chatbot làm rõ ràng buộc | Advanced Dev | Phỏng vấn giọng nói, chat làm rõ yêu cầu với Tech Lead |
| **Giai đoạn 8** | `feat/gamification-exp-rewards` | Hệ thống EXP & Thưởng sau phỏng vấn (Flagged) | Optional | Module thưởng EXP linh hoạt, có thể bật/tắt |

---

## V. ĐẢM BẢO CHẤT LƯỢNG & TÀI LIỆU HÓA (QA & HANDOFF)

1. **Tuân thủ quy tắc kiến trúc MVC-S:**
   - Model không phụ thuộc View/Controller/Service.
   - Tính toán điểm rubric, trích xuất bằng chứng, sinh lộ trình và lập lịch hôm nay nằm hoàn toàn trong tầng `Service`.
   - Controller chỉ điều phối request và chuẩn hóa response DTO.
   - View không truy vấn cơ sở dữ liệu hay gọi API LLM trực tiếp.
2. **Cam kết kiểm thử:**
   - Mọi nhánh mới phải bổ sung kiểm thử tương ứng trong `test/`.
   - Đảm bảo toàn bộ 275+ tests hiện tại tiếp tục vượt qua trước khi tạo pull request.
3. **Tài liệu & Sơ đồ:**
   - Cập nhật tài liệu kỹ thuật tương ứng trong `docs/` sau khi hoàn thành từng nhánh.
   - Sẵn sàng xuất khẩu sơ đồ Mermaid sang slide báo cáo hoặc handoff review.
