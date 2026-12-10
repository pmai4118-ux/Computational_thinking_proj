# Kế hoạch xử lý triệt để ngôn ngữ Việt/Anh

**Ngày:** 04/12/2026. **Sản phẩm:** interviewUS.

**Trạng thái:** Đã triển khai các luồng nội dung chính và kiểm thử fixture theo bảng dưới. Chưa đóng toàn bộ DoD: còn review độc lập/tám native EN record và dịch feedback tự do cũ. Bản này không tuyên bố mọi nội dung sinh động đã có bản dịch.

Tài liệu này thay thế các quyết định trong [kế hoạch trước](VI_EN_LANGUAGE_SWITCH_IMPLEMENTATION_PLAN.md) về việc chỉ đổi giao diện, giữ nội dung đề/học liệu ở ngôn ngữ gốc, và mặc định để kho đề hiển thị cả hai ngôn ngữ. Các nguyên tắc bảo toàn dữ liệu, quyền truy cập và điểm tất định vẫn áp dụng.

## Trạng thái triển khai FL01–FL12 — 04/12/2026

| Bước | Trạng thái thực tế | Bằng chứng / phần còn lại |
| --- | --- | --- |
| FL01 | Đã kiểm kê và giữ baseline | 88 seed record, 48 family; không xóa dữ liệu cũ |
| FL02 | Đã sửa nền tảng locale/cache | `@pass_context`; kiểm tra cache template hai thứ tự và request song song |
| FL03 | Manifest và bản dịch hiển thị đã tích hợp; review chưa đóng | 40 cặp native + 8 VI-only; không tự duyệt thêm EN record |
| FL04 | Đã có Service presentation và catalog tách quyền | API opt-in; source/answer/quote/score không sửa |
| FL05 | Đã áp dụng kho theo locale | 48 thẻ/family, bỏ filter ngôn ngữ cũ, dịch cả skill labels và modal được phép |
| FL06 | Đã đổi workspace | Luận điểm/Argument đánh số; flush/lỗi lưu giữ bản nháp |
| FL07 | Đã nối home và hai catalog học liệu | 24 bài Java + 12 bài Python; modal, practice, plan, tiến độ giữ IDs |
| FL08 | Đã nối history/summary/review/result | Phiên EN mở trong VI và ngược lại; server/async cùng locale |
| FL09 | Đã có cache trong lần đánh giá mới và fallback; dịch lịch sử tự do chưa đóng | Không dịch ngoài trái phép; xem nguyên bản riêng, không chấm lại |
| FL10 | Đã xử lý chuyển tại chỗ/callback/menu/dashboard | GET cũ lấy lại theo locale mới; không gửi lại POST; tăng asset version |
| FL11 | Đã kiểm tra luồng fixture, còn kiểm định nội dung thật | Số liệu cuối ở `FULL_LANGUAGE_LOCALIZATION_CHECKS.json`; không coi toàn suite xanh |
| FL12 | Đã cập nhật tài liệu, chưa deploy | Bàn giao source, test, giới hạn và cách rollback; giữ nguyên phần sửa khác |

Bảng này là hiện trạng. Các bước chi tiết và mục tiêu chất lượng bên dưới vẫn là
checklist cho phần nghiệm thu còn lại. Xem [bàn giao](BILINGUAL_LANGUAGE_HANDOFF.md).

## 1. Yêu cầu sản phẩm đã chốt

1. Chọn **EN** hoặc **VI** để đổi ngôn ngữ giao diện và nội dung xem lại, gồm trang chủ, kho đề, lộ trình, lịch sử, tổng kết và phản hồi. Không chấp nhận chỉ đổi header hoặc `html lang` khi các nhãn và nội dung tương ứng vẫn còn ở ngôn ngữ trước.
2. Trong phiên đang làm được cấu hình ở trang thiết lập, đề và ràng buộc theo **Ngôn ngữ phiên** đã chọn. Nút VI/EN đổi các nhãn giao diện và cách diễn đạt hướng dẫn trả lời, đồng thời giữ yêu cầu về ngôn ngữ cần dùng để trả lời. Lượt luyện nhanh một câu vẫn hiển thị đề theo ngôn ngữ giao diện.
3. Kho câu hỏi mặc định đi theo ngôn ngữ hệ thống: EN hiển thị bản Anh, VI hiển thị bản Việt; không trộn hai bản của cùng một câu thành hai thẻ trong danh sách thông thường.
4. Tổng kết và phản hồi của phiên cũ mở từ lịch sử hiển thị theo ngôn ngữ giao diện. Khi làm tiếp phiên còn dang dở, đề vẫn theo ngôn ngữ phiên.
5. Tiêu đề khung trả lời mặc định là **Luận điểm 1, Luận điểm 2, Luận điểm 3…**; ở EN là **Argument 1, Argument 2, Argument 3…**. Không tự đặt mặc định thành “Phân tích vấn đề”, “Phương án và đánh đổi”, “Cách xác minh”.
6. Không mất dữ liệu nhập, không tạo bài nộp/phiên mới, không đánh giá lại và không đổi điểm chỉ vì đổi ngôn ngữ.

### 1.1. Những nội dung không được ghi đè

“Đổi tất cả nội dung” là đổi bản trình bày của nội dung ứng dụng, không phải sửa dữ liệu gốc:

- Bài người học tự nhập, JD, tên cá nhân và tiêu đề do người học tự đặt giữ bản gốc.
- Mã nguồn, tên API, lệnh, URL, ID, phiên bản, số liệu và tên riêng kỹ thuật giữ đúng giá trị.
- Trích dẫn bằng chứng vẫn trỏ vào bài gốc, giữ nguyên văn và offset. Bản dịch để đọc, nếu có, không thay nguồn dùng để tính điểm.
- Điểm và `null` giữ nguyên; lỗi dịch không biến thành điểm 0.

