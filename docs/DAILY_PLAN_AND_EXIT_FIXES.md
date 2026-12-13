# Lịch học và thoát phiên

## Phạm vi triển khai

- Giữ nền dev và hệ màu/font hiện tại.
- Lịch tuần hiển thị việc đọc, bài luyện và thời lượng từng buổi thay vì chỉ tên lesson.
- Đổi nút Duyệt bài học thành Lộ trình hôm nay, mở danh sách hôm nay.
- Hộp thoát có Tiếp tục làm bài, Thoát không lưu, Lưu và thoát. Không xóa bài đã nộp.
- Thay đổi số ngày học có hiệu lực ngay, giữ nguyên số ngày đã luyện.
- Quỹ thời gian ít: chia việc dài thành các buổi nhỏ, tăng số buổi/tuần dự kiến cần học; không tự đánh dấu hoàn thành phần chưa học.
- Dùng cùng dữ liệu phân bổ cho danh sách hôm nay và tuần. Cập nhật sau khi lưu cấu hình.

## Kiểm tra

Kiểm tra phân bổ không vượt quỹ mỗi buổi, tổng thời lượng bảo toàn, thay đổi mục tiêu, autosave khi thoát, lịch sử và hiển thị VI/EN. Dùng fixture riêng cho kiểm tra ứng dụng.

## Thiết kế

Áp dụng ui-ux-pro-max cho nhóm việc theo tuần/buổi, nhãn thời lượng ước tính, hành động rõ ràng và điều khiển bàn phím. Tái sử dụng token dev, giảm chữ phụ và không thêm hệ theme mới.

## Kết quả

- Đã triển khai lịch nhiều tuần với danh sách việc cụ thể theo buổi, mở/thu gọn từng tuần.
- Nút Lộ trình hôm nay mở tab hôm nay; giữ định dạng Markdown ở tên nhiệm vụ.
- Hai lựa chọn thoát tách biệt; thao tác bỏ nháp đợi autosave đang chạy kết thúc rồi xóa nháp hiện tại. Bài đã nộp và lịch sử đã lưu trước đó được giữ.
- Số ngày học thay đổi ngay; dữ liệu thay đổi đã hẹn từ bản cũ cũng được áp dụng khi đọc.
- Phân bổ dùng số phút mỗi buổi làm tròn xuống để không vượt quỹ tuần. Quỹ ít làm tăng số buổi và tuần dự kiến.
- Các phần việc là phân bổ thời gian ước tính; hoàn thành vẫn theo mục người dùng tự đánh dấu, chưa đo số phút học thực tế từng phần.

Kiểm tra: 59 test Python đạt; bộ JavaScript 91 test đạt; 5 luồng trình duyệt fixture đạt, gồm phân bổ ít giờ, danh sách tuần, cập nhật mục tiêu và hai kiểu thoát. Có thêm kiểm tra lại tập mục tiêu/phân bổ sau khi hoàn thiện giữ tiến độ hôm nay.

Bằng chứng: [kết quả trình duyệt](../../outputs/daily-exit-2026-12-13/results.json). Script tái chạy: scripts/check_daily_exit.cjs (cần PLAYWRIGHT_MODULE_PATH).

## Cập nhật lịch tuần và nội dung Markdown

- Khung Kế hoạch học đổi thành lịch chọn tuần, phân trang 12 tuần để giữ giao diện gọn.
- Bấm tuần mở riêng nhiệm vụ tuần đó; mỗi buổi là một cột có tổng thời lượng và nút Mở trên từng việc. Mobile xếp một cột.
- Tuần này X/Y ngày là tag văn bản; gỡ nút và tab Phân bổ theo tuần. Lộ trình hôm nay vẫn mở danh sách hôm nay.
- Tên nhiệm vụ, tiêu đề lesson, tài liệu và xem trước được render inline Markdown nhất quán. Các special method Python như __enter__, __exit__, __repr__ được hiển thị bằng inline code và giữ nguyên định danh.
- Bộ renderer hỗ trợ thêm chữ đậm dùng hai dấu gạch dưới và định dạng lồng nhau. Bài nộp và offset bằng chứng vẫn dùng renderer riêng.
- Skill ui-ux-pro-max được áp dụng qua hướng dẫn Active State: tuần đã chọn có trạng thái aria-pressed và viền/nền rõ; điều khiển dùng button thật, có focus và hỗ trợ bàn phím.

