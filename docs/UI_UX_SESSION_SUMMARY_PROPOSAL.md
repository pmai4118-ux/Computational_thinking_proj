# Đề xuất chỉnh UI/UX tổng kết phiên và các trang liên quan

**Ngày:** 02/12/2026 · **Trạng thái:** Kế hoạch tổng thể chờ duyệt; phần sửa highlight và khung nhận xét đã triển khai ở mục 12.

**Bổ sung sau yêu cầu sửa highlight và khung nhận xét:** Phạm vi cụ thể ở mục 12 đã được triển khai. Các hạng mục thiết kế rộng hơn ở mục 1–11 vẫn là đề xuất, chưa mặc định coi là đã duyệt hoặc đã làm.

**Yêu cầu tiếp theo nâng cấp toàn app:** Kết quả triển khai chung và phạm vi đã kiểm tra được cập nhật tại [APP_UI_UPGRADE.md](APP_UI_UPGRADE.md). Những mục đề xuất cụ thể bên dưới là bản tham chiếu, không phải checklist mọi mục đều đã thực hiện nguyên trạng.

**Hướng đề xuất:** Giữ nhận diện xanh teal hiện tại. Chuyển phần kết quả thành một báo cáo dễ đọc, giảm thẻ lồng nhau và bo góc; giúp người học biết kết quả, mở đúng căn cứ và chọn bước ôn tập tiếp theo.

## 1. Phiên bản làm căn cứ

- Repository: `Computational_thinking_proj`.
- Nhánh: `Demo-29-11-2026`, đang theo dõi `origin/Demo-29-11-2026`.
- HEAD khi rà soát: `84479f2c2e359663107f9ff13c8f8f31265bc45d` — `fix ux ui bug`, ngày 30/11/2026.
- Working tree sạch trước khi tạo tài liệu này.
- Đã đối chiếu lịch sử các commit `84479f2`, `d9a47eb` và `f4c8930`, các template, JavaScript và CSS tại HEAD.

**Giao diện hiện hành là màu xanh:** teal `#0B4E4A`, nền `#F4F6F5`, bề mặt `#FFFFFF`, chữ `#162626`, đường viền `#D6DFDD`. Nguồn chuẩn là [tokens.css](../source/view/static/css/tokens.css), [theme.css](../source/view/static/css/theme.css) và [ui_direction.md](ui_direction.md).

Commit 30/11 đã giảm độ đậm chữ, bỏ gradient trang trí, giảm bóng và làm phẳng đầu trang dùng chung. Riêng `.summary-stitch-page` cũng đã có nền trong suốt, không viền, không bo góc. Đây là nền tảng được kế thừa; không ghi các thay đổi này thành công việc mới.

**Giới hạn rà soát:** Đây là đề xuất dựa trên mã và Git hiện tại, chưa chạy kiểm tra giao diện tương tác của phiên bản này. Các ảnh tím trong `outputs/stitch-ui`, `outputs/shared-theme` và `outputs/answer-flow` chụp ngày 27/11 là ảnh cũ, không dùng làm căn cứ kết luận giao diện hiện hành. Chưa có xác nhận trực quan về kích thước hay lỗi tràn tại từng viewport.

## 2. Phạm vi trang và tương tác

| Khu vực | Route / trạng thái hiện có | Nội dung sẽ chỉnh |
| --- | --- | --- |
| Tổng kết phiên | `/sessions/{session_id}/summary` | Tổng quan, tiến độ đánh giá, kết quả từng câu, điểm cần ôn, hành động tiếp theo |
| Chi tiết câu trả lời | `/sessions/{session_id}/review?answer_id=…&revision=…` | Hai tab, điểm câu, rubric, căn cứ, bài đã nộp, sao chép và điều hướng về phiên |
| Kết quả HTML trực tiếp | `/sessions/{session_id}/answers/{answer_id}/result?revision=…` | Đồng bộ cách đọc, nhãn và trạng thái với trang review; giữ đường xem HTML trực tiếp |
| Hướng dẫn ôn tập | `/sessions/{session_id}/exercises` | Danh sách đề xuất, lọc theo kỹ năng/bài, hướng dẫn mở rộng, nguồn và trạng thái rỗng |
| Danh sách Decision Replay | `/replays` | Phân biệt bài từ phiên với kịch bản mẫu; đơn giản hóa danh sách và hành động |
| Decision Replay của một bài | `/replays/runs/{run_id}` | Đề bài, cây, chi tiết nhánh, phương án tự đề xuất, hộp thoại bài gốc và phục hồi khi lỗi |
| Hỏi đào sâu trong review | Khối `adaptive-probe-section`, chỉ khi tính năng hiện có cho phép | Cách mở, nhập, gửi, xem kết quả và báo lỗi; không thêm workflow đánh giá mới |
| Điểm ra/vào luồng | Lịch sử phiên, hồ sơ năng lực, lộ trình học | Kiểm tra nhãn và liên kết đưa về đúng ngữ cảnh; không thiết kế lại toàn bộ các module này |

