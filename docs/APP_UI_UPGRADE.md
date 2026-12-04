# Nâng cấp UI toàn ứng dụng — 02/12/2026

## Định hướng

Áp dụng Taste (`design-taste-frontend`) và UI UX Pro Max trên nhánh `Demo-29-11-2026`, nền commit `84479f2`, kế thừa các sửa highlight/nhận xét đang có. Phạm vi là View và kiểm tra giao diện; tái sử dụng API, dữ liệu và nghiệp vụ hiện hành.

Đây là không gian học kỹ thuật: nội dung chính là đề bài, bài trả lời, căn cứ và học liệu. Giữ teal `#0B4E4A`, nền `#F4F6F5`, bề mặt `#FFFFFF`, chữ `#162626`, viền `#D6DFDD`, Google Sans và bộ icon hiện có. Dùng token dark mode tương ứng. Thay đổi có chủ đích là **nội dung lớn và ít lớp khung**, với điều hướng bên trái làm trục cho các trang đã đăng nhập.

- Chữ nội dung chung 18px; vùng đọc dài 18–20px, giãn dòng 1.65–1.75; metadata 14–16px. Tiêu đề trang 28–36px, tiêu đề phần 22–24px.
- Nút/input 48px, góc 6px; thẻ độc lập 8px, dialog 12px. Danh sách, hàng dữ liệu và nội dung lồng nhau ưu tiên đường phân cách.
- Đầu trang phẳng, ít nhãn lặp. Giữ một cụm hành động chính theo nhiệm vụ. Không thêm hero, shader, ảnh trang trí hoặc số liệu giả vào màn hình công cụ.
- Thanh bên là điều hướng chính sau đăng nhập; thanh trên giữ nhận diện, tên khu vực và thao tác tài khoản. Giữ đầy đủ đường đi trên mobile, chế độ thu gọn và bàn phím.

## Phân rã theo nhóm màn hình

| Nhóm | Trang / trạng thái cần rà soát | Hướng chỉnh |
| --- | --- | --- |
| Công khai | Trang chủ, kho câu hỏi, đăng nhập, đăng ký | CTA rõ, chữ dễ đọc, form có nhãn, giảm pill và bọc thẻ |
| Luyện tập | Giới thiệu, thiết lập, phòng phỏng vấn, dialog xác nhận/rời trang | Thứ tự nhiệm vụ rõ; đề bài và vùng trả lời lớn; không mất nháp |
| Kết quả | Tổng kết, hai chế độ review, kết quả HTML, hướng dẫn ôn | Báo cáo dễ quét, điểm dạng chữ, căn cứ chính xác, ít lớp hộp |
| Theo dõi | Tổng quan, lịch sử, hồ sơ năng lực, thông báo | Danh sách dễ đọc, trạng thái có chữ, dữ liệu thiếu được giải thích |
| Học tập | Lộ trình, tìm kiếm/chặng học, reader bài học, cấu hình và kế hoạch | Hàng bài học rõ, reader ưu tiên nội dung, form không chật |
| Tình huống | Danh sách Replay, cây và chi tiết nhánh, dialog bài gốc, form phương án | Cây và phần đọc có nhiệm vụ riêng, điều khiển rõ, không trộn với điểm thật |
| Tuyển dụng/tài khoản | Nhập JD, kết quả phân tích, hồ sơ cá nhân, cài đặt hiển thị | Form 1–2 cột tùy chiều rộng, nhãn rõ, bảng/đối chiếu dễ quét |

## Ràng buộc và kiểm tra

Theo `PROJECT_SPEC.md`, giữ điểm null khác 0, thiếu căn cứ khác lỗi provider, provenance, quyền truy cập, bài gốc/revision, bước làm rõ trước phiên và các cơ chế retry hiện có. Không chuyển nghiệp vụ xuống UI. Không khôi phục chức năng luyện câu khác đã gỡ.

