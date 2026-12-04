# Kế hoạch hoàn thiện chuyển đổi ngôn ngữ Việt ↔ Anh

> **Cập nhật yêu cầu mới nhất ngày 04/12/2026:** Phạm vi ngôn ngữ đã mở rộng sang toàn bộ nội dung ứng dụng, kho đề đi theo locale hệ thống và xem lại phiên cũ. Các giới hạn “chỉ đổi UI” hoặc “giữ nguyên ngôn ngữ nội dung hiển thị” bên dưới đã được thay thế bởi [FULL_LANGUAGE_LOCALIZATION_PLAN.md](FULL_LANGUAGE_LOCALIZATION_PLAN.md). Tài liệu này chỉ giữ làm lịch sử triển khai/kiểm thử của phạm vi trước.


Ngày lập: **04/12/2026**. Sản phẩm: **interviewUS — Trợ lý luyện phỏng vấn kỹ thuật**.

**Phiên bản kế hoạch 2 — cập nhật theo yêu cầu tích hợp question bank ngày 04/12/2026.**

Nhánh `origin/feat/bilingual-question-bank-88` đã được fetch và merge fast-forward từ `134feeb` tới `fe7844f` trên nhánh hiện tại `Demo-29-11-2026`. Các chỉnh sửa đang làm được cất bằng stash, khôi phục và giải quyết ba file trùng thay đổi ở question bank; stash dự phòng vẫn giữ.

**Trạng thái:** Đã triển khai phần tích hợp và kiểm tra các luồng chính. Xem [bàn giao](BILINGUAL_LANGUAGE_HANDOFF.md) và [kết quả kiểm thử](BILINGUAL_LANGUAGE_CHECKS.json) để phân biệt phần đã kiểm chứng, lỗi baseline và phần đánh giá còn lại; checklist dưới đây là chuẩn mục tiêu, không tự đồng nghĩa mọi mục thủ công đã đạt.

**Thay đổi so với bản kế hoạch đầu:** không còn hoãn việc sử dụng đề tiếng Anh đã có. Tận dụng 88 câu (48 VI, 40 EN), blueprint EN và API của nhánh vừa merge. Ngôn ngữ giao diện, ngôn ngữ đề và Java/Python là ba lựa chọn riêng biệt. Không tự suy ra quan hệ bản dịch giữa mọi câu chỉ từ số lượng hoặc hậu tố ID.

## 1. Mục tiêu và quyết định về phạm vi

Người dùng chuyển được giao diện từ tiếng Việt sang tiếng Anh và ngược lại, nhớ lựa chọn khi chuyển trang hoặc mở lại trình duyệt, đồng thời giữ an toàn nội dung đang nhập.

Kế hoạch tiếp nối cơ chế VI/EN hiện có và dùng ngân hàng song ngữ từ nhánh vừa merge. Không dịch tự động bài làm hoặc chuyển một câu đang làm thành câu khác khi đổi giao diện.

### 1.1. Trong phạm vi giai đoạn này

- Navigation, header, footer, cài đặt hiển thị và tiêu đề trang.
- Nhãn, placeholder, hướng dẫn, nút, tooltip và thông báo của hệ thống.
- Trạng thái tải, lưu, rỗng, thành công, lỗi, thử lại và xác thực biểu mẫu.
- Nội dung giao diện được JavaScript tạo sau khi tải trang.
- Nhãn trợ năng: `aria-label`, thông báo vùng live và thuộc tính `html lang`.
- Nhãn ngày giờ, số lượng và tiến độ, dựa trên dữ liệu thật.
- Lựa chọn ngôn ngữ theo trình duyệt, áp dụng cho người dùng chưa đăng nhập và đã đăng nhập.
- Lọc kho câu hỏi theo VI/EN, giữ độc lập với giao diện bằng query `question_language`.
- Chọn VI/EN khi thiết lập phiên mới, dựa trên hai blueprint thực có.
- Hướng dẫn prompt trích evidence và gợi ý dùng ngôn ngữ câu hỏi; giữ quote/offset gốc và điểm tính trong Service.
- Nạp bổ sung seed vào SQLite đã có bằng importer hiện tại, không xóa dữ liệu hoặc viết lại question/rubric cùng version.

### 1.2. Nội dung giữ nguyên ngôn ngữ gốc

| Nội dung | Cách xử lý |
| --- | --- |
| Đề bài, tiêu đề câu hỏi, rubric, gợi ý học thuật | Giữ bản đã duyệt và version gốc |
| Bài trả lời và bản nháp | Giữ nguyên văn, không dịch hoặc chỉnh nội dung |
| Trích dẫn evidence, vị trí đoạn được đánh dấu | Giữ nguyên để đối chiếu chính xác với bài làm |
| Phản hồi do AI sinh, câu hỏi đào sâu | Giữ bản đã lưu; chỉ dịch nhãn bao quanh |
| Bài đọc, tên học liệu, nội dung bài học, nguồn và giấy phép | Giữ dữ liệu catalog; chỉ dịch điều khiển và nhãn hệ thống |
| JD người dùng nhập, ghi chú cá nhân | Không đưa qua bộ dịch |
| Tên sản phẩm, Java, Python, Spring Boot, ID và URL | Giữ nguyên |

Trong giao diện tiếng Anh, một đề bài hoặc nhận xét tiếng Việt vẫn có thể xuất hiện. Đây là ranh giới nội dung có chủ đích; cần mô tả rõ tại phần chọn ngôn ngữ để tránh hiểu nhầm là chế độ phỏng vấn tiếng Anh.

### 1.3. Ngoài phạm vi

- Không thêm dịch vụ dịch thuật, gọi LLM để dịch giao diện hoặc dịch bài làm.
- Không sinh thêm đề hoặc tự dịch ngân hàng. `Session.language` chỉ được chọn lúc tạo phiên; đổi UI không sửa phiên đã có. Prompt trích bằng chứng/gợi ý có version mới và nhận `response_language` do ứng dụng xác định từ câu hỏi, không nhận lệnh ngôn ngữ từ bài làm.
- Không lưu tùy chọn đồng bộ đa thiết bị vào tài khoản trong đợt này.
- Không thay công thức điểm, quyền truy cập, revision bài nộp hoặc workflow phỏng vấn.
- Không nhân việc dịch UI để triển khai tính năng ngoài phạm vi, code editor hay sandbox.

Sử dụng đề EN và phản hồi theo ngôn ngữ phiên nằm trong đợt này. Việc tạo cặp bản dịch mới hoặc đổi ngôn ngữ đề giữa một phiên vẫn tách riêng ở mục 14.

## 2. Căn cứ và thứ tự ưu tiên

1. Yêu cầu hiện tại của người dùng: lập kế hoạch đầy đủ trước khi triển khai.
2. [PROJECT_SPEC.md](../../PROJECT_SPEC.md): phạm vi tự luận, R1–R8, rubric tất định và bảo vệ bài làm.
3. [AGENTS.md của dự án](../AGENTS.md): kiến trúc MVC-S, hợp đồng chung và bảo toàn thay đổi đang có.
4. [Skill technical-interview-assistant](../../.agents/skills/technical-interview-assistant/SKILL.md): phương pháp tổ chức công việc; các ví dụ code/sandbox cũ không áp dụng khi trái đặc tả hiện hành.
5. [Kế hoạch UI/UX và i18n trước đó](UI_UX_AND_I18N_ROADMAP.md): tham khảo cơ chế đã đề xuất, không coi toàn bộ là hiện trạng đã nghiệm thu.
6. [Hợp đồng API](api_contract.md), [hợp đồng dữ liệu](data_contract.md), [scope](scope.md): đối chiếu consumer; ghi rõ chỗ cũ khác đặc tả, không đưa tính năng cũ trở lại.