Trang review có hai chế độ của **cùng một bài đã lưu và cùng revision**, không coi là hai kết quả độc lập. Chi tiết hướng dẫn bài ôn hiện mở trong danh sách, chưa phải một route trang con riêng.

Luồng chính vẫn là: mở tổng kết → chọn câu cần xem → xem tiêu chí và căn cứ → mở hướng dẫn ôn nếu có đề xuất phù hợp. Replay là nhánh tùy chọn từ câu tình huống, không chen trước việc đọc kết quả.

## 3. Những vấn đề còn thấy trong mã hiện tại

| Hiện trạng có căn cứ trong HEAD | Ảnh hưởng dự kiến | Đề xuất |
| --- | --- | --- |
| `coverage-card` chứa `coverage-stat-card`, ô icon, bốn `overview-axis-card` và `overview-strengths-box` | Nhiều khung cùng cạnh tranh, tổng quan dài trước khi đến từng câu | Một dải trạng thái; nhóm năng lực bằng hàng; điểm mạnh thành danh sách ngắn |
| `outcome-card` bo 20px, bên trong có `outcome-details`, `outcome-finding-item` và phần bài lưu | Chi tiết tiếp tục chia thành nhiều hộp nhỏ | Danh sách câu có đường phân cách; một vùng mở rộng trên mỗi hàng |
| Một câu có cả “Xem nhận xét & căn cứ” và “Xem căn cứ và tiêu chí” | Khó phân biệt xem tại chỗ với chuyển trang | “Xem tóm tắt” mở tại chỗ; “Xem chi tiết câu trả lời” mở trang review |
| `summary.js` nối toàn bộ điểm mạnh bằng dấu chấm phẩy vào một đoạn | Khó quét và có thể đẩy danh sách câu xuống rất xa | Mỗi ý một dòng; ban đầu tối đa ba ý, có nút xem đầy đủ |
| Đề bài dài dùng làm tiêu đề hàng kết quả | Người học phải đọc lại đề khi chỉ muốn tìm câu | Dòng đầu là số câu và nhóm; đề bài là phần xem trước có thể mở đầy đủ |
| Donut, phần trăm, thanh điểm và danh sách rubric cùng diễn đạt điểm câu | Lặp dữ liệu và tiêu tốn diện tích đọc | Giữ điểm dạng chữ và một danh sách tiêu chí; bỏ donut và thanh điểm lặp |
| Hai tab review có nhãn dài, pill đếm; phần căn cứ được trình bày thành nhiều panel | Hai chế độ trông như hai sản phẩm, khó giữ điểm đang đọc | Hai tab ngắn, dùng chung cách hiển thị tiêu chí và căn cứ đang chọn |
| Nút bắt đầu phiên mới có cả ở đầu và cuối tổng kết; Replay có cả banner và hành động từng câu | Nhiều lời mời rời trang trước khi đọc xong | Gom hành động cuối báo cáo; Replay đặt tại câu liên quan |
| `.review-glass-card`, `.criterion-card`, `.evidence-explanation-card`, `.detail-answer-shell` tạo nhiều lớp viền/bo | Phân cấp bằng hộp nhiều hơn bằng nội dung | Tách bằng tiêu đề, khoảng cách và đường phân cách; giảm lớp bọc |
| Ôn tập có khối lý do, chip tiên quyết, khung hướng dẫn và khối nguồn trong mỗi thẻ | Danh sách biến thành nhiều trang dài nối tiếp | Hàng tóm tắt + một vùng hướng dẫn; nguồn ở vị trí cố định, dễ mở |
| `evaluation_result.html` là một cấu trúc riêng và hiển thị metadata mô hình ngay đầu | Trải nghiệm đọc khác review; thông tin kỹ thuật lấn nội dung học | Cùng thứ tự nội dung, cùng nhãn; metadata đầy đủ trong “Thông tin đánh giá” |
| Replay có nhiều nhóm điều khiển: độ mở cây, zoom, quay nhánh, đóng, toàn cây | Cần phân biệt điều hướng cây với rời khỏi phiên | Gom toolbar theo nhiệm vụ, giữ một đường quay về tổng kết rõ ràng |

Các tác động trên là nhận định thiết kế từ cấu trúc hiện tại, chưa phải kết quả nghiên cứu người dùng hoặc lỗi thao tác đã tái hiện.

## 4. Quy tắc hình thức đề xuất

### 4.1. Màu và nhận diện

- Kế thừa logo, Google Sans, Material Symbols và token xanh hiện tại.
- Teal dành cho hành động chính, liên kết, focus và mục đang chọn.
- Trạng thái vẫn có chữ “Đạt”, “Chưa đạt”, “Chưa đủ căn cứ”, “Lỗi đánh giá”; dùng màu ngữ nghĩa hiện có làm tín hiệu bổ sung.
- Màu nhóm câu chỉ là dấu hiệu nhỏ cạnh tên nhóm. Tránh cùng lúc icon nền màu, chip màu, số điểm màu và viền màu trên một hàng.
- Dùng bề mặt đặc. Nội dung đánh giá không cần ảnh trang trí hoặc hiệu ứng nền.

