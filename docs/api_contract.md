# Hợp đồng API nội bộ và dữ liệu mẫu (P04)

> **Điều chỉnh MVP — 27/11/2026:** Các mô tả P04 lịch sử bên dưới về chấm
> đồng bộ, `sessionStorage`, chuyển câu sau khi chấm và kết thúc sớm được thay
> bằng quy tắc sau. DTO trong `source/Control/schemas.py` là hợp đồng hiện hành.
>
> - `PUT /api/sessions/{session_id}/draft` lưu nội dung nháp của câu hiện tại
>   vào SQLite; gửi bài khóa câu trả lời và chuyển câu theo thứ tự. Gửi lại cùng
>   submission ID và nội dung phải an toàn, không tạo bài mới.
> - Lưu bài xếp đánh giá nền. `pending`, `processing`, `failed` và `completed`
>   là các trạng thái riêng; provider lỗi không tự retry, bài gốc vẫn được giữ.
>   Công việc bị gián đoạn quá hạn có thể được tự xếp lại khi mở phiên.
> - Tổng kết, kết quả chi tiết và khuyến nghị chỉ được đọc sau khi số câu có
>   bài lưu bằng tổng số câu trong phiên. Trang chưa đủ chuyển về câu hiện tại;
>   API trả lỗi trạng thái. Phiên chính mở ở 4/4, lượt bổ trợ mở ở 1/1.
> - Tổng kết trả câu hỏi, bài gốc, trạng thái đánh giá, điểm/căn cứ có sẵn và
>   thông tin retry; giao diện tự tải lại khi còn tác vụ đang chờ.

| Thuộc tính | Nội dung |
| --- | --- |
| Mã công việc | P04 — Thống nhất API và dữ liệu mẫu |
| Người thực hiện | hwngMP (`member-1`) |
| Phụ thuộc | [P01 (`scope.md`)](scope.md), [P02 (`user_flow.md`)](user_flow.md), [P03 (`data_contract.md`)](data_contract.md), [C01 (`content_guide.md`)](content_guide.md) |
| Đầu ra | `docs/api_contract.md`, [`source/Control/schemas.py`](../source/Control/schemas.py), `test/fixtures/api/*.json` |
| Trạng thái | Bản hợp đồng dùng chung cho phát triển song song Frontend (`U01–U08`) và Backend (`I01–I06`) |

---

## 1. Quy ước chung và phân định phạm vi

### 1.1. Yêu cầu đăng nhập

Trang chủ `/` và trang kho câu hỏi `/question-bank` mở công khai. API công khai chỉ
gồm `GET /api/questions` và `GET /api/questions/{question_id}/preview`; preview
không trả Rubric hay gợi ý. Chi tiết đánh giá, thao tác luyện tập, API gợi ý và các
API còn lại yêu cầu cookie tài khoản hợp lệ. Trang đăng nhập, đăng ký, trạng thái
`/auth/me`, `/health` và `/static/*` cũng là công khai. Trang riêng tư chưa xác thực
trả `303` tới `/auth/login` và giữ đường dẫn đích qua `next`; API riêng tư trả `401`
với `{ "detail", "login_url" }` để client chuyển người học tới đăng nhập. Phản hồi
chứa dữ liệu của tài khoản đặt `Cache-Control: private, no-store`.

1. **Định dạng dữ liệu:** Tất cả request/response JSON dùng chuẩn `snake_case` đồng nhất với hợp đồng miền P03 ([`source/Model/question.py`](../source/Model/question.py), [`source/Model/evaluation.py`](../source/Model/evaluation.py)) và được kiểm tra kiểu nghiêm ngặt (`extra="forbid"`, `frozen=True`) qua [`source/Control/schemas.py`](../source/Control/schemas.py).
2. **Bảo mật thông tin đề bài:** Trước và trong khi người học trả lời, `QuestionPromptDTO` chỉ gửi nội dung đề (`prompt`, `code`, `constraints`), kỹ năng và nguồn ghi công. Tuyệt đối không trả `expected_evidence`, mô tả các mức điểm của rubric hay đáp án tham khảo xuống client ở bước làm bài.
3. **Ngữ nghĩa điểm số và trạng thái:**
   - `score: 0` / `total_score: 0` là điểm 0 thực sự khi câu trả lời vi phạm tiêu chí quan sát được (`status: "unmet"`).
   - `score: null` với `status: "insufficient_evidence"` biểu thị chưa đủ căn cứ để kết luận (kèm `unresolved_reason` bắt buộc). Khi bất kỳ tiêu chí nào trong rubric có `status: "insufficient_evidence"`, `total_score` của câu đó giữ giá trị `null`.
   - Lỗi của AI provider (timeout, hết quota, từ chối, JSON sai) trả về lỗi có cấu trúc (`ApiErrorResponse`), không tạo điểm `0` và không kết luận người học thiếu năng lực.
4. **Liên hệ với lát cắt demo P02:**
   - Sơ đồ P02 ([`docs/user_flow.md`](user_flow.md)) mô tả lát cắt demo 5 màn hình (`S01` → `S05`), trong đó màn hình bài tập (`S06`) được đánh dấu hoãn hiển thị CTA trên bản demo thu gọn.
   - Hợp đồng P04 này vẫn định nghĩa đầy đủ cả 6 nhóm endpoint (bao gồm endpoint đề xuất bài tập cho `I06`/`U06`) để không chặn bất kỳ nhánh phát triển nào trong bảng việc.

---

## 2. Quyền truy cập phiên, lưu nháp và chống gửi trùng

### 2.1. Định danh owner phiên
- Khi tài khoản đã đăng nhập tạo phiên (`POST /api/sessions`), server dùng cookie `interview_owner_id` (`HttpOnly`, `SameSite=Lax`, `Path=/`) đã ký HMAC cho tài khoản.
- Mỗi bản ghi `Session` lưu mã băm/định danh của `interview_owner_id`.
- Mọi thao tác đọc/ghi trên `/api/sessions/{session_id}` hoặc `/api/answers/{answer_id}/*` đều kiểm tra quyền sở hữu:
  - Không khớp `interview_owner_id`: trả `403 Forbidden` với `error_code: "SESSION_FORBIDDEN"`.
  - Phiên hết hạn khả dụng: trả `410 Gone` với `error_code: "SESSION_EXPIRED"`.
  - Không tồn tại ID: trả `404 Not Found` với `error_code: "SESSION_NOT_FOUND"`.