Tư duy tính toán: **phân rã** theo nhóm màn hình; **nhận diện mẫu** ở form, trạng thái và khung đọc; **trừu tượng hóa** thành token và thành phần chung; **thiết kế thuật toán** cho điều hướng/tương tác ổn định, không thay quy tắc chấm.

Kiểm tra bằng server fixture riêng, tài khoản và dữ liệu tổng hợp. Ghi rõ trang đã mở, trạng thái dữ liệu, các kích thước, dialog và tương tác thực sự đã thử; chụp ảnh từ mã hiện tại. Không dùng ảnh tím cũ làm căn cứ và không gọi provider thật để kiểm tra bố cục.

## Kết quả triển khai

Đã áp dụng giao diện chung trên các trang trong bảng phạm vi, kế thừa các sửa highlight trước đó.

### Những thay đổi chính

| Phần | Kết quả |
| --- | --- |
| Chữ | Token chung từ mức nội dung 15px lên 18px; vùng đọc bài/nhận xét vẫn 18–20px. Nhãn phụ 14–16px, tiêu đề phần 22–24px. Các stylesheet sở hữu trang dùng chung token thay cho nhiều giá trị nhỏ rải rác. |
| Bố cục | Giới hạn bề rộng toàn shell 1600px; đầu trang phẳng, khoảng cách và thứ bậc rõ. Giữ lưới riêng cho dashboard, kho câu hỏi, form và các vùng đọc. |
| Điều hướng | Sau đăng nhập, thanh bên giữ các chức năng; thanh trên hiển thị tên khu vực và thao tác tài khoản, bỏ menu chức năng lặp. Sidebar và footer bỏ khung nổi bo lớn. Mobile vẫn có drawer và đóng bằng Escape. |
| Form/nút | Chiều cao điều khiển chung 48px; chữ nhập liệu lớn và font kế thừa nhất quán. Nút hành động, tab chế độ và nhãn rõ hơn. |
| Bề mặt | Hệ góc 6/8/12px; giảm bóng, khung lồng trong rubric, danh sách câu và căn cứ. Giữ màu trạng thái cùng nhãn chữ. |
| Tổng kết/review | Bỏ donut/thanh điểm lặp ở trang review. Tổng kết có tiêu đề câu ngắn, mở đầy đủ đề/nội dung tham chiếu khi cần; trạng thái mở được giữ khi cập nhật nền. Hành động “Xem tóm tắt tiêu chí” phân biệt với “Xem chi tiết câu trả lời”. |
| Kết quả HTML | Đồng bộ vùng đọc bài gốc, nhóm thông tin đánh giá và đường về tổng kết/đối chiếu; không thay route và cách thử lại. |
| Dashboard/hồ sơ | Nhãn “Điểm rubric trung bình” và “Nhịp luyện tập tuần này” rõ nghĩa; thông tin câu đã trả lời dùng số có sẵn. Lịch sử/hồ sơ mô tả dữ liệu trong tài khoản. |
| Học tập | Sửa nhãn trạng thái gây tràn ngang ở 320px, chia lại phần lịch hôm nay, tăng chữ trong reader/cấu hình. Dialog dùng bề mặt đặc; chế độ giảm chuyển động không còn xuất hiện khung đọc mờ khi mở. |
| Icon | Giữ bộ icon hiện có; dành sẵn kích thước glyph để chữ tên icon lúc font chưa tải không đẩy bố cục. |
| Cache | Đổi version stylesheet/template liên quan để trình duyệt nhận bản mới. |

### Đã kiểm tra