Nếu có nhu cầu đọc bản dịch của bài làm, cung cấp **bản dịch riêng** cùng khả năng xem bản gốc; không thay trực tiếp `Answer.text`. Không đưa dữ liệu riêng sang dịch vụ ngoài nếu chưa có quyền cho đúng dữ liệu và đích nhận.

## 2. Kiểm kê: câu hỏi đã có phiên bản tiếng Anh chưa?

**Có, nhưng chưa đủ toàn bộ ngân hàng.** Kiểm kê trực tiếp bốn file `data/seed/questions/*.json` cho kết quả:

| Hạng mục | Hiện trạng kiểm kê | Mục tiêu phát hành đầy đủ |
| --- | ---: | ---: |
| Record tiếng Việt | 48 | 48 |
| Record tiếng Anh | 40 | 48 |
| Tổng record ngôn ngữ | 88 | 96 nếu bổ sung tám record EN |
| Cặp VI/EN ứng viên theo ID | 40 | 48 cặp được xác nhận tương đương |
| Câu Việt gốc chưa có record EN | 8 | 0 |
| Thẻ hiển thị mặc định trong kho mỗi locale | Hiện có thể trộn cả 88 record | 48 câu logic, mỗi câu chỉ một bản theo locale |

Số lượng cặp được suy từ ID để **kiểm kê**, chưa phải chứng nhận hai bản tương đương về kỹ thuật/rubric. Trước sử dụng để chọn bản hiển thị, phải có manifest cặp câu rõ ràng và kiểm tra tương đương.

### 2.1. Tám câu còn thiếu record EN

| ID hiện có | Chủ đề | Cần bổ sung |
| --- | --- | --- |
| `prog.c02.mutable_default_arg.v1` | Tham số mặc định có thể thay đổi | Đề, ràng buộc, rubric và gợi ý EN |
| `prog.c02.closure_late_binding.v1` | Closure và thời điểm gắn giá trị | Đề, ràng buộc, rubric và gợi ý EN |
| `case.c03.inventory_race.v1` | Hai yêu cầu mua sản phẩm cuối cùng | Đề, ràng buộc, rubric và gợi ý EN |
| `case.c03.transfer_deadlock.v1` | Deadlock khi chuyển tiền | Đề, ràng buộc, rubric và gợi ý EN |
| `algo.c04.bisect_left_bounds.v1` | Tìm biên trái bằng tìm kiếm nhị phân | Đề, ràng buộc, rubric và gợi ý EN |
| `algo.c04.balanced_brackets_stack.v1` | Ngoặc cân bằng bằng ngăn xếp | Đề, ràng buộc, rubric và gợi ý EN |
| `review.c05.binary_search_precheck.v1` | Tiền kiểm tra phá hợp đồng hiệu năng | Đề, ràng buộc, rubric và gợi ý EN |
| `review.c05.sql_query_parameterization.v1` | Tham số hóa truy vấn SQL | Đề, ràng buộc, rubric và gợi ý EN |

Các ID/chủ đề trên mô tả dữ liệu kế thừa đang có, không mở thêm yêu cầu code editor hoặc chạy/chấm code ngoài đặc tả.

Xem dữ liệu kiểm kê máy đọc tại [LANGUAGE_CONTENT_AUDIT_2026-12-04.json](LANGUAGE_CONTENT_AUDIT_2026-12-04.json).

### 2.2. Bản dịch nháp không đồng nghĩa tính năng đã xong

Đã biên soạn cục bộ các bảng bản dịch tại:

- `data/localization/public.json`: nội dung công khai của đề/lộ trình.
- `data/localization/assessment.json`: nội dung rubric và gợi ý dùng trong ngữ cảnh được cấp quyền.

**Chúng chưa được nối vào runtime và chưa được review độc lập.** Chưa có record EN mới trong seed cho tám câu trên. Không dùng sự tồn tại của JSON để đánh dấu yêu cầu dịch đã hoàn tất hoặc tự gắn trạng thái approved.

## 3. Nguyên nhân lỗi hiện tại

### 3.1. Bản dịch bị cache sai ngôn ngữ

Filter `tr` phụ thuộc locale nhưng trước đây được đăng ký như filter thông thường. Jinja có thể tính sẵn biểu thức hằng như `{{ 'Quay lại' | tr }}` khi biên dịch template. Template được biên dịch trong EN có thể giữ chữ EN cho request VI sau đó.

Điều này giải thích hiện tượng trong ảnh: header và một số giá trị theo request là VI, trong khi “Back”, “Question prompt”, “Present your solution”… vẫn EN.

**Sửa bắt buộc:** filter nhận context để không bị constant-fold; không cache chuỗi đã dịch như biến toàn cục. Trong working tree đã chuẩn bị sửa bằng `pass_context` và test chuyển hai chiều trên cùng template; cần kiểm tra tích hợp trước khi coi đã nghiệm thu.

### 3.2. Chỉ dịch nhãn, chưa dịch dữ liệu hiển thị

- UI lấy chữ từ `source/view/locales`, nhưng `question.prompt`, rubric, hints và catalog học liệu vẫn được đọc trực tiếp.
- Đổi `lang` không chọn bản ngôn ngữ thích hợp của câu hỏi trong kho.
- `Session.language` cố định khi tạo, nên đề trong phiên cũ vẫn dùng bản gốc nếu View không có lớp bản dịch.
- File lộ trình chứa tên bài, mục đọc, bài thực hành và ghi chú bằng nhiều ngôn ngữ; dịch các nút không thay được những trường này.

### 3.3. Lịch sử có nhiều lớp dữ liệu riêng

Đường dẫn lịch sử không chỉ là một trang:

1. `/history`: danh sách và nhãn phiên.
2. `/sessions/{session_id}`: tiếp tục phiên chưa hoàn thành.
3. `/sessions/{session_id}/summary`: tổng kết phiên đã hoàn thành.
4. `/sessions/{session_id}/review`: xem lại câu trả lời.
5. `/sessions/{session_id}/answers/{answer_id}/result`: kết quả đánh giá đã lưu.
6. JavaScript gọi API lấy đề, tiêu chí, nhận xét, bằng chứng, taxonomy và hướng dẫn ôn tập.