Các trang tài khoản (`/auth/register`, `/auth/login`, `/auth/account`, `/auth/logout`)
dùng biểu mẫu HTML cùng origin. Mật khẩu tối thiểu 8 ký tự được băm Argon2id; dữ
liệu gốc của mật khẩu không lưu trong SQLite. Chi tiết cấu hình, giới hạn hiện tại
và lưu ý khi triển khai ở [ACCOUNT_AUTHENTICATION.md](ACCOUNT_AUTHENTICATION.md).

### 2.2. Lưu bài bất biến và `client_submission_id` (Idempotency)
- Luồng gửi bài luôn tách thành 2 bước rõ ràng theo P02 (`W01`, `W03`, `W04`, `W05`):
  1. **Bước 1 — Lưu nguyên văn bài trả lời (`POST /api/sessions/{session_id}/answers`):**
     - Client sinh `client_submission_id` (UUID/chuỗi duy nhất cho mỗi lần bấm gửi) và giữ nguyên mã này nếu mất mạng cần gửi lại.
     - Nếu `(session_id, client_submission_id)` đã tồn tại với **cùng** `question_id`, `question_version` và `text`: server trả lại đúng `SavedAnswerDTO` đã lưu kèm `idempotent_replay: true` (`200 OK`).
     - Nếu cùng `client_submission_id` nhưng **khác** nội dung hoặc câu hỏi: server trả `409 Conflict` với `error_code: "SUBMISSION_CONFLICT"`.
     - Giới hạn chiều dài câu trả lời: từ `1` đến `20.000` ký tự (sau khi cắt khoảng trắng hai đầu không được rỗng).
  2. **Bước 2 — Yêu cầu đánh giá (`POST /api/answers/{answer_id}/evaluate`):**
     - Chỉ gọi sau khi bước 1 trả về `answer_id`.
     - Nếu `answer_id` (cùng `revision`) đã có `EvaluationResult` ở trạng thái `completed`: trả lại ngay kết quả đã lưu (`200 OK`), không gọi lại provider và không tạo bản ghi trùng.
     - Nếu đang có một yêu cầu đánh giá khác chạy cho cùng `(answer_id, revision)`: trả `409 Conflict` (`error_code: "EVALUATION_IN_PROGRESS"`, `retryable: true`) để UI đọc trạng thái qua `GET /api/answers/{answer_id}/evaluation`.
     - Nếu lần đánh giá trước thất bại (`failed` do timeout/mạng/quota): cho phép bấm **Thử đánh giá lại** với cùng `answer_id` và `answer_revision`, giữ nguyên bài trả lời gốc.

#### Trạng thái và retry của I04
- `POST /api/answers/{answer_id}/evaluate` nhận `answer_revision` (mặc định `1`); `GET /api/answers/{answer_id}/evaluation?answer_revision=...` đọc lần đánh giá mới nhất của bản trả lời đó. Cả hai yêu cầu cookie chủ sở hữu của phiên chứa bài. Endpoint E09 có `session_id` vẫn hoạt động và trả `EvaluationResponseDTO` gồm `result` và `feedback_items`.
- Trước khi gọi provider, server lưu một bản `processing` trong SQLite. Giao dịch claim bảo đảm một worker duy nhất xử lý cùng `(answer_id, revision)`; request khác nhận `409 EVALUATION_IN_PROGRESS`. GET trả `status: processing`, `processing_started_at`, không có điểm hoặc feedback.
- Khi hoàn tất, server cập nhật chính bản claim thành `completed`. Gọi POST lại trả cùng `evaluation_id` và `version` từ DB, không gọi provider. Khi provider lỗi, server lưu `failed` với `failure_code`, thông điệp an toàn và `retryable`; GET trả trạng thái này để UI hiện nút retry. Retry cùng bản trả lời tạo version đánh giá mới; không tạo thêm Answer.
- Retry chỉ được nhận cho timeout, quota, lỗi mạng/HTTP, phản hồi chưa đầy đủ/sai, lỗi đánh giá tạm thời hoặc worker bị gián đoạn. Lỗi cấu hình/đầu vào/từ chối không retry tự động và trả `409 EVALUATION_RETRY_NOT_ALLOWED`. Claim `processing` quá 15 phút được đánh dấu gián đoạn và có thể retry; claim cũ không được ghi đè kết quả mới.

### 2.3. Chính sách bản nháp trình duyệt (Browser Draft Policy)
- Trình duyệt chỉ lưu bản nháp cục bộ theo khóa `draft:{session_id}:{question_id}` trong `sessionStorage` để chống mất dữ liệu khi rớt mạng hoặc hết phiên.
- Bản nháp cục bộ phải hiển thị nhãn *"Bản nháp trên trình duyệt (chưa lưu server)"*, không được hiển thị *"Đã lưu"* cho tới khi `POST /api/sessions/{session_id}/answers` trả về thành công.
- Khi mở phiên mới hoặc đổi `session_id`, không tự nạp bản nháp của phiên khác.

---

## 3. Danh mục Endpoints

| Nhóm màn hình | Phương thức & Đường dẫn | Request DTO | Response DTO |Fixture mẫu |
| --- | --- | --- | --- | --- |
| **S01 / S02 · Mở phiên** | `POST /api/sessions` | `CreateSessionRequest` | `SessionViewDTO` (`201 Created`) | [`session_created.json`](../test/fixtures/api/session_created.json) |
| **S01 / S03 · Đọc phiên** | `GET /api/sessions/{session_id}` | — | `SessionViewDTO` (`200 OK`) | [`session_created.json`](../test/fixtures/api/session_created.json) |
| **S03 · Lưu bài trả lời** | `POST /api/sessions/{session_id}/answers` | `SubmitAnswerRequest` | `SubmitAnswerResponse` (`201` / `200`) | [`answer_submitted.json`](../test/fixtures/api/answer_submitted.json) |
| **S03 / S04 · Đánh giá bài** | `POST /api/answers/{answer_id}/evaluate` | `EvaluateAnswerRequest` | `EvaluationResultDTO` (`200 OK`) | [`evaluation_completed.json`](../test/fixtures/api/evaluation_completed.json) |
| **S04 · Đọc kết quả** | `GET /api/answers/{answer_id}/evaluation` | — | `EvaluationResultDTO` (`200 OK`) | [`evaluation_insufficient_evidence.json`](../test/fixtures/api/evaluation_insufficient_evidence.json) |
| **S04 → S03/S05 · Chuyển câu** | `POST /api/sessions/{session_id}/next` | `NextQuestionRequest` | `SessionViewDTO` (`200 OK`) | [`session_created.json`](../test/fixtures/api/session_created.json) |
| **S03 / S04 → S05 · Kết thúc sớm** | `POST /api/sessions/{session_id}/end` | `EndSessionRequest` | `SessionSummaryDTO` (`200 OK`) | [`session_summary.json`](../test/fixtures/api/session_summary.json) |
| **S05 · Tổng kết phiên** | `GET /api/sessions/{session_id}/summary` | — | `SessionSummaryDTO` (`200 OK`) | [`session_summary.json`](../test/fixtures/api/session_summary.json) |
| **S06 · Đề xuất bài tập** | `GET /api/sessions/{session_id}/exercises` | — | `ExerciseRecommendationsResponse` (`200 OK`) | [`exercise_recommendations.json`](../test/fixtures/api/exercise_recommendations.json) |
| **S06 · Chi tiết bài tập** | `GET /api/exercises/{exercise_id}?version={version}` | — | `ExerciseDetailDTO` (`200 OK`) | Chỉ trả nội dung đã duyệt và nguồn đã xác minh |
| **S06 · Đã gỡ ngày 27/11/2026** | `POST /api/sessions/{session_id}/answers/{answer_id}/practice` | Payload cũ chỉ để nhận biết client legacy | `ApiErrorResponse` (`410 Gone`, `FEATURE_RETIRED`) | Kiểm tra quyền phiên trước, không tạo phiên luyện mới |

