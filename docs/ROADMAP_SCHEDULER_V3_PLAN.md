# Kế hoạch sửa thuật toán lộ trình học V3

Ngày rà soát: **13/12/2026**, múi giờ **Asia/Ho_Chi_Minh**. Nhánh: `change_markdown_style`; mốc code được rà soát: `f9206a8`.

Chuẩn phạm vi: [PROJECT_SPEC.md](../../PROJECT_SPEC.md). Skill đã áp dụng: [technical-interview-assistant](../../.agents/skills/technical-interview-assistant/SKILL.md) và UI/UX Pro Max.

**Trạng thái:** đã đọc code, tái hiện nguyên nhân và chốt yêu cầu qua trả lời của người dùng. Đây là tài liệu để triển khai và nghiệm thu; các thay đổi logic V3 trong tài liệu **chưa được áp dụng**.

## 1. Yêu cầu đã chốt

| Chủ đề | Quy tắc đã xác nhận |
| --- | --- |
| Quỹ học | Chọn số giờ học **trong một ngày**, số ngày có thể học mỗi tuần và số tuần mục tiêu. |
| Ngày học | Không bắt chọn thứ. Hệ thống sinh ngày cụ thể cho từng buổi; bỏ lỡ buổi thì cập nhật ngày học tiếp theo. |
| Nội dung một buổi | Có thể học nhiều bài, kết hợp đọc, thực hành/hoạt động học hiện có và ôn điểm cần củng cố theo quỹ ngày. |
| Ưu tiên | Ưu tiên phần quan trọng và điểm cần củng cố có bằng chứng, nhưng phải học tiên quyết trước. |
| Toàn bộ lộ trình | Xét toàn bộ **12 lesson Python hoặc 24 lesson Java** của ngôn ngữ đã chọn, gồm cả phần nâng cao/tùy chọn. |
| Không đủ thời gian | Chọn nội dung quan trọng trước trong thời hạn người dùng đưa ra; **không bắt học hết, không tự kéo dài hạn**. Phần chưa xếp phải được liệt kê rõ. |
| Sau phỏng vấn | Ghi lại điểm cần cải thiện từ kết quả đã chấm; áp dụng vào **ngày học tiếp theo**, không chen việc vào ngày đang học. |
| Xong sớm | Kết thúc khi công việc đã hoàn thành; không giãn thành mỗi tuần một bài để lấp đủ thời hạn. |

### Cách hiểu thống nhất của “toàn bộ”

“Toàn bộ” là **tập nội dung được xét để lựa chọn**, không phải cam kết hoàn thành tất cả trong một thời hạn thiếu khả thi. Ví dụ có thể xét 12 lesson Python, xếp được 7 lesson/phần bài theo ưu tiên, giữ 5 lesson/phần bài còn lại trong danh sách chưa xếp. Không được báo “đã học hết lộ trình” khi chỉ hoàn thành 7 phần được xếp.

Quy tắc này cập nhật yêu cầu ban đầu “phải học hết” theo câu trả lời mới nhất: **ưu tiên việc quan trọng trong thời gian có, không cần học hết**.

### Các điều phải bảo toàn

- Bài làm trước lịch vẫn hiện Đã hoàn thành tại vị trí đã gán, không bị chèn vào hôm nay.
- Buổi đang học và tiến độ đã lưu không bị đổi bởi kết quả phỏng vấn vừa về.
- Giữ nút sang ngày học tiếp theo, chống bấm hai lần, thông báo hoàn thành và tùy chọn giảm chuyển động.
- Ngày luyện phỏng vấn/chuỗi hoạt động và ngày học tự đánh dấu là hai chỉ số riêng.
- Nguồn nội dung, rubric, bài nộp và điểm chấm gốc giữ nguyên.

## 2. Code đã đọc và nguyên nhân lỗi

| Mức | Phát hiện | Bằng chứng trong code | Hậu quả |
| --- | --- | --- | --- |
| P0 | Lịch chia bằng chỉ số nhiệm vụ | `LearningJourney._spread_weeks`: `week = index * weeks // len(tasks) + 1` | Cố trải một tập ít nhiệm vụ ra toàn bộ số tuần, làm lịch thưa. Đây là phép chia tất định, không phải random, nhưng không phù hợp yêu cầu học. |
| P0 | Số buổi bị giảm theo số việc | Cũng trong `_spread_weeks`: `sessions = min(days, len(work))` | Tuần có một việc chỉ có một buổi dù chọn 6 ngày/tuần. |
| P0 | Quỹ giờ không ảnh hưởng cách đóng buổi | `_spread_weeks` nhận `budget` nhưng không dùng để phân bổ | 30 phút và 120 phút có thể nhận cùng lịch. Không thể tạo buổi nhiều hoạt động theo năng lực thời gian. |
| P0 | Có hai cách tính lịch không thống nhất | `LearningPathService.plan` phân bổ theo quỹ giờ/tuần; `LearningJourney` thay bằng lịch theo số việc | `schedule`, `weekly_tasks`, `feasibility` và trạng thái bài có thể mâu thuẫn. |
| P0 | Trạng thái được ép thành scheduled | `LearningJourney.select_study_day` đổi tất cả `ordered_lessons[].status` thành `scheduled` | Che mất phần chưa xếp/thời hạn thiếu; không chứng minh được bao phủ thật. |
| P0 | Hồ sơ thay đổi nhưng lịch không tính lại ưu tiên | `EvaluationService._refresh_profile_after_completion` đã gọi cập nhật hồ sơ; `LearningJourney.project` chỉ chiếu tiến độ lên lịch đã lưu | Có kết quả phỏng vấn mới nhưng bài cần củng cố chưa được ưu tiên vào các ngày tới. |
| P0 | Chữ ký lịch thiếu tín hiệu quan trọng | `schedule_signature = ['tasks-v2', language, configured_weeks, days]` | Không bao gồm hồ sơ, phiên bản nội dung, phạm vi và chính sách phân lịch; tái sử dụng lịch cũ sai ngữ cảnh. |
| P1 | Quỹ ngày lấy từ mục tiêu luyện phỏng vấn | `pace()` dùng `hours_per_week / goal.weekly_days`; Model chỉ có `hours_per_week` | Không có thiết lập ngày học riêng; ngày đọc/học bị trộn với ngày nộp câu phỏng vấn. |
| P1 | “Toàn bộ” thực tế bị giới hạn bởi track | `LearningPathService.plan`: `catalog.tracks[request.track]`; `explicit` còn được xử lý trước `full_track` | Nhãn UI chưa nói rõ tại sao chọn toàn bộ mà thiếu bài trong catalog. |
| P1 | Trường hợp mặc định dẫn vào phạm vi củng cố | Khi chưa có kế hoạch, UI có thể đặt `confirmed_gaps`; `configure&results` cũng chọn chế độ này | Có thể chỉ xét một chặng nhỏ; phải cho người dùng thấy phạm vi thật trước Áp dụng. Không kết luận đây là chế độ của tài khoản trong ảnh nếu chưa đọc kế hoạch đó. |
| P1 | Chỉ số buổi thay vì ngày cụ thể | `study_day_index`, `week`, `day`; UI hiện khoảng ngày tuần nhưng chưa có hợp đồng ngày cho từng buổi | Không có quy tắc rõ để dời buổi bị bỏ lỡ. |
| P1 | Test hiện tại chấp nhận lịch thưa | Test fixture ít nhiệm vụ kiểm tra chia đều theo tuần và bảo toàn phút | Test có thể xanh trong khi trải nghiệm một tuần/một việc vẫn sai. |