Dịch riêng HTML của `/history` không giải quyết các lớp còn lại. Những response async sau khi đổi locale cũng có thể dựng lại nội dung bằng ngôn ngữ cũ.

## 4. Chính sách ngôn ngữ thống nhất mới

### 4.1. Ngôn ngữ đang hiển thị

```text
display_locale = query lang hợp lệ → cookie hợp lệ → vi
ui_locale = display_locale
question_bank_locale = display_locale
learning_content_locale = display_locale
history_display_locale = display_locale
```

Nhãn và nội dung xem lại dùng `display_locale`. Đề và ràng buộc của phiên đang làm được cấu hình ở trang thiết lập dùng `Session.language`, giúp người học luyện bằng ngôn ngữ đã chọn trong khi dùng giao diện quen thuộc.

### 4.2. Thông tin lịch sử vẫn bất biến

| Trường | Vai trò | Có đổi khi bấm VI/EN? |
| --- | --- | --- |
| `display_locale` | Ngôn ngữ của bản trình bày hiện tại | Có |
| `Session.language` | Ngôn ngữ phiên được ghi nhận khi tạo | Không ghi đè |
| `Question.language` | Ngôn ngữ của record đề gốc | Không ghi đè |
| `question_ref`, `rubric_ref` | Định danh/version dùng khi làm/chấm bài | Không |
| `Answer.text`, revision | Bài đã lưu/nộp | Không |
| Evaluation, score, evidence | Kết quả và căn cứ đã tính | Không |

Ví dụ, tiếp tục một phiên EN với giao diện VI sẽ giữ đề tiếng Anh. Khi xem tổng kết hoặc đối chiếu nhận xét của phiên đó, hệ thống sẽ hiển thị bản Việt **của cùng nội dung/version**. Đổi ngôn ngữ giao diện giữ nguyên question ID, phiên và kết quả đánh giá.

### 4.3. Quy tắc kho đề

- Khi hệ thống ở EN, lấy bản EN của mỗi family; VI lấy bản VI.
- Bộ lọc `question_language=vi` tồn tại trong URL cũ không được ép kho về VI sau khi hệ thống đã chuyển EN. Loại bỏ/chuẩn hóa tham số cũ khi đổi locale.
- Bộ lọc ngôn ngữ độc lập không xuất hiện trong luồng mặc định nữa. Nếu sau này cần chế độ so sánh song ngữ, tạo chế độ riêng có chủ đích.
- Giữ search, category, difficulty và các bộ lọc không liên quan khi chuyển ngôn ngữ. Tìm kiếm thực hiện trên nội dung/nhãn đã hiển thị, không chỉ dữ liệu ngôn ngữ cũ.
- Đếm thẻ theo câu logic và locale. Khi đủ 48 family, hiển thị 48 câu; không quảng bá 96 record thành 96 câu độc lập.
- Triển khai hiện tại hiển thị 48 family ở EN: 40 native EN và tám bản dịch trình bày từ VI, có thể xem ghi chú chuyển thể trong modal. Không công bố tám bản trình bày thành native EN approved hoặc seed 96 record. Mục tiêu review độc lập bên dưới vẫn chưa hoàn tất.

## 5. Thiết kế cặp câu và nguồn bản dịch

### 5.1. Manifest family được phiên bản hóa

Tạo manifest được kiểm tra schema, ví dụ `data/localization/question_families.json`, với tối thiểu:

```json
{
  "family_id": "question_family.python.context_manager",
  "family_version": 1,
  "variants": {
    "vi": {"question_id": "existing.vi.id", "question_version": 1},
    "en": {"question_id": "existing.en.id", "question_version": 1}
  },
  "criterion_mapping": [],
  "translation_version": 1,
  "equivalence_review_status": "pending"
}
```

Đây là minh họa cấu trúc dự kiến, không phải record đã triển khai. Criterion mapping phải ghi đúng ID/version hai rubric; không dùng label dịch làm khóa.

- Không dùng `.replace('.vi.', '.en.')` làm thuật toán runtime. Hậu tố ID chỉ dùng tạo danh sách ứng viên để người biên soạn xác nhận.
- Kiểm tra cùng category, mục tiêu kỹ năng, giả định, ràng buộc, câu hỏi, số/mức tiêu chí và ý nghĩa các mức điểm.
- Một biến thể ngôn ngữ không được gắn nhầm vào hai family.
- Giữ source URL, revision, license, original content, người dịch/reviewer và ghi chú chuyển thể.
- Các bản mới tạo ID/version riêng, không overwrite bản đã được phiên cũ tham chiếu.

### 5.2. Hai cách sử dụng bản dịch phải tách rõ

1. **Chọn câu cho phiên mới:** chọn record thật đúng locale từ family đã duyệt.
2. **Đọc lại phiên cũ:** dùng bản dịch trình bày được ràng buộc với đúng question/rubric version gốc; không thay record lưu trong phiên.

Không lấy phiên bản mới nhất trong ngân hàng rồi coi đó là bản dịch của câu đã làm nhiều tuần trước.

### 5.3. Nội dung công khai và nội dung cần cấp quyền

| Nhóm | Có thể nằm trong bootstrap UI công khai? | Cách cấp nội dung |
| --- | --- | --- |
| Nhãn, tên bài học, đề/preview đã công khai | Có, nếu chỉ gồm nội dung vốn được phép xem | Catalog public hoặc response theo locale |
| Rubric chi tiết, expected evidence, lời giải/gợi ý đang khóa | Không | Qua endpoint đã kiểm tra quyền và trạng thái phiên |
| Bài làm, phản hồi riêng, đánh giá và quote | Không | Sau kiểm tra tài khoản/chủ sở hữu |

Không đưa toàn bộ `assessment.json` vào `ui_catalogs()` hoặc file JS công khai. Việc đổi ngôn ngữ không được mở khóa gợi ý của chế độ mô phỏng.