Khi triển khai, chỉ cập nhật đoạn tài liệu liên quan ngôn ngữ; không viết lại các hợp đồng ngoài phạm vi.

## 3. Hiện trạng gốc và thay đổi sau merge

Bảng dưới mô tả baseline đã đọc khi lập bản kế hoạch đầu, **không phải kết luận nghiệm thu hiện tại**. Workspace đang có nhiều thay đổi, bao gồm các file i18n chưa được Git theo dõi; không coi chúng là mã đã có trên nhánh chính hoặc đã phát hành.

| Vị trí | Đã quan sát | Việc cần làm tiếp |
| --- | --- | --- |
| `source/view/i18n.py` | Có `vi`/`en`, mặc định `vi`, `ContextVar`, `t(key)` và `tr(câu tiếng Việt)` | Chuẩn hóa nguồn bản dịch, quy tắc fallback và placeholder |
| `source/main.py` | Middleware đọc query `lang`, cookie `interviewus.lang`, reset context, lưu cookie một năm | Kiểm thử thứ tự ưu tiên, cách ly request và thuộc tính cookie |
| `source/view/pages.py` | Jinja environment có `t`, `tr`, filter `tr` | Dùng chung cơ chế cho mọi renderer và truyền catalog UI an toàn |
| `source/view/templates/base.html` | Có nút VI/EN ở header và trong cài đặt, `html lang` | Đồng bộ trạng thái hai vị trí, hành vi bàn phím và nhãn trợ năng |
| `source/view/static/js/theme.js` | Handler đổi ngôn ngữ ghi cookie/localStorage rồi reload hoặc điều hướng bỏ query `lang` | Tách xử lý ngôn ngữ, tránh reload trước khi bảo toàn dữ liệu |
| `source/view/static/js/i18n.js` | Helper dịch một tập câu VI sang EN; export `window.__I18N__` | Chuyển sang khóa ổn định, phủ chuỗi động và hỗ trợ hai chiều |
| `source/view/static/js/workspace.js` | Có lưu nháp trễ 600 ms, hàng đợi lưu, `flushDraft()` và `beforeunload` | Tích hợp bộ chuyển ngôn ngữ với flush và trạng thái gửi bài |
| `source/view/static/js/api_client.js` | Có mã lỗi máy đọc, thông điệp và recovery action bằng chuỗi | Dịch theo mã lỗi tại lớp trình bày, không sửa mã/ý nghĩa lỗi |
| `source/view/templates/setup.html` | Chọn ngôn ngữ đề và phản hồi hiện chỉ có `vi` | Giữ nguyên; phân biệt rõ với ngôn ngữ giao diện |
| `test/view/test_i18n_and_redesign.py` | Có kiểm tra render VI/EN, cookie và giữ nội dung đề | Bổ sung chiều EN→VI, lưu nháp, chuỗi động, tình huống lỗi |

Các nguy cơ cần kiểm chứng: chuỗi Việt còn trong JS, thông báo động chưa dịch, dữ liệu biểu mẫu mất khi reload, `defaultLabel` giữ ngôn ngữ cũ, và nhiều nguồn lưu locale không đồng nhất. Không kết luận các nguy cơ này đã gây lỗi thực tế nếu chưa tái hiện.

## 4. Thiết kế kỹ thuật được đề xuất

### 4.0. Các quyết định bổ sung sau merge

1. `lang=vi|en`: chỉ locale UI; `question_language=all|vi|en`: bộ lọc đề ở trang kho; `language=vi|en` trong API câu hỏi/khởi tạo phiên: ngôn ngữ nội dung; `language=java|python` trên lộ trình vẫn giữ hợp đồng cũ.
2. Mặc định setup lấy locale UI lúc mở trang để thuận tiện, nhưng người học có thể chọn ngôn ngữ phiên khác trước khi xác nhận. Chuyển UI tại chỗ giữ lựa chọn đang có, không âm thầm đổi select.
3. Bản dịch UI dùng key ngữ nghĩa cho chức năng mới; các phrase cũ được chuyển thành key `phrase.<hash>` ổn định để giữ tương thích. Chưa hứa xóa mọi consumer `tr()` trong một đợt vì các template đang có thay đổi riêng.
4. Bộ chuyển đổi trực tiếp chỉ đụng node UI đã đánh dấu; trang không nhập thì GET cùng URL với locale mới. Form đăng xuất trong shell không làm mọi trang bị phân loại thành trang nhập.
5. Workspace dùng `flushDraft()` và timeout 15 giây: lỗi thì ở lại, không đổi cookie/locale và không tạo bài nộp mới. Khi flush thành công mới cho bypass cảnh báo rời trang.
6. Importer của ứng dụng được chạy idempotent cho default SQLite khi startup để database cũ nhận phần seed mới; injected repository giữ hành vi cũ. Bảo toàn record/version đã lưu và báo conflict thay vì tự ghi đè.
7. Prompt evidence `interpret_answer/v3`, hint `generate_hint/v2` nhận `response_language`; không dùng locale trình duyệt để điều khiển đánh giá. Phản hồi cũ và fixture vẫn giữ nội dung gốc, không hứa dịch lại kết quả lịch sử.
8. Không phát sinh schema/migration mới hoặc endpoint dịch; thêm kiểm tra chặt `language=all|vi|en` trên API kho đề.

### 4.1. Phân tầng MVC-S

| Lớp | Trách nhiệm trong tính năng |
| --- | --- |
| View | Tra bản dịch, định dạng, chuyển UI, trạng thái nút, bảo toàn dữ liệu nhập |
| Controller | Giữ mã lỗi và dữ liệu có cấu trúc; phối hợp renderer khi cần hiển thị lỗi biểu mẫu |
| Service | Giữ nguyên nghiệp vụ, tính điểm, lưu nháp và đánh giá; tái sử dụng dịch vụ hiện có |
| Model | Không đổi schema miền hoặc thêm bảng tùy chọn người dùng trong giai đoạn này |
| Composition root | Bind locale theo request và cấu hình tài nguyên dùng chung |

Không để Service import `source.view.i18n`. Nhãn tiếng Anh không trở thành giá trị enum, ID hoặc điều kiện nghiệp vụ.

### 4.2. Một nguồn dữ liệu bản dịch

Đề xuất tạo hai catalog UTF-8:

```text
source/view/locales/vi.json
source/view/locales/en.json
```