### Quy tắc đề xuất và luyện lại (I06)
- Mỗi `matched_gap` trong đề xuất trả `answer_ref` (`id`, `revision`) của bài đã chấm để giao diện gọi thao tác luyện lại đúng bản trả lời; không suy đoán từ câu hiện tại của phiên.
- Chỉ tiêu chí `unmet` có điểm dưới mức tối đa trong kết quả `completed` của bản trả lời mới nhất mới tạo điểm thiếu; `insufficient_evidence`, lỗi provider và câu chưa trả lời không tạo khuyến nghị.
- Bài tập phải có trạng thái duyệt `approved`, nguồn có giấy phép đã xác minh, cùng `skill_id` và `criterion_type` với điểm thiếu. Bài tiên quyết được đưa trước bài phụ thuộc; chuỗi tiên quyết thiếu hoặc có vòng lặp bị bỏ qua. `recommendation_reason` giải thích trực tiếp điểm thiếu hoặc quan hệ tiên quyết.
- Khi không có điểm thiếu hoặc không có bài phù hợp, `recommendations` rỗng và `message` nêu rõ lý do; `unmatched_skill_ids` liệt kê kỹ năng có điểm thiếu nhưng không có bài hợp lệ.
- Lượt luyện mới chỉ được tạo từ bản trả lời thuộc phiên của cookie hiện tại, với tiêu chí và bài tập thực sự nằm trong khuyến nghị. Chỉ chọn câu hỏi đã duyệt, đúng kỹ năng/loại tiêu chí, khác câu gốc; nếu không có biến thể hợp lệ thì trả `409`, không tạo phiên rỗng. Phiên luyện mới có một câu và dùng lại cơ chế nộp bài, chấm điểm, quyền sở hữu hiện có.

### Quy tắc chuyển câu (`POST /api/sessions/{session_id}/next`)
- Client gửi `from_question_index` (chỉ số câu hiện tại mà người học đang xem kết quả).
- Server chỉ tăng sang câu kế tiếp khi câu tại `from_question_index` đã có kết quả đánh giá `completed` (bao gồm cả trường hợp `completed` nhưng có tiêu chí `insufficient_evidence`).
- Nếu client gửi lặp lại cùng `from_question_index` sau khi server đã chuyển sang `from_question_index + 1`, server trả lại `SessionViewDTO` hiện tại mà không nhảy cách qua hai câu (`W05`).
- Nếu câu hiện tại chưa được đánh giá xong (`pending`/`processing`/`failed`), server từ chối chuyển câu với `409 Conflict` (`error_code: "INVALID_STATE_TRANSITION"`).

### Quy tắc kết thúc sớm (`POST /api/sessions/{session_id}/end`)
- Chỉ cookie sở hữu phiên mới được kết thúc; request hiện hỗ trợ `reason: "student_requested"`.
- Gọi lại sau khi đã kết thúc trả cùng trạng thái và báo cáo, không xóa bài làm hay kết quả đã lưu. Phiên kết thúc sớm không nhận thêm câu trả lời hoặc yêu cầu chuyển câu.
- `SessionSummaryDTO` giữ kết quả và liên kết căn cứ của các câu đã chấm, nêu những nhóm chưa làm/chưa đủ căn cứ; không tự tính một điểm tổng năng lực từ phiên chưa đầy đủ.

---

## 4. Bảng mã lỗi chuẩn (`ApiErrorResponse`)

Mọi phản hồi lỗi đều tuân theo schema `ApiErrorResponse` trong [`source/Control/schemas.py`](../source/Control/schemas.py) và có mẫu đối chiếu tại [`test/fixtures/api/errors.json`](../test/fixtures/api/errors.json):

