"""10 concise bilingual (VI + EN) Python OOP & fundamentals topics for Intern/Fresher."""

PROGRAMMING_TOPICS = [
    {
        "slug": "is_vs_equals",
        "version": 2,
        "company": "Python Core",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "a = [1, 2, 3]\nb = [1, 2, 3]\nprint(a == b)\nprint(a is b)",
        "vi": {
            "prompt": "Trong Python, toán tử `==` và `is` khác nhau như thế nào? Đoạn code bên dưới sẽ in ra gì?",
            "constraints": ["Giải thích ngắn gọn dựa trên giá trị và địa chỉ ô nhớ."],
            "criteria": [
                ("behavior_explanation", "Phân biệt giá trị (==) và định danh đối tượng (is)", [
                    "`==` so sánh giá trị bên trong hai đối tượng nên `a == b` là `True`.",
                    "`is` so sánh hai biến có trỏ tới cùng một đối tượng trong bộ nhớ (`id`) hay không nên `a is b` là `False`."
                ]),
                ("contract_preservation", "Nêu đúng quy ước kiểm tra None", [
                    "Nên dùng `x is None` thay vì `x == None`."
                ]),
                ("test_design", "Ví dụ minh họa thêm", [
                    "Nếu gán `c = a` thì `a is c` trả về `True`."
                ]),
            ],
            "hints": [
                ("So sánh giá trị vs ô nhớ", "`==` kiểm tra nội dung có bằng nhau không, còn `is` kiểm tra hai biến có cùng trỏ một vùng nhớ không."),
                ("Hai list tạo riêng biệt", "Mỗi lần viết `[1, 2, 3]`, Python tạo một đối tượng `list` mới trong bộ nhớ."),
                ("Gợi ý thực hành", "Thử kiểm tra với `id(a)` và `id(b)`, hoặc dùng `is None` khi kiểm tra giá trị rỗng.")
            ],
        },
        "en": {
            "prompt": "In Python, what is the difference between `==` and `is`? What does the snippet below print?",
            "constraints": ["Explain concisely using value vs memory identity."],
            "criteria": [
                ("behavior_explanation", "Distinguish value equality (==) from object identity (is)", [
                    "`==` compares values so `a == b` is `True`.",
                    "`is` checks whether both variables reference the same object in memory (`id`), so `a is b` is `False`."
                ]),
                ("contract_preservation", "State the standard None check", [
                    "Always use `x is None` instead of `x == None`."
                ]),
                ("test_design", "Provide a simple alias check", [
                    "Assigning `c = a` makes `a is c` evaluate to `True`."
                ]),
            ],
            "hints": [
                ("Value vs memory identity", "`==` compares content equality, whereas `is` checks if both names point to the exact same object."),
                ("Separate list instances", "Each `[1, 2, 3]` literal creates a distinct `list` object in memory."),
                ("Best practice", "Use `is None` / `is not None` for None checks.")
            ],
        },
    },
    {
        "slug": "list_vs_tuple",
        "company": "Python Core",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "coords = (10, 20)\nitems = [10, 20]\nitems.append(30)",
        "vi": {
            "prompt": "`list` và `tuple` trong Python khác nhau ở điểm nào chính, và khi nào bạn nên chọn dùng `tuple` thay cho `list`?",
            "constraints": ["Nêu sự khác biệt về khả năng thay đổi (mutable/immutable) và ứng dụng thực tế."],
            "criteria": [
                ("behavior_explanation", "Phân biệt mutable (list) và immutable (tuple)", [
                    "`list` có thể thêm, sửa, xóa phần tử sau khi tạo (mutable), còn `tuple` không thể thay đổi (immutable)."
                ]),
                ("contract_preservation", "Nêu trường hợp sử dụng phù hợp", [
                    "Dùng `tuple` cho dữ liệu cố định (tọa độ, ngày tháng) hoặc làm key của `dict` / phần tử của `set`."
                ]),
                ("test_design", "Ví dụ minh họa lỗi khi sửa tuple", [
                    "Thử `coords[0] = 5` sẽ báo lỗi `TypeError`."
                ]),
            ],
            "hints": [
                ("Mutable vs Immutable", "Điểm khác biệt cốt lõi nằm ở việc có sửa được phần tử sau khi khởi tạo hay không."),
                ("Lợi ích của tuple", "Dữ liệu cố định dùng `tuple` giúp an toàn hơn, tốn ít bộ nhớ hơn và dùng được làm key trong `dict`."),
                ("Ví dụ kiểm tra", "Thử `d = {(10, 20): 'A'}` sẽ chạy được, còn `d = {[10, 20]: 'A'}` sẽ báo `TypeError`.")
            ],
        },
        "en": {
            "prompt": "What is the main difference between a `list` and a `tuple` in Python, and when should you choose a `tuple`?",
            "constraints": ["Cover mutability and a practical use case."],
            "criteria": [
                ("behavior_explanation", "Distinguish mutable list vs immutable tuple", [
                    "A `list` can be modified after creation (mutable), whereas a `tuple` cannot be changed (immutable)."
                ]),
                ("contract_preservation", "Identify appropriate use cases", [
                    "Use `tuple` for fixed records (coordinates, RGB values) or as dictionary keys / set elements."
                ]),
                ("test_design", "Show immutability check", [
                    "Attempting `coords[0] = 5` raises `TypeError`."
                ]),
            ],
            "hints": [
                ("Mutability", "Think about whether elements can be added, removed, or reassigned."),
                ("Hashability", "Because a tuple of immutables is hashable, it can serve as a `dict` key."),
                ("Quick check", "Verify that `coords[0] = 5` raises `TypeError`.")
            ],
        },
    },
    {
        "slug": "dict_vs_list_lookup",
        "company": "DSA / Python",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "student_ids_list = [101, 102, 103, 104]\nstudent_ids_set = {101, 102, 103, 104}\nprint(104 in student_ids_set)",
        "vi": {
            "prompt": "Tại sao kiểm tra `x in data` trên `set` hoặc `dict` lại nhanh hơn rất nhiều so với trên `list` khi dữ liệu có hàng trăm nghìn phần tử?",
            "constraints": ["Nêu độ phức tạp thời gian trung bình của cả hai cấu trúc."],
            "criteria": [
                ("behavior_explanation", "Giải thích cơ chế tìm kiếm tuần tự vs bảng băm (Hash Table)", [
                    "`list` phải duyệt tuần tự từng phần tử từ đầu đến cuối mất `O(n)`.",
                    "`set` và `dict` dùng bảng băm (hash table) để tính vị trí trực tiếp, tra cứu trung bình chỉ mất `O(1)`."
                ]),
                ("contract_preservation", "Lưu ý điều kiện của phần tử", [
                    "Phần tử trong `set` hoặc key của `dict` phải là kiểu hashable (bất biến như `int`, `str`, `tuple`)."
                ]),
                ("test_design", "Cách đo kiểm chứng đơn giản", [
                    "So sánh thời gian tìm kiếm trên 1 triệu phần tử giữa `list` và `set`."
                ]),
            ],
            "hints": [
                ("Độ phức tạp tìm kiếm", "Với `list`, để biết phần tử có tồn tại không bạn có thể phải kiểm tra tới tận phần tử cuối cùng."),
                ("Hash Table", "`dict` và `set` dùng hàm `hash()` để nhảy thẳng tới ô chứa dữ liệu."),
                ("Điều kiện key", "Kiểu dữ liệu thay đổi được như `list` không thể làm phần tử của `set`.")
            ],
        },
        "en": {
            "prompt": "Why is checking `x in data` much faster on a `set` or `dict` than on a `list` when there are hundreds of thousands of items?",
            "constraints": ["Mention average time complexity for both structures."],
            "criteria": [
                ("behavior_explanation", "Contrast linear scan vs hash table lookup", [
                    "`list` performs a linear scan taking `O(n)` time.",
                    "`set` and `dict` use a hash table, giving `O(1)` average-case lookup."
                ]),
                ("contract_preservation", "Note hashability requirement", [
                    "Items in a `set` or keys in a `dict` must be hashable (e.g., `int`, `str`, `tuple`)."
                ]),
                ("test_design", "Simple verification benchmark", [
                    "Compare lookup time on 1,000,000 items between `list` and `set`."
                ]),
            ],
            "hints": [
                ("Linear scan", "Searching a `list` checks items one by one from start to end."),
                ("Hash table", "`set` and `dict` compute a hash to jump directly to the bucket."),
                ("Key rule", "Mutable types like `list` cannot be placed in a `set`.")
            ],
        },
    },
    {
        "slug": "shallow_vs_deep_copy",
        "version": 2,
        "company": "Python Core",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "import copy\na = [[1, 2], [3, 4]]\nb = a.copy()\nb[0][0] = 99\nprint(a[0][0])",
        "vi": {
            "prompt": "Đoạn code dưới đây sẽ in ra `a[0][0]` là `1` hay `99`? Hãy giải thích sự khác nhau giữa `copy` (nông) và `deepcopy` (sâu).",
            "constraints": ["Giải thích dựa trên cấu trúc list lồng nhau."],
            "criteria": [
                ("behavior_explanation", "Dự đoán đúng 99 và giải thích copy nông", [
                    "In ra `99` vì `a.copy()` chỉ tạo list ngoài mới, còn các list con bên trong vẫn dùng chung tham chiếu với `a`."
                ]),
                ("contract_preservation", "Cách tách biệt hoàn toàn bằng deepcopy", [
                    "Dùng `copy.deepcopy(a)` để sao chép đệ quy cả các list con bên trong."
                ]),
                ("test_design", "Kiểm chứng sau khi sửa", [
                    "Sau khi dùng `deepcopy`, sửa `b[0][0] = 99` thì `a[0][0]` vẫn giữ nguyên `1`."
                ]),
            ],
            "hints": [
                ("Copy 1 tầng", "`a.copy()` chỉ nhân bản lớp vỏ ngoài cùng của `a`."),
                ("Tham chiếu lồng nhau", "`a[0]` và `b[0]` vẫn trỏ vào cùng một danh sách `[1, 2]`."),
                ("Giải pháp", "Module `copy` có hàm `copy.deepcopy()` để sao chép toàn bộ các lớp bên trong.")
            ],
        },
        "en": {
            "prompt": "Does the code below print `1` or `99` for `a[0][0]`? Explain the difference between a shallow copy and a deep copy.",
            "constraints": ["Base your explanation on nested lists."],
            "criteria": [
                ("behavior_explanation", "Predict 99 and explain shallow copy", [
                    "Prints `99` because `a.copy()` only creates a new outer list while inner lists remain shared references."
                ]),
                ("contract_preservation", "Use copy.deepcopy for full isolation", [
                    "Use `copy.deepcopy(a)` to recursively copy nested objects as well."
                ]),
                ("test_design", "Verify isolation", [
                    "With `deepcopy`, mutating `b[0][0] = 99` leaves `a[0][0] == 1`."
                ]),
            ],
            "hints": [
                ("Outer container only", "`a.copy()` only duplicates the top-level list."),
                ("Shared inner list", "`a[0]` and `b[0]` still point to the same `[1, 2]` list."),
                ("Deep copy", "Use `copy.deepcopy(a)` when nested mutable objects must be independent.")
            ],
        },
    },
    {
        "slug": "oop_inheritance_super",
        "company": "OOP / Python",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class Person:\n    def __init__(self, name: str):\n        self.name = name\n\nclass Student(Person):\n    def __init__(self, name: str, student_id: str):\n        super().__init__(name)\n        self.student_id = student_id",
        "vi": {
            "prompt": "Trong lập trình hướng đối tượng (OOP) với Python, hàm `super().__init__(name)` ở lớp `Student` có tác dụng gì? Nếu bỏ dòng đó đi thì chuyện gì xảy ra?",
            "constraints": ["Trả lời ngắn gọn về kế thừa (inheritance) và khởi tạo thuộc tính."],
            "criteria": [
                ("behavior_explanation", "Giải thích tác dụng của super()", [
                    "`super().__init__(name)` gọi hàm khởi tạo của lớp cha (`Person`) để gán thuộc tính `self.name`."
                ]),
                ("contract_preservation", "Hậu quả nếu bỏ qua super().__init__", [
                    "Nếu bỏ đi và không tự gán `self.name`, truy cập `student.name` sẽ gây lỗi `AttributeError`."
                ]),
                ("test_design", "Kiểm tra đối tượng Student", [
                    "Tạo `s = Student('An', 'SV01')` và kiểm tra cả `s.name` lẫn `s.student_id`."
                ]),
            ],
            "hints": [
                ("Kế thừa __init__", "Khi lớp con định nghĩa lại `__init__`, nó ghi đè `__init__` của lớp cha."),
                ("Gọi lại lớp cha", "`super()` giúp gọi phương thức của lớp cha để tái sử dụng logic khởi tạo."),
                ("Lỗi thiếu thuộc tính", "Không gọi `__init__` lớp cha thì `self.name` chưa từng được tạo.")
            ],
        },
        "en": {
            "prompt": "In Python OOP, what does `super().__init__(name)` in the `Student` class do? What happens if you omit that line?",
            "constraints": ["Explain concisely in terms of inheritance and attribute initialization."],
            "criteria": [
                ("behavior_explanation", "Explain super().__init__ behavior", [
                    "It calls the parent class (`Person`) constructor to initialize `self.name`."
                ]),
                ("contract_preservation", "Effect of omitting super()", [
                    "Omitting it prevents `self.name` from being set, causing `AttributeError` when accessing `student.name`."
                ]),
                ("test_design", "Verify initialized attributes", [
                    "Instantiate `Student('An', 'SV01')` and assert both `name` and `student_id` exist."
                ]),
            ],
            "hints": [
                ("Overriding __init__", "Defining `__init__` in a child class overrides the parent's `__init__`."),
                ("Reusing parent setup", "`super()` delegates back to the parent class initialization."),
                ("Missing attribute", "Without calling it, `self.name` is never assigned.")
            ],
        },
    },
    {
        "slug": "oop_encapsulation_property",
        "company": "OOP / Python",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class BankAccount:\n    def __init__(self, balance: float):\n        self._balance = balance\n\n    @property\n    def balance(self) -> float:\n        return self._balance",
        "vi": {
            "prompt": "Trong Python OOP, `@property` (kèm `@balance.setter` nếu cần) dùng để làm gì? Tại sao không cho truy cập sửa trực tiếp thuộc tính dữ liệu?",
            "constraints": ["Nêu ý nghĩa đóng gói (encapsulation) và kiểm tra dữ liệu hợp lệ."],
            "criteria": [
                ("behavior_explanation", "Giải thích @property và tính đóng gói", [
                    "`@property` cho phép đọc thuộc tính như biến bình thường (`acc.balance`) nhưng đi qua hàm getter để kiểm soát truy cập."
                ]),
                ("contract_preservation", "Kiểm tra điều kiện khi gán giá trị (setter)", [
                    "Kết hợp `@balance.setter` giúp chặn giá trị sai (ví dụ số dư âm) bằng `ValueError`."
                ]),
                ("test_design", "Ví dụ kiểm thử setter", [
                    "Kiểm tra gán `acc.balance = -100` phải báo lỗi thay vì lưu số âm."
                ]),
            ],
            "hints": [
                ("Tính đóng gói (Encapsulation)", "Bảo vệ dữ liệu nội bộ `_balance` khỏi bị sửa tùy tiện thành giá trị vô lý."),
                ("Getter và Setter", "`@property` tạo getter, còn `@balance.setter` chạy logic kiểm tra mỗi khi gán giá trị mới."),
                ("Ưu điểm cú pháp", "Người dùng class vẫn viết `acc.balance` gọn gàng mà không cần gọi `acc.get_balance()`.")
            ],
        },
        "en": {
            "prompt": "In Python OOP, what is `@property` (and `@balance.setter`) used for instead of exposing raw attributes directly?",
            "constraints": ["Mention encapsulation and input validation."],
            "criteria": [
                ("behavior_explanation", "Explain @property and encapsulation", [
                    "`@property` lets callers read `acc.balance` like a normal attribute while routing access through a getter method."
                ]),
                ("contract_preservation", "Validate updates in setter", [
                    "Adding `@balance.setter` lets you reject invalid updates (such as negative balance) with `ValueError`."
                ]),
                ("test_design", "Test invalid assignment", [
                    "Verify assigning `acc.balance = -100` raises `ValueError`."
                ]),
            ],
            "hints": [
                ("Encapsulation", "Protect internal state `_balance` from invalid external mutations."),
                ("Validation hook", "A setter lets you enforce rules without changing how callers read/write `acc.balance`."),
                ("Edge check", "Ensure negative values raise `ValueError`.")
            ],
        },
    },
    {
        "slug": "oop_class_vs_instance_var",
        "company": "OOP / Python",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class Employee:\n    company = 'TechCorp'\n    def __init__(self, name: str):\n        self.name = name",
        "vi": {
            "prompt": "Phân biệt biến lớp (`company`) và biến đối tượng (`self.name`) trong class `Employee` bên dưới. Nếu đổi `Employee.company = 'NewCorp'` thì các đối tượng đã tạo có bị đổi theo không?",
            "constraints": ["Giải thích ngắn gọn phạm vi chia sẻ giữa các instance."],
            "criteria": [
                ("behavior_explanation", "Phân biệt class attribute và instance attribute", [
                    "`company` là biến lớp được dùng chung cho mọi đối tượng `Employee`, còn `self.name` là dữ liệu riêng của từng đối tượng."
                ]),
                ("contract_preservation", "Dự đoán đúng khi thay đổi qua class", [
                    "Đổi `Employee.company = 'NewCorp'` thì các đối tượng chưa ghi đè `self.company` đều thấy giá trị mới `'NewCorp'`."
                ]),
                ("test_design", "Phân biệt khi gán trên 1 instance", [
                    "Nếu gán `e1.company = 'Other'` thì chỉ `e1` có thuộc tính riêng, không ảnh hưởng `e2`."
                ]),
            ],
            "hints": [
                ("Dùng chung vs riêng", "Biến khai báo ngoài `__init__` nằm trên class và được các instance chia sẻ."),
                ("Tra cứu thuộc tính", "Nếu instance chưa có biến riêng tên `company`, Python sẽ tìm lên class."),
                ("Cẩn thận với list", "Không nên đặt biến `list` hoặc `dict` ở cấp class nếu mỗi đối tượng cần danh sách riêng.")
            ],
        },
        "en": {
            "prompt": "What is the difference between class attribute `company` and instance attribute `self.name`? If `Employee.company = 'NewCorp'` is run, do existing instances see the change?",
            "constraints": ["Explain sharing across instances concisely."],
            "criteria": [
                ("behavior_explanation", "Distinguish class vs instance attributes", [
                    "`company` is shared across all `Employee` instances, while `self.name` belongs to each individual instance."
                ]),
                ("contract_preservation", "Explain lookup behavior on class update", [
                    "Updating `Employee.company` updates what existing instances see unless an instance overrode `self.company`."
                ]),
                ("test_design", "Instance override check", [
                    "Setting `e1.company = 'Other'` only creates an instance attribute on `e1`, leaving `e2.company` unchanged."
                ]),
            ],
            "hints": [
                ("Shared vs per-object", "Attributes defined directly in the class body live on the class itself."),
                ("Lookup order", "Python checks the instance dictionary first, then falls back to the class."),
                ("Mutable trap", "Avoid mutable class attributes like `items = []` when each object needs its own list.")
            ],
        },
    },
    {
        "slug": "generators_yield",
        "version": 2,
        "company": "Data / Python",
        "difficulty": "applied",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def read_numbers(n: int):\n    for i in range(n):\n        yield i * 2",
        "vi": {
            "prompt": "Khi cần duyệt qua 10 triệu dòng dữ liệu, dùng hàm có `yield` (generator) có lợi ích gì so với việc tạo và `return` một `list` chứa toàn bộ dữ liệu?",
            "constraints": ["Tập trung vào bộ nhớ (RAM) và cách sinh dữ liệu từng bước."],
            "criteria": [
                ("behavior_explanation", "Giải thích cơ chế sinh lười (lazy evaluation) của yield", [
                    "Generator chỉ sinh ra từng giá trị một khi được yêu cầu (ví dụ trong vòng `for` hoặc `next()`), không giữ tất cả trong RAM."
                ]),
                ("contract_preservation", "So sánh bộ nhớ O(1) vs O(n)", [
                    "Generator tốn bộ nhớ `O(1)` thay vì `O(n)` như khi lưu toàn bộ vào `list`."
                ]),
                ("test_design", "Lưu ý generator chỉ duyệt 1 lần", [
                    "Duyệt hết generator lần 1 thì lần 2 sẽ rỗng nếu không tạo lại."
                ]),
            ],
            "hints": [
                ("Vấn đề với 10 triệu dòng", "Tạo một `list` 10 triệu phần tử sẽ ngốn lượng RAM khổng lồ ngay lập tức."),
                ("Lazy evaluation", "`yield` tạm dừng hàm và trả từng phần tử một khi vòng lặp cần."),
                ("Giới hạn của generator", "Generator không đánh chỉ số `g[0]` được và chỉ duyệt được một lượt.")
            ],
        },
        "en": {
            "prompt": "When processing 10 million records, what is the advantage of a generator using `yield` over returning a full `list`?",
            "constraints": ["Focus on memory usage and on-demand evaluation."],
            "criteria": [
                ("behavior_explanation", "Explain lazy evaluation with yield", [
                    "A generator produces one item at a time on demand instead of building the whole collection upfront."
                ]),
                ("contract_preservation", "Compare O(1) vs O(n) memory", [
                    "Memory stays `O(1)` instead of `O(n)` for a materialized `list`."
                ]),
                ("test_design", "Note single-pass exhaustion", [
                    "A generator is exhausted after one iteration and must be recreated to iterate again."
                ]),
            ],
            "hints": [
                ("RAM bottleneck", "Building a 10M-element list allocates memory for all items at once."),
                ("Pausing execution", "`yield` suspends function state and yields one value per `next()` call."),
                ("Trade-off", "Generators cannot be indexed (`g[0]`) and can only be consumed once.")
            ],
        },
    },
    {
        "slug": "try_except_finally",
        "company": "Python Core",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def divide(a: int, b: int):\n    try:\n        res = a / b\n    except ZeroDivisionError:\n        return None\n    else:\n        return res\n    finally:\n        print('Done')",
        "vi": {
            "prompt": "Trong cấu trúc `try / except / else / finally` ở đoạn code trên, khối `else` và khối `finally` chạy khi nào? Nếu `b = 0` thì chữ `'Done'` có được in ra không?",
            "constraints": ["Nêu đúng thứ tự thực thi của `else` và `finally`."],
            "criteria": [
                ("behavior_explanation", "Giải thích đúng điều kiện chạy else và finally", [
                    "`else` chỉ chạy khi khối `try` không xảy ra lỗi; `finally` luôn luôn chạy dù có lỗi hay không và kể cả có `return`."
                ]),
                ("contract_preservation", "Dự đoán đúng với b = 0", [
                    "Khi `b = 0`, `except` bắt lỗi và chuẩn bị `return None`, nhưng `'Done'` trong `finally` vẫn được in ra trước khi hàm kết thúc."
                ]),
                ("test_design", "Kiểm thử cả 2 nhánh", [
                    "Chạy `divide(10, 2)` -> in `'Done'`, trả `5.0`; chạy `divide(10, 0)` -> in `'Done'`, trả `None`."
                ]),
            ],
            "hints": [
                ("Khối else", "`else` chỉ thực thi nếu không có exception nào ném ra trong `try`."),
                ("Khối finally", "`finally` luôn chạy cuối cùng để dọn dẹp tài nguyên, ngay cả khi `try` hoặc `except` có lệnh `return`."),
                ("Thử với b = 0", "Kiểm tra xem `finally` có chạy trước khi `return None` hoàn tất không.")
            ],
        },
        "en": {
            "prompt": "In the `try / except / else / finally` block above, when do `else` and `finally` run? If `b = 0`, is `'Done'` still printed?",
            "constraints": ["Explain the execution conditions of `else` and `finally`."],
            "criteria": [
                ("behavior_explanation", "Explain else and finally execution rules", [
                    "`else` runs only if `try` completes without an exception; `finally` always runs regardless of exceptions or `return` statements."
                ]),
                ("contract_preservation", "Predict output for b = 0", [
                    "For `b = 0`, `'Done'` is still printed before `None` is returned."
                ]),
                ("test_design", "Test both success and error paths", [
                    "Verify `divide(10, 2) == 5.0` and `divide(10, 0) is None`, both printing `'Done'`."
                ]),
            ],
            "hints": [
                ("When else runs", "`else` executes only when no exception occurred in `try`."),
                ("Guaranteed cleanup", "`finally` always executes even when `return` is triggered inside `try` or `except`."),
                ("Check b = 0", "Trace `ZeroDivisionError` into `except`, then `finally`, then return.")
            ],
        },
    },
    {
        "slug": "str_vs_repr",
        "company": "OOP / Python",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class Point:\n    def __init__(self, x: int, y: int):\n        self.x, self.y = x, y\n    def __repr__(self) -> str:\n        return f'Point(x={self.x}, y={self.y})'\n    def __str__(self) -> str:\n        return f'({self.x}, {self.y})'",
        "vi": {
            "prompt": "Trong Python OOP, hai phương thức `__str__` và `__repr__` khác nhau về mục đích sử dụng như thế nào?",
            "constraints": ["Nêu đối tượng hướng tới (người dùng vs lập trình viên) và tình huống gọi."],
            "criteria": [
                ("behavior_explanation", "Phân biệt mục đích của __str__ và __repr__", [
                    "`__str__` tạo chuỗi thân thiện dễ đọc cho người dùng cuối (khi gọi `print(p)` hoặc `str(p)`).",
                    "`__repr__` tạo chuỗi chi tiết, rõ ràng cho lập trình viên để debug/log (khi gọi `repr(p)` hoặc in một `list` chứa các `Point`)."
                ]),
                ("contract_preservation", "Hành vi fallback của Python", [
                    "Nếu chỉ viết `__repr__` mà không viết `__str__`, Python sẽ tự dùng `__repr__` thay thế cho cả `print()`."
                ]),
                ("test_design", "Kiểm tra print(p) và print([p])", [
                    "`print(Point(1, 2))` ra `(1, 2)` còn `print([Point(1, 2)])` ra `[Point(x=1, y=2)]`."
                ]),
            ],
            "hints": [
                ("Hai đối tượng đọc", "Một hàm dành cho người dùng cuối, một hàm dành cho developer lúc debug."),
                ("In danh sách đối tượng", "Khi in `[p1, p2]`, Python luôn gọi `__repr__` của từng phần tử."),
                ("Mẹo thực tế", "Nếu chỉ cài đặt 1 trong 2, hãy luôn ưu tiên cài `__repr__`.")
            ],
        },
        "en": {
            "prompt": "In Python OOP, what is the difference in purpose between `__str__` and `__repr__`?",
            "constraints": ["Mention the target audience (end-user vs developer) and when each is called."],
            "criteria": [
                ("behavior_explanation", "Distinguish __str__ and __repr__", [
                    "`__str__` returns a readable string for end users (`print(p)`, `str(p)`).",
                    "`__repr__` returns an unambiguous representation for developers/debugging (`repr(p)`, printing `[p]`)."
                ]),
                ("contract_preservation", "Note fallback behavior", [
                    "If `__str__` is omitted, `str(p)` falls back to `__repr__`."
                ]),
                ("test_design", "Verify print(p) vs print([p])", [
                    "`print(Point(1, 2))` outputs `(1, 2)` while `print([Point(1, 2)])` outputs `[Point(x=1, y=2)]`."
                ]),
            ],
            "hints": [
                ("Target audience", "Think user-friendly display vs developer debugging."),
                ("Containers use __repr__", "Printing a list of objects uses `__repr__` for its items."),
                ("Rule of thumb", "Always implement `__repr__` first since `__str__` falls back to it.")
            ],
        },
    },
]