- `i18n.py` giữ interface công khai cần tương thích, đọc catalog bằng thư viện chuẩn và cache sau khi kiểm tra cấu trúc.
- Dùng khóa có namespace: `common.*`, `nav.*`, `settings.*`, `auth.*`, `workspace.*`, `errors.*`, `notifications.*`, `learning_path.*`.
- Jinja dùng `t(key, **params)`; JavaScript dùng `window.__I18N__.t(key, params)`.
- Đưa hai catalog **chỉ chứa chuỗi UI công khai** vào trang bằng JSON được serialize/escape an toàn, để các trang có biểu mẫu đổi ngôn ngữ tại chỗ mà không cần tải mạng.
- Có thể giới hạn catalog theo namespace của trang sau khi ổn định; đợt đầu ưu tiên cơ chế đơn giản và đúng.
- Không trộn đề bài, rubric, bài làm, dữ liệu tài khoản hoặc phản hồi AI vào catalog.
- Giữ `tr()` tạm thời trong quá trình chuyển; không tạo thêm chuỗi mới phụ thuộc đối chiếu nguyên câu. Chỉ xóa compatibility layer sau khi tìm hết consumer và chạy regression.

Ví dụ minh họa hợp đồng, chưa phải file đã tạo:

```json
{
  "common.save": "Lưu",
  "workspace.draft.saving": "Đang lưu bản nháp…",
  "workspace.progress": "Đã trả lời {answered}/{total} câu",
  "errors.provider_timeout": "Đánh giá mất quá nhiều thời gian. Bài đã lưu; bạn có thể thử lại."
}
```

Catalog tiếng Anh phải có cùng tập khóa và cùng tập placeholder. Trạng thái số ít/số nhiều dùng khóa riêng khi ngữ pháp cần, không nối các mẩu câu.

### 4.3. Quy tắc chọn và lưu ngôn ngữ

Thứ tự cố định:

```text
query lang hợp lệ → cookie hợp lệ → vi
```

- Chỉ nhận `vi` và `en`; trim khoảng trắng, chuẩn hóa chữ hoa/thường như hiện tại.
- Query sai không ghi đè cookie hợp lệ. Nếu cả hai không hợp lệ, dùng `vi`.
- Chưa dùng `Accept-Language` để tránh thay đổi mặc định ngoài yêu cầu.
- Cookie `interviewus.lang`: `Path=/`, `SameSite=Lax`, thời hạn một năm; `Secure` trên HTTPS. Cookie này không chứa dữ liệu xác thực.
- Cookie là nơi lưu preference chính. Không dùng localStorage như nguồn locale độc lập; xóa phụ thuộc cũ sau khi rà consumer. Không xóa các key theme hoặc draft.
- Hai tài khoản dùng cùng trình duyệt cùng thấy preference trình duyệt; chưa hứa đồng bộ theo tài khoản.
- Nếu cookie bị chặn: query `lang` vẫn chọn được ngôn ngữ cho request hiện tại. Không tuyên bố đã nhớ lựa chọn khi mở lại trình duyệt; kiểm thử hành vi suy giảm này.
- Server bind/reset locale theo request, không dùng biến toàn cục có thể đổi chéo giữa hai người dùng.

### 4.4. Chuyển ngôn ngữ theo loại màn hình

| Màn hình/trạng thái | Cách chuyển đã chọn |
| --- | --- |
| Trang đọc, không có dữ liệu chưa lưu | Điều hướng GET cùng URL, đặt `lang` đích, giữ query khác và hash |
| Workspace có bản nháp | Khóa tương tác sửa/gửi trong thời gian ngắn, flush bản mới nhất lên server, chỉ điều hướng sau khi lưu thành công |
| Workspace đang gửi bài hoặc chưa rõ kết quả gửi | Không điều hướng; thông báo chờ xử lý. Sau khi trạng thái rõ, người dùng bấm đổi lại |
| Auth, hồ sơ, thiết lập phiên, JD, hoặc trang khác có form chưa lưu | Dịch UI tại chỗ bằng catalog và adapter của trang; không reload, không thay `.value` |
| Trang đang POST hoặc xác nhận giao dịch | Tạm vô hiệu hóa đổi ngôn ngữ, giải thích bằng trạng thái có thể đọc được |
| Trang có kết quả/polling | Đọc lại kết quả đã lưu sau điều hướng hoặc tiếp tục render tại chỗ theo adapter; không gửi lại yêu cầu đánh giá |

Mỗi trang khai báo rõ chiến lược `reload`, `in-place` hoặc `guarded-reload`. Trang có nội dung nhập chưa được kiểm kê xong mặc định không cho reload tự do.

Với chiến lược tại chỗ, cả nhãn ban đầu lẫn chuỗi được tạo ở lần tương tác tiếp theo phải đổi đúng. Không chỉ thay `html lang` rồi giữ nguyên nội dung.

### 4.5. Giao ước DOM và JavaScript

- Đánh dấu **chính xác node UI** cần dịch bằng `data-i18n`; thuộc tính dùng danh sách cho phép như `placeholder`, `title`, `aria-label`.
- Chỉ đặt `textContent` trên node văn bản dành riêng; không thay toàn bộ button có icon hoặc vùng chứa input.
- Không duyệt và dịch mọi text node, không dùng MutationObserver để dịch tùy tiện và không dịch `input.value`.
- Giao diện dùng khóa và tham số, không ghép chuỗi kiểu `count + ' câu hỏi'`.
- API đề xuất: `t(key, params)`, `getLocale()`, `requestLocaleChange(nextLocale)`, đăng ký guard trước đổi, và sự kiện `ui:locale-changed` sau đổi tại chỗ.
- Adapter của trang render lại trạng thái hiện tại từ dữ liệu đang có; không submit, không gọi lại AI, không reset timer hoặc filter.
- Sau đổi tại chỗ: cập nhật `html lang`, title, metadata UI, hai nhóm nút VI/EN, nhãn đang active và URL bằng History API phù hợp.
- `history.replaceState` chỉ đổi locale trên cùng origin; không thay `next` hoặc tạo điều hướng bên ngoài.
- Dùng cùng helper ghi cookie ở client cho chiến lược tại chỗ; lần tải trang kế tiếp server đọc cùng giá trị. Query locale trong URL phải khớp lựa chọn mới.
- Không yêu cầu các tab đang mở tự cập nhật tức thì trong giai đoạn này. Tab khác nhận preference mới ở lần tải tiếp theo nếu không có query ghi đè.

### 4.6. Fallback, dữ liệu động và lỗi

- Thiếu khóa ở locale đích: fallback sang `vi`; thiếu cả hai: development hiển thị khóa và báo lỗi kiểm tra, production dùng thông điệp tổng quát phù hợp nếu là lỗi thao tác.
- Placeholder không hợp lệ hoặc thiếu: kiểm tra catalog phải bắt trước phát hành; không nuốt lỗi bằng cách để lộ `{answered}` cho người học.
- Lỗi catalog nền tảng làm chặn bước build/check phát hành; không phát hành bản trang trống hoặc crash do resource thiếu.
- Tra lỗi bằng `error_code`, HTTP status và field name đã biết; giữ `retryable`, `answer_ref` và recovery behavior hiện tại.
- Với lỗi validation có cấu trúc, ánh xạ loại lỗi và trường sang khóa UI. Không dịch bằng cách so sánh thông điệp tự do của provider.
- Chưa thay payload API. Nếu cần thêm trường mã lỗi mới, cập nhật hợp đồng, fixture và consumer trong thay đổi riêng có kiểm thử tương thích.
- Thông báo hệ thống đã lưu dùng loại sự kiện và metadata có sẵn để dựng nhãn; không ghi đè body lịch sử chỉ để đổi ngôn ngữ. Loại không ánh xạ được giữ nội dung gốc kèm nhãn hệ thống đã dịch.
- Không thêm plural/date library trước khi xác nhận cần thiết; JavaScript có thể dùng `Intl` với locale rõ ràng. Giữ nguyên timezone nghiệp vụ và timestamp gốc.

