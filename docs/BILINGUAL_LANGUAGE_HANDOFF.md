# Bàn giao tích hợp question bank và chuyển ngôn ngữ Việt/Anh

> **Cập nhật yêu cầu mới nhất ngày 04/12/2026:** Phạm vi ngôn ngữ đã mở rộng sang toàn bộ nội dung ứng dụng, kho đề đi theo locale hệ thống và xem lại phiên cũ. Các giới hạn “chỉ đổi UI” hoặc “giữ nguyên ngôn ngữ nội dung hiển thị” bên dưới đã được thay thế bởi [FULL_LANGUAGE_LOCALIZATION_PLAN.md](FULL_LANGUAGE_LOCALIZATION_PLAN.md). Tài liệu này chỉ giữ làm lịch sử triển khai/kiểm thử của phạm vi trước.


Ngày: **04/12/2026**. Phạm vi: triển khai trong checkout hiện tại; chưa push hoặc deploy.

## 1. Kết quả tích hợp Git

- Nhánh đích: `Demo-29-11-2026`.
- Đã fetch `origin/feat/bilingual-question-bank-88`, merge fast-forward từ `134feeb` tới `fe7844f`.
- Seed có **88 câu: 48 VI, 40 EN**, cùng blueprint phiên EN.
- Các thay đổi chưa commit được cất tạm, khôi phục và giữ lại. Đã xử lý ba file giao nhau: CSS, JS và template question bank, kết hợp filter/badge mới với giao diện đang chỉnh.
- Bản stash phục hồi vẫn được giữ: `0c8a6dafe68de8ec32e499ab5e7c31f726712b83` (`codex-pre-bilingual-merge-20261204`). Không tự pop/drop bản này trong quá trình bàn giao.
- Index đã được đưa về nội dung staged gốc sau giải quyết xung đột; không stage toàn bộ chỉnh sửa của người dùng.
- Mã triển khai ngôn ngữ và tài liệu cập nhật vẫn là thay đổi trong working tree để review.

## 2. Hành vi đã triển khai

### 2.1. Ba lựa chọn ngôn ngữ độc lập

| Lựa chọn | Giao ước | Tác dụng |
| --- | --- | --- |
| Giao diện VI/EN | Query `lang`, cookie `interviewus.lang` | Đổi chữ UI và nhớ lựa chọn theo trình duyệt |
| Ngôn ngữ đề ở kho | Query trang `question_language`; API `language=all|vi|en` | Lọc đề gốc theo VI/EN, không đổi UI |
| Ngôn ngữ phiên | Payload `POST /api/sessions.language` | Chọn blueprint trước phiên, giữ cố định sau khi tạo |
| Công nghệ lộ trình | Query `language=java|python` trên trang lộ trình | Giữ nguyên lựa chọn Java/Python, không bị nút VI/EN đổi |

Setup gợi ý ngôn ngữ UI ở lần mở trang đầu; người học có thể chọn ngôn ngữ phiên khác. Chuyển UI tại chỗ không sửa lựa chọn đó hoặc `Session.language` đã lưu.

### 2.2. Chuyển UI và bảo toàn dữ liệu

- Trang không có form nhập điều hướng GET cùng trang với `lang` mới; giữ bộ lọc và hash.
- Trang đăng nhập/đăng ký có nút VI/EN riêng. Các form auth, hồ sơ, setup, JD và lộ trình đổi nhãn tại chỗ, giữ nguyên input DOM/value.
- Các node/thuộc tính UI được đánh dấu rõ bằng `data-i18n*`; không dịch bằng cách quét mọi text node, không thay form bằng `innerHTML`.
- Workspace đăng ký guard với `flushDraft()`: khóa editor/gửi bài tạm thời, dừng debounce, chờ hàng đợi và lưu nội dung mới nhất. Timeout 15 giây hoặc lỗi thì ở lại trang và mở khóa.
- Chỉ bỏ qua cảnh báo rời trang khi guard đã thành công. Thao tác đang submit hoặc chưa xác định được kết quả gửi sẽ chặn chuyển locale.
- Hai nhóm nút header/cài đặt đồng bộ trạng thái; cập nhật title, metadata UI, nhãn trợ năng và thông điệp validation trong luồng tại chỗ.
- Đổi ngôn ngữ không tạo answer, phiên, revision, evaluation hoặc lời gọi AI mới.
- Cookie bị chặn không làm crash. Query vẫn áp dụng cho URL hiện tại; không hứa nhớ preference qua lần mở trình duyệt khi cookie không lưu được.

### 2.3. Catalog và lỗi