- Script [check_app_ui.cjs](../scripts/check_app_ui.cjs) chạy trên **server fixture riêng cổng 8025**, xác nhận provider trước khi tạo dữ liệu. Dùng tài khoản tổng hợp, hai phiên (một phiên còn nháp và một phiên hoàn tất), phân tích JD và Replay gắn bài làm. Không dùng tài khoản riêng hoặc provider thật.
- **23 trang/trạng thái trang, 100 lượt kiểm tra bố cục**: trang công khai ở 320/390/1440px; 19 trang sau đăng nhập ở 320/390/768/1440px, thêm trạng thái chưa có dữ liệu và bảy trang ở dark mode.
- **Không tràn ngang toàn trang, không lỗi JavaScript** trong các lượt kiểm tra này. Canvas cây và danh sách chặng có vùng cuộn riêng có chủ đích.
- Mở/đóng reader câu hỏi, reader bài học và cấu hình lộ trình; kiểm tra dialog nằm trong viewport, hiển thị rõ ở chế độ giảm chuyển động và đóng bằng Escape.
- Gõ nháp rồi reload phòng phỏng vấn: nội dung được khôi phục. Mở/đóng thanh điều hướng mobile bằng nút và Escape.
- **42/42 kiểm tra JavaScript của `test/view/*.test.cjs` qua**, bao gồm lưu nháp, nộp bài, lỗi/retry, loading, Unicode, highlight, summary polling và các tương tác Replay.
- `git diff --check` qua. Controller, Model, Service và hợp đồng API không đổi.

Đây là kiểm tra UI trên dữ liệu minh họa, không phải đánh giá chất lượng provider hay tuyên bố đã audit toàn bộ accessibility. Không chạy lại toàn bộ Python suite trong vòng sửa CSS này; các fixture Python cũ thiếu đăng nhập được ghi riêng ở tài liệu sửa tổng kết.

### Ảnh và kết quả để xem lại

- [Tổng quan desktop](../../outputs/app-ui/after/dashboard-1440-light.png)
- [Kho câu hỏi desktop](../../outputs/app-ui/after/question-bank-1440-light.png)
- [Thiết lập phiên mobile](../../outputs/app-ui/after/setup-390-light.png)
- [Reader bài học mobile](../../outputs/app-ui/after/lesson-reader-mobile.png)
- [Cấu hình lộ trình mobile](../../outputs/app-ui/after/learning-settings-mobile.png)
- [Phân tích JD](../../outputs/app-ui/after/jd-result-1440-light.png)
- [Replay dark mode](../../outputs/app-ui/after/replay-run-1440-dark.png)
- [Toàn bộ chỉ số từng trang/viewport](../../outputs/app-ui/after/checks.json)

Các ảnh trong `outputs/app-ui/after` được chụp từ working tree của lần sửa này trên nền commit `84479f2`. Ảnh cũ ngày 27/11 không được dùng để xác minh giao diện hiện hành.

### Bổ sung: cỡ chữ ở khối nhận định theo tiêu chí

Khối tổng quan còn dùng nhãn nhỏ và hiển thị gợi ý như chú thích, chưa đồng bộ với tab bài đã nộp. Đã dùng chung cỡ đọc **20px trên desktop, 18px ở màn hình từ 1024px trở xuống**, giãn dòng 1.7 cho nhận định, nhận xét, gợi ý và trích dẫn. Tiêu đề mục dùng cùng cỡ, đậm hơn; metadata giữ cỡ riêng. Nội dung dài giới hạn 68ch. Khối nhận định bỏ nền xanh và khung lồng, các mục nhận xét/gợi ý tách bằng đường kẻ. Giữ màu xanh chủ đạo và nguyên văn bài làm.

Kiểm tra bổ sung bằng `check_evidence_findings.cjs`: đo computed styles của cả tổng quan và bài đã nộp ở 320/390/768/1440px; **12 lượt bố cục qua, không tràn ngang, không lỗi JavaScript**. Kiểm tra highlight Unicode, chọn tiêu chí giao nhau, vị trí trích dẫn sai, giữ focus và liên kết nguồn vẫn qua. Bộ JavaScript View **42/42 qua**.

- [Khối nhận xét desktop sau sửa](../../outputs/evidence-findings/criterion-reading-1440.png)
- [Khối nhận xét mobile sau sửa](../../outputs/evidence-findings/criterion-reading-390.png)
- [Cỡ chữ đo trên trình duyệt](../../outputs/evidence-findings/checks.json)