### 4.2. Bo góc và đường viền

| Thành phần | Hiện trạng trong mã | Đề xuất |
| --- | --- | --- |
| Khung trang và đầu trang | Tổng kết/đầu trang chung đã phẳng; khung review còn lớp `.results-page` | Trang kết quả cùng dùng khung phẳng, không thêm một thẻ bao toàn trang |
| Khối báo cáo độc lập | Token lớn 16px; outcome và Replay callout có chỗ cố định 20px | Tối đa 8px khi thực sự cần một bề mặt riêng |
| Hàng câu, hàng tiêu chí, danh sách năng lực | Nhiều thẻ bo 12–20px | Chủ yếu 0px, ngăn bằng đường viền dưới và khoảng cách |
| Nút, input, tab có nền | Nhiều mức bo hoặc pill | 6px, dùng nhất quán trong luồng kết quả |
| Nhãn trạng thái cần nền | Có nhiều pill tròn hoàn toàn | 4px, ngắn gọn; metadata thường dùng chữ thuần |
| Đoạn trích căn cứ | Nhiều khung bo lồng nhau | Nền dịu và vạch dọc; góc 0–4px |
| Dialog bài gốc của Replay | Hộp thoại độc lập | Tối đa 12px; không thêm hộp lồng trong nội dung |

Tạo các token bán kính **giới hạn trong luồng kết quả**, không giảm `--radius-*` toàn ứng dụng. Các góc của icon tròn hoặc chấm trạng thái không tính là thẻ cần làm vuông.

Quy tắc cấu trúc: trong một nhóm nội dung, tối đa một bề mặt bao và một vùng được chọn. Không tạo chuỗi “thẻ lớn → thẻ nhỏ → hộp nhận xét → hộp trích dẫn”. Bóng chỉ dùng khi cần diễn đạt lớp nổi như dialog.

### 4.3. Chữ và khoảng cách

- Giữ Google Sans, dùng weight 400/500/600 đã được chốt tại HEAD.
- Tiêu đề trang khoảng 28–32px desktop, 24–28px mobile; tiêu đề phần 20–22px.
- Bài đã nộp, nhận xét, đề bài: 16px, line-height 1.6–1.7, chiều dài đọc khoảng 65–72ch.
- Metadata 13–14px; điểm dùng số thẳng hàng. Không thu nhỏ cả câu nhận xét để nhét vào thẻ.
- Nhịp 4/8/12/16/24/32px; khoảng cách giữa các phần lớn 24–32px, bên trong phần 12–16px.
- Animation chỉ phản hồi thao tác; không phát lại hiệu ứng cả báo cáo sau mỗi lần polling.

## 5. Thay đổi cụ thể theo từng trang

### 5.1. Tổng kết phiên

**Thứ tự đọc mới:**

1. Đầu trang: “Tổng kết phiên”, tên/ngày phiên và trạng thái ngắn.
2. Dải kết quả: số câu đã có kết quả trên số câu của phiên; thông tin đang xử lý hoặc lỗi cần phục hồi.
3. Nhận xét phiên: điểm mạnh và điểm cần ôn, mỗi bên là danh sách ngắn từ dữ liệu đã trả về.
4. Kết quả từng câu: danh sách dễ quét, mở chi tiết tại từng hàng.
5. Bước tiếp theo: hướng dẫn ôn tập, hồ sơ và bắt đầu phiên mới.

**Sẽ chỉnh:**

- Chuyển mã session ra phần “Thông tin phiên”; tên/ngày dễ đọc được ưu tiên.
- Gộp “câu chưa làm” và “câu chưa đủ căn cứ” thành thông tin trạng thái ngắn. Khi giá trị bằng 0, hiển thị dạng chữ thay cho hai khối rỗng lớn.
- Bốn trục năng lực hiển thị bằng hàng có tên và số lượng trạng thái. Cho mở “Xem độ phủ chi tiết” thay vì luôn chiếm bốn thẻ riêng.
- Mỗi câu có số thứ tự, nhóm, trạng thái, điểm khi đủ căn cứ và một liên kết chi tiết rõ nghĩa.
- Đề bài xem trước tối đa khoảng hai dòng; mở đầy đủ không mất nội dung. Điểm thiếu quan trọng không bị giấu trong phần đề rút gọn.
- Mở tại chỗ chỉ hiện tóm tắt theo tiêu chí. Toàn văn bài, trích dẫn và phân tích đầy đủ nằm ở review.
- Bỏ “Mở rộng tất cả” khỏi giao diện chính để tránh nhân độ dài báo cáo; giữ mở/đóng riêng từng câu.
- Chỉ rút gọn trình bày điểm mạnh/đề xuất; có “Xem tất cả”, không bỏ các mục khỏi dữ liệu.
- Đưa Replay khỏi banner lớn phía trên danh sách; đặt một liên kết “Khám phá tình huống” ở câu đủ điều kiện.
- Dùng một cụm hành động cuối trang. Nếu có đề xuất hợp lệ, hành động nổi bật là “Xem hướng dẫn ôn tập”; nếu không, “Bắt đầu phiên mới”. Hồ sơ năng lực là liên kết phụ.
- Không tự tạo điểm trung bình hoặc điểm tổng phiên khi hợp đồng API chưa cung cấp.