## 5. Trình tự triển khai chi tiết

Mỗi bước có đầu ra và điều kiện hoàn tất. ID `L01–L10` là mã công việc của tài liệu này, chưa phải task ID đã được đưa vào backlog chính thức. Khi giao sprint, ánh xạ sang ID thật trong `TASK_BREAKDOWN.md`.

### Bước L01 — Chụp hiện trạng và kiểm kê

**Thực hiện**

1. Đọc đặc tả mới nhất, AGENTS và roadmap hiện có; xác nhận phạm vi chỉ ngôn ngữ UI.
2. Đọc `git status --short`, xác định file đang có thay đổi; không reset, restore hoặc stage toàn bộ workspace.
3. Kiểm kê template, Python renderer và toàn bộ JS tạo thông báo. Không chỉ tìm các câu có dấu vì có chuỗi tiếng Anh hardcode.
4. Lập bảng cho mỗi chuỗi: trang/file, trạng thái, loại UI hay nội dung, khóa mới, VI, EN, tham số, reviewer.
5. Ghi strategy cho mỗi trang và mọi vùng nhập: reload, in-place, guarded-reload.
6. Chạy bộ kiểm thử hiện có để ghi baseline; tách lỗi có sẵn khỏi regression sau thay đổi.

**Đầu ra:** ma trận chuỗi và trang; baseline có lệnh, kết quả, giới hạn môi trường.

**Hoàn tất khi:** không còn trang/form chưa phân loại; xác định rõ dữ liệu tuyệt đối không qua dịch.

### Bước L02 — Chốt hợp đồng locale và catalog

**Phụ thuộc:** L01.

1. Ghi quy tắc query/cookie/default, fallback, placeholder và chiến lược chuyển đổi theo mục 4.
2. Lập glossary ngắn: Phiên → Session; Bản nháp → Draft; Bằng chứng → Evidence; Chưa đủ căn cứ → Insufficient evidence; Thử lại → Retry.
3. Tạo `locales/vi.json` và `locales/en.json`, chuyển các khóa hiện có mà không đổi ý nghĩa.
4. Định nghĩa các khóa số ít/số nhiều cần dùng và cách format ngày/số.
5. Viết kiểm tra tập khóa, placeholder, JSON lỗi, duplicate key và giá trị rỗng. Parser phải phát hiện duplicate key thay vì âm thầm giữ giá trị cuối.
6. Định nghĩa rõ phần compatibility cho `tr()` và `window.__I18N__` để chuyển dần.

**Đầu ra:** catalog, glossary và kiểm tra chất lượng catalog.

**Hoàn tất khi:** hai catalog cùng khóa/placeholder, loader ổn định và các key cũ dùng `t()` vẫn hoạt động.

### Bước L03 — Hoàn thiện render phía server

**Phụ thuộc:** L02.

1. Refactor `i18n.py` để đọc catalog, giữ `normalize_lang`, context bind/reset và API tương thích.
2. Rà middleware ở `main.py`; giữ ưu tiên đã chốt và không ghi cookie cho query sai.
3. Bảo đảm locale được reset cả khi handler lỗi; kiểm thử nhiều request khác locale chạy xen kẽ.
4. Tập trung tích hợp Jinja tại environment chung; kiểm tra các renderer auth, notification, learning pages không bỏ qua environment này.
5. Serialize catalog UI bằng cơ chế an toàn của template; không nội suy JSON thô vào script thực thi.
6. Xác nhận response có dữ liệu riêng tư giữ chính sách cache hiện tại. Nếu có cache HTML công khai, khóa cache phải phân biệt locale hoặc tắt cache cho HTML đó; không sửa cache của static assets tùy tiện.
7. Xác nhận tài nguyên JSON được đóng gói khi chạy theo cách triển khai thực tế của dự án; kiểm thử resource thiếu cho loader.

**Đầu ra:** render server có locale nhất quán; bootstrap catalog cho JS.

**Hoàn tất khi:** request VI/EN độc lập, cookie đúng và server không làm thay đổi dữ liệu miền.

### Bước L04 — Xây bộ điều phối chuyển ngôn ngữ dùng chung

**Phụ thuộc:** L03.

1. Chuyển phần xử lý `data-lang-mode` từ `theme.js` sang `i18n.js`; giữ theme chạy như hiện tại.
2. Đọc bootstrap catalog, expose API đã nêu tại mục 4.5; đăng ký listener đúng một lần.
3. Nếu chọn lại locale hiện tại, không reload, không ghi lại dữ liệu và không phát sinh request nghiệp vụ.
4. Thực hiện guard trước khi đổi URL/cookie hoặc báo thành công; guard từ chối thì giữ locale hiện tại.
5. Với reload: tạo URL từ URL hiện tại, `searchParams.set('lang', nextLocale)`, giữ filter/hash và điều hướng GET cùng origin.
6. Với in-place: cập nhật đúng các node/attribute đã đánh dấu, callback render động, title, `html lang`, preference và URL; giữ focus ở control hợp lý.
7. Đồng bộ nút header và cài đặt: `aria-pressed`, lớp active và nhãn hành động.
8. Khóa nhấp lặp khi đang xử lý. Nếu lỗi, mở khóa và cung cấp hành động thử lại rõ ràng.
9. Xử lý storage/cookie bị chặn mà không ném exception. Fallback link query chỉ dùng trên trang an toàn để điều hướng.

**Đầu ra:** một luồng chuyển locale dùng chung, không còn handler VI/EN trùng trong theme.

**Hoàn tất khi:** VI→EN→VI hoạt động trên trang đọc và trang có adapter tại chỗ, không tạo thêm lịch sử điều hướng ngoài thiết kế.

### Bước L05 — Bảo toàn workspace và biểu mẫu

**Phụ thuộc:** L04. Đây là bước chặn trước khi mở tính năng trên luồng làm bài.

**Workspace**

1. Đăng ký guard dùng chính `flushDraft()` và hàng đợi `saveChain` hiện có; không tạo API lưu nháp song song.
2. Khi người dùng bấm đổi: khóa editor và nút gửi, snapshot nội dung mới nhất, dừng debounce, flush và chờ server xác nhận.
3. Chỉ cho điều hướng khi bản đã xác nhận khớp snapshot; nếu còn tác vụ có thể thay nội dung, xử lý xong trước hoặc hủy chuyển.
4. Không dùng riêng việc ghi localStorage như bằng chứng bản nháp đã lưu trên server.
5. Nếu flush timeout, mất mạng, hết hạn đăng nhập hoặc bị từ chối: ở lại trang, giữ nội dung, phục hồi editor và hướng dẫn thử lại/sao chép bài.
6. Chỉ bypass `beforeunload` cho đúng lần điều hướng đã được guard chấp thuận; không đặt cờ rời trang vĩnh viễn khi lưu lỗi.
7. Nếu đang submit hoặc trạng thái gửi chưa rõ: ngăn đổi, không gọi lại submit; dùng cơ chế kiểm tra/phục hồi có sẵn.
8. Sau tải lại, hiển thị đúng session, question, bản nháp và tiến độ; không tạo answer/revision/evaluation mới vì đổi locale.
9. Với bài đã nộp: không ghi đè bản nộp, không unlock editor và không tính điểm lại.