### Bổ sung: bố cục đối chiếu tối giản và chữ lớn toàn app

- Điểm mạnh là một phần riêng, không chia đôi chiều ngang với điểm cần khắc phục. Trạng thái chưa có điểm mạnh chỉ chiếm chiều cao cần thiết.
- Desktop trên 1024px: danh sách điểm cần khắc phục ở trái, căn cứ của tiêu chí đang chọn ở phải. Danh sách chỉ giữ tên tiêu chí, bỏ đoạn nhận xét lặp; nhận định, nhận xét chi tiết, gợi ý và bằng chứng nằm ở vùng căn cứ. Mục đang chọn có vạch xanh và `aria-pressed` đồng bộ cả khi chọn từ rubric hoặc highlight.
- Mở kết quả ưu tiên tiêu chí cần khắc phục đầu tiên, trừ khi URL hoặc lựa chọn trước đã chỉ định tiêu chí. Chọn mục trên desktop giữ focus và vị trí đọc; trên mobile cuộn đến căn cứ, tôn trọng thiết lập giảm chuyển động. Hai cột xếp dọc ở màn hình từ 1024px trở xuống.
- Bỏ viền đỏ đầu danh sách và khung bao vùng căn cứ. Dùng một đường phân cách hai cột, khoảng cách và nền chọn nhẹ; trích dẫn là khối thụt lề có vạch dọc.
- Thang chữ chung mới: desktop **16 / 18 / 20 / 22 / 26 / 32px**; màn hình nhỏ **16 / 16 / 18 / 20 / 24 / 30px**. Nội dung chính 20/18px, nhãn phụ tối thiểu 16px. Chuẩn hóa cả khai báo `font` viết tắt còn giữ chữ 12–15px trong nút, nguồn câu hỏi và cấu hình lộ trình. Giữ Google Sans, màu xanh hiện có; cập nhật phiên bản asset để tải CSS mới khi tải lại trang.
- Cho tên nguồn dài ở kho câu hỏi và mã câu hỏi trong phòng luyện tập tự xuống dòng, giữ chữ lớn ở 320px.

Ảnh bổ sung: [Vùng đối chiếu desktop](../../outputs/evidence-findings/corrections-workspace-1440.png), [Vùng đối chiếu mobile](../../outputs/evidence-findings/corrections-workspace-390.png). Script kiểm tra thêm vị trí hai cột, điểm mạnh nằm ngoài vùng đối chiếu, trạng thái chọn và focus/vị trí cuộn bằng bàn phím. Script toàn app kiểm tra không có đoạn văn hiển thị dưới 16px.

Kết quả vòng này: **42/42 kiểm tra JavaScript View**, **12 lượt bố cục tổng kết/đối chiếu** và **100 lượt bố cục toàn app** qua; không tràn ngang toàn trang, không lỗi JavaScript, các đoạn văn hiển thị được kiểm tra đều từ 16px trở lên. Lưu nháp, reader, Escape và menu mobile vẫn hoạt động. Kiểm tra ảnh phát hiện thêm nhãn tháng của lịch hoạt động quá sát nhau khi tăng chữ: dùng dạng `T1`–`T12`, giữ tên đầy đủ trong tooltip/nhãn hỗ trợ đọc. Kiểm tra riêng 12 nhãn không đè nhau ở 320px, đồng thời xác nhận lại kho câu hỏi và phòng luyện tập tại kích thước này. Đây là kiểm tra UI bằng dữ liệu fixture, không chạy đánh giá provider thật.

### Bổ sung: bỏ sidebar, điều hướng trên cùng và nội dung 90% cửa sổ