| HTTP Status | `error_code` | `retryable` | Tình huống và hướng dẫn phục hồi trên UI |
| :---: | --- | :---: | --- |
| `422` | `INVALID_INPUT` | `false` | Câu trả lời rỗng, vượt 20.000 ký tự, hoặc cấu hình role/level không hợp lệ. Giữ nguyên nội dung đã nhập và focus vào trường lỗi. |
| `403` | `SESSION_FORBIDDEN` | `false` | Cookie phiên không khớp chủ sở hữu của `session_id`/`answer_id`. Giữ bản nháp để người học sao chép và mở phiên mới hợp lệ. |
| `404` | `SESSION_NOT_FOUND` / `EXERCISE_NOT_FOUND` | `false` | Không tìm thấy phiên, câu trả lời hoặc bài tập. Cung cấp nút quay về màn hình Bắt đầu / Tổng kết. |
| `410` | `SESSION_EXPIRED` | `false` | Phiên đã hết hạn. Khóa gửi vào phiên cũ, giữ bản nháp trên màn hình và hướng dẫn tạo phiên mới. |
| `409` | `SUBMISSION_CONFLICT` | `false` | Gửi trùng `client_submission_id` với nội dung khác. Đọc lại bài đã lưu hoặc sinh mã gửi mới nếu tạo lượt trả lời mới. |
| `409` | `EVALUATION_IN_PROGRESS` | `true` | Đang có tiến trình chấm cho cùng bài. Hiển thị trạng thái đang xử lý, không tạo yêu cầu chấm mới song song. |
| `409` | `EVALUATION_RETRY_NOT_ALLOWED` | `false` | Lỗi đánh giá trước không thể phục hồi bằng retry; đọc trạng thái `failed` và xử lý cấu hình hoặc liên hệ hỗ trợ. |
| `409` | `INVALID_STATE_TRANSITION` | `false` | Bấm chuyển câu khi câu hiện tại chưa đánh giá xong hoặc phiên đã kết thúc. |
| `503` | `INSUFFICIENT_QUESTION_BANK` | `false` | Ngân hàng câu hỏi đã duyệt chưa đủ phủ 4 nhóm theo khung `C01`. Báo rõ nhóm kỹ năng thiếu, không mở phiên rỗng. |
| `504` | `PROVIDER_TIMEOUT` | `true` | Quá hạn chờ Gemini/provider. Giữ nguyên `answer_ref` đã lưu và hiện nút **Thử đánh giá lại**. |
| `429` | `PROVIDER_QUOTA_EXCEEDED` | `true` | Hết hạn mức gọi API tạm thời. Giữ nguyên `answer_ref`, thông báo thử lại sau hoặc chuyển sang chế độ dữ liệu mẫu. |
| `502` | `PROVIDER_OUTPUT_INVALID` / `PROVIDER_NETWORK_ERROR` / `PROVIDER_HTTP_ERROR` / `PROVIDER_INCOMPLETE_RESPONSE` | `true` | Provider lỗi hoặc trả dữ liệu không hợp lệ. Giữ bài gốc và cho phép retry. |
| `502` / `503` / `422` | `PROVIDER_REFUSAL` / `PROVIDER_CONFIG_ERROR` / `PROVIDER_BILLING_REQUIRED` / `PROVIDER_INPUT_LIMIT` | `false` | Lỗi không thể giải quyết bằng retry cùng cấu hình và đầu vào. Giữ bài gốc và báo hướng xử lý. |

---

## 5. Kiểm tra hoàn thành (Acceptance Checks)

Chạy kiểm thử tự động xác nhận toàn bộ fixture mẫu khớp schema P04:

```powershell
uv run --locked python -m pytest test/test_api_contract.py
```

- [x] Mọi fixture thành công (`session_created.json`, `answer_submitted.json`, `evaluation_completed.json`, `evaluation_insufficient_evidence.json`, `session_summary.json`, `exercise_recommendations.json`) đều parse hợp lệ qua DTO trong `source/Control/schemas.py` mà UI không phải đoán tên trường.
- [x] Mọi trích dẫn (`quote`, `start_offset`, `end_offset`) trong fixture khớp chính xác với chuỗi con trong `answer_text`.
- [x] Có đầy đủ fixture lỗi cho đầu vào sai (`INVALID_INPUT`), phiên không thuộc người dùng (`SESSION_FORBIDDEN`), xung đột mã gửi (`SUBMISSION_CONFLICT`) và lỗi timeout giữ nguyên `answer_ref` (`PROVIDER_TIMEOUT`).

## Additive API — Java learning paths (27/11/2026)

The existing interview DTOs remain unchanged. New endpoints:
`GET /api/learning-paths/catalog`, `GET /api/learning-paths/markdown`, and
`POST /api/learning-paths/plan`. The former page now redirects to the dashboard.

Plan input is `LearningPlanRequest` in `source/Model/learning_path.py`:
confirmed goal, track/mode, integer hours/week and weeks, optional target and
self-reported completed lesson IDs, and whether to consult the current owner's
profile. Never accept an owner token/hash in JSON. Unknown/duplicate IDs or an
unconfirmed goal return 422. Response includes all remaining required lessons,
allocated/deferred minutes, feasible/shortfall and explanatory warnings.
Details and example: [Java roadmap handoff](JAVA_BACKEND_IMPLEMENTATION.md).


## Bổ sung 27/11/2026 — gỡ luyện với câu hỏi khác

Theo yêu cầu người dùng, không còn thao tác hoặc service tạo phiên một câu khác
sau khi chấm bài. Endpoint POST `/api/sessions/{session_id}/answers/{answer_id}/practice`
được đánh dấu deprecated và trả 410 `FEATURE_RETIRED` cho chủ phiên, với
`retryable=false`. Quyền sở hữu vẫn được kiểm tra trước (khác chủ trả 403).
Các field tương thích `eligible_alternate_question_available` trong recommendations
và `alternate_question_available` trong report luôn false.
GET recommendations/details vẫn cung cấp hướng dẫn ôn tập có nguồn.

Loading và tự cập nhật kết quả chỉ đọc/trình bày trạng thái thật; polling review
là GET mỗi 5 giây, dừng sau 150 giây hoặc khi hoàn tất/lỗi. Polling không gọi POST
evaluate. Summary giữ tối đa hai lượt đánh giá đồng thời, gộp các lượt tải trạng
thái chồng nhau và giữ nguyên bài gốc khi provider lỗi.


## Luyện lại từ một bản nộp · 14/12/2026

`POST /api/questions/{question_id}/repractice` nhận JSON gồm `session_id`,
`answer_id`, `revision`, `evaluation_id`, `evaluation_version` và `criterion_id`.
Hai số phiên bản là số nguyên dương. `session_id` là phiên gốc.
Tổng kết cung cấp thêm `evaluation_version` trong từng nhận xét.
Trang xem căn cứ dùng `version` của kết quả đã lưu.

- Trả 200 với `session_id` và `redirect_url` của phiên đơn. Gửi lại cùng nguồn, tiêu chí và phiên bản câu hỏi khi lượt trước đang mở sẽ trả về lượt đang mở.
- Trả 403 nếu khác chủ, 404 nếu phiên hoặc câu hỏi không khả dụng, 409 khi bản nộp, kết quả hay tiêu chí không còn hợp lệ, 422 nếu sai cấu trúc.
- Service kiểm tra phiên gốc đã hoàn tất hoặc kết thúc sớm và đối chiếu đúng bản nộp cùng kết quả đã chấm. Câu mới dùng cùng hướng, ngôn ngữ và ưu tiên phiên bản gốc còn được phép sử dụng. Chỉ mở câu đã duyệt có nguồn xác minh và rubric đã duyệt.
- `GET /api/dashboard` thêm `suggestion.repractice` khi đề xuất gắn được với đúng câu đã chấm. Form `POST /goals/practice` gửi `source_answer`, `source_revision` và `source_criterion` để phát hiện đề xuất đã đổi. Server đọc lại nguồn trước khi mở.
- `GET /api/sessions/{session_id}/summary` thêm `repractice`. Khi có đối chiếu, trường này gồm `source`, `label`, `before`, `after`, `maximum`, `improved` và `status`. Trạng thái gồm `pending`, `failed`, `changed`, `missing` và `ready`. Điểm chưa đủ căn cứ giữ `null`. Phiên luyện độc lập có `repractice=null`.
- `Session.repractice` lưu liên kết nguồn bất biến trong cột SQLite `sessions.repractice_json` cùng giao dịch tạo phiên. Phiên cũ nhận `NULL`. `ContentRepository.get_question(..., active_only=True)` dùng khi cần chọn lại phiên bản nguồn có quyền mở. Giá trị mặc định tiếp tục cho phép đọc nội dung lịch sử.
- Huy hiệu `improved-revision` và tổng kết dùng chung [phép đối chiếu](../source/service/repractice.py). Mỗi cặp mã bài gốc và revision chỉ đóng góp một lần dù luyện nhiều lần hoặc tăng ở nhiều tiêu chí. Xem [nghiệm thu](REPRACTICE_VERIFICATION.md).