- Catalog chuẩn: `source/view/locales/vi.json` và `en.json`; cùng key và placeholder.
- Loader chặn duplicate key, JSON lỗi, giá trị rỗng, key hoặc placeholder không khớp.
- Key ngữ nghĩa dùng cho hành vi mới. Key `phrase.*` và `tr()` giữ tương thích UI cũ; chưa xóa hết phrase consumer.
- Bootstrap JSON chỉ chứa nhãn UI công khai, serialize bằng `tojson`; nội dung bài làm, rubric ẩn và tài khoản không nằm trong catalog.
- API vẫn giữ mã và shape lỗi. View dịch theo mã máy đọc, giữ `retryable` và reference; unknown error có fallback.
- Không hiển thị khẳng định “bài đã lưu” chỉ dựa trên một request lỗi không có answer reference.
- Các lỗi auth phổ biến được dịch; thông điệp validation tự do chưa ánh xạ dùng fallback tiếng Anh an toàn. Bản tiếng Việt có thể giữ giải thích gốc.

### 2.4. Nội dung câu hỏi và AI

- Preview, đề, rubric, gợi ý đã lưu, bài làm và quote giữ nguyên nội dung/version của record được chọn. Nút VI/EN không chọn một đề khác để thay thế.
- Prompt trích bằng chứng tăng lên `interpret_answer/v3`; prompt hint tăng lên `generate_hint/v2`.
- Builder gửi `response_language` dựa trên `Question.language`, không dựa trên cookie hoặc chỉ thị trong bài làm. Policy yêu cầu provider viết giải thích/gợi ý bằng ngôn ngữ này, giữ quote và offset nguyên văn.
- Công thức điểm và service chấm rubric giữ nguyên. Fixture và phản hồi lịch sử không bị dịch lại.
- Đã kiểm thử builder/policy offline; **chưa chạy provider thật hoặc benchmark công bằng VI/EN**. Decision Replay/adaptive follow-up có prompt riêng, chưa được tuyên bố toàn bộ là nội dung song ngữ.

### 2.5. Database cũ

Default SQLite được chạy importer seed idempotent khi startup, nên nhận đề mới dù đã có bộ đề cũ. Injected repository giữ hành vi seed trước đó. Không thêm schema, xóa lịch sử hoặc overwrite nội dung bất biến cùng version; conflict vẫn báo lỗi.

Kiểm thử đã tạo database có nội dung seed trước đó, khởi động ứng dụng hai lần, xác nhận đủ 88 câu và record gốc không đổi. Không thực hiện thử nghiệm này trên database cá nhân đang dùng.

## 3. File chính để review

- [Kế hoạch cập nhật](VI_EN_LANGUAGE_SWITCH_IMPLEMENTATION_PLAN.md): 10 bước, phụ thuộc, 27 tình huống và phạm vi sau merge.
- [Catalog/locale phía server](../source/view/i18n.py), [VI](../source/view/locales/vi.json), [EN](../source/view/locales/en.json).
- [Bộ điều phối phía client](../source/view/static/js/i18n.js), [guard workspace](../source/view/static/js/workspace.js), [auth](../source/view/static/js/auth.js).
- [Question-bank filter](../source/view/static/js/question_bank.js), [setup template](../source/view/templates/setup.html), [composition root](../source/main.py).
- [Prompt builders](../source/service/prompts/__init__.py), [hợp đồng API bổ sung](api_contract.md).
- [Test Python](../test/view/test_i18n_catalog.py), [test coordinator](../test/view/i18n.test.cjs), [test lưu/phục hồi workspace](../test/view/workspace_recovery.test.cjs).
- [Browser QA script](../scripts/check_bilingual_language.cjs), [kết quả máy đọc](BILINGUAL_LANGUAGE_CHECKS.json).

Các thay đổi UI khác đã có trước công việc này vẫn nằm trong checkout. Không coi toàn bộ `git diff` là thay đổi mới của tính năng ngôn ngữ.

## 4. Bằng chứng kiểm thử

### 4.1. Nhóm tính năng

- **55 test JavaScript qua**, không có lỗi: coordinator, form/URL, guard, API errors và các suite UI hiện có.
- **7 kịch bản browser qua**, không có `pageerror`: lọc bank/UI, auth/password/validation, phiên EN, flush nháp, lỗi mạng, lộ trình, keyboard/settings/dark mode/profile/JD.
- Browser dùng app fixture riêng, tài khoản tổng hợp và SQLite mới; xác nhận đổi UI không tạo POST answer/evaluate.
- Đã xem ảnh mobile tiếng Anh ở viewport 390 px, kiểm tra không tràn trang; có kiểm tra desktop và theme tối trong luồng form.
- **20 file JS và 24 template Jinja parse thành công**; `git diff --check` qua và không còn unmerged path.
- Các test Python mới và các consumer được cập nhật cho 88 câu đều qua trong lần chạy toàn bộ cuối.