- Gỡ sidebar, drawer, backdrop, nút thu gọn và logic lưu trạng thái sidebar. Bỏ các liên kết điều hướng lặp ở footer.
- Chín đích chính chuyển thành hàng tab liên kết phía trên: Trang chủ, Tổng quan, Phỏng vấn, Kho câu hỏi, Mô phỏng, Lộ trình học, Phân tích JD, Hồ sơ, Lịch sử. Trang hiện tại có gạch chân xanh và `aria-current="page"`. Thông báo và tài khoản giữ ở header; cài đặt sáng/tối, reset giao diện nằm trong mục **Hiển thị** của hàng tab.
- Header, hàng tab, nội dung và footer cùng chiều rộng **90vw**, căn giữa với hai lề 5%; bỏ giới hạn 1600px trên màn hình lớn. Trang đăng nhập/đăng ký cũng dùng khung 90%, giữ giới hạn dòng trong từng vùng đọc và biểu mẫu.
- Hàng tab không bị ẩn trên điện thoại: cuộn ngang trong chính hàng, tab hiện tại tự vào vùng nhìn thấy sau tải font hoặc thay đổi kích thước. Dùng liên kết thật cho chuyển trang, không dùng vai trò ARIA tab của một panel nội trang.
- Đo chiều cao header bằng ResizeObserver, cập nhật khoảng tránh header cho tiêu đề, lỗi và các vùng sticky của kho câu hỏi, phòng phỏng vấn, lộ trình. Phần reset chỉ đặt lại giao diện sáng.

Kiểm tra vòng điều hướng: **13 kiểm tra Python** cho template/SSR tổng quan, **42 kiểm tra JavaScript View**, **100 lượt bố cục trên 23 trang/trạng thái** qua. Mỗi lượt xác nhận nội dung rộng 90%, căn giữa, không còn sidebar, hàng tab hiển thị và tab đang chọn nằm trong vùng nhìn thấy. Không tràn ngang toàn trang hoặc lỗi JavaScript. Kiểm tra menu Hiển thị bằng bàn phím, đóng bằng Escape và trả focus; chọn tab Lịch sử trên điện thoại; lưu nháp và các reader vẫn qua. Kiểm tra thêm ở **1920px (nội dung 1728px)** và **2560px (nội dung 2304px)**, đều đúng 90%, không tràn trang.

- [Desktop với tab trên cùng](../../outputs/app-ui/after/dashboard-1440-light.png)
- [Điều hướng trên mobile](../../outputs/app-ui/after/history-390-light.png)
- [Desktop 1920px](../../outputs/app-ui/after/dashboard-1920-topnav.png)
- [Số đo 100 lượt bố cục](../../outputs/app-ui/after/checks.json)
- [Số đo cửa sổ lớn](../../outputs/app-ui/after/wide-navigation-checks.json)

Kiểm tra lại sau đổi khung trang: **12 lượt bố cục tổng kết/đối chiếu** và thao tác highlight tiếp tục qua. Khung đề bài sticky cũng được kiểm tra khi cuộn: nằm dưới header mới và vừa chiều cao viewport, có vùng cuộn nội dung riêng.

### Header một hàng và các tab đã rút gọn

Logo, bảy mục điều hướng và tài khoản nằm cùng một hàng. Tab Trang chủ được thay bằng logo; Lịch sử phiên và Cài đặt hiển thị nằm trong menu tài khoản dùng native details/summary, hoạt động bằng chạm và bàn phím. Menu đóng bằng Escape hoặc bấm ngoài, dialog cài đặt trả focus về nút tài khoản. Trên màn hình nhỏ, hàng tab cuộn trong phần không gian còn lại; thông báo nằm trong menu tài khoản. Nhãn dữ liệu mẫu vẫn có tên đầy đủ cho trình đọc màn hình và tooltip. Kiểm tra trực tiếp một hàng ở 320/390/1440px, không tràn ngang.

### Trang kết quả: bố cục chốt theo yêu cầu mới nhất