**Auth, hồ sơ, thiết lập, JD và form khác**

1. Dùng chiến lược in-place, giữ nguyên DOM input, `.value`, selection, checkbox và dữ liệu file nếu có.
2. Dịch nhãn, mô tả, lỗi và trạng thái nút; không render lại toàn form bằng `innerHTML`.
3. Không lưu password, JD hoặc thông tin cá nhân vào storage chỉ để phục vụ đổi locale.
4. Với password đang hiện/ẩn, dịch cả aria-label theo trạng thái hiện tại; không reset type của input.
5. Với nút đang loading hoặc lỗi validation, render theo trạng thái hiện tại; bỏ logic giữ `defaultLabel` bằng chuỗi ngôn ngữ cũ.
6. Trang có form đang POST khóa chuyển locale tới khi biết kết quả; tránh race giữa cập nhật UI và redirect.
7. Nếu JavaScript tắt: không hứa giữ form qua điều hướng; hiển thị hướng dẫn lưu/hoàn thành form trước và chỉ cung cấp fallback an toàn. Không bổ sung lưu mật khẩu để vượt giới hạn này.

**Đầu ra:** guard và adapter bảo toàn dữ liệu, có kiểm thử lỗi và nhấp lặp.

**Hoàn tất khi:** không mất nội dung khi đổi locale thành công hoặc thất bại; request nghiệp vụ không bị nhân đôi.

### Bước L06 — Chuyển template theo từng nhóm trang

**Phụ thuộc:** L04; trang nhập cần L05.

Làm theo thứ tự để dễ kiểm tra và giới hạn diff:

| Đợt | Template/nhóm trang | Nội dung cần bao phủ |
| --- | --- | --- |
| A | `base.html`, `partials/page_meta.html`, `welcome.html` | Shell, cài đặt, điều hướng, meta và footer |
| B | `auth.html`, `account.html`, `setup.html`, `interview_intro.html` | Form, lỗi, hướng dẫn, phân biệt ngôn ngữ UI với ngôn ngữ đề |
| C | `question_bank.html`, `notifications.html` | Filter, modal, trạng thái rỗng, đếm và thông báo hệ thống |
| D | `workspace.html`, `answer_review.html`, `summary.html` | Lưu/đánh giá, retry, nhãn tiêu chí và evidence, tổng kết |
| E | `history.html`, `partials/session_history.html`, `profile.html`, `dashboard.html` | Lịch sử, tiến độ, ngày giờ, biểu đồ và chú giải |
| F | `learning_path.html`, `jd_analysis.html`, `decision_replay.html`, `exercise.html` | Điều khiển của các trang đang có; không mở thêm tính năng cũ |

Trong mỗi đợt:

1. Thay chuỗi UI bằng key và đánh dấu node cần in-place.
2. Giữ `name`, `value` enum, action URL, ID và data attribute mà consumer đang dùng.
3. Kiểm tra block nội dung gốc không đi qua `t`/`tr` hoặc DOM dịch tự động.
4. Dịch đầy đủ label, title, placeholder, aria và văn bản trạng thái.
5. Mở cả hai locale; xác nhận filter không thay dữ liệu truy vấn và nhãn dài không bị cắt.

**Đầu ra:** template có khóa nhất quán và phạm vi dịch rõ.

**Hoàn tất khi:** từng nhóm có bằng chứng VI/EN, kể cả loading/empty/error, trước khi chuyển nhóm tiếp theo.

### Bước L07 — Chuyển chuỗi JavaScript và lỗi API

**Phụ thuộc:** L02–L05; thực hiện song hành theo nhóm trang của L06, không cần thêm agent.

1. Rà `auth.js`, `workspace.js`, `summary.js`, `dashboard.js`, `notifications.js`, `question_bank.js`, `learning_path.js`, `interview_hub.js`, `replay.js`, `exercise.js`, `evidence.js`, `activity.js`, `api_client.js` và helper có chuỗi UI.
2. Thay chuỗi hardcode và nhánh `isEn ? ... : ...` bằng key phù hợp; chỉ giữ nhánh locale khi phục vụ format cần thiết.
3. Lưu trạng thái bằng code/enum và params, không lấy chữ đang hiển thị làm dữ liệu nghiệp vụ.
4. Callback async tra locale hiện tại lúc render; nếu đổi ngôn ngữ trong lúc chờ response, kết quả không quay lại ngôn ngữ cũ.
5. Trang đổi tại chỗ đăng ký render lại trạng thái đang hiển thị, không tạo lại request hoặc timer.
6. Ánh xạ toàn bộ mã lỗi đang expose; lỗi không biết dùng thông điệp tổng quát đã dịch, không lộ stack trace/provider response.
7. Giữ dữ liệu và behavior retry: hệ thống lỗi vẫn là lỗi xử lý, không thành điểm 0 hoặc nhận xét người học sai.
8. Thông báo chỉ nói “bài đã lưu” khi có xác nhận lưu hoặc `answer_id` hợp lệ trong luồng hiện tại.
9. Cập nhật tên nhãn, số lượng, thời gian tương đối và thuộc tính accessibility ở các node tạo động.
10. Tìm hết consumer rồi thu hẹp/xóa các bảng phrase cũ; không xóa compatibility trước khi mọi trang chuyển xong.

**Đầu ra:** chuỗi động và lỗi theo locale, cùng cơ chế với server.

**Hoàn tất khi:** thao tác sau khi đổi ngôn ngữ vẫn hiển thị locale mới; không còn phụ thuộc dịch phrase mới thêm.

### Bước L08 — Kiểm thử tự động và hồi quy

**Phụ thuộc:** L03–L07.

1. Thực hiện ma trận mục 8 bằng fixture/mocks, không gọi provider thật hoặc dùng dữ liệu cá nhân.
2. Mở rộng bài test hiện có trước khi thêm file mới nếu cùng phạm vi; không viết lại test chỉ để khớp markup mới.
3. Thêm test catalog, JS coordinator, guard/adapter và test render tích hợp.
4. Chạy nhóm test liên quan, sửa regression; sau đó chạy suite Python và JS hiện có.
5. Phân biệt lỗi môi trường, lỗi baseline và lỗi do thay đổi; ghi command và kết quả thật.

**Đầu ra:** báo cáo test và danh sách lỗi còn lại, nếu có.

**Hoàn tất khi:** mọi tiêu chí bắt buộc có test/bằng chứng; không còn lỗi mất dữ liệu hoặc gọi trùng nghiệp vụ.

### Bước L09 — Kiểm tra trực tiếp trên trình duyệt

**Phụ thuộc:** L08 đạt.

1. Chạy walkthrough mục 9 ở cả VI và EN, desktop và mobile.
2. Dùng bàn phím đổi locale trên header và cài đặt; kiểm tra focus và nhãn trạng thái.
3. Thử mạng chậm, offline, lỗi lưu, cookie bị chặn và query không hợp lệ.
4. Chụp bằng chứng các màn hình chính và ghi lỗi có bước tái hiện; không chụp dữ liệu cá nhân thật.
5. Sửa lỗi layout bằng CSS hiện có; không redesign toàn ứng dụng trong công việc này.