### 2.1. Số liệu catalog thực tế

Đọc trực tiếp `data/learning/*_backend_v1.json` trong lần rà soát này:

| Ngôn ngữ | Phạm vi hiện tại | Lesson | Unit | Practice |
| --- | --- | ---: | ---: | ---: |
| Python | foundation | 3 | 9 | 6 |
| Python | backend | 8 | 24 | 16 |
| Python | toàn catalog/advanced | 12 | 36 | 24 |
| Java | foundation | 11 | 36 | 22 |
| Java | backend | 23 | 75 | 46 |
| Java | toàn catalog/advanced | 24 | 78 | 48 |

Lesson là bài/chủ đề lớn; unit là phần học; task là hoạt động cụ thể; session là buổi học. Một task không đồng nghĩa một lesson. Không đặt quy tắc cứng “mỗi buổi phải học ít nhất hai lesson lớn”, vì có phần thực hành dài hoặc tiên quyết chưa đủ. Cần đóng nhiều hoạt động vừa sức vào một buổi khi có nội dung sẵn sàng.

### 2.2. Tái hiện đã chạy

Gọi trực tiếp `_spread_weeks` với **24 task, 8 tuần, 6 ngày/tuần**:

```text
budget = 30  -> số buổi mỗi tuần: 3, 3, 3, 3, 3, 3, 3, 3
budget = 120 -> số buổi mỗi tuần: 3, 3, 3, 3, 3, 3, 3, 3
signature   -> ['tasks-v2', 'python', 8, 6]
8 task / 8 tuần / 6 ngày -> số buổi mỗi tuần: 1, 1, 1, 1, 1, 1, 1, 1
```

Hai quỹ ngày khác nhau trả cùng lịch; cả hai không sử dụng đủ cấu hình 6 ngày. Với ít task hơn, phép chia còn tạo tuần trống hoặc tuần chỉ có một buổi. Không cần dùng dữ liệu thật của tài khoản để tái hiện lỗi này.

## 3. Kiến trúc đích và ranh giới MVC-S

| Thành phần | Trách nhiệm |
| --- | --- |
| Model | Yêu cầu học V3, hoạt động, buổi có ngày, phiên bản lịch, lý do ưu tiên, phần chưa xếp và sự kiện dời lịch. |
| `LearningPathService` | Xác định tập bài được xét, điểm ưu tiên, đồ thị tiên quyết và lý do. Không tạo thêm một lịch độc lập cạnh lịch buổi. |
| `StudySchedulerService` mới | Nguồn duy nhất để đóng buổi, gán ngày, chọn phần phù hợp thời hạn và xếp lại tương lai. Hàm thuần nhận clock/snapshot đầu vào. |
| `LearningJourney` | Phối hợp kế hoạch với tiến độ, ngày hiện tại và câu phỏng vấn đã gán; không chứa thêm thuật toán chia tuần thứ hai. |
| `StudyReplanService` mới | Ghi nhận cải thiện sau đánh giá, đánh dấu lịch cần cập nhật, tạo revision cho phần chưa học từ ngày kế tiếp. |
| Controller | Kiểm tra quyền sở hữu, request, preview/apply, revision, CAS và lỗi có thể thử lại. |
| View | Form giờ/ngày + ngày/tuần; lịch tuần/buổi theo DTO; trạng thái cập nhật và giải thích ưu tiên. Không tự tính lịch bằng JavaScript. |

Dùng `PROJECT_SPEC.md` hiện hành làm chuẩn. Skill technical-interview-assistant được áp dụng cho phân rã, tính tất định, nguồn bằng chứng và kiểm thử; các ví dụ sandbox/live coding cũ trong skill không mở rộng phạm vi hiện tại. Không thêm chấm điểm bằng LLM hay nội dung code ngoài phạm vi để lấp buổi trống.

## 4. Thiết lập và hợp đồng dữ liệu V3