Phía trên là **khung Điểm và tiêu chí đánh giá** (gộp tổng điểm, tóm tắt, rubric) bên trái và **khung Điểm mạnh có căn cứ** bên phải. Không kéo cao khung điểm mạnh chỉ để bằng khung điểm; khi chưa có điểm mạnh, hiển thị trạng thái thiếu căn cứ đúng dữ liệu.

Phía dưới là **danh sách điểm cần khắc phục dạng dọc** ở cột hẹp bên trái và **căn cứ của tiêu chí đang chọn** ở cột phải rộng. Cột chọn giới hạn khoảng 240–304px; vùng căn cứ chiếm phần còn lại, dùng hết chiều rộng cột, bỏ giới hạn 68ch cũ. Chọn mục cập nhật tại chỗ trên desktop. Mobile xếp dọc. Đây là bố cục thay thế phương án đưa danh sách tiêu chí thành hàng ngang trước đó.

Nội dung nhận xét/căn cứ và hỏi đào sâu dùng **22px desktop, 20px màn hình nhỏ**, giãn dòng 1.7. Khung hỏi đào sâu và ô trả lời dùng toàn chiều ngang trang. Nhãn trạng thái rubric giữ nguyên cụm từ trên một dòng; trên mobile đặt dưới tên tiêu chí. Khi chưa có tổng điểm, lời giải thích dùng cỡ đọc thay vì cỡ chữ lớn dành cho số điểm.

### Bài đã nộp: định dạng đọc thay cho văn bản thô

Thêm renderer DOM dùng chung cho trang đối chiếu, câu trả lời trong tổng kết và trang kết quả HTML: đoạn văn, tiêu đề, danh sách, chữ đậm/nghiêng, mã nội dòng và khối mã có nhãn ngôn ngữ. Không diễn giải HTML từ nội dung người dùng. Văn bản gốc và punctuation được giữ nguyên trong DOM để đối chiếu offset; dấu Markdown được ẩn ở phần trình bày. Highlight ánh xạ theo code point của văn bản gốc, chia thành các mảnh hiển thị khi đi qua định dạng; chọn tiêu chí giữ nguyên node và focus. Nội dung được lưu và thao tác sao chép không đổi.

Kiểm tra: **13 kiểm tra Python**, **42 kiểm tra JavaScript View**, **12 lượt bố cục kết quả/tổng kết** qua. Các lượt trình duyệt kiểm tra rubric nằm trong khung điểm, hai cặp cột song song trên desktop và xếp dọc trên mobile, chọn tiêu chí bằng bàn phím, trạng thái chưa có điểm mạnh, cỡ chữ 22/20px, hỏi đào sâu toàn chiều ngang, bài có Markdown/Unicode, offset sau định dạng và HTML không thực thi. Kiểm tra shell toàn app **100 lượt trên 23 trang/trạng thái** qua, không tràn ngang hoặc lỗi JavaScript. Chỉ dùng dữ liệu fixture tổng hợp; không thay nghiệp vụ tính điểm hay gọi provider thật.

- [Điểm và rubric cạnh điểm mạnh](../../outputs/evidence-findings/score-strengths-1440.png)
- [Điểm yếu cạnh căn cứ tương ứng](../../outputs/evidence-findings/corrections-workspace-1440.png)
- [Bài đã nộp có định dạng và highlight](../../outputs/evidence-findings/highlight-panel.png)
- [Hỏi đào sâu với chữ lớn](../../outputs/evidence-findings/probe-reading-1440.png)
- [Header một hàng](../../outputs/app-ui/after/header-trim-1440.png)

### Điều chỉnh mới nhất: rubric thuộc phần điểm cần khắc phục

Chuyển nguyên danh sách rubric (tên tiêu chí, trạng thái, điểm và nút chọn căn cứ) từ khung điểm xuống cột trái của phần Điểm cần khắc phục. Gỡ danh sách điểm yếu dạng rút gọn bị lặp. Khung điểm phía trên chỉ giữ tổng điểm và tóm tắt, vẫn song song với điểm mạnh. Giữ trạng thái từng tiêu chí, bao gồm đạt và chưa đủ bằng chứng; không đổi điểm hoặc suy diễn tiêu chí đã đạt thành điểm yếu.