**Đầu ra:** checklist nghiệm thu, ảnh và kết quả từng tình huống.

**Hoàn tất khi:** không tràn ngang, không cắt nút quan trọng, không mất dữ liệu, không lẫn ngôn ngữ UI ngoài ngoại lệ đã ghi.

### Bước L10 — Hoàn tất tài liệu và bàn giao

**Phụ thuộc:** L09 đạt.

1. Ghi hướng dẫn thêm key/bản dịch và kiểm tra placeholder vào README hoặc tài liệu i18n riêng.
2. Cập nhật đoạn ngôn ngữ UI của đặc tả/scope theo yêu cầu đã được xác nhận; giữ rõ nội dung đề hiện vẫn tiếng Việt.
3. Cập nhật roadmap cũ bằng link tới kết quả thực tế; không đánh dấu việc chưa làm là hoàn thành.
4. Tổng hợp file thay đổi, test, rủi ro, ngoại lệ và cách rollback.
5. Chỉ stage các thay đổi thuộc tính năng đã kiểm tra; bảo toàn phần việc khác đang có trong workspace.
6. Tạo commit/PR theo quy tắc task ID thật khi được giao phạm vi đó. Kế hoạch này không tự yêu cầu push hoặc deploy.

**Đầu ra:** tính năng review được và bằng chứng nghiệm thu đầy đủ.

**Hoàn tất khi:** toàn bộ checklist mục 10 đạt hoặc ngoại lệ được ghi rõ và không vi phạm điều kiện chặn phát hành.

## 6. Bản đồ file dự kiến

Các tên file mới dưới đây là đề xuất, là phạm vi dự kiến; trạng thái file và bằng chứng thực tế xem tài liệu bàn giao.

| File/nhóm | Thay đổi dự kiến |
| --- | --- |
| `source/view/locales/vi.json`, `en.json` — mới | Catalog UI thống nhất |
| `source/view/i18n.py` | Loader, fallback, formatter và compatibility |
| `source/main.py` | Rà middleware, cookie, request isolation; chỉ sửa khi cần |
| `source/view/pages.py` và các page renderer | Tích hợp environment/catalog và nhãn lỗi phía server |
| `source/view/templates/base.html` | Bootstrap JSON, nút chuyển và thuộc tính locale |
| Template/partial thuộc mục L06 | Khóa UI, attribute và node dịch tại chỗ |
| `source/view/static/js/i18n.js` | Coordinator, lookup, cookie helper và event |
| `source/view/static/js/theme.js` | Gỡ handler locale sau khi coordinator tiếp quản |
| `source/view/static/js/workspace.js` | Guard flush, khóa tương tác tạm, xử lý busy/error |
| JS trang/auth/API client | Chuỗi động, mã lỗi và render sau đổi locale |
| CSS của component bị ảnh hưởng | Sửa overflow, wrapping, focus cần thiết |
| `test/view/test_i18n_and_redesign.py` | Mở rộng kiểm tra render và cookie |
| `test/view/test_i18n_catalog.py` — mới | Key parity, placeholder, duplicate key và fallback |
| `test/view/i18n.test.cjs` — mới | Coordinator, DOM, URL, storage và guard |
| Các test workspace/auth/summary hiện có | Hồi quy dữ liệu nhập, submit, retry và tiến độ |
| README và tài liệu phạm vi liên quan | Cách dùng, giới hạn và bằng chứng kiểm tra |

Không dự kiến đổi bảng database, rubric, prompt AI hoặc tạo endpoint dịch.

## 7. Phụ thuộc và cách chia đầu việc

```text
L01 → L02 → L03 → L04 → L05
                    └→ L06 + L07 (theo từng nhóm trang, có guard trước trang nhập)
L05 + L06 + L07 → L08 → L09 → L10
```

Đây là thứ tự giao việc, không yêu cầu chạy agent song song. Người thực hiện và reviewer chưa được chỉ định; nhóm điền tên khi nhận việc.

- Không đổi template sang key mới khi catalog chưa có key tương ứng.
- Không mở chuyển locale trên workspace trước khi guard qua kiểm thử lỗi lưu.
- Không xóa helper cũ trước khi tất cả consumer đã chuyển.
- Không phát hành chỉ vì trang chủ đã có tiếng Anh; phải kiểm tra luồng nhập và phục hồi.

## 8. Ma trận kiểm thử bắt buộc

| ID | Tình huống | Kết quả mong đợi | Cấp kiểm tra |
| --- | --- | --- | --- |
| T01 | Không query, không cookie | Render VI, hai nhóm nút đồng bộ | Python integration |
| T02 | Query EN, cookie VI và ngược lại | Query hợp lệ thắng, preference được lưu | Python integration |
| T03 | Query sai, cookie EN; cả hai sai | Giữ EN trong ca đầu, fallback VI trong ca sau | Python unit/integration |
| T04 | ` EN ` hoặc khác hoa/thường | Chuẩn hóa đúng; input lạ không thành tên tài nguyên | Python unit |
| T05 | Request VI/EN chạy xen kẽ, kể cả handler lỗi | Không rò locale giữa request | Python integration |
| T06 | Cookie trên HTTP/HTTPS | Path, SameSite, tuổi thọ và Secure đúng thiết kế | Python integration |
| T07 | Key thiếu, JSON lỗi, duplicate, params sai | Fallback đúng; catalog lỗi bị check bắt | Catalog/unit |
| T08 | UI param chứa `<script>` hoặc `</script>` | Hiển thị như dữ liệu, không thực thi mã | Render/JS/browser |
| T09 | VI→EN→VI và chọn lại locale hiện tại | Hai chiều đúng; chọn lại không reload/submit | JS/browser |
| T10 | URL có search, category, difficulty, `language=java`, hash | Chỉ locale UI thay đổi, các giá trị khác giữ nguyên | JS/browser |
| T11 | Nhấp đổi nhiều lần trong khi guard chờ | Một thao tác có kiểm soát, không race | JS unit |
| T12 | Nhập workspace rồi đổi trong cửa sổ debounce 600 ms | Flush bản mới nhất; mở lại không mất ký tự | JS/integration/browser |
| T13 | Hàng đợi lưu cũ đang chạy khi đổi locale | Không ghi đè bản mới bằng bản cũ; chỉ rời khi an toàn | JS unit/integration |
| T14 | Lưu nháp lỗi, offline, 401 hoặc timeout | Ở lại, giữ bài, mở khóa editor, có retry | JS/browser |
| T15 | Đang submit hoặc chưa rõ server đã nhận chưa | Không rời trang, không gửi thêm answer | JS/browser |
| T16 | Bài đã nộp hoặc evaluation pending/failed | Không unlock, không gọi AI lại do đổi locale | Integration/browser |
| T17 | Auth có password, profile/setup/JD có dữ liệu chưa lưu | Đổi tại chỗ; input, focus/selection hợp lý và lỗi giữ nguyên nghĩa | JS/browser |
| T18 | Đổi locale khi đang POST form | Control tạm khóa, không tạo submit thứ hai | JS/browser |
| T19 | Callback async trả sau khi locale đã đổi | Chuỗi UI dùng locale mới, dữ liệu gốc giữ nguyên | JS unit |
| T20 | Mọi mã lỗi hiện có và lỗi không biết | Nhãn/recovery đã dịch, không lộ thông tin nội bộ | JS/Python render |
| T21 | Loading, empty, success, validation, retry | Mọi trạng thái UI thuộc phạm vi có VI/EN | Render/JS/browser |
| T22 | Xem đề, rubric, bài làm, evidence, feedback, nguồn | Nội dung/version/offset không bị dịch hoặc sửa | Integration/regression |
| T23 | Học Java/Python khi đổi VI/EN | Track lập trình và kế hoạch không bị đổi | JS/browser |
| T24 | Cookie/localStorage bị chặn | Không crash; query hiện tại vẫn hoạt động, giới hạn nhớ preference được phản ánh đúng | JS/browser |
| T25 | Reload, chuyển trang, đăng xuất/đăng nhập cùng trình duyệt | Preference theo trình duyệt hoạt động đúng, quyền truy cập giữ nguyên | Browser |
| T26 | Bàn phím, mobile, dark mode, zoom 200% | Đọc/thao tác được, focus thấy rõ, nút không bị cắt | Browser/manual |
| T27 | JavaScript tắt trên trang đọc và trang có form | Fallback có giới hạn rõ; không có lời hứa giữ dữ liệu không thể đáp ứng | Browser/manual |