### 4.1. Đầu vào cần có

| Trường đề xuất | Ý nghĩa |
| --- | --- |
| `schema_version = study-plan/3` | Phân biệt dữ liệu V3 với `hours_per_week` cũ. |
| `language` | Python hoặc Java; không trộn catalog hai ngôn ngữ. |
| `scope_mode` | `full_catalog`, `selected_track` hoặc `confirmed_gaps`; trường hợp người dùng chọn Toàn bộ dùng `full_catalog`. |
| `daily_study_minutes` | Giá trị chuẩn lưu trữ; UI nhập số giờ/ngày rồi chuyển về phút. |
| `study_days_per_week` | Số ngày học 1–7, độc lập mục tiêu ngày luyện phỏng vấn. |
| `requested_weeks`, `start_date` | Thời hạn mong muốn và ngày bắt đầu ở múi giờ Việt Nam. |
| `prioritize_gaps` | Bật ưu tiên điểm cần củng cố; không thu hẹp phạm vi toàn bộ thành chỉ còn điểm thiếu. |
| `use_jd`, `jd_analysis_id` | Giữ dữ liệu JD nếu người dùng chọn; không tự yêu cầu nhập mới. |

Đề xuất UI số giờ/ngày có preset 0,5 / 1 / 1,5 / 2 / 3 giờ và giá trị tùy chỉnh; giới hạn kỹ thuật đặt một nơi trong Model, không hard-code khác nhau giữa JS/API. Không hiển thị số phút/giờ như thành tích học thực tế. Phạm vi giá trị cụ thể phải được ghi thành contract khi làm LP-02.

Không tự đổi `PracticeGoal.weekly_days` khi sửa số ngày học. Có thể dùng giá trị đó để điền gợi ý lần đầu, nhưng bản thiết lập học phải lưu riêng sau xác nhận.

### 4.2. Đầu ra cần có

- `plan_id`, `plan_revision`, `planner_version`, `policy_version`, `catalog_version`.
- `profile_fingerprint`, `progress_fingerprint`, `settings_fingerprint`; hash nội dung đã chuẩn hóa, không lấy thời gian đọc hiện tại làm version.
- `scope_lesson_ids`, `scheduled_lesson_ids`, `completed_lesson_ids`, `unscheduled_items` và lý do.
- `sessions[]`: `session_id`, `scheduled_date`, `original_date`, `status`, `task_occurrences[]`.
- `task_occurrence_id` riêng với `content_item_key`; loại bài, lesson/unit/resource nguồn, trạng thái, prerequisite, lý do ưu tiên và mức khối lượng tham khảo.
- `improvement_notes[]`: kỹ năng/tiêu chí cần cải thiện, câu giải thích ngắn, tham chiếu phiên/bài nộp/evaluation/version, thời điểm có hiệu lực.
- `replan_status`, `pending_profile_fingerprint`, `last_replan_reason`, tóm tắt thay đổi.
- Phân biệt `scheduled_work_completed` và `full_catalog_completed`.

Phần tiến độ chia nhỏ phải có định danh ổn định. Nếu chia một hoạt động lớn thành milestone thì hoàn thành một milestone không được đánh dấu cả project xong; đánh dấu toàn lesson vẫn là thao tác tự báo cáo riêng. Không sinh nhiều bản sao cùng một nội dung để lấp lịch.

## 5. Thuật toán đề xuất

### 5.1. Phân rã và trừu tượng hóa

1. Chốt phạm vi: Toàn bộ lấy tất cả 12/24 lesson; phạm vi thu hẹp lấy tập được chọn và tiên quyết.
2. Tách lesson thành hoạt động có ý nghĩa từ unit/readings/practices đã có, khử trùng tài nguyên, giữ provenance và liên kết Mở đúng nội dung.
3. Mô hình hóa đồ thị có hướng: tiên quyết giữa lesson và thứ tự đọc/thực hành trong bài. Phát hiện chu trình trước khi lưu.
4. Tách hoạt động đã xong, buổi đang học và phần tương lai được phép xếp lại.

Task dài chỉ được chia theo mục học, tài nguyên hoặc milestone nội dung đã xác định. Không cắt tùy tiện “phần 1 = 1 phút” vì dư ngân sách. Task lớn chưa có cấu trúc chia cần đánh dấu `needs_content_breakdown`, hoặc xếp thành hoạt động nhiều buổi với tiến độ milestone thật.

### 5.2. Nhận diện mẫu và ưu tiên

Tận dụng ánh xạ kỹ năng/criterion sang lesson và công thức hiện có:

```text
P(l) = 45 * gap_rubric + 30 * JD_relevance + 15 * replay_signal + 10 * uncertainty
```

Đây là trọng số chính sách hiện tại, không phải xác suất đậu phỏng vấn hoặc công thức đã được chứng minh tối ưu. Kiểm thử/đánh giá có thể điều chỉnh version chính sách sau này.

Thứ tự chọn trong các hoạt động **đã đủ tiên quyết**:

1. Phần giải quyết điểm cần củng cố đã có bằng chứng; nền tảng còn thiếu của phần đó được kế thừa ưu tiên.
2. Mức ưu tiên P(l) và mức độ liên quan đến mục tiêu.
3. Thứ tự chương trình; dùng task ID ổn định để phá hòa.

Trạng thái chưa đủ bằng chứng không được coi là điểm 0 hoặc điểm yếu đã xác nhận. Dùng hoạt động kiểm chứng ngắn nếu có nội dung được duyệt. Tự đánh dấu đã học chỉ hoàn thành lịch, không tự biến thành năng lực đã xác minh.

### 5.3. Đóng một buổi học

Không chia đều **tổng số task cho số tuần**. Với từng ngày học thực:

1. Tạo quỹ định hướng từ giờ/ngày.
2. Lấy các hoạt động sẵn sàng theo ưu tiên/tiên quyết; kết hợp đọc, thực hành và ôn phù hợp mục tiêu.
3. Dùng khối lượng tham khảo ở cấp hoạt động, có khoảng bất định, để tránh nhồi quá nhiều. Không coi tổng thời lượng catalog là con số chính xác về người học.
4. Tiếp tục thêm hoạt động trong quỹ; không đóng buổi chỉ vì đã lấy một lesson/task.
5. Có thể chuyển sang phần của lesson kế tiếp nếu đủ tiên quyết và còn sức chứa; không giới hạn một lesson/buổi.
6. Nếu chỉ còn task dài, dùng milestone thật hoặc nêu rõ vì sao buổi đó tập trung vào một hoạt động lớn.
7. Nếu chưa có task đủ tiên quyết, xử lý tiên quyết trước; không bỏ trống buổi trong khi còn việc nền tảng hợp lệ.

Quỹ giờ là tham số định hướng khối lượng, không phải đồng hồ đo học thực. Giá trị tham khảo cần có nguồn hoặc mức tin cậy; tránh đưa thời lượng quá chính xác ra card. Các hệ số đệm/khối lượng phải cấu hình và được kiểm chứng bằng fixture thực tế, không gắn số tùy ý trong View.

Ví dụ fixture nghiệm thu: buổi 2 giờ có nhiều phần đọc và thực hành ngắn đã sẵn sàng thì phải nhận nhiều hoạt động, có thể từ nhiều lesson. Buổi 30 phút với một hoạt động dài hợp lệ có thể chỉ chứa hoạt động đó; phải có lý do, không áp một số lượng lesson tối thiểu giả tạo.

#### Quy tắc cụ thể của vòng chọn hoạt động

- Mỗi hoạt động có khối lượng tham khảo/khoảng ước lượng và độ tin cậy; ưu tiên dùng nguồn ở cấp unit/milestone. Không lấy tổng giờ lesson chia đều để khẳng định người học cần chính xác từng ấy phút.
- Hàng đợi sẵn sàng sắp theo tầng gap đã xác nhận, điểm P, vị trí chương trình và ID; mỗi lần lấy phải kiểm tra tiên quyết cùng phiên bản tiến độ.
- Lấy hoạt động ưu tiên cao phù hợp phần sức chứa còn lại. Nếu hoạt động đầu quá lớn thì thử milestone có sẵn; nếu không chia được thì tìm hoạt động sẵn sàng khác phù hợp, ghi lý do hoạt động lớn chưa xếp.
- Sau khi thêm hoạt động, cập nhật sức chứa dự kiến và những hoạt động tiếp theo được mở theo thứ tự kế hoạch; tiếp tục vòng lặp. Chỉ đóng buổi khi hết nội dung hoặc không còn hoạt động phù hợp, không đóng theo hạn ngạch một task.
- Dành phần đệm khối lượng có cấu hình để phản ánh sai số ước lượng; hệ số cụ thể phải được chọn và ghi vào policy bằng fixture, không giấu trong CSS/JS. Một hoạt động dài không được xếp quá tải rồi coi quỹ giờ là đã đáp ứng.
- Việc tìm ứng viên phải hữu hạn và tất định; ghi `unfilled_reason` khi còn sức chứa mà không thể thêm task. Ưu tiên phần quan trọng nhưng không tuyên bố đây là nghiệm tối ưu toán học cho mọi người học.

Ví dụ 60 task thực không cần bị trải thành 48 buổi chỉ vì chọn 8 tuần × 6 ngày. Nếu đóng buổi hợp lý hoàn thành sau 20 buổi thì kết thúc ở đó. Muốn mỗi buổi có nhiều hoạt động phải đóng theo khối lượng/tiên quyết, không tăng số bản sao hoặc kéo dài mỗi task để đủ tuần.

### 5.4. Gán ngày và xử lý thời hạn

- Sinh ngày từ `start_date`, số tuần và số ngày/tuần, không cần chọn thứ. Phân bố các ngày tương đối đều trong mỗi khoảng 7 ngày và lưu ngày cụ thể.
- Quy tắc ngày phải tất định, ví dụ offset `floor(i * 7 / D)` với i từ 0 đến D−1, sau đó lọc ngày đã qua. Đây là quy tắc đề xuất cần được chốt thành contract/test ở LP-04.
- Lấp các buổi theo khối lượng phù hợp trước; không cố giãn task ra toàn bộ số tuần.
- Hết thời hạn: phần ưu tiên thấp chưa phù hợp được đưa vào `unscheduled_items`, kèm lý do; không biến thành hoàn thành hay xóa khỏi phạm vi.
- Xong sớm: dừng xếp thêm; lịch cho thấy đã kết thúc phần được giao. Không thêm bài lặp hay ôn không có mục tiêu để lấp chỗ.
- Toàn bộ = 12/24 lesson trong tập xét. Hiển thị số bài được xếp và phần còn ngoài kế hoạch trước Áp dụng.

### 5.5. Buổi bị bỏ lỡ

1. Lấy ngày hiện tại theo giờ Việt Nam. Buổi ở quá khứ còn việc chưa xong là missed/partial, không tự đánh dấu đã học.
2. Giữ nguyên các task đã xong; dời phần chưa xong sang ngày học khả dụng kế tiếp.
3. Đóng lại khối lượng tương lai; không ghép hai buổi đầy vào một ngày gây quá tải.
4. Giữ hạn cuối đã xác nhận. Nếu mất sức chứa thì đưa phần ưu tiên thấp ra danh sách chưa xếp, cho biết lý do; không lặng lẽ kéo dài hạn.
5. Lưu ngày cũ, ngày mới, lý do và revision. Cùng ngày/revision reconcile nhiều lần phải cho cùng kết quả.
6. Nếu toàn bộ hạn đã qua, báo cần thiết lập lại; không sinh lịch trong quá khứ hoặc tự mở thêm tuần.