Kiểm tra cập nhật: 39 test Python và 92 test JavaScript đạt. Script trình duyệt có kiểm tra số cột theo buổi, mở lesson, tên __enter__ trong dữ liệu thực, bố cục mobile và các luồng lưu/thoát đã có. Kết quả 5 luồng đạt, không có JavaScript error.

Ảnh: [cột theo buổi trên desktop](../../outputs/daily-exit-2026-12-13/weekly-tasks.png), [mobile](../../outputs/daily-exit-2026-12-13/weekly-columns-mobile.png).

## Lịch đủ số tuần cấu hình và thiết kế lại cửa sổ tuần

- Bổ sung configured_weeks từ request và kế hoạch đã lưu. Lịch chọn tuần lấy đúng số này, không lấy study_weeks_needed (số tuần ước tính để hoàn thành việc còn lại).
- Chọn 8 tuần luôn có đủ 8 ô. Tuần chưa có nhiệm vụ vẫn mở được và có trạng thái trống rõ ràng. Lịch dài phân trang 12 tuần, không bỏ các tuần còn lại.
- Cửa sổ tuần rộng tối đa 1360px, ba cột buổi trên desktop, hai cột tablet và một cột mobile. Có nút chuyển tuần và giới hạn ở đầu/cuối khoảng cấu hình.
- Tóm tắt ngắn số buổi, việc và phút. Thẻ việc giữ loại bài, tên (tối đa ba dòng), thời lượng và nút Mở; tên đầy đủ được giữ trong DOM/title và trong lesson.
- Phần giải thích thuật toán thu gọn bằng details. Theme/font và logic chấm bài giữ hiện trạng.

### Thuật toán hiện tại

1. LearningPathService sắp lesson theo tiên quyết và ưu tiên học từ hồ sơ.
2. Quỹ phút mỗi buổi bằng phần nguyên của (giờ mỗi tuần × 60 / số ngày học mỗi tuần), tối thiểu một phút.
3. LearningJourney xen kẽ bài đọc và bài luyện, bỏ mục đã hoàn thành. Việc dài được chia thành các phần vừa quỹ buổi; có chỗ thì dành 15 phút cho câu phỏng vấn đã được gán.
4. Buổi được xếp lần lượt vào tuần theo số ngày học đã chọn. Hoàn thành dựa vào tự đánh dấu hoặc bài phỏng vấn đã nộp; thời lượng chỉ là ước tính.
5. Số tuần người dùng chọn quyết định số ô lịch. Số tuần ước tính cần thiết được giữ riêng để cảnh báo khi quỹ thời gian thiếu. Tuần chưa xếp việc không được tạo nhiệm vụ giả.

Kiểm tra trình duyệt có trường hợp cấu hình 8 tuần, mở tuần trống thứ 8, chuyển 8 → 7 → 8 và kiểm tra giới hạn nút chuyển tuần, mở đúng lesson, layout mobile. Bằng chứng vẫn ở thư mục outputs/daily-exit-2026-12-13, có thêm configured-eight-weeks.png.

Xác nhận sau thiết kế lại: 43 test Python, 92 test JavaScript và 5 nhóm kiểm tra trình duyệt đạt; không có lỗi JavaScript.

## Cập nhật theo yêu cầu: chọn buổi trong giao diện hai cột