### Rubric rộng hơn và khung bài đã nộp mở rộng

Nới cột rubric desktop thành khoảng 304–400px. Bỏ hàng tab Tiêu chí/Bài đã nộp; bài đã nộp thành khung details/summary riêng dưới vùng rubric và căn cứ, dùng toàn chiều ngang để giữ bài đọc thoáng. Mở bài không ẩn tổng quan; chọn trích dẫn tự mở khung và đưa focus tới highlight. URL #detail vẫn mở đúng bài. Giữ định dạng, bản gốc và chức năng sao chép. Mobile xếp dọc; summary mở/đóng bằng bàn phím.

### Gộp nhận xét và căn cứ

Chỉ còn một khung Nhận xét và căn cứ đánh giá cạnh rubric. Chọn rubric hoặc highlight đều cập nhật khung này, gồm nhận định, góp ý, trích dẫn, quan sát và lựa chọn tiêu chí giao nhau. Gỡ panel nhận xét lặp bên trong bài đã nộp; bài làm dùng toàn chiều rộng khung mở rộng và có liên kết tới nhận xét đang chọn. Không lặp thông báo feedback khi giống hệt nhận định. Giữ nguyên bài, điểm, offset và trạng thái thiếu bằng chứng.

### Nới rubric và nhấn màu nhận định

Nới cột điểm cần khắc phục/rubric desktop lên khoảng 352–464px, giữ căn cứ chiếm phần còn lại và mobile xếp dọc. Nhận định theo tiêu chí có nền tint nhẹ, viền và vạch bên trái theo trạng thái: xanh cho đạt, đỏ cho chưa đạt, vàng cho chưa đủ bằng chứng. Màu nền trộn với surface hiện hành để phù hợp sáng/tối; chữ lớn và nhãn trạng thái vẫn giữ. Không tạo thêm khung nhận xét trùng sau khi merge.

### Trang Thông báo

Thiết kế lại bằng Taste và UI UX Pro Max: một danh sách rộng toàn trang, bỏ cột số đếm lặp bên phải và ghi chú sai về dữ liệu gắn trình duyệt. Đưa tổng số/chưa đọc lên đầu; giữ nhóm ngày và bộ lọc. Thông báo chưa đọc dùng nền xanh nhẹ, vạch trái và nhãn chữ, thông báo đã đọc dùng nền trung tính. Tiêu đề 22/20px, nội dung 20/18px, metadata 16px; hành động tối thiểu 48px. Giữ POST mở/đánh dấu đã đọc, tìm kiếm GET và các tham số lọc hiện có. Sửa nhãn tìm kiếm ẩn bằng lớp sr-only dùng chung.

Đã kiểm tra fixture có tài khoản và phiên hoàn tất: 8 lượt bố cục (320/390/768/1440px, sáng/tối), không tràn ngang hoặc lỗi JavaScript; tìm kiếm/không có kết quả/xóa lọc, lọc danh mục, đánh dấu từng mục và tất cả, trạng thái không còn thông báo chưa đọc đều qua.

Ảnh: [Desktop](../../outputs/notifications/inbox-1440-light.png), [Mobile](../../outputs/notifications/inbox-390-light.png), [Kết quả kiểm tra](../../outputs/notifications/checks.json).

### Thanh điều khiển Thông báo gọn cùng hàng

Đặt số đếm cạnh tiêu đề, bỏ nhãn tiêu đề lặp. Desktop: tìm kiếm bên trái và nhóm bộ lọc dạng segmented bên phải cùng một hàng. Màn hình nhỏ xếp ô tìm phía trên, bộ lọc giữ một hàng cuộn ngang. Đã kiểm tra lại 8 bố cục sáng/tối và tìm kiếm, bộ lọc, đánh dấu từng mục/tất cả; không tràn trang hoặc lỗi JavaScript.