### 5.2. Chi tiết câu trả lời — chế độ “Tiêu chí”

- Đầu trang có đường về đúng phiên, tên câu, nhóm, trạng thái và điểm dạng chữ.
- Đề bài hiện phần mở đầu; “Đọc đầy đủ đề bài” mở inline để không chiếm toàn bộ phần đầu.
- Đổi tên hai tab thành **“Tiêu chí”** và **“Bài đã nộp”**; tab đang chọn dùng gạch chân teal, không cần một nút màu lớn kèm pill bên trong.
- Bỏ donut, phần trăm và các thanh điểm lặp. Danh sách tiêu chí chứa tên, điểm thật và trạng thái.
- Desktop: danh sách tiêu chí ở trái khoảng 35%, căn cứ ở phải khoảng 65%, điều chỉnh theo chiều rộng khả dụng.
- Căn cứ theo thứ tự: tên tiêu chí → kết quả/điểm → lý do → đoạn trích gốc hoặc quan sát hợp lệ → gợi ý cải thiện nếu có.
- Tiêu chí được chọn dùng nền nhạt và dấu hiệu văn bản/focus; không bọc thêm nhiều viền.
- Tiêu chí thiếu căn cứ có lý do rõ ràng. Không dựng một đoạn trích để lấp chỗ trống.
- Mặc định chọn tiêu chí đầu tiên theo thứ tự rubric; “Đến tiêu chí cần ôn” là thao tác riêng khi có tiêu chí chưa đạt, không tự đổi thứ tự chấm.

### 5.3. Chi tiết câu trả lời — chế độ “Bài đã nộp”

- Dùng một vùng đọc toàn văn. Giữ nguyên văn bản, xuống dòng và tham chiếu revision.
- Căn cứ đang chọn dùng cùng cách trình bày với chế độ “Tiêu chí”, cùng một lựa chọn hiện hành.
- Desktop: bài đã nộp bên trái, nhận xét đoạn/tiêu chí đang chọn bên phải. Mobile: nhận xét theo sau vùng đọc và có liên kết nhảy đến/đi về đoạn đang chọn.
- Highlight nền nhẹ; đoạn được chọn có dấu hiệu riêng. Trường hợp một đoạn thuộc nhiều tiêu chí phải cho chọn đúng tiêu chí, không gộp thành một kết luận sai.
- Gộp hướng dẫn tương tác thành một câu. Chú giải trạng thái hiển thị một lần.
- “Sao chép bài làm” là nút phụ, báo thành công hoặc lỗi ngay cạnh nút.
- Chuyển tab giữ nguyên câu, revision và tiêu chí đang chọn. Mở link trực tiếp/Back/refresh phải khôi phục ngữ cảnh có thể biểu diễn bằng URL hoặc state phù hợp.

### 5.4. Các thao tác phụ trong review

- Hỏi đào sâu: khi API và chính sách hiện có cho phép, đặt trong mục “Làm rõ thêm” bên dưới kết quả. Chỉ mở form khi người học chủ động chọn.
- Giữ nguyên bài gốc, giới hạn nhập, lượt gửi, kết quả đã có và phục hồi khi lỗi. Không diễn giải câu trả lời bổ sung thành việc sửa bài đã nộp.
- Nếu luồng hiện tại không cho hỏi đào sâu, mục này không xuất hiện; đề xuất không mở rộng phạm vi tính năng.
- Replay: một mục “Khám phá tình huống” riêng; giải thích ngắn rằng đây là mô phỏng, không thay điểm câu.
- Cuối trang: một đường “Về tổng kết phiên” và liên kết ôn tập phù hợp; tránh nhắc lại nhiều cụm CTA.

### 5.5. Kết quả HTML trực tiếp

- Giữ route `/answers/{answer_id}/result` để không làm gãy liên kết, form thử lại và khả năng đọc HTML.
- Đồng bộ tên trạng thái, thứ tự điểm → bài gốc → tiêu chí/căn cứ → bước tiếp theo với review.
- Câu trả lời tự luận dùng vùng đọc văn bản có wrap, không mang hình thức cửa sổ code.
- Mô hình, prompt version, rubric version và mã lỗi kỹ thuật ở “Thông tin đánh giá”; lý do thất bại có thể hiểu và cách phục hồi vẫn phải thấy ngay.
- Có liên kết về tổng kết và mở chế độ đối chiếu tương tác đúng `answer_id`/`revision`.
- Rà lại lời nhắc “quay lại chỉnh sửa/gửi mới”: chỉ hiển thị cách phục hồi được trạng thái hiện tại hỗ trợ, không đưa người học vào route lại chuyển hướng về phiên đã kết thúc.

