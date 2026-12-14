# Từ mục tiêu đến buổi học hôm nay

> **Thay đổi phạm vi 14/12/2026** · [Nghiệm thu giao diện luyện tập](PRACTICE_UI_VERIFICATION.md) thay thế các yêu cầu và ảnh giao diện Lộ trình bên dưới. Đã gỡ trang này và các lối vào, giữ API và dữ liệu. Dashboard dùng thanh phần trăm theo tuần.

**Cập nhật 14/12** · Áp dụng [tiêu chí F01–F08](INTERVIEW_PRACTICE_REDESIGN_SPEC.md#tests) cho Dashboard và Lộ trình. Mục tiêu đã chọn có thể xác định công nghệ. Nếu chưa chọn và JD không yêu cầu, giữ trống. Bắt đầu từ năng lực và JD, mở danh mục khi cần. Các bước triển khai tháng 12 bên dưới ghi lại bối cảnh cũ.

Luồng và kế hoạch triển khai cho interviewUS · 12/12/2026 · Đã duyệt hướng triển khai

**Người học đặt mục tiêu một lần.** Lộ trình dùng mục tiêu ấy để chọn nội dung. Mỗi lần quay lại, người học thấy đúng việc đang làm và biết lúc nào ngày luyện được ghi nhận.

## 1. Hành trình người học

```mermaid
flowchart TD
  G["Lưu mục tiêu luyện tập"] --> I{"Muốn kiểm tra đầu vào?"}
  I -->|Có| D["Làm 6 câu → Xem kết quả"]
  I -->|Để sau| H["Hôm nay · Luyện ngay hoặc lập kế hoạch"]
  D -->|Tạo kế hoạch từ kết quả| P
  D -->|Để sau| H
  H -->|Lập kế hoạch| P["Xem trước · Chọn quỹ giờ và thời hạn"]
  P -->|Áp dụng| T["Hôm nay và Lộ trình cùng chỉ một việc"]
  P -->|Hủy| H
  T --> R["Đọc hoặc thực hành"]
  R -->|Lưu tiến độ học| T
  T --> Q["Luyện câu gắn với bài"]
  H -->|Luyện ngay| Q2["Luyện một câu hoặc phỏng vấn"]
  Q --> S["Lưu câu trả lời"]
  Q2 --> S
  S --> W["Ghi nhận ngày nếu là lần đầu trong ngày"]
  W --> M{"Khớp nhiệm vụ?"}
  M -->|Có| C["Đánh dấu câu đã nộp"]
  M -->|Không| K["Giữ nguyên nhiệm vụ"]
  C --> F["Xem phản hồi · Học tiếp hoặc dừng"]
  K --> F
  F -->|Lần sau| A{"Đã có kế hoạch?"}
  A -->|Có| T
  A -->|Chưa| H
```

### Lần đầu

1. **Mục tiêu** giữ ba lựa chọn hiện có. Ví dụ Python Backend, Fresher, 3 ngày luyện mỗi tuần. Sau khi lưu vẫn hỏi người học có muốn kiểm tra đầu vào hay không.
2. **Làm ngay** mở bài 6 câu đúng hướng và cấp độ. Một lần nộp đã đủ tính ngày. Khi kết quả có căn cứ, nút **Tạo kế hoạch từ kết quả** mở bản xem trước. Người học có thể xem lý do ưu tiên bài, chẳng hạn một tiêu chí chưa đạt kèm đoạn trích. Nếu đang chờ chấm, cho xem kế hoạch cơ bản hoặc quay lại sau.
3. **Để sau** về Hôm nay với nút **Luyện một câu** và liên kết nhỏ **Lập kế hoạch học**. Không thêm bước bắt buộc. Khi chưa có dữ liệu, gợi ý phần nền tảng ngắn và vẫn cho chọn toàn bộ lộ trình. Không gắn nhãn yếu.
4. **Thiết lập kế hoạch** hiển thị một dòng “Python Backend · Fresher · 3 ngày luyện/tuần” kèm **Sửa mục tiêu**. Chỉ hỏi thêm quỹ giờ mỗi tuần và số tuần hoặc thời hạn. Đổi nhóm lựa chọn “Mục tiêu” hiện nay thành **Phạm vi học**. Đưa bài đã biết, chủ đề muốn học, ưu tiên theo hồ sơ và JD vào **Tùy chỉnh**.
5. **Xem trước** cho thấy việc đầu tiên, lý do và khả năng hoàn thành. Nếu thiếu giờ, nêu phần chưa xếp được, đề xuất giãn thời hạn, tăng giờ hoặc giảm phạm vi. Chỉ **Áp dụng kế hoạch** mới thay kế hoạch đang dùng. Hủy hoặc lỗi lưu phải giữ kế hoạch cũ và cho người học sửa lại lựa chọn.

Nếu đi thẳng vào Lộ trình khi chưa đặt mục tiêu, vẫn được xem bài, lập kế hoạch độc lập hoặc **Đặt mục tiêu** rồi quay về đúng chỗ. Nếu đã có kế hoạch nhưng chưa có mục tiêu, dùng công nghệ của kế hoạch để điền gợi ý khi mở biểu mẫu. Chỉ lưu khi người học xác nhận.

### Quay lại mỗi ngày

| Tình huống | Hôm nay và Lộ trình | Hành động chính |
| --- | --- | --- |
| Có phiên dở thuộc tài khoản | Ghi rõ tên phiên và câu đang làm, kể cả khi vừa đổi hướng | Tiếp tục phiên |
| Có kế hoạch phù hợp | Tên việc kế tiếp, thời lượng ước tính, tên bài. Mở đúng phần đang học | Đọc tiếp / Làm bài tập / Luyện một câu |
| Chưa luyện hôm nay, đang đọc hoặc thực hành | Nếu có câu phù hợp, hiện một liên kết phụ **Luyện nhanh theo bài**. Học tiếp vẫn là hành động chính | Có thể chuyển thẳng sang câu luyện |
| Chưa có kế hoạch hoặc không còn việc phù hợp | Dùng gợi ý luyện đã có. Nếu thiếu câu khớp bài, nói rõ đây là câu luyện chung | Luyện một câu / Mở kho câu hỏi |
| Đã nộp hôm nay | Bỏ lời nhắc giữ chuỗi. Giữ vị trí đọc dở, phản hồi nằm ở Tổng kết | Học tiếp nếu muốn |
| Đủ số ngày trong tuần | Chúc mừng một lần trong ô tuần. Cho tiếp tục học nếu kế hoạch còn việc | Học tiếp |
| Hết việc trong bài hoặc kế hoạch | Không quay về nhiệm vụ đầu đã xong. Mở phần còn thiếu của bài, bài kế tiếp đủ điều kiện hoặc tổng kết nếu đã hoàn thành | Xem bài tiếp theo / Xem lại kế hoạch |

Một phiên dở luôn ưu tiên. Khi đủ ngày, trạng thái hoàn thành tuần chỉ thay đổi ô tuần. Nếu chưa đặt mục tiêu nhưng có kế hoạch đang học, vẫn tiếp tục được kế hoạch đó.

### Phân bổ thông tin

- **Hôm nay** thay nội dung ô gợi ý đang có. Giữ vòng số câu riêng biệt, thanh mục tiêu tuần, chuỗi và lịch hoạt động duy nhất. Liên kết **Xem kế hoạch** mở đúng bài, không thêm thẻ hay lịch.
- **Lộ trình học** giữ bản đồ chặng, bài học và quỹ giờ. Đầu trang chỉ có việc tiếp theo và một dòng ngắn như “Tuần này 2/3 ngày · Nộp 1 câu để nối chuỗi” khi phù hợp. Sau khi nộp, thay bằng “Đã ghi nhận hôm nay”. Chi tiết chuỗi dẫn về Hôm nay.
- **Tổng kết** sau khi nộp đúng câu của kế hoạch hiển thị “Đã xong câu luyện · 3/3 ngày tuần này” và **Quay lại bài học**. Khi chưa chấm xong, vẫn báo đã lưu, không kết luận năng lực. Không phát lại thông báo khi mở lịch sử.
- **Tài khoản** sửa mục tiêu tại một nơi. Từ lộ trình, sửa xong quay lại bản nháp đã nhập nếu còn phù hợp. Điện thoại giữ một nút chính trong tầm tay. Lý do ưu tiên nằm trong phần mở rộng dùng được bằng chạm và bàn phím.

## 2. Quy tắc đề xuất

### Ba kết quả của cùng một thao tác

| Hoạt động | Kế hoạch | Số ngày luyện và chuỗi | Vòng câu hỏi và năng lực |
| --- | --- | --- | --- |
| Mở tài liệu, mở phiên, lưu nháp | Giữ chỗ nếu có | Không cộng | Không đổi |
| Đánh dấu đã đọc, đã thực hành, đã học cả bài | Cập nhật phần tự học, tính lại thời lượng còn lại | Không cộng | Không tạo điểm hay xóa tiêu chí cần ôn |
| Nộp đúng câu đang được giao | Đánh dấu riêng câu đó. Các phần tự học giữ nguyên | Ghi nhận ngày nếu chưa có | Đếm câu riêng biệt theo quy tắc hiện có. Chờ kết quả có căn cứ mới cập nhật năng lực |
| Nộp câu khác, kể cả phỏng vấn hoặc kiểm tra đầu vào | Chỉ đánh dấu nếu khớp nhiệm vụ đã giao | Cùng quy tắc một ngày | Giữ cách tính hiện có |
| Nộp thêm trong ngày, kể cả từ tab khác | Vẫn có thể xong thêm việc | Không cộng thêm ngày | Câu khác có thể làm tăng vòng. Cùng câu không tăng vòng lần nữa |
| Bỏ dấu đã đọc hoặc mở lại bài | Hoàn tác đúng phần tự học | Không mất ngày đã có bài nộp | Bằng chứng bài nộp giữ nguyên |

**Mặc định đề xuất** giữ cam kết “nộp 1 câu để tính ngày”. Người chỉ đọc bài vẫn nhận tiến độ học và có đường dẫn nhanh sang câu luyện phù hợp. Nếu sau này muốn ghi nhận cả ngày chỉ tự học, cần thống nhất lại định nghĩa ngày hoạt động trên onboarding, lịch, chuỗi và lịch sử trước khi thay đổi.

**Ví dụ** mục tiêu 3 ngày/tuần, học thứ Hai, thứ Ba, thứ Năm. Thứ Hai nộp cả bài đầu vào được 1/3, chuỗi 1. Thứ Ba đọc bài vẫn 1/3, nộp một câu lên 2/3, chuỗi 2. Nghỉ cả thứ Tư. Thứ Năm nộp một câu đạt 3/3, chuỗi mới 1. Nếu đó là câu đã làm trước đây thì vòng tổng số câu không tăng. Đạt mục tiêu tuần và duy trì chuỗi là hai kết quả độc lập.

- Ngày tính theo giờ Việt Nam, tuần từ thứ Hai đến Chủ nhật. Chuỗi kết thúc hôm qua còn có thể nối đến hết hôm nay. Qua thứ Hai, bộ đếm tuần bắt đầu lại, chuỗi xuyên tuần và kỷ lục vẫn còn. Ngày thứ 4 với mục tiêu 3 hiển thị “Đã đạt 3 ngày · Đã luyện 4 ngày”, thanh dừng ở 100%.
- Nếu vào cuối tuần khi số ngày còn lại không đủ, chỉ gợi ý hôm nay và tuần tới. Không yêu cầu nộp dồn để bù. Nộp ở hướng khác vẫn tính ngày luyện chung của tài khoản, chỉ tiến độ kế hoạch mới phân biệt hướng.
- Số ngày luyện giúp chia nhỏ buổi học, không xác định số giờ. Ví dụ 3 giờ/tuần chia đều cho 3 buổi là khoảng 60 phút/buổi nếu muốn học theo nhịp đó. Tính cả câu luyện trong quỹ giờ, không cộng hai lần phần đã phân bổ. Nếu chỉ có 1 giờ/tuần cho 7 ngày thì 7 câu khoảng 15 phút/câu đã vượt quỹ. Hiển thị chênh lệch và cho chỉnh, không ép chọn thứ cố định.
- Giữ phân bổ theo tuần của lộ trình và mốc bắt đầu kế hoạch. Mục tiêu tuần dùng tuần lịch. Buổi dở tiếp tục qua ngày, không làm mới toàn bộ danh sách lúc 0 giờ. Ưu tiên phần học đủ tiên quyết, không tự đưa bài đã hoãn vào lịch. Xong nhóm việc gợi ý chưa đồng nghĩa xong toàn bộ bài hoặc đạt kỹ năng.

### Khi mục tiêu và kế hoạch thay đổi

| Biến động | Cách xử lý |
| --- | --- |
| Đổi 3 thành 5 ngày giữa tuần | Hiện lịch có hiệu lực từ thứ Hai tới. Khi đến hạn, đổi nhịp gợi ý buổi học. Giữ nguyên tổng giờ, bài đã học, chuỗi. Cho phép hủy lịch chờ |
| Chuyển Python sang Java | Áp dụng hướng mới ngay. Mở kế hoạch Java đã liên kết nếu có và còn hợp lệ. Nếu chưa có, mời dùng kế hoạch Java hiện có hoặc tạo mới. Giữ kế hoạch Python để quay lại |
| Chuyển Intern sang Fresher | Áp dụng cấp độ cho phiên mới. Giữ nội dung đã học. Cho xem phần khác biệt trước khi xếp lại, không mặc định chuyển sang phạm vi nâng cao |
| Xem công nghệ khác hoặc đến từ JD | Tôn trọng lựa chọn trực tiếp. Ghi rõ đang xem hướng khác và cho quay về mục tiêu. JD và kết quả mới chỉ tạo đề xuất cập nhật |
| Đã có kế hoạch cũ cùng hướng | Hiển thị **Dùng kế hoạch này** một lần khi chưa gắn. Không ghép âm thầm nếu khác phạm vi hoặc có JD. Kế hoạch độc lập vẫn dùng được |
| Danh mục đổi phiên bản hoặc thiếu câu phù hợp | Giữ lịch sử, mời xem lại phần thay đổi. Chỉ chuyển tiến độ khi xác định được mục tương đương. Câu luyện chung vẫn tính ngày nhưng không được gắn nhầm |
| Lưu bài thành công nhưng chưa đọc được kế hoạch | Báo đã lưu bài, cho đồng bộ lại. Không yêu cầu nộp lại, không đổi trạng thái lỗi thành “chưa lập kế hoạch” |

## 3. Kế hoạch triển khai sau khi duyệt

### Các điểm cần nối trong mã hiện tại

| Điểm đã đối chiếu | Hệ quả cần xử lý |
| --- | --- |
| [Mục tiêu](../source/service/practice_goal_service.py) và [Dashboard](../source/service/dashboard_service.py) dùng tập ngày nộp thực tế. [Tiến độ tự học](../source/Model/repositories/learning_path_repository.py) lưu các mục tự đánh dấu | Không suy ra ngày luyện từ thời gian sửa kế hoạch. Tiếp tục dùng một phép tính cho tuần, chuỗi và lịch |
| [Lộ trình](../source/view/static/js/learning_path.js) chọn công nghệ theo URL, liên kết bài, trình duyệt rồi Python. Cấp độ mở phiên đang suy từ phạm vi học | Đọc mục tiêu của tài khoản trước lựa chọn cũ trong trình duyệt. Tách cấp độ ứng tuyển khỏi phạm vi nội dung |
| [Nhiệm vụ](../source/service/learning_path_service.py) có việc đọc, bài tập và câu hỏi. Trang học ghi `unit:` và `practice:`, có nhiệm vụ lại đợi `exercise:` hoặc `question:` | Cần nhận diện đúng việc đã làm. Không suy ra đã xong một bài tập từ việc tích một thực hành bất kỳ |
| [Mở câu hỏi](../source/Control/question_controller.py) từ lộ trình đang gọi đường dẫn chung, mặc định Python. [Mở từ mục tiêu](../source/view/goal_pages.py) có truyền hướng và cấp độ | Cả hai nơi phải mở cùng câu, đúng hướng, cấp độ, ngôn ngữ đề và phiên bản |
| [Tạo kế hoạch](../source/Control/learning_path_controller.py) đã ghi tiến độ và lưu bản đang dùng. Bản đang dùng được chọn theo chủ sở hữu và công nghệ | Xem trước cần tách khỏi ghi. Không lấy tùy ý bản được cập nhật gần nhất trên cả hai công nghệ |

### Các bước theo thứ tự phụ thuộc

1. **Chốt hợp đồng và dữ liệu** · Model, Service. Ghi đề xuất được duyệt vào [hợp đồng API](api_contract.md#practice-goals) và [thiết kế Hôm nay](DASHBOARD_NOTIFICATION_DESIGN.md). Ánh xạ `python_backend → python`, `java_backend → java`. Tách ba trục công nghệ, cấp độ, phạm vi học. Dùng danh tính tài khoản và chủ sở hữu đã xác thực từ cùng yêu cầu. Lưu liên kết tới kế hoạch được chọn cho từng công nghệ, kèm bối cảnh khi xác nhận. Khi thay kế hoạch cùng công nghệ phải báo rõ bản đang thay, giữ bản cũ và tiến độ tương thích. Dữ liệu cũ chưa được người học xác nhận vẫn là kế hoạch độc lập.
2. **Dùng chung bối cảnh** · Service, Controller, `source/main.py`. Tạo một dịch vụ điều phối đọc mục tiêu, nhịp tuần, kế hoạch và phiên dở. Tách phần đọc ngày nộp và phiên dở có sẵn ra dùng chung để tránh gọi vòng Dashboard ↔ Lộ trình. Lựa chọn xem trực tiếp hoặc liên kết bài được ưu tiên, sau đó đến mục tiêu, rồi lịch sử phù hợp của tài khoản, sau cùng mới dùng mặc định cũ. Thêm thông tin tóm tắt và hành động kế tiếp vào `GET /api/dashboard` và `GET /api/learning-paths/active`. Giữ trường cũ cho ứng dụng hiện hành. Trang học lấy công nghệ mặc định từ máy chủ trước khi tải danh mục.
3. **Xem trước và áp dụng** · Service, Controller, View. Tách phép tính sẵn có thành bước xem trước không ghi, dùng lại khi xác nhận qua `POST /api/learning-paths/plan`. Xác nhận lại nếu mục tiêu hoặc kế hoạch đã đổi ở tab khác. Giữ việc đánh dấu bài và lưu kế hoạch nhất quán nếu ghi lỗi. Đọc lại cấu hình đã lưu trên máy chủ khi sửa, không để biểu mẫu cũ trên trình duyệt thay thế. Hồ sơ chỉ ưu tiên điểm thiếu có căn cứ, xử lý riêng chưa có dữ liệu, chưa đủ bằng chứng và đã có điểm mạnh.
4. **Thống nhất việc kế tiếp** · Service, View. Chọn một việc chưa xong từ bài đủ điều kiện trong lịch. Tận dụng câu khớp kỹ năng của bài, ưu tiên tiêu chí có căn cứ khi phù hợp. Lọc nguồn, rubric, ngôn ngữ và khả năng sử dụng cho Java. Lưu ổn định nhiệm vụ được giao tới khi hoàn thành hoặc đổi kế hoạch. Dùng mã của đúng đơn vị đọc và đúng bài thực hành có thể mở. Với bài tập riêng, chỉ ghi nhận khi có sự kiện tương ứng. Loại bỏ việc giả khi chưa có kế hoạch và tránh gợi ý lại việc đã xong. Giữ nguyên ô gợi ý ở Hôm nay, cập nhật Lộ trình, Tổng kết và đường quay lại.
5. **Nối bài nộp với nhiệm vụ** · Model, Service, Controller. Ràng buộc nhiệm vụ với kế hoạch, mục học, danh mục, thời điểm giao và cặp mã câu hỏi – phiên bản. Khi mở từ hai màn hình, kiểm tra lại nhiệm vụ trên máy chủ rồi dùng luồng tạo phiên một câu hiện có. Đọc bài nộp đã lưu của đúng chủ sở hữu, hướng, câu và phiên bản kể từ khi giao. Một câu khớp từ kho hoặc phiên khác cũng được tính. Mỗi nhiệm vụ chỉ hoàn tất một lần, dù có chỉnh sửa hay thử lại. Không dùng ô tự đánh dấu làm bằng chứng nộp. Nếu nhiệm vụ đổi giữa phiên, giữ bài và ngày nhưng không gắn sang kế hoạch mới. Đọc lại có thể khôi phục tiến độ sau lỗi đồng bộ.
6. **Hoàn thiện phản hồi** · View. Khi lưu bài, thay đổi kế hoạch, quay lại tab hoặc sang ngày mới, đọc lại trạng thái từ máy chủ. Dùng dữ liệu tóm tắt chung cho Hôm nay, Lộ trình, Tài khoản và Tổng kết. Giữ bộ lọc lịch, vị trí đọc và lựa chọn chưa lưu. Thiết kế trạng thái đang tải, chưa có dữ liệu, lỗi, thử lại, VI/EN và màn hình hẹp.
7. **Kiểm tra trước khi phát hành** · Bổ sung tình huống bên dưới cho các kiểm tra mục tiêu, dashboard, lộ trình, phiên và giao diện. Chạy bộ kiểm tra Python và JavaScript của dự án sau khi triển khai. Kiểm tra nâng cấp dữ liệu cũ và hai tài khoản dùng chung trình duyệt.

### Tình huống nghiệm thu chính

- [ ] Tài khoản Java Fresher trên trình duyệt từng chọn Python mở đúng Java. Chuyển giao diện sang tiếng Anh vẫn giữ công nghệ, đề và tiến độ đúng phiên bản.
- [ ] Có thể bỏ qua đầu vào hoặc làm đủ 6 câu. Hủy xem trước không ghi kế hoạch hoặc dấu hoàn thành. Khi thiếu giờ, thấy cụ thể phần phải hoãn.
- [ ] Hôm nay và Lộ trình mở cùng một việc. Phiên dở được tiếp tục trước. Hoàn thành việc cuối không khiến việc đầu xuất hiện lại.
- [ ] Đọc, làm bài tập, nộp đúng câu, nộp lại và nộp câu khác trong cùng ngày cho kết quả theo bảng. Bài chờ chấm vẫn tính ngày. Không gán nhầm phiên bản hoặc công nghệ.
- [ ] Kiểm tra qua 0 giờ Việt Nam, Chủ nhật sang thứ Hai, một ngày nghỉ, đạt sớm, đổi nhịp có hẹn và hủy đổi. Lịch, mục tiêu và chuỗi khớp nhau.
- [ ] Hai tab, mất mạng sau khi lưu, đổi hướng giữa phiên, JD khác hướng, tài khoản cũ, đổi danh mục và đăng nhập tài khoản khác không làm mất hay cộng nhầm tiến độ.
- [ ] Thao tác bàn phím, điện thoại và cả hai ngôn ngữ dùng được. Không có lịch thứ hai hoặc hai nút chính mâu thuẫn.

**Phạm vi đợt đầu** gồm liên kết mục tiêu, kế hoạch, phiên và ngày luyện. Chưa bổ sung lịch cố định, nhắc giờ học, điểm thưởng hay cơ chế bảo vệ chuỗi. Xem [hợp đồng API](api_contract.md#practice-goals) để đối chiếu hành vi đã triển khai.