### 5.6. Pseudocode tổng thể

```text
build_plan(settings, catalog, evidence, progress, frozen_sessions, as_of_date):
    scope = resolve_scope(settings, catalog)
    graph = build_meaningful_activities(scope, catalog)
    assert_valid_dependencies(graph)
    priority = derive_evidence_priorities(evidence, settings)
    dates = generate_study_dates(settings, as_of_date)
    preserve(completed_occurrences, current_in_progress_session)
    ready = dependency_ready_queue(graph, progress, priority)

    for date in dates:
        if no remaining required/approved review activities: break
        session = pack_meaningful_work(ready, settings.daily_capacity)
        explain_unfilled_capacity_if_needed(session, ready)
        assign(date, session)
        update_dependencies_for_planned_order()

    unscheduled = remaining_work_with_reasons()
    validate_coverage_no_duplicates_dates_capacity_and_frozen_items()
    return preview_with_revision_and_coverage()
```

Trong preview, tiên quyết được phép hoàn thành ở buổi trước **theo kế hoạch**, không bị ghi là đã học thật. Khi thực thi, nếu buổi trước chưa xong thì xử lý carry-over/khóa mở hợp lý; không coi lịch dự kiến là tiến độ thực.

## 6. Khi nào thuật toán chạy

| Sự kiện | Hành vi |
| --- | --- |
| Chỉnh input trong form | Cập nhật phần tóm tắt/validation; không ghi đè lịch đang học. |
| Xem trước | Tạo phương án đầy đủ từ setting/evidence/progress mới nhất, chưa lưu thay lịch. |
| Áp dụng | Kiểm tra fingerprint preview và CAS; lưu revision rồi tải DTO lịch mới. |
| Hoàn thành hoặc bỏ hoàn thành | Ghi tiến độ, cập nhật trạng thái đúng task; không trộn bài tương lai vào hôm nay. |
| Sang ngày học tiếp theo | Kiểm tra buổi hiện tại, áp dụng note có hiệu lực, reconcile bỏ lỡ nếu cần rồi chọn đúng buổi kế. |
| Phiên phỏng vấn kết thúc và có kết quả hợp lệ | Cập nhật hồ sơ + note cần cải thiện; đánh dấu phần tương lai cần xét lại. Không đổi buổi đang học. |
| Sang ngày Việt Nam mới/quay lại app | Kiểm tra date/fingerprint; nếu có missed/pending update thì reconcile có lưu revision, không chỉ đổi nhãn ngày trên trình duyệt. |
| Mở tuần/buổi | Chỉ đổi hiển thị; không sinh lịch mới hoặc thay độ ưu tiên. |
| GET active | Đọc trạng thái/revision và báo pending nếu cần. Không rebuild tùy ý làm lịch nhảy sau mỗi lần đọc. |

## 7. Cập nhật sau mỗi phiên phỏng vấn

Pipeline hiện có đã refresh hồ sơ khi kết quả hoàn tất và phiên ở trạng thái kết thúc hợp lệ. Cần nối tiếp từ đây, không viết bộ chấm mới:

```text
evaluation commit -> competency profile refresh
                  -> improvement notes with evidence refs
                  -> mark future schedule pending
                  -> reconcile from next eligible study date
                  -> CAS save new schedule revision + change summary
```

- Coordinator phải xét cả hai thứ tự sự kiện: chấm xong rồi phiên mới kết thúc, hoặc phiên kết thúc rồi chấm mới xong. Hook cả mốc hoàn tất phiên và hoàn tất evaluation vào cùng phép kiểm tra readiness/idempotency, vì callback hồ sơ hiện chỉ xử lý phiên đã kết thúc.
- Ghi note từ tiêu chí/phản hồi đã lưu; mỗi note có session ID, answer revision, evaluation ID/version và kỹ năng. Không suy diễn từ bản nháp hoặc phiên chỉ mở rồi thoát.
- Nếu kết quả còn chờ/chấm lỗi: tiếp tục lịch hợp lệ hiện có; ghi trạng thái chờ. Không biến thiếu kết quả thành điểm yếu.
- Gom cập nhật của một phiên để tránh xáo lịch sau từng câu. Khi retry có kết quả mới thì fingerprint mới được xem xét lại.
- Dùng fingerprint tập evaluation hợp lệ mới nhất và chính sách để chống xử lý lặp. Model hồ sơ hiện đã có `latest_evaluation_id/version`, `latest_answer_ref`, `latest_session_id`, `selection_priority`; chưa có một trường version lịch tự động gắn với chúng.
- Buổi hôm nay/đang học, task đã xong và bài làm trước lịch được giữ nguyên. Phần chưa học từ ngày học tiếp theo mới được đổi ưu tiên.
- Cập nhật đến muộn sau khi ngày tiếp theo đã bắt đầu sẽ áp dụng vào buổi tương lai chưa bắt đầu; không chen việc vào buổi đang học.
- Nếu đã kết thúc thời hạn, chỉ hiển thị note và phương án mới để người dùng thiết lập, không tự kéo dài lịch.
- Ghi marker pending có thể phục hồi trên SQLite; dùng worker/coordinator hiện có hoặc tác vụ nội bộ đơn giản, không cần dịch vụ queue mới. Có retry hữu hạn và đường phục hồi khi mở lại app.
- Lỗi replan không được rollback bài chấm đã commit hoặc làm mất lịch trước đó.

## 8. UI thiết lập và lịch