<a id="practice-goals"></a>
## Mục tiêu và tiến độ luyện tập — 12/12/2026

Các trang và hành động dưới đây yêu cầu đăng nhập. Tài khoản lấy từ middleware,
phiên lấy theo owner đã xác thực. Biểu mẫu ghi dữ liệu phải cùng nguồn.

| Đường dẫn | Hành vi |
| --- | --- |
| `GET /goals` | Các bước `step=1,2,3` chỉ chọn, xem lại và xem trước câu hỏi. Không ghi mục tiêu. |
| `POST /goals` | Nhận `track` là `python_backend` hoặc `java_backend`, `level` là `intern` hoặc `fresher`, `days` là số nguyên từ 1 đến 7. Trả 400 nếu sai lựa chọn, 403 nếu sai nguồn và 503 kèm lựa chọn để thử lại nếu không ghi được. Lần đầu chuyển 303 đến `/goals/saved`. Khi sửa, quay về tài khoản hoặc dashboard theo `origin`. |
| `GET /goals/saved` | Mời làm bài đầu vào. `POST /setup` với `session_kind=diagnostic` tạo bài 6 câu. Chọn để sau mở dashboard hoặc quay về thiết lập lộ trình khi `origin=learning`. |
| `POST /goals/practice` | Đọc lại gợi ý của chính tài khoản. Ưu tiên trở về phiên đang làm. Chỉ tạo phiên một câu khi `question_id` khớp gợi ý hiện tại, nếu đã thay đổi thì chuyển về dashboard có thông báo. |

### Liên kết kế hoạch học

Trang Hôm nay, Lộ trình, Tổng kết và Tài khoản cùng đọc bối cảnh của người đang đăng nhập.
Ưu tiên liên kết trực tiếp, sau đó đến công nghệ của mục tiêu, rồi kế hoạch gần nhất.
Mỗi công nghệ có một bản đang dùng. Đổi cấp độ ảnh hưởng phiên mới. Đổi số ngày
có hiệu lực từ thứ Hai tiếp theo và giữ nguyên số giờ học.

| Yêu cầu | Kết quả |
| --- | --- |
| `GET /api/learning-paths/basis` | Nhận tùy chọn `language`, `jd_analysis_id`. Trả `criteria`, `requirements` kèm trích dẫn, offset và `lesson_ids`, `focus_lesson_ids`, `language`, `required_technology`, `jd_analysis_id`. JD ngoài quyền truy cập trả 404. |
| `GET /api/learning-paths/active?language=java` | Giữ các trường cũ, thêm `settings`, `goal`, `progress`, `resume_session_id`, `scope` cho bản nháp và `study`. Có thể bỏ `language`. |
| `POST /api/learning-paths/plan?language=java&preview=true` | Tính dự kiến, không ghi kế hoạch hoặc tiến độ. Trả `preview_key`, `replaces_plan` và `pace` khi khớp hướng. Cho phép thiếu xác nhận. |
| `POST /api/learning-paths/plan?language=java&preview_key=…` | Gửi lại lựa chọn với `confirm_goal=true`. Tính lại và trả 409 nếu dữ liệu đã đổi. Áp dụng kế hoạch cùng tiến độ trong một giao dịch. Client cũ chỉ có thể xác nhận trực tiếp lần đầu. Thay kế hoạch đã lưu mà thiếu `preview_key` trả 409. |
| `POST /api/learning-paths/link` | Tham số `language`, `plan_id` chọn bản độc lập cùng hướng và phiên bản danh mục để gắn với mục tiêu. |
| `POST /api/learning-paths/practice` | Tham số `language`, `plan_id`, `lesson_id`, `question_id`, `version`. Ưu tiên phiên dở đã lưu. Kiểm tra lại nhiệm vụ, trả `redirect_url` hoặc 409 khi đã đổi. Chỉ dùng qua API. Biểu mẫu luyện tập ở Dashboard dùng câu gợi ý của mục tiêu tuần. |
| `PUT /api/learning-paths/progress` | Bắt buộc gửi `language` của học liệu đã chọn. Kiểm tra `plan_id`, `catalog_version` để từ chối bản cũ. Chỉ cập nhật tự học. Khóa `question:` do client gửi trả 422. |

Cập nhật 14/12/2026 sau khi gỡ Lộ trình khỏi giao diện

- Giữ API lập kế hoạch, danh mục, tiến độ và dữ liệu đã lưu. Đường dẫn cũ `GET /learning-path` trả 303 đến `/dashboard` khi đã đăng nhập. Liên kết quay về từ đăng nhập cũng trỏ đến Dashboard. Không ghi khi truy cập.
- Trang JD giữ nút mở phiên luyện. Trường `learning_path_cta_url` của kết quả JD giữ kiểu chuỗi và trả chuỗi rỗng. Dữ liệu ánh xạ JD vẫn dùng được qua API.
- Dashboard HTML, cập nhật nền, cài đặt tài khoản và biểu mẫu luyện tập dùng `include_study=false`. Với `GET /api/dashboard`, mặc định vẫn là `true` cho client cũ. Khi tắt, Service bỏ qua việc đọc kế hoạch. `study` chỉ có thể là `null` hoặc trạng thái `empty` kèm `review` để mở lại bài làm. Phiên đã lưu dở vẫn được ưu tiên.
- `POST /goals/practice` không tạo phiên từ `plan_id`. Liên kết cũ từ mục tiêu không dẫn về trang lập kế hoạch. Trang kết quả phiên không gọi chức năng đối chiếu kế hoạch.

Quy tắc lập kế hoạch còn được hỗ trợ qua API

