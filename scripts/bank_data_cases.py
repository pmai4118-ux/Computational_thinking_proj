"""10 concise bilingual (VI + EN) Data, SQL & Statistics technical_case topics for Intern/Fresher."""

TECHNICAL_CASE_TOPICS = [
    {
        "slug": "sql_group_by_having",
        "company": "SQL / Data",
        "difficulty": "foundational",
        "source_id": "source.c03.concurrent_inventory",
        "vi": {
            "prompt": "Cho bảng `orders(id, customer_id, amount)`. Làm sao để đếm số đơn hàng của từng khách hàng và chỉ lấy những khách hàng có từ 3 đơn trở lên? Tại sao điều kiện `>= 3` phải đặt ở `HAVING` chứ không phải `WHERE`?",
            "constraints": ["Dùng SQL chuẩn (`GROUP BY`, `HAVING`)."],
            "criteria": [
                ("failure_analysis", "Giải thích lý do WHERE không lọc được hàm gộp COUNT", [
                    "`WHERE` lọc từng dòng dữ liệu thô trước khi gom nhóm, nên chưa có kết quả `COUNT(*)` để so sánh."
                ]),
                ("invariant_preservation", "Viết đúng truy vấn GROUP BY + HAVING", [
                    "`SELECT customer_id, COUNT(*) AS order_count FROM orders GROUP BY customer_id HAVING COUNT(*) >= 3;`."
                ]),
                ("test_design", "Kiểm thử biên số lượng đơn", [
                    "Khách có 2 đơn bị loại, khách có đúng 3 đơn được giữ lại."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Bảng orders có khóa chính id và cột customer_id."],
                "core_invariants": ["Chỉ trả về khách hàng có COUNT(*) >= 3."],
                "decision_focus": ["Thứ tự thực thi SQL: WHERE -> GROUP BY -> HAVING."],
                "reference_notes": ["Cơ bản về thống kê nhóm trong SQL."]
            },
            "hints": [
                ("Thứ tự chạy SQL", "Trong SQL, `WHERE` chạy trước `GROUP BY`, còn `HAVING` chạy sau `GROUP BY`."),
                ("Hàm tổng hợp", "`COUNT(*)` chỉ tồn tại sau khi các dòng đã được gom theo `customer_id`."),
                ("Cú pháp chuẩn", "Dùng `GROUP BY customer_id HAVING COUNT(*) >= 3`.")
            ],
        },
        "en": {
            "prompt": "Given table `orders(id, customer_id, amount)`, how do you count orders per customer and return only customers with at least 3 orders? Why must `>= 3` be in `HAVING` instead of `WHERE`?",
            "constraints": ["Use standard SQL (`GROUP BY`, `HAVING`)."],
            "criteria": [
                ("failure_analysis", "Explain why WHERE cannot filter COUNT(*)", [
                    "`WHERE` filters individual rows before grouping, before `COUNT(*)` is computed."
                ]),
                ("invariant_preservation", "Write valid GROUP BY + HAVING query", [
                    "`SELECT customer_id, COUNT(*) AS order_count FROM orders GROUP BY customer_id HAVING COUNT(*) >= 3;`."
                ]),
                ("test_design", "Boundary test on order count", [
                    "A customer with 2 orders is excluded; a customer with exactly 3 orders is included."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Table orders has columns id and customer_id."],
                "core_invariants": ["Only customers with COUNT(*) >= 3 are returned."],
                "decision_focus": ["SQL execution order: WHERE -> GROUP BY -> HAVING."],
                "reference_notes": ["Standard SQL aggregation fundamentals."]
            },
            "hints": [
                ("Execution order", "`WHERE` runs before `GROUP BY`, whereas `HAVING` runs after `GROUP BY`."),
                ("Aggregates", "`COUNT(*)` is only available after rows are grouped by `customer_id`."),
                ("Boundary check", "Include `>= 3`, not `> 3`.")
            ],
        },
    },
    {
        "slug": "sql_left_join_missing",
        "company": "SQL / Data",
        "difficulty": "foundational",
        "source_id": "source.c03.concurrent_inventory",
        "vi": {
            "prompt": "Cho 2 bảng `students(id, name)` và `submissions(id, student_id, score)`. Làm sao để tìm danh sách những sinh viên CHƯA từng nộp bài tập nào?",
            "constraints": ["Không bỏ sót sinh viên chưa có dòng nào bên bảng `submissions`."],
            "criteria": [
                ("failure_analysis", "Nhận ra INNER JOIN sẽ làm mất sinh viên chưa nộp bài", [
                    "`INNER JOIN` chỉ giữ các sinh viên có mặt ở cả 2 bảng nên sẽ loại mất người chưa nộp bài."
                ]),
                ("invariant_preservation", "Dùng LEFT JOIN kèm WHERE s2.id IS NULL (hoặc NOT EXISTS)", [
                    "`SELECT s.id, s.name FROM students s LEFT JOIN submissions sub ON s.id = sub.student_id WHERE sub.id IS NULL;`."
                ]),
                ("test_design", "Kiểm thử với sinh viên nộp 0 bài và 2 bài", [
                    "Sinh viên có 0 dòng ở `submissions` xuất hiện đúng 1 lần; sinh viên đã nộp bài không xuất hiện."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Quan hệ 1-N giữa students và submissions."],
                "core_invariants": ["Trả về đúng tập sinh viên có 0 bản ghi trong submissions."],
                "decision_focus": ["LEFT JOIN giữ toàn bộ bảng trái và điền NULL nếu bảng phải không khớp."],
                "reference_notes": ["Truy vấn anti-join cơ bản trong SQL."]
            },
            "hints": [
                ("INNER JOIN không phù hợp", "`INNER JOIN` sẽ bỏ qua những sinh viên không có bản ghi khớp bên `submissions`."),
                ("Dùng LEFT JOIN", "`LEFT JOIN` giữ lại mọi sinh viên, những ai chưa nộp sẽ có các cột của `submissions` bằng `NULL`."),
                ("Lọc kết quả", "Thêm `WHERE sub.id IS NULL` để chỉ giữ người chưa nộp.")
            ],
        },
        "en": {
            "prompt": "Given `students(id, name)` and `submissions(id, student_id, score)`, how do you find all students who have NEVER submitted any assignment?",
            "constraints": ["Must return students with zero rows in `submissions`."],
            "criteria": [
                ("failure_analysis", "Recognize why INNER JOIN drops non-submitters", [
                    "`INNER JOIN` only keeps students who have at least one matching submission row."
                ]),
                ("invariant_preservation", "Use LEFT JOIN ... WHERE IS NULL or NOT EXISTS", [
                    "`SELECT s.id, s.name FROM students s LEFT JOIN submissions sub ON s.id = sub.student_id WHERE sub.id IS NULL;`."
                ]),
                ("test_design", "Test with 0 and >=1 submissions", [
                    "Students with 0 submissions appear once; students with >=1 submission are excluded."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["One-to-many relationship between students and submissions."],
                "core_invariants": ["Return exactly students with zero submission records."],
                "decision_focus": ["LEFT JOIN preserves all left rows with NULLs when unmatched."],
                "reference_notes": ["Standard SQL anti-join pattern."]
            },
            "hints": [
                ("Why not INNER JOIN", "`INNER JOIN` discards students with no matching submissions."),
                ("Use LEFT JOIN", "`LEFT JOIN` keeps every student and fills unmatched `submissions` columns with `NULL`."),
                ("Filter unmatched", "Check `WHERE sub.id IS NULL` (or `NOT EXISTS`).")
            ],
        },
    },
    {
        "slug": "mean_vs_median_outliers",
        "company": "Thống kê / Data",
        "difficulty": "foundational",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "Một nhóm có 5 nhân viên với mức lương (triệu đồng) là `[10, 12, 12, 14, 200]`. Vì sao ở bài toán này nên dùng Trung vị (Median) thay cho Trung bình cộng (Mean) để mô tả mức lương phổ biến của nhóm?",
            "constraints": ["Tính hoặc ước lượng rõ Mean và Median của dãy số trên."],
            "criteria": [
                ("failure_analysis", "Chỉ ra giá trị ngoại lai (outlier) làm lệch Mean", [
                    "Số `200` là ngoại lai (outlier) kéo Mean lên `(10+12+12+14+200)/5 = 49.6`, không phản ánh đúng đa số nhóm (10–14 triệu)."
                ]),
                ("invariant_preservation", "Tính đúng Median = 12", [
                    "Median là phần tử đứng giữa sau khi sắp xếp (`12`), không bị ảnh hưởng bởi giá trị cực lớn ở hai đầu."
                ]),
                ("test_design", "Kiểm thử độ ổn định khi thay đổi outlier", [
                    "Nếu đổi `200` thành `500`, Mean tăng vọt nhưng Median vẫn là `12`."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Dữ liệu 1 chiều có chứa outlier."],
                "core_invariants": ["Median đứng ở vị trí giữa sau khi sắp xếp."],
                "decision_focus": ["So sánh độ nhạy với outlier giữa Mean và Median."],
                "reference_notes": ["Thống kê mô tả cơ bản trong phân tích dữ liệu."]
            },
            "hints": [
                ("Tính thử Mean", "Cộng cả 5 số rồi chia 5 sẽ ra gần 50 triệu, cao hơn hẳn lương của 4/5 người."),
                ("Khái niệm Median", "Trung vị (Median) là giá trị ở chính giữa dãy số đã sắp xếp."),
                ("Outlier", "Median ít bị méo bởi các giá trị ngoại lai quá lớn hoặc quá nhỏ.")
            ],
        },
        "en": {
            "prompt": "A team of 5 employees has salaries `[10, 12, 12, 14, 200]`. Why is the Median a better measure than the Mean here to represent a typical salary?",
            "constraints": ["Compute or state both Mean and Median for the list."],
            "criteria": [
                ("failure_analysis", "Explain how the outlier skews the Mean", [
                    "The outlier `200` pulls the Mean up to `49.6`, which misrepresents the majority earning 10–14."
                ]),
                ("invariant_preservation", "Compute Median = 12", [
                    "The Median is the middle sorted value (`12`), which resists extreme outliers."
                ]),
                ("test_design", "Check sensitivity to extreme values", [
                    "Changing `200` to `500` changes the Mean dramatically while the Median stays `12`."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["1D numeric dataset containing an outlier."],
                "core_invariants": ["Median equals the middle element of the sorted list."],
                "decision_focus": ["Outlier sensitivity: Mean vs Median."],
                "reference_notes": ["Descriptive statistics basics."]
            },
            "hints": [
                ("Compute Mean", "Sum divided by 5 gives 49.6, higher than 4 out of 5 salaries."),
                ("Median definition", "Median is the middle element after sorting."),
                ("Outlier resistance", "Extreme values at the tail do not shift the Median.")
            ],
        },
    },
    {
        "slug": "missing_data_handling",
        "company": "Data Processing",
        "difficulty": "foundational",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "Khi tính điểm trung bình của lớp từ danh sách `[8.0, None, 6.0, None, 10.0]` (trong đó `None` nghĩa là sinh viên vắng thi/chưa có điểm), điều gì sẽ sai nếu bạn thay `None` bằng `0` rồi chia cho 5?",
            "constraints": ["Phân biệt giá trị thiếu (`None`) với điểm `0` thực sự."],
            "criteria": [
                ("failure_analysis", "Nhận ra thay None = 0 làm kéo tụt điểm trung bình sai bản chất", [
                    "Chưa có điểm (`None`) khác với làm bài được 0 điểm; gán thành `0` sẽ chia cho 5 ra `4.8` thay vì trung bình trên 3 bạn có điểm là `8.0`."
                ]),
                ("invariant_preservation", "Lọc bỏ None hoặc đếm đúng mẫu số hợp lệ", [
                    "Chỉ lấy các phần tử `x is not None` để tính tổng và chia cho số lượng phần tử hợp lệ (`len == 3`, kết quả `8.0`)."
                ]),
                ("test_design", "Kiểm tra ca toàn bộ là None", [
                    "Nếu danh sách chỉ toàn `None`, trả về `None` (chưa đủ dữ liệu) chứ không chia cho 0."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Dữ liệu dạng list chứa float hoặc None."],
                "core_invariants": ["Không đánh đồng giá trị thiếu (missing) với số 0."],
                "decision_focus": ["Lọc giá trị hợp lệ và xử lý trường hợp mẫu số bằng 0."],
                "reference_notes": ["Làm sạch dữ liệu cơ bản trong Python."]
            },
            "hints": [
                ("Missing vs Zero", "Chưa nhập điểm (`None`) hoàn toàn khác với việc thi được `0` điểm."),
                ("Mẫu số đúng", "Chỉ tính trung bình trên 3 sinh viên thực sự có điểm: `(8 + 6 + 10) / 3 = 8.0`."),
                ("Ca biên", "Nếu cả danh sách đều là `None`, tránh lỗi `ZeroDivisionError`.")
            ],
        },
        "en": {
            "prompt": "When computing a class average from `[8.0, None, 6.0, None, 10.0]` where `None` means missing score, what goes wrong if you replace `None` with `0` and divide by 5?",
            "constraints": ["Distinguish missing values (`None`) from an actual score of `0`."],
            "criteria": [
                ("failure_analysis", "Explain distortion from treating None as 0", [
                    "Replacing missing values with `0` lowers the average to `4.8` instead of the true average `8.0` across the 3 recorded scores."
                ]),
                ("invariant_preservation", "Filter out None before averaging", [
                    "Keep only `x is not None` and divide by the count of valid scores (`3`)."
                ]),
                ("test_design", "Handle all-None input safely", [
                    "If all items are `None`, return `None` instead of dividing by zero."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Input list contains floats and/or None."],
                "core_invariants": ["Never conflate missing data with zero."],
                "decision_focus": ["Filtering None values and guarding empty denominator."],
                "reference_notes": ["Data cleaning fundamentals."]
            },
            "hints": [
                ("Missing vs 0", "An absent score (`None`) is not the same as scoring `0`."),
                ("Valid denominator", "Average only the 3 non-None scores: `(8 + 6 + 10) / 3 = 8.0`."),
                ("Empty edge case", "Guard against division by zero when no valid scores remain.")
            ],
        },
    },
    {
        "slug": "duplicate_records_dedup",
        "company": "Data Processing",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "emails = ['An@gmail.com', 'an@gmail.com', 'binh@gmail.com']",
        "vi": {
            "prompt": "Khi nhập danh sách email người dùng từ file CSV, làm sao để loại bỏ các email bị trùng nhau (kể cả khác chữ hoa/thường như `'An@gmail.com'` và `'an@gmail.com'`) mà vẫn giữ nguyên thứ tự ban đầu?",
            "constraints": ["Chuẩn hóa chữ thường và xử lý trong thời gian `O(n)`."],
            "criteria": [
                ("failure_analysis", "Nhận ra chỉ dùng set(emails) bị mất thứ tự và phân biệt hoa/thường", [
                    "`set(emails)` không giữ thứ tự và coi `'An@gmail.com'` khác `'an@gmail.com'`."
                ]),
                ("invariant_preservation", "Chuẩn hóa .strip().lower() kết hợp set seen", [
                    "Duyệt qua danh sách, chuẩn hóa `norm = e.strip().lower()`; nếu `norm not in seen` thì thêm `norm` vào `seen` và đưa vào kết quả."
                ]),
                ("test_design", "Kiểm tra ca trùng hoa/thường và khoảng trắng", [
                    "`['An@gmail.com', ' an@gmail.com ', 'binh@gmail.com']` -> giữ đúng 2 email theo thứ tự."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Danh sách chuỗi email từ CSV."],
                "core_invariants": ["Không trùng email sau khi chuẩn hóa chữ thường, giữ thứ tự xuất hiện đầu tiên."],
                "decision_focus": ["Chuẩn hóa chuỗi trước khi kiểm tra trùng bằng set."],
                "reference_notes": ["Xử lý dữ liệu văn bản cơ bản."]
            },
            "hints": [
                ("Chuẩn hóa chuỗi", "Email không phân biệt hoa/thường nên cần gọi `.strip().lower()` trước khi so sánh."),
                ("Giữ thứ tự O(n)", "Dùng một `set` tên `seen` để nhớ các email đã gặp khi duyệt `list`."),
                ("Tránh list lồng", "Không kiểm tra `not in result` trên `list` vì sẽ chậm thành `O(n^2)`.")
            ],
        },
        "en": {
            "prompt": "When importing user emails from a CSV file, how do you remove duplicates (including case differences like `'An@gmail.com'` and `'an@gmail.com'`) while preserving original order?",
            "constraints": ["Normalize casing and run in `O(n)` time."],
            "criteria": [
                ("failure_analysis", "Spot issues with plain set(emails)", [
                    "`set(emails)` loses order and treats `'An@gmail.com'` and `'an@gmail.com'` as different."
                ]),
                ("invariant_preservation", "Normalize with strip().lower() and track with a seen set", [
                    "Loop through items, compute `norm = e.strip().lower()`, and append if `norm not in seen`."
                ]),
                ("test_design", "Test casing and whitespace duplicates", [
                    "`['An@gmail.com', ' an@gmail.com ', 'binh@gmail.com']` outputs 2 unique emails in order."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["List of email strings from CSV."],
                "core_invariants": ["Unique normalized emails in first-seen order."],
                "decision_focus": ["String normalization + O(1) set lookup."],
                "reference_notes": ["Basic data deduplication in Python."]
            },
            "hints": [
                ("Normalize first", "Apply `.strip().lower()` before checking duplicates."),
                ("Preserve order in O(n)", "Use a `seen` `set` alongside your output `list`."),
                ("Avoid O(n^2)", "Do not use `if norm not in result_list` inside the loop.")
            ],
        },
    },
    {
        "slug": "pagination_limit_offset",
        "company": "Backend / SQL",
        "difficulty": "foundational",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "Trong SQL, để lấy 10 sản phẩm thuộc **trang 3** (mỗi trang 10 sản phẩm) từ bảng `products`, bạn viết `LIMIT` và `OFFSET` như thế nào? Tại sao luôn phải đi kèm `ORDER BY`?",
            "constraints": ["Tính đúng công thức `OFFSET` và giải thích vai trò của `ORDER BY`."],
            "criteria": [
                ("failure_analysis", "Giải thích lỗi thiếu ORDER BY khiến thứ tự trang bị xáo trộn", [
                    "Không có `ORDER BY`, database không đảm bảo thứ tự trả về giữa các lần truy vấn, dẫn đến lặp hoặc sót sản phẩm giữa các trang."
                ]),
                ("invariant_preservation", "Tính đúng LIMIT 10 OFFSET 20", [
                    "Công thức `offset = (page - 1) * page_size = (3 - 1) * 10 = 20`, dùng `ORDER BY id ASC LIMIT 10 OFFSET 20`."
                ]),
                ("test_design", "Kiểm thử trang 1 và trang cuối", [
                    "Trang 1 có `OFFSET 0`, trang vượt quá tổng số dòng trả về danh sách rỗng."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Bảng products có khóa chính id."],
                "core_invariants": ["Mỗi trang trả đúng tối đa 10 phần tử theo thứ tự nhất quán."],
                "decision_focus": ["Công thức offset = (page - 1) * limit và ORDER BY cố định."],
                "reference_notes": ["Phân trang cơ bản cho API backend."]
            },
            "hints": [
                ("Trang 1 bắt đầu từ đâu?", "Trang 1 bỏ qua 0 dòng (`OFFSET 0`), trang 2 bỏ qua 10 dòng, vậy trang 3 bỏ qua 20 dòng."),
                ("Thứ tự cố định", "Luôn đặt `ORDER BY id` trước `LIMIT / OFFSET` để trang sau không bị trùng hàng của trang trước."),
                ("Công thức tổng quát", "`OFFSET = (page - 1) * page_size`.")
            ],
        },
        "en": {
            "prompt": "In SQL, how do you write `LIMIT` and `OFFSET` to fetch 10 products for **page 3** (10 items per page) from `products`? Why must `ORDER BY` always be included?",
            "constraints": ["Give the `OFFSET` calculation and explain `ORDER BY`."],
            "criteria": [
                ("failure_analysis", "Explain non-deterministic order without ORDER BY", [
                    "Without `ORDER BY`, the database does not guarantee row order across queries, causing duplicates or missing items between pages."
                ]),
                ("invariant_preservation", "Compute LIMIT 10 OFFSET 20", [
                    "`offset = (3 - 1) * 10 = 20`; query uses `ORDER BY id ASC LIMIT 10 OFFSET 20`."
                ]),
                ("test_design", "Test page 1 and out-of-range page", [
                    "Page 1 uses `OFFSET 0`; a page past the end returns an empty list."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Table products has primary key id."],
                "core_invariants": ["Consistent ordering across pages with up to 10 rows per page."],
                "decision_focus": ["Offset formula and deterministic ORDER BY."],
                "reference_notes": ["Basic SQL pagination."]
            },
            "hints": [
                ("Offset math", "Page 1 skips 0, page 2 skips 10, so page 3 skips `(3 - 1) * 10 = 20`."),
                ("Deterministic order", "Always include `ORDER BY id` so rows do not shift between requests."),
                ("Boundary", "Check page 1 (`OFFSET 0`) and pages beyond total rows.")
            ],
        },
    },
    {
        "slug": "csv_encoding_utf8",
        "company": "Data / Python",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "import csv\nwith open('students.csv', 'r', encoding='utf-8-sig') as f:\n    reader = csv.DictReader(f)",
        "vi": {
            "prompt": "Khi mở một file CSV xuất từ Excel có chứa tiếng Việt bằng Python, tại sao thường gặp lỗi font chữ (hoặc lỗi `UnicodeDecodeError`) và tại sao hay dùng `encoding='utf-8-sig'`?",
            "constraints": ["Giải thích ngắn gọn về encoding và ký tự BOM."],
            "criteria": [
                ("failure_analysis", "Giải thích lỗi encoding mặc định trên Windows", [
                    "Trên Windows, `open()` mặc định dùng encoding hệ thống (như `cp1252`) nên đọc chữ tiếng Việt UTF-8 sẽ bị lỗi font hoặc `UnicodeDecodeError`."
                ]),
                ("invariant_preservation", "Tác dụng của utf-8-sig", [
                    "File CSV lưu từ Excel thường có ký tự BOM (`\\ufeff`) ở đầu file; dùng `utf-8-sig` tự động loại bỏ BOM để tên cột đầu tiên không bị dính ký tự lạ."
                ]),
                ("test_design", "Kiểm tra tên cột sau khi đọc", [
                    "Kiểm tra `reader.fieldnames[0]` là `'id'` sạch sẽ thay vì `'\\ufeffid'`."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Đọc file CSV UTF-8 trên Windows bằng Python."],
                "core_invariants": ["Đọc đúng dấu tiếng Việt và không dính BOM vào tên cột."],
                "decision_focus": ["Chỉ định encoding='utf-8-sig' khi mở file CSV."],
                "reference_notes": ["Xử lý file dữ liệu tiếng Việt trong Python."]
            },
            "hints": [
                ("Encoding mặc định", "Hàm `open()` không truyền `encoding` sẽ dùng bảng mã mặc định của Windows, không đọc được UTF-8."),
                ("BOM là gì?", "Excel hay thêm 3 byte đánh dấu (BOM) ở đầu file CSV UTF-8 khiến tên cột đầu tiên bị dính `\\ufeff`."),
                ("Cách khắc phục", "Truyền `encoding='utf-8-sig'` để Python tự bỏ BOM.")
            ],
        },
        "en": {
            "prompt": "When opening a Vietnamese CSV exported from Excel in Python, why do font/decode errors (`UnicodeDecodeError`) happen and why is `encoding='utf-8-sig'` commonly used?",
            "constraints": ["Explain default encoding and BOM concisely."],
            "criteria": [
                ("failure_analysis", "Explain default OS encoding mismatch", [
                    "Without explicit `encoding`, Python on Windows uses a legacy system codepage (like `cp1252`), failing on UTF-8 characters."
                ]),
                ("invariant_preservation", "Explain utf-8-sig BOM stripping", [
                    "Excel UTF-8 CSVs include a leading BOM (`\\ufeff`); `utf-8-sig` strips it automatically so the first column header stays clean."
                ]),
                ("test_design", "Verify clean header name", [
                    "Assert `reader.fieldnames[0] == 'id'` rather than `'\\ufeffid'`."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Reading UTF-8 CSV files in Python on Windows."],
                "core_invariants": ["Decode Unicode properly without a stray BOM character."],
                "decision_focus": ["Explicit encoding='utf-8-sig'."],
                "reference_notes": ["File I/O best practices in Python."]
            },
            "hints": [
                ("System default", "Always pass `encoding=...` to `open()` instead of relying on OS defaults."),
                ("Leading BOM", "Excel prepends `\\ufeff` to UTF-8 CSVs, corrupting the first header key in `DictReader`."),
                ("Solution", "`utf-8-sig` decodes UTF-8 and removes the BOM automatically.")
            ],
        },
    },
    {
        "slug": "api_input_validation",
        "company": "Backend / FastAPI",
        "difficulty": "foundational",
        "source_id": "source.fastapi.readme",
        "vi": {
            "prompt": "Khi viết một API đăng ký tài khoản nhận dữ liệu JSON (`email`, `age`), bạn cần kiểm tra (validate) những gì ở đầu vào và nên trả về mã HTTP status nào nếu dữ liệu sai (ví dụ `age = -5`)?",
            "constraints": ["Nêu rõ lý do không trả HTTP 200 hoặc 500 khi người dùng nhập sai."],
            "criteria": [
                ("failure_analysis", "Phân biệt lỗi người dùng (4xx) với lỗi server (500)", [
                    "Nếu không kiểm tra đầu vào mà lưu thẳng hoặc gây crash thì server trả `500 Internal Server Error`, khiến client tưởng hệ thống hỏng."
                ]),
                ("invariant_preservation", "Validate định dạng + miền giá trị và trả 400/422", [
                    "Kiểm tra `email` không rỗng/đúng định dạng, `age >= 0` (hoặc dùng Pydantic); nếu sai trả `400 Bad Request` hoặc `422 Unprocessable Entity` kèm thông báo rõ ràng."
                ]),
                ("test_design", "Kiểm thử đầu vào biên", [
                    "Test với `age = -5`, `email = ''` đều trả về `400`/`422` và không ghi vào DB."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["REST API nhận JSON payload."],
                "core_invariants": ["Dữ liệu không hợp lệ bị chặn trước khi lưu DB và trả mã 4xx."],
                "decision_focus": ["Phân biệt mã lỗi 4xx (client input) và 500 (server bug)."],
                "reference_notes": ["Chuẩn thiết kế API cơ bản với FastAPI/Pydantic."]
            },
            "hints": [
                ("Mã lỗi HTTP", "Lỗi do dữ liệu người dùng gửi sai thuộc nhóm `4xx` (như `400` hoặc `422`), không phải `500`."),
                ("Các điều kiện cần check", "Kiểm tra kiểu dữ liệu, không rỗng, và miền giá trị hợp lệ (`age >= 0`)."),
                ("Công cụ trong Python", "Trong FastAPI, Pydantic tự động validate và trả về `422` kèm chi tiết trường bị lỗi.")
            ],
        },
        "en": {
            "prompt": "When building a signup API that accepts JSON (`email`, `age`), what input checks should you perform and which HTTP status code should you return for invalid input like `age = -5`?",
            "constraints": ["Explain why returning HTTP 200 or 500 is wrong for bad client input."],
            "criteria": [
                ("failure_analysis", "Distinguish client error (4xx) from server error (500)", [
                    "Skipping validation lets bad data crash later with `500`, misleading the client into thinking the server failed."
                ]),
                ("invariant_preservation", "Validate fields and return 400/422", [
                    "Validate non-empty/valid `email` and `age >= 0` (e.g. via Pydantic); return `400` or `422` with a clear error message."
                ]),
                ("test_design", "Test invalid boundary inputs", [
                    "Send `age = -5` and `email = ''`, assert `400`/`422` and verify nothing is saved."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["JSON REST API endpoint."],
                "core_invariants": ["Invalid payloads are rejected before DB writes with a 4xx status."],
                "decision_focus": ["HTTP 4xx vs 500 semantics and boundary validation."],
                "reference_notes": ["FastAPI/Pydantic input validation basics."]
            },
            "hints": [
                ("HTTP status groups", "Client input errors use `4xx` (`400 Bad Request` or `422`), never `500`."),
                ("What to validate", "Check types, required non-empty strings, and numeric bounds (`age >= 0`)."),
                ("FastAPI helper", "Pydantic models automatically validate types/constraints and return `422`.")
            ],
        },
    },
    {
        "slug": "percentage_growth_zero_div",
        "company": "Toán / Thống kê",
        "difficulty": "foundational",
        "source_id": "source.system_design_primer",
        "code": "def growth_rate(prev: float, curr: float) -> float | None:\n    if prev == 0:\n        return None\n    return (curr - prev) / prev * 100",
        "vi": {
            "prompt": "Viết hoặc giải thích cách tính phần trăm tăng trưởng doanh thu từ tháng trước (`prev`) sang tháng này (`curr`). Cần xử lý trường hợp đặc biệt nào khi `prev = 0`?",
            "constraints": ["Xử lý chia cho 0 và tính đúng chiều tăng/giảm."],
            "criteria": [
                ("failure_analysis", "Nhận ra lỗi chia cho 0 khi prev == 0", [
                    "Nếu `prev == 0`, phép chia `(curr - prev) / prev` gây lỗi `ZeroDivisionError`."
                ]),
                ("invariant_preservation", "Áp dụng đúng công thức và trả về None khi prev == 0", [
                    "Công thức `(curr - prev) / prev * 100`; khi `prev == 0` cần trả về `None` (không xác định phần trăm tăng trưởng) thay vì gán bừa `0%`."
                ]),
                ("test_design", "Kiểm thử tăng, giảm và prev = 0", [
                    "`growth_rate(100, 150) == 50.0`, `growth_rate(100, 80) == -20.0`, `growth_rate(0, 50) is None`."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Doanh thu tháng trước và tháng này là số không âm."],
                "core_invariants": ["Không chia cho 0; phần trăm âm thể hiện giảm."],
                "decision_focus": ["Công thức tăng trưởng và phân biệt không xác định với 0%."],
                "reference_notes": ["Toán phần trăm cơ bản trong báo cáo dữ liệu."]
            },
            "hints": [
                ("Công thức phần trăm", "Lấy `(mới - cũ) / cũ * 100`."),
                ("Trường hợp cũ = 0", "Tháng trước bằng 0 thì phép chia không xác định — không nên trả `0%` vì dễ gây hiểu nhầm là không tăng trưởng."),
                ("Kiểm tra 3 ca", "Test tăng (`100 -> 150`), giảm (`100 -> 80`), và `prev = 0`.")
            ],
        },
        "en": {
            "prompt": "Explain how to calculate the percentage revenue growth from last month (`prev`) to this month (`curr`). What special case happens when `prev = 0`?",
            "constraints": ["Handle division by zero and both positive/negative growth."],
            "criteria": [
                ("failure_analysis", "Identify division by zero when prev == 0", [
                    "Dividing `(curr - prev) / prev` raises `ZeroDivisionError` when `prev == 0`."
                ]),
                ("invariant_preservation", "Use correct formula and guard prev == 0", [
                    "Use `(curr - prev) / prev * 100`; return `None` when `prev == 0` rather than falsely reporting `0%`."
                ]),
                ("test_design", "Test increase, decrease, and zero baseline", [
                    "`growth_rate(100, 150) == 50.0`, `growth_rate(100, 80) == -20.0`, `growth_rate(0, 50) is None`."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Non-negative monthly revenue figures."],
                "core_invariants": ["Never divide by zero; negative percentage indicates decline."],
                "decision_focus": ["Growth formula and missing/undefined baseline handling."],
                "reference_notes": ["Basic percentage math for analytics."]
            },
            "hints": [
                ("Formula", "`(curr - prev) / prev * 100`."),
                ("Zero baseline", "When `prev == 0`, growth percentage is undefined (`None`), not `0%`."),
                ("Test cases", "Check positive growth, negative growth, and `prev == 0`.")
            ],
        },
    },
    {
        "slug": "cache_dictionary_lookup",
        "company": "DSA / Backend",
        "difficulty": "applied",
        "source_id": "source.system_design_primer",
        "code": "cache: dict[int, int] = {}\ndef fib(n: int) -> int:\n    if n <= 1:\n        return n\n    if n not in cache:\n        cache[n] = fib(n - 1) + fib(n - 2)\n    return cache[n]",
        "vi": {
            "prompt": "Việc dùng `cache` (kiểu `dict`) trong hàm `fib(n)` bên dưới giúp giảm độ phức tạp thời gian từ bao nhiêu xuống bao nhiêu? Cách lưu tạm kết quả này gọi là gì?",
            "constraints": ["So sánh trước và sau khi dùng `cache`."],
            "criteria": [
                ("failure_analysis", "Nhận ra đệ quy thuần tính lặp lại cùng bài toán con", [
                    "Không có cache, `fib(n)` tính đi tính lại các giá trị như `fib(3)` rất nhiều lần, tốn thời gian hàm mũ `O(2^n)`."
                ]),
                ("invariant_preservation", "Giải thích Memoization giảm xuống O(n)", [
                    "Kỹ thuật này là Memoization (nhớ kết quả); mỗi giá trị từ `0` đến `n` chỉ tính đúng 1 lần nên thời gian giảm xuống `O(n)`."
                ]),
                ("test_design", "Kiểm thử với n nhỏ và n lớn", [
                    "`fib(0) == 0`, `fib(1) == 1`, `fib(50)` chạy tức thì thay vì treo máy."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Đầu vào là số nguyên n >= 0."],
                "core_invariants": ["Mỗi fib(k) chỉ được tính và lưu một lần."],
                "decision_focus": ["Đánh đổi bộ nhớ O(n) để giảm thời gian từ O(2^n) xuống O(n)."],
                "reference_notes": ["Memoization / Dynamic Programming cơ bản."]
            },
            "hints": [
                ("Nhược điểm đệ quy thuần", "Tính `fib(5)` phải tính `fib(3)` 2 lần, tính `fib(2)` 3 lần — cây đệ quy phình theo cấp số nhân `O(2^n)`."),
                ("Tên kỹ thuật", "Lưu kết quả đã tính vào `dict` để dùng lại gọi là **Memoization** (hoặc caching)."),
                ("Độ phức tạp mới", "Mỗi số `k <= n` chỉ tính 1 lần, nên thời gian chỉ còn `O(n)`.")
            ],
        },
        "en": {
            "prompt": "How does using the `cache` dictionary in `fib(n)` reduce time complexity from exponential to linear? What is this caching technique called?",
            "constraints": ["Compare complexity before and after adding `cache`."],
            "criteria": [
                ("failure_analysis", "Identify repeated subproblems in naive recursion", [
                    "Without caching, `fib(n)` recomputes the same subproblems repeatedly, taking `O(2^n)` time."
                ]),
                ("invariant_preservation", "Explain Memoization achieving O(n) time", [
                    "This technique is Memoization; each `k` from `0` to `n` is computed once, reducing time to `O(n)`."
                ]),
                ("test_design", "Test base cases and larger n", [
                    "`fib(0) == 0`, `fib(1) == 1`, and `fib(50)` finishes immediately."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Non-negative integer input n >= 0."],
                "core_invariants": ["Each fib(k) is computed at most once."],
                "decision_focus": ["Trading O(n) memory to reduce O(2^n) time to O(n)."],
                "reference_notes": ["Basic memoization / dynamic programming."]
            },
            "hints": [
                ("Repeated work", "Naive `fib(5)` computes `fib(3)` twice and `fib(2)` three times (`O(2^n)`)."),
                ("Technique name", "Storing computed subproblem results in a `dict` is called **Memoization**."),
                ("New complexity", "Each value `0..n` is calculated once -> `O(n)` time and `O(n)` space.")
            ],
        },
    },
]