Áp dụng UI/UX Pro Max: label rõ đơn vị, giữ input khi lỗi, trạng thái đang xử lý/thành công/lỗi; không bắt nhập lại vì submit thất bại.

### Form

1. Phạm vi: Toàn bộ lộ trình / Theo track / Cần củng cố; ghi số lesson thực tế.
2. Số tuần mục tiêu và ngày bắt đầu.
3. Số ngày có thể học/tuần, 1–7.
4. Số giờ học/ngày; bỏ nhãn và preset quỹ giờ/tuần cũ.
5. Tóm tắt, ví dụ: `6 ngày/tuần · 2 giờ/ngày · 8 tuần`.
6. Preview cho biết phần được ưu tiên, phần chưa xếp và lý do; Áp dụng có phản hồi rõ.

### Lịch và nhiệm vụ

- Ô tuần giữ tên tuần/khoảng ngày, không trả lại số phút cứng trên card.
- Danh sách buổi có ngày cụ thể, ví dụ `Buổi 2 · 16/12`, số hoạt động và trạng thái.
- Nội dung bên phải có thể gồm nhiều lesson, tag Đọc/Thực hành/Ôn củng cố, lý do ngắn và nút Mở.
- Có note `Ưu tiên ngày tới: ...` sau phỏng vấn và thông báo ngắn khi lịch đã cập nhật.
- Buổi dời ngày hiện ngày mới và lý do; có thể xem ngày gốc trong chi tiết, không cần đọc nhiều chữ trên card.
- Khi hết phần được xếp nhưng còn bài ngoài kế hoạch: báo `Đã hoàn thành kế hoạch hiện tại`, kèm số bài còn lại. Chỉ báo hoàn thành toàn bộ catalog khi thật sự đạt điều kiện đó.
- Giữ theme/font/sidebar hiện tại, ngôn ngữ VI/EN, trạng thái xanh/xám, Markdown đã sửa và hỗ trợ mobile/bàn phím.

## 9. Migration và tương thích

- Không đọc `8 giờ/tuần` cũ thành `8 giờ/ngày`. Khi mở form cũ, quy đổi đề xuất theo số ngày cũ và cho người dùng xác nhận thiết lập mới; trường hợp số ngày không rõ thì hỏi lại trong form.
- Không clamp tổng quy đổi về 40 giờ/tuần theo giới hạn Model cũ; V3 kiểm tra giờ/ngày và ngày/tuần theo contract riêng.
- Tách ngày học khỏi mục tiêu nộp bài phỏng vấn. Giữ ngày luyện, streak và lịch sử cũ.
- Kế hoạch cũ vẫn mở được trước khi nâng cấp; tiến độ và buổi đang học được giữ khi áp dụng V3.
- Giữ `content_item_key` cũ để bảo toàn lesson/unit/practice đã hoàn thành. Thêm occurrence ID cho hoạt động ôn/milestone thật để không hoàn thành tất cả lần ôn chỉ bằng một tick.
- Lưu JSON version rõ; chỉ thêm bảng/cột khi cần marker replan bền vững hoặc query. Repository SQLite và memory phải cùng contract.
- Tiếp tục CAS của `save_active_plan`; không reset DB, không xóa phiên/bài nộp, không sửa rubric hoặc seed để giải quyết lỗi lịch.
- Khi triển khai phải cập nhật tài liệu luồng `LEARNING_PATH_GOAL_FLOW.md`, hai MD lịch trước đó và consumer API cùng fixture; tài liệu này là thiết kế đích mới nhất, không giả định tài liệu cũ đã phản ánh V3.

## 10. Các nhiệm vụ triển khai

Các mã LP dưới đây là work item của kế hoạch sửa này, không phải task đã tồn tại trong backlog. Liên quan chủ đề X09/X10 của `TASK_BREAKDOWN.md`.

| Mã | Việc cần làm | Layer/file chính | Phụ thuộc | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| LP-01 | Ghi regression fixture tái hiện lịch thưa và phạm vi sai | `test/service`, `test/Control` | Không | Test mới phải thất bại với code hiện tại vì đúng nguyên nhân, không chỉ so cấu trúc DOM. |
| LP-02 | Chốt Model V3, đơn vị quỹ ngày, scope và migration | `Model/learning_path.py`, repository protocol, tài liệu contract | LP-01 | Phân biệt rõ giờ/ngày, ngày học/tuần, thời hạn, 12/24 scope; tương thích dữ liệu cũ. |
| LP-03 | Tách chọn nội dung/priority khỏi phân lịch cũ | `learning_path_service.py` | LP-02 | Một tập bài được xét đúng; Kahn/ready queue bảo toàn tiên quyết; full scope không bị explicit target âm thầm thu hẹp. |
| LP-04 | Tạo graph hoạt động và bộ sinh ngày | `StudySchedulerService` mới | LP-02, LP-03 | Task có ý nghĩa, không nhân bản; ngày tất định đúng số ngày/tuần và hạn; chu trình báo lỗi. |
| LP-05 | Đóng buổi theo quỹ ngày, ưu tiên và khả năng học | Scheduler mới | LP-04 | Có nhiều hoạt động/lesson khi phù hợp; không quota một task/buổi; phần chưa xếp có lý do, không tự giãn hạn. |
| LP-06 | Giữ tiến độ và ngày đang học; dời buổi bỏ lỡ | `learning_journey.py`, scheduler, repo | LP-05 | Làm trước lịch không bị chèn hôm nay; dời phần chưa xong, không dồn quá tải; reconcile idempotent. |
| LP-07 | Ghi improvement notes + fingerprint sau evaluation | `evaluation_service.py`, `competency_profile_service.py`, mốc kết thúc phiên và coordinator | LP-02, LP-03 | Không dùng nháp/lỗi chấm làm bằng chứng; retry không tạo note/lịch trùng. |
| LP-08 | Xếp lại tương lai từ ngày kế tiếp | `StudyReplanService`, repo | LP-05, LP-06, LP-07 | Giữ buổi đang học/đã xong; ưu tiên mới được áp dụng đúng ngày; lỗi giữ lịch cũ. |
| LP-09 | API preview/apply/active/reconcile/advance thống nhất | `learning_path_controller.py`, `main.py`, `api_client.js` | LP-06, LP-08 | Owner scope, fingerprint preview, CAS, chống apply/advance lặp; DTO là nguồn duy nhất cho View. |
| LP-10 | Sửa form giờ/ngày + ngày/tuần và phạm vi | `templates/learning_path.html`, `learning_path.js` | LP-02, LP-09 | Nhãn/preset/request đúng đơn vị; giữ input khi lỗi; preview chỉ rõ phần chưa xếp. |
| LP-11 | Sửa lịch ngày, note ưu tiên và trạng thái hoàn thành | View CSS/JS/template | LP-09, LP-10 | Ngày từng buổi đúng, lý do ngắn, lịch thật đổi sau Apply; không báo hoàn thành catalog khi còn bài ngoài kế hoạch. |
| LP-12 | Tích hợp kiểm thử và nghiệm thu dữ liệu thật dạng fixture | Toàn luồng + tài liệu | LP-01–LP-11 | Qua ma trận kiểm thử dưới đây; ảnh desktop/mobile; lưu báo cáo trước/sau và giới hạn còn lại. |