Khi chưa có lựa chọn hay kế hoạch, `active.language` có thể là null.
Chế độ mặc định là `personalized`. Khi tạo kế hoạch, cần công nghệ được chọn,
ID bài xác định được công nghệ hoặc một công nghệ bắt buộc duy nhất từ JD.
Nếu thiếu, trả 422. Mặc định của API đọc danh mục cũ không áp dụng cho lập lịch.
Trong luồng lập lịch, ánh xạ AI chỉ nhận mã chủ đề thuộc danh sách cho phép
và trích dẫn. Service lấy các mã kỹ năng từ bảng đối chiếu của chủ đề, kiểm tra
vị trí trích dẫn, đọc mục và mệnh đề trong JD gốc, phân loại `must_have`, `nice_to_have`,
`unknown`. AI không gửi mức yêu cầu cho ánh xạ. Yêu cầu chưa rõ và tiêu chí
`insufficient_evidence` không tự tạo điểm yếu. `basis` thuộc dữ liệu kiểm tra
khi áp dụng preview. `outside_selection` liệt kê các bài nằm ngoài mục tiêu đã chọn.
Khi danh mục đổi phiên bản, chỉ giữ dấu hoàn thành bài có ID tương thích.
`study.lesson_count` và `study.finished_count` tính trên các bài của kế hoạch.
Dashboard có thể trả `study.review` gồm `session_id`, `title` để xem lại bài làm.

`study` trên dashboard và kế hoạch có các trạng thái `empty`, `independent`,
`active`, `deferred`, `complete`, `outdated`. Dashboard trả `unavailable` nếu
không đọc được kế hoạch. Khi có bài, `task` là việc kế tiếp, `question` là câu
còn cần nộp nếu có. `daily_tasks` gồm các mục đọc và thực hành mở được, cùng
câu đã duyệt nếu khớp chủ đề, kỹ năng, công nghệ và ngôn ngữ. Danh sách có thể rỗng.
`matched_sessions` chỉ tính bài nộp cùng chủ sở hữu, hướng, mã và phiên bản câu
trong phiên mở từ lúc giao. Đọc lại dữ liệu đã lưu không cộng ngày lần nữa.
Lỗi đọc/ghi kế hoạch trả 503. Bản nháp cục bộ tách theo tài khoản, công nghệ và danh mục.

Khi tạo phiên, `session_kind=standard` tường minh giữ chế độ phỏng vấn thường
kể cả ở lần đầu. Client cũ bỏ qua trường này vẫn dùng quy tắc tự chọn bài đầu vào.

`GET /api/dashboard` bổ sung các trường sau cho trang Hôm nay và Tài khoản.

- `goal` bằng `null` nếu chưa thiết lập. Khi có mục tiêu, trả `track`, `level`,
  `weekly_days` đang áp dụng và cặp `pending_days`, `pending_from` (ngày ISO) nếu
  đổi lịch vào thứ Hai tới. Lịch đến hạn được áp dụng khi đọc.
- `progress` gồm `active_days`, `available_days` (còn có thể luyện, kể cả hôm nay
  nếu chưa nộp), `practiced_today`, `next_monday`, `remaining_days` và `percent`.
  Hai trường cuối bằng `null` khi chưa đặt mục tiêu. Phần trăm làm tròn và tối đa 100.
  Trường bổ sung `progress.week_share_percent` luôn bằng `round(100 * active_days / 7)`.
  Thanh Nhịp luyện tập dùng tỷ lệ này khi chưa có mục tiêu. Khi đã có mục tiêu,
  Dashboard dùng `percent` theo số ngày người học chọn.
- `progress.current_week_streak` và `progress.longest_week_streak` là số tuần liên tiếp hiện tại và kỷ lục. Một ngày nộp bài trong tuần là đủ, độc lập với `goal`. Tuần trước vẫn nối được tới hết Chủ nhật tuần này.
- `progress.daily_level` từ 0 đến 4 theo kỷ lục chuỗi ngày. `progress.days_to_next_level` là số ngày luyện liên tiếp còn thiếu từ chuỗi hiện tại tới cấp tiếp theo, bằng `null` khi đã đạt Kim cương.
- `heatmap.days[].in_current_streak` đánh dấu các ngày thực sự có bài nộp thuộc chuỗi ngày đang duy trì. Cả lịch bốn tuần và lịch năm dùng cùng cờ này.
- `suggestion` bằng `null` nếu chưa có mục tiêu, đang làm dở hoặc hết câu phù hợp.
  Nếu có, trả `question_id`, `title` và `reason` thuộc `first`, `retry`, `practice`.
  Chỉ gợi ý luyện lại khi kết quả đã mở của cùng hướng có tiêu chí chưa đạt kèm
  bằng chứng. `retry_criterion` là nhãn tiêu chí nếu mã tiêu chí đó vẫn khớp
  rubric của câu được đề xuất, còn lại trả `null`. Câu hỏi cần có nguồn
  được xác minh và rubric đã duyệt.
  `has_diagnostic` cho biết có bài đầu vào đang làm hoặc đã hoàn thành trong lịch sử.
- Ngày tính theo UTC+7, tuần từ thứ Hai đến Chủ nhật. Mỗi ngày có ít nhất một
  câu đã nộp được tính một lần, gồm bài đầu vào. Mở phiên, lưu nháp hoặc chỉ xem
  kết quả không cộng ngày. `kpis.current_streak_days` là chuỗi liên tiếp kết thúc
  hôm nay hoặc hôm qua. `longest_streak_days` tính trên toàn bộ lịch sử.
  `streak_goal_days` giữ cho client cũ, ưu tiên đọc `goal.weekly_days` để phân biệt
  chưa đặt mục tiêu. Lọc năm không thay đổi tiến độ tuần hay chuỗi ngày.
- `recent_sessions` và `activity_events` bổ sung `session_kind`.
  `activity_events` có thêm `track_label`, `question_id` (phiên một
  câu). Lịch và hoạt động gần đây dùng ngày nộp thực tế. Mức màu theo
  `answers_count` là 0, 1, 2–3, 4–5, 6 trở lên. Một câu sửa nhiều lần trong cùng
  phiên và cùng ngày tính một lần. Các trường tổng số hoạt động cũ vẫn bao gồm
  cả lượt mở phiên.

## Bộ sưu tập huy hiệu · 14/12/2026