## 6. Kiến trúc triển khai

| Lớp | Trách nhiệm |
| --- | --- |
| Model | Giữ record/version, bài làm và kết quả gốc; nếu cần cache bản dịch riêng thì thiết kế schema được review |
| Service | Resolve family/version, kiểm tra bản dịch và dựng dữ liệu trình bày; không sửa score để phục vụ ngôn ngữ |
| Controller | Validate `display_locale`, kiểm tra quyền/trạng thái trước khi trả bản trình bày |
| View | Dùng dữ liệu đã chọn đúng locale; format label, ngày/số; giữ input và focus |
| Composition root | Bind/reset locale mỗi request, cấu hình catalog và bộ dịch được cho phép |

Đề xuất tách ba phần:

- UI catalog: `source/view/locales/vi.json`, `en.json`.
- Content resolver: module Service mới, ví dụ `source/service/content_localization_service.py`.
- Presentation builder cho session/history/report: kết hợp dữ liệu gốc với bản dịch được cấp phép, không đưa nghiệp vụ chấm điểm vào View.

Không viết hàm dịch đệ quy mọi chuỗi. Phải có danh sách trường được dịch và trường được bảo vệ; nếu không, ID, enum, URL hoặc quote có thể bị thay nhầm.

## 7. Xử lý triệt để lịch sử và phiên cũ

### 7.1. Luồng đọc bắt buộc

1. Xác thực tài khoản và quyền sở hữu phiên/bài làm.
2. Đọc session, answer revision, question/rubric version và EvaluationResult gốc.
3. Xác định `display_locale` từ request hiện tại. Dùng `Session.language` cho đề và ràng buộc khi tiếp tục phiên đã cấu hình ở trang thiết lập.
4. Resolve bản dịch cùng nguồn/version và checksum.
5. Dựng presentation DTO riêng: đề, ràng buộc, nhãn tiêu chí, mô tả mức điểm, explanation, gap và hướng dẫn ôn tập.
6. Ghép dữ liệu bất biến: score, trạng thái, ID và evidence nguyên văn.
7. Render cả SSR và response async theo cùng locale.
8. Nếu đổi locale khi response đang tải, hủy/bỏ qua response cũ; không cho nó ghi đè màn hình mới.

### 7.2. Những phần cần dịch khi xem lại

- Tiêu đề phiên, loại phiên, ngày giờ và trạng thái.
- Tên/chủ đề câu hỏi, đề, ràng buộc và phần hướng dẫn.
- Nhãn tiêu chí, mô tả rubric, mức độ đạt/chưa đạt/chưa đủ căn cứ.
- Explanation, observation, unresolved reason và phản hồi hệ thống đã lưu.
- Taxonomy bốn tầng lỗi, điểm thiếu, lý do gợi ý học liệu và hành động tiếp theo.
- Trạng thái pending/processing/failed, nút xem lại, retry và lỗi phục hồi.

### 7.3. Quote và bản dịch không dùng chung offset

- Quote gốc luôn đối chiếu với `Answer.text` gốc.
- Không đặt các offset gốc lên bài trả lời đã dịch.
- Nếu hiển thị nghĩa dịch của quote, đặt thành đoạn riêng được ghi là bản dịch, không biến nó thành evidence mới.
- Sao chép bài gốc vẫn trả đúng nội dung đã lưu; bản dịch có hành động sao chép riêng nếu được bổ sung.
- Test bằng tiếng Việt có dấu, emoji và ký tự đặc biệt để bắt lỗi lệch vị trí Unicode.

### 7.4. Phản hồi AI tự do không giải quyết được bằng bảng nhãn

Nhận xét đã lưu có thể là văn bản tùy ý; không thể bảo đảm dịch đầy đủ chỉ bằng vài key UI. Cần xử lý như một đầu việc bắt buộc:

1. Giữ feedback gốc và phiên bản prompt/model tạo nó.
2. Tạo bản dịch trình bày riêng, khóa bởi evaluation/answer revision, locale đích, checksum văn bản nguồn và phiên bản bộ dịch.
3. Ưu tiên bản đã duyệt hoặc dịch bằng cơ chế cục bộ được kiểm soát; mọi bản dịch giữ nguyên số liệu, kết luận và độ chắc chắn.
4. Không gọi lại evidence interpreter để “dịch lại kết quả”; tác vụ dịch không được tạo score, đánh giá hoặc năng lực mới.
5. Không xuất bài/feedback sang dịch vụ ngoài khi chưa có quyền cho dữ liệu và đích nhận. Một bước xuất nội dung sang AI hỗ trợ đã bị auto-review chặn trong phiên này; không đi vòng qua hạn chế đó.
6. Nếu chưa có bản dịch: thể hiện trạng thái chuẩn bị/lỗi rõ ràng và giữ khả năng xem gốc. Không âm thầm đặt một đoạn VI giữa màn EN rồi đánh dấu tính năng hoàn thành.
7. Trước khi nghiệm thu đầy đủ, phải chốt và triển khai đường dịch an toàn cho phần feedback tự do này. Đây là điều kiện chặn phát hành “toàn bộ nội dung đã song ngữ”.

## 8. Trang chủ và lộ trình học

### 8.1. Trang chủ

- Dịch toàn bộ hero, nội dung minh họa hội thoại, thẻ tính năng, quy trình, đoạn giới thiệu, lời kêu gọi hành động và footer.
- Rà cả text thường, literal tiếng Anh hardcode, macro, tooltip và nhãn trợ năng; không chỉ các câu đã có `| tr`.
- Nội dung minh họa do ứng dụng tạo phải có đủ hai bản; không viện lý do “dữ liệu gốc” để giữ tiếng Việt ở EN.
- Kiểm tra cùng một template đã cache theo thứ tự VI→EN→VI và EN→VI→EN.

### 8.2. Lộ trình Java và Python

