# Kho câu hỏi kỹ thuật — hướng thiết kế 30/11/2026

Phạm vi: View của `/question-bank` và dialog chi tiết. Trang chủ và shell giữ
nguyên. Không sửa nội dung đề gốc, provenance, quyền đăng nhập, API hoặc scoring.

## Định hướng

- Sản phẩm: sinh viên tìm câu hỏi kỹ thuật, đọc đề và chọn bài muốn luyện.
- Tính cách: rõ ràng, tập trung, có căn cứ.
- Bối cảnh: thư viện đề bài, phân loại theo kiểu lập luận cần luyện.
- Điểm nhấn: tiêu đề câu hỏi dễ quét, bản trích dẫn có chiều dài ổn định.
- Dấu hiệu: vạch chọn nhỏ ở danh mục; màu chủ đề chỉ dùng ở nhãn phân loại.

Giữ Google Sans và bộ token của app: teal #0B4E4A, nền #F4F6F5, thẻ #FFFFFF,
chữ #162626, chữ phụ #4B5D5B, viền #D6DFDD. Dark mode theo token hiện có.
Khoảng cách 8/12/16/24/32; tiêu đề trang 32px, thẻ 20px, nội dung 15px;
weight 400/500/600. Nội dung canh trái. Không ảnh trang trí hoặc số liệu giả.

Audit: quá nhiều badge/khung lồng; toàn bộ prompt làm tiêu đề; mã ID chiếm dòng
nổi bật; khoảng trống trước danh sách lớn; bộ lọc dài cần kéo ngang trên mobile.

Giải pháp: header gọn; danh mục 208px với số câu lấy từ catalog thật; tìm kiếm và
độ khó ở đầu vùng kết quả; hai cột thẻ trên desktop, một cột trên mobile. Card
có tên biên tập ngắn để định hướng, trích đề gốc, kỹ năng, nguồn và thao tác.
ID/version đầy đủ vẫn nằm ở dialog. Tên biên tập là nhãn View, không thay đề gốc.

Luồng chính: chọn dạng → tìm câu → mở đề → đọc tiêu chí/nguồn → luyện.
Nhánh khác: không có kết quả → xóa lọc; tải đề lỗi → thử lại, giữ bộ lọc.
Khách đọc preview công khai; đăng nhập mới xem hướng dẫn và luyện.

Phân rã: điều hướng, lọc, thẻ, reader. Nhận diện mẫu: dùng một card cho mọi dạng.
Trừu tượng hóa: hiển thị theo metadata thật, giữ ID ở data attribute và chi tiết.
Thuật toán: kết hợp dạng, từ khóa không dấu và độ khó trên catalog đã tải;
đồng bộ URL để reload/back giữ lựa chọn. Không gửi request AI khi tìm hoặc lọc.

Kiểm tra: desktop/mobile, sáng/tối, bàn phím, không kết quả, URL khôi phục,
dialog/loading/retry/focus và không ảnh hưởng trang chủ. Chưa thực hiện user study.

Tham khảo quy trình: Unslop của Damir Sokolovsky (@heydamir), CC BY 4.0;
frontend-design và ux-design đã cài trong workspace.

## Chuyển thông tin phiên lên trên đề bài

Theo yêu cầu kèm ảnh chụp: bỏ banner “Không gian trả lời” phía trên hai cột.
Chế độ phản hồi, số câu đã lưu, câu đang trả lời và progress được đặt ngay đầu
khung đề bài. Giữ H1 ẩn để trang vẫn có tiêu đề ngữ nghĩa; không sửa ID mà JS
đang dùng hoặc dữ liệu tiến độ. Các phần tử trong khung đề bài giữ chiều cao đọc
tự nhiên và cuộn bên trong, tránh bị flex nén khi thêm thanh thông tin phiên.

## Kết quả kiểm tra

- `node scripts/check_question_library.cjs`: PASS trên server fixture/database riêng.
- Tìm kiếm, lọc dạng + độ khó, không kết quả, reset, reload giữ URL: đạt.
- Điều hướng danh mục bằng phím mũi tên; dialog đóng bằng Escape và trả focus: đạt.
- Tải preview lỗi có retry; nguồn mở đúng tab; khách chỉ xem preview, đăng nhập
  xem rubric và nút luyện: đạt. Không gọi AI trong bộ kiểm tra này.
- Kho câu hỏi và workspace không tràn ngang ở 320/390/768/1024/1440px.
- Chế độ/tiến độ nằm trong khung câu hỏi, phía trên tiêu đề đề bài; không còn
  `.workspace-topline` trên trang phiên.
- Đã quan sát ảnh desktop, mobile, dark mode và bản đã đăng nhập.
- `node --test test/view/*.test.cjs`: 40 passed.
- `python -m pytest -q test/test_api_contract.py`: 5 passed.
- `node --check source/view/static/js/question_bank.js`, `git diff --check`: đạt.

Ảnh trước: `../../outputs/question-bank-before.png`. Ảnh sau và `checks.json`:
`../../outputs/question-library/`. Bản local chính: http://127.0.0.1:8000/question-bank.
Trang chủ vẫn giữ giao diện cũ như yêu cầu. Bộ pytest toàn dự án có lỗi cũ đã
đối chiếu ở lượt trước (xem `UNSLOP_UX.md`); lần này chỉ chạy các check phù hợp.

## Quay lại từ phiên — xác nhận không lưu thêm

Thêm nút “Quay lại” ở đầu khung đề bài, mở native dialog 480px với nền theo
theme, radius 20px, biểu tượng rời phiên, nút ở lại nổi bật và hành động rời phiên
phân biệt bằng chữ đỏ. Mobile vừa viewport, hỗ trợ Escape và focus trở lại nút.

Do app có autosave, nội dung dialog nói rõ “không lưu thêm”: không xóa bài đã
nộp hoặc bản nháp trên máy chủ. Khi mở dialog, hủy timer autosave đang chờ và
tạm ngăn các lượt lưu còn trong queue. Hủy dialog tiếp tục lưu nội dung hiện tại.
Xác nhận rời phiên ngăn lưu mới, xóa cache nháp trình duyệt chỉ cho câu hiện tại,
về `/interview`, không mở thêm beforeunload prompt. Request đã gửi trước khi mở
dialog có thể hoàn tất; không tuyên bố thu hồi dữ liệu đã gửi.

“Lưu và thoát” hiện có vẫn dùng luồng lưu đầy đủ. Thay đổi thuộc View, không sửa
API, Model hay Service; không thêm thao tác xóa dữ liệu trên máy chủ.

- `node --test test/view/*.test.cjs`: **42 passed**, gồm hai regression mới cho
  việc tạm dừng/tiếp tục autosave và xác nhận không lưu thêm.
- `node scripts/check_workspace_leave.cjs`: **PASS**. Kiểm tra request PUT thực:
  0 khi dialog mở, 1 sau khi chọn ở lại, vẫn 1 sau xác nhận rời với nội dung mới.
  Quay lại phiên lấy đúng bản nháp máy chủ cũ, không phục hồi thay đổi đã bỏ.
- Desktop/mobile 320/390/768/1440px, sáng/tối, autofocus, Escape, nút đóng X,
  không tràn dialog và không lỗi JS: đạt. Ảnh và JSON: `../../outputs/workspace-leave/`.
