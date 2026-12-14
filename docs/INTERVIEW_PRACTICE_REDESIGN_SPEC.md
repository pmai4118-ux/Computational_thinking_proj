# interviewUS · Đặc tả triển khai luồng luyện tập và theo dõi tiến bộ

> **Chuỗi và huy hiệu v4 · 14/12/2026** · [Quy tắc, ngưỡng và nghiệm thu](STREAK_BADGES_VERIFICATION.md) trên nền `9581259` thay thế các đề xuất cũ về chuỗi, huy hiệu và giao diện ở các mục 1.3, 2.1, 4.1–4.2 và phần kế hoạch PR. Giữ API Lộ trình và dữ liệu cũ.

> **Thay đổi phạm vi 14/12/2026** · [Nghiệm thu giao diện luyện tập](PRACTICE_UI_VERIFICATION.md) thay thế các yêu cầu và ảnh giao diện Lộ trình bên dưới. Đã gỡ trang này và các lối vào, giữ API và dữ liệu. Dashboard dùng thanh phần trăm theo tuần.

**Cập nhật 14/12/2026 · Hôm nay và Lộ trình học · nền `60b97c2`**

Đối chiếu [bàn giao](FLOW_REDESIGN_HANDOFF.md) với đặc tả và mã nguồn trên dev. Phạm vi hiện tại là hai trang và dữ liệu cấp cho chúng. Kế hoạch bốn PR bên dưới là lịch sử, không tiếp tục #50–#52. Các tiêu chí F bên dưới thay thế những chỉ dẫn cũ mâu thuẫn, kể cả phần chọn công nghệ dự phòng trong [luồng mục tiêu](LEARNING_PATH_GOAL_FLOW.md).

| Mâu thuẫn | Quyết định nghiệm thu |
|---|---|
| 1.1, 2.1, 2.6, 7 và D01 thu gọn Dashboard còn ba khối và chuyển lịch. Dev đang có thống kê hữu ích. | Phân cấp hành động, giữ dữ liệu và tương tác tại chỗ. |
| 1.3 loại JD, 2.8 định sẵn công nghệ. Trang học mở bản đồ toàn danh mục, Model mặc định `full_track`, Service và JS có giá trị công nghệ dự phòng khác nhau. | Bắt đầu bằng năng lực và yêu cầu JD. Chỉ dùng danh mục cụ thể khi có lựa chọn của người học hoặc JD yêu cầu rõ. |
| D05–06 chỉ thử mẫu số và xác nhận. Service có thể gán bài nền tảng khi không khớp, hoặc ôn lại điểm mạnh. JD có cả mức từ AI và quy tắc mặc định bắt buộc. | Kiểm tra từng căn cứ và phần bị thiếu. Người dùng đã chốt Service phân loại từ JD gốc. AI chỉ ánh xạ theo danh sách cho phép và trích dẫn. |

**Quyết định sản phẩm** — Sau mỗi phiên, sinh viên cần biết mình thiếu gì, có thể làm gì ngay và lần luyện sau đã thay đổi ra sao. Mỗi màn hình dẫn tới một việc chính. Lộ trình phục vụ việc học dài hạn. Mục tiêu tuần và huy hiệu hỗ trợ duy trì thói quen.