- Dịch tên lộ trình, phase, lesson, unit, bài thực hành, instructions, cost note và completion note.
- Dịch mô tả nguồn, quyền sử dụng, ghi chú truy cập, cảnh báo chi phí, trạng thái review và các ghi chú tương thích.
- Giữ đúng provider, URL, ngày/edition, ngôn ngữ thực của nguồn và nội dung lệnh/code.
- Giữ raw catalog riêng; khi đổi locale dựng lại bản hiển thị từ raw catalog, tránh dịch qua lại trên chuỗi đã bị thay.
- Dịch cả nội dung bên trong modal bài học đang mở, course list, kế hoạch đã tạo và lịch hôm nay.
- Không gọi lại thuật toán lập kế hoạch chỉ để đổi chữ. Giữ lesson IDs, tiên quyết, thời gian, checkbox, lựa chọn form và tiến độ.
- Các callback đang tải phải dùng locale hiện tại lúc render. Không giữ `const isEn` hoặc mảng mô tả đã dịch từ lúc tải script.

## 9. Khung luận điểm mặc định

### 9.1. Hành vi cần đạt

| Trạng thái | VI | EN |
| --- | --- | --- |
| Ba khung mặc định | Luận điểm 1/2/3 | Argument 1/2/3 |
| Thêm khung tiếp theo | Luận điểm 4 | Argument 4 |
| Placeholder nội dung | Nhập lập luận, dẫn chứng hoặc các bước kiểm tra… | Enter your reasoning, evidence or verification steps… |
| Tiêu đề do người học sửa | Giữ nguyên | Giữ nguyên |

### 9.2. Quy tắc bảo toàn bài làm

- Phân biệt title tự sinh với title người dùng tự đặt bằng trạng thái rõ ràng, ví dụ `title_mode = auto | custom`.
- Title tự sinh được render theo locale và số thứ tự hiện tại; xóa/thêm khung đánh lại số cho các title tự sinh.
- Không dịch hoặc ghi đè custom title.
- Bản nháp cũ có ba tên mặc định được nhận diện để hiển thị dạng đánh số; không sửa bài đã nộp hoặc biến nội dung người viết thành placeholder.
- Bản nháp văn bản thuần được phục hồi nguyên văn. Nếu thêm tiêu đề hiển thị cho khung chứa nó, không tự chèn tiêu đề vào bài cũ.
- Chỉ đổi locale không làm canonical answer thay đổi chỉ vì title tự sinh đổi ngôn ngữ. Ghi rõ ngôn ngữ/cách serialize trong hợp đồng draft.

## 10. Thứ tự thực hiện chi tiết

Mã `FL01–FL12` dưới đây là mã kế hoạch, chưa phải ID backlog chính thức. Người thực hiện/reviewer được nhóm điền khi giao việc.

### FL01 — Chốt baseline và ma trận nội dung

1. Chụp Git status, bảo toàn chỉnh sửa đang có, đọc đặc tả và các hợp đồng.
2. Xác nhận audit 48 VI/40 EN, 40 cặp ứng viên và tám câu thiếu.
3. Lập danh sách route và trường hiển thị cho trang chủ, bank, workspace, learning, history, summary, review/result.
4. Phân loại UI, nội dung ứng dụng, dữ liệu người học, quote/code và metadata.
5. Ghi baseline test; không coi kết quả UI cũ là bằng chứng nội dung đã dịch.

**Đầu ra:** audit + ma trận trường/route. **Hoàn tất khi:** không còn vùng nội dung chưa phân loại.

### FL02 — Sửa locale và cache ở nền tảng

1. Dùng context-aware `tr` để loại bỏ constant folding.
2. Rà Jinja globals, macro import và cache template; không cache kết quả dịch phụ thuộc request.
3. Chuẩn hóa ưu tiên query/cookie/default và reset locale khi request lỗi.
4. Bảo đảm title, body, script và header nhận cùng locale.
5. Kiểm thử hai người dùng request locale khác nhau và cùng một template đổi nhiều lần.

**Đầu ra:** locale nhất quán. **Hoàn tất khi:** không còn lỗi chữ cache từ locale trước.

### FL03 — Hoàn chỉnh ngân hàng và family manifest

1. Xác nhận kỹ thuật 40 cặp đang có, lập manifest version rõ ràng.
2. Hoàn thiện EN cho tám câu thiếu: đề, ràng buộc, rubric, gợi ý và metadata.
3. Review độc lập, ghi attribution/license; kiểm tra code mẫu và giả định không bị sửa khi dịch.
4. Thêm record EN mới thay vì cập nhật đè record VI.
5. Kiểm tra blueprint/các consumer không còn giả định ngân hàng chỉ có một locale.
6. Chỉ công bố bản dịch đạt kiểm tra; bản nháp không tự thành approved.

**Đầu ra:** 48 family đủ bản VI/EN đã xác nhận. **Hoàn tất khi:** 96 record ngôn ngữ đúng hợp đồng, không mất record gốc.

### FL04 — Xây lớp presentation theo locale

1. Tạo resolver cho UI, câu hỏi, học liệu và dữ liệu lịch sử.
2. Xây whitelist trường dịch; khóa các trường ID, code, URL, timestamp, score, answer gốc và evidence offsets.
3. Quy định version/checksum/cache key và hành vi khi thiếu bản dịch.
4. Controller kiểm tra quyền trước resolve nội dung restricted.
5. Tách public catalog khỏi assessment/private translations.
6. Giữ response miền gốc khi consumer nghiệp vụ cần; không để bản dịch quay trở lại thuật toán chấm/chọn câu.

**Đầu ra:** presentation DTO và hợp đồng. **Hoàn tất khi:** đổi locale chỉ đổi trường hiển thị.

### FL05 — Cho question bank đi theo hệ thống

1. Mặc định list bằng `display_locale`, resolve đúng một variant/family.
2. Bỏ/chuẩn hóa filter ngôn ngữ độc lập cũ khi người dùng đổi VI/EN.
3. Dịch card, đề, ràng buộc, modal, rubric/hints được phép và nhãn nguồn.
4. Tìm kiếm/lọc theo nội dung đang hiển thị; giữ filter còn phù hợp.
5. Luyện một câu từ card đang hiển thị phải tạo phiên đúng variant được chọn.