### 5.6. Hướng dẫn ôn tập và phần hướng dẫn mở rộng

- Danh sách một cột, mỗi bài là một hàng/khối độc lập thay cho nhiều hộp con.
- Phần xem trước: tên bài, kỹ năng liên quan, lý do gắn với điểm thiếu và thời lượng ước tính.
- Giữ việc gộp cùng `exercise_id@version` hiện có. Một bài gắn nhiều điểm thiếu chỉ xuất hiện một lần, lý do được liệt kê rõ.
- Nút “Xem hướng dẫn” mở một vùng inline gồm hướng dẫn, kết quả cần đạt và bài tiên quyết. Có thể thu lại; không để nút biến mất mà không có cách đóng.
- Nguồn có tên và liên kết rõ ràng; metadata dài có thể mở thêm, nhưng thông báo bản quyền bắt buộc vẫn được giữ đúng yêu cầu nguồn.
- Bộ lọc kỹ năng/bài hiện hành có nhãn dễ hiểu và “Xóa bộ lọc”; không chỉ thể hiện qua URL.
- Phân biệt: không có điểm thiếu đã xác nhận; có điểm thiếu nhưng chưa có học liệu phù hợp; bộ lọc không có kết quả; tải dữ liệu thất bại.
- Đường về review/tổng kết giữ đúng phiên và bộ lọc khi phù hợp.
- Kiểm tra các nhãn cũ như “lộ trình Java” theo cấu hình lộ trình hiện tại ở nhánh này; không tự suy ra rằng mọi điểm thiếu đều được ánh xạ sang Java hoặc Python.
- Không thêm nộp/chạy/chấm code hay khôi phục chức năng tạo lượt luyện bằng câu khác đã được gỡ.

### 5.7. Decision Replay — danh sách và chi tiết

**Danh sách:**

- Đổi tiêu đề dài thành “Mô phỏng tình huống”; giữ tên Decision Replay trong mô tả ngắn nếu cần.
- Hai phần rõ: “Từ bài đã nộp” và “Kịch bản mẫu”. Bài từ phiên được ưu tiên; kịch bản mẫu không mang cảm giác là kết quả cá nhân.
- Mỗi hàng có tên tình huống, phiên liên quan, tình trạng có thể mở và một nút “Mở mô phỏng” hoặc “Tiếp tục mô phỏng”.
- Số bước đã khám phá và điểm gốc là metadata, không cần mỗi thông tin một pill.
- Giữ điều kiện đủ câu/quyền truy cập từ server, hiển thị lý do khóa đúng dữ liệu thực.

**Chi tiết một mô phỏng:**

- Đầu trang gọn: tên tình huống, liên kết về tổng kết của phiên gốc, “Đề bài” và “Bài đã nộp”.
- Toolbar cây gom mức mở nhánh và zoom theo hai nhóm rõ ràng; “Vừa khung” ở cùng nhóm zoom. “Về nhánh trước” không trộn với nút rời trang.
- Giữ cây hiện có và cơ chế mở chi tiết; thống nhất node/panel góc nhỏ. Không thay thuật toán tạo cây hoặc kết quả mô phỏng.
- Chi tiết nhánh đọc theo thứ tự: lựa chọn → hệ quả → đánh giá dữ liệu/vận hành → bước tiếp theo. Phần mô phỏng dài mở thêm tại chỗ.
- Form phương án tự đề xuất chỉ mở khi chọn; giới hạn, quota, nháp và lỗi vẫn nằm cùng vùng form.
- Hộp thoại bài gốc dùng một bề mặt đọc, có nút đóng rõ ràng, giữ focus và trả focus khi đóng; link căn cứ đi đúng bài/revision.
- Mobile ưu tiên nội dung nhánh đang đọc và danh sách bước tiếp theo. Cây vẫn truy cập được; không bắt thao tác kéo/zoom mới hoàn tất nhiệm vụ.
- Giữ nhãn “Mô phỏng AI”, phân biệt kết quả mô phỏng với điểm rubric đã công bố. Lỗi tạo/mở nhánh giữ dữ liệu nhập và đường thử lại.

## 6. Trạng thái phải thiết kế cùng giao diện

