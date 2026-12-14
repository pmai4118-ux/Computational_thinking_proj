# Bàn giao: sửa flow Hôm nay và Lộ trình học

**Cập nhật:** 14/12/2026
**Trạng thái:** Chỉ khảo sát và chuẩn bị; chưa sửa mã nguồn, chưa chạy test, chưa merge PR.
**Mục tiêu lượt tiếp theo:** bắt đầu phần sửa flow từ `dev` hiện tại, không tiếp tục trên nhánh PR cũ.

## 1. Tình trạng hiện tại

- Nhánh làm việc mới là `codex/flow-redesign-handoff`, tạo từ `origin/dev` sau khi fetch; commit nền `60b97c24d07b1c4b901ee094027b55c6f8909093` (`60b97c2`, merge PR #49).
- Nhánh PR4 cũ `codex/pr4-practice-navigation` dừng ở `4b0d8773ae9aa16a546ebcdee3dca43e9d68a588`; không dùng nó làm nền triển khai.
- Người dùng xác nhận đã tự đóng PR #50, #51 và #52. Không mở lại hoặc merge các PR đó nếu chưa được yêu cầu.
- `gh` đang có token không hợp lệ nên trạng thái đóng PR chưa được kiểm tra độc lập qua GitHub. `git fetch origin dev` đã chạy thành công và xác nhận commit nền bên trên.
- Tài liệu này là thay đổi duy nhất trong lượt bàn giao; không có thay đổi mã nguồn.

## 2. Những gì đang sai

### Dashboard bị rút quá tay

Đối chiếu `source/view/templates/dashboard.html` trên nhánh PR4 với `origin/dev`: PR4 bỏ 334 dòng và thêm 24 dòng. Bố cục hiện còn việc tiếp theo, mục tiêu tuần/dải 7 ngày và tiến độ gần đây. Các phần đã bị bỏ khỏi Hôm nay gồm:

- thẻ tiến độ câu hỏi, tab điểm rubric và breakdown theo độ khó;
- điểm cần cải thiện gần đây;
- chuỗi hiện tại và kỷ lục chuỗi;
- lịch hoạt động 4 tuần và dòng hoạt động tương tác.

Lịch và lịch sử hoạt động được chuyển sang `source/view/templates/partials/activity.html` trong Lịch sử. Những khối tiến độ, rubric, độ khó, điểm cần cải thiện và chuỗi không được đưa sang vị trí thay thế tương đương.

Đây là lựa chọn có chủ đích theo wireframe mục 2.1 của `docs/INTERVIEW_PRACTICE_REDESIGN_SPEC.md`, vốn chỉ vẽ một việc chính, mục tiêu tuần và tiến độ gần đây. Lỗi nằm ở đặc tả và cách hiểu “một hành động chính” thành “chỉ giữ ba khối”: ưu tiên một CTA không đòi hỏi phải xóa dữ liệu tổng quan hữu ích.

### PR4 hầu như không thiết kế lại Lộ trình học

Diff PR4 cho thấy `learning_path.html` đổi 2 dòng thêm/2 dòng xóa; `learning_path.js` đổi 27 dòng thêm/6 dòng xóa. Các thay đổi chủ yếu là:

- sửa nhãn hủy/xem trước kế hoạch;
- thêm phần mở rộng hiển thị thứ tự tiên quyết trong bản xem trước;
- tính tiến độ theo các bài trong kế hoạch đang dùng thay vì cả danh mục;
- đổi nhãn phần tiến độ.

Các thay đổi đó có ích cho tính đúng của tiến độ, nhưng không đổi luồng chính. Trang vẫn có bộ chọn Java/Python, thanh chặng, canvas zigzag toàn danh mục, rail nhiều thẻ và modal cấu hình nhiều điều khiển. Ảnh [preview của PR4](evidence/pr4-practice-navigation/preview.png) cho thấy modal cấu hình lớn vẫn là trải nghiệm nổi bật. Wireframe mục 2.8 chỉ ra bố cục đích, nhưng tiêu chí D05–D06 chủ yếu kiểm tra preview hiện có và mẫu số tiến độ; chúng không bắt buộc thay đổi thực sự về flow.

### Đặc tả PR4 đã bỏ sót quyết định gốc về cá nhân hóa

Định hướng được thống nhất trong buổi thiết kế lộ trình ngày 29/11/2026 (ghi trong thread `01a226ae-2783-7c92-ab91-55ce20a27894`) là lấy năng lực và yêu cầu công việc làm trục, không mặc định Java/Python. AI chỉ hỗ trợ ánh xạ yêu cầu JD sang danh sách `skill_id` cho phép và nêu căn cứ; Service kiểm tra đầu ra, chọn nội dung đã duyệt, giữ tiên quyết và lập lịch xác định theo quỹ thời gian. Không gửi câu trả lời nguyên văn để suy luận lộ trình. Học viên tự đánh dấu hoàn thành bài không đồng nghĩa năng lực đã được xác nhận.

Đặc tả PR hiện tại không mang định hướng này vào phạm vi:

- mục 1.3 ghi rõ chưa thay luồng JD;
- wireframe 2.8 đặt “Lộ trình Python Backend” làm tiêu đề mặc định;
- Model hiện giới hạn `technology` vào `java`/`python`, `track` vào `foundation`/`backend`/`advanced`, và mặc định `mode="full_track"` trong [learning_path.py](../source/Model/learning_path.py);
- giao diện chọn sẵn `full_track`; Service trả toàn bộ bài của track cộng mục tiêu JD khi chạy mode này ([learning_path_service.py](../source/service/learning_path_service.py)).

Service đã có một phần nền cá nhân hóa: đọc hồ sơ năng lực, seed từ JD, ánh xạ bridge, sắp thứ tự tiên quyết, phân bổ thời gian và một số mode targeted. Vì vậy không nên ghi rằng cá nhân hóa hoàn toàn chưa tồn tại. Vấn đề là flow mặc định và giao diện vẫn dẫn người học vào một danh mục công nghệ/track dài; phần dựa trên bằng chứng năng lực và JD chưa phải điểm xuất phát rõ ràng, dễ hiểu và được nghiệm thu xuyên suốt.

Một lựa chọn còn mở từ buổi thiết kế trước là ai xác định mức yêu cầu của JD (bắt buộc/ưu tiên/chưa rõ): AI có cấu trúc kèm trích dẫn hay Service tự suy ra. Không tự chốt lựa chọn này khi viết lại hợp đồng.

## 3. Quyết định cần giữ khi làm tiếp

- Dùng năng lực có căn cứ và mục tiêu/JD của người học để quyết định nội dung; chỉ dùng công nghệ cụ thể nếu JD yêu cầu hoặc người học chọn.
- AI không tạo `skill_id`, `lesson_id`, điểm, thời lượng, URL, nguồn học hoặc nội dung học chưa được duyệt. Service chịu trách nhiệm kiểm tra mapping, chọn catalog đã duyệt, giữ prerequisite và phân bổ thời gian xác định.
- Giữ riêng `needs_practice`, `insufficient_evidence`, `observed_strength` và kỹ năng chưa ánh xạ. Thiếu bằng chứng không phải điểm 0 hoặc kết luận yếu; kỹ năng mạnh không cần bị học lặp vô ích.
- Dùng quỹ giờ/tuần và số tuần đã có; báo rõ phần chưa xếp được hoặc nội dung JD không có trong catalog. Không tự rút gọn hay bỏ mục mà không nói lý do.
- Preview không thay kế hoạch đang dùng. Chỉ cập nhật sau hành động áp dụng rõ ràng; hủy preview giữ nguyên kế hoạch và tiến độ trước đó.
- Thay đổi JD, hồ sơ hoặc catalog không âm thầm sửa kế hoạch đang học. Đề xuất tạo phiên bản mới và giữ tiến độ tương thích theo ID bài.
- Hoãn “Ôn sau” khỏi bốn PR; huy hiệu cải thiện ở lượt luyện lại chỉ trao khi tiêu chí đích tăng điểm hợp lệ. Đây là quyết định đã chốt gần nhất, không mở lại trong scope sửa flow.

## 4. Kinh nghiệm từ lần đi lệch hướng

1. **Không để wireframe rút gọn thay thế yêu cầu sản phẩm.** “Một việc chính” là thứ bậc hành động, không phải yêu cầu xóa thống kê, căn cứ hoặc tín hiệu tiến bộ đang dùng được.
2. **Đối chiếu đặc tả mới với quyết định trước khi chia task.** Đặc tả PR4 giữ Python Backend và loại luồng JD khỏi phạm vi dù định hướng cá nhân hóa tổng quát đã được bàn trước. Mâu thuẫn này đáng lẽ phải được nêu trước khi triển khai, không được xem là chi tiết UI.
3. **Đừng coi test xanh là bằng chứng flow đúng.** Test denominator và preview có thể qua trong khi trang người dùng nhìn thấy gần như không đổi. Mỗi yêu cầu flow cần tiêu chí thao tác và ảnh trước/sau trên đúng trang.
4. **Review độ lớn thay đổi ở đúng lớp sản phẩm.** Một mục “Lộ trình học” chỉ đổi vài dòng template/JS không đủ để kết luận trải nghiệm đã được thiết kế lại. Báo rõ phần nào là logic, phần nào là UI, phần nào chưa làm.
5. **Giữ traceability tới căn cứ.** Mọi bài được đề xuất cần giải thích skill/gap hoặc yêu cầu JD liên quan, prerequisite, thời lượng ước tính và giới hạn catalog; không tạo danh mục đầy đủ chỉ vì nó đang có sẵn.

## 5. Trình tự tiếp tục trên `dev`

1. Xác nhận branch/HEAD khi mở cửa sổ mới. Trước khi bắt đầu code, fetch lại `origin/dev` nếu đã có thời gian trôi qua và xác nhận việc #50–#52 đã đóng; không dùng nhánh PR4 làm nền.
2. Tiếp tục trên `codex/flow-redesign-handoff` nếu `origin/dev` chưa có commit mới; nếu đã tiến lên, tạo nhánh triển khai mới từ đầu `origin/dev` mới nhất và mang theo tài liệu này. Giữ công việc trong MVC-S và không sửa các PR đã đóng.
3. Sửa đặc tả flow trước: bổ sung các khối Dashboard cần giữ; vẽ hành trình từ hồ sơ/JD tới mục tiêu kỹ năng, preview, áp dụng và bài tiếp theo; gỡ các câu chữ mặc định Python Backend; thêm acceptance criteria có bằng chứng cho mapping, thiếu căn cứ, thiếu coverage và giới hạn thời gian.
4. Chốt riêng quyết định đang mở về phân loại mức yêu cầu JD trước khi thay hợp đồng AI/Service liên quan. Không yêu cầu người dùng xác nhận lại các quyết định đã chốt ở mục 3.
5. Sau khi scope nhất quán, triển khai end-to-end: Model/catalog → Service mapping và lịch → Controller/API → View flow. Ưu tiên một lộ trình ngắn theo bằng chứng; cho phép mở danh mục/chi tiết khi người học muốn xem rộng.
6. Đặt acceptance cho Dashboard và Learning Path theo các trạng thái: không có dữ liệu, có gap đã xác nhận, chỉ thiếu bằng chứng, có JD nhưng catalog thiếu, đã có kế hoạch hiện hành, preview quá thời gian, hủy preview và áp dụng kế hoạch mới.
7. Kiểm tra UI thật ở desktop/mobile và bàn phím; chạy suite theo `AGENTS.md` sau khi có thay đổi mã. Đính kèm ảnh mới và ghi rõ bằng chứng nào là test tự động, bằng chứng nào là thao tác trình duyệt.

## 6. Bước resume cụ thể

Trước khi sửa mã, đồng bộ `origin/dev` và viết lại phần scope/acceptance của Lộ trình học để khớp mục 3. Không bắt đầu bằng việc chỉ khôi phục template hoặc đổi CSS; trước hết phải xác nhận cùng một luồng sản phẩm và dữ liệu cần nhìn thấy.

## Nguồn trong repo

- [Quy tắc MVC-S và bàn giao](../AGENTS.md)
- [Đặc tả hiện tại — các mục 1.1, 1.3, 2.1, 2.8, 7 và D01–D07](INTERVIEW_PRACTICE_REDESIGN_SPEC.md)
- [Dashboard sau PR4](../source/view/templates/dashboard.html) và [hoạt động đã chuyển sang Lịch sử](../source/view/templates/partials/activity.html)
- [Lộ trình học](../source/view/templates/learning_path.html), [JS của lộ trình](../source/view/static/js/learning_path.js), [Model](../source/Model/learning_path.py), [Service](../source/service/learning_path_service.py)
- [Seed lộ trình từ phân tích JD](../source/service/job_analysis_service.py)