### 8.1. Lệnh dự kiến khi triển khai

Chạy từ thư mục `Computational_thinking_proj`. Các lệnh dưới đây là kế hoạch kiểm tra, không phải kết quả đã chạy.

```powershell
# Sau khi các file test mới được triển khai.
uv run --locked python -m pytest test/view/test_i18n_catalog.py test/view/test_i18n_and_redesign.py
node --test test/view/i18n.test.cjs test/view/workspace_recovery.test.cjs test/view/notifications.test.cjs

# Hồi quy Python của dự án.
uv run --locked python -m pytest

# Hồi quy các bài Node hiện có; không giả định shell mở rộng glob.
$viewTestFiles = @(Get-ChildItem -LiteralPath test/view -Filter '*.test.cjs' -File | Select-Object -ExpandProperty FullName)
node --test @viewTestFiles

# Kiểm tra diff trong phạm vi công việc trước bàn giao.
git diff --check
```

Nếu uv/Node hoặc loopback Windows chưa dùng được, ghi chính xác lỗi và phần chưa kiểm chứng. Không ghi “đã pass” chỉ từ việc đọc source test. Các test browser cần kiểm tra DOM và request thật; không thay bằng assertion chỉ tìm câu trong source JS.

## 9. Walkthrough nghiệm thu trên trình duyệt

1. Mở trang chủ mới, xác nhận VI mặc định và đổi EN bằng header.
2. Sang kho câu hỏi, áp dụng search/filter, mở chi tiết; nhãn tiếng Anh nhưng nội dung đề giữ nguyên.
3. Đổi lại VI từ cài đặt; kiểm tra filter, URL và hai nhóm nút đồng bộ.
4. Mở đăng nhập/đăng ký, nhập dữ liệu tổng hợp gồm password; đổi locale tại chỗ, kiểm tra hiện/ẩn password và validation.
5. Mở setup; thay mục tiêu nhưng chưa tạo phiên; đổi locale, xác nhận lựa chọn còn nguyên và ngôn ngữ đề vẫn VI.
6. Tạo phiên fixture hợp lệ, nhập bài có dấu và ký tự đặc biệt; đổi trước khi debounce chạy, kiểm tra dữ liệu phục hồi nguyên văn.
7. Bật offline, sửa bài rồi đổi locale; xác nhận không rời trang và có thể tiếp tục sửa. Online lại, thử lưu/chuyển thành công.
8. Gửi bài, thử đổi trong lúc gửi; kiểm tra không tạo answer hoặc evaluation trùng.
9. Xem tiến độ, pending/error/retry và tổng kết trong hai locale; đối chiếu ID, điểm, null và evidence trước/sau.
10. Mở notification, dashboard, profile, history và lộ trình; thao tác tạo dữ liệu động rồi đổi lại ngôn ngữ.
11. Kiểm tra form profile/JD chưa lưu, track Java/Python, selection và focus.
12. Lặp các thao tác chính ở viewport mobile khoảng 375–390 px, desktop khoảng 1366 px, sáng/tối và zoom 200%.

Mỗi bước ghi **Pass / Fail / Chưa chạy**, môi trường, ảnh hoặc test liên quan và issue nếu có. Những trang cần đăng nhập phải dùng tài khoản thử nghiệm, không bỏ qua quyền truy cập để nghiệm thu.

## 10. Definition of Done và điều kiện chặn phát hành

- [ ] Có đủ bản VI/EN cho các key thuộc phạm vi, placeholder khớp và không có duplicate key.
- [ ] Đổi hai chiều hoạt động ở header và cài đặt; chọn lại locale hiện tại không có tác dụng phụ.
- [ ] Query/cookie/default và hành vi khi storage bị chặn được kiểm tra.
- [ ] UI server và JS dùng cùng catalog, không lệch ngôn ngữ ở callback sau chuyển đổi.
- [ ] Mọi trang/form đã có chiến lược chuyển đổi và adapter/guard tương ứng.
- [ ] Không mất bản nháp khi debounce, save queue, lỗi mạng hoặc hết hạn đăng nhập.
- [ ] Password và dữ liệu riêng không được đưa vào catalog, URL, log hoặc storage mới.
- [ ] Không đổi đề, rubric, bài làm, evidence, điểm, version hoặc ngôn ngữ phiên.
- [ ] Không phát sinh submit, answer, phiên, đánh giá hoặc lời gọi AI do riêng thao tác đổi locale.
- [ ] Các trạng thái loading/empty/error/success/retry có đúng bản dịch.
- [ ] Bàn phím, focus, mobile, zoom và dark mode đã được xem trên trình duyệt.
- [ ] Nhóm test liên quan và regression có kết quả thực; lỗi baseline được phân biệt.
- [ ] Tài liệu hướng dẫn, bằng chứng, file thay đổi và giới hạn được bàn giao.
- [ ] Thay đổi ngoài tính năng trong workspace được bảo toàn.

**Chặn phát hành nếu:** mất/ghi đè bài hoặc form, submit trùng, lệch quyền truy cập, lỗi rò locale giữa request, XSS do render bản dịch, hoặc nội dung học thuật bị dịch/sửa làm sai evidence. Thiếu bản dịch của thao tác chính hoặc không dùng được control trên mobile cũng phải sửa trước khi nghiệm thu.

## 11. Ước lượng và mốc bàn giao

Ước lượng ban đầu 3–5 ngày chỉ là sơ bộ. Với yêu cầu phủ toàn bộ UI và bảo toàn cả biểu mẫu đang nhập, dùng ngân sách kế hoạch **4–6 ngày công**, sau L01 cần cập nhật theo số chuỗi và độ phức tạp adapter. Chưa phải cam kết ngày phát hành.

| Nhóm việc | Ước lượng |
| --- | --- |
| L01: hiện trạng, kiểm kê, baseline | 3–4 giờ |
| L02–L03: catalog và render server | 5–7 giờ |
| L04: coordinator chung | 4–6 giờ |
| L05: guard và form adapters | 6–8 giờ |
| L06–L07: template, JS, lỗi và nội dung động | 7–11 giờ |
| L08–L10: test, browser, sửa lỗi và bàn giao | 7–12 giờ |
| **Tổng dự kiến** | **32–48 giờ** |