| Trạng thái | Cách trình bày đề xuất | Hành động |
| --- | --- | --- |
| Tải lần đầu | Một vùng chờ gọn, khung bố cục ổn định | Chờ hoặc tải lại nếu thất bại |
| Đánh giá đang chạy | Số câu đã có kết quả thực; báo bài đã lưu | Cho đọc phần đã xong, rời và quay lại |
| Thành công một phần | Giữ các câu hoàn tất; đánh dấu câu còn lỗi | Thử lại đúng bài khi server cho phép |
| Chưa đủ căn cứ | Nêu tiêu chí và lý do; tổng điểm có thể chưa tính được | Mở bài gốc/căn cứ; không gán điểm 0 |
| Lỗi hệ thống | Nói rõ đánh giá chưa hoàn tất, bài gốc còn lưu | Phân biệt “Tải lại kết quả” với “Thử đánh giá lại” |
| Không có điểm thiếu xác nhận | Thông báo trung tính | Đọc kết quả hoặc bắt đầu phiên mới; không khẳng định đã thành thạo |
| Chưa có học liệu phù hợp | Giải thích không có đề xuất đã duyệt | Bỏ bộ lọc hoặc mở lộ trình phù hợp nếu có |
| Sai link/bài không tồn tại | Thông báo gọn, không lộ bài của tài khoản khác | Về lịch sử hoặc tổng kết hợp lệ |
| Mất mạng khi tương tác | Giữ phần đang đọc và dữ liệu nhập | Thử lại khi kết nối phục hồi |

Loading không dùng phần trăm, bước AI hay thời gian chờ tự bịa. Polling không reset tab, vùng mở rộng, focus hoặc vị trí cuộn. Những giới hạn retry và điều kiện kết thúc phiên vẫn do Service/Controller quyết định.

## 7. Mobile, bàn phím và cách đọc

- Kiểm tra ở 320, 390, 768, 1024 và 1440px; thêm zoom 200%.
- Chuyển một cột khi hai cột không đủ không gian đọc, không chỉ theo tên thiết bị.
- Không cuộn ngang toàn trang. Riêng canvas cây có vùng điều khiển riêng và cách đọc nhánh bằng bàn phím.
- Nút và mục chọn có vùng bấm mục tiêu 44px; tên dài xuống dòng tự nhiên, không đẩy điểm/trạng thái ra ngoài.
- Tab dùng phím mũi tên, Home/End phù hợp; đóng/mở nội dung cập nhật trạng thái truy cập. Enter/Space thao tác được trên các lựa chọn.
- Focus luôn thấy, không bị thanh cố định che. Không tự chuyển focus mỗi lần có kết quả nền.
- Đoạn trích có lựa chọn bằng bàn phím hoặc liên kết tương đương từ danh sách tiêu chí; không phụ thuộc hover/màu.
- Kiểm tra tương phản trên nền sáng/tối thực tế và chế độ giảm chuyển động. Đây là mục tiêu kiểm tra, chưa phải tuyên bố đạt chuẩn accessibility.

## 8. Phân đợt triển khai và file dự kiến

| Đợt | Công việc | File chính dự kiến |
| --- | --- | --- |
| 1 | Chỉnh khung kết quả, quy tắc góc/viền; tổng kết và trạng thái từng câu | `templates/summary.html`, `static/js/summary.js`, `static/css/summary.css`, `static/css/results.css` |
| 2 | Đơn giản hóa hai chế độ review, điểm, căn cứ, bài gốc và phục hồi | `templates/answer_review.html`, `templates/evaluation_result.html`, `static/js/evidence.js`, `static/css/results.css` |
| 3 | Chỉnh danh sách và chi tiết hướng dẫn ôn | `templates/exercise.html`, `static/js/exercise.js`, `static/css/exercise.css` |
| 4 | Đồng bộ Replay, dialog, form và điều hướng; kiểm tra toàn luồng | `templates/decision_replay.html`, `static/js/replay.js`, `static/css/features.css` |

Các đường dẫn trên thuộc `source/view/`. Ưu tiên sửa stylesheet đang sở hữu thành phần, dọn lớp bọc và selector cũ trong cùng phạm vi. `features.css` dùng chung nhiều module nên mọi thay đổi cần selector giới hạn cho summary/review/replay; không đổi toàn bộ `.btn`, `.card` hoặc token màu toàn cục.

Đây là công việc lớp **View**: HTML/Jinja, CSS, JavaScript trình bày và trạng thái điều hướng. Tái sử dụng payload, nguồn, rubric, quyền truy cập và revision hiện có. Nếu khi triển khai phát hiện thiếu dữ liệu cho một chi tiết, ghi lại giới hạn trước; không tính điểm, xếp hạng năng lực hoặc tạo đề xuất mới trong JavaScript.

Tư duy tính toán áp dụng: **Phân rã** theo tổng kết/câu trả lời/ôn tập/mô phỏng; **nhận diện mẫu** ở trạng thái và căn cứ; **trừu tượng hóa** thành hàng kết quả, vùng đọc và token chung; **thiết kế thuật toán** cho chuyển tab, lưu lựa chọn và polling ổn định, tách khỏi thuật toán chấm điểm.

## 9. Tiêu chí kiểm tra sau khi triển khai