### 4.2. Hồi quy toàn dự án và baseline

Đã dựng snapshot riêng từ stash của trạng thái trước merge trong `.local/i18n-baseline-before-merge`, chạy cùng môi trường Python để không quy lỗi cũ cho tính năng mới.

| Bộ chạy | Tổng | Qua | Assertion failed | Setup error | Bỏ qua |
| --- | ---: | ---: | ---: | ---: | ---: |
| Snapshot trước merge | 324 | 215 | 90 | 16 | 3 |
| Bản triển khai cuối | 337 | 230 | 89 | 16 | 2 |

So sánh theo tên test: **không có failure/error mới ngoài tập baseline**. Một test import seed trong baseline được sửa để xác thực đúng tài khoản và qua ở bản cuối. Các test tăng do ngân hàng mới và kiểm tra locale.

**Suite Python toàn dự án chưa xanh.** Nhiều test cũ tạo phiên hoặc vào trang riêng tư mà chưa đăng nhập nên nhận `401`/redirect; một số kỳ vọng UI cũ cũng đã sai trong snapshot trước merge. Chưa sửa toàn bộ các nhóm này, chưa nới kiểm tra quyền truy cập để test qua.

Đã cập nhật các test import/hợp đồng bị ảnh hưởng trực tiếp bởi việc tăng từ 8 lên 88 câu: số record, index record lỗi, nhiều blueprint và tình huống toàn bộ nguồn không hợp lệ. Vẫn kiểm tra record bị loại, provenance, coverage, idempotency và rollback khi conflict.

### 4.3. Chạy lại

Từ thư mục project:

```powershell
uv run --locked python -m pytest test/view/test_i18n_catalog.py test/view/test_i18n_and_redesign.py test/content/test_bilingual_question_bank.py test/content/test_seed_catalog.py test/service/test_question_bank_import.py test/test_api_contract.py test/service/test_prompt_template.py test/service/test_providers_and_prompt.py test/Control/test_dashboard.py test/view/test_ui_templates.py -q

$viewTestFiles = @(Get-ChildItem -LiteralPath test/view -Filter '*.test.cjs' -File | Select-Object -ExpandProperty FullName)
node --test @viewTestFiles

# Cần playwright đã có trong môi trường; trỏ tới module nếu không nằm trong node_modules của project.
$env:PLAYWRIGHT_MODULE_PATH = 'C:/Users/Admin/.codex/skills/demo-video-recorder/node_modules/playwright'
node scripts/check_bilingual_language.cjs

uv run --locked python -m pytest -q --junitxml=.local/i18n-final-results.xml
```

Trong phiên làm việc này, uv cache bị sandbox từ chối ghi và test FastAPI cần loopback Windows. Đã dùng interpreter tương đương `.venv/Scripts/python.exe -m pytest` với quyền loopback để chạy và ghi kết quả thật; không đổi dependency để vượt lỗi môi trường.

Ảnh và browser JSON nằm ở `../../outputs/bilingual-language/`. XML đầy đủ nằm trong `.local/`, không đưa SQLite/tài khoản thử vào Git.

## 5. Bảo trì và giới hạn

1. Thêm key ngữ nghĩa ở cả hai catalog, giữ placeholder giống nhau; không thêm phrase consumer cho chức năng mới.
2. Với key `phrase.*` còn dùng qua `tr()`, sửa câu nguồn VI cần cập nhật consumer đồng bộ; sửa chỉ bản EN không đổi key. Ưu tiên chuyển consumer đó sang `t(key)` khi đụng tới.
3. Trang có input cần giữ DOM, đăng ký guard khi đang submit; chuỗi callback phải tra locale lúc render.
4. Không gắn `data-i18n` vào parent chứa input, icon hoặc dữ liệu người học. Dùng node nhãn riêng.
5. Cookie chỉ nhớ theo browser; chưa đồng bộ đa thiết bị hoặc đổi các tab đang mở tức thì.
6. Cần review bản dịch và benchmark VI/EN riêng trước khi khẳng định chất lượng đánh giá tương đương. Không suy từ 40 đề EN hoặc pass UI thành chứng nhận công bằng.
7. Chưa nghiệm thu toàn bộ 27 tình huống thủ công, screen reader hoặc browser zoom 200%; không tuyên bố tuân thủ WCAG toàn diện từ đợt kiểm tra này.
8. Nếu rollback, quay về snapshot/release đã kiểm chứng và giữ database/bài làm. Không restore/reset toàn bộ checkout có các công việc khác; không xóa nháp hoặc tài khoản.