Mốc kiểm tra:

- **M1:** L01–L03 đạt — hợp đồng, catalog và server render ổn định.
- **M2:** L04–L05 đạt — chuyển locale an toàn, ưu tiên workspace và auth.
- **M3:** L06–L07 đạt — toàn bộ trang/trạng thái trong phạm vi được bao phủ.
- **M4:** L08–L10 đạt — đủ bằng chứng nghiệm thu và tài liệu bàn giao.

Nếu khối lượng vượt 48 giờ, báo phần phát sinh từ kiểm kê; không âm thầm bỏ guard, form hoặc kiểm tra lỗi để giữ ước lượng cũ.

## 12. Rủi ro và phương án xử lý

| Rủi ro | Xử lý cụ thể |
| --- | --- |
| Reload trước khi nháp được xác nhận | Guard dùng hàng đợi lưu có sẵn, khóa sửa ngắn hạn, chặn điều hướng khi lỗi |
| Form bị dựng lại và mất password/JD | Dịch node UI tại chỗ, không replace form hoặc lưu bí mật để phục hồi |
| Phrase mapping bỏ sót chuỗi động | Chuyển sang khóa, kiểm kê từng trạng thái và test callback sau đổi locale |
| Hai nguồn locale không nhất quán | Cookie preference chính, query ghi đè rõ, bỏ phụ thuộc localStorage locale |
| Cookie bị chặn | Dùng query cho request hiện tại, mô tả giới hạn nhớ lựa chọn |
| Dịch sai thuật ngữ hoặc ý nghĩa lỗi | Glossary và review kỹ thuật; kiểm tra cả VI→EN và EN→VI |
| Catalog đưa nội dung riêng xuống client | Chỉ chứa UI công khai; test không có bài làm/rubric ẩn/tài khoản |
| Thay text làm mất icon/listener | Đặt node văn bản riêng, không dùng innerHTML thay component |
| Nhãn dài làm tràn | Cho wrap/co giãn, kiểm tra mobile/zoom thay vì rút mất nghĩa |
| Phần locale lỗi ảnh hưởng theme | Tách trách nhiệm JS, hồi quy light/dark và control cài đặt |
| Mã đang sửa song song trong workspace | Diff scoped, không reset/stage toàn bộ, đối chiếu trước tích hợp |

### 12.1. Rollback

1. Phát hành catalog và mã consumer trong cùng đơn vị triển khai để tránh lệch version.
2. Nếu có regression nghiêm trọng, đưa bản ứng dụng về snapshot/release đã được xác nhận trước tính năng; không rollback bằng cách restore toàn workspace đang có việc khác.
3. Không rollback hoặc xóa database bài làm vì thay đổi này không có migration.
4. Giữ cookie `vi`/`en` tương thích với cơ chế cũ; không xóa nháp hoặc tài khoản để phục hồi giao diện.
5. Nếu lỗi chỉ nằm ở chuỗi dịch, sửa catalog và chạy kiểm tra catalog cùng test trang liên quan; không gọi AI để tạo lại feedback.
6. Trước khi bật lại, tái hiện và kiểm thử ca gây lỗi, đặc biệt guard/lưu bài.

## 13. Đối chiếu R1–R8 và tư duy tính toán

| Chuẩn | Áp dụng trong kế hoạch |
| --- | --- |
| R1 | Chỉ mở rộng ngôn ngữ UI; không thêm đánh giá ngoài phạm vi |
| R2 | Điểm và quy tắc rubric giữ nguyên; không LLM chấm hoặc dịch để chấm lại |
| R3 | Giữ nguyên nguồn/version nội dung; nội dung song ngữ tương lai cần provenance riêng |
| R4 | Vai trò AI hiện có giữ nguyên; đổi locale không tạo thêm tác vụ AI |
| R5 | Giữ Clarification trước phiên, giữ bài trước đánh giá; lỗi lưu/đánh giá có retry |
| R6 | UI hai ngôn ngữ nhất quán, đầy đủ trạng thái và điều khiển có thể tiếp cận |
| R7 | Validate locale, escape catalog/params, không lộ bài hoặc dữ liệu riêng |
| R8 | Kiểm tra tương đương hành vi VI/EN; giữ taxonomy và câu đồng cấu gốc; không tuyên bố hoàn thành bias audit nội dung từ việc dịch UI |

- **Phân rã:** tách catalog, locale request, điều phối UI, bảo toàn input và kiểm chứng.
- **Nhận diện mẫu:** các trang dùng chung loading/error/retry, bộ nút VI/EN và format số/ngày.
- **Trừu tượng hóa:** `locale`, key, params và strategy thay cho từng câu hardcode; tách UI khỏi dữ liệu miền.
- **Thiết kế thuật toán:** ưu tiên query/cookie/default; guard → xác nhận dữ liệu → chuyển locale; fallback tất định và render theo state.

## 14. Phần còn tách riêng sau tích hợp ngân hàng EN

Đợt này mở lựa chọn đề EN dựa trên 40 câu EN và blueprint đã merge, đồng thời hướng dẫn provider sinh nhận xét/gợi ý theo ngôn ngữ câu hỏi. Không đánh đồng việc này với hoàn tất đánh giá chất lượng song ngữ.

Các phần chưa mở rộng:

1. Biên soạn bản EN cho tám câu gốc chỉ có VI hoặc tạo thêm cặp câu tương đương: cần nguồn, giấy phép, version và review độc lập.
2. Thêm quan hệ cặp bản dịch chính thức trong model thay vì suy đoán bằng ID. Nếu cần đổi đề giữa phiên phải thiết kế riêng việc giữ phiên/bài nộp/evidence.
3. Dịch lại feedback lịch sử hoặc thêm chế độ xem bản dịch: phải giữ riêng bản gốc, không dùng offset bản dịch thay offset bài làm.
4. Benchmark bằng câu trả lời VI/EN tương đương theo chủ đề và cấp độ; đối chiếu evidence, điểm tất định, taxonomy bốn tầng lỗi và ghi vòng cải tiến theo R8.
5. Decision Replay/adaptive follow-up có prompt riêng vẫn cần đánh giá ngôn ngữ riêng trước khi tuyên bố toàn bộ nội dung AI là song ngữ. Không phát sinh lời gọi AI mới chỉ vì đổi giao diện.

## 15. Hồ sơ bàn giao cần có khi thực hiện xong

1. Catalog VI/EN và glossary đã review.
2. Ma trận chuỗi/trang với ngoại lệ nội dung gốc được đánh dấu.
3. Danh sách file thay đổi và quyết định hợp đồng.
4. Kết quả test thực tế, walkthrough và bằng chứng bảo toàn bản nháp/form.
5. Hướng dẫn thêm khóa mới, cập nhật bản dịch và kiểm tra chất lượng.
6. Lỗi/giới hạn còn lại, release snapshot và hướng dẫn rollback.

**Khi tiếp tục công việc:** đối chiếu tài liệu bàn giao và checklist, chạy nhóm kiểm tra liên quan sau thay đổi; không thực hiện lại merge hoặc ghi đè các chỉnh sửa khác.