Không làm LP-10/LP-11 bằng cách đổi nhãn UI trước khi LP-02–LP-09 đã thống nhất logic; tránh có ba bộ lịch khác nhau cùng tồn tại.

Thứ tự giao hàng: **Regression + contract → scheduler thuần → tiến độ/ngày → evidence/replan → API → UI → nghiệm thu**. Mỗi bước có test tương ứng trước khi ghép bước sau.

## 11. Ma trận kiểm thử nghiệm thu

| Nhóm | Ca kiểm thử bắt buộc | Kết quả mong đợi |
| --- | --- | --- |
| Cấu hình | Đổi 1h/ngày thành 2h/ngày, giữ cùng dữ liệu | Khối lượng buổi có thay đổi hợp lý trong fixture; không trả cùng một task do bỏ qua tham số. |
| Cấu hình | 2/4/6/7 ngày mỗi tuần | Sinh đúng lịch ngày và công suất phù hợp, không lấy số việc tuần làm số ngày đã chọn. |
| Cấu hình | Đổi 4→8 tuần rồi Apply | Revision/settings/DTO đều mới; ưu tiên và phần được xếp được tính lại, không chỉ đổi số ô tuần. |
| Cấu hình | Hủy/validation/server lỗi | Giữ lịch cũ và input đang nhập; không lưu nửa chừng. |
| Scope | Python Toàn bộ, Java Toàn bộ | Tập xét đúng 12 và 24 lesson ở catalog hiện hành. |
| Scope | Quỹ quá ít | Giữ phần quan trọng trong thời hạn; có danh sách chưa xếp; không ghi tất cả scheduled. |
| Scope | Có `target_lesson_ids` cũ cùng full mode | Không âm thầm hẹp scope; xử lý migration/validation rõ. |
| Tiên quyết | Gap quan trọng nhưng thiếu nền tảng | Nền tảng cần thiết đi trước; có lý do kế thừa ưu tiên. |
| Tiên quyết | Graph chu trình hoặc ref không tồn tại | Báo lỗi có thể sửa; không lưu lịch lỗi hay vòng lặp vô hạn. |
| Độ dày buổi | Fixture 2h với nhiều task nhỏ sẵn sàng | Nhận nhiều hoạt động có ích, có thể nhiều lesson; không dừng sau task đầu. |
| Độ dày buổi | Task dài không chia được theo nội dung | Milestone thật/carry-over hoặc giải thích; không tạo phần 1 phút và không giả hoàn thành. |
| Độ dày buổi | Chỉ còn ít nội dung, thời hạn dài | Xong sớm thì dừng, không rải một task/tuần cho hết hạn. |
| Tiến độ | Hoàn thành lesson tương lai | Giữ trạng thái Đã hoàn thành ở đúng lịch; hôm nay không đổi danh sách. |
| Tiến độ | Hoàn thành một milestone | Chưa đánh dấu toàn project/lesson nếu còn phần chưa xong. |
| Tiến độ | Bỏ đánh dấu | Khôi phục phần việc hợp lý, không sửa bài phỏng vấn/điểm lịch sử. |
| Chuyển buổi | Chuyển sớm, click kép, tab cũ | Từ chối khi chưa xong; tối đa một lần chuyển cho revision, tải lại giữ buổi. |
| Ngày | Bỏ lỡ một buổi/chưa xong một phần | Dời đúng phần chưa xong, không double-book công suất; giữ ngày gốc và lý do. |
| Ngày | Bỏ lỡ nhiều ngày, mất sức chứa | Reprioritize trong hạn, phần dư vào chưa xếp; không tự tăng số tuần. |
| Ngày | Qua 00:00 VN, tháng/năm nhuận | Ngày buổi/tuần đúng, cùng input và clock ra cùng lịch. |
| Ngày | Toàn bộ hạn đã qua | Đề nghị thiết lập lại, không tạo nhiệm vụ trong quá khứ. |
| Phỏng vấn | Có gap mới sau phiên chấm xong | Note có nguồn; ngày đang học giữ nguyên; ngày học tới ưu tiên phần cải thiện. |
| Phỏng vấn | Đánh giá pending/failed/thiếu bằng chứng | Không gọi đó là điểm yếu mới; lịch cũ vẫn dùng được. |
| Phỏng vấn | Chấm trước khi kết thúc phiên và ngược lại | Cả hai thứ tự đều tạo note/cập nhật đúng một lần khi đủ điều kiện. |
| Phỏng vấn | Callback trùng, retry evaluation | Chỉ một revision/note cho cùng fingerprint; version mới được cập nhật đúng. |
| Phỏng vấn | Chấm xong muộn khi buổi tới đã bắt đầu | Chỉ đổi buổi tương lai chưa bắt đầu. |
| Toàn vẹn | Hai tab apply/replan/progress cạnh tranh | CAS không làm mất tiến độ; trạng thái cần tải lại rõ. |
| Toàn vẹn | Tài khoản B đọc/đổi lịch A | Bị từ chối; note/lịch/tiến độ không rò rỉ. |
| Phục hồi | Lỗi sau commit evaluation nhưng trước replan | Điểm và note có thể phục hồi; không mất lịch cũ, retry hữu hạn. |
| Hoàn thành | Xong phần đã giao nhưng còn bài chưa xếp | Báo hoàn thành kế hoạch hiện tại, không báo học hết 12/24 lesson. |
| UI | VI/EN, Markdown, mobile/bàn phím | Nhãn và ngày đúng; không tràn ngang, không raw key/Markdown; giữ focus. |
| UI | Mở tuần/buổi nhiều lần | Không gọi sinh lịch/replan chỉ vì xem; số liệu giống DTO. |
| Hồi quy | Badge đã làm, lịch sử, lưu/thoát, pháo hoa | Giữ những sửa cũ; không tính tự học là ngày nộp phỏng vấn. |