**Đầu ra:** bank EN chỉ bản Anh, VI chỉ bản Việt. **Hoàn tất khi:** không lẫn locale, không đếm trùng family, không lộ nội dung bị khóa.

### FL06 — Workspace và luận điểm đánh số

1. Dùng resolver trình bày cho đúng question/rubric version của phiên hiện tại.
2. Chuyển tiêu đề mặc định sang chế độ auto numbering theo mục 9.
3. Dịch đầy đủ toolbar, hướng dẫn, placeholder, trạng thái lưu/gửi và thông báo lỗi.
4. Giữ guard flush trước reload; hoặc đổi nội dung tại chỗ có kiểm soát nếu không cần reload.
5. Chặn đổi khi submit chưa rõ kết quả; lỗi lưu giữ bài và cho thử lại.
6. Đối chiếu trước/sau: answer bytes, session/question refs, revision và số lần submit/evaluate.

**Đầu ra:** workspace giữ ngôn ngữ đề của phiên, đổi ngôn ngữ các nhãn giao diện và giữ bài. **Hoàn tất khi:** cả phiên VI và phiên EN đổi giao diện hai chiều mà giữ nguyên đề và dữ liệu gốc.

### FL07 — Phủ nội dung trang chủ và cả hai lộ trình

1. Review các bản dịch học liệu nháp và bổ sung phần còn thiếu.
2. Nối catalog theo trường, giữ raw catalog cho thuật toán và lưu tiến độ.
3. Render lại lesson/course/modal/plan/today khi đổi locale, không reset form hoặc checkbox.
4. Rà nội dung minh họa trang chủ và literal còn hardcode.
5. Kiểm tra Java/Python vẫn giữ lựa chọn khi đổi VI/EN.

**Đầu ra:** mọi nội dung ứng dụng trên home/learning theo locale. **Hoàn tất khi:** đọc sâu vào lesson/practice vẫn đúng ngôn ngữ, không chỉ trang ngoài.

### FL08 — Localize lịch sử và tất cả màn đọc lại

1. Áp dụng luồng mục 7 cho history, resume, summary, review và result.
2. Đọc đúng version được phiên lưu, không lấy bản mới nhất thay thế.
3. Dịch các trường hệ thống trong tổng kết, tiêu chí, taxonomy và hướng dẫn ôn.
4. Giữ quote/bài gốc nguyên văn; bản dịch hiển thị đặt riêng nếu cần.
5. Hủy/bỏ qua callback locale cũ; giữ answer/revision/query/hash khi đổi ngôn ngữ.
6. Test cả phiên tạo trước khi có tính năng ngôn ngữ và phiên mới.

**Đầu ra:** mở bất kỳ phiên cũ nào cũng theo locale hiện tại. **Hoàn tất khi:** không đổi score, không gọi lại AI đánh giá và không rò dữ liệu giữa owner.

### FL09 — Giải quyết feedback tự do và cache bản dịch

1. Kiểm kê các trường feedback thực tế không có cặp dịch tĩnh.
2. Chốt bộ dịch cục bộ/đường dịch được cấp phép trước khi xử lý dữ liệu riêng.
3. Xây cache riêng theo nguồn/version/locale/checksum, không ghi đè EvaluationResult.
4. Thêm trạng thái đang chuẩn bị, lỗi và thử lại có giới hạn.
5. Kiểm tra nội dung dịch không thêm kết luận, lời khuyên hoặc mức chắc chắn khác nguồn.
6. Review mẫu trước khi bật cho dữ liệu thực; ghi rõ quyền truy cập và log tối thiểu.

**Đầu ra:** phản hồi tự do có bản trình bày đúng locale. **Hoàn tất khi:** đường đi này an toàn và không cần đánh giá lại để dịch.

### FL10 — Hoàn thiện điều phối UI và callback

1. Mỗi trang đăng ký hành vi đổi locale và guard tương ứng.
2. Đọc locale hiện tại tại thời điểm render; loại bỏ biến/mảng chuỗi đã dịch từ locale cũ.
3. Đồng bộ root lang, title, aria, trạng thái nút và nội dung async.
4. Xử lý back/forward, reload, mở lịch sử từ tab khác và preference sau đăng nhập.
5. Cache phiên bản static assets mới để trình duyệt không tiếp tục dùng script cũ.

**Đầu ra:** không tái phát nội dung cũ sau callback hoặc điều hướng. **Hoàn tất khi:** chuỗi thao tác nhiều trang giữ nhất quán.

### FL11 — Kiểm thử tích hợp và nghiệm thu browser

1. Thực hiện ma trận mục 12 bằng fixture tổng hợp.
2. Kiểm tra nội dung nhìn thấy được, không chỉ `html lang`, cookie hoặc chuỗi nằm trong JSON bootstrap.
3. Chạy nhóm unit/integration liên quan, hồi quy và đối chiếu baseline.
4. Đi hết home → bank → workspace → history → summary → review/result, sau đó vào cả lộ trình Java/Python và modal.
5. Chụp bằng chứng hai locale, desktop/mobile, bàn phím và tình huống lỗi mạng.

**Đầu ra:** báo cáo pass/fail có bước tái hiện. **Hoàn tất khi:** mọi điều kiện chặn ở mục 13 được giải quyết.

### FL12 — Cập nhật tài liệu, bàn giao và rollout

1. Sửa spec/API/data contract theo chính sách locale mới, gắn link audit và manifest.
2. Ghi phần nào là bản dịch hiển thị, phần nào là record EN thật đã duyệt.
3. Bàn giao test, phiên bản catalog, cache policy, giới hạn còn lại và rollback.
4. Không tuyên bố “toàn bộ nội dung đã song ngữ” khi feedback/history hoặc tám câu còn thiếu chưa đạt.
5. Chỉ commit/push/deploy theo phạm vi được giao; bảo toàn các chỉnh sửa khác trong checkout.

