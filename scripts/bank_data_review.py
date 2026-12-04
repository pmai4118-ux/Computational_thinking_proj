"""10 bilingual (VI + EN) Python ai_code_review topics modeled on Big Tech interviews."""

AI_REVIEW_TOPICS = [
    {
        "slug": "asyncio_gather_timeout_leak",
        "company": "Uber / FastAPI",
        "difficulty": "applied",
        "source_id": "source.fastapi.readme",
        "code": "import asyncio\n\nasync def fetch_with_timeout(coro):\n    task = asyncio.create_task(coro)\n    try:\n        return await asyncio.wait_for(asyncio.shield(task), timeout=1.0)\n    except asyncio.TimeoutError:\n        return None",
        "vi": {
            "prompt": "Bạn đang review đoạn mã Python bất đồng bộ do AI gợi ý bên dưới. Hãy chỉ ra lỗi rò rỉ tài nguyên / coroutine khi xảy ra `TimeoutError` (vì sao `task` vẫn tiếp tục chạy ngầm và có thể gây lỗi `Task exception was never retrieved`), đề xuất bản sửa an toàn dùng `asyncio.timeout` hoặc hủy task có `finally` (Python 3.11), và nêu test độc lập.",
            "constraints": [
                "Chạy trên Python 3.11.",
                "Khi timeout, tác vụ nền phải được hủy sạch sẽ, không chạy ngầm vô chủ."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện lỗi rò rỉ task ngầm do `asyncio.shield` không hủy task", [
                    "`asyncio.shield(task)` bảo vệ `task` khỏi bị cancel khi `wait_for` timeout, nhưng khối `except TimeoutError` lại trả về `None` mà không `task.cancel()` hay `await` dọn dẹp -> rò rỉ coroutine/kết nối."
                ]),
                ("contract_preservation", "Sửa bằng `asyncio.timeout(1.0)` hoặc `cancel()` + `await`", [
                    "Bỏ `shield` để `asyncio.timeout(1.0)` (hoặc `asyncio.wait_for(coro, timeout=1.0)`) tự động cancel coroutine khi quá hạn, hoặc gọi `task.cancel(); await asyncio.gather(task, return_exceptions=True)`."
                ]),
                ("test_design", "Thiết kế kiểm thử độc lập xác nhận task bị hủy", [
                    "Tạo coroutine ghi nhận cờ `cancelled = False` trong `except asyncio.CancelledError: cancelled = True`; chạy `fetch_with_timeout` với thời gian > 1s và assert kết quả `None` kèm `cancelled is True`."
                ]),
            ],
            "hints": [
                ("Lỗi rò rỉ Task từ `asyncio.shield`", "`asyncio.shield(task)` cố tình chặn lệnh hủy truyền vào `task`; nếu bạn bắt `TimeoutError` rồi bỏ mặc `task`, nó tiếp tục chạy ngầm và nuốt tài nguyên."),
                ("Cách sửa chuẩn Python 3.11", "Dùng trực tiếp `async with asyncio.timeout(1.0): return await coro` (hoặc `wait_for` không bọc `shield`) để đảm bảo `CancelledError` hủy sạch coroutine."),
                ("Kiểm thử CancelledError", "Trong test, dùng coroutine chậm bắt `asyncio.CancelledError` để xác nhận coroutine thật sự nhận tín hiệu hủy sau khi timeout.")
            ],
        },
        "en": {
            "prompt": "Review the AI-suggested Python `asyncio` snippet below. Identify the resource/coroutine leak on `TimeoutError` (why `task` keeps running detached and risks `Task exception was never retrieved`), propose a safe Python 3.11 fix (`asyncio.timeout` or explicit cancellation), and design an independent test.",
            "constraints": [
                "Assume Python 3.11.",
                "Timed-out background tasks must be cleanly cancelled rather than leaked."
            ],
            "criteria": [
                ("failure_analysis", "Identify leaked background task caused by uncancelled `shield`", [
                    "`asyncio.shield(task)` prevents `wait_for` from cancelling `task` on timeout, and the `except` block returns `None` without cancelling or awaiting cleanup, leaking the task."
                ]),
                ("contract_preservation", "Fix with `asyncio.timeout(1.0)` or explicit cancel-and-await", [
                    "Remove `shield` and use `async with asyncio.timeout(1.0):` (or `wait_for(coro, 1.0)`), or explicitly call `task.cancel()` and `await` it in `finally`."
                ]),
                ("test_design", "Test that timed-out coroutine receives `CancelledError`", [
                    "Run a slow coroutine that records `cancelled = True` on `asyncio.CancelledError` and assert both `None` return and `cancelled is True`."
                ]),
            ],
            "hints": [
                ("Task Leak via `asyncio.shield`", "`asyncio.shield(task)` blocks cancellation from reaching `task`; returning `None` leaves `task` running orphaned in the event loop."),
                ("Python 3.11 Fix", "Use `async with asyncio.timeout(1.0):` directly (without `shield`) or explicitly `task.cancel()` and await cleanup."),
                ("Cancellation Test", "Verify inside a slow test coroutine that `asyncio.CancelledError` is raised and handled on timeout.")
            ],
        },
    },
    {
        "slug": "mutable_class_attribute_bug",
        "company": "Meta / Grab",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "class UserSession:\n    permissions: list[str] = []\n\n    def __init__(self, username: str):\n        self.username = username\n\n    def grant(self, perm: str):\n        self.permissions.append(perm)",
        "vi": {
            "prompt": "Review đoạn mã class `UserSession` do AI sinh ra bên dưới. Chỉ ra lỗi bảo mật/dữ liệu nghiêm trọng khi hai người dùng `u1 = UserSession('alice')` và `u2 = UserSession('bob')` cùng gọi `grant(...)`, đề xuất sửa đúng (dùng `__init__` hoặc `dataclasses.field(default_factory=list)`), và nêu kiểm thử độc lập.",
            "constraints": [
                "Mỗi `UserSession` phải có danh sách quyền độc lập.",
                "Chạy trên Python 3.11."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện thuộc tính class mutable bị dùng chung giữa mọi instance", [
                    "`permissions = []` là class attribute gắn trên lớp `UserSession`, không phải instance attribute; `self.permissions.append(perm)` sửa trực tiếp list dùng chung khiến mọi user chia sẻ quyền của nhau."
                ]),
                ("contract_preservation", "Chuyển vào `__init__` hoặc `field(default_factory=list)`", [
                    "Khởi tạo `self.permissions: list[str] = []` bên trong `__init__` (hoặc dùng `@dataclass` với `field(default_factory=list)`)."
                ]),
                ("test_design", "Kiểm thử hai instance độc lập quyền", [
                    "Tạo `u1` và `u2`, gọi `u1.grant('admin')`, assert `'admin' in u1.permissions`, `'admin' not in u2.permissions` và `u1.permissions is not u2.permissions`."
                ]),
            ],
            "hints": [
                ("Class Attribute vs Instance Attribute", "Khai báo `permissions = []` ở cấp class tạo ra một list duy nhất dùng chung cho mọi object được khởi tạo từ class đó."),
                ("Cách sửa chuẩn", "Chuyển `self.permissions = []` vào trong `__init__` hoặc sử dụng `@dataclass` với `field(default_factory=list)`."),
                ("Kiểm thử độc lập giữa 2 User", "Tạo `u1` và `u2`, cấp quyền `'admin'` cho `u1` và xác nhận `u2.permissions` vẫn rỗng `[]`.")
            ],
        },
        "en": {
            "prompt": "Review the AI-generated `UserSession` class below. Identify the serious data/security leak when two users `u1 = UserSession('alice')` and `u2 = UserSession('bob')` call `grant(...)`, propose the proper fix (`__init__` or `field(default_factory=list)`), and write an independent test.",
            "constraints": [
                "Each `UserSession` instance must own an independent permissions list.",
                "Assume Python 3.11."
            ],
            "criteria": [
                ("failure_analysis", "Identify shared mutable class attribute across instances", [
                    "`permissions = []` is a class attribute shared by all instances; `self.permissions.append(perm)` mutates the shared list, leaking permissions between users."
                ]),
                ("contract_preservation", "Initialize per-instance list in `__init__` or `default_factory`", [
                    "Assign `self.permissions: list[str] = []` inside `__init__`, or use `@dataclass` with `field(default_factory=list)`."
                ]),
                ("test_design", "Verify isolation across separate instances", [
                    "Create `u1` and `u2`, call `u1.grant('admin')`, assert `'admin' in u1.permissions` and `u2.permissions == []`."
                ]),
            ],
            "hints": [
                ("Class vs Instance Attribute", "Defining `permissions = []` at class body level creates one shared list for every `UserSession` instance."),
                ("Proper Fix", "Initialize `self.permissions = []` inside `__init__` or use `@dataclass` with `field(default_factory=list)`."),
                ("Isolation Test", "Grant `'admin'` to `u1` and assert `u2.permissions` remains `[]` and `u1.permissions is not u2.permissions`.")
            ],
        },
    },
    {
        "slug": "n_plus_one_loop_query",
        "company": "Shopee / Stripe",
        "difficulty": "applied",
        "source_id": "source.fastapi.readme",
        "code": "@app.get(\"/orders\")\ndef list_orders(db: Session = Depends(get_db)):\n    orders = db.query(Order).limit(50).all()\n    return [\n        {\"id\": o.id, \"email\": db.query(User).get(o.user_id).email}\n        for o in orders\n    ]",
        "vi": {
            "prompt": "Bạn đang review endpoint FastAPI do AI gợi ý bên dưới. Hãy chỉ ra hai lỗi nghiêm trọng (lỗi hiệu năng N+1 queries trong vòng lặp và lỗi tiềm ẩn `AttributeError` khi user bị xóa / `None`), viết lại cách truy vấn tối ưu, và nêu kiểm thử độc lập.",
            "constraints": [
                "Endpoint cần trả danh sách tối đa 50 đơn hàng.",
                "Nếu không tìm thấy user tương ứng, trả `email: None` thay vì crash 500."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện lỗi N+1 query và lỗi `None.email`", [
                    "Vòng lặp gọi `db.query(User).get(...)` cho từng order tạo ra 1 + 50 câu SQL.",
                    "Nếu `get(...)` trả về `None` sẽ văng `AttributeError: 'NoneType' object has no attribute 'email'`."
                ]),
                ("contract_preservation", "Sửa bằng `JOIN` hoặc `IN` / `selectinload` và xử lý `None`", [
                    "Gom thành 1 câu `LEFT OUTER JOIN` (hoặc 1 query `WHERE User.id.in_(user_ids)` / `selectinload`) và xử lý an toàn `user.email if user else None`."
                ]),
                ("test_design", "Kiểm thử số query O(1) và trường hợp order mồ côi user", [
                    "Test với nhiều order (đếm SQL queries `<= 2`) và test 1 order có `user_id` không tồn tại trả `email: None` HTTP 200."
                ]),
            ],
            "hints": [
                ("Hai lỗi ẩn trong List Comprehension", "Ngoài lỗi hiệu năng N+1 query do gọi `db.query(User)` trong vòng lặp, `.get(...)` còn có thể trả `None` gây `AttributeError`."),
                ("Chiến lược JOIN / Batch Lookup", "Dùng `LEFT JOIN` (hoặc thu thập tập `user_ids` truy vấn 1 lần bằng `IN` rồi map vào dict) kèm kiểm tra `None`."),
                ("Kiểm thử độc lập", "Assert số lượng SQL queries không tăng theo `len(orders)` và kiểm tra trường hợp `user` không tồn tại trả `email: None`.")
            ],
        },
        "en": {
            "prompt": "Review this AI-suggested FastAPI endpoint. Identify both the N+1 query performance defect inside the loop and the potential `AttributeError` when a user is missing (`None`), write the optimized safe query, and design independent tests.",
            "constraints": [
                "Endpoint returns up to 50 orders.",
                "Missing user records must yield `email: None` instead of crashing with HTTP 500."
            ],
            "criteria": [
                ("failure_analysis", "Identify N+1 loop queries and null dereference", [
                    "Querying `User` inside the list comprehension executes 1 + 50 SQL queries.",
                    "If `get(o.user_id)` returns `None`, `.email` raises `AttributeError`."
                ]),
                ("contract_preservation", "Fix with `LEFT JOIN` / batch `IN` query and null check", [
                    "Use a single `LEFT OUTER JOIN` (or batch `WHERE User.id.in_(...)` / `selectinload`) and safely return `user.email if user else None`."
                ]),
                ("test_design", "Test constant query count and orphan order case", [
                    "Assert SQL query count is `<= 2` across 10+ orders and an order with missing user returns `email: None` with 200 OK."
                ]),
            ],
            "hints": [
                ("Two Defects in the Loop", "Querying inside the loop triggers N+1 SQL calls, and accessing `.email` without checking `None` crashes on missing users."),
                ("Batching / JOIN Fix", "Use `LEFT JOIN` or a single `IN` lookup dictionary, and guard `user.email if user else None`."),
                ("Independent Tests", "Assert total SQL queries stay `<= 2` and test an order whose `user_id` has no matching `User` row.")
            ],
        },
    },
    {
        "slug": "jwt_none_algorithm_bypass",
        "company": "Stripe / OWASP",
        "difficulty": "applied",
        "source_id": "source.owasp.query_parameterization",
        "code": "import jwt\n\ndef verify_token(token: str, secret: str) -> dict:\n    return jwt.decode(token, secret, options={\"verify_signature\": False})",
        "vi": {
            "prompt": "Bạn đang review hàm xác thực JWT do AI gợi ý bên dưới (sử dụng `PyJWT`). Hãy chỉ ra lỗ hổng bảo mật nghiêm trọng khiến kẻ tấn công có thể giả mạo bất kỳ `user_id` / `role=admin` nào, viết bản sửa chuẩn an toàn theo khuyến nghị OWASP, và nêu kiểm thử độc lập.",
            "constraints": [
                "Thuật toán ký hợp lệ duy nhất của hệ thống là `HS256`.",
                "Token hết hạn hoặc sai chữ ký phải bị từ chối bằng exception."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện `verify_signature: False` và thiếu allowlist `algorithms`", [
                    "`verify_signature: False` tắt hoàn toàn kiểm tra chữ ký số, cho phép hacker sửa payload thành `admin` hoặc dùng thuật toán `alg: none` để vượt qua xác thực."
                ]),
                ("contract_preservation", "Bật xác thực chữ ký và khóa cứng `algorithms=['HS256']`", [
                    "Gọi `jwt.decode(token, secret, algorithms=[\"HS256\"])` (bật `verify_signature` và `verify_exp` mặc định, truyền tường minh danh sách `algorithms` cho phép)."
                ]),
                ("test_design", "Kiểm thử token hợp lệ, chữ ký giả, `alg: none` và hết hạn", [
                    "Test token ký đúng `HS256` thành công; token sửa payload, token `alg: none` và token hết hạn `exp` đều bị ném `jwt.InvalidTokenError`."
                ]),
            ],
            "hints": [
                ("Lỗ hổng tắt xác thực chữ ký", "`verify_signature: False` khiến `jwt.decode` giải mã Base64 mà không hề kiểm chứng token có thật sự do server ký hay không."),
                ("Quy tắc OWASP JWT Allowlist", "Bắt buộc bật kiểm tra chữ ký, kiểm tra hạn `exp` và chỉ định tường minh `algorithms=[\"HS256\"]` để chặn tấn công đổi thuật toán (`alg: none` hoặc algorithm confusion)."),
                ("Kiểm thử bảo mật độc lập", "Viết test cho 4 ca: token hợp lệ, token bị sửa 1 ký tự chữ ký, token `alg: none` và token hết hạn.")
            ],
        },
        "en": {
            "prompt": "Review this AI-suggested JWT verification helper using `PyJWT`. Identify the critical authentication bypass vulnerability allowing attackers to forge arbitrary `user_id` or `role=admin` claims, write an OWASP-compliant fix, and design independent security tests.",
            "constraints": [
                "Only `HS256` signed tokens are accepted.",
                "Expired or tampered tokens must raise an error."
            ],
            "criteria": [
                ("failure_analysis", "Identify disabled signature check and missing `algorithms` allowlist", [
                    "`verify_signature: False` disables cryptographic verification entirely, letting attackers forge payloads or submit `alg: none` tokens."
                ]),
                ("contract_preservation", "Enforce signature verification and explicit `algorithms=['HS256']`", [
                    "Use `jwt.decode(token, secret, algorithms=[\"HS256\"])` with signature and expiration verification enabled."
                ]),
                ("test_design", "Test valid, tampered, `alg: none`, and expired tokens", [
                    "Assert valid `HS256` passes while tampered payload, `alg: none`, and expired `exp` tokens raise `jwt.InvalidTokenError`."
                ]),
            ],
            "hints": [
                ("Disabled Signature Verification", "`verify_signature: False` accepts any base64 payload without checking the cryptographic signature."),
                ("OWASP Algorithm Allowlist", "Enable signature & expiration checks and pass `algorithms=[\"HS256\"]` explicitly to block `alg: none` and key confusion attacks."),
                ("Security Test Cases", "Test valid HS256, tampered signature, `alg: none`, and expired token rejection.")
            ],
        },
    },
    {
        "slug": "float_money_precision_bug",
        "company": "Stripe / Grab",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def split_payment(total: float, tax_rate: float) -> float:\n    return round(total * (1 + tax_rate), 2)\n\nprint(0.1 + 0.2 == 0.3)",
        "vi": {
            "prompt": "Review đoạn mã tính tiền tệ dùng kiểu `float` do AI gợi ý. Giải thích vì sao `0.1 + 0.2 == 0.3` trả về `False` trong Python (sai số nhị phân IEEE 754) và vì sao `round(..., 2)` không giải quyết triệt để lỗi làm tròn tích lũy trong kế toán, đề xuất bản sửa chuẩn (`Decimal` hoặc đơn vị nguyên nhỏ nhất như xu/đồng), và nêu kiểm thử.",
            "constraints": [
                "Yêu cầu chính xác tuyệt đối với phép cộng/nhân tiền tệ và thuế.",
                "Chạy trên Python 3.11."
            ],
            "criteria": [
                ("failure_analysis", "Giải thích sai số dấu phẩy động IEEE 754 và rủi ro làm tròn", [
                    "Số thập phân như `0.1`, `0.2` không biểu diễn chính xác trong hệ nhị phân IEEE 754, gây sai lệch khi so sánh bằng `==` hoặc cộng dồn hàng nghìn giao dịch."
                ]),
                ("contract_preservation", "Sửa bằng `decimal.Decimal` (từ chuỗi) hoặc số nguyên `int` (cents/đồng)", [
                    "Dùng `Decimal(str_value)` kết hợp `quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)` (hoặc lưu toàn bộ tiền bằng `int` theo đơn vị nhỏ nhất)."
                ]),
                ("test_design", "Kiểm thử độ chính xác với `0.1 + 0.2` và làm tròn ngân hàng", [
                    "Assert `Decimal('0.1') + Decimal('0.2') == Decimal('0.3')` và kiểm thử phép tính thuế với làm tròn xác định."
                ]),
            ],
            "hints": [
                ("Bản chất IEEE 754 Binary Float", "Các số như `0.1` là tuần hoàn vô hạn trong hệ nhị phân, nên `0.1 + 0.2` thực tế bằng `0.30000000000000004`."),
                ("Giải pháp Decimal hoặc Integer Minor Units", "Khởi tạo `Decimal(\"0.1\")` từ chuỗi `str` (tránh `Decimal(0.1)` truyền float vào!) hoặc tính toàn bộ bằng `int` (cents/VND)."),
                ("Kiểm thử làm tròn kế toán", "Test cộng nhiều giao dịch nhỏ `0.01` và kiểm chứng kết quả khớp chính xác với `.quantize(...)`.")
            ],
        },
        "en": {
            "prompt": "Review this AI-suggested money calculation using Python `float`. Explain why `0.1 + 0.2 == 0.3` is `False` (IEEE 754 binary floating-point representation) and why `round(..., 2)` fails under cumulative accounting operations, propose a proper fix (`Decimal` from strings or integer minor units), and write tests.",
            "constraints": [
                "Financial totals and taxes require exact decimal precision.",
                "Assume Python 3.11."
            ],
            "criteria": [
                ("failure_analysis", "Explain IEEE 754 binary representation error", [
                    "Base-10 fractions like `0.1` and `0.2` cannot be represented exactly in binary IEEE 754 floats, causing equality mismatches and rounding drift."
                ]),
                ("contract_preservation", "Use `decimal.Decimal` (from strings) or integer minor units", [
                    "Construct `Decimal` from strings (`Decimal('0.1')`) with `.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)` or store integer cents."
                ]),
                ("test_design", "Verify exact decimal arithmetic and rounding", [
                    "Assert `Decimal('0.1') + Decimal('0.2') == Decimal('0.3')` and test tax calculation rounding on boundary cents."
                ]),
            ],
            "hints": [
                ("IEEE 754 Binary Float Limit", "Decimal `0.1` is repeating in binary, making `0.1 + 0.2` equal `0.30000000000000004`."),
                ("Decimal / Minor Units Fix", "Pass strings to `Decimal('0.1')` (never raw floats) and apply `.quantize(...)`, or store integer cents."),
                ("Precision Tests", "Assert exact equality on `0.1 + 0.2` and verify boundary rounding behavior.")
            ],
        },
    },
    {
        "slug": "bare_except_swallowing_errors",
        "company": "Google / Meta",
        "difficulty": "foundational",
        "source_id": "source.cpython.faq.mutable_defaults",
        "code": "def load_config(path: str) -> dict:\n    try:\n        with open(path) as f:\n            return json.load(f)\n    except:\n        return {}",
        "vi": {
            "prompt": "Review đoạn mã `load_config` do AI gợi ý bên dưới. Chỉ ra 2 lỗi nghiêm trọng của câu lệnh `except:` trần (bắt cả `BaseException` như `KeyboardInterrupt`/`SystemExit`, đồng thời nuốt luôn lỗi cú pháp JSON hỏng hoặc `NameError: name 'json' is not defined` thành dict rỗng `{}`), viết bản sửa đúng chuẩn, và nêu kiểm thử.",
            "constraints": [
                "Chỉ fallback `{}` khi file không tồn tại (`FileNotFoundError`).",
                "JSON hỏng (`json.JSONDecodeError`) hoặc lỗi hệ thống phải báo lỗi tường minh."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện lỗi bắt `BaseException` và nuốt lỗi ngầm", [
                    "`except:` trần bắt cả `KeyboardInterrupt`, `SystemExit`, `asyncio.CancelledError` và che giấu lỗi `NameError` (thiếu `import json`) hay `JSONDecodeError` bằng `{}`."
                ]),
                ("contract_preservation", "Bắt ngoại lệ cụ thể (`FileNotFoundError`) và ghi log/raise lỗi khác", [
                    "Thêm `import json`, chỉ bắt `except FileNotFoundError: return {}` (và log/raise rõ ràng nếu `JSONDecodeError` hoặc `PermissionError`)."
                ]),
                ("test_design", "Kiểm thử file thiếu vs file JSON hỏng", [
                    "Test file chưa tồn tại trả `{}`; test file chứa JSON sai cú pháp `{bad` phải ném `json.JSONDecodeError` chứ không nuốt lỗi."
                ]),
            ],
            "hints": [
                ("Nguy hiểm của Bare `except:`", "`except:` bắt mọi thứ kế thừa `BaseException` (gồm cả `Ctrl+C` `KeyboardInterrupt`, `SystemExit`, và lỗi typo `NameError` như quên `import json`)."),
                ("Bắt đúng ngoại lệ theo hợp đồng", "Chỉ bắt đúng `FileNotFoundError` để trả `{}`; mọi lỗi hỏng dữ liệu (`JSONDecodeError`) phải để nổi lên hoặc xử lý rõ ràng."),
                ("Kiểm thử phân tách lỗi", "Kiểm tra 2 trường hợp riêng: file không tồn tại trả `{}` và file chứa chuỗi rác ném `JSONDecodeError`.")
            ],
        },
        "en": {
            "prompt": "Review this AI-suggested `load_config` snippet. Identify two critical flaws of the bare `except:` clause (catching `BaseException` like `KeyboardInterrupt`/`SystemExit` and silently swallowing malformed JSON or even `NameError` for missing `import json` as `{}`), write the proper fix, and design tests.",
            "constraints": [
                "Return `{}` only when the file does not exist (`FileNotFoundError`).",
                "Corrupt JSON (`json.JSONDecodeError`) or unexpected bugs must raise explicitly."
            ],
            "criteria": [
                ("failure_analysis", "Identify bare `except:` catching `BaseException` and hiding bugs", [
                    "Bare `except:` catches `KeyboardInterrupt`, `SystemExit`, and `NameError` (missing `import json`) or `JSONDecodeError`, silently returning `{}`."
                ]),
                ("contract_preservation", "Catch specific `FileNotFoundError` only", [
                    "Import `json`, catch only `except FileNotFoundError: return {}`, and allow `JSONDecodeError` / `OSError` to surface."
                ]),
                ("test_design", "Test missing file vs corrupt JSON", [
                    "Assert missing path returns `{}`, while invalid JSON `{bad` raises `json.JSONDecodeError`."
                ]),
            ],
            "hints": [
                ("Why Bare `except:` Is Dangerous", "Bare `except:` catches `BaseException` (`KeyboardInterrupt`, `SystemExit`) and masks bugs like missing `import json`."),
                ("Targeted Exception Handling", "Catch only `FileNotFoundError` for the `{}` fallback so corrupt JSON raises `JSONDecodeError`."),
                ("Test Coverage", "Test missing file -> `{}` and malformed JSON file -> `JSONDecodeError`.")
            ],
        },
    },
    {
        "slug": "path_traversal_file_upload",
        "company": "OWASP / Amazon",
        "difficulty": "applied",
        "source_id": "source.owasp.query_parameterization",
        "code": "import os\nfrom fastapi.responses import FileResponse\n\nBASE_DIR = \"/var/app/uploads\"\n\n@app.get(\"/download\")\ndef download_file(filename: str):\n    path = os.path.join(BASE_DIR, filename)\n    return FileResponse(path)",
        "vi": {
            "prompt": "Review endpoint tải file FastAPI do AI gợi ý bên dưới. Chỉ ra lỗ hổng bảo mật Path Traversal nghiêm trọng (kể cả bẫy `os.path.join` khi `filename` bắt đầu bằng `/` như `/etc/passwd` hoặc chứa `../../`), viết bản sửa an toàn dùng `pathlib.Path.resolve()` + `is_relative_to`, và nêu test độc lập.",
            "constraints": [
                "Chỉ cho phép đọc file nằm trực tiếp bên trong `BASE_DIR`.",
                "Từ chối bằng HTTP 400/403 nếu đường dẫn thoát ra ngoài `BASE_DIR`."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện lỗ hổng Path Traversal và bẫy `os.path.join`", [
                    "`os.path.join(BASE_DIR, \"../../etc/passwd\")` hoặc `os.path.join(BASE_DIR, \"/etc/passwd\")` (tham số 2 là absolute path) bỏ qua hoàn toàn `BASE_DIR`, cho phép đọc tệp nhạy cảm của hệ thống."
                ]),
                ("contract_preservation", "Chuẩn hóa bằng `Path.resolve()` và kiểm tra `is_relative_to(base)`", [
                    "Dùng `base = Path(BASE_DIR).resolve()`, `target = (base / filename).resolve()` và kiểm tra `if not target.is_relative_to(base): raise HTTPException(400/403)` (kèm `target.is_file()`)."
                ]),
                ("test_design", "Kiểm thử file hợp lệ, `../` và đường dẫn tuyệt đối `/etc/passwd`", [
                    "Test `filename='report.pdf'` thành công; test `'../secret.txt'` và `'/etc/passwd'` đều bị chặn với 400/403."
                ]),
            ],
            "hints": [
                ("Hai đường tấn công Path Traversal", "Kẻ tấn công có thể truyền `'../../etc/passwd'` hoặc truyền thẳng `'/etc/passwd'` (trong Python, `os.path.join(base, '/etc/passwd')` bỏ luôn `base`!)."),
                ("Cách chặn chuẩn với pathlib", "Gọi `.resolve()` trên cả `base` và `(base / filename)` để khử hết `..` và symlink, rồi kiểm tra `target.is_relative_to(base)`."),
                ("Kiểm thử bảo mật", "Kiểm thử cả 3 payload: `'report.txt'` (200), `'../../etc/passwd'` (400/403), và `'/etc/passwd'` (400/403).")
            ],
        },
        "en": {
            "prompt": "Review this AI-suggested FastAPI file download endpoint. Identify the critical Path Traversal vulnerability (including `os.path.join` discarding `BASE_DIR` on leading `/` like `/etc/passwd` as well as `../../`), write a safe fix using `Path.resolve()` and `is_relative_to()`, and design independent tests.",
            "constraints": [
                "Only files strictly inside `BASE_DIR` may be served.",
                "Reject escaping paths with HTTP 400 or 403."
            ],
            "criteria": [
                ("failure_analysis", "Identify Path Traversal via `..` and `os.path.join` absolute path trap", [
                    "`../../etc/passwd` escapes `BASE_DIR`, and `os.path.join(BASE_DIR, '/etc/passwd')` discards `BASE_DIR` completely, exposing arbitrary host files."
                ]),
                ("contract_preservation", "Canonicalize with `Path.resolve()` and verify `is_relative_to`", [
                    "Compute `base = Path(BASE_DIR).resolve()`, `target = (base / filename).resolve()`, and reject unless `target.is_relative_to(base)` and `target.is_file()`."
                ]),
                ("test_design", "Test valid filename, `../`, and absolute path `/etc/passwd`", [
                    "Verify valid file inside `BASE_DIR` succeeds, while `'../secret.txt'` and `'/etc/passwd'` return 400/403."
                ]),
            ],
            "hints": [
                ("Path Traversal & os.path.join Trap", "Both `../../` segments and leading `/` absolute paths (`os.path.join(base, '/etc/passwd')`) escape `BASE_DIR`."),
                ("Canonicalization Fix", "Resolve both `base` and `(base / filename)` with `.resolve()` and assert `target.is_relative_to(base)`."),
                ("Security Tests", "Test a normal relative file (200) alongside `../secret.txt` and `/etc/passwd` (blocked 400/403).")
            ],
        },
    },
    {
        "slug": "unbounded_in_memory_read",
        "company": "Netflix / Uber",
        "difficulty": "applied",
        "source_id": "source.fastapi.readme",
        "code": "@app.get(\"/export/audit-logs\")\ndef export_logs():\n    with open(\"/var/log/audit.csv\", \"r\") as f:\n        content = f.read()\n    return Response(content=content, media_type=\"text/csv\")",
        "vi": {
            "prompt": "Review endpoint xuất CSV log do AI gợi ý bên dưới. Chỉ ra rủi ro OOM Crash (Out of Memory) và nghẽn RAM khi file log lớn tới hàng GB (hoặc nhiều user tải cùng lúc), đề xuất sửa bằng `StreamingResponse` + generator đọc theo từng khối/dòng (chunk), và nêu kiểm thử.",
            "constraints": [
                "Endpoint chạy trong FastAPI trên server có RAM giới hạn 512 MB.",
                "Giữ nguyên định dạng CSV và `media_type=\"text/csv\"`."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện lỗi nạp toàn bộ file vào RAM (`f.read()`)", [
                    "`f.read()` nạp trọn bộ file vào một chuỗi `str` trong RAM; chỉ cần file 1 GB hoặc vài request tải song song là process bị OOM kill."
                ]),
                ("contract_preservation", "Sửa bằng `StreamingResponse` + generator đọc theo chunk", [
                    "Dùng hàm generator mở file và `yield` từng chunk nhỏ (ví dụ `64 KB` hoặc từng dòng) truyền vào `StreamingResponse(..., media_type=\"text/csv\")` để giữ bộ nhớ `O(1)`."
                ]),
                ("test_design", "Kiểm thử nội dung streaming và bộ nhớ ổn định", [
                    "Tạo file test lớn nhiều dòng/chunk, gọi endpoint và xác nhận toàn bộ nội dung khớp nguyên vẹn qua streaming chunks."
                ]),
            ],
            "hints": [
                ("Rủi ro OOM từ `f.read()`", "Nạp nguyên file vào biến `content` tốn RAM tỷ lệ thuận với kích thước file × số người đang tải."),
                ("Giải pháp StreamingResponse + Generator", "Trả về `StreamingResponse(iter_chunks(), media_type=\"text/csv\")` với generator đọc từng đoạn `64 KB` (`f.read(65536)`)."),
                ("Kiểm thử Streaming", "Xác nhận response trả header `text/csv` và nội dung ghép từ các chunk khớp 100% file gốc.")
            ],
        },
        "en": {
            "prompt": "Review this AI-suggested FastAPI CSV export endpoint. Identify the OOM crash risk when logs grow to gigabytes or concurrent downloads occur, propose a fix using `StreamingResponse` with a chunked generator, and design an independent test.",
            "constraints": [
                "FastAPI server runs in a 512 MB RAM container.",
                "Preserve `text/csv` media type and exact file contents."
            ],
            "criteria": [
                ("failure_analysis", "Identify unbounded `f.read()` memory buffering", [
                    "`f.read()` loads the entire file into RAM per request; large files or concurrent downloads quickly trigger an OOM kill."
                ]),
                ("contract_preservation", "Stream chunks in O(1) memory via `StreamingResponse`", [
                    "Wrap file reading in a generator yielding fixed-size chunks (e.g., 64 KB) and pass it to `StreamingResponse(..., media_type=\"text/csv\")`."
                ]),
                ("test_design", "Verify streamed payload integrity", [
                    "Create a multi-chunk test CSV, request `/export/audit-logs`, and assert the streamed body equals the original file bytes."
                ]),
            ],
            "hints": [
                ("Unbounded Read OOM Risk", "`f.read()` buffers the full file in RAM for every concurrent download."),
                ("StreamingResponse Fix", "Use `StreamingResponse` over a generator that yields fixed `64 KB` chunks (`f.read(65536)`)."),
                ("Stream Integrity Test", "Verify `text/csv` response and exact byte-for-byte content across multi-chunk output.")
            ],
        },
    },
    {
        "slug": "blocking_requests_in_async_route",
        "company": "FastAPI / Uber",
        "difficulty": "applied",
        "source_id": "source.fastapi.readme",
        "code": "import requests\n\n@app.get(\"/proxy/weather\")\nasync def get_weather(city: str):\n    resp = requests.get(f\"https://api.weather.example/v1?q={city}\", timeout=5)\n    return resp.json()",
        "vi": {
            "prompt": "Review route FastAPI `async def` do AI gợi ý bên dưới. Chỉ ra 2 lỗi nghiêm trọng: (1) dùng thư viện đồng bộ `requests.get` bên trong `async def` làm đơ toàn bộ Event Loop, và (2) nội suy chuỗi `city` chưa encode URL dễ gây lỗi tham số/injection; viết bản sửa chuẩn (`httpx.AsyncClient` + `params={}`), và nêu kiểm thử.",
            "constraints": [
                "Route bắt buộc giữ là `async def` để phục vụ hàng trăm kết nối đồng thời.",
                "Xử lý an toàn ký tự đặc biệt như `&` hoặc khoảng trắng trong `city`."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện blocking I/O trên Event Loop và lỗ hổng ghép URL", [
                    "`requests.get` là blocking I/O đồng bộ chạy ngay trên Event Loop của `async def`, khiến toàn bộ request khác bị đứng chờ cho tới khi `requests.get` xong.",
                    "Ghép f-string `?q={city}` không URL-encode có thể làm hỏng query hoặc chèn thêm tham số (`city='Hanoi&admin=true'`)."
                ]),
                ("contract_preservation", "Sửa bằng `httpx.AsyncClient` và truyền `params={\"q\": city}`", [
                    "Dùng `async with httpx.AsyncClient(timeout=5.0) as client: resp = await client.get(url, params={\"q\": city})` (hoặc chuyển route sang `def` nếu bắt buộc dùng sync)."
                ]),
                ("test_design", "Kiểm thử không block concurrency và encode query params", [
                    "Gửi song song 2 request (với mock/transport trễ 0.5s) xác nhận tổng thời gian ~0.5s; test `city='a&b=1'` được encode thành `q=a%26b%3D1`."
                ]),
            ],
            "hints": [
                ("Hai lỗi trong route `async def`", "(1) `requests.get()` chặn cứng Event Loop đơn luồng; (2) ghép f-string `q={city}` bỏ qua URL encoding."),
                ("Giải pháp chuẩn FastAPI", "Dùng `await client.get(..., params={\"q\": city})` với `httpx.AsyncClient` (hoặc `aiohttp`) để không chặn Event Loop và tự động escape tham số."),
                ("Kiểm thử song song & Encoding", "Chạy đồng thời nhiều request để đo thời gian chồng lấp, và kiểm tra `city='a&b=1'` không sinh thêm query key mới.")
            ],
        },
        "en": {
            "prompt": "Review this AI-suggested FastAPI `async def` route. Identify two major defects: (1) calling synchronous `requests.get` inside `async def` blocks the entire Event Loop, and (2) raw f-string URL interpolation of `city` risks query injection/encoding bugs; provide the proper fix (`httpx.AsyncClient` + `params={}`) and tests.",
            "constraints": [
                "Route must remain `async def` for high concurrency.",
                "Safely encode special characters like `&` or spaces in `city`."
            ],
            "criteria": [
                ("failure_analysis", "Identify Event Loop blocking and raw URL interpolation", [
                    "`requests.get` performs blocking I/O inside `async def`, stalling the single event loop for all concurrent clients.",
                    "Interpolating `f'?q={city}'` without encoding lets `city='x&admin=1'` inject extra query parameters."
                ]),
                ("contract_preservation", "Fix with `httpx.AsyncClient` and `params={'q': city}`", [
                    "Use `async with httpx.AsyncClient(timeout=5.0) as client: resp = await client.get(url, params={\"q\": city})`."
                ]),
                ("test_design", "Test non-blocking concurrency and URL encoding", [
                    "Issue concurrent requests against a delayed mock transport (~0.5s total, not 1.0s) and verify `city='a&b=1'` encodes safely."
                ]),
            ],
            "hints": [
                ("Two Defects in Async Route", "`requests.get` blocks the event loop thread, and raw f-string interpolation skips URL query escaping."),
                ("FastAPI Async Fix", "Switch to `httpx.AsyncClient` with `await client.get(url, params={\"q\": city})`."),
                ("Concurrency & Encoding Tests", "Assert overlapping concurrent execution time and verify `a&b=1` stays inside `q` as `%26`.")
            ],
        },
    },
    {
        "slug": "missing_constant_time_hmac",
        "company": "Stripe / OWASP",
        "difficulty": "applied",
        "source_id": "source.owasp.query_parameterization",
        "code": "import hmac, hashlib\n\ndef is_valid_signature(secret: bytes, body: bytes, sig_header: str) -> bool:\n    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()\n    return expected == sig_header",
        "vi": {
            "prompt": "Review hàm kiểm tra chữ ký HMAC webhook do AI gợi ý bên dưới. Giải thích lỗ hổng bảo mật Timing Attack khi so sánh chữ ký bằng toán tử `==` thông thường (cũng như lỗi nếu `sig_header` không phải chuỗi hex hợp lệ/None), đề xuất bản sửa chuẩn OWASP bằng `hmac.compare_digest`, và nêu kiểm thử.",
            "constraints": [
                "Chữ ký hợp lệ dùng HMAC-SHA256 dạng hex lowercase.",
                "Thời gian so sánh không được rò rỉ thông tin số byte khớp đầu tiên."
            ],
            "criteria": [
                ("failure_analysis", "Phát hiện Timing Attack do `==` dừng sớm theo từng byte", [
                    "Toán tử `==` so sánh chuỗi từ trái sang phải và dừng ngay tại ký tự đầu tiên khác nhau; kẻ tấn công đo thời gian phản hồi thống kê có thể dò từng ký tự chữ ký hợp lệ."
                ]),
                ("contract_preservation", "Sửa bằng `hmac.compare_digest` với kiểu nhất quán", [
                    "Kiểm tra `isinstance(sig_header, str)` và so sánh thời gian hằng số bằng `hmac.compare_digest(expected, sig_header.lower())` (hoặc encode UTF-8 trước khi so sánh)."
                ]),
                ("test_design", "Kiểm thử chữ ký đúng, sai 1 ký tự, sai độ dài và `None`", [
                    "Test chữ ký HMAC thật trả `True`, chữ ký lệch ký tự cuối trả `False`, độ dài khác hoặc `None`/rỗng trả `False` không crash."
                ]),
            ],
            "hints": [
                ("Cơ chế Timing Side-Channel của `==`", "So sánh chuỗi thông thường `==` thoát sớm ngay khi gặp byte lệch đầu tiên, làm rò rỉ độ dài tiền tố khớp qua độ trễ thời gian."),
                ("Hàm Constant-Time của Python", "Dùng `hmac.compare_digest(expected, sig_header)` để thực hiện so sánh trong thời gian cố định không phụ thuộc vị trí sai."),
                ("Kiểm thử biên an toàn", "Kiểm thử chữ ký hợp lệ, sai ký tự đầu/cuối, chuỗi rỗng và đầu vào không hợp lệ.")
            ],
        },
        "en": {
            "prompt": "Review this AI-suggested webhook HMAC signature validator. Explain the Timing Attack vulnerability caused by standard `==` string comparison (and edge cases like invalid/empty headers), provide the OWASP-recommended fix using `hmac.compare_digest`, and design tests.",
            "constraints": [
                "Valid signatures are lowercase HMAC-SHA256 hex digests.",
                "Comparison time must not leak matching prefix length."
            ],
            "criteria": [
                ("failure_analysis", "Identify timing side-channel from short-circuit `==`", [
                    "`==` short-circuits on the first mismatched character, allowing statistical timing attacks to recover valid HMAC bytes iteratively."
                ]),
                ("contract_preservation", "Use constant-time `hmac.compare_digest`", [
                    "Validate `isinstance(sig_header, str)` and compare with `hmac.compare_digest(expected, sig_header)`."
                ]),
                ("test_design", "Test valid, single-char mismatch, wrong length, and empty/invalid header", [
                    "Assert genuine HMAC returns `True`, tampered last/first char returns `False`, and empty/wrong-length strings return `False` cleanly."
                ]),
            ],
            "hints": [
                ("Timing Attack on `==`", "Standard `==` exits early at the first differing byte, leaking prefix match information via response timing."),
                ("Constant-Time Comparison", "Replace `==` with `hmac.compare_digest(expected, sig_header)` from Python's standard `hmac` module."),
                ("Boundary Tests", "Test valid signature, 1-char mismatch, different-length string, and empty input.")
            ],
        },
    },
]