- Thay bố cục nhiều thẻ buổi bằng hai cột: trái là danh sách buổi của tuần, phải là nhiệm vụ của buổi được chọn. Mặc định chọn buổi đầu; có trạng thái chọn và thao tác bàn phím.
- Mỗi nhiệm vụ giữ nguyên Markdown, loại bài, phần học, phút ước tính và nút Mở. Mobile xếp danh sách buổi phía trên nội dung.
- Theo yêu cầu mới nhất, tuần không có nhiệm vụ được ẩn. Giá trị thời hạn cấu hình vẫn giữ nguyên; không tự thêm bài để lấp tuần trống. Các tuần có việc trong thời hạn vẫn mở riêng được.
- Nút chính đổi thành Lộ trình hôm nay, mở danh sách hôm nay; nút phụ Duyệt bài học quay về bản đồ bài học.
- Phần View thay đổi cách điều hướng; lịch và phân bổ nhiệm vụ vẫn lấy từ Service.

### Cá nhân hóa thực tế

Điểm ưu tiên lesson: P = 45 × điểm thiếu rubric + 30 × độ liên quan JD + 15 × tín hiệu Decision Replay + 10 × độ chưa chắc chắn. Các tín hiệu đã chuẩn hóa; không có tín hiệu thì không tự suy diễn người học yếu.

Khi bật sử dụng hồ sơ, Service ánh xạ tiêu chí/kỹ năng sang lesson. Người dùng chọn bài cụ thể thì ưu tiên lựa chọn đó; chế độ toàn lộ trình dùng nội dung track. Các bài tiên quyết được bổ sung và sắp trước bài phụ thuộc bằng thứ tự topo. Bài đã hoàn thành được loại khỏi công việc còn lại.

Nếu chưa đủ bằng chứng, hệ thống đưa bước ôn kiểm chứng ngắn; hồ sơ mạnh dùng ôn tập rút gọn; người mới dùng chặng nền tảng. Thời lượng được chia theo giờ/tuần và ngày học/tuần, công việc dài được chia phần. Đây là lịch ước tính từ dữ liệu hiện có, không phải theo dõi thời gian học thực tế hay dự đoán đậu phỏng vấn.

Kiểm tra cập nhật hai cột: 17 test template Python, 92 test JavaScript và 5 nhóm kiểm tra trình duyệt đạt. Kiểm tra từng buổi đổi nội dung, ẩn tuần trống, Markdown dunder, nút Mở lesson, desktop/mobile và tách nút hôm nay/duyệt bài.

## Thu gọn thẻ nhiệm vụ và giải thích số tuần

- Desktop đặt loại bài/tên bên trái, phút và nút Mở cùng hàng bên phải; giảm padding còn 10 × 12px và khoảng cách giữa thẻ còn 8px. Mobile giữ tên đủ rộng, hàng thao tác nằm dưới và nút tối thiểu 44px.
- Thêm chú thích lịch: số tuần có nhiệm vụ so với số tuần mục tiêu, kèm trạng thái ẩn tuần trống.
- Lịch hiện tại xếp công việc sớm nhất theo quỹ mỗi buổi, không dàn đều công việc cho hết thời hạn. Ví dụ còn 10 giờ công việc với 8 giờ/tuần sẽ chiếm 2 tuần (làm tròn lên), dù thời hạn chọn là 8 tuần; các tuần còn lại không có việc nên bị ẩn theo yêu cầu.
- Chế độ cá nhân hóa chỉ lấy phần cần học/ôn và tiên quyết, không mặc định lấy toàn bộ catalog. Người mới có thể bắt đầu bằng chặng nền tảng ngắn, hồ sơ mạnh có thể chỉ nhận ôn tập rút gọn. Không thể kết luận nguyên nhân riêng của tài khoản chỉ từ ảnh chụp một thẻ nhiệm vụ.

Thu gọn thêm popup tối đa 1200px, cột chọn buổi 200–240px, mỗi nút buổi tối thiểu 54px thay vì 64px và giảm khoảng cách tiêu đề. Kiểm tra 17 test template đạt; script trình duyệt kiểm tra thẻ desktop dưới 105px, thao tác nằm bên cạnh tiêu đề và chú thích số tuần.