- [ ] Nhận diện teal, logo, font và chế độ sáng/tối theo HEAD được giữ đồng bộ.
- [ ] Đầu tổng kết cho thấy tiến độ/kết quả cần biết mà không phải đi qua nhiều thẻ rỗng.
- [ ] Danh sách câu có thứ bậc rõ; đề bài dài không lấn át trạng thái và liên kết chi tiết.
- [ ] Chỉ còn một cách mở tóm tắt và một cách mở chi tiết, tên hành động phân biệt được.
- [ ] Điểm mỗi câu xuất hiện một lần ở mức tổng quan; không còn donut và thanh điểm trùng rubric.
- [ ] Mỗi chế độ review giữ đúng câu, revision và tiêu chí; đoạn trích vẫn khớp bài gốc.
- [ ] “Chưa đủ căn cứ”, điểm 0 và lỗi hệ thống hiển thị khác nhau; không sinh điểm tổng phiên.
- [ ] Một câu lỗi không làm biến mất các kết quả đã xong, không làm mất bài/nháp.
- [ ] Ôn tập giữ nguồn, version, lý do đề xuất và thông báo bản quyền; lọc và mở hướng dẫn hoạt động.
- [ ] Replay về được phiên gốc; phân biệt kịch bản mẫu, mô phỏng và kết quả chấm thật.
- [ ] Không có quá hai lớp bề mặt trong một nhóm nội dung; đa số hàng và tiêu chí dùng đường phân cách.
- [ ] Back/refresh/link trực tiếp, bàn phím, mobile và zoom hoạt động theo ngữ cảnh đã mô tả.
- [ ] Có ảnh mới chụp đúng bản triển khai được duyệt; ghi commit, kích thước và trạng thái dữ liệu.

Chạy các kiểm tra hiện có liên quan summary, review/evidence, exercise, replay và hồi phục khi sửa phần tương ứng; bổ sung kiểm tra chỉ cho hành vi mới cần bảo vệ. Không gọi provider thật chỉ để kiểm tra bố cục. Tài liệu này chưa triển khai nên chưa báo các tiêu chí trên đã đạt.

## 10. Các lựa chọn để bạn duyệt

- [ ] Duyệt hướng báo cáo phẳng, góc nhỏ; giữ teal và bộ nhận diện hiện tại.
- [ ] Duyệt danh sách từng câu thay cho nhiều thẻ lồng; tóm tắt tại chỗ và chi tiết ở review.
- [ ] Duyệt bỏ donut/thanh điểm lặp; giữ điểm chữ và danh sách rubric.
- [ ] Duyệt hai chế độ “Tiêu chí” / “Bài đã nộp”, cùng lựa chọn căn cứ.
- [ ] Duyệt đưa hành động ôn tập xuống sau kết quả, Replay nằm ở câu liên quan.
- [ ] Duyệt phạm vi cả ôn tập, kết quả HTML trực tiếp và các trạng thái/dialog của Replay.
- [ ] Ghi chú điều muốn giữ hoặc đổi: …

## 11. Nguồn và cách áp dụng hai skill

- **Taste — `design-taste-frontend`:** áp dụng quy tắc một hệ hình thức, ít lớp hộp, canh lề nhất quán, nhãn hành động rõ và mỗi dữ kiện có một vị trí chính. Tham chiếu `SKILL.md` và `references/system.md` trong bản đã cài. Các mẫu website quảng bá như hero toàn màn hình, ảnh lớn, shader và chuyển động trình diễn không phù hợp nhiệm vụ đọc kết quả này.
- **UI UX Pro Max:** truy vấn style trả đúng `minimalism-and-swiss-style`, phù hợp giao diện đọc dữ liệu; dùng làm tham chiếu cho phân cấp chữ, lưới và giảm trang trí. Truy vấn `back navigation` trả hướng dẫn Back Button, dùng để kiểm tra đường quay lại. Gợi ý tự động về landing-page, palette vàng/đen và font Fira không phù hợp nhận diện hiện tại nên không đưa vào phương án. Truy vấn progressive disclosure không trả hướng dẫn khớp; cách mở chi tiết trong tài liệu là đề xuất dựa trên nhiệm vụ và cấu trúc code, không gán thành kết quả tra cứu đã xác minh.
- **Đặc tả:** [PROJECT_SPEC.md](../../PROJECT_SPEC.md), ưu tiên các điều chỉnh hiện hành về tự luận, bằng chứng, lưu bài, retry và việc gỡ tạo lượt luyện bằng câu khác.
- **Hướng dẫn dự án:** [AGENTS.md](../AGENTS.md), [ui_direction.md](ui_direction.md), [UNSLOP_UX.md](UNSLOP_UX.md), [UI_UX_UNIFICATION.md](UI_UX_UNIFICATION.md).
- **Nguồn mã chính:** [summary.html](../source/view/templates/summary.html), [summary.js](../source/view/static/js/summary.js), [answer_review.html](../source/view/templates/answer_review.html), [evidence.js](../source/view/static/js/evidence.js), [evaluation_result.html](../source/view/templates/evaluation_result.html), [exercise.js](../source/view/static/js/exercise.js), [decision_replay.html](../source/view/templates/decision_replay.html), [pages.py](../source/view/pages.py).

## 12. Đã sửa theo yêu cầu bổ sung: highlight và khung nhận xét

### Highlight bài đã nộp

