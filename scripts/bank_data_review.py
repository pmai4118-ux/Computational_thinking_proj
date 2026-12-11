"""10 concise bilingual (VI + EN) Python code-review topics for Intern/Fresher."""

AI_REVIEW_TOPICS = [
    {
        "slug": "mutable_default_list",
        "company": "Python Core",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def add_item(item: str, bucket: list[str] = []) -> list[str]:\n    bucket.append(item)\n    return bucket",
        "vi": {
            "prompt": "Đoạn code bên dưới có lỗi gì khi gọi `add_item('a')` rồi gọi tiếp `add_item('b')`? Hãy nêu cách sửa đúng chuẩn Python.",
            "constraints": ["Giải thích ngắn gọn lý do và giữ nguyên hành vi mặc định tạo list mới mỗi lần gọi."],
            "criteria": [
                ("failure_analysis", "Nhận ra list mặc định bị dùng chung giữa các lần gọi", [
                    "Giá trị mặc định `[]` chỉ được tạo đúng 1 lần lúc định nghĩa hàm, nên lần gọi thứ hai `add_item('b')` sẽ trả về `['a', 'b']` thay vì `['b']`."
                ]),
                ("contract_preservation", "Sửa bằng bucket: list[str] | None = None", [
                    "Đặt mặc định `bucket=None` và viết `if bucket is None: bucket = []` bên trong thân hàm."
                ]),
                ("test_design", "Kiểm thử 2 lần gọi độc lập", [
                    "`assert add_item('a') == ['a']` và `assert add_item('b') == ['b']`."
                ]),
            ],
            "hints": [
                ("Thời điểm tạo mặc định", "Python tạo đối tượng mặc định một lần lúc `def`, không phải mỗi lần gọi hàm."),
                ("Cách sửa chuẩn", "Dùng `None` làm giá trị mặc định rồi khởi tạo `[]` bên trong hàm."),
                ("Kiểm thử", "Gọi hàm 2 lần liên tiếp không truyền `bucket` và kiểm tra kết quả tách biệt.")
            ],
        },
        "en": {
            "prompt": "What bug occurs when calling `add_item('a')` and then `add_item('b')` in the code below? How should you fix it?",
            "constraints": ["Preserve the behavior of creating a fresh list when `bucket` is omitted."],
            "criteria": [
                ("failure_analysis", "Identify shared mutable default argument", [
                    "Default `[]` is created once at function definition time, so `add_item('b')` returns `['a', 'b']` instead of `['b']`."
                ]),
                ("contract_preservation", "Fix with None sentinel", [
                    "Use `bucket: list[str] | None = None` and `if bucket is None: bucket = []` inside the function."
                ]),
                ("test_design", "Test two consecutive calls", [
                    "`assert add_item('a') == ['a']` and `assert add_item('b') == ['b']`."
                ]),
            ],
            "hints": [
                ("Evaluation time", "Default argument expressions run once when `def` executes."),
                ("Standard fix", "Default to `None` and create a new `[]` inside the function body."),
                ("Test", "Call twice without `bucket` and verify independent lists.")
            ],
        },
    },
    {
        "slug": "loop_modify_list",
        "company": "Python / DSA",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def remove_evens(nums: list[int]) -> list[int]:\n    for x in nums:\n        if x % 2 == 0:\n            nums.remove(x)\n    return nums",
        "vi": {
            "prompt": "Tại sao khi gọi `remove_evens([2, 4, 5])`, kết quả lại trả về `[4, 5]` thay vì `[5]`? Hãy nêu cách sửa an toàn.",
            "constraints": ["Giải thích nguyên nhân bỏ sót phần tử khi vừa duyệt vừa xóa."],
            "criteria": [
                ("failure_analysis", "Giải thích lỗi dịch chỉ số khi xóa trực tiếp trong vòng for", [
                    "Khi xóa `2` ở chỉ số `0`, số `4` bị dồn lên chỉ số `0`, nhưng vòng `for` lại bước tiếp sang chỉ số `1` (`5`), làm bỏ sót số `4`."
                ]),
                ("contract_preservation", "Sửa bằng list comprehension hoặc tạo list mới", [
                    "Dùng `[x for x in nums if x % 2 != 0]` (hoặc cập nhật `nums[:] = ...` nếu cần sửa in-place)."
                ]),
                ("test_design", "Kiểm thử hai số chẵn đứng cạnh nhau", [
                    "`remove_evens([2, 4, 5]) == [5]` và `remove_evens([2, 4]) == []`."
                ]),
            ],
            "hints": [
                ("Dịch chỉ số", "Xóa phần tử khỏi `list` làm các phần tử phía sau bị tụt chỉ số về trước 1 ô."),
                ("Cách viết an toàn", "Không sửa cấu trúc đang duyệt; dùng list comprehension `[x for x in nums if x % 2 != 0]`."),
                ("Test ca dễ sai", "Luôn test trường hợp 2 số chẵn nằm liên tiếp như `[2, 4, 5]`.")
            ],
        },
        "en": {
            "prompt": "Why does `remove_evens([2, 4, 5])` return `[4, 5]` instead of `[5]`? How should you fix it safely?",
            "constraints": ["Explain why elements are skipped when mutating a list during iteration."],
            "criteria": [
                ("failure_analysis", "Explain index shifting during iteration", [
                    "Removing `2` at index `0` shifts `4` into index `0`, while the iterator advances to index `1` (`5`), skipping `4`."
                ]),
                ("contract_preservation", "Fix with list comprehension", [
                    "Return `[x for x in nums if x % 2 != 0]` (or assign `nums[:] = ...` for in-place update)."
                ]),
                ("test_design", "Test adjacent even numbers", [
                    "`remove_evens([2, 4, 5]) == [5]` and `remove_evens([2, 4]) == []`."
                ]),
            ],
            "hints": [
                ("Shifting indices", "Removing from a `list` shifts subsequent items left while the loop index moves forward."),
                ("Safe fix", "Build a filtered list with `[x for x in nums if x % 2 != 0]`."),
                ("Test case", "Test consecutive evens like `[2, 4, 5]`.")
            ],
        },
    },
    {
        "slug": "float_equality_math",
        "company": "Toán / Python",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def is_exact_discount(a: float, b: float, total: float) -> bool:\n    return (a + b) == total\n# is_exact_discount(0.1, 0.2, 0.3) -> False",
        "vi": {
            "prompt": "Vì sao `is_exact_discount(0.1, 0.2, 0.3)` lại trả về `False` trong Python? Hãy nêu cách so sánh số thực `float` (hoặc tính tiền) an toàn.",
            "constraints": ["Nêu ngắn gọn nguyên nhân sai số nhị phân và cách khắc phục."],
            "criteria": [
                ("failure_analysis", "Giải thích sai số biểu diễn nhị phân IEEE 754", [
                    "Số `0.1` và `0.2` không biểu diễn chính xác tuyệt đối trong hệ nhị phân (`0.1 + 0.2 == 0.30000000000000004`), nên `==` trả `False`."
                ]),
                ("contract_preservation", "Sửa bằng math.isclose() hoặc Decimal/int", [
                    "Dùng `math.isclose(a + b, total)` cho số thực, hoặc dùng `Decimal` / số nguyên (đồng/cents) khi tính tiền."
                ]),
                ("test_design", "Kiểm thử với 0.1 + 0.2 và 0.3", [
                    "`math.isclose(0.1 + 0.2, 0.3)` trả về `True`."
                ]),
            ],
            "hints": [
                ("Số thực nhị phân", "Máy tính lưu `float` ở hệ cơ số 2 nên nhiều số thập phân đơn giản như `0.1` bị làm tròn nhỏ."),
                ("So sánh gần đúng", "Dùng `math.isclose(a + b, total)` thay cho `==`."),
                ("Với tiền tệ", "Khi tính tiền bạc chính xác, dùng `decimal.Decimal` hoặc đơn vị nguyên.")
            ],
        },
        "en": {
            "prompt": "Why does `is_exact_discount(0.1, 0.2, 0.3)` return `False` in Python? How should you compare floats (or handle money) safely?",
            "constraints": ["Explain binary floating-point precision and a safe fix."],
            "criteria": [
                ("failure_analysis", "Explain IEEE 754 binary representation error", [
                    "`0.1` and `0.2` cannot be represented exactly in binary (`0.1 + 0.2 == 0.30000000000000004`), making `==` return `False`."
                ]),
                ("contract_preservation", "Fix with math.isclose() or Decimal/int", [
                    "Use `math.isclose(a + b, total)` for floats, or `Decimal` / integer cents for money."
                ]),
                ("test_design", "Verify with 0.1 + 0.2 vs 0.3", [
                    "Assert `math.isclose(0.1 + 0.2, 0.3)` is `True`."
                ]),
            ],
            "hints": [
                ("Binary rounding", "Base-2 floating point cannot represent `0.1` or `0.2` with infinite precision."),
                ("Tolerance check", "Use `math.isclose()` instead of `==` for floats."),
                ("Money", "Use `decimal.Decimal` or integer cents for financial math.")
            ],
        },
    },
    {
        "slug": "division_by_zero_stats",
        "company": "Thống kê / Python",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def average_score(scores: list[float]) -> float:\n    return sum(scores) / len(scores)",
        "vi": {
            "prompt": "Hàm `average_score` bên dưới có thể bị lỗi crash ở trường hợp biên nào? Bạn nên sửa kiểu trả về và xử lý trường hợp đó ra sao?",
            "constraints": ["Xét đầu vào là danh sách rỗng `[]`."],
            "criteria": [
                ("failure_analysis", "Phát hiện lỗi ZeroDivisionError khi scores rỗng", [
                    "Khi `scores = []`, `len(scores)` bằng `0` nên phép chia gây crash `ZeroDivisionError`."
                ]),
                ("contract_preservation", "Kiểm tra rỗng và trả về None (hoặc raise ValueError)", [
                    "Kiểm tra `if not scores: return None` (đổi kiểu trả về `float | None`) để phân biệt chưa có dữ liệu với điểm trung bình `0.0`."
                ]),
                ("test_design", "Kiểm thử danh sách rỗng và danh sách có số 0", [
                    "`average_score([]) is None` và `average_score([0.0, 0.0]) == 0.0`."
                ]),
            ],
            "hints": [
                ("Ca biên đầu vào", "Điều gì xảy ra nếu danh sách `scores` không có phần tử nào (`[]`)?"),
                ("Không gán bừa 0.0", "Nếu trả về `0.0` cho danh sách rỗng sẽ dễ nhầm với sinh viên đạt 0 điểm."),
                ("Kiểm thử", "Test riêng `[] -> None` và `[0.0] -> 0.0`.")
            ],
        },
        "en": {
            "prompt": "On which edge case does `average_score` crash below? How should you handle that case and update the return behavior?",
            "constraints": ["Consider an empty list `[]`."],
            "criteria": [
                ("failure_analysis", "Identify ZeroDivisionError on empty input", [
                    "When `scores == []`, `len(scores) == 0` raises `ZeroDivisionError`."
                ]),
                ("contract_preservation", "Guard empty list and return None", [
                    "Check `if not scores: return None` (`float | None`) instead of returning `0.0` so missing data stays distinct from a zero average."
                ]),
                ("test_design", "Test empty list vs all-zero scores", [
                    "`average_score([]) is None` and `average_score([0.0, 0.0]) == 0.0`."
                ]),
            ],
            "hints": [
                ("Empty input", "What happens when `scores` is `[]`?"),
                ("Missing vs zero", "Returning `None` avoids confusing no data with an average of `0.0`."),
                ("Tests", "Test both `[]` and `[0.0]`.")
            ],
        },
    },
    {
        "slug": "oop_shared_class_list",
        "company": "OOP / Python",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class Student:\n    courses: list[str] = []\n    def __init__(self, name: str):\n        self.name = name\n    def enroll(self, course: str):\n        self.courses.append(course)",
        "vi": {
            "prompt": "Chỉ ra lỗi OOP trong class `Student` bên dưới khi tạo `s1 = Student('An')`, `s2 = Student('Binh')` rồi gọi `s1.enroll('Python')`. Sửa lại cho đúng.",
            "constraints": ["Mỗi đối tượng `Student` phải có danh sách môn học riêng."],
            "criteria": [
                ("failure_analysis", "Phát hiện courses là biến lớp dùng chung", [
                    "`courses = []` khai báo ở cấp class nên `s1` và `s2` dùng chung 1 list; `s1.enroll('Python')` khiến `s2.courses` cũng có `'Python'`."
                ]),
                ("contract_preservation", "Chuyển self.courses = [] vào trong __init__", [
                    "Khởi tạo `self.courses: list[str] = []` bên trong `__init__` để mỗi sinh viên có một danh sách riêng."
                ]),
                ("test_design", "Kiểm thử 2 sinh viên độc lập", [
                    "Sau `s1.enroll('Python')`, khẳng định `s1.courses == ['Python']` và `s2.courses == []`."
                ]),
            ],
            "hints": [
                ("Class attribute vs Instance attribute", "Biến `courses = []` nằm ngoài `__init__` được chia sẻ cho mọi `Student`."),
                ("Cách sửa", "Đưa `self.courses = []` vào trong hàm `__init__`."),
                ("Kiểm chứng", "Kiểm tra `s2.courses` vẫn rỗng sau khi `s1.enroll(...)`.")
            ],
        },
        "en": {
            "prompt": "Find the OOP bug in `Student` when running `s1 = Student('An')`, `s2 = Student('Binh')`, and `s1.enroll('Python')`. How do you fix it?",
            "constraints": ["Each `Student` instance must own an independent course list."],
            "criteria": [
                ("failure_analysis", "Identify shared mutable class attribute", [
                    "`courses = []` is a class attribute shared by all instances, so `s1.enroll('Python')` mutates `s2.courses` too."
                ]),
                ("contract_preservation", "Move self.courses = [] into __init__", [
                    "Initialize `self.courses: list[str] = []` inside `__init__`."
                ]),
                ("test_design", "Verify instance isolation", [
                    "After `s1.enroll('Python')`, assert `s1.courses == ['Python']` and `s2.courses == []`."
                ]),
            ],
            "hints": [
                ("Shared list", "`courses = []` at class scope is shared across all `Student` objects."),
                ("Fix", "Assign `self.courses = []` inside `__init__`."),
                ("Test", "Assert `s2.courses == []` after enrolling `s1`.")
            ],
        },
    },
    {
        "slug": "sql_string_format_injection",
        "company": "SQL / Security",
        "difficulty": "foundational",
        "source_id": "source.owasp.query_parameterization",
        "code": "def find_user(cursor, username: str):\n    sql = f\"SELECT id, email FROM users WHERE username = '{username}'\"\n    return cursor.execute(sql).fetchone()",
        "vi": {
            "prompt": "Hàm `find_user` bên dưới mắc lỗ hổng bảo mật gì khi nối trực tiếp `username` vào chuỗi SQL? Nêu cách viết lại an toàn.",
            "constraints": ["Dùng truy vấn tham số hóa (parameterized query)."],
            "criteria": [
                ("failure_analysis", "Chỉ ra lỗ hổng SQL Injection", [
                    "Nối f-string cho phép kẻ tấn công nhập chuỗi như `' OR '1'='1` để thay đổi cấu trúc câu lệnh SQL."
                ]),
                ("contract_preservation", "Dùng placeholder ? hoặc %s", [
                    "Viết `cursor.execute('SELECT id, email FROM users WHERE username = ?', (username,))` để tách dữ liệu khỏi mã SQL."
                ]),
                ("test_design", "Kiểm thử với chuỗi chứa dấu nháy đơn", [
                    "Truyền `username = \"' OR '1'='1\"` không trả về user trái phép và không gây lỗi cú pháp SQL."
                ]),
            ],
            "hints": [
                ("Tên lỗ hổng", "Ghép chuỗi trực tiếp vào câu SQL gây ra **SQL Injection**."),
                ("Cách sửa chuẩn", "Truyền tham số dạng tuple `(username,)` vào `cursor.execute(..., params)` thay vì nối chuỗi."),
                ("Kiểm thử", "Thử truyền chuỗi có dấu nháy đơn `'` để xác nhận truy vấn không bị phá vỡ.")
            ],
        },
        "en": {
            "prompt": "What security vulnerability does `find_user` have when interpolating `username` into the SQL string? How should you rewrite it safely?",
            "constraints": ["Use a parameterized query."],
            "criteria": [
                ("failure_analysis", "Identify SQL Injection risk", [
                    "f-string interpolation lets an attacker supply `' OR '1'='1` and alter the SQL query logic."
                ]),
                ("contract_preservation", "Use parameterized placeholders", [
                    "Use `cursor.execute('SELECT id, email FROM users WHERE username = ?', (username,))` so input is bound as data."
                ]),
                ("test_design", "Test payload with single quotes", [
                    "Passing `\"' OR '1'='1\"` returns no unauthorized rows and raises no SQL syntax error."
                ]),
            ],
            "hints": [
                ("Vulnerability", "Building SQL via string formatting allows **SQL Injection**."),
                ("Safe pattern", "Pass `(username,)` as a query parameter tuple to `cursor.execute`."),
                ("Test", "Verify payloads containing `'` are treated strictly as literal text.")
            ],
        },
    },
    {
        "slug": "off_by_one_binary_search",
        "company": "DSA / Search",
        "difficulty": "applied",
        "source_id": "source.thealgorithms.python.bisect_left",
        "code": "def search(nums: list[int], target: int) -> int:\n    left, right = 0, len(nums) - 1\n    while left <= right:\n        mid = (left + right) // 2\n        if nums[mid] == target:\n            return mid\n        elif nums[mid] < target:\n            left = mid\n        else:\n            right = mid\n    return -1",
        "vi": {
            "prompt": "Đoạn code tìm kiếm nhị phân bên dưới có thể bị **lặp vô tận (infinite loop)**. Hãy chỉ ra nguyên nhân và cách sửa đúng.",
            "constraints": ["Xét khi mảng chỉ còn 1–2 phần tử hoặc `target` không tồn tại."],
            "criteria": [
                ("failure_analysis", "Phát hiện lỗi không bỏ qua mid khi cập nhật left/right", [
                    "Khi gán `left = mid` hoặc `right = mid` mà điều kiện lặp là `left <= right`, lúc `left == right` (hoặc `right == left + 1`) thì `mid` không đổi và vòng lặp chạy mãi."
                ]),
                ("contract_preservation", "Sửa thành left = mid + 1 và right = mid - 1", [
                    "Vì đã kiểm tra `nums[mid] != target`, phải loại `mid` khỏi khoảng tìm kiếm bằng `left = mid + 1` và `right = mid - 1`."
                ]),
                ("test_design", "Kiểm thử phần tử không tồn tại", [
                    "`search([1, 3], 2) == -1` và `search([1], 0) == -1` kết thúc ngay."
                ]),
            ],
            "hints": [
                ("Chú ý 2 dòng cập nhật", "Xem lại `left = mid` và `right = mid` khi `left == right`."),
                ("Loại trừ mid", "`nums[mid]` đã kiểm tra khác `target` rồi, nên không cần giữ `mid` trong khoảng mới."),
                ("Test ca treo", "Thử chạy tay với `nums = [1], target = 2`.")
            ],
        },
        "en": {
            "prompt": "The binary search implementation below can enter an **infinite loop**. Identify why and show how to fix it.",
            "constraints": ["Trace with 1–2 elements or a missing `target`."],
            "criteria": [
                ("failure_analysis", "Identify missing +1 / -1 on left and right updates", [
                    "Using `left = mid` and `right = mid` with `while left <= right` stalls when `left == right` (or `right == left + 1`)."
                ]),
                ("contract_preservation", "Update to left = mid + 1 and right = mid - 1", [
                    "Since `nums[mid] != target` was already checked, exclude `mid` with `left = mid + 1` and `right = mid - 1`."
                ]),
                ("test_design", "Test missing targets", [
                    "`search([1, 3], 2) == -1` and `search([1], 0) == -1` terminate cleanly."
                ]),
            ],
            "hints": [
                ("Stuck bounds", "Trace `nums = [1], target = 2`: `mid = 0`, `left = 0`, loop repeats forever."),
                ("Exclude mid", "Update `left = mid + 1` and `right = mid - 1`."),
                ("Test", "Verify missing targets on 1-element and 2-element lists.")
            ],
        },
    },
    {
        "slug": "file_open_without_with",
        "company": "Python / Data",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def load_lines(path: str) -> list[str]:\n    f = open(path, 'r', encoding='utf-8')\n    lines = f.readlines()\n    f.close()\n    return lines",
        "vi": {
            "prompt": "Cách mở file trong hàm `load_lines` bên dưới có nhược điểm gì nếu xảy ra lỗi giữa chừng? Nên viết lại bằng cú pháp nào của Python?",
            "constraints": ["Sử dụng context manager (`with`)."],
            "criteria": [
                ("failure_analysis", "Nhận ra f.close() bị bỏ qua nếu có exception", [
                    "Nếu `f.readlines()` gặp lỗi (ví dụ lỗi encoding), dòng `f.close()` không bao giờ chạy, gây rò rỉ file descriptor."
                ]),
                ("contract_preservation", "Dùng with open(...) as f:", [
                    "Dùng `with open(path, 'r', encoding='utf-8') as f: return f.readlines()` để Python tự động đóng file ngay cả khi có lỗi."
                ]),
                ("test_design", "Kiểm thử đóng file khi lỗi", [
                    "Sau khi gặp exception bên trong khối `with`, file vẫn ở trạng thái `f.closed is True`."
                ]),
            ],
            "hints": [
                ("Chuyện gì xảy ra khi lỗi?", "Nếu dòng ở giữa ném exception, hàm thoát ra trước khi kịp gọi `f.close()`."),
                ("Context manager", "Từ khóa `with` đảm bảo đóng file tự động khi thoát khỏi khối lệnh."),
                ("Kiểm tra", "Thuộc tính `f.closed` luôn là `True` sau khi ra khỏi `with`.")
            ],
        },
        "en": {
            "prompt": "What is the risk in `load_lines` if an error occurs while reading the file? Which Python construct should replace it?",
            "constraints": ["Use a `with` context manager."],
            "criteria": [
                ("failure_analysis", "Identify leaked file handle on exception", [
                    "If `f.readlines()` raises an exception, `f.close()` is skipped, leaking the open file descriptor."
                ]),
                ("contract_preservation", "Use with open(...) as f", [
                    "Wrap with `with open(path, 'r', encoding='utf-8') as f:` so Python closes the file automatically even on error."
                ]),
                ("test_design", "Verify file closes on exception", [
                    "Confirm `f.closed` is `True` even if reading raises an exception."
                ]),
            ],
            "hints": [
                ("Skipped close", "An exception before `f.close()` leaves the file open."),
                ("Context manager", "`with open(...) as f:` guarantees cleanup on exit."),
                ("Check", "Verify `f.closed is True` after an error.")
            ],
        },
    },
    {
        "slug": "bare_except_hiding_bug",
        "company": "Python Core",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def parse_int(text: str) -> int:\n    try:\n        return int(text)\n    except:\n        return 0",
        "vi": {
            "prompt": "Vì sao không nên dùng `except:` trần (bare except) như trong hàm `parse_int` bên dưới? Hãy chỉ ra cách bắt lỗi đúng hơn.",
            "constraints": ["Bắt đúng loại exception mong muốn."],
            "criteria": [
                ("failure_analysis", "Giải thích except trần nuốt cả lỗi hệ thống và bug code", [
                    "`except:` bắt cả `KeyboardInterrupt` (Ctrl+C), `MemoryError` và che giấu các lỗi lập trình như `TypeError`/`NameError`."
                ]),
                ("contract_preservation", "Bắt đúng ValueError (hoặc (ValueError, TypeError))", [
                    "Chỉ bắt `except ValueError:` (hoặc trả `None` nếu không phải số hợp lệ) để các lỗi bất ngờ vẫn nổi lên."
                ]),
                ("test_design", "Kiểm thử chuỗi sai định dạng", [
                    "`parse_int('abc')` xử lý gọn, còn lỗi lập trình khác không bị nuốt."
                ]),
            ],
            "hints": [
                ("except trần quá rộng", "`except:` bắt mọi ngoại lệ kể cả `SystemExit` và `KeyboardInterrupt`."),
                ("Bắt đúng lỗi", "`int('abc')` ném ra `ValueError`, chỉ cần viết `except ValueError:`."),
                ("Gợi ý giá trị trả về", "Nên cân nhắc trả `None` thay vì `0` nếu `0` có thể trùng với dữ liệu hợp lệ.")
            ],
        },
        "en": {
            "prompt": "Why should you avoid a bare `except:` clause like in `parse_int` below? How should it be rewritten?",
            "constraints": ["Catch only the expected exception type."],
            "criteria": [
                ("failure_analysis", "Explain why bare except is dangerous", [
                    "A bare `except:` catches `KeyboardInterrupt`, `SystemExit`, and hides unrelated bugs such as `NameError` or `TypeError`."
                ]),
                ("contract_preservation", "Catch ValueError specifically", [
                    "Replace with `except ValueError:` (and consider returning `None` instead of `0` on invalid strings)."
                ]),
                ("test_design", "Test invalid string vs unexpected error", [
                    "`parse_int('abc')` is handled, while unexpected errors still propagate."
                ]),
            ],
            "hints": [
                ("Too broad", "`except:` catches system signals like Ctrl+C (`KeyboardInterrupt`)."),
                ("Specific exception", "`int('abc')` raises `ValueError`, so use `except ValueError:`."),
                ("Clarity", "Only catch exceptions you know how to handle.")
            ],
        },
    },
    {
        "slug": "list_in_loop_o_n2",
        "company": "DSA / Performance",
        "difficulty": "applied",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def find_common(a: list[int], b: list[int]) -> list[int]:\n    common = []\n    for x in a:\n        if x in b and x not in common:\n            common.append(x)\n    return common",
        "vi": {
            "prompt": "Hàm `find_common` tìm phần tử chung của 2 danh sách bên dưới đang có độ phức tạp thời gian là bao nhiêu? Hãy chỉ ra cách tối ưu xuống `O(n + m)`.",
            "constraints": ["Dùng cấu trúc dữ liệu thích hợp trong Python."],
            "criteria": [
                ("failure_analysis", "Nhận ra phép toán `in` trên list làm độ phức tạp thành O(n * m)", [
                    "Mỗi lần chạy `x in b` và `x not in common` trên `list` mất `O(m)` / `O(n)`, nên cả vòng lặp thành `O(n * m)` (tức `O(n^2)` khi hai mảng dài bằng nhau)."
                ]),
                ("contract_preservation", "Dùng set để đưa về O(n + m)", [
                    "Chuyển `b_set = set(b)` và dùng `seen = set()` (hoặc `list(set(a) & set(b))`), giúp tra cứu `O(1)` và tổng thời gian là `O(n + m)`."
                ]),
                ("test_design", "Kiểm thử không trùng lặp và mảng lớn", [
                    "`find_common([1, 2, 2, 3], [2, 3, 4])` trả về `[2, 3]` không bị lặp số `2`."
                ]),
            ],
            "hints": [
                ("Chi phí của `x in list`", "Kiểm tra `x in b` bên trong vòng `for x in a` chính là 2 vòng lặp lồng nhau."),
                ("Dùng set", "Chuyển `b` thành `set(b)` mất `O(m)`, sau đó mỗi lần kiểm tra `x in b_set` chỉ mất `O(1)`."),
                ("Độ phức tạp mới", "Giảm từ `O(n * m)` xuống `O(n + m)`.")
            ],
        },
        "en": {
            "prompt": "What is the time complexity of `find_common` below? How can you optimize it down to `O(n + m)`?",
            "constraints": ["Use an appropriate Python data structure."],
            "criteria": [
                ("failure_analysis", "Identify O(n * m) from `in` on lists", [
                    "`x in b` and `x not in common` perform linear `list` scans inside the loop, giving `O(n * m)` time (`O(n^2)` if equal length)."
                ]),
                ("contract_preservation", "Use set lookup for O(n + m)", [
                    "Convert `b_set = set(b)` and track `seen = set()` (or `list(set(a) & set(b))`) for `O(1)` lookups and `O(n + m)` total time."
                ]),
                ("test_design", "Test duplicates and large inputs", [
                    "`find_common([1, 2, 2, 3], [2, 3, 4])` returns `[2, 3]` without duplicate `2`."
                ]),
            ],
            "hints": [
                ("Hidden nested loop", "`x in list` scans the list linearly on every iteration."),
                ("Hash lookup", "Converting `b` to `set(b)` makes membership checks `O(1)`."),
                ("New complexity", "`O(n + m)` time and space.")
            ],
        },
    },
]