`GET /badges` trả HTML theo người đang đăng nhập. `BadgeService.read` cung cấp
`level`, `level_dates`, `level_progress`, `level_target` và `active_run` cho View.
`level` bằng 0 khi chưa đạt. `active_run` chỉ có giá trị cho chuỗi ngày và tuần.
`progress`, `target` và `earned_at` cũ vẫn mô tả mốc đầu tiên.
Mỗi huy hiệu chỉ tính một lần trong tổng đã nhận. Cấp Đồng giữ ID cũ,
cấp 2–4 dùng hậu tố `.tier-2`, `.tier-3`, `.tier-4` trong kho và khóa sự kiện.
Thông báo trỏ về `/badges#badge-title-<id>` dùng ID gốc.
Khi vượt nhiều mốc cùng lúc, chỉ cấp cao nhất mới đạt có cờ `notification_pending`
được lưu cùng bản ghi trao cấp. BadgeService thử lại khi đọc nếu ghi thông báo lỗi.
Khóa sự kiện theo tài khoản và cấp ngăn phát trùng khi xác nhận bị gián đoạn.
Các bản ghi có trước khi nâng cấp mặc định không chờ gửi.

### Danh hiệu ghim và lời chúc lên cấp

- `BadgeCollection` có thêm `pinned_badge`, thuộc tính `pinned_badge_id` và
  `next_up`. Mỗi giá trị có thể trống. Với chuỗi ngày và tuần, tiến độ để chọn
  mốc tiếp theo là `active_run`. Thẻ vẫn ghi rõ kỷ lục khi chuỗi bị ngắt.
- `POST /badges/pin` nhận `badge_id` qua JSON hoặc biểu mẫu URL-encoded.
  ID gốc phải thuộc một huy hiệu tài khoản đã đạt. Chuỗi rỗng hoặc JSON
  `null` bỏ ghim. Thiếu trường hoặc chọn huy hiệu chưa đạt trả 400.
  Với `Accept: application/json`, kết quả là `{"pinned_badge": ...}`.
  Biểu mẫu thông thường nhận 303 về `/badges`.
- `GET /auth/me` khi đăng nhập trả thêm `pinned_badge`. Giá trị là `null`
  hoặc một đối tượng có `id`, `level`, `name_vi`, `name_en`, `tier_vi`, `tier_en`
  và `image_url`. Cả hai phản hồi ghim và đọc tài khoản dùng cùng ảnh SVG
  dạng data URL để thanh bên hiển thị đúng mẫu và cấp mà không tải ảnh riêng.
  Thanh bên chọn ngôn ngữ ngay trên trình duyệt. Trang tài khoản và hồ sơ lấy
  cùng cấp cao nhất từ các bản ghi đã trao. Khi chưa đăng nhập, phản hồi
  vẫn là `{"authenticated": false}`.
- `GET /notifications/unread-count` giữ `count` và thêm mảng `celebrations`.
  Mỗi phần tử gồm ID, cấp, tên song ngữ và `award_key`, không kèm `image_url`.
  Đọc danh sách không thay đổi số chưa đọc hay xác nhận lời chúc.
- `POST /badges/celebrations/ack` nhận JSON
  `{"award_keys":["daily-streak.tier-2","first-answer"]}` và trả 204.
  Chỉ xác nhận đúng các khóa của tài khoản hiện tại. Gửi lại cùng khóa an toàn.
  Danh sách trống, quá 64 khóa hoặc phần tử sai kiểu trả 400.
- Cả hai POST yêu cầu đăng nhập (401), kiểm tra cùng nguồn qua Origin hoặc
  Referer (403) và giới hạn nội dung 8 KiB (413).

Kho phiên cung cấp `list_submission_times_by_owner` trả các cặp mã phiên và
thời điểm nộp của mọi bản sửa thuộc tài khoản. Tổng kết chỉ xác nhận ngày luyện
khi có bài nộp hôm nay trong chính phiên đó, theo giờ Việt Nam.

`practice_goal_history` lưu số ngày mục tiêu theo tài khoản và thứ Hai có hiệu lực.
`save_practice_goal` nhận thêm mã băm chủ sở hữu và ngày đầu tuần để lưu lịch trong
cùng giao dịch. `goal_history` cung cấp các mốc theo mã băm cho Service. Khi nâng cấp,
mục tiêu chưa có lịch sử bắt đầu ở tuần hiện tại và giữ thay đổi đang chờ.
Xem [bảng quy tắc và kiểm tra](STREAK_BADGES_VERIFICATION.md).

## Trang lịch sử phiên — cập nhật 09/12/2026

- Danh sách lịch sử hiển thị phiên có câu trả lời đã nộp, phiên đã kết thúc chủ động,
  hoặc phiên được giữ lại bằng **Lưu và thoát**. Phiên chỉ mới khởi tạo hoặc có
  nháp tự động sẽ được ẩn khỏi danh sách.
- `PUT /api/sessions/{session_id}/draft` nhận thêm `keep_in_history` dạng boolean,
  mặc định `false`. Giao diện gửi `true` khi người học chọn **Lưu và thoát**.
  Thao tác lưu nháp tiếp theo vẫn giữ quyết định lưu phiên đã có.
- `GET /history` và phần xem nhanh dùng chung danh sách theo chủ cookie, sắp theo
  thời điểm tạo giảm dần và session ID để giữ thứ tự ổn định.
- Nháp được lưu an toàn trong SQLite để khôi phục khi lỗi kết nối. Quyết định
  đưa phiên vào lịch sử được lưu cùng giao dịch với nháp, trong trường
  `answer_drafts.keep_in_history`. Migration bổ sung trường cho database cũ.

## Learning paths: Python and Java (29/11/2026)

The roadmap page defaults to Python for a new browser. `?language=python` or
`?language=java` selects a language explicitly; an existing saved preference or
lesson deep link is respected. Completion, item checks and saved plans are keyed
by language and catalog version. Existing Java browser progress is retained.

- `GET /api/learning-paths/catalog?language=python|java` returns the selected catalog.
  The legacy `?track=python` catalog selector remains supported. Without a
  selector, the API retains its Java default for existing callers.
- `POST /api/learning-paths/plan?language=python|java` accepts the existing confirmed
  `LearningPlanRequest`. The explicit language selects the catalog even when both
  lesson-ID lists are empty. IDs from a different language are rejected with 422.
  Legacy requests without this query can still infer Python from `PY...` IDs.
- `GET /api/learning-paths/markdown?language=python|java` exports the matching
  catalog with the corresponding filename. Its default remains Java.
- Unknown explicit `language` values return 422. Language selection does not
  change anonymous-owner profile access or the required goal confirmation.

The Python catalog has 12 lessons in four phases, 36 reading units, 24 local
practices, 38 resources and five course references. These are external self-study
links and original practice prompts; this app does not run or grade their code.