**Đầu ra:** thay đổi review được và số liệu nghiệm thu trung thực.

## 11. Phụ thuộc và file dự kiến

Thứ tự: `FL01 → FL02 → FL03/FL04 → FL05/FL06/FL07/FL08 → FL09/FL10 → FL11 → FL12`. Đây là cách phân rã công việc, không phải yêu cầu tạo agent song song.

| File/nhóm | Công việc chính |
| --- | --- |
| `source/view/i18n.py`, `source/view/pages.py` | Locale theo request, filter không bị fold, renderer thống nhất |
| `source/view/locales/*.json`, `static/js/i18n.js` | Nhãn, điều phối, metadata và thông báo |
| `data/seed/questions/*.json`, `question_hints.json` | Tám EN variant còn thiếu, giữ nguồn và version |
| `data/localization/question_families.json` — dự kiến | Manifest cặp đề/rubric được xác nhận |
| `data/localization/public.json`, `assessment.json` | Review/nối bản dịch nháp, phân quyền tải |
| `source/service/content_localization_service.py` — dự kiến | Resolve bản dịch theo ID/version/locale; không tính điểm |
| `source/Control/question_controller.py` | Bank theo locale và resolve variant khi luyện |
| `source/view/static/js/question_bank.js` | Filter/search/modal và bỏ locale filter cũ |
| `source/view/templates/workspace.html`, `static/js/workspace.js` | Nội dung phiên và numbering tự động |
| `source/Control/learning_path_controller.py`, `learning_path.js` | Bản trình bày catalog/plan và render lại nội dung sâu |
| `history.html`, `partials/session_history.html` | Danh sách và metadata phiên đúng locale |
| `summary.html`, `answer_review.html`, `evaluation_result.html` | Trang đọc lại, lỗi/retry, presentation theo version |
| `summary.js`, `evidence.js`, `answer_document.js` | Response locale hiện tại; quote/offset và bài gốc giữ đúng |
| Controller/report/feedback services liên quan | Presentation và cache bản dịch riêng, không sửa EvaluationResult |
| `test/view/`, `test/content/`, `test/service/` | Test cache, coverage, family, history và bất biến |
| Spec, API/data contract, README và handoff | Chính sách ngôn ngữ mới và bằng chứng thực tế |

Nếu cần thêm bảng cache bản dịch, phải có migration riêng và kiểm tra quyền; không mặc định tạo database schema chỉ để lưu preference UI.

## 12. Ma trận kiểm thử bắt buộc

| ID | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| A01 | Compile template trong EN rồi render VI; chiều ngược lại | Cùng template trả đúng từng locale, không chữ cache |
| A02 | Request VI/EN chạy xen kẽ và handler lỗi | Không rò locale giữa request |
| A03 | Query/cookie sai, thiếu hoặc khác hoa/thường | Chọn locale theo hợp đồng, không crash |
| A04 | EN mở bank mặc định | Chỉ EN, một variant/family, số đếm đúng |
| A05 | VI mở bank mặc định | Chỉ VI, một variant/family |
| A06 | URL cũ có `question_language=vi`, sau đó đổi EN | Không giữ nội dung VI trái locale |
| A07 | Search/category/difficulty và back/forward | Giữ filter hợp lệ, tìm theo nội dung đang thấy |
| A08 | Tất cả 48 family | Đủ bản VI/EN đã review, mapping duy nhất |
| A09 | Tám câu gốc mới bổ sung EN | Đề/ràng buộc/rubric/hint đủ, source/version giữ đúng |
| A10 | Chọn luyện từ card EN/VI | Phiên mới dùng variant đúng, không đổi bài khác |
| A11 | Phiên gốc EN đang làm, chuyển VI | Cả nhãn lẫn đề/ràng buộc sang VI; refs không đổi |
| A12 | Phiên gốc VI đang làm, chuyển EN | Cả nhãn lẫn đề/ràng buộc sang EN; refs không đổi |
| A13 | Mặc định/add/remove luận điểm | Đánh số auto đúng locale, custom title giữ nguyên |
| A14 | Nháp cũ/tiêu đề cũ/văn bản thuần | Phục hồi nguyên văn nội dung, không tự sửa bài đã nộp |
| A15 | Đang debounce hoặc có save queue khi đổi | Lưu bản mới nhất trước điều hướng, không race |
| A16 | Lỗi lưu, offline, hết hạn đăng nhập | Giữ input và locale hiện tại, có phục hồi |
| A17 | Đang submit hoặc kết quả gửi chưa rõ | Không gửi trùng/điều hướng mất bài |
| A18 | Trang chủ trong cả hai locale | Hero, minh họa, thẻ, quy trình, footer đều đổi |
| A19 | Catalog Java và Python | Tên/phase/unit/practice/instructions/notes đều đổi |
| A20 | Đang mở modal bài học khi đổi | Nội dung sâu đổi, không reset tiến độ |
| A21 | Kế hoạch/lịch hôm nay đã tạo | Chữ đổi, lesson IDs/thời lượng/checkbox không đổi |
| A22 | Phiên VI cũ mở từ history trong EN | List, summary, review và result đều EN |
| A23 | Phiên EN cũ mở từ history trong VI | List, summary, review và result đều VI |
| A24 | Question/rubric version cũ khác latest | Dùng bản dịch đúng version gốc |
| A25 | Phiên pending/processing/failed/ended early | Trạng thái, lỗi và hành động đúng locale |
| A26 | Feedback tự do đã lưu chưa có bản dịch | Trạng thái dịch rõ, không giả hoàn thành, không chấm lại |
| A27 | Feedback có bản dịch cache | Cache khớp revision/checksum, không dùng nhầm bài |
| A28 | Đổi locale khi response cũ trả chậm | Response cũ không ghi đè locale mới |
| A29 | Quote tiếng Việt, emoji và ký tự đặc biệt | Quote/offset khớp bài gốc, không áp lên bản dịch |
| A30 | Score 0, score null và lỗi hệ thống | Giá trị/ý nghĩa không thay khi đổi locale |
| A31 | Owner khác hoặc public preview | Không lấy được feedback/rubric/hints riêng qua bản dịch |
| A32 | Nội dung chứa HTML/script hoặc prompt injection | Chỉ hiển thị như dữ liệu, không thực thi/làm đổi chấm |
| A33 | Reload, mở tab và link từ lịch sử | Locale đúng theo chính sách, revision/hash được giữ |
| A34 | Mobile, bàn phím, dark mode và zoom | Đọc/thao tác được, không mất focus hoặc cắt nhãn quan trọng |