- Giữ các node văn bản khi chuyển lựa chọn, tránh mất focus bàn phím và vùng đang đọc.
- Một vùng trích dẫn chồng lấn chỉ có một lựa chọn cho mỗi tiêu chí; chọn tiêu chí khác rồi kích hoạt lại không nhảy về lựa chọn cũ.
- Giữ nguyên Unicode, emoji, xuống dòng và nội dung gốc; văn bản có ký tự HTML được hiển thị như văn bản.
- Đoạn trích sai offset có nhãn cảnh báo ngay trong phần căn cứ; không hiển thị như một trích dẫn đã xác minh hoặc tự tô vị trí gần giống.
- Có nút đi từ trích dẫn đến đúng đoạn trong tab “Bài đã nộp”; không cuộn tới bài đang nằm trong tab ẩn.
- Bỏ padding ngang và đổi độ đậm trên highlight để không đẩy chữ/xáo trộn dòng; focus bàn phím và vùng đang chọn có dấu hiệu riêng.
- Nhãn giải thích rõ: màu là trạng thái của tiêu chí liên quan, phần không tô màu không tự mang nghĩa sai.

### Điểm mạnh và điểm cần cải thiện

- Tổng kết tách ba nhóm: điểm mạnh có căn cứ, điểm cần cải thiện, chưa đủ căn cứ để kết luận.
- Mỗi nhận xét là một mục riêng, có đường về đúng answer ID, revision và criterion; không còn nối tất cả điểm mạnh thành một đoạn dài.
- Tổng kết ban đầu hiện tối đa ba mục mỗi nhóm, có “Xem thêm”; không bỏ dữ liệu phía sau.
- Trang review cũng có ba nhóm tương ứng, lấy trạng thái rubric đã lưu; chưa đủ căn cứ không bị đưa vào nhóm điểm yếu.
- Khung đọc bài và nhận xét đặt cạnh nhau khi đủ chỗ, xếp một cột trên màn hình hẹp. Khung nhận xét góc nhỏ và ít lớp bọc hơn.
- Theo ảnh người dùng gửi, tăng chữ bài và nhận xét lên 20px trên màn hình rộng, 18px trên màn hình hẹp; tiêu đề khu vực 22px, nhãn phụ 16px. Giãn dòng 1.7–1.75 và giới hạn chiều dài dòng đọc. “Nhận xét chi tiết”, “Gợi ý cải thiện” và “Quan sát trên toàn bài trả lời” là các phần có tiêu đề/đường phân cách rõ; gợi ý không còn dùng chữ chú thích nhỏ.
- Sửa lỗi đề xuất ôn tập rỗng làm ẩn các điểm thiếu đã xác nhận. Phần hành động đổi thành “Ôn tập tiếp theo” để phân biệt với nhận xét.

### Bằng chứng kiểm tra

- 14/14 kiểm tra JavaScript liên quan review, Unicode, chồng lấn, phục hồi và summary polling qua.
- 8/8 kiểm tra Python về báo cáo Service và các ràng buộc hiển thị điểm/offset qua.
- Script mới [check_evidence_findings.cjs](../scripts/check_evidence_findings.cjs) tạo tài khoản và phiên thử nghiệm trên server fixture riêng; mô phỏng response để bao phủ đủ trạng thái UI. Không gọi provider AI thật, không sửa dữ liệu tài khoản đang dùng.
- Browser kiểm tra focus thực, nguyên văn bài, trích dẫn sai, nhóm nhận xét, deep link và tám tổ hợp trang/viewport: summary + review ở 320/390/768/1440px; không tràn ngang, không lỗi JavaScript.
- Ảnh mới nằm trong [outputs/evidence-findings](../../outputs/evidence-findings), gồm [khung highlight](../../outputs/evidence-findings/highlight-panel.png), [khung nhận xét](../../outputs/evidence-findings/review-findings.png) và [kết quả kiểm tra](../../outputs/evidence-findings/checks.json). Đây là dữ liệu fixture minh họa cho kiểm tra UI, không phải đánh giá một người học thật.
- **Giới hạn:** Các kiểm tra Python cũ dùng fixture chưa đăng nhập vẫn nhận 401: hai bài kiểm tra trang U04/U05 lỗi ở bước tạo session, bốn kiểm tra Controller summary lỗi khi đọc session ID. Chưa sửa fixture xác thực trong phạm vi này; không tuyên bố toàn bộ test suite đã qua. Server riêng với tài khoản thử nghiệm đã chạy được luồng lưu đủ bốn câu và mở kết quả.

Phần triển khai nằm ở View và kiểm tra liên quan. Controller, Service, Model, công thức điểm, quyền truy cập và payload API không thay đổi.

## P0.2 · Tổng kết và ôn nhanh

Phần [3.1 và 3.2](INTERVIEW_PRACTICE_REDESIGN_SPEC.md#states) thay thế thứ tự hành động trước đây. Ưu tiên đầu luôn giữ đúng tiêu chí dù không có học liệu. Ôn nhanh dẫn đến lượt mới có nguồn. Không mở lại API luyện câu thay thế.