| Muốn tìm | Mục |
|---|---|
| Hành trình, điểm đứt và thứ tự ưu tiên | [1. Luồng sản phẩm](#flow) |
| Màn hình và nội dung hai ngôn ngữ | [2. Wireframe](#screens) · [3. Trạng thái](#states) |
| Đếm ngày, trao huy hiệu, đối chiếu bài | [4. Quy tắc nghiệp vụ](#rules) |
| Lưu trữ, API, phiên bản và lỗi | [5. Model](#model) · [6. API](#api) |
| Bàn giao, kiểm thử và phát hành | [7. Chia PR](#delivery) · [8. Nghiệm thu](#tests) · [9. Phát hành](#release) |

<a id="flow"></a>

## 1. Luồng sản phẩm

### 1.1. Hiện trạng và thay đổi mong muốn

| Điểm chạm | Hiện tại | Sau triển khai |
|---|---|---|
| Hôm nay | Đã ưu tiên phiên dở và có mục tiêu tuần. Lịch hoạt động, chuỗi ngày và nhiều lời nhắc cùng xuất hiện | Ưu tiên một việc. Giữ tuần, chuỗi, thống kê, rubric, độ khó, điểm cần cải thiện và lịch tương tác |
| Tổng kết | Bài ôn nổi bật lấy bài đầu tiên tìm được trong cả danh sách. Các đề xuất, điểm thiếu và thẻ điều hướng có thể lặp nhau | Chọn một đề xuất, giữ nguyên tiêu chí, bằng chứng và hành động của đề xuất đó |
| Sau bài ôn | “Luyện lại với câu hỏi khác” mở kho chung. API chọn câu thay thế cũ đã gỡ | Mở một lượt mới cho đúng câu gốc. Gọi rõ lối đi tự chọn trong kho |
| Luyện đơn | Tìm bản mới nhất theo ID. Luồng chung có mặc định Python và Intern/Fresher | Lượt luyện lại dùng phiên bản, ngôn ngữ và ngữ cảnh gốc. Báo trước khi chỉ còn bản cập nhật |
| Tiến bộ | Huy hiệu cải thiện chủ yếu xét các revision cùng ID bài. Hồ sơ tổng hợp nhiều quan sát | Một phép đối chiếu theo tiêu chí phục vụ cả giao diện và huy hiệu. Giữ riêng kết quả tổng hợp |
| Nhịp luyện | Huy hiệu tính cả ngày mở phiên và chỉ lấy bản nộp cuối mỗi câu. Hôm nay theo ngày có bài nộp | Cùng tập ngày nộp theo giờ Việt Nam. Giữ huy hiệu đã trao |
| Lộ trình | Ánh xạ rộng và bài tiên quyết có thể tạo nhiều bài từ một lỗi | Ôn nhanh ngay trong phiên. Xem trước kế hoạch khi muốn học rộng hơn, chỉ áp dụng khi người học chọn |

**Nguồn hiện trạng** — [Tổng kết](../source/view/static/js/summary.js), [bài ôn](../source/view/templates/exercise.html), [luyện đơn](../source/service/interview_service.py), [hoạt động](../source/service/practice_activity.py), [huy hiệu](../source/service/badge_service.py), [hành trình học](../source/service/learning_journey.py).

### 1.2. Hành trình đích

```mermaid
flowchart TD
  A[Hôm nay] --> B[Phiên phỏng vấn hoặc luyện đơn]
  B --> C[Tổng kết]
  C -->|Có điểm thiếu| D[Tiêu chí và bằng chứng]
  D -->|Có bài khớp| E[Ôn điểm này]
  D -->|Chưa có bài khớp| F[Xem lại bài gốc]
  E --> G[Kiểm tra phiên bản]
  F --> G
  G -->|Còn bản phù hợp| H[Luyện lại trong phiên mới]
  G -->|Chỉ còn bản mới| I[Thông báo trước khi tạo phiên]
  I -->|Đồng ý| J[Luyện độc lập]
  H --> K[Đối chiếu theo tiêu chí]
  K --> L[Năng lực của tôi]
  K -->|Muốn học sâu| M[Xem trước lộ trình]
  M -->|Chủ động áp dụng| A
  C -->|Thiếu bằng chứng| F
  C -->|Đã đạt và đủ căn cứ| N[Thử câu tiếp theo]
```

- **Lần đầu** — Cho phép luyện ngay. Đánh giá đầu vào và đặt mục tiêu là lựa chọn. Người chưa có dữ liệu thấy lời mời bắt đầu, không có điểm hoặc chuỗi giả.
- **Quay lại** — Hôm nay ưu tiên phiên có thể tiếp tục, nhiệm vụ của kế hoạch đang dùng, gợi ý theo lịch sử và cuối cùng là bắt đầu luyện. Khi muốn mở lại bài ôn, vào Tổng kết của phiên qua Lịch sử.
- **Từ một kết quả cụ thể** — Giữ ngữ cảnh câu hỏi khi mở bài ôn, quay lại hoặc tải lại. Phiên dở không liên quan không được âm thầm thay thế đích đến. Nếu có lượt luyện dở đúng bài và tiêu chí, cho tiếp tục lượt đó.
- **Phiên chẩn đoán hoặc gắn lộ trình** — Giữ lối về đúng bài hoặc xem trước kế hoạch theo đúng ngôn ngữ. Hiển thị dưới dạng liên kết phụ khi đã có hành động chính. Không tự sửa lịch.
- **Kết thúc vòng luyện** — Khi nộp lượt mới, mở tổng kết của lượt đó. Khi đủ điều kiện, ưu tiên kết quả đối chiếu ngay trên đầu trang. Học viên xem lại được từ Tiến bộ, kể cả sau khi đổi giao diện sang ngôn ngữ khác.

**Ví dụ xuyên suốt, hoàn toàn giả lập** — Sinh viên đã biết dùng `None` để sửa hàm Python nhưng chưa giải thích thời điểm khởi tạo danh sách mặc định. Sau khi ôn, sinh viên luyện lại đúng câu đó. Lần sau nêu được quy tắc khởi tạo một lần khi định nghĩa hàm. Kết luận giới hạn ở tiêu chí đã sửa trên câu cũ. Chưa suy ra đã vận dụng được trên câu mới.

### 1.3. Ngoài phạm vi bốn PR

**Quyết định của người dùng ngày 13/12/2026** — Hoãn “Ôn sau” khỏi cả bốn PR. Không tạo nút, dữ liệu lưu bài, API lưu hoặc xóa lựa chọn và thứ tự ưu tiên riêng trên Hôm nay. Vẫn giữ đường dẫn bài ôn và lưu nháp câu trả lời như hiện tại.

- Không thay thuật toán chấm, rubric, điểm số hay thuật toán xếp lịch tiên quyết. Không tạo phần trăm năng lực hoặc điểm chung toàn phiên.
- Chuỗi tuần nằm dưới thanh phần trăm. Lịch hiển thị chuỗi ngày với vạch cam. Huy hiệu có bốn cấp. Chưa có bảo vệ chuỗi, điểm thưởng hay bảng xếp hạng.
- P3 là hướng nghiên cứu sau bốn PR. Trước khi cho thử câu tương tự, cần bộ câu đã duyệt theo khái niệm, tiêu chí, độ khó và quan hệ bản dịch. Cùng kỹ năng và loại tiêu chí chưa đủ để khẳng định tương đương.

<a id="screens"></a>

## 2. Wireframe và hành vi từng màn hình

**Hướng thiết kế** — Giữ chất “Sổ tay phỏng vấn”. Đầu trang trả lời một câu hỏi của sinh viên. Điểm nhấn là trích đoạn bài làm bên cạnh nhận xét theo tiêu chí. Dùng đường phân cách và danh sách có thể mở rộng cho phần phụ. Tránh lặp một nhận xét dưới ba tiêu đề.

Theo [tokens.css](../source/view/static/css/tokens.css), dùng nền giấy `#F7F5F0`, bề mặt `#FFFFFF`, chữ `#17181F`, viền `#E4DFD3` và xanh chính `#213A8F` trong giao diện sáng. Tham chiếu token theo chủ đề khi triển khai. Be Vietnam Pro cho điều hướng, nhãn và phản hồi, Literata cho đề bài dài, JetBrains Mono cho mã. Căn trái, khoảng cách 8/12/16/24/32 px theo thang có sẵn. Giữ SVG sẵn có. Trạng thái luôn có chữ, có thể kèm biểu tượng.

**Quy ước** — Trong sơ đồ, ngoặc vuông biểu diễn hành động. Mọi số liệu, tên và trích đoạn đều minh họa. Cột trái là desktop, cột phải là mobile. Màn hình trung gian chuyển một cột theo chỗ trống. Giữ thứ tự đọc khi đổi bố cục.

### 2.1. Hôm nay · `/dashboard`

```text
Desktop                                              Mobile
Hôm nay                                              Hôm nay
Việc tiếp theo              Mục tiêu tuần             Việc tiếp theo
Giải thích đối số mặc định  3/3 ngày                  Giải thích đối số mặc định
[Tiếp tục phiên]            T2 T3 T4 T5 T6 T7 CN      [Tiếp tục phiên]
                            Đã đạt mục tiêu           Mục tiêu tuần · 3/3 ngày
Số câu / Điểm rubric        Chuỗi và kỷ lục           Chuỗi và kỷ lục
Độ khó                      Điểm cần cải thiện       Số câu / Điểm rubric / Độ khó
Lịch 4 tuần · [Xem cả năm]                           Điểm cần cải thiện
Hoạt động theo ngày                                  Lịch và hoạt động theo ngày
```

Hiện tối đa một việc chính. Mỗi ngày có nhãn đầy đủ gồm ngày tháng, hôm nay hay ngày khác và tình trạng luyện. Phân biệt đã luyện, hôm nay chưa luyện, ngày qua chưa luyện, ngày sắp tới. Hôm nay đã luyện giữ cả hai dấu hiệu. Đã vượt mục tiêu vẫn cho thấy số ngày thực, thanh tiến độ dừng ở 100%. Chưa đặt mục tiêu thì mời đặt, vẫn cho luyện.

### 2.2. Tổng kết phiên · `/sessions/{id}/summary`

```text
Desktop                                              Mobile
Tổng kết phiên             [Về lịch sử phiên]         Tổng kết phiên
Đã đánh giá    Đạt           Cần cải thiện            Đã đánh giá 7/7 câu
7/7 câu        14 tiêu chí   5 tiêu chí               Tiêu chí đạt 14 · Cần cải thiện 5
2 tiêu chí chưa đủ bằng chứng                         2 tiêu chí chưa đủ bằng chứng
──────────────────────────────────────────────       ──────────────────────────
Ưu tiên cải thiện · Câu 2                             Ưu tiên cải thiện · Câu 2
Thời điểm khởi tạo đối số mặc định                    Thời điểm khởi tạo…
“Python dùng lại danh sách cũ.”                       “Python dùng lại…”
Bạn chưa nêu khi nào danh sách được tạo.              Bạn chưa nêu khi nào…
[Ôn điểm này]    [Xem câu trả lời của tôi]            [Ôn điểm này]
                                                      [Xem câu trả lời của tôi]
[Các điểm khác]    [Chi tiết từng câu]                [Các điểm khác]
[Mô phỏng tình huống]    [Xem trước lộ trình]         [Chi tiết từng câu]
```

Một dải độ phủ, một tiêu điểm. Mọi điểm còn lại có thể tìm qua chi tiết từng câu, kể cả khi Service chỉ xếp hạng tối đa ba đề xuất. Không lấy số đề xuất làm số tiêu chí. Đổi từ ba thẻ lớn thành liên kết phụ có điều kiện. Khi tải kết quả xong, giữ mục đang mở và vị trí đọc.

### 2.3. Ôn nhanh · `/sessions/{id}/exercises`

```text
Desktop                                              Mobile
[Về tổng kết]  Câu 2 · Giải thích hành vi             [Về tổng kết] · Câu 2
Vì sao cần ôn                Bài ôn đã duyệt          Vì sao cần ôn
Trích đoạn bài gốc           1. Đọc ví dụ             [Xem câu trả lời của tôi]
[Xem câu trả lời của tôi]    2. Tự dự đoán            Bài ôn đã duyệt
                             3. Đối chiếu nguồn       Các bước và tài liệu
[Luyện lại câu này]   [Tự chọn câu trong kho]         [Luyện lại câu này]
[Xem trước lộ trình]                                 [Tự chọn câu trong kho]
```

Mở đúng một bài đã duyệt. Hiện nguồn và thời lượng ước tính nếu có. Giữ đường quay về tiêu chí khi mở tài liệu. Nếu bài biến mất hoặc không còn khớp, giải thích và cho xem bài gốc. Mở học liệu không đồng nghĩa đã hoàn thành bài. Chỉ gọi nút đi tới `/question-bank` là **Tự chọn câu trong kho**.

### 2.4. Trước khi tạo lượt và trong phiên luyện đơn

```text
Desktop                                              Mobile
Câu hỏi này đã được cập nhật                          Câu hỏi đã được cập nhật
Bản mới được chấm riêng. Bạn sẽ không thể             Bản mới được chấm riêng.
so sánh trực tiếp với lần trước.                      Không thể so sánh trực tiếp.
[Luyện phiên bản mới]  [Quay lại]                     [Luyện phiên bản mới]
                                                      [Quay lại]

Luyện lại · 1 câu             [Về bài ôn]             Luyện lại · 1 câu
Đề bài gốc                 Câu trả lời mới           Đề bài gốc
Mã tham chiếu              Khung viết mã              Câu trả lời mới
                           [Nộp câu trả lời]          [Nộp câu trả lời]
```

Chỉ hiện cảnh báo ngay cạnh nút **Luyện lại câu này** khi cần đổi bản. Nếu người học vừa bấm nút, đưa focus một lần tới tiêu đề cảnh báo có `tabindex="-1"`, cuộn vào tầm nhìn nếu cần và tôn trọng chế độ giảm chuyển động. Tab tiếp theo tới **Luyện phiên bản mới**. **Quay lại** trả focus về nút mở. Tải nền không lấy focus. Chưa tạo phiên khi chỉ hiện cảnh báo.

Bản gốc còn hợp lệ thì mở thẳng lượt luyện. Tái sử dụng không gian trả lời, lưu nháp và kiểm tra nộp hiện có. Không điền sẵn lời giải cũ. Không hiện bằng chứng đáp án cũ trong lúc làm bài. Nhãn “Luyện độc lập” cho lượt đã đồng ý đổi bản.

### 2.5. So sánh trước và sau · đề xuất `/sessions/{id}/comparison`

```text
Desktop                                              Mobile
Luyện lại cùng câu · Lần 2                            Luyện lại cùng câu · Lần 2
Thời điểm khởi tạo · Chưa đạt → Đạt                   Chưa đạt → Đạt
──────────────────────────────────────────────       Thời điểm khởi tạo
Lần trước                 Lần này                     Lần trước
“Dùng lại danh sách cũ.”  “Tạo một lần khi định       “Dùng lại danh sách cũ.”
                           nghĩa hàm.”                Lần này
Đã giải thích được thời điểm tạo danh sách.           “Tạo một lần khi định nghĩa hàm.”
[Xem toàn văn hai bài]  [Tiêu chí khác]               [Xem toàn văn hai bài]
[Thử câu tiếp theo]      [Xem tiến bộ]                [Thử câu tiếp theo]
```

Mở sẵn tiêu chí đang luyện dù nó chưa cải thiện. Cho biết ngày và số lần của hai bài. Trên mobile xếp dọc hai trích đoạn ngắn, chỉ chuyển qua lại khi đọc toàn văn. Desktop hiển thị hai cột khi đủ rộng. Mỗi bên liên kết đúng bản nộp. Khi không có trích dẫn hợp lệ, hiện nhận xét có căn cứ hoặc lời báo thiếu trích dẫn. Không tự tạo câu trích. Các tiêu chí khác có kết quả độc lập, kể cả khi kết quả giảm.

### 2.6. Lịch sử phiên · `/history`

```text
Desktop                                              Mobile
Lịch sử phiên                                        Lịch sử phiên
[Danh sách phiên]  [Hoạt động]                       [Danh sách phiên] [Hoạt động]
Chuỗi hiện tại   Kỷ lục   Số ngày đã luyện            Chuỗi · Kỷ lục
Lịch 52 tuần theo ngày                               [Chọn khoảng thời gian]
[Ngày đang chọn]  Các bài nộp hôm đó                  Lịch cuộn trong vùng riêng
                                                      Danh sách ngày và bài nộp
```

Giữ danh sách phiên và bộ lọc Lịch sử. Tại Hôm nay, mở lịch năm và chọn ngày để đọc hoạt động. Giữ nhãn ngày và trạng thái khi đóng lịch.

### 2.7. Năng lực của tôi · Tổng quan, Tiến bộ, Huy hiệu

```text
Desktop                                              Mobile
Năng lực của tôi                                     Năng lực của tôi
[Tổng quan]   [Tiến bộ]   [Huy hiệu]                  [Tổng quan] [Tiến bộ] [Huy hiệu]
Tổng quan   Kỹ năng · Trạng thái · Căn cứ             Kỹ năng và căn cứ
            [Luyện kỹ năng]  [Đối chiếu JD]           [Luyện kỹ năng]
Tiến bộ     13/12 · Câu 2 · Đã khắc phục              13/12 · Đã khắc phục
            [Xem trước và sau]                       [Xem trước và sau]
Huy hiệu    Khởi đầu · Thói quen · Tiến bộ             Khởi đầu · Thói quen
            Cải thiện câu trả lời  [Xem bài]          Tiến bộ  [Xem bài]
```

Mỗi lần chỉ mở một mục. Dùng `/profile`, đề xuất `/profile?tab=progress` và giữ `/badges`. Tổng quan trả lời “Hiện mình cần luyện gì?”, Tiến bộ trả lời “Bài nào cho thấy thay đổi?”, Huy hiệu trả lời “Mình đã đạt mốc nào?”. Nếu chưa có cặp so sánh thì giải thích cách tạo lượt đầu, vẫn xem được các kết quả cũ. Không tạo cặp giả để lấp trang trống.

### 2.8. Lộ trình học · `/learning-path`

```text
Desktop                                              Mobile
Lộ trình học                                        Lộ trình học
Việc tiếp theo · ước tính     Tiến độ theo kế hoạch   Việc tiếp theo · tiến độ
[Tiếp tục học]                [Xem lại căn cứ]        [Tiếp tục học]
Khi chưa có kế hoạch hoặc muốn thay đổi
Năng lực và tiêu chí          JD và trích dẫn         Năng lực → JD → phần thiếu
Mục tiêu phù hợp · phần chưa có bài                   Lựa chọn của tôi
Giờ/tuần · số tuần            [Xem trước]             Quỹ giờ · [Xem trước]
Bài theo thứ tự → Vì sao học → Ước tính → Chưa xếp   Bài và căn cứ · phần hoãn
[Áp dụng kế hoạch]   [Hủy xem trước]                 [Áp dụng] [Hủy xem trước]
[Xem danh mục và nguồn]                              [Xem danh mục và nguồn]
```

Thiết kế theo hệ chữ và màu ở đầu mục 2. Căn trái, dùng dòng có nhãn trạng thái và trích dẫn cạnh kỹ năng. Giữ một trục đọc từ căn cứ đến lịch, thu về một cột trên điện thoại. Đưa bản đồ và cấu hình chi tiết vào phần mở theo yêu cầu. Khi đã có kế hoạch, đưa việc đang làm và lịch đã duyệt lên trước. Đổi mục tiêu chỉ tạo đề xuất. Mỗi bước có một hành động nổi bật.

<a id="states"></a>

## 3. Chọn hành động và xử lý trạng thái

### 3.1. Quyết định trên Tổng kết

Đọc `GET /api/sessions/{id}/summary` theo [hợp đồng hiện tại](api_contract.md). Độ phủ dùng `report.overview.evaluated_count / total_questions`, đối chiếu `completed_question_count / total_question_count`. Khi không có báo cáo chi tiết, chỉ dùng phần đã trả về. Đạt và cần cải thiện đếm các **tiêu chí** trong `strengths` và `gaps`. Đếm riêng `insufficient_evidence` từ các nhận xét chi tiết. Giữ số câu chưa nộp, đang chấm và lỗi chấm riêng. Một câu đã đánh giá vẫn có thể còn tiêu chí thiếu bằng chứng.

Xét từ trên xuống để chọn **một hành động chính**. Vẫn phải cho đọc mọi kết quả đã được phép hiển thị. Thông báo lỗi và trạng thái các câu còn lại luôn tìm được.

| Điều kiện | Hiển thị và hành động |
|---|---|
| Không có quyền, không tìm thấy hoặc tải lỗi | Không hiện dữ liệu cũ của phiên khác. Về lịch sử hoặc thử tải lại với lỗi tạm thời |
| Phiên còn dở | Chuyển về phiên qua điều hướng hiện có. Nếu API từ chối với `409 INVALID_STATE_TRANSITION`, không chờ một DTO Tổng kết. Không lộ kết quả còn khóa |
| `assessing` | Tiến độ trên số câu đã nộp, tự cập nhật. Đọc câu đã chấm. Chưa gắn kết luận cuối hoặc yêu cầu nộp lại |
| `partial_failure` | Nêu rõ câu lỗi. Cho thử đánh giá lại trên đúng bản nộp nếu `retryable`. Nếu không thể thử lại, mở chi tiết lỗi và giữ các kết quả hợp lệ |
| Phiên hết hạn, kể cả `expired_partial` | Chỉ xem kết quả đã lưu khi [require_complete](../source/Control/interview_controller.py) cho phép, tức phiên hết hạn có đủ số câu đã trả lời. Phiên hết hạn còn câu trống không vào Tổng kết, giữ lối khôi phục hiện có. Không tạo đánh giá hay lượt liên kết từ phiên hết hạn |
| Phiên luyện lại đã có kết quả so sánh | Trình bày kết luận theo tiêu chí đích và **Xem trước và sau**. Nếu luyện độc lập, nhắc lý do và dùng luồng tổng kết thường |
| Có điểm thiếu xác nhận | Chọn `priority` nhỏ nhất. Dùng `finding`, lý do và bài của chính đề xuất này. Có bài khớp thì **Ôn điểm này**. Không có thì **Luyện lại câu này** nếu đủ điều kiện, hoặc **Xem câu trả lời của tôi** |
| Chỉ còn tiêu chí thiếu bằng chứng | Nêu rõ cần bổ sung điều gì nếu có căn cứ. Mở bài gốc và cho **Luyện lại câu này**. Không coi là yếu hoặc đã đạt |
| Không có bài nộp, không có nhận xét hoặc kết thúc sớm còn câu trống | Nêu phạm vi thực tế. Cho tiếp tục nếu phiên cho phép, nếu không thì **Tự chọn câu trong kho**. Không khẳng định đạt toàn phiên |
| Đủ bài, đủ căn cứ, các tiêu chí đều đạt | **Thử câu tiếp theo** nếu có đích đến xác định. Chỉ có liên kết kho chung thì dùng **Tự chọn câu trong kho** |

Khi có cả tiêu chí chưa đạt và thiếu căn cứ, ưu tiên tiêu chí chưa đạt, vẫn hiện số chưa đủ bằng chứng. Khi không có đề xuất nhưng có tiêu chí chưa đạt, dùng liên kết xem bài của tiêu chí đó. Nếu thiếu ngữ cảnh để xác định bài gốc thì quay về chi tiết phiên, không dùng câu đầu tiên thay thế.

### 3.2. Điều hướng và đường dẫn

- **Ngữ cảnh bài ôn** — Truyền `exercise_id`, `answer_id`, `revision`, `criterion_id`, `evaluation_id` trong liên kết mở bài thuộc đúng phiên. Service kiểm tra khớp `matched_gap`. URL cũ chỉ có `exercise_id` vẫn đọc được. Nếu có nhiều bài gốc cùng khớp, cho chọn câu trước khi luyện lại. Không đưa nội dung trả lời vào URL.
- **Điều hướng hồ sơ** — Sidebar có Năng lực của tôi và Lịch sử phiên. Khi ở `/badges#badge-title-…`, tô sáng Năng lực của tôi, mở mục Huy hiệu và cuộn tới đúng tiêu đề sau khi dựng nội dung. Giữ ID của [thông báo](../source/service/notification_service.py). Không còn mục Huy hiệu trùng ở thanh phụ mobile. Giữ đường tới tài khoản.
- **Lịch sử trình duyệt** — Mục khác URL dùng liên kết thật với `aria-current`. Back, Forward và tải lại giữ đúng mục, bộ lọc, tiêu chí và ngôn ngữ. Giá trị `tab` không hỗ trợ trở về mặc định. Nếu dùng tab chuyển nội dung tại chỗ, hỗ trợ phím trái/phải, Home/End, Enter/Space cùng trạng thái được chọn.
- **Màn hình trống** — Hôm nay mời luyện, Tiến bộ giải thích cách có cặp đối chiếu, Huy hiệu cho xem điều kiện, Lịch sử có lối bắt đầu phiên. Không hiển thị số 0 thay cho nội dung đang tải hoặc không tải được.

### 3.3. Từ điển giao diện

Dùng khóa bản dịch dùng chung trong [vi](../source/view/locales/vi.json) và [en](../source/view/locales/en.json). Kiểm tra cả Jinja, JS, nhãn trợ năng, tiêu đề và thông báo. Bản dịch UI không được sửa văn bản người học đã nộp.

| Tiếng Việt | English |
|---|---|
| Ôn điểm này | Review this point |
| Xem câu trả lời của tôi | View my answer |
| Luyện lại câu này · Luyện phiên bản mới | Retry this question · Practice the new version |
| Tự chọn câu trong kho · Thử câu tiếp theo | Choose a question from the bank · Try the next question |
| Lần trước · Lần này · Xem trước và sau | Previous attempt · This attempt · Compare attempts |
| Năng lực của tôi · Tiến bộ · Huy hiệu | My skills · Progress · Badges |
| Xem lịch sử luyện tập · Hoạt động | View practice history · Activity |
| Xem trước lộ trình · Giữ kế hoạch hiện tại | Preview learning path · Keep current plan |
| Phiên bản đã thay đổi. Hai lần làm sẽ được đánh giá riêng. | The version has changed. The two attempts will be assessed separately. |

<a id="rules"></a>

## 4. Quy tắc nghiệp vụ

### 4.1. Ngày luyện, chuỗi và huy hiệu thói quen

1. Dùng [PracticeActivity.days](../source/service/practice_activity.py) làm nguồn chung theo chủ sở hữu. Lấy tất cả bản nộp đã lưu, chuyển `submitted_at` về UTC+7 rồi lấy tập ngày khác nhau. Bắt đầu phiên, lưu nháp, chỉ đọc, mở bài ôn hoặc chấm lại một bài cũ không tạo ngày luyện. Một bài nộp hợp lệ vẫn tính khi chấm đang chờ hoặc thất bại.
2. Nhiều lần nộp cùng ngày tính một ngày. Revision nộp vào hôm sau giữ cả hai ngày. Lịch có thể hiển thị số lần nộp riêng, phải ghi đơn vị. Dùng cùng tập ngày cho chuỗi, hoạt động tuần, lịch năm và các huy hiệu theo ngày. Tách lịch sử mở phiên khỏi mức độ luyện.
3. Tuần bắt đầu vào thứ Hai theo giờ Việt Nam. Mỗi tuần có ít nhất một ngày luyện được tính vào chuỗi tuần. Người chưa đặt mục tiêu vẫn có chuỗi. Người đã đạt mục tiêu tuần vẫn thấy chuỗi ngày ở lịch.
4. Ngưỡng Đồng của `weekly-rhythm` là 3 ngày trong cùng một tuần. Ngưỡng Đồng của `persistent-practice` là 5 ngày tích lũy. Chỉ tính tuần đạt mục tiêu từ khi có lịch sử mục tiêu có hiệu lực.
5. Xem [bảng cấp huy hiệu v4](STREAK_BADGES_VERIFICATION.md) để biết toàn bộ điều kiện và cách giữ thành tích cũ.

### 4.2. Huy hiệu và bằng chứng · đề xuất trước bản v4

| Nhóm | Xử lý đích |
|---|---|
| Khởi đầu | Gom trình bày `first-answer`, `first-evaluation`, `first-session` vào một cụm có thể mở rộng. Mỗi ID, ngày trao và liên kết vẫn độc lập |
| Thói quen | Hiện ngưỡng và đơn vị. Dẫn sang hoạt động, không đánh đồng số ngày với năng lực |
| Cải thiện câu trả lời | Giữ `improved-revision`. Dùng kết quả đối chiếu ở mục 4.4. Lượt luyện lại chỉ xét tiêu chí đích. Cặp revision cũ giữ cách xét trước đây. Mở đúng cặp dẫn tới lần trao đầu khi có nguồn lưu kèm |
| Khám phá, năng lực tiến bộ, hoàn thành chặng | Giữ các mốc đang có. Hoàn thành chặng tự đánh dấu chỉ phản ánh tiến độ. Không gán bằng chứng câu cụ thể cho mốc tổng hợp nếu không có |
| `evidence-answer` | Ngừng trao mới từ PR 4. Người đã nhận vẫn xem được trong mục “Đã nhận trước đây”, có mô tả điều kiện cũ và anchor cũ. Trích dẫn khớp là kiểm tra chất lượng dữ liệu |

Đề xuất tính số huy hiệu đang đạt trên danh mục còn hoạt động riêng với số huy hiệu lưu niệm. Một ID chỉ trao một lần cho mỗi người. Không thu hồi mốc đã trao do cách đếm ngày cũ. Không phát lại thông báo khi tải lại hoặc chuyển phiên bản. Không lấy lượt luyện gần nhất gắn vào huy hiệu cũ thiếu nguồn.

### 4.3. Định nghĩa cặp so sánh

- **Hai revision trong dữ liệu đã lưu** — Chỉ đối chiếu hai revision liền kề cùng `answer.id`, cùng bộ tiêu chí khi chúng thực sự tồn tại. Giữ nhãn “Sửa bài trong phiên” cho dữ liệu này. [InterviewService.submit_answer](../source/service/interview_service.py) khóa câu đã nộp. Không thêm thao tác sửa bài hoặc mở lại phiên đã đóng. Dùng [test huy hiệu](../test/service/test_badge_notifications.py) để kiểm tra tương thích với revision cùng ngày. Mẫu qua ngày phải tạo riêng theo A02.
- **Luyện lại** — Bài mới thuộc phiên đơn có liên kết tới đúng `answer_ref` đã chọn. So với bản nộp mà người dùng bấm luyện lại. Luyện từ B thì so B với C. Quay về A và luyện từ A thì so A với C. Hiển thị ngày của hai bản thay vì ngụ ý chúng luôn liên tiếp. Không ghép bằng thứ tự thời gian, mã câu đơn lẻ hoặc nhãn kỹ năng.
- **So sánh được** — Cùng người, cùng `question_ref` và `rubric_ref` đủ ID và version, cùng ngữ cảnh nội dung, tiêu chí cùng ID và thang điểm. Hai kết quả hoàn tất thuộc đúng `answer_ref`. Đối chiếu cả phiên bản nội dung thực dùng sau chuyển đổi theo track. Không cộng các điểm để suy ra điểm chung.
- **Bằng chứng** — Dùng [Evidence](../source/Model/evaluation.py) của từng phía trên chuỗi lưu gốc, khoảng từ `start_offset` đến trước `end_offset`. Kiểm tra chuỗi con trùng quote trước khi tô sáng. Không cắt khoảng trắng, dịch, chuẩn hóa Unicode hoặc thay bằng bản nộp mới. Với quan sát không có trích đoạn, ghi rõ đó là nhận xét. Nếu đoạn không hợp lệ, bỏ phần tô sáng, vẫn cho mở bản gốc. Không tự điền nội dung còn thiếu.

### 4.4. Sáu kết quả cho từng tiêu chí

Service quyết định theo bảng dưới sau khi kiểm tra cặp. `met` và `unmet` là trạng thái rubric, “cải thiện một phần” là diễn giải thay đổi giữa hai lần. Không thêm trạng thái chấm mới. Theo [ScoringService](../source/service/scoring_service.py), `unmet` vẫn có thể mang điểm thành phần.

| Điều kiện | Nhãn VI / EN | Bước tiếp theo |
|---|---|---|
| Một bên `insufficient_evidence` hoặc thiếu điểm hợp lệ để đối chiếu | Chưa đủ bằng chứng / Insufficient evidence | Nêu phần chưa xác định. Không hiện chênh lệch |
| Chưa đạt → đạt | Đã khắc phục / Resolved | Xem phần mới đáp ứng, mời thử câu tiếp |
| Cả hai chưa đạt, điểm tăng | Cải thiện một phần / Partly improved | Nêu phần đã bổ sung và phần còn thiếu |
| Cả hai chưa đạt, điểm bằng nhau | Vẫn cần củng cố / Needs more practice | Ôn lại đúng phần thiếu hoặc xem trước kế hoạch |
| Cả hai đạt | Duy trì tốt / Maintained | Chọn thử thách tiếp theo |
| Điểm giảm hoặc từ đạt xuống chưa đạt | Cần xem lại / Needs review | Cho xem nội dung từng đáp ứng ở lần trước |

**Trạng thái xử lý tách riêng** — Chưa nộp, chờ chấm, chấm lỗi, bản thay đổi, thiếu nguồn đối chiếu và dữ liệu sai quy tắc không đi qua bảng. Giữ `null` cho chênh lệch không tính được. Không dùng trạng thái chờ để suy ra thiếu bằng chứng. Nếu một tiêu chí tăng và một tiêu chí giảm, hiển thị cả hai.

**Quyết định của người dùng ngày 13/12/2026 về huy hiệu `improved-revision`**

- Với `repractice`, chỉ xét cặp `same_version` đã chốt, trạng thái `ready` và tiêu chí đích `criterion_id` đã lưu khi tạo lượt. Tiêu chí đó phải có hai điểm so sánh được và `delta > 0`. Chỉ tăng ở tiêu chí phụ, bằng điểm, giảm điểm hoặc thiếu bằng chứng ở tiêu chí đích đều không đủ điều kiện. Nếu tiêu chí đích tăng và tiêu chí khác giảm, vẫn ghi nhận tiến bộ của tiêu chí đích và hiển thị cả hai thay đổi.
- Với dữ liệu `revision` cùng bài, giữ quy tắc hiện có cho hai revision liền kề cùng rubric, ít nhất một tiêu chí có điểm tăng hợp lệ. Không dùng nhánh này thay thế khi cặp khác phiên không đủ điều kiện.
- Dùng cùng kết quả so sánh trong dịch vụ trao mốc và màn hình đối chiếu. Nội dung huy hiệu chỉ nêu tiêu chí đã tăng, không suy ra toàn bài tiến bộ. Không thay đổi các mốc đã trao.

### 4.5. Ranh giới giữa ôn nhanh và lộ trình

Ôn nhanh nhận một đề xuất đã duyệt và không yêu cầu tạo kế hoạch. Lộ trình nhận lựa chọn của người học, hiển thị căn cứ và chỉ lưu sau khi người học duyệt bản xem trước. Lỗi lặp lại có thể gợi ý học sâu dưới dạng liên kết phụ. Chưa đặt ngưỡng tự động mới. Khi thiếu dữ liệu, nêu rõ phạm vi được hỗ trợ. Giữ [quy tắc ghép nhiệm vụ](../source/service/learning_journey.py) theo track, phiên bản và thời điểm được giao. Một lần nộp có thể đáp ứng nhiệm vụ luyện phù hợp, không tự hoàn tất cả bài học. Xem thêm [luồng mục tiêu](LEARNING_PATH_GOAL_FLOW.md).

<a id="model"></a>

## 5. Hợp đồng Model và lưu trữ đề xuất

### 5.1. Nguồn dữ liệu và ranh giới MVC-S

| Tầng | Trách nhiệm khi triển khai |
|---|---|
| Model | Tái sử dụng [Session, Answer](../source/Model/interview.py), [AnswerRevisionRef, EvaluationResult](../source/Model/evaluation.py). Thêm kiểu liên kết, giao diện repository trong [interfaces.py](../source/Model/repositories/interfaces.py) và hiện thực SQLite. Ràng buộc phiên và liên kết cùng giao dịch |
| Service | Điều phối tạo lượt qua InterviewService, kiểm tra quyền và tính hợp lệ của nội dung, chọn hành động, so sánh, tính ngày và điều kiện thành tựu. Đề xuất tách phép so sánh thành hàm thuần dùng chung với BadgeService |
| Control | Xác thực hình dạng yêu cầu và phạm vi phiên, gọi Service, chuyển DTO và mã lỗi. Giữ [SessionSummaryDTO](../source/Control/schemas.py) tương thích. Không đặt logic tính điểm trong controller |
| View | [Các tuyến HTML](../source/view/pages.py), Jinja, JS, CSS và i18n. Thu thập lựa chọn, render dữ liệu, quản lý trạng thái chờ và điều hướng. Không tự ghép bài, định hạng lỗi hoặc tính điểm |
| Khởi tạo | Nối phụ thuộc qua [source/main.py](../source/main.py) và quy trình tạo app hiện có. Không đưa truy vấn SQL vào trang hoặc controller |

### 5.2. Bản ghi liên kết lượt luyện

> **Triển khai 14/12/2026** · [Hợp đồng hiện hành](api_contract.md) và [nghiệm thu](REPRACTICE_VERIFICATION.md) thay thế đề xuất lưu trữ bên dưới cho huy hiệu. Liên kết nguồn được lưu cùng phiên đơn. Bài đích khóa sau khi nộp. Service dùng bản nộp đã khóa và kết quả chấm hoàn tất của bản đó. Người học chọn một tiêu chí, mỗi bản nộp nguồn chỉ được cộng một lần.

Đề xuất bảng bổ sung `practice_attempt_links` bên cạnh [schema hiện có](../source/Model/repositories/schema.sql). Một phiên đơn phát sinh qua nút luyện lại có đúng một dòng. Phiên luyện từ kho, phiên phỏng vấn và dữ liệu cũ không bắt buộc có dòng.

| Trường đề xuất | Kiểu và ràng buộc | Ý nghĩa |
|---|---|---|
| `attempt_session_id` | TEXT, PK, FK sessions.id | Phiên đích mới, loại `practice_single`, đúng một câu |
| `source_session_id` | TEXT, FK sessions.id, khác phiên đích | Phiên chứa bản nộp mà người học vừa chọn |
| `source_answer_id`, `source_revision` | TEXT và INTEGER dương, FK kép answers | Bản nộp bất biến để đối chiếu |
| `source_evaluation_id`, `source_evaluation_version` | TEXT và INTEGER dương, FK kép evaluations | Kết quả đã hoàn tất làm căn cứ lúc chọn |
| `criterion_id` | TEXT, bắt buộc, thuộc rubric nguồn | Tiêu chí mở sẵn |
| `exercise_id`, `exercise_version` | Cùng có hoặc cùng trống | Bài ôn đã mở nếu có. Không mặc định lấy bản mới nhất |
| `mode` | `same_version` hoặc `updated_independent` | Trường hợp thứ hai có nguồn để giải thích nhưng không tính chênh lệch với bài cũ |
| `target_rubric_id`, `target_rubric_version` | FK kép rubrics | Rubric dự kiến của câu mới, đối chiếu khi nộp. Phiên đích đã giữ question ref |
| `request_id` | TEXT 1–128 ký tự, duy nhất trong phiên nguồn | Nhận diện gửi lặp. So sánh các tham số có ý nghĩa trước khi trả lại cùng kết quả |
| `created_at` | Mốc UTC | Sắp xếp, không dùng để suy ra quan hệ giữa các bài |

**Bất biến khi ghi và đọc**

- Đọc câu hỏi và rubric từ bản nộp nguồn. Kiểm tra kết quả nguồn trỏ đúng bản nộp, câu hỏi, rubric và tiêu chí. Cả hai phiên thuộc cùng chủ sở hữu. Lấy chủ sở hữu qua phiên, không nhận từ payload. Không sao chép nội dung bài, token hoặc đoạn trích vào bảng liên kết.
- Liên kết chỉ hướng từ phiên vừa tạo về bài đã tồn tại. Truy vết tới bài đầu qua các liên kết, chặn vòng lặp bất thường. Một nguồn có thể được luyện nhiều lần. Đánh chỉ mục cho nguồn và tiêu chí. Không dùng quan hệ phiên cha để suy ra câu tương đương.
- Xác định bản đích sau khi kết thúc lượt, theo revision chính thức và kết quả hoàn tất của chính revision đó. Đề xuất lưu cặp tham chiếu đích gồm `target_answer_id`, `target_answer_revision`, `target_evaluation_id`, `target_evaluation_version` tương ứng hai khóa kép của answers và evaluations. Cả bốn cùng trống khi chưa chốt và cùng có giá trị khi chốt. PR 2 chịu trách nhiệm tạo liên kết nguồn, PR 3 chịu trách nhiệm chốt đích sau khi ghi kết quả. GET không ghi dữ liệu. Dùng bước đối soát khi nâng cấp PR 3 cho các lượt PR 2 đã đóng và có kết quả cuối hợp lệ. Với lượt đang chờ, chốt khi đủ cả hai điều kiện, dù sự kiện đóng phiên hay hoàn tất chấm tới sau. Nếu bước chốt lỗi, chạy lại an toàn theo ID lượt. Khi đã cố định thì đọc theo cặp này. Không thay đổi âm thầm khi tải lại.
- Nếu phiên cho phép mở lại và sửa, giữ bản đối chiếu đã cố định cùng nhãn ngày và revision. Tạo lượt mới cho yêu cầu so sánh mới. Đề xuất không chốt cặp từ lượt đích còn có thể tiếp tục, chỉ chốt đích `completed`. Lượt dừng sớm chưa nộp cho quay lại nếu còn khả dụng. Không cấp huy hiệu dựa vào bản nháp.
- Tạo phiên đích và ghi nguồn trong **một giao dịch**. Bất kỳ bước nào lỗi phải hủy cả hai. Xử lý hai lần bấm đồng thời ở repository, không dựa riêng vào nút bị vô hiệu. Hai khóa khác nhau cùng mở đúng một lượt đang dở thì trả về lượt đó sau khi kiểm tra quyền và nội dung.

### 5.3. Dữ liệu bổ sung và đường nâng cấp

| Nhu cầu | Phương án nhỏ nhất đề xuất |
|---|---|
| Huy hiệu có căn cứ | Thêm tham chiếu tùy chọn cho lần trao đầu theo khóa chủ sở hữu và badge ID. Giữ cả hai answer ref, evaluation ref, tiêu chí và loại cặp. Không bắt buộc đổi khóa của [badge_awards](../source/Model/repositories/badge_repository.py) |
| Dữ liệu cũ | Migration chỉ bổ sung, chạy lại an toàn trên DB mới và DB đã có. Không quét ghép lại theo thời gian. Giữ lịch sử, bản nộp, ID huy hiệu, ngày trao, liên kết thông báo và kế hoạch đang dùng |
| Phân quyền và vòng đời | Mọi đọc/ghi kiểm tra quyền của cả nguồn và đích. Khi xóa dữ liệu theo quy trình tài khoản, dọn các tham chiếu phụ thuộc cùng phạm vi. Khi nguồn không còn đọc được, ẩn đoạn trích và hiển thị trạng thái không có căn cứ. Không lộ dữ liệu tài khoản khác |

<a id="api"></a>

## 6. Hợp đồng API đề xuất

### 6.1. Giữ tương thích

- Giữ API tổng kết, bài ôn, nộp bài và chấm lại hiện có. Không thay `POST /api/questions/{question_id}/practice` dùng cho kho. Không gọi `/goals/practice` để luyện lại vì hành vi tiếp tục phiên dở khác mục đích.
- `POST /api/sessions/{session_id}/answers/{answer_id}/practice` tiếp tục trả `410 FEATURE_RETIRED` sau kiểm tra quyền như [ExerciseController](../source/Control/exercise_controller.py). Không bật lại luồng chọn câu thay thế.
- Dùng API mới cho lượt luyện lại. Nếu cần mở rộng DTO hiện tại, thêm trường tùy chọn có giá trị mặc định, đồng bộ cả producer, consumer, fixture và kiểm thử có `extra="forbid"`. Chưa thêm điểm phiên, trạng thái chấm mới hoặc yêu cầu LLM mới.
- Trước khi merge PR thay đổi hợp đồng, cập nhật [API](api_contract.md), [dữ liệu](data_contract.md), [quy tắc huy hiệu](BADGE_PROGRESS.md), [luồng mục tiêu](LEARNING_PATH_GOAL_FLOW.md) và [đặc tả tổng kết](UI_UX_SESSION_SUMMARY_PROPOSAL.md) theo phạm vi. Gỡ mô tả cũ mâu thuẫn với endpoint 410.

### 6.2. Danh mục tuyến mới

Đây là **bản đề xuất**, chưa đăng ký route. Gọi `S` là `/api/sessions/{source_session_id}/answers/{answer_id}/revisions/{revision}`. Tất cả thao tác dùng cơ chế xác định chủ sở hữu và kiểm tra yêu cầu ghi của ứng dụng. GET chỉ đọc, không mở phiên hoặc cấp huy hiệu.

| Phương thức và đường dẫn | Đầu vào | Kết quả |
|---|---|---|
| GET `S/repractice-options` | `criterion_id`, `evaluation_id`, tùy chọn ref bài ôn | 200, trạng thái, ref của kết quả nguồn và nội dung đích, khả năng so sánh, lý do và đường dẫn tiếp tục nếu có |
| POST `S/repractice` | Đề nghị tạo lượt bên dưới | 201 khi tạo, 200 khi gửi lại cùng yêu cầu hoặc tiếp tục lượt đúng nguồn |
| GET `/api/sessions/{attempt_session_id}/comparison` | Phiên đích, tùy chọn tiêu chí mở trước | 200, trạng thái đối chiếu và các hàng tiêu chí được phép xem |
| GET `/api/profile/comparisons` | Phân trang theo quy ước của ứng dụng | Danh sách của người hiện tại, loại cặp, ngày, trạng thái, URL chi tiết. Không tải toàn văn trong danh sách |

**Trường hợp revision cùng bài** — Đề xuất dùng URL chi tiết có `answer_id`, `from_revision`, `to_revision` thuộc cùng phiên, ví dụ `/sessions/{id}/comparison?answer_id=A&from_revision=1&to_revision=2`. Truyền cùng bộ tham số cho GET comparison. Chỉ chấp nhận đủ ba trường, hai bản liền kề cùng ID và đúng quyền. Luồng khác phiên dùng liên kết đã lưu, không cho client truyền hai bài tùy ý.

### 6.3. Kiểm tra phiên bản trước khi tạo

| Trạng thái trả về | Ứng xử |
|---|---|
| `resume` | Có lượt đang dở trùng nguồn, tiêu chí, chế độ và phiên bản còn hợp lệ theo cùng kiểm tra bên dưới. Hiện **Tiếp tục luyện** |
| `same_version` | Tra đúng `question_ref` nguồn. Chỉ cho luyện khi phiên bản này vẫn hoạt động, câu và rubric được duyệt, nguồn đã xác minh và có căn cứ xác nhận cùng nội dung |
| `updated_available` | Chỉ còn bản mới đủ điều kiện cùng ngữ cảnh. Hiện cảnh báo mục 2.4, không tạo tới khi đồng ý với chính phiên bản đó |
| `unavailable` | Không còn bản phù hợp hoặc nguồn không đạt điều kiện. Không tạo lượt. Cho xem bài cũ trong giới hạn được phép hoặc tự chọn câu |

**Phân biệt đọc lịch sử và chọn câu cho lượt mới** — [SQLiteRepositoryStore.get_question](../source/Model/repositories/sqlite_repository.py) đọc được cả bản đã ngừng sử dụng. Kiểm tra riêng điều kiện `is_active = 1` và các điều kiện duyệt của `list_approved_questions` cho đúng ref, kể cả khi mở lại và ngay trước khi tạo lượt. Không tự chọn bản đầu danh sách. Bản cũ không còn hoạt động vẫn có thể dùng để đọc kết quả theo quyền hiện có. Nếu chỉ còn bản mới hợp lệ, áp dụng `updated_available`. Nếu không còn bản hợp lệ, dùng `unavailable`.

Kế thừa `role`, `track`, `level`, ngôn ngữ đề và nội dung đã thích nghi từ phiên gốc. Kiểm tra lại cả phần render workspace vốn có thể dùng locale UI cho phiên đơn. Đổi UI VI/EN không được biến đề gốc thành đề khác. Nếu không xác định được cùng nội dung thì không cam kết so sánh. Đề xuất chấm lượt đơn sau khi nộp và đóng phiên, dùng pipeline sẵn có.

**Dữ liệu đi từ Tổng kết đến POST** — `ReportFindingDTO` hiện chỉ có `evaluation_id`. Giao diện gửi ID này kèm tiêu chí cho GET options. Service tìm kết quả hoàn tất khớp đúng bản nộp và ID, trả `source_evaluation_ref` gồm cả ID và version. Khi có bài ôn, lấy `exercise_id` và `version` từ đề xuất khớp `matched_gap` của GET `/api/sessions/{id}/exercises`. Nếu không xác định được duy nhất một phiên bản thì yêu cầu tải lại hoặc chọn đúng bài.

GET options trả các trường `state`, `source_evaluation_ref`, `exercise_ref`, `expected_question_ref`, `expected_rubric_ref`, `comparison_eligible`, `reason` và `resume_url`. Các ref chưa xác định và đường dẫn không áp dụng nhận `null`. Giao diện chỉ chuyển tiếp các ref có căn cứ từ phản hồi này. Không mặc định version 1. Với `resume`, mở URL được trả về. Với `unavailable`, không gửi POST.

**Ví dụ yêu cầu POST giả lập** — Các ID bên dưới chỉ minh họa hình dạng dữ liệu.

```json
{
  "request_id": "demo-retry-001",
  "criterion_id": "c02.q1.semantics",
  "source_evaluation_ref": {"id": "demo-evaluation", "version": 1},
  "exercise_ref": null,
  "expected_question_ref": {"id": "prog.c02.mutable_default_arg.v1", "version": 1},
  "expected_rubric_ref": {"id": "rubric.c02.mutable_default_arg.v1", "version": 1},
  "mode": "same_version"
}
```

Với bản thay đổi, chỉ gửi `mode=updated_independent` sau hành động **Luyện phiên bản mới** cùng hai ref đích mà người dùng vừa xem. Server đọc lại trạng thái và so các ref tại thời điểm tạo. Nếu bản đích đổi thêm, báo xung đột để xác nhận lại. Không tự chọn bản mới khi POST. Đóng cảnh báo hoặc quay lại không sinh phiên. Retry sau mất kết nối dùng lại `request_id`. Cùng khóa, cùng nội dung trả lại lượt đã tạo sau kiểm tra quyền, kể cả khi lượt vừa hoàn tất.

**Ví dụ phản hồi 201**

```json
{
  "session_id": "session.practice.demo2",
  "redirect_url": "/sessions/session.practice.demo2",
  "mode": "same_version",
  "source_answer_ref": {"id": "demo-answer", "revision": 1},
  "criterion_id": "c02.q1.semantics",
  "comparison_eligible": true
}
```

`comparison_eligible` chỉ cho biết tương thích khi tạo. Kết luận thật cần hai kết quả hoàn tất. Lượt cập nhật có giá trị `false` và lý do hiển thị rõ cả trước và sau khi nộp.

### 6.4. Đầu ra so sánh và lỗi

| Thành phần DTO đề xuất | Hợp đồng |
|---|---|
| `state` | `awaiting_submission`, `assessing`, `failed`, `independent`, `unavailable`, `ready`. Có `reason` và `retryable` khi có thể phục hồi |
| `kind`, `focus_criterion_id` | `revision` hoặc `repractice`, ID tiêu chí cần mở. Cặp revision có thể không có tiêu chí ưu tiên |
| `before`, `after` | Khi được phép trả về, mỗi bên có session ID, answer ref, evaluation ref đủ phiên bản, question/rubric ref, thời điểm nộp và URL xem đúng revision |
| `criteria[]` | Chỉ có kết luận khi ready. Mỗi hàng có ID, nhãn, điểm tối đa, hai trạng thái, hai điểm có thể để null, căn cứ từng bên, mã kết quả, `delta` có thể để null và hành động kế tiếp |
| `result` | Theo thứ tự bảng 4.4 dùng `insufficient_evidence`, `resolved`, `partly_improved`, `needs_practice`, `maintained`, `needs_review`. Service tính delta bằng điểm sau trừ điểm trước khi cả hai hợp lệ |
| `next_action` | Loại hành động và đích nội bộ đã kiểm tra. UI dịch nhãn. Khi không có câu mới xác định thì hiển thị lối tự chọn |

**Ví dụ một phần tử của `criteria[]`** — Dữ liệu tổng hợp. Hai bên dùng nhận xét quan sát, không tô sáng trích dẫn.

```json
{
  "criterion_id": "c02.q1.semantics",
  "label": "Thời điểm khởi tạo đối số mặc định",
  "maximum_score": 2,
  "before": {
    "status": "unmet",
    "score": 1,
    "evidence": [{"answer_ref": {"id": "demo-answer", "revision": 1}, "observation": "Chưa giải thích thời điểm khởi tạo."}]
  },
  "after": {
    "status": "met",
    "score": 2,
    "evidence": [{"answer_ref": {"id": "demo-retry-answer", "revision": 1}, "observation": "Đã chỉ ra thời điểm định nghĩa hàm."}]
  },
  "result": "resolved",
  "delta": 1,
  "next_action": {"kind": "choose_question", "url": "/question-bank"}
}
```

**Lỗi** — Tái sử dụng `ApiErrorResponse` với `error_code`, `message`, `retryable`, `recovery_action` và ref an toàn khi phù hợp. Đề xuất mã mới chỉ cho trường hợp hiện chưa có mã, đồng bộ enum và bản dịch khi duyệt.

| HTTP | Trường hợp | Phục hồi |
|---|---|---|
| 403 / 404 | Sai chủ sở hữu hoặc không tìm thấy phiên, bản nộp, cặp | Không tiết lộ nội dung. Quay về lịch sử |
| 409 | Gửi trùng khóa khác payload, phiên chưa đủ điều kiện, ref thay đổi sau bước kiểm tra | Phân biệt xung đột yêu cầu và phiên bản. Đọc lại lựa chọn, không tạo phiên ngầm |
| 410 | Nguồn hết hạn theo quy tắc phiên hoặc API cũ bị gỡ | Giữ phân biệt `SESSION_EXPIRED` và `FEATURE_RETIRED`. Chọn bài khác |
| 422 | Revision sai, thiếu trường, tiêu chí không thuộc bài hoặc bài ôn không khớp | Báo trường sai, giữ nguyên lựa chọn còn hợp lệ |
| 5xx / mất mạng | Chưa rõ kết quả giao dịch | Giữ bài và ID yêu cầu. Thử lại an toàn, không gửi lại bài làm để tạo lượt khác |

Lỗi chấm là trạng thái của lượt đã lưu. Chỉ thử chấm lại đúng answer ref khi pipeline cho phép. Không gọi provider từ màn hình so sánh. Không hiển thị đoạn trích của phiên đang khóa qua luồng phụ.

<a id="delivery"></a>

## 7. Bốn PR và điều kiện bàn giao

Mỗi PR đi từ nhánh riêng vào `dev`, dùng nền đã chứa thay đổi phụ thuộc. Có thể chuẩn bị thiết kế song song. Thứ tự phát hành đề xuất là PR 1 → PR 2 → PR 3 → PR 4. P3 là giai đoạn nghiên cứu về sau, khác với PR số 3.

| PR | Giai đoạn và phụ thuộc | Phạm vi thực hiện | Điều kiện hoàn thành |
|---|---|---|---|
| **1. Ngày luyện** | P0.1, độc lập | Service thống nhất tập ngày và tín hiệu huy hiệu. View sửa nhãn, lời nhắc tuần trên Dashboard và Lộ trình. Không di chuyển trang | A01–A05. Huy hiệu cũ còn nguyên. Không đổi API tạo phiên |
| **2. Ôn và luyện lại** | P0.2 rồi P0.3. Chốt hợp đồng trước khi thay UI | Model và repository liên kết, Service kiểm tra phiên bản và tạo lượt, Control options/POST, View Tổng kết, Ôn nhanh và workspace | B01–B12. Nộp xong xem kết quả thường dù PR 3 chưa có. Chưa hiện nút tới trang so sánh chưa triển khai |
| **3. Đối chiếu** | P1.1, cần liên kết của PR 2 | Đối chiếu, cố định ref kết quả, API chi tiết và danh sách, trang So sánh, Tiến bộ trong hồ sơ. Dùng chung kết quả so sánh, áp dụng điều kiện theo loại cặp ở 4.4 và lưu nguồn lần trao | C01–C08. Đọc được lượt hợp lệ từ PR 2. Giữ đường tới Huy hiệu hiện có cho tới PR 4 |
| **4. Sắp xếp lại điều hướng** | P1.2, P2.1, P2.2. Cần dữ liệu ngày và cặp so sánh | Hôm nay đủ thống kê và lịch, lộ trình theo căn cứ, điều hướng desktop/mobile, nhóm huy hiệu, ngừng trao `evidence-answer`, tách xem trước và áp dụng lộ trình | D01–D07. Không còn đường dẫn cụt, số liệu trùng hoặc lối vào chồng nhau. Hoàn thành kiểm thử xuyên suốt |

### Điểm chạm để bắt đầu từng PR

| PR | Nguồn cần đọc và giữ tương thích |
|---|---|
| 1 | [DashboardService](../source/service/dashboard_service.py), [PracticeActivity](../source/service/practice_activity.py), [BadgeService](../source/service/badge_service.py), [mục tiêu](../source/service/practice_goal_service.py), [JS lộ trình](../source/view/static/js/learning_path.js) |
| 2 | [Báo cáo](../source/service/session_report_service.py), [tổng kết](../source/Control/session_summary_controller.py), [câu hỏi](../source/Control/question_controller.py), [SQLite](../source/Model/repositories/sqlite_repository.py), [Tổng kết HTML](../source/view/templates/summary.html), [bài ôn JS](../source/view/static/js/exercise.js), [fixture Tổng kết](../test/fixtures/api/session_summary.json), [fixture bài ôn](../test/fixtures/api/exercise_recommendations.json) |
| 3 | [Đánh giá](../source/Model/evaluation.py), [hồ sơ](../source/service/competency_profile_service.py), [xem bài](../source/view/templates/answer_review.html), [trang năng lực](../source/view/templates/profile.html), [danh mục huy hiệu](../source/Model/badge.py) |
| 4 | [Khung điều hướng](../source/view/templates/base.html), [Hôm nay](../source/view/templates/dashboard.html), [Lịch sử](../source/view/templates/history.html), [Huy hiệu](../source/view/templates/badges.html), [Lộ trình](../source/view/templates/learning_path.html), [thông báo](NOTIFICATIONS.md) |

<a id="tests"></a>

## 8. Ma trận nghiệm thu

Mọi ví dụ dùng dữ liệu tổng hợp, đồng hồ cố định và kết quả đánh giá giả lập. Không gửi bài thật ra dịch vụ ngoài. Mỗi mã dưới đây cần có test hoặc bằng chứng thao tác tái hiện trong PR tương ứng.

### A. Ngày luyện

| ID | Dữ liệu hoặc thao tác | Kết quả cần thấy |
|---|---|---|
| A01 | Mở rồi dừng ba phiên vào T2, T4, T6, không nộp, tài khoản mới | 0 ngày. Hai tiến độ huy hiệu 0/3 và 0/7. Không có thông báo trao mốc |
| A02 | Trong PR 1 tạo hai bộ dữ liệu giả lập riêng theo hướng dẫn dưới bảng. Cùng ngày so với hai revision qua nửa đêm giờ Việt Nam | Bộ A có 1 ngày, bộ B có 2 ngày trên Hôm nay, Lộ trình và tiến độ hai huy hiệu. Cả hai bộ vẫn chỉ dùng bản cuối khi đọc kết quả gần nhất |
| A03 | Nộp lúc 16:59 và 17:01 UTC ngày Chủ nhật | Hai ngày theo UTC+7 thuộc hai tuần, không cộng cả hai vào cùng tuần |
| A04 | Mục tiêu 3 ngày, nộp T2, T4, T6, xem Chủ nhật rồi nộp thêm | Ban đầu đạt 3/3, không nhắc nối chuỗi. Sau đó 4 ngày, thanh tối đa 100%. Đổi mục tiêu có hiệu lực thứ Hai sau |
| A05 | Tài khoản từng nhận huy hiệu theo quy tắc cũ, tải lại nhiều lần và mở đồng thời | Không thu hồi, không trao hoặc thông báo trùng. Ngày luyện trên các màn hình giống nhau |

**Chuẩn bị A02 trong PR 1** — [Bài test có hai revision](../test/service/test_badge_notifications.py) hiện kế thừa cùng `submitted_at` khi tạo revision 2, chỉ dùng để tham khảo cách dựng dữ liệu. Chưa có sẵn mẫu hai ngày. Dùng hai người học giả lập chưa có lịch sử và cố định thời điểm đọc là 2026-12-08 10:00 UTC+7. Tạo dữ liệu ở tầng repository, không mở chức năng sửa câu đã khóa.

- **Bộ A** — Cùng một answer ID, revision 1 lúc 2026-12-07 16:58 UTC, revision 2 lúc 16:59 UTC cùng ngày. Thêm một câu khác trong cùng ngày Việt Nam. Ngày 08/12 chỉ lưu nháp và chấm lại bài đã nộp. Tập ngày dự kiến là {07/12}, tiến độ 1/3 và 1/7.
- **Bộ B** — Giữ nguyên các điều kiện của A, chỉ dời revision 2 tới 2026-12-07 17:01 UTC, tức 00:01 ngày 08/12 ở Việt Nam. Tập ngày dự kiến là {07/12, 08/12}, tiến độ 2/3 và 2/7. Cả hai ngày trong cùng tuần. Chạy riêng A03 để kiểm tra chuyển tuần.

### B. Tổng kết, ôn và luyện lại

| ID | Dữ liệu hoặc thao tác | Kết quả cần thấy |
|---|---|---|
| B01 | 7 câu đã chấm, tổng 21 tiêu chí gồm 14 đạt, 5 chưa đạt, 2 chưa đủ căn cứ | Đúng 7/7 và ba nhóm tiêu chí. Không có điểm hoặc phần trăm toàn phiên |
| B02 | Ưu tiên 1 không có bài ôn, ưu tiên 2 có | Tiêu điểm giữ lỗi 1 và mở đúng bài gốc. Bài của lỗi 2 vẫn tìm được trong phần còn lại |
| B03 | Hai tiêu chí hoặc hai bài dùng chung một exercise | Back, tải lại và mở lại liên kết từ Tổng kết đều giữ đúng phiên, revision và tiêu chí đã chọn |
| B04 | Chờ chấm, lỗi có thể thử lại, kết thúc sớm, đang làm, hết hạn đã nộp đủ hoặc còn câu trống | Đúng quyền xem và nhánh mục 3.1. Không lộ kết quả bị khóa, không suy ra “đã đạt” từ danh sách lỗi trống |
| B05 | Không có lỗi xác nhận nhưng một tiêu chí thiếu căn cứ. Sau đó thử bộ dữ liệu tất cả đều đạt | Trường hợp đầu mời bổ sung qua lượt mới. Trường hợp sau cho luyện tiếp, không tự mở lộ trình |
| B06 | Luyện lại câu Java khi có bản mới hơn nhưng bản gốc vẫn hoạt động, được duyệt và xác nhận được cùng nội dung. Đổi ngôn ngữ UI | Giữ đúng phiên bản cũ, track Java, cấp độ, ngôn ngữ đề và rubric. Bài gốc không đổi |
| B07 | Bản gốc vẫn đọc được nhưng đã bị rút (`is_active = 0` dù còn `approved`), chỉ còn bản mới hợp lệ. Hủy rồi xác nhận | Hủy không tạo phiên. Xác nhận tạo một lượt độc lập, không có so sánh hoặc thưởng tăng điểm với bản cũ |
| B08 | Không còn nội dung hợp lệ hoặc bản vừa đổi hoặc bị rút giữa GET và POST | Không mở phiên sai. Thông báo cập nhật, tải lại lựa chọn hoặc tự chọn câu khác |
| B09 | Bấm hai lần, gửi lại sau mất mạng, trùng khóa khác nội dung, lỗi giữa hai bước ghi | Một phiên cho cùng yêu cầu, xung đột khi khác nội dung. Không phiên mồ côi khi giao dịch thất bại |
| B10 | Truy cập khác chủ, ID không có, revision không thuộc phiên, tiêu chí sai | Từ chối phù hợp, không lộ trích đoạn, không ghi liên kết. API cũ đúng quyền vẫn trả 410 |
| B11 | Có phiên dở không liên quan và có lượt dở cùng nguồn | Hôm nay ưu tiên tiếp tục. Từ bài ôn chỉ tiếp tục đúng lượt, không tự đóng hoặc ghi đè phiên khác |
| B12 | Phiên chẩn đoán, phiên gắn nhiệm vụ, luyện đơn từ kho, phiên không nộp câu nào | Lối quay về đúng ngữ cảnh, không tự áp dụng kế hoạch. Kho vẫn tạo lượt thường, không tự gắn nguồn |

### C. Đối chiếu và hồ sơ

| ID | Dữ liệu hoặc thao tác | Kết quả cần thấy |
|---|---|---|
| C01 | Rubric giả lập có thang 0, 1, 2. Thử null→2, 0→2, 0→1, 1→1, 2→2, 2→1 và 1→0 | Đủ sáu nhãn đúng mục 4.4. Trường hợp null không có delta hoặc huy hiệu |
| C02 | A→B, B→C và lần D khởi tạo từ A. Gặp lại câu đó trong một phiên thường E | B so A, C so B, D so A. E không ghép vào chuỗi |
| C03 | Cùng câu nhưng khác rubric, khác thang điểm, khác ngữ cảnh track hoặc thiếu ref | Không trừ điểm giữa hai phiên bản, không cấp mốc cải thiện |
| C04 | Bản nộp có dấu tiếng Việt, xuống dòng, ký tự ngoài BMP, mã nguồn, trích đoạn sai offset hoặc chỉ có observation | Chỉ tô đúng trích đoạn hợp lệ trên đúng revision. Không cắt sai ký tự, không biến nhận xét thành câu trích |
| C05 | Chấm chưa xong, lỗi rồi thử lại, tải lại sau hoàn tất | Không tạo cặp giả, chỉ một kết quả đối chiếu hợp lệ, giữ bài đã lưu |
| C06 | Thử trên hai tài khoản mới. Trường hợp 1 chỉ tiêu chí phụ tăng, tiêu chí đích giữ nguyên. Trường hợp 2 tiêu chí đích tăng, tiêu chí phụ giảm. Mở Hồ sơ và Huy hiệu đồng thời | Trường hợp 1 không trao. Trường hợp 2 trao đúng một lần, liên kết đúng tiêu chí đích và cặp đã chốt. Hiện cả phần tăng và giảm. Kiểm tra thêm tiêu chí đích giảm hoặc thiếu bằng chứng trong khi tiêu chí phụ tăng, đều không trao |
| C07 | Hai revision liên tiếp trong phiên cũ và huy hiệu cũ không có nguồn | So revision đúng nhãn. Huy hiệu thiếu nguồn giữ ngày trao, không gán nhầm cặp mới |
| C08 | Tài khoản khác mở URL chi tiết, danh sách, đường dẫn từ huy hiệu. Một bên đã bị xóa | Không thể xem dữ liệu của người khác. Khi nguồn mất thì không hiện đoạn trích hoặc kết luận thay thế |

### D. Điều hướng và kế hoạch học

| ID | Dữ liệu hoặc thao tác | Kết quả cần thấy |
|---|---|---|
| D01 | Mở và đóng lịch năm từ Hôm nay, chọn ngày, vào Lịch sử | Xem đúng hoạt động trên Dashboard. Lịch sử vẫn mở danh sách phiên |
| D02 | Mở thông báo cũ `/badges#badge-title-…` trên desktop và mobile | Đúng huy hiệu, nhóm được mở, đúng mục Năng lực của tôi đang chọn. Không lặp pill Huy hiệu |
| D03 | Người chưa nhận và đã nhận `evidence-answer` | Không trao mới. Người đã nhận còn thấy mốc cũ. Tổng số mốc hoạt động đúng mẫu số |
| D04 | Có đồng thời phiên dở, kế hoạch đang dùng và gợi ý mới | Ưu tiên đúng theo mục 1.2. Khi không còn phiên dở, chuyển sang nhiệm vụ phù hợp của kế hoạch, sau đó mới dùng gợi ý |
| D05 | Xem trước lộ trình mới, vượt quỹ thời gian, đổi track, quay lại và áp dụng | Có lý do, ước tính và cảnh báo. Không mất kế hoạch cũ khi hủy, không đổi ngầm khi thay mục tiêu |
| D06 | Kế hoạch gồm 5 bài trong danh mục lớn hơn, hoàn thành 2 bài. Có lượt cùng câu trước thời điểm giao | Hiển thị 2/5. Lượt cũ không thay thế nhiệm vụ mới. Đánh dấu đã đọc không suy ra đã đạt tiêu chí |
| D07 | Không có lịch sử, không có mục tiêu, không có kế hoạch, lỗi tải một khối | Có hành động hợp lệ, phần còn dùng được không bị che, không sinh thành tích giả |

### F. Nghiệm thu lại trên nền dev

| Mã | Thao tác và dữ liệu | Bằng chứng cần thấy |
|---|---|---|
| F01 | Mở Dashboard chưa có dữ liệu và có lịch sử | Một việc chính theo D04. Tab số câu, điểm rubric, phân rã độ khó, điểm cần cải thiện, tuần, chuỗi hiện tại và kỷ lục, lịch bốn tuần, lịch năm và hoạt động theo ngày vẫn truy cập được. |
| F02 | Vào thẳng Lộ trình với hồ sơ trống, không JD, không công nghệ | Mời luyện hoặc đối chiếu JD, cho chọn nội dung. Không gán công nghệ, không tạo cả track hay gán yếu. |
| F03 | So hồ sơ có điểm cần luyện, chỉ thiếu căn cứ, điểm mạnh và mục chưa ánh xạ | Hiện riêng `needs_practice`, `insufficient_evidence`, `observed_strength` và phần chưa có bài. Thiếu căn cứ dẫn tới luyện kiểm chứng, không cho 0. Không tự xếp học lại điểm mạnh. |
| F04 | Mở JD có yêu cầu rõ, ưu tiên, mơ hồ và mục ngoài danh mục. Thử ID lạ hoặc trích sai | Service đối chiếu JD gốc và danh sách hợp lệ, tự phân loại bắt buộc, ưu tiên, chưa rõ. Chỉ nhận ánh xạ có căn cứ. Báo phần thiếu, kể cả khi không có bài nào. Không gửi câu trả lời để suy luận. |
| F05 | Xem trước hai lần cùng đầu vào, giảm giờ và số tuần | Cùng bài đã duyệt và lịch, có căn cứ tới kỹ năng, tiêu chí hoặc JD, lý do cho từng tiên quyết, ước tính và tên các bài chưa xếp được. Không nén thời lượng để vừa quỹ. |
| F06 | Đang học, xem trước, hủy, tải lại, thử áp dụng bản cũ ở hai tab | Hủy và lỗi giữ nguyên ID, lịch và tiến độ. Bản cũ bị từ chối khi dữ liệu đổi. Chỉ xác nhận mới lưu phiên bản mới và giữ tiến độ theo ID tương thích. |
| F07 | Đổi hồ sơ, JD hoặc phiên bản danh mục, quay lại hai trang | Mời xem trước lại, không tự thay bản đã áp dụng. Cùng việc tiếp theo, cùng bài. Đếm theo ID của kế hoạch như D06, tự đánh dấu không xác nhận năng lực. |
| F08 | Thao tác thật trên desktop, mobile và bàn phím | Ảnh trước/sau hai trang, kiểm tra tab, focus, hủy, áp dụng, lỗi, tải lại và tràn ngang. Tách kết quả trình duyệt khỏi test tự động. |

### 8.1. Kiểm tra giao diện cho mỗi PR có View

- [ ] Đối chiếu hai ngôn ngữ, sáng/tối, màn hình 320, 390, 768, 1024 và 1440 px, phóng chữ 200%. Không mất chữ Việt, tràn ngang toàn trang hoặc che nút bởi thanh điều hướng. Khối mã và lịch rộng có vùng cuộn riêng.
- [ ] Chỉ dùng bàn phím đi từ Tổng kết tới Ôn, tạo lượt, nộp và xem so sánh. Kiểm tra thứ tự Tab/Shift+Tab, Enter/Space, focus rõ và không kẹt ở editor. Thử B07 cả trên mobile. Cảnh báo do thao tác mở phải được đọc và nằm trong tầm nhìn. Hủy trả focus về nút mở. Thăm dò nền không cướp focus.
- [ ] Đọc thử bằng trình đọc màn hình. Có tên nút, tiêu đề, văn bản thay thế cho trạng thái ngày và biểu đồ, tên trước/sau cho từng trích dẫn. Thông báo khi chấm xong hoặc lỗi, không đọc lại mỗi lần thăm dò.
- [ ] Kiểm tra chữ thường đạt tỷ lệ tương phản mục tiêu 4,5:1, chữ lớn và dấu hiệu giao diện thiết yếu 3:1. Màu không là tín hiệu duy nhất. Giảm chuyển động theo tùy chọn thiết bị. Đo trên cả hai chủ đề.
- [ ] Chụp desktop và mobile với dữ liệu giả lập, gồm ít nhất luồng chính, một trạng thái trống, một lỗi và cảnh báo đổi phiên bản ở nơi liên quan. Kiểm tra nút quay lại, liên kết sâu và đổi locale khi đang đọc.
- [ ] Đây là tiêu chí kiểm thử dự kiến. Chỉ ghi nhận đạt sau khi có bằng chứng thực tế trên giao diện triển khai.

### 8.2. Lệnh kiểm thử dự kiến khi có code

Chạy từ gốc repo bằng CPython 3.11, môi trường đã đồng bộ theo [README](../README.md). Dùng SQLite tạm và provider giả lập. Bổ sung test mới cho các dòng ma trận chưa có test. Các lệnh dưới đây liệt kê các bộ kiểm thử hiện có, chưa phải kết quả chạy.

| Phạm vi | Lệnh |
|---|---|
| PR 1 | `uv run --locked python -m pytest -q test/Control/test_practice_goals.py test/Control/test_dashboard.py test/service/test_badge_notifications.py` |
| PR 2 | `uv run --locked python -m pytest -q test/Control/test_session_summary.py test/Control/test_deferred_assessment_report.py test/view/test_u05_summary.py test/view/test_u06_exercises.py` |
| PR 3 | `uv run --locked python -m pytest -q test/service/test_competency_profile.py test/Control/test_profile_ui.py test/service/test_badge_notifications.py` |
| PR 4 | `uv run --locked python -m pytest -q test/view/test_session_history.py test/Control/test_dashboard.py test/Control/test_profile_ui.py` |
| JS trọng yếu | `node --test test/view/deferred_summary.test.cjs test/view/api_client_contract.test.cjs test/view/notifications.test.cjs test/view/i18n.test.cjs test/view/workspace_recovery.test.cjs` |
| Hồi quy toàn bộ | `uv run --locked python -m pytest` và `node --test` từ thư mục gốc, xác nhận danh sách test được phát hiện |

<a id="release"></a>

## 9. Phát hành, đo lường và câu hỏi còn mở

### 9.1. Trình tự an toàn

1. Đối chiếu lại với đầu nhánh `dev` trước từng PR. Ghi nhận bộ test nền cùng môi trường. Nếu có lỗi sẵn, tách khỏi lỗi mới. Chỉ dùng fixture tổng hợp trong ảnh và báo cáo.
2. Chạy thử nâng cấp trên DB mới và bản sao DB giả lập có phiên dở, bản nộp cũ, kế hoạch, thông báo và huy hiệu. Kiểm tra chạy migration hai lần, lỗi giữa giao dịch, số bản ghi cũ, khóa ngoại và khả năng đọc lại bằng bản trước. [SQLiteRepositoryStore](../source/Model/repositories/sqlite_repository.py) hiện ghi `SCHEMA_VERSION = 4`. Đối chiếu lại số mới nhất trên nhánh đích trước từng PR. Mỗi PR đổi schema phải cập nhật cả DB mới, đường nâng cấp và [test đang cố định version 4](../test/service/test_diagnostic_selection.py). Giữ ca nâng cấp từ v3. Kiểm tra chuyển lịch sử ẩn danh qua [claim_anonymous_history](../source/Model/repositories/account_repository.py), truy vấn danh sách và chi tiết theo chủ mới của cả hai phiên, chủ cũ mất quyền. Không cần nhân đôi khóa chủ trên bảng liên kết để chứng minh quyền.
3. Triển khai phần lưu và đọc trước khi bật nút dẫn tới tính năng mới. PR 2 tự hoạt động khi chưa có màn so sánh. PR 3 có thể đọc liên kết PR 2 chưa có bản đối chiếu cố định. PR 4 chỉ dọn điều hướng cũ khi các lối mới hoạt động.
4. Nếu phát hiện so sai bản nộp, lộ kết quả sai chủ, mất nháp hoặc trao thưởng lặp, dừng mở lượt mới và tạm ngừng phần đối chiếu/trao thưởng bị ảnh hưởng. Quay về đọc kết quả từng câu. Giữ dữ liệu và liên kết đã ghi, không xóa bảng hoặc thu hồi hàng loạt. Nếu quay về phiên bản cũ, tránh bật lại quy tắc trao mốc đã nghỉ.
5. Mỗi PR đính kèm danh sách mã nghiệm thu, lệnh và kết quả, thay đổi hợp đồng, ảnh, lỗi còn lại và cách quay lui. Không đánh dấu hoàn thành khi chưa kiểm tra các đường dẫn cũ.

### 9.2. Đo hiệu quả sau phát hành

Đề xuất theo dõi bằng dữ liệu tổng hợp sẵn có hoặc bổ sung sau khi duyệt. Chưa có số liệu nền hoặc chỉ tiêu tỷ lệ. Không lưu nội dung câu trả lời, trích dẫn hoặc token trong sự kiện.

| Câu hỏi | Cách đo đề xuất | Giới hạn |
|---|---|---|
| Ôn xong có quay lại nộp không? | Số cặp bản nộp nguồn và tiêu chí có bài ôn được mở rồi có lượt liên kết đã nộp trong 7 ngày, chia số cặp đã mở bài ôn có đủ 7 ngày quan sát | Khi chỉ đo được mở bài, gọi đúng là “sau khi mở bài ôn”. Không kết luận đã đọc xong |
| Có sửa được điểm thiếu không? | Tỷ lệ tiêu chí đích chuyển từ chưa đạt sang đạt trong lượt đầu so sánh được trên cùng câu. Báo kèm số cặp đủ dữ liệu và số cặp bị loại theo lý do | Báo riêng tăng một phần, giảm và thiếu bằng chứng. Không gộp với sửa revision |
| Có vận dụng trên câu khác không? | P3 mới đo theo cặp câu tương đương đã duyệt. Báo cả số chủ đề có câu tương đương và số lần đạt trên số lượt có kết quả hợp lệ | Chưa có dữ liệu thì ghi “Chưa đo được” |

### 9.3. Các lựa chọn kỹ thuật cần review trước khi code

| Thời điểm | Đề xuất mặc định để review | Phần đã thống nhất cần giữ |
|---|---|---|
| Trước PR 2 | Dùng bảng liên kết riêng, API mục 6, khóa yêu cầu theo phiên nguồn | Lượt đơn mới, nguồn rõ ràng, không tự đổi phiên bản, không ghép theo thời gian |
| Trước PR 3 | Cố định kết quả đích sau khi đóng lượt. Dùng URL riêng cho chi tiết | Giữ điều kiện theo loại cặp ở 4.4, dùng chung phép đối chiếu, tách thiếu bằng chứng khỏi điểm 0, không sửa bài cũ |
| Trước PR 4 | Giữ mục lưu niệm riêng, đếm theo danh mục đang hoạt động. Chọn bố cục lịch 52 tuần theo kết quả kiểm tra trên điện thoại | Bảo toàn mốc cũ, đường dẫn, trạng thái điều hướng và lối học dài hạn |
| Sau bốn PR | Xem xét độ phủ nội dung, lịch sử mục tiêu tuần và chỉ số ở mục 9.2 trước khi duyệt P3 | Chưa tạo huy hiệu chuyên môn, chuỗi tuần hoặc tuyên bố vận dụng khi chưa đủ căn cứ |