Test đo ngôn ngữ phải tách code/URL/tên riêng/bài người học/quote gốc khỏi văn bản ứng dụng. Không dùng một regex “có ký tự Latin là tiếng Anh” để kết luận, cũng không pass chỉ vì có vài từ dịch trong bootstrap.

## 13. Definition of Done và điều kiện chặn

- [x] UI dùng một locale xuyên suốt, không bị template/cache đóng băng.
- [ ] 48 family đủ bản VI/EN được xác nhận; tám record EN còn thiếu được bổ sung đúng quy trình.
- [x] Kho đề theo locale mặc định, không trộn/đếm trùng variant.
- [x] Trang chủ và nội dung sâu của Java/Python đều được bản địa hóa.
- [x] Workspace có đề/ràng buộc đúng locale và luận điểm mặc định đánh số.
- [x] History → summary → review/result hoạt động cả với phiên cũ ở ngôn ngữ đối diện.
- [ ] Feedback tự do cũ có bản dịch đầy đủ. Hiện đã có fallback minh bạch và cache cho output song ngữ mới; chưa backfill lịch sử thật.
- [x] Bài gốc, IDs/version/revision, quote/offset và score không thay đổi do locale.
- [x] Không phát sinh submit hoặc đánh giá lại chỉ để đổi ngôn ngữ.
- [x] Public bootstrap không chứa expected evidence/rubric/hints bị khóa hoặc dữ liệu cá nhân.
- [x] Test quan sát nội dung thật và browser walkthrough có bằng chứng.
- [x] Tài liệu cũ không còn tuyên bố giới hạn “chỉ dịch UI” là hành vi mong muốn hiện tại.

**Không nghiệm thu triệt để nếu:** còn câu không có bản đích mà không được xử lý, history mở nội dung cũ sai locale, điểm/bài làm bị thay, lộ nội dung riêng, feedback tự do chỉ đổi nhãn, hoặc test mới chỉ kiểm tra header/cookie.

## 14. Ước lượng và mốc giao việc

Đây là phạm vi lớn hơn sửa một nút VI/EN. Ước lượng cần cập nhật sau khi chốt đường dịch feedback tự do; không giữ ước lượng 3–5 ngày của phạm vi UI cũ bằng cách bỏ lịch sử/nội dung.

| Mốc | Phạm vi | Tiêu chí ra mốc |
| --- | --- | --- |
| M1 | FL01–FL02 | Có audit, chính sách thống nhất và sửa cache đã kiểm chứng |
| M2 | FL03–FL05 | Bank đúng locale, 48 family đủ bản đã duyệt |
| M3 | FL06–FL07 | Workspace/home/learning đổi nội dung và giữ dữ liệu |
| M4 | FL08–FL10 | Lịch sử/kết quả/feedback và callback hoàn chỉnh |
| M5 | FL11–FL12 | Nghiệm thu nội dung thật và bàn giao |

Ngân sách sơ bộ: **7–12 ngày công kỹ thuật**, cộng thời gian reviewer kiểm tra bản dịch. Nếu chưa có bộ dịch cục bộ phù hợp hoặc cần xin quyền cho provider, thời gian tích hợp feedback phải ước lượng riêng; không lấy thời gian chờ quyền làm dấu hiệu đã có bản dịch.

## 15. Baseline khi lập tài liệu (trước triển khai)

**Đã làm/đã kiểm kê:** merge nhánh 88 record; xác định 40 cặp ứng viên và tám thiếu EN; chuẩn bị sửa `tr` theo context; biên soạn bảng dịch nháp học liệu và câu hỏi; giữ nguyên dữ liệu gốc.

**Chưa được coi là hoàn thành:** family manifest đã duyệt, tám EN variant trong seed, tích hợp content resolver vào mọi route/API, dịch feedback tự do, đồng bộ toàn bộ lịch sử và nghiệm thu ma trận mới.

Các con số 55 test JS / 7 browser ở bàn giao cũ chứng minh phạm vi cũ đã kiểm tra, **không** chứng minh yêu cầu mới “đổi toàn bộ nội dung” đã đạt. Sau triển khai phải tạo báo cáo mới gắn với ma trận A01–A34.

## 16. Đối chiếu tư duy tính toán và R1–R8

- **Phân rã:** tách locale nền tảng, UI, bank/family, học liệu, phiên đang làm và lịch sử/feedback.
- **Nhận diện mẫu:** cùng đường resolve ngôn ngữ cho workspace và history, cùng trạng thái tải/lỗi/cache cho bản dịch.
- **Trừu tượng hóa:** phân biệt dữ liệu gốc với presentation; dùng family/version/locale/checksum thay cho chuỗi hoặc hậu tố ID.
- **Thiết kế thuật toán:** chọn locale tất định; resolve đúng phiên bản; bỏ response cũ; bảo toàn input và invariants; không đánh giá lại để dịch.

R1 giữ ranh giới sản phẩm; R2 giữ điểm tất định; R3 ghi nguồn và review bản dịch; R4 chỉ dùng AI ở đường được phép; R5 giữ bài và phục hồi khi dịch/lưu lỗi; R6 thống nhất toàn bộ trải nghiệm; R7 bảo vệ dữ liệu và nội dung bị khóa; R8 kiểm tra tương đương VI/EN, taxonomy và thiên lệch ngôn ngữ bằng bằng chứng riêng.
