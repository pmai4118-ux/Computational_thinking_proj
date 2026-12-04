"""10 bilingual (VI + EN) Python programming_knowledge topics modeled on Big Tech interviews."""

PROGRAMMING_TOPICS = [
    {
        "slug": "gil_multithreading",
        "company": "Google / Meta",
        "difficulty": "applied",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "import threading\n\ncount = 0\ndef cpu_work():\n    global count\n    for _ in range(10_000_000):\n        count += 1\n\nt1 = threading.Thread(target=cpu_work)\nt2 = threading.Thread(target=cpu_work)\nt1.start(); t2.start()\nt1.join(); t2.join()",
        "vi": {
            "prompt": "Trong CPython 3.11, Global Interpreter Lock (GIL) là gì và vì sao chạy 2 thread cho hàm `cpu_work` bên dưới lại không nhanh hơn chạy tuần tự (thậm chí chậm hơn và còn có thể sai giá trị `count`)? Khi nào multithreading trong Python vẫn hiệu quả và cần dùng gì thay thế cho tác vụ CPU-bound?",
            "constraints": [
                "Xét trình thông dịch chuẩn CPython 3.11.",
                "Phân biệt rõ tác vụ CPU-bound và I/O-bound cùng cơ chế giải phóng GIL."
            ],
            "criteria": [
                ("behavior_explanation", "Giải thích cơ chế GIL và tác động lên CPU-bound", [
                    "GIL là mutex đảm bảo chỉ một thread thực thi Python bytecode tại một thời điểm.",
                    "Hai thread CPU-bound không chạy song song trên nhiều core và tốn thêm chi phí chuyển ngữ cảnh (context switch), đồng thời `count += 1` không nguyên tử nên vẫn có thể race condition."
                ]),
                ("contract_preservation", "Phân biệt I/O-bound và đề xuất giải pháp thay thế", [
                    "Multithreading vẫn hiệu quả với I/O-bound vì CPython giải phóng GIL khi chờ mạng/đĩa.",
                    "Với CPU-bound cần dùng `multiprocessing` (hoặc `ProcessPoolExecutor` / C-extension giải phóng GIL)."
                ]),
                ("test_design", "Đề xuất cách kiểm chứng thực nghiệm", [
                    "Đo thời gian chạy CPU-bound giữa 1 thread, 2 threads và `ProcessPoolExecutor` để chứng minh sự khác biệt tốc độ."
                ]),
            ],
            "hints": [
                ("Khái niệm cốt lõi về GIL", "Trong CPython, GIL (Global Interpreter Lock) chỉ cho phép duy nhất một luồng nắm quyền thực thi bytecode tại một thời điểm."),
                ("Chiến lược phân biệt CPU-bound và I/O-bound", "Hãy phân tích khi nào GIL được giải phóng (chờ I/O) và tại sao tác vụ tính toán thuần túy cần `multiprocessing` để tận dụng đa nhân CPU."),
                ("Cảnh báo Thread-Safety & Kiểm thử", "Đừng quên thao tác `count += 1` không nguyên tử giữa các bytecode `LOAD_GLOBAL`/`STORE_GLOBAL`, và đề xuất benchmark so sánh `threading` vs `multiprocessing`.")
            ],
        },
        "en": {
            "prompt": "In CPython 3.11, what is the Global Interpreter Lock (GIL), and why does running `cpu_work` across two threads fail to speed up execution (and may even produce an incorrect `count`)? When is Python multithreading still effective, and what should replace it for CPU-bound workloads?",
            "constraints": [
                "Assume standard CPython 3.11.",
                "Contrast CPU-bound vs I/O-bound behavior and GIL release."
            ],
            "criteria": [
                ("behavior_explanation", "Explain GIL mechanics and CPU-bound impact", [
                    "The GIL allows only one thread to execute Python bytecode at a time.",
                    "Two CPU-bound threads cannot run in parallel across cores, incur context-switch overhead, and `count += 1` is non-atomic so race conditions still occur."
                ]),
                ("contract_preservation", "Distinguish I/O-bound tasks and recommend alternatives", [
                    "Multithreading remains effective for I/O-bound tasks because CPython releases the GIL during blocking I/O.",
                    "Use `multiprocessing` / `ProcessPoolExecutor` (or GIL-releasing C extensions) for CPU-bound parallelism."
                ]),
                ("test_design", "Propose empirical verification", [
                    "Benchmark single-thread vs multi-thread vs `ProcessPoolExecutor` on CPU-bound work and verify exact expected `count`."
                ]),
            ],
            "hints": [
                ("Core GIL Concept", "In CPython, the GIL is a mutex allowing only one thread to execute Python bytecode at any instant."),
                ("CPU-bound vs I/O-bound Strategy", "Explain when the GIL is released (blocking I/O) and why CPU-bound work needs separate processes (`multiprocessing`)."),
                ("Thread-Safety & Benchmarking", "Note that `count += 1` is not atomic in bytecode, and propose a timing + correctness comparison test.")
            ],
        },
    },
    {
        "slug": "is_vs_equals",
        "company": "Meta / Amazon",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "a = 256\nb = 256\nprint(a is b, a == b)\n\nx = 1000\ny = 1000\nprint(x is y, x == y)\n\nL1 = [1, 2]\nL2 = [1, 2]\nprint(L1 is L2, L1 == L2)",
        "vi": {
            "prompt": "Giải thích sự khác biệt giữa toán tử `is` và `==` trong Python. Vì sao `a is b` có thể trả về `True` với số nhỏ `256` nhưng lại có thể trả về `False` với `1000` (khi tạo ở hai câu lệnh/scope khác nhau) hoặc với hai list `L1`, `L2` giống nhau? Khi nào bắt buộc phải dùng `is` thay vì `==`?",
            "constraints": [
                "Xét CPython 3.11 với cơ chế small integer caching (-5 đến 256).",
                "Nêu quy tắc kiểm tra `None` chuẩn PEP 8."
            ],
            "criteria": [
                ("behavior_explanation", "Phân biệt `is` (định danh ô nhớ) và `==` (bằng giá trị)", [
                    "`is` so sánh `id(obj)` (cùng một đối tượng trong bộ nhớ), còn `==` gọi `__eq__` để so sánh giá trị.",
                    "CPython cache sẵn số nguyên nhỏ [-5, 256] nên `256` dùng chung object, còn `L1` và `L2` là hai list riêng biệt."
                ]),
                ("contract_preservation", "Quy tắc sử dụng `is None` chuẩn Python", [
                    "Bắt buộc dùng `x is None` / `x is not None` vì `None` là singleton và tránh bị class tùy biến `__eq__` đánh lừa.",
                    "Không dùng `is` để so sánh chuỗi hoặc số thông thường."
                ]),
                ("test_design", "Thiết kế kiểm thử phân biệt identity và equality", [
                    "Kiểm thử `L1 == L2` là `True`, `L1 is L2` là `False`, và test một class custom `__eq__` trả `True` với `None` để chứng minh `is None` an toàn."
                ]),
            ],
            "hints": [
                ("Khái niệm Identity vs Equality", "`is` kiểm tra hai biến có trỏ tới cùng một địa chỉ đối tượng (`id()`) hay không, còn `==` so sánh giá trị qua `__eq__`."),
                ("Cơ chế Small Integer Caching", "CPython tạo sẵn các số nguyên từ -5 đến 256 khi khởi động, nên các biến gán giá trị này trỏ cùng một đối tượng."),
                ("Quy tắc với None", "Luôn dùng `is None` vì `None` là singleton và `__eq__` có thể bị ghi đè.")
            ],
        },
        "en": {
            "prompt": "Explain the difference between `is` and `==` in Python. Why can `a is b` evaluate to `True` for `256` while `x is y` can be `False` for `1000` (across separate scopes/allocations) or for two identical lists `L1` and `L2`? When must you use `is` instead of `==`?",
            "constraints": [
                "Assume CPython 3.11 with small integer caching (-5 to 256).",
                "State the PEP 8 rule for checking `None`."
            ],
            "criteria": [
                ("behavior_explanation", "Distinguish `is` (object identity) from `==` (value equality)", [
                    "`is` compares object identity (`id()`), whereas `==` invokes `__eq__` to compare values.",
                    "CPython interns small ints [-5, 256] as singletons, whereas `L1` and `L2` allocate distinct list objects."
                ]),
                ("contract_preservation", "Apply `is None` safely", [
                    "Always use `is None` / `is not None` because `None` is a singleton and custom `__eq__` cannot spoof `is`.",
                    "Never rely on `is` for general string or numeric equality."
                ]),
                ("test_design", "Verify identity vs equality edge cases", [
                    "Assert `L1 == L2` is `True` and `L1 is L2` is `False`, plus a custom `__eq__` object tested against `is None`."
                ]),
            ],
            "hints": [
                ("Identity vs Equality", "`is` checks whether two references point to the exact same object in memory (`id()`), whereas `==` checks value equality."),
                ("Small Integer Interning", "CPython pre-allocates integers from -5 to 256; outside this range, separate runtime allocations produce distinct objects."),
                ("Checking None Safely", "Always use `is None` instead of `== None` so custom `__eq__` overrides cannot break the check.")
            ],
        },
    },
    {
        "slug": "generators_yield",
        "company": "Netflix / Spotify",
        "difficulty": "applied",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def read_large_logs_list(path: str) -> list[str]:\n    with open(path) as f:\n        return [line.strip() for line in f if \"ERROR\" in line]\n\ndef read_large_logs_gen(path: str):\n    with open(path) as f:\n        for line in f:\n            if \"ERROR\" in line:\n                yield line.strip()",
        "vi": {
            "prompt": "So sánh hai hàm đọc file log dung lượng 10 GB bên dưới. Cơ chế `yield` (Generator) hoạt động khác `return` ở điểm nào về bộ nhớ và thời điểm thực thi (lazy evaluation)? Một đối tượng generator có duyệt lại lần thứ hai được không, và cần lưu ý gì khi dùng `with open(...)` bên trong generator?",
            "constraints": [
                "Xét file log kích thước lớn hơn RAM khả dụng.",
                "Nêu rõ vòng đời file handle và đặc tính single-pass của generator."
            ],
            "criteria": [
                ("behavior_explanation", "Giải thích Lazy Evaluation và bộ nhớ O(1)", [
                    "`read_large_logs_list` nạp toàn bộ dòng lỗi vào RAM (`O(n)`), dễ gây OOM; generator dùng `yield` tạm dừng trạng thái frame và chỉ sinh từng dòng khi gọi `next()`, giữ bộ nhớ `O(1)`."
                ]),
                ("contract_preservation", "Đặc tính dùng một lần và vòng đời tài nguyên", [
                    "Generator chỉ duyệt được một lần (exhausted sau khi hết phần tử).",
                    "Khối `with open` chỉ đóng file khi generator chạy hết hoặc bị `close()`/GC."
                ]),
                ("test_design", "Kiểm thử hành vi lazy, cạn kiệt và đóng tài nguyên", [
                    "Kiểm thử lấy phần tử đầu tiên bằng `next()`, xác nhận lần lặp thứ hai rỗng `[]`, và kiểm tra file đóng sau `gen.close()`."
                ]),
            ],
            "hints": [
                ("Khái niệm Lazy Evaluation", "Từ khóa `yield` biến hàm thành generator iterator: hàm tạm dừng và giữ nguyên stack frame sau mỗi lần trả giá trị."),
                ("Chiến lược bộ nhớ O(1) vs O(n)", "So sánh việc cấp phát toàn bộ `list` trong RAM với việc xử lý từng dòng theo luồng (streaming)."),
                ("Ca biên Exhaustion & File Handle", "Lưu ý generator không thể lặp lại lần hai và nếu dừng giữa chừng cần gọi `.close()` hoặc dùng `contextlib.closing` để đóng file ngay.")
            ],
        },
        "en": {
            "prompt": "Compare the two functions processing a 10 GB log file below. How does `yield` (generator) differ from `return` regarding memory footprint and lazy evaluation? Can a generator be iterated a second time, and what happens to the `with open(...)` file handle if iteration stops early?",
            "constraints": [
                "Assume the log file exceeds available RAM.",
                "Address single-pass exhaustion and file handle lifetime."
            ],
            "criteria": [
                ("behavior_explanation", "Explain lazy evaluation and O(1) streaming memory", [
                    "Returning a list buffers all matching lines in RAM (`O(n)`), risking OOM; `yield` suspends frame state and produces one item per `next()` call in `O(1)` auxiliary memory."
                ]),
                ("contract_preservation", "Handle single-pass exhaustion and resource cleanup", [
                    "A generator is exhausted after one pass and yields nothing on a second loop.",
                    "The `with` block only closes the file when the generator finishes or `.close()` is called."
                ]),
                ("test_design", "Design tests for laziness, exhaustion, and closing", [
                    "Test partial consumption via `next()`, verify second iteration is empty, and verify `file.closed` becomes `True` after `gen.close()`."
                ]),
            ],
            "hints": [
                ("Lazy Evaluation Concept", "`yield` turns the function into a generator that suspends execution and preserves local state between `next()` calls."),
                ("Memory Strategy", "Contrast full materialization (`list`) against streaming line-by-line iteration in `O(1)` memory."),
                ("Exhaustion & Resource Edge Case", "Generators are single-use iterators; if stopped early, `.close()` ensures the `with` block exits promptly.")
            ],
        },
    },
    {
        "slug": "shallow_vs_deep_copy",
        "company": "Amazon / Shopee",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "import copy\n\norder = {\"id\": 1, \"items\": [\"laptop\"]}\nshallow = order.copy()\ndeep = copy.deepcopy(order)\n\nshallow[\"items\"].append(\"mouse\")\nprint(order[\"items\"])\nprint(deep[\"items\"])",
        "vi": {
            "prompt": "Đoạn mã trên in ra gì cho `order[\"items\"]` và `deep[\"items\"]`? Giải thích sự khác biệt giữa sao chép nông (`dict.copy()`, `copy.copy()`, slice `[:]`) và sao chép sâu (`copy.deepcopy()`) khi cấu trúc dữ liệu có các đối tượng mutable lồng nhau.",
            "constraints": [
                "Chạy trên Python 3.11.",
                "Phân tích tham chiếu ở tầng ngoài và tầng lồng nhau bên trong."
            ],
            "criteria": [
                ("behavior_explanation", "Dự đoán kết quả và giải thích chia sẻ tham chiếu", [
                    "`order[\"items\"]` in ra `['laptop', 'mouse']` và `deep[\"items\"]` in ra `['laptop']`.",
                    "Shallow copy chỉ tạo dict mới ở tầng ngoài nhưng giữ nguyên tham chiếu tới cùng list `items` bên trong."
                ]),
                ("contract_preservation", "Chọn đúng chiến lược copy theo cấu trúc dữ liệu", [
                    "`copy.deepcopy()` đệ quy tạo bản sao độc lập cho mọi tầng lồng nhau và xử lý được vòng tham chiếu qua memo dict.",
                    "Khi dữ liệu phẳng hoặc immutable, shallow copy nhanh và ít tốn bộ nhớ hơn."
                ]),
                ("test_design", "Kiểm thử tính độc lập của bản sao sâu và nông", [
                    "Assert `shallow is not order`, `shallow[\"items\"] is order[\"items\"]`, và `deep[\"items\"] is not order[\"items\"]`."
                ]),
            ],
            "hints": [
                ("Khái niệm Shallow Copy", "Shallow copy tạo container mới ở cấp ngoài cùng, nhưng các phần tử bên trong vẫn trỏ tới cùng đối tượng gốc."),
                ("Chiến lược dùng deepcopy", "`copy.deepcopy()` sao chép đệ quy toàn bộ cấu trúc lồng nhau để thay đổi trên bản sao không ảnh hưởng bản gốc."),
                ("Kiểm chứng Reference Identity", "Dùng toán tử `is` trên thuộc tính lồng nhau `[\"items\"]` để chứng minh sự khác biệt giữa `copy()` và `deepcopy()`.")
            ],
        },
        "en": {
            "prompt": "What does the snippet print for `order[\"items\"]` and `deep[\"items\"]`? Explain the difference between shallow copying (`dict.copy()`, `copy.copy()`, slicing `[:]`) and deep copying (`copy.deepcopy()`) when objects contain nested mutable collections.",
            "constraints": [
                "Assume Python 3.11.",
                "Analyze top-level vs nested object references."
            ],
            "criteria": [
                ("behavior_explanation", "Predict output and explain shared nested references", [
                    "`order[\"items\"]` prints `['laptop', 'mouse']` and `deep[\"items\"]` prints `['laptop']`.",
                    "Shallow copy allocates a new outer dict but copies references to the same inner `items` list."
                ]),
                ("contract_preservation", "Select appropriate copy semantics", [
                    "`copy.deepcopy()` recursively clones nested mutable objects while using a memo dict for cycles.",
                    "Prefer shallow copy only when inner values are immutable or shared intentionally."
                ]),
                ("test_design", "Test top-level and nested object identity", [
                    "Assert `shallow is not order`, `shallow[\"items\"] is order[\"items\"]`, and `deep[\"items\"] is not order[\"items\"]`."
                ]),
            ],
            "hints": [
                ("Shallow Copy Concept", "Shallow copying creates a new outer container but keeps references to the original nested objects."),
                ("Deep Copy Strategy", "`copy.deepcopy()` recursively duplicates all nested mutable objects so mutations stay isolated."),
                ("Identity Assertions", "Use `is` checks on the nested list `order[\"items\"]` to verify independence.")
            ],
        },
    },
    {
        "slug": "legb_nonlocal_global",
        "company": "Google",
        "difficulty": "applied",
        "source_id": "source.cpython.faq.late_binding_closures",
        "code": "def make_counter():\n    total = 0\n    def inc():\n        total += 1\n        return total\n    return inc\n\nc = make_counter()\nprint(c())",
        "vi": {
            "prompt": "Đoạn mã trên bị lỗi gì khi gọi `c()`? Giải thích theo quy tắc phạm vi LEGB của Python tại sao phép gán `total += 1` lại gây lỗi dù `total` đã có ở hàm ngoài, cách sửa bằng `nonlocal`, và phân biệt `nonlocal` với `global`.",
            "constraints": [
                "Chạy trên Python 3.11.",
                "Giải thích cơ chế biên dịch xác định biến cục bộ (local variable binding)."
            ],
            "criteria": [
                ("behavior_explanation", "Nhận diện UnboundLocalError và quy tắc LEGB", [
                    "Gọi `c()` ném `UnboundLocalError` vì trình biên dịch thấy phép gán `total += 1` nên coi `total` là biến local của `inc`, chưa có giá trị khi đọc."
                ]),
                ("contract_preservation", "Sửa bằng `nonlocal` và phân biệt với `global`", [
                    "Thêm `nonlocal total` để liên kết `total` tới scope enclosing (`make_counter`), khác với `global` vốn trỏ tới module scope."
                ]),
                ("test_design", "Kiểm thử hai counter độc lập", [
                    "Tạo `c1 = make_counter()` và `c2 = make_counter()`, gọi `c1()` nhiều lần và kiểm tra `c2()` vẫn bắt đầu từ 1."
                ]),
            ],
            "hints": [
                ("Quy tắc LEGB & Gán biến", "Trong Python, bất kỳ phép gán nào (`=`, `+=`) bên trong hàm đều khiến biến đó mặc định được đánh dấu là Local ở lúc biên dịch."),
                ("Chiến lược sửa với nonlocal", "Khai báo `nonlocal total` bên trong `inc()` để cho phép ghi đè biến ở phạm vi Enclosing (hàm bao ngoài), thay vì `global` (phạm vi Module)."),
                ("Kiểm thử tính độc lập trạng thái", "Tạo hai instance counter riêng biệt để chứng minh mỗi closure giữ trạng thái `total` độc lập nhau.")
            ],
        },
        "en": {
            "prompt": "What error does calling `c()` raise in the code below? Using Python's LEGB scope rules, explain why `total += 1` fails even though `total` exists in the outer function, how to fix it with `nonlocal`, and how `nonlocal` differs from `global`.",
            "constraints": [
                "Assume Python 3.11.",
                "Explain compile-time local variable binding."
            ],
            "criteria": [
                ("behavior_explanation", "Identify UnboundLocalError via LEGB binding", [
                    "`c()` raises `UnboundLocalError` because any assignment (`+=`) inside `inc` marks `total` as local at compile time before it is read."
                ]),
                ("contract_preservation", "Fix with `nonlocal` and contrast with `global`", [
                    "Adding `nonlocal total` binds it to the enclosing function scope (`make_counter`), whereas `global` binds to the module scope."
                ]),
                ("test_design", "Verify independent counter closures", [
                    "Instantiate `c1` and `c2`, increment `c1` twice (`1, 2`), and assert `c2()` starts at `1`."
                ]),
            ],
            "hints": [
                ("LEGB & Assignment Rule", "Any assignment (`=`, `+=`) inside a function causes Python to treat that name as Local at compile time."),
                ("Enclosing Scope Fix", "Use `nonlocal total` to rebind the variable in the enclosing function scope, unlike `global` which targets module scope."),
                ("Closure Isolation Test", "Create two separate counters to prove their enclosing states do not interfere.")
            ],
        },
    },
    {
        "slug": "context_manager_with",
        "company": "Stripe / Grab",
        "difficulty": "applied",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class DbConnection:\n    def __enter__(self):\n        print(\"open\")\n        return self\n    def __exit__(self, exc_type, exc_val, exc_tb):\n        print(\"close\")\n        return False",
        "vi": {
            "prompt": "Giải thích cơ chế hoạt động của câu lệnh `with` (Context Manager) thông qua hai phương thức `__enter__` và `__exit__`. Điều gì xảy ra nếu có exception phát sinh bên trong khối `with` khi `__exit__` trả về `False` (hoặc `None`) so với khi trả về `True`? Nêu cách viết tương đương bằng `@contextlib.contextmanager`.",
            "constraints": [
                "Chạy trên Python 3.11.",
                "Nêu rõ trách nhiệm dọn dẹp tài nguyên và lan truyền ngoại lệ."
            ],
            "criteria": [
                ("behavior_explanation", "Giải thích vòng đời `__enter__` / `__exit__` và ngoại lệ", [
                    "`__enter__` chạy khi vào `with` và giá trị trả về gán cho biến `as`. `__exit__` luôn chạy kể cả khi có lỗi; trả `False`/`None` sẽ cho exception tiếp tục lan truyền, còn `True` sẽ nuốt lỗi."
                ]),
                ("contract_preservation", "Viết lại bằng `@contextmanager` và `try...finally`", [
                    "Dùng `@contextlib.contextmanager` kết hợp `try: yield resource finally: cleanup()` để đảm bảo giải phóng tài nguyên dù có exception."
                ]),
                ("test_design", "Kiểm thử giải phóng tài nguyên khi có và không có lỗi", [
                    "Test khối `with` chạy bình thường và khối `with` ném `ValueError`: xác nhận hàm dọn dẹp (`close`) luôn chạy và lỗi vẫn văng ra."
                ]),
            ],
            "hints": [
                ("Khái niệm Context Manager Protocol", "Câu lệnh `with` đảm bảo `__exit__` luôn được thực thi khi thoát khối lệnh, tương tự `try...finally`."),
                ("Ý nghĩa giá trị trả về của __exit__", "Nếu `__exit__` trả về `True`, Python hiểu là ngoại lệ đã được xử lý và sẽ chặn (suppress) ngoại lệ đó; trả về `False`/`None` để giữ ngoại lệ lan truyền."),
                ("Generator Context Manager", "Khi dùng `@contextlib.contextmanager`, bắt buộc bọc `yield` trong `try...finally` để code dọn dẹp chạy cả khi có lỗi.")
            ],
        },
        "en": {
            "prompt": "Explain how Python's `with` statement (Context Manager) works via `__enter__` and `__exit__`. What happens when an exception occurs inside the `with` block if `__exit__` returns `False` (or `None`) versus `True`? Show the equivalent implementation using `@contextlib.contextmanager`.",
            "constraints": [
                "Assume Python 3.11.",
                "Address guaranteed cleanup and exception propagation."
            ],
            "criteria": [
                ("behavior_explanation", "Explain `__enter__`/`__exit__` lifecycle and exception handling", [
                    "`__enter__` runs on entry and binds the `as` variable; `__exit__` always runs on exit. Returning `False`/`None` propagates exceptions, whereas `True` suppresses them."
                ]),
                ("contract_preservation", "Implement equivalent `@contextmanager` safely", [
                    "Wrap `yield` inside `try ... finally` in a `@contextlib.contextmanager` generator so cleanup executes even on error."
                ]),
                ("test_design", "Verify cleanup on both normal exit and raised exception", [
                    "Test normal exit and raising a `RuntimeError` inside `with`: assert cleanup ran and the exception still propagated."
                ]),
            ],
            "hints": [
                ("Context Manager Protocol", "The `with` statement guarantees `__exit__` executes on block exit, similar to `try...finally`."),
                ("Exception Suppression Rule", "Returning `True` from `__exit__` suppresses any raised exception; returning `False` or `None` lets it propagate."),
                ("@contextmanager Pattern", "Always put cleanup in a `finally:` block after `yield` when writing a `@contextlib.contextmanager`.")
            ],
        },
    },
    {
        "slug": "decorators_functools_wraps",
        "company": "Uber / Meta",
        "difficulty": "applied",
        "source_id": "source.cpython.faq.late_binding_closures",
        "code": "def log_calls(fn):\n    def wrapper(*args, **kwargs):\n        print(f\"Calling {fn.__name__}\")\n        return fn(*args, **kwargs)\n    return wrapper\n\n@log_calls\ndef get_user(uid: int):\n    \"\"\"Fetch user.\"\"\"\n    return {\"id\": uid}\n\nprint(get_user.__name__, get_user.__doc__)",
        "vi": {
            "prompt": "Đoạn mã decorator bên dưới in ra gì cho `get_user.__name__` và `get_user.__doc__`? Tại sao điều này gây lỗi cho framework như FastAPI hoặc công cụ tạo tài liệu API, và cách sửa chuẩn bằng `@functools.wraps` hoạt động như thế nào?",
            "constraints": [
                "Chạy trên Python 3.11.",
                "Giữ nguyên hành vi nhận mọi `*args, **kwargs` và trả về kết quả gốc."
            ],
            "criteria": [
                ("behavior_explanation", "Dự đoán metadata bị ghi đè bởi `wrapper`", [
                    "In ra `wrapper` và `None` vì `@log_calls` thay thế `get_user` bằng hàm `wrapper`, làm mất `__name__`, `__doc__`, `__wrapped__`."
                ]),
                ("contract_preservation", "Sửa bằng `@functools.wraps(fn)`", [
                    "Gắn `@functools.wraps(fn)` lên `wrapper` để sao chép metadata (`__name__`, `__doc__`, `__annotations__`, `__wrapped__`) từ `fn` sang `wrapper`."
                ]),
                ("test_design", "Kiểm thử cả metadata và kết quả thực thi", [
                    "Assert `get_user.__name__ == 'get_user'`, `get_user.__doc__ == 'Fetch user.'` và `get_user(7) == {'id': 7}`."
                ]),
            ],
            "hints": [
                ("Bản chất Decorator", "`@log_calls` tương đương `get_user = log_calls(get_user)`, khiến tên `get_user` trỏ vào hàm `wrapper`."),
                ("Hệ quả & Giải pháp functools.wraps", "Mất metadata làm hỏng OpenAPI/FastAPI signature inspection; dùng `@functools.wraps(fn)` để bảo toàn `__name__`, `__doc__` và `__wrapped__`."),
                ("Kiểm thử đầy đủ", "Assert cả giá trị trả về của hàm lẫn các thuộc tính `__name__`, `__doc__` sau khi bọc decorator.")
            ],
        },
        "en": {
            "prompt": "What does the snippet print for `get_user.__name__` and `get_user.__doc__`? Why does this break frameworks like FastAPI or doc generators, and how does `@functools.wraps` fix it?",
            "constraints": [
                "Assume Python 3.11.",
                "Preserve forwarding of `*args, **kwargs` and return value."
            ],
            "criteria": [
                ("behavior_explanation", "Identify lost metadata replaced by `wrapper`", [
                    "It prints `wrapper` and `None` because decorating replaces `get_user` with `wrapper`, losing `__name__`, `__doc__`, and `__wrapped__`."
                ]),
                ("contract_preservation", "Preserve metadata with `@functools.wraps(fn)`", [
                    "Apply `@functools.wraps(fn)` to `wrapper` so `__name__`, `__doc__`, `__annotations__`, and `__wrapped__` are copied from `fn`."
                ]),
                ("test_design", "Test both wrapped execution and metadata", [
                    "Assert `get_user.__name__ == 'get_user'`, `get_user.__doc__ == 'Fetch user.'`, and `get_user(7) == {'id': 7}`."
                ]),
            ],
            "hints": [
                ("Decorator Mechanics", "`@log_calls` is syntactic sugar for `get_user = log_calls(get_user)`, rebinding the name to `wrapper`."),
                ("Preserving Introspection", "Frameworks like FastAPI inspect `__name__` and `__wrapped__`; decorate `wrapper` with `@functools.wraps(fn)`."),
                ("Verification", "Assert both the functional return value and `__name__` / `__doc__` after wrapping.")
            ],
        },
    },
    {
        "slug": "dict_hashability_contract",
        "company": "Google / Meta",
        "difficulty": "applied",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class ApiKey:\n    def __init__(self, key_id: str):\n        self.key_id = key_id\n    def __eq__(self, other):\n        return isinstance(other, ApiKey) and self.key_id == other.key_id\n\ncache = {ApiKey(\"k1\"): \"active\"}",
        "vi": {
            "prompt": "Đoạn mã trên ném ra lỗi gì khi chạy `cache = {ApiKey(\"k1\"): \"active\"}`? Giải thích quy tắc hashability của Python khi một class định nghĩa `__eq__` mà không định nghĩa `__hash__`, và cách sửa đúng hợp đồng `dict`/`set` (kể cả gợi ý dùng `dataclass(frozen=True)`).",
            "constraints": [
                "Chạy trên Python 3.11.",
                "Nêu rõ bất biến giữa `__eq__` và `__hash__`."
            ],
            "criteria": [
                ("behavior_explanation", "Giải thích TypeError: unhashable type", [
                    "Khi định nghĩa `__eq__` mà không định nghĩa `__hash__`, Python tự đặt `__hash__ = None` nên đối tượng không thể băm (`TypeError: unhashable type: 'ApiKey'`) khi làm key của `dict`/`set`."
                ]),
                ("contract_preservation", "Cài đặt `__hash__` nhất quán hoặc dùng `frozen=True`", [
                    "Hai đối tượng bằng nhau (`a == b`) bắt buộc phải có `hash(a) == hash(b)`, và trường dùng tính hash phải bất biến (như `@dataclass(frozen=True)` hoặc trả `hash(self.key_id)` với thuộc tính read-only)."
                ]),
                ("test_design", "Kiểm thử tra cứu dict với hai instance khác nhau", [
                    "Tạo `k1 = ApiKey('k1')`, `k2 = ApiKey('k1')`, assert `hash(k1) == hash(k2)`, `k1 == k2` và `cache[k2] == 'active'`."
                ]),
            ],
            "hints": [
                ("Quy tắc __eq__ và __hash__ trong Python", "Trong Python 3, hễ bạn ghi đè `__eq__` mà không ghi đè `__hash__`, lớp sẽ tự động bị đánh dấu không hash được (`__hash__ = None`)."),
                ("Hợp đồng Hashable & Immutability", "Hai object `a == b` phải có `hash(a) == hash(b)`, và giá trị hash không được đổi khi đang nằm trong `dict`/`set` (nên dùng `@dataclass(frozen=True)`)."),
                ("Kiểm thử tra cứu", "Tạo hai instance riêng biệt có cùng `key_id` và kiểm tra tra cứu `dict[k2]` tìm thấy dữ liệu đã lưu qua `k1`.")
            ],
        },
        "en": {
            "prompt": "What exception does `cache = {ApiKey(\"k1\"): \"active\"}` raise? Explain Python's hashability rule when a class overrides `__eq__` without `__hash__`, and how to fix it properly (including `@dataclass(frozen=True)`).",
            "constraints": [
                "Assume Python 3.11.",
                "Explain the `__eq__` / `__hash__` invariant."
            ],
            "criteria": [
                ("behavior_explanation", "Identify unhashable type caused by implicit `__hash__ = None`", [
                    "Overriding `__eq__` without `__hash__` causes Python to set `__hash__ = None`, raising `TypeError: unhashable type` when used as a dict/set key."
                ]),
                ("contract_preservation", "Implement consistent `__hash__` and immutability", [
                    "Equal objects (`a == b`) must have equal hashes (`hash(a) == hash(b)`), and hashed fields must stay immutable (e.g., `@dataclass(frozen=True)`)."
                ]),
                ("test_design", "Test dict lookup across distinct instances", [
                    "Create `k1 = ApiKey('k1')` and `k2 = ApiKey('k1')`, assert `hash(k1) == hash(k2)` and `cache[k2] == 'active'`."
                ]),
            ],
            "hints": [
                ("Python 3 Hashability Rule", "Defining `__eq__` without `__hash__` automatically sets `__hash__ = None`, making instances unhashable."),
                ("Hash Contract & Immutability", "Equal objects must produce identical hashes, and key fields should be immutable (`@dataclass(frozen=True)`)."),
                ("Lookup Test", "Verify two distinct instances with the same `key_id` have equal hashes and retrieve the same `dict` entry.")
            ],
        },
    },
    {
        "slug": "gc_reference_counting",
        "company": "Netflix / Meta",
        "difficulty": "applied",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class Node:\n    def __init__(self):\n        self.peer = None\n\na = Node()\nb = Node()\na.peer = b\nb.peer = a\ndel a, b",
        "vi": {
            "prompt": "Trong CPython, hai cơ chế quản lý bộ nhớ chính là gì? Với đoạn mã tạo vòng tham chiếu `a.peer = b; b.peer = a` rồi `del a, b`, tại sao bộ đếm tham chiếu (Reference Counting) không giải phóng được ngay hai object này, và cơ chế nào của Python sẽ dọn chúng?",
            "constraints": [
                "Xét CPython 3.11.",
                "Phân biệt Reference Counting và Cyclic Garbage Collector (`gc`)."
            ],
            "criteria": [
                ("behavior_explanation", "Giải thích Reference Counting và hạn chế vòng tham chiếu", [
                    "Reference counting giải phóng ngay khi `refcount == 0`, nhưng với vòng tham chiếu `a <-> b`, sau `del a, b` cả hai vẫn có `refcount == 1` nên không bị thu hồi ngay."
                ]),
                ("contract_preservation", "Cơ chế Cyclic GC và cách phòng tránh", [
                    "Cyclic Garbage Collector (`gc` theo thế hệ gen 0/1/2) phát hiện và thu hồi các chu trình cô lập; có thể tránh giữ chu trình bằng `weakref`."
                ]),
                ("test_design", "Kiểm thử thu hồi bằng `weakref` và `gc.collect()`", [
                    "Giữ `weakref.ref(a)` trước khi `del a, b`, xác nhận ref vẫn sống sau `del`, và biến mất (`ref() is None`) sau `gc.collect()`."
                ]),
            ],
            "hints": [
                ("Cơ chế Reference Counting", "CPython chủ yếu dùng Reference Counting: mỗi object đếm số tham chiếu tới nó và bị hủy ngay khi số đếm về 0."),
                ("Vấn đề Vòng tham chiếu & Cyclic GC", "Khi hai object trỏ chéo nhau (`a.peer = b`, `b.peer = a`), `refcount` luôn >= 1 sau `del`; bộ thu gom rác theo chu trình (`gc`) sẽ quét và dọn."),
                ("Kiểm chứng với weakref", "Dùng `weakref.ref` kết hợp `gc.collect()` để kiểm chứng thời điểm thu hồi bộ nhớ.")
            ],
        },
        "en": {
            "prompt": "What are CPython's two primary memory management mechanisms? In the circular reference snippet `a.peer = b; b.peer = a; del a, b`, why does Reference Counting fail to reclaim the objects immediately, and which mechanism collects them?",
            "constraints": [
                "Assume CPython 3.11.",
                "Contrast Reference Counting with the Cyclic Garbage Collector (`gc`)."
            ],
            "criteria": [
                ("behavior_explanation", "Explain Reference Counting and reference cycle limitation", [
                    "Reference counting frees objects immediately at `refcount == 0`, but after `del a, b`, the mutual cycle keeps each object's `refcount == 1`."
                ]),
                ("contract_preservation", "Explain Cyclic GC and `weakref` prevention", [
                    "Python's generational cyclic garbage collector (`gc`, generations 0/1/2) detects and reclaims unreachable cycles; `weakref` prevents cycles proactively."
                ]),
                ("test_design", "Verify collection with `weakref` and `gc.collect()`", [
                    "Hold `weakref.ref(a)`, `del a, b`, assert the weakref stays alive until `gc.collect()`, after which `ref() is None`."
                ]),
            ],
            "hints": [
                ("Reference Counting", "CPython's primary mechanism tracks reference counts and immediately deallocates objects when `refcount` reaches 0."),
                ("Cyclic GC & weakref", "Reference cycles keep `refcount >= 1` after `del`; the generational cyclic `gc` breaks unreachable cycles, or `weakref` avoids creating them."),
                ("Verification", "Use `weakref.ref` and `gc.collect()` to observe deferred cycle collection.")
            ],
        },
    },
    {
        "slug": "asyncio_blocking_event_loop",
        "company": "FastAPI / Uber",
        "difficulty": "applied",
        "source_id": "source.fastapi.readme",
        "code": "import asyncio, time\n\nasync def fetch_data(name: str):\n    time.sleep(2)\n    return name\n\nasync def main():\n    return await asyncio.gather(fetch_data(\"A\"), fetch_data(\"B\"))",
        "vi": {
            "prompt": "Hàm `main()` chạy hai coroutine `fetch_data` qua `asyncio.gather` mất tổng cộng khoảng bao nhiêu giây (2s hay 4s)? Giải thích tại sao `time.sleep(2)` lại làm nghẽn toàn bộ Event Loop đơn luồng của `asyncio`, và cách sửa đúng trong hàm `async def`.",
            "constraints": [
                "Chạy trên Python 3.11.",
                "Áp dụng được cho cả trường hợp I/O đồng bộ bắt buộc (ví dụ `asyncio.to_thread`)."
            ],
            "criteria": [
                ("behavior_explanation", "Dự đoán ~4 giây và giải thích Event Loop bị block", [
                    "Mất ~4 giây vì `time.sleep(2)` là lời gọi đồng bộ chặn luồng (blocking call) trên Event Loop đơn luồng, không nhường quyền (`await`) cho coroutine `B` chạy xen kẽ."
                ]),
                ("contract_preservation", "Thay bằng `await asyncio.sleep(2)` hoặc `asyncio.to_thread`", [
                    "Dùng `await asyncio.sleep(2)` (hoặc `httpx.AsyncClient` cho I/O bất đồng bộ), và nếu buộc phải gọi hàm đồng bộ cũ thì đẩy sang `await asyncio.to_thread(...)`."
                ]),
                ("test_design", "Kiểm thử thời gian tổng ~2 giây thay vì ~4 giây", [
                    "Đo thời gian `asyncio.run(main())` sau khi sửa và xác nhận tổng thời gian `< 3.0s` cho 2 tác vụ 2s chạy đồng thời."
                ]),
            ],
            "hints": [
                ("Kiến trúc Event Loop đơn luồng", "`asyncio` dùng cơ chế đa nhiệm hợp tác (cooperative multitasking) trên 1 thread: coroutine chỉ nhường CPU khi gặp `await`."),
                ("Tác hại của Blocking Call & Cách sửa", "`time.sleep(2)` giữ cứng thread của Event Loop nên chạy tuần tự mất 4s; hãy dùng `await asyncio.sleep(2)` hoặc `await asyncio.to_thread(...)` cho thư viện đồng bộ."),
                ("Kiểm thử độ trễ đồng thời", "Đo wall-clock time của `asyncio.gather(...)` để xác nhận hai tác vụ chạy chồng lấp (~2s).")
            ],
        },
        "en": {
            "prompt": "Approximately how long does `main()` take to finish (2s or 4s)? Explain why `time.sleep(2)` stalls the single-threaded `asyncio` Event Loop, and how to fix it properly inside an `async def` function (including when wrapping legacy blocking code).",
            "constraints": [
                "Assume Python 3.11.",
                "Cover both native async calls and offloading blocking calls (`asyncio.to_thread`)."
            ],
            "criteria": [
                ("behavior_explanation", "Predict ~4s and explain event loop blocking", [
                    "It takes ~4 seconds because `time.sleep(2)` blocks the single event loop thread synchronously without yielding (`await`), preventing `B` from running concurrently."
                ]),
                ("contract_preservation", "Use `await asyncio.sleep(2)` or `asyncio.to_thread`", [
                    "Replace with non-blocking `await asyncio.sleep(2)` (or async I/O clients), or offload unavoidable sync code via `await asyncio.to_thread(...)`."
                ]),
                ("test_design", "Verify concurrent runtime ~2s", [
                    "Measure elapsed wall time of `asyncio.run(main())` after fixing and assert it completes in `< 3.0s`."
                ]),
            ],
            "hints": [
                ("Single-Threaded Event Loop", "`asyncio` uses cooperative multitasking on one thread; coroutines only yield control at `await` points."),
                ("Fixing Blocking Calls", "`time.sleep(2)` blocks the entire loop (~4s total). Use `await asyncio.sleep(2)` or `await asyncio.to_thread(...)` for sync functions."),
                ("Timing Verification", "Measure wall-clock time of `asyncio.gather(...)` to confirm concurrent overlap (~2s).")
            ],
        },
    },
]