### Invariant phải kiểm tra bằng máy

- Cùng snapshot/setting/clock/policy cho cùng lịch; có tie-break ID ổn định.
- Mỗi hoạt động bắt buộc còn lại thuộc phần đã xếp hoặc phần chưa xếp; không mất im lặng, không nhân bản occurrence.
- Tiên quyết được xếp trước hoạt động phụ thuộc; preview không ghi thành hoàn thành thật.
- Không còn hoạt động sẵn sàng vừa sức chứa mà buổi bị đóng chỉ vì đủ một task.
- Ngày nằm trong hạn hoặc được báo rõ chưa xếp; chưa học không thành đã học vì ngày đã trôi qua.
- Replan giữ nguyên phần frozen và key tiến độ; không đổi scope ngôn ngữ.
- Completed-plan và completed-catalog có điều kiện khác nhau khi có backlog ngoài thời hạn.

### Fixture và lệnh kiểm tra

Không chỉ dùng fixture 4 task/8 tuần để xác nhận chất lượng lịch. Cần catalog Python/Java thực ở chế độ fixture, hồ sơ yếu/mạnh/chưa đủ bằng chứng, quỹ ngày khác nhau và chuỗi nhiều phiên phỏng vấn.

Đã chạy trong lần rà soát này:

```powershell
.venv/Scripts/python.exe -m pytest -q test/service/test_daily_schedule.py test/Control/test_study_day_completion.py --tb=short
```

Các test này là baseline/hồi quy; xanh không đồng nghĩa thuật toán lịch mới đã đúng. **Kết quả baseline: 5 passed trong 6,85 giây.** Không có test V3 mới nào được coi là đã triển khai trong lần rà soát này.

Các file test **dự kiến tạo** ở LP-01/LP-12: `test/service/test_study_scheduler_v3.py`, `test/service/test_study_replan.py`, `test/Control/test_study_schedule_v3.py` và script trình duyệt chuyên cho thay thiết lập/phỏng vấn/bỏ lỡ ngày. Chúng chưa tồn tại ở thời điểm viết tài liệu; không ghi kết quả giả cho các test V3.

Khi triển khai xong, chạy test theo từng thay đổi rồi các nhóm liên quan: learning path, practice goals, evaluation/profile, chuyển buổi và UI. Dùng `uv run --locked python -m pytest` theo quy chuẩn repo và bộ JS `node --test test/view/*.test.cjs`; lưu ảnh/trace và lỗi JS của kiểm tra desktop/mobile. Chỉ mở rộng kiểm tra khi có thay đổi hoặc lỗi mới.

## 12. Bản đồ file và tài liệu

- [Model lộ trình](../source/Model/learning_path.py)
- [Chọn bài/priority/tiên quyết](../source/service/learning_path_service.py)
- [Lịch hiện tại và chuyển buổi](../source/service/learning_journey.py)
- [Controller lộ trình](../source/Control/learning_path_controller.py)
- [Repository và CAS](../source/Model/repositories/learning_path_repository.py)
- [Evaluation và cập nhật hồ sơ](../source/service/evaluation_service.py)
- [Competency profile](../source/service/competency_profile_service.py)
- [Evaluation worker](../source/service/evaluation_queue.py)
- [Giao diện thiết lập/lịch](../source/view/templates/learning_path.html), [JS lộ trình](../source/view/static/js/learning_path.js)
- [Luồng mục tiêu cũ cần cập nhật khi triển khai](LEARNING_PATH_GOAL_FLOW.md)
- [Tài liệu lịch trước V3](WEEKLY_CALENDAR_AND_PRACTICE_CARDS.md), [tiến độ/chuyển ngày trước V3](STUDY_DAY_COMPLETION.md)

Bốn bước tư duy tính toán được thể hiện trong kế hoạch: **phân rã** lesson thành hoạt động; **nhận diện mẫu** điểm cần củng cố và lịch bị thưa; **trừu tượng hóa** graph/khối lượng/ngày/trạng thái; **thiết kế thuật toán** chọn ưu tiên, đóng buổi, gán ngày và replan tất định.