The merged Question Bank provides `GET /api/questions`, `GET /api/questions/{id}`,
`GET|POST /api/questions/{id}/hints` and `POST /api/questions/{id}/practice`.
Hints currently use curated content/fallback text; they are not live generated
AI guidance. The practice endpoint creates an anonymous-owner session for the
selected approved question and leaves the four-question interview flow intact.

Question list items and question details also expose an additive `source` object
(or `null` when the registry entry is unavailable): `id`, `url`, `author`,
`revision`, `license_identifier`, `license_url`, and `required_notice`. These values
come from the existing source registry through `ContentRepository.get_source`;
URLs are limited to HTTP(S). Consumers are the question-bank source tags and its
“Thông tin & nguồn” tab. Existing question, rubric and practice fields are unchanged.


## Bổ sung ngày 04/12/2026 — ngôn ngữ trình bày toàn bộ nội dung

- HTML: query `lang=vi|en` hợp lệ → cookie `interviewus.lang` hợp lệ → `vi`.
  Query không hợp lệ không ghi đè cookie. Response có `Content-Language`; nội dung
  có tài khoản vẫn dùng `private, no-store` và phân biệt cache theo cookie.
- `/question-bank` mặc định một variant/family theo locale: 48 thẻ VI hoặc 48 thẻ
  EN. Bỏ bộ lọc ngôn ngữ riêng; `question_language` cũ không ghi đè locale.
- Raw `GET /api/questions?language=all|vi|en` giữ hợp đồng: 88/48/40 record;
  giá trị ngoài tập trả 422. Thêm header `X-Display-Locale: vi|en` để yêu cầu
  presentation: chọn một bản mỗi family trong tập đầu vào, thêm `display_language`
  và `source_language`, dịch các trường công khai. Không gửi header thì không
  thay response dữ liệu gốc. Tám câu VI-only có bản dịch hiển thị EN, không có ID
  native EN mới; manifest chứa refs/version thật.
- Các API JSON khác có header trên được trình bày theo locale **sau kiểm tra
  account/ownership**. Bài gốc, response_text, quote, code, IDs/version/revision,
  enum, URL, timestamp, số liệu và score/null giữ nguyên. Không sửa request hoặc
  dữ liệu repository. Header không bỏ qua 401/403 hoặc các khóa guidance.
- Presentation JSON có `Content-Language` và `Vary: X-Display-Locale`; giữ các
  header lặp như Set-Cookie. Khi feedback chưa có bản dịch, trường prose hiển thị
  thông báo dịch chưa sẵn sàng và `translation_originals` chứa bản gốc để xem riêng.
  Trường bổ sung này chỉ tồn tại trên response đã được phép đọc.
- `/api/learning-paths/catalog` giữ raw catalog ngay cả với display header: client
  giữ một bản gốc và render bản dịch công khai theo locale. Lesson/resource IDs,
  URL và dữ liệu tiến độ không đổi. API export Markdown cũ vẫn xuất catalog nguồn;
  đây chưa phải export bản trình bày đa ngôn ngữ.
- `POST /api/sessions` vẫn chọn blueprint bằng `language`. Đổi display locale
  không sửa `Session.language`, question/rubric refs, hoặc đánh giá lại.
- Prompt `interpret_answer/v4` nhận `response_language` từ câu hỏi. Provider có
  thể trả `explanation_i18n`, `observation_i18n`, `unresolved_reason_i18n` với hai
  khóa vi/en trong lần đánh giá bình thường. Server lưu bản dịch vào sidecar riêng,
  không dùng chúng để tính điểm/quote/offset. Không có dịch vụ ngoài được gọi chỉ
  vì người học đổi VI/EN. Prompt hint hiện tại là `generate_hint/v2`.
- GET đang chạy khi đổi tại chỗ được lấy lại bằng locale hiện tại (tối đa ba lần);
  POST/PUT không bị gửi lại để dịch. Machine error/retryable/answer_ref giữ hợp đồng.
- Default SQLite import seed idempotent khi startup; không có migration schema,
  xóa bài, hoặc ghi đè nội dung cùng ID/version. Độc lập review và bias audit VI/EN
  vẫn là việc kiểm định nội dung, không được suy ra từ test giao diện.

## Bổ sung: bỏ bản nháp và trạng thái câu hỏi (14/12/2026)

- `POST /api/sessions/{session_id}/draft/discard`, JSON `{question_id, question_version}`: trả `204`; chỉ bỏ bản nháp chưa nộp của câu hiện tại, không xóa Answer/Evaluation. Kiểm tra chủ sở hữu như thao tác lưu; `403` khi không sở hữu, `409` khi câu không còn hiện tại/đã nộp. Không có nháp thì vẫn `204`. Xóa cả cờ lịch sử của bản nháp đã lưu; lịch sử có bài nộp vẫn còn. Consumer: `api_client.js`, `workspace.js`, `SessionRepository`, SQLite và fixture repository.
- `GET /api/questions` và trang `/question-bank` thêm boolean `practiced`: có ít nhất một bài nộp của chủ cookie hiện tại cho câu hoặc biến thể cùng reviewed family. Nháp/mở câu không tính; khách/không có bài nộp trả `false`. Điểm và tình trạng AI không quyết định đã làm.
- Thoát workspace bằng lưu/không lưu về `/interview`; không thay cơ chế chấm hoặc schema database.
- Điều chỉnh “Thoát không lưu”: `POST /api/sessions/{session_id}/discard`, JSON `{question_id, question_version}`, trả `204` (gọi lại được). Bỏ toàn bộ nháp chưa nộp và đóng phiên; phiên chưa có bài nộp được xóa, không có lịch sử/tiếp tục. Phiên đã có bài nộp chuyển `ended_early` (hoặc `completed` nếu đã đủ câu), giữ nguyên Answer/Evaluation. Kiểm tra sở hữu, khóa giao dịch với autosave/submit, từ chối câu hiện tại đã đổi (`409`). UI dùng endpoint này khi thoát không lưu; `/draft/discard` chỉ còn là thao tác bỏ nháp. Bắt đầu phỏng vấn tiếp theo phải có session ID mới và tiến độ từ câu đầu.
- `GET /api/questions/{question_id}/attempts?offset=0&limit=20`: chỉ tài khoản đang đăng nhập; trả `{total, offset, attempts}`. Mỗi attempt có `session_id`, `session_title`, `answer_id`, `answer_revision`, `question_id`, `text` nguyên văn, `submitted_at`, `can_open_results`. Cùng reviewed family VI/EN; mới nhất trước; limit 1–50, offset không âm. Không có bài trả mảng rỗng; không xuất bản nháp hoặc dữ liệu tài khoản khác. Consumer: tab Answer history trong `question_bank.js`.
