"""10 bilingual (VI + EN) Python backend technical_case topics modeled on Big Tech interviews."""

TECHNICAL_CASE_TOPICS = [
    {
        "slug": "idempotent_payment_webhook",
        "company": "Stripe",
        "difficulty": "applied",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "Hệ thống thanh toán (kiểu Stripe) gửi webhook `payment.succeeded` tới backend Python của bạn với cơ chế at-least-once. Khi mạng chập chờn, cùng một `event_id` bị gửi lặp lại 2 lần song song khiến khách hàng bị cộng tiền ví 2 lần. Hãy phân tích nguyên nhân, thiết kế cơ chế xử lý Idempotent an toàn trong Database Transaction, và nêu cách kiểm thử.",
            "constraints": [
                "Nhiều worker backend cùng kết nối một PostgreSQL database.",
                "Nếu cộng tiền ví thất bại thì bản ghi ghi nhận đã xử lý sự kiện cũng phải rollback."
            ],
            "criteria": [
                ("failure_analysis", "Phân tích lỗi trùng lặp do at-least-once và race condition", [
                    "Nhà cung cấp webhook gửi lại khi timeout/lỗi mạng; kiểm tra `SELECT` trước khi `INSERT` không nguyên tử nên hai request song song đều vượt qua."
                ]),
                ("invariant_preservation", "Thiết kế Idempotency Key với UNIQUE constraint và transaction", [
                    "Tạo bảng `processed_events(event_id TEXT PRIMARY KEY / UNIQUE)` và chèn `event_id` trong cùng DB transaction với thao tác cộng ví; nếu vi phạm UNIQUE thì rollback/bỏ qua và trả HTTP 200."
                ]),
                ("test_design", "Kiểm thử gửi trùng tuần tự và song song", [
                    "Gửi cùng `event_id` hai lần (tuần tự và đồng thời), xác nhận số dư ví chỉ tăng đúng 1 lần và trạng thái rollback nếu bước cộng ví lỗi."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Nhiều worker Python dùng chung PostgreSQL.", "Webhook giao nhận theo chuẩn at-least-once."],
                "core_invariants": ["Mỗi event_id chỉ làm thay đổi số dư tối đa một lần.", "Bảng dấu vết và số dư nằm trong cùng ranh giới transaction."],
                "decision_focus": ["Ràng buộc UNIQUE ở tầng DB thay cho check-then-act ở ứng dụng.", "Trả HTTP 200 OK cho sự kiện đã xử lý để bên gửi ngừng retry."],
                "reference_notes": ["Tham khảo Stripe idempotency & System Design Primer."]
            },
            "hints": [
                ("Bản chất At-Least-Once Delivery", "Hệ thống phân tán luôn có thể gửi cùng một webhook nhiều lần; kiểm tra bằng `SELECT` thông thường vẫn bị race condition khi hai request tới cùng lúc."),
                ("Chiến lược Idempotency Key ở tầng DB", "Dùng bảng lưu `event_id` có khóa `UNIQUE` hoặc `PRIMARY KEY` và thực hiện `INSERT` trong cùng transaction với cập nhật số dư."),
                ("Xử lý lỗi & Kiểm thử", "Bắt `IntegrityError` để trả 200 OK mà không cộng tiền lại, và kiểm thử kịch bản 2 request đồng thời cùng `event_id`.")
            ],
        },
        "en": {
            "prompt": "A payment provider (like Stripe) delivers `payment.succeeded` webhooks with at-least-once semantics. During network retries, the same `event_id` arrives twice concurrently, crediting a user's wallet twice. Analyze the failure, design a database-backed idempotent handler, and describe concurrency tests.",
            "constraints": [
                "Multiple Python backend workers share one PostgreSQL database.",
                "If crediting the wallet fails, the processed-event record must also roll back."
            ],
            "criteria": [
                ("failure_analysis", "Analyze at-least-once duplicate delivery and race condition", [
                    "Retries occur on timeouts; a non-atomic `SELECT` check before `INSERT` lets two concurrent workers both process the event."
                ]),
                ("invariant_preservation", "Enforce DB UNIQUE constraint inside the same transaction", [
                    "Insert `event_id` into a `processed_events` table with a `UNIQUE` constraint inside the same transaction as the wallet update; catch unique violation and return HTTP 200."
                ]),
                ("test_design", "Test sequential and concurrent duplicate deliveries", [
                    "Send the same `event_id` twice concurrently and verify the wallet increases once, plus verify rollback when wallet update fails."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Multiple Python workers share one PostgreSQL database.", "At-least-once webhook delivery."],
                "core_invariants": ["Each event_id mutates wallet balance at most once.", "Deduplication record and wallet update share one atomic transaction."],
                "decision_focus": ["Use DB UNIQUE constraints rather than application-level check-then-act.", "Return 200 OK on duplicates to stop retries."],
                "reference_notes": ["Adapted from System Design Primer and Stripe webhook patterns."]
            },
            "hints": [
                ("At-Least-Once Concept", "Webhooks may be retried on network timeouts; a separate `SELECT` check still races under concurrent requests."),
                ("Database Idempotency Key Strategy", "Store `event_id` in a table with a `UNIQUE` constraint inside the exact same DB transaction as the balance update."),
                ("Error & Concurrency Testing", "Catch `IntegrityError` to return HTTP 200 without double-crediting, and test two parallel deliveries of the same `event_id`.")
            ],
        },
    },
    {
        "slug": "cache_aside_invalidation",
        "company": "Netflix",
        "difficulty": "applied",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "API lấy thông tin phim/sản phẩm (kiểu Netflix) có tỷ lệ đọc/ghi 100:1 đang quá tải PostgreSQL. Nhóm đề xuất thêm Redis Cache-Aside. Hãy trình bày luồng đọc/ghi Cache-Aside, phân tích nguy cơ dữ liệu cũ (stale data) hoặc Cache Stampede khi cache hết hạn đồng loạt, và nêu cách kiểm thử.",
            "constraints": [
                "Nhiều instance FastAPI dùng chung một cụm Redis và PostgreSQL.",
                "Chấp nhận eventual consistency trong vài giây nhưng không được kẹt dữ liệu cũ vĩnh viễn."
            ],
            "criteria": [
                ("failure_analysis", "Phân tích bất đồng bộ cache-DB và Cache Stampede", [
                    "Nếu ghi DB xong mà quên xóa cache hoặc ghi cache trước DB dưới tải cao, cache bị giữ dữ liệu cũ; khi hot key hết TTL cùng lúc gây thundering herd / stampede vào DB."
                ]),
                ("invariant_preservation", "Thiết kế Cache-Aside an toàn với TTL và xóa cache sau khi commit", [
                    "Đọc: hit Redis trả ngay, miss đọc DB rồi nạp Redis kèm TTL. Ghi: cập nhật DB trước rồi `DEL` key Redis (delete-on-write) + jitter TTL hoặc singleflight/lock chống stampede."
                ]),
                ("test_design", "Kiểm thử hit/miss và invalidation sau khi cập nhật", [
                    "Kiểm thử đọc lần 1 (miss DB -> nạp cache), đọc lần 2 (hit Redis không query DB), cập nhật DB (cache bị xóa) và đọc lần 3 nhận dữ liệu mới."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Read-heavy 100:1 workload.", "Shared Redis and PostgreSQL."],
                "core_invariants": ["TTL bounds maximum staleness.", "Write path updates DB before invalidating cache."],
                "decision_focus": ["Invalidate (DEL) rather than blindly overwriting cache under concurrency.", "Mitigate hot-key stampede via jittered TTL or locking."],
                "reference_notes": ["Adapted from System Design Primer caching section."]
            },
            "hints": [
                ("Luồng Cache-Aside", "Ứng dụng chịu trách nhiệm đọc Redis trước; khi cache miss thì query DB rồi ghi vào Redis kèm TTL."),
                ("Chiến lược Invalidation & Chống Stampede", "Khi cập nhật dữ liệu, ưu tiên update DB rồi xóa key cache (`DEL`) thay vì update cache trực tiếp; thêm random TTL jitter để tránh hết hạn đồng loạt."),
                ("Kiểm thử Hit/Miss/Invalidation", "Đếm số lượt gọi DB trong test để xác nhận cache hit không chạm DB và bản ghi mới xuất hiện ngay sau khi cập nhật.")
            ],
        },
        "en": {
            "prompt": "A read-heavy (100:1) video/product metadata API (like Netflix) is overloading PostgreSQL. Your team proposes adding a Redis Cache-Aside layer. Explain the read/write Cache-Aside flow, analyze stale data and Cache Stampede risks, and design tests.",
            "constraints": [
                "Multiple FastAPI instances share Redis and PostgreSQL.",
                "Short bounded staleness is acceptable, but stale cache must never persist indefinitely."
            ],
            "criteria": [
                ("failure_analysis", "Analyze cache-DB staleness and Cache Stampede", [
                    "Concurrent writes or stale-update ordering can leave old data in Redis; simultaneous TTL expiration on a hot key triggers a thundering herd against PostgreSQL."
                ]),
                ("invariant_preservation", "Design Cache-Aside with DB-first write invalidation and TTL", [
                    "Read: check Redis, on miss read DB and populate Redis with TTL. Write: commit DB first, then `DEL` cache key; use TTL jitter or per-key locking for stampedes."
                ]),
                ("test_design", "Test cache hit, miss, and write invalidation", [
                    "Verify miss populates cache, second read hits Redis without DB query, update invalidates key, and third read returns updated data."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["100:1 read-heavy API.", "Shared Redis and PostgreSQL."],
                "core_invariants": ["Bounded staleness via TTL.", "DB is source of truth."],
                "decision_focus": ["Delete-on-write invalidation.", "TTL jitter / lock for stampede protection."],
                "reference_notes": ["Adapted from System Design Primer."]
            },
            "hints": [
                ("Cache-Aside Flow", "The application checks Redis first; on a miss, it queries PostgreSQL and writes the result to Redis with a TTL."),
                ("Invalidation & Stampede Strategy", "Update the DB first and delete (`DEL`) the cache key rather than racing cache writes; add TTL jitter or singleflight locking."),
                ("Testing Cache Behavior", "Assert DB query count stays 0 on cache hits and fresh data is returned immediately after a write.")
            ],
        },
    },
    {
        "slug": "rate_limiter_api_gateway",
        "company": "Stripe / Uber",
        "difficulty": "applied",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "Cần thiết kế bộ giới hạn tần suất (Rate Limiter) cho API Python cho phép tối đa 100 request/phút mỗi `api_key` trên hệ thống nhiều server. Vì sao lưu bộ đếm trong `dict` của từng process Python lại bị sai, chọn giải pháp phân tán nào với Redis (và thuật toán Token Bucket / Sliding Window), và kiểm thử ra sao?",
            "constraints": [
                "Hệ thống chạy nhiều worker FastAPI sau Load Balancer.",
                "Không được để race condition khi tăng bộ đếm khiến vượt ngưỡng 100."
            ],
            "criteria": [
                ("failure_analysis", "Phân tích lỗi bộ đếm cục bộ và race condition", [
                    "Mỗi worker có RAM riêng nên bộ đếm `dict` không chia sẻ được (N worker thành N*100); nếu đọc-kiểm tra-tăng rời rạc trên Redis vẫn bị vượt ngưỡng khi request tới song song."
                ]),
                ("invariant_preservation", "Thiết kế Rate Limiter nguyên tử trên Redis", [
                    "Dùng Redis dùng chung kết hợp Lua script (hoặc `INCR` + `EXPIRE` / Sorted Set Sliding Window nguyên tử) để kiểm tra và ghi nhận request trong một bước atomic, trả HTTP `429 Too Many Requests` kèm `Retry-After`."
                ]),
                ("test_design", "Kiểm thử ngưỡng giới hạn và cửa sổ thời gian mới", [
                    "Gửi 100 request hợp lệ (200), request thứ 101 trả 429, và sau khi hết cửa sổ thời gian gửi lại thành công."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Multi-worker FastAPI behind Load Balancer.", "Shared Redis instance."],
                "core_invariants": ["Total accepted requests per key per window <= limit."],
                "decision_focus": ["Centralized atomic Redis operations (Lua / ZSET / INCR).", "HTTP 429 response contract."],
                "reference_notes": ["Adapted from System Design Primer rate limiting."]
            },
            "hints": [
                ("Hạn chế của In-Memory Dict", "Khi chạy nhiều worker/container, mỗi process giữ một `dict` riêng khiến giới hạn bị nhân lên theo số worker."),
                ("Chiến lược Atomic Redis", "Dùng Redis làm kho đếm tập trung với Lua script hoặc Sliding Window (Sorted Set) để thao tác kiểm tra + tăng bộ đếm diễn ra nguyên tử."),
                ("Kiểm thử ranh giới 100 & 101", "Kiểm tra request thứ 100 vẫn thành công, request thứ 101 trả HTTP 429 và reset đúng sau hết cửa sổ.")
            ],
        },
        "en": {
            "prompt": "Design an API Rate Limiter in Python allowing at most 100 requests/minute per `api_key` across multiple app servers. Why does an in-process Python `dict` fail, which Redis-backed atomic algorithm (Token Bucket / Sliding Window) prevents races, and how do you test it?",
            "constraints": [
                "Multiple FastAPI workers behind a Load Balancer.",
                "Concurrent bursts must not exceed the 100-request cap."
            ],
            "criteria": [
                ("failure_analysis", "Explain per-process state split and non-atomic increment races", [
                    "In-memory dicts are isolated per worker (effectively allowing N*100 requests); non-atomic read-then-increment on Redis allows burst overruns."
                ]),
                ("invariant_preservation", "Use atomic Redis operations and 429 contract", [
                    "Centralize counters in Redis using an atomic Lua script (Token Bucket or Sliding Window ZSET) and return HTTP `429 Too Many Requests` with `Retry-After`."
                ]),
                ("test_design", "Test boundary 100 vs 101 and window reset", [
                    "Send 100 requests (all succeed), 101st returns 429, and requests succeed again after window expiry."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Multiple FastAPI workers behind Load Balancer.", "Shared Redis."],
                "core_invariants": ["Accepted requests per key per window <= 100."],
                "decision_focus": ["Atomic Redis Lua/ZSET rate limiting.", "HTTP 429 + Retry-After."],
                "reference_notes": ["Adapted from System Design Primer."]
            },
            "hints": [
                ("Why Local Dicts Fail", "Each worker process has separate memory, multiplying the effective rate limit by the number of workers."),
                ("Atomic Redis Strategy", "Use a centralized Redis store with an atomic Lua script (or Sliding Window Sorted Set) so check-and-increment cannot race."),
                ("Boundary Tests", "Test the 100th request passes, the 101st returns 429, and the limit resets after the window expires.")
            ],
        },
    },
    {
        "slug": "url_shortener_collision",
        "company": "Meta / TinyURL",
        "difficulty": "applied",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "Thiết kế backend cho dịch vụ rút gọn liên kết (URL Shortener kiểu TinyURL). Phân tích rủi ro trùng mã ngắn (hash collision) nếu băm URL bằng MD5/SHA256 rồi cắt 7 ký tự đầu, đề xuất cách sinh mã ngắn duy nhất không đụng độ (Base62 / Counter hoặc kiểm tra UNIQUE), và cách tối ưu truy vấn redirect `GET /{code}`.",
            "constraints": [
                "Tỷ lệ đọc (redirect) lớn hơn ghi (tạo link) gấp 100 lần.",
                "Hai URL khác nhau tuyệt đối không được trỏ cùng một mã ngắn."
            ],
            "criteria": [
                ("failure_analysis", "Phân tích nguy cơ đụng độ khi cắt ngắn hash", [
                    "Cắt 7 ký tự hash có thể gây đụng độ (Birthday Paradox), dẫn đến ghi đè link người khác nếu không kiểm tra tồn tại hoặc không có khóa UNIQUE."
                ]),
                ("invariant_preservation", "Sinh mã Base62 duy nhất & tối ưu đọc", [
                    "Dùng ID tăng dần/sequence hoặc UUID mã hóa Base62 kèm cột `short_code UNIQUE` (xử lý retry nếu random collision), trả HTTP `301`/`302` và cache các mã hot trên Redis."
                ]),
                ("test_design", "Kiểm thử tạo mã, chống đụng độ và redirect", [
                    "Test tạo 2 URL khác nhau sinh 2 mã riêng, truy cập `GET /{code}` trả về 301/302 đúng `Location`, và mã không tồn tại trả 404."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["100:1 read/write ratio.", "PostgreSQL + Redis cache."],
                "core_invariants": ["Each short_code maps to at most one target URL."],
                "decision_focus": ["Base62 encoding or DB UNIQUE constraint + collision retry.", "Redis cache for hot redirects."],
                "reference_notes": ["Adapted from System Design Primer TinyURL."]
            },
            "hints": [
                ("Nguy cơ cắt ngắn Hash", "Cắt 6–7 ký tự từ MD5/SHA256 có thể sinh cùng mã cho hai URL khác nhau (hash collision)."),
                ("Chiến lược Base62 & UNIQUE", "Sinh mã từ ID duy nhất sang Base62 (hoặc random kèm ràng buộc `UNIQUE` trong DB và retry khi trùng) cùng Redis cache cho luồng redirect."),
                ("Kiểm thử Redirect & 404", "Kiểm tra `Location` header khi redirect thành công, tính duy nhất của `short_code` và HTTP 404 khi mã không tồn tại.")
            ],
        },
        "en": {
            "prompt": "Design the backend for a URL Shortener (TinyURL). Analyze the collision risk of truncating MD5/SHA256 hashes to 7 characters, propose a collision-safe short code generation strategy (Base62 sequence or UNIQUE + retry), and explain how to scale `GET /{code}` redirects.",
            "constraints": [
                "Read-to-write ratio is 100:1.",
                "Two distinct URLs must never overwrite each other's short code."
            ],
            "criteria": [
                ("failure_analysis", "Analyze truncated hash collision risk", [
                    "Truncating hashes to 7 chars risks collisions (Birthday Paradox), which silently corrupts mappings unless checked with a DB UNIQUE constraint."
                ]),
                ("invariant_preservation", "Ensure unique Base62 code generation and cached reads", [
                    "Encode a unique sequence/counter into Base62 (or random + DB `UNIQUE` retry), return HTTP `301`/`302` redirects, and cache hot codes in Redis."
                ]),
                ("test_design", "Test uniqueness, redirect location, and 404 handling", [
                    "Verify distinct URLs yield distinct codes, `GET /{code}` returns 301/302 with expected `Location`, and unknown codes return 404."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["100:1 read/write ratio.", "SQL DB + Redis cache."],
                "core_invariants": ["Bijective/unique mapping per short_code."],
                "decision_focus": ["Base62 sequence or UNIQUE constraint.", "Caching hot redirects."],
                "reference_notes": ["Adapted from System Design Primer."]
            },
            "hints": [
                ("Truncated Hash Collision", "Taking the first 7 characters of a hash can collide across different URLs, risking overwrites."),
                ("Base62 & DB UNIQUE Strategy", "Encode a monotonic DB/Snowflake ID in Base62 (or enforce a `UNIQUE` index with retry), and cache hot redirects in Redis."),
                ("Redirect & 404 Tests", "Assert `301`/`302` `Location` header for valid codes, uniqueness across distinct URLs, and `404` for missing codes.")
            ],
        },
    },
    {
        "slug": "n_plus_one_orm_query",
        "company": "Shopee / Grab",
        "difficulty": "applied",
        "source_id": "source.c03.concurrent_inventory",
        "vi": {
            "prompt": "Một endpoint FastAPI lấy danh sách 100 đơn hàng gần nhất kèm tên khách hàng bằng SQLAlchemy ORM bất ngờ tạo ra tới 101 câu truy vấn SQL (1 query lấy 100 đơn + 100 query lấy từng khách hàng). Hãy giải thích bản chất lỗi N+1 query (lazy loading), đề xuất cách sửa bằng Eager Loading (`joinedload` / `selectinload`), và nêu cách test đếm số query.",
            "constraints": [
                "Sử dụng SQLAlchemy 2.0 trên PostgreSQL/SQLite.",
                "Không làm sai lệch kết quả JSON trả về."
            ],
            "criteria": [
                ("failure_analysis", "Giải thích cơ chế Lazy Loading gây N+1 queries", [
                    "Truy vấn đầu lấy N đơn hàng; khi serialize từng đơn lại truy cập `order.customer`, ORM mặc định lazy-load kích hoạt thêm N câu `SELECT` riêng lẻ."
                ]),
                ("invariant_preservation", "Áp dụng Eager Loading (`selectinload` / `joinedload`)", [
                    "Dùng `.options(selectinload(Order.customer))` (2 queries tổng cộng) hoặc `joinedload` (1 query `JOIN`) để nạp sẵn quan hệ trước khi trả kết quả."
                ]),
                ("test_design", "Kiểm thử số lượng SQL queries thực thi", [
                    "Gắn event listener `before_cursor_execute` trong SQLAlchemy để đếm số query: assert tổng số query <= 2 thay vì 101."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["SQLAlchemy ORM with relational DB.", "List endpoint returning parent + child fields."],
                "core_invariants": ["Query count stays O(1) independent of page size N."],
                "decision_focus": ["selectinload / joinedload eager loading.", "Query count regression test."],
                "reference_notes": ["Relational ORM performance pattern."]
            },
            "hints": [
                ("Nguyên nhân Lazy Loading", "Khi ORM truy cập thuộc tính quan hệ (`order.customer`) bên trong vòng lặp, mỗi lần truy cập phát sinh thêm 1 câu `SELECT` mới."),
                ("Giải pháp Eager Loading", "Gắn `.options(selectinload(Order.customer))` hoặc `joinedload` ngay lúc query danh sách để gom thành 1–2 câu SQL cố định."),
                ("Test đếm số Query", "Dùng SQLAlchemy engine event hook để đếm tổng số lệnh SQL chạy trong một request và assert không tăng theo `N`.")
            ],
        },
        "en": {
            "prompt": "A FastAPI endpoint fetching 100 recent orders with customer names via SQLAlchemy ORM issues 101 SQL queries (1 for orders + 100 for customers). Explain why default lazy loading causes this N+1 query problem, how to fix it with eager loading (`selectinload` / `joinedload`), and how to test query counts.",
            "constraints": [
                "Assume SQLAlchemy 2.0 with PostgreSQL/SQLite.",
                "Preserve identical JSON response data."
            ],
            "criteria": [
                ("failure_analysis", "Explain lazy loading causing N+1 queries", [
                    "The initial query loads N orders; accessing `order.customer` per item during serialization triggers N separate `SELECT` queries."
                ]),
                ("invariant_preservation", "Apply eager loading (`selectinload` or `joinedload`)", [
                    "Use `.options(selectinload(Order.customer))` (2 total queries) or `joinedload` (1 `JOIN` query) to prefetch related rows."
                ]),
                ("test_design", "Verify constant query count via SQL listener", [
                    "Attach SQLAlchemy `before_cursor_execute` listener in tests and assert query count is `<= 2` regardless of N."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["SQLAlchemy ORM.", "Parent-child list serialization."],
                "core_invariants": ["O(1) query count with respect to list size N."],
                "decision_focus": ["selectinload vs joinedload.", "Automated query-count assertion."],
                "reference_notes": ["Relational database optimization."]
            },
            "hints": [
                ("Lazy Loading Cause", "Accessing `order.customer` lazily inside a serialization loop fires one extra `SELECT` per row."),
                ("Eager Loading Fix", "Add `.options(selectinload(Order.customer))` or `joinedload` so all customers load in 1–2 total queries."),
                ("Query-Count Test", "Use a SQLAlchemy `before_cursor_execute` hook to assert total queries stay constant as N grows.")
            ],
        },
    },
    {
        "slug": "optimistic_vs_pessimistic_lock",
        "company": "Amazon",
        "difficulty": "applied",
        "source_id": "source.c03.concurrent_inventory",
        "vi": {
            "prompt": "Hệ thống đặt ghế sự kiện/vé máy bay cần xử lý hai người dùng cùng bấm đặt một ghế `seat_id=12A` tại cùng thời điểm. Hãy so sánh hai chiến lược Khóa bi quan (`SELECT ... FOR UPDATE`) và Khóa lạc quan (dùng cột `version`), khi nào nên chọn cách nào, và nêu cách kiểm thử.",
            "constraints": [
                "Cơ sở dữ liệu PostgreSQL dùng chung.",
                "Một ghế chỉ được đặt thành công bởi tối đa một người."
            ],
            "criteria": [
                ("failure_analysis", "Nhận diện xung đột đặt trùng ghế (Lost Update)", [
                    "Nếu cả hai giao dịch đọc `status='available'` cùng lúc rồi cùng `UPDATE`, giao dịch sau ghi đè giao dịch trước khiến bán trùng ghế."
                ]),
                ("invariant_preservation", "So sánh Pessimistic (`FOR UPDATE`) vs Optimistic (`version`)", [
                    "Pessimistic khóa dòng ngay khi đọc, phù hợp tranh chấp cao (flash sale). Optimistic đọc không khóa rồi `UPDATE ... WHERE version = :v AND status = 'available'`, kiểm tra `rowcount == 1`, phù hợp tranh chấp thấp để tránh giữ khóa lâu."
                ]),
                ("test_design", "Kiểm thử tranh chấp hai luồng và xác nhận `rowcount`", [
                    "Chạy 2 transaction đồng thời tranh chấp cùng `seat_id`: xác nhận chỉ 1 luồng `rowcount == 1` thành công, luồng còn lại nhận lỗi xung đột/retry."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["PostgreSQL shared across workers."],
                "core_invariants": ["At most one booking succeeds per seat."],
                "decision_focus": ["Trade-off between FOR UPDATE contention and optimistic version retry."],
                "reference_notes": ["Adapted from PostgreSQL Chapter 13 MVCC."]
            },
            "hints": [
                ("Nguy cơ Lost Update", "Đọc trạng thái ghế trước rồi ghi đè mà không có khóa hay kiểm tra điều kiện sẽ cho phép hai người đặt cùng một ghế."),
                ("So sánh Bi quan vs Lạc quan", "Khóa bi quan (`SELECT ... FOR UPDATE`) chặn các luồng khác ngay từ lúc đọc (tốt khi tranh chấp dày đặc); Khóa lạc quan dùng cột `version` trong `WHERE` và kiểm tra `rowcount` (tốt khi ít xung đột)."),
                ("Kiểm thử đồng thời", "Dùng 2 thread với `Barrier` cùng đặt `seat_id=12A` và kiểm tra đúng 1 booking tồn tại.")
            ],
        },
        "en": {
            "prompt": "A ticket booking system must handle two users attempting to reserve the same seat `seat_id=12A` simultaneously. Compare Pessimistic Locking (`SELECT ... FOR UPDATE`) and Optimistic Locking (`version` column), explain when to use each, and design concurrency tests.",
            "constraints": [
                "Shared PostgreSQL database.",
                "At most one user may successfully book the seat."
            ],
            "criteria": [
                ("failure_analysis", "Identify Lost Update race on concurrent booking", [
                    "Without locking or conditional updates, two transactions both read `available` and overwrite each other."
                ]),
                ("invariant_preservation", "Contrast Pessimistic (`FOR UPDATE`) vs Optimistic (`version`)", [
                    "Pessimistic locks the row during read (best for high contention). Optimistic checks `WHERE version = :v AND status = 'available'` and verifies `rowcount == 1` (best for low contention)."
                ]),
                ("test_design", "Test concurrent booking and conflict handling", [
                    "Run two concurrent threads booking `12A`; assert exactly one succeeds (`rowcount == 1`) and the other receives a conflict error."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Shared PostgreSQL database."],
                "core_invariants": ["Single successful reservation per seat."],
                "decision_focus": ["Contention trade-off between FOR UPDATE and version CAS."],
                "reference_notes": ["Adapted from PostgreSQL MVCC documentation."]
            },
            "hints": [
                ("Lost Update Problem", "Separate read-then-write updates allow two concurrent bookings to overwrite one another."),
                ("Pessimistic vs Optimistic", "`SELECT ... FOR UPDATE` serializes at read time (high contention); optimistic `WHERE version = :v` avoids holding locks (low contention) and checks `rowcount == 1`."),
                ("Concurrency Test", "Synchronize two threads with a `Barrier` to book `12A` and assert only one succeeds.")
            ],
        },
    },
    {
        "slug": "outbox_pattern_consistency",
        "company": "Uber / Stripe",
        "difficulty": "applied",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "Service Python thực hiện tạo đơn hàng trong PostgreSQL rồi ngay sau đó bắn event `order.created` sang Kafka/RabbitMQ. Nếu DB đã commit nhưng mạng gửi Kafka bị sập (hoặc gửi Kafka xong mà DB rollback), dữ liệu giữa hai hệ thống bị lệch nhau (Dual-Write problem). Đề xuất giải pháp Transactional Outbox và cách kiểm thử.",
            "constraints": [
                "Không dùng Two-Phase Commit (2PC) phân tán giữa DB và Broker.",
                "Bảo đảm event cuối cùng phải được gửi đi nếu đơn hàng đã commit."
            ],
            "criteria": [
                ("failure_analysis", "Phân tích lỗi Dual-Write giữa DB và Message Broker", [
                    "DB và Kafka là hai hệ thống độc lập nên không có giao dịch nguyên tử chung; lỗi mạng giữa hai bước gây mất event hoặc phát event ma."
                ]),
                ("invariant_preservation", "Thiết kế mẫu Transactional Outbox", [
                    "Ghi bảng `orders` và bảng `outbox_events` trong cùng một PostgreSQL transaction; một worker nền (hoặc CDC) đọc `outbox_events` chưa gửi để publish sang Kafka kèm Idempotency ở phía consumer."
                ]),
                ("test_design", "Kiểm thử kịch bản sập broker và rollback DB", [
                    "Test khi DB rollback -> bảng `outbox_events` không có dòng nào (không phát event ma); khi Kafka sập tạm thời -> event vẫn nằm trong `outbox_events` và được gửi bù khi Kafka sống lại."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["PostgreSQL + Kafka/RabbitMQ.", "No distributed 2PC."],
                "core_invariants": ["Committed orders always produce an outbox event; rolled-back orders never do."],
                "decision_focus": ["Transactional Outbox table + asynchronous relay.", "At-least-once relay with consumer idempotency."],
                "reference_notes": ["Microservice data consistency pattern."]
            },
            "hints": [
                ("Vấn đề Dual-Write", "Commit DB và publish message là hai hành động mạng tách rời nhau nên một cái có thể thành công còn cái kia thất bại."),
                ("Chiến lược Transactional Outbox", "Lưu bản ghi sự kiện vào bảng `outbox` nằm ngay trong cùng PostgreSQL transaction với đơn hàng, sau đó dùng relay worker gửi bất đồng bộ."),
                ("Kiểm thử Failure Recovery", "Giả lập Kafka mất kết nối và giả lập DB rollback để xác minh không có event ma và event được gửi bù thành công.")
            ],
        },
        "en": {
            "prompt": "A Python service inserts an order into PostgreSQL and then publishes `order.created` to Kafka/RabbitMQ. If Kafka fails after DB commit (or DB rolls back after publishing), state diverges (Dual-Write problem). Propose the Transactional Outbox pattern and how to test failure recovery.",
            "constraints": [
                "No distributed Two-Phase Commit (2PC) across DB and broker.",
                "Committed orders must eventually emit their event."
            ],
            "criteria": [
                ("failure_analysis", "Explain Dual-Write atomicity gap", [
                    "DB and message broker do not share an atomic transaction; crashing between steps causes lost events or phantom events."
                ]),
                ("invariant_preservation", "Design Transactional Outbox + async relay", [
                    "Write `orders` and `outbox_events` in one atomic PostgreSQL transaction; a background relay/CDC publishes pending rows to Kafka with idempotent consumers."
                ]),
                ("test_design", "Test broker outage and DB rollback", [
                    "Verify rolled-back orders leave no outbox row, and broker outage keeps the row pending until relay succeeds on recovery."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["PostgreSQL + Kafka/RabbitMQ."],
                "core_invariants": ["Event emission is atomically tied to DB commit."],
                "decision_focus": ["Transactional Outbox table + relay."],
                "reference_notes": ["Adapted from System Design Primer reliability patterns."]
            },
            "hints": [
                ("Dual-Write Failure", "Writing to PostgreSQL and publishing to Kafka separately lacks atomicity across network boundaries."),
                ("Transactional Outbox", "Insert the event into an `outbox` table within the same DB transaction as the order, then relay asynchronously."),
                ("Failure Recovery Tests", "Simulate a DB rollback (no outbox row) and a temporary broker failure (event persists and retries).")
            ],
        },
    },
    {
        "slug": "db_connection_pool_exhaustion",
        "company": "Grab / Shopee",
        "difficulty": "applied",
        "source_id": "source.postgres.mvcc.deadlocks",
        "vi": {
            "prompt": "Dịch vụ Python FastAPI bị treo toàn bộ API và báo lỗi `TimeoutError: QueuePool limit of size 10 overflow 10 reached` khi lưu lượng tăng nhẹ. Kiểm tra cho thấy một endpoint đang giữ DB connection trong lúc gọi HTTP ra API thanh toán bên thứ ba chậm mất 15 giây. Hãy phân tích nguyên nhân cạn kiệt Connection Pool, cách khắc phục, và cách kiểm thử.",
            "constraints": [
                "Pool size giới hạn 20 kết nối tối đa.",
                "Không để kết nối DB bị giữ trong khi chờ I/O mạng bên ngoài."
            ],
            "criteria": [
                ("failure_analysis", "Phân tích giữ DB connection quá lâu gây cạn kiệt pool", [
                    "Mỗi request giữ 1 DB connection suốt 15s chờ HTTP bên ngoài; chỉ cần >20 request đồng thời là toàn bộ pool cạn kiệt, làm sập cả các endpoint nhanh khác."
                ]),
                ("invariant_preservation", "Tách DB transaction khỏi external HTTP I/O & cấu hình timeout", [
                    "Đóng/trả connection về pool trước khi gọi external API (hoặc gọi HTTP trước rồi mới mở transaction ngắn ghi DB), đặt `connect_timeout`/`statement_timeout` và HTTP timeout chặt."
                ]),
                ("test_design", "Kiểm thử với pool nhỏ và tác vụ HTTP chậm", [
                    "Cấu hình `pool_size=2` giả lập HTTP chậm 1s trên 5 request đồng thời và xác nhận không bị cạn pool."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["SQLAlchemy connection pool.", "External HTTP dependency."],
                "core_invariants": ["DB connections are held only for DB work, never across external network I/O."],
                "decision_focus": ["Shorten transaction scope.", "Enforce timeouts on both HTTP and SQL."],
                "reference_notes": ["Backend production resilience."]
            },
            "hints": [
                ("Nguyên nhân cạn kiệt Pool", "Database connection là tài nguyên đắt đỏ có giới hạn; giữ connection trong lúc chờ HTTP bên ngoài khiến 20 request chậm làm nghẽn cả hệ thống."),
                ("Chiến lược rút ngắn Transaction", "Tách lệnh gọi HTTP ra ngoài phạm vi session/transaction của DB để connection được trả về pool chỉ sau vài mili-giây."),
                ("Kiểm thử Pool Size nhỏ", "Test với `pool_size=2` và giả lập external API chậm để chứng minh các request khác không bị `QueuePool` timeout.")
            ],
        },
        "en": {
            "prompt": "A FastAPI service stalls across all endpoints with `TimeoutError: QueuePool limit reached` under moderate traffic. Logs show one endpoint holds a DB session open while making a slow 15-second external payment HTTP call. Analyze the pool exhaustion, propose a fix, and design a test.",
            "constraints": [
                "Max DB connection pool size is 20.",
                "Never hold DB connections open across slow external network I/O."
            ],
            "criteria": [
                ("failure_analysis", "Explain connection pool starvation from long-held sessions", [
                    "Holding a DB connection during a 15s external HTTP call lets just 20 slow requests exhaust the pool and starve unrelated fast endpoints."
                ]),
                ("invariant_preservation", "Decouple DB transactions from external HTTP I/O", [
                    "Execute external HTTP calls outside DB transaction boundaries, commit/close sessions promptly, and enforce strict HTTP and SQL timeouts."
                ]),
                ("test_design", "Test small pool concurrency with simulated slow HTTP", [
                    "Configure `pool_size=2` with 5 concurrent slow HTTP calls and assert fast DB endpoints complete without pool timeout."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Bounded SQLAlchemy pool.", "Slow third-party HTTP API."],
                "core_invariants": ["DB connections are acquired only for short DB operations."],
                "decision_focus": ["Shrink transaction scope.", "Enforce timeouts."],
                "reference_notes": ["Adapted from PostgreSQL concurrency best practices."]
            },
            "hints": [
                ("Pool Starvation Cause", "Holding a DB connection while awaiting a 15s external API allows 20 requests to lock out the entire service."),
                ("Transaction Scoping Fix", "Move external HTTP calls outside the DB session/transaction block and set strict HTTP and SQL timeouts."),
                ("Small-Pool Test", "Simulate slow HTTP calls with `pool_size=2` and verify concurrent requests do not trigger pool exhaustion.")
            ],
        },
    },
    {
        "slug": "cursor_vs_offset_pagination",
        "company": "Meta / Twitter",
        "difficulty": "applied",
        "source_id": "source.postgres.mvcc.deadlocks",
        "vi": {
            "prompt": "API bảng tin `GET /posts?page=5000&limit=20` dùng `OFFSET 100000 LIMIT 20` trên PostgreSQL chạy chậm dần theo số trang và bị trùng/sót bài khi có bài mới chèn vào lúc người dùng đang cuộn. Hãy giải thích tại sao `OFFSET` gây ra hai lỗi này, đề xuất thiết kế Keyset/Cursor Pagination thay thế, và nêu cách kiểm thử.",
            "constraints": [
                "Bảng `posts(id, created_at, ...)` có hàng triệu dòng.",
                "Thứ tự sắp xếp giảm dần theo `(created_at DESC, id DESC)`."
            ],
            "criteria": [
                ("failure_analysis", "Phân tích chi phí O(offset) và lỗi lệch trang", [
                    "`OFFSET 100000` buộc DB quét và bỏ đi 100.000 dòng trước khi lấy 20 dòng; khi có dòng mới chèn lên đầu, trang sau bị đẩy xuống gây lặp bài viết."
                ]),
                ("invariant_preservation", "Thiết kế Keyset/Cursor Pagination với index", [
                    "Dùng điều kiện `WHERE (created_at, id) < (:cursor_ts, :cursor_id) ORDER BY created_at DESC, id DESC LIMIT 20` kết hợp composite index `(created_at DESC, id DESC)` để đạt thời gian ổn định."
                ]),
                ("test_design", "Kiểm thử không trùng lặp khi chèn bản ghi mới giữa các trang", [
                    "Lấy trang 1, chèn thêm bản ghi mới vào đầu bảng, lấy trang 2 bằng `next_cursor` và xác nhận không có ID nào bị lặp giữa 2 trang."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Millions of rows in PostgreSQL.", "Live inserts during scrolling."],
                "core_invariants": ["No duplicate items across consecutive cursor pages during concurrent inserts."],
                "decision_focus": ["Composite keyset tuple comparison + index.", "Opaque cursor encoding."],
                "reference_notes": ["Relational pagination scaling pattern."]
            },
            "hints": [
                ("Nhược điểm của OFFSET", "DB vẫn phải duyệt qua toàn bộ số dòng bị bỏ qua (`OFFSET`) và vị trí dòng bị dịch chuyển khi có bài mới được thêm vào."),
                ("Chiến lược Keyset / Cursor", "So sánh cặp khóa `(created_at, id) < (:last_ts, :last_id)` trên composite index giúp nhảy thẳng tới vị trí cần lấy trong `O(log n)`."),
                ("Kiểm thử khi có chèn mới", "Chèn thêm bài mới ngay sau khi tải trang 1 rồi tải trang 2 theo cursor để xác minh danh sách không bị lặp phần tử.")
            ],
        },
        "en": {
            "prompt": "A feed endpoint `GET /posts?page=5000&limit=20` using `OFFSET 100000 LIMIT 20` on PostgreSQL degrades linearly on deep pages and shows duplicate posts when new rows are inserted mid-scroll. Explain why `OFFSET` fails, design Keyset/Cursor Pagination, and describe tests.",
            "constraints": [
                "Table `posts(id, created_at, ...)` has millions of rows.",
                "Deterministic ordering by `(created_at DESC, id DESC)`."
            ],
            "criteria": [
                ("failure_analysis", "Explain O(offset) scan cost and page drift", [
                    "`OFFSET` forces PostgreSQL to scan and discard 100,000 rows; inserting new rows shifts offsets and causes duplicate items on the next page."
                ]),
                ("invariant_preservation", "Design indexed Keyset/Cursor pagination", [
                    "Filter with `WHERE (created_at, id) < (:cursor_ts, :cursor_id) ORDER BY created_at DESC, id DESC LIMIT 20` backed by a composite index."
                ]),
                ("test_design", "Test stability under concurrent inserts", [
                    "Fetch page 1, insert a newer post, fetch page 2 via `next_cursor`, and assert zero duplicate IDs."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["Large PostgreSQL table with concurrent inserts."],
                "core_invariants": ["Zero duplicate items across cursor pages."],
                "decision_focus": ["Keyset tuple comparison + composite index."],
                "reference_notes": ["Adapted from PostgreSQL indexing & pagination best practices."]
            },
            "hints": [
                ("Why OFFSET Degrades", "PostgreSQL must walk and discard all `OFFSET` rows, and concurrent inserts shift page boundaries."),
                ("Keyset / Cursor Strategy", "Query `WHERE (created_at, id) < (:ts, :id)` with a composite `(created_at DESC, id DESC)` index for fast, drift-free seeks."),
                ("Pagination Stability Test", "Insert a new post between page 1 and page 2 cursor requests and assert no duplicate items appear.")
            ],
        },
    },
    {
        "slug": "async_job_queue_retry",
        "company": "Netflix / Uber",
        "difficulty": "applied",
        "source_id": "source.system_design_primer",
        "vi": {
            "prompt": "Endpoint `POST /reports/export` xuất file PDF mất 45 giây nếu chạy trực tiếp trong HTTP request, gây timeout 504 tại Load Balancer và chiếm hết worker. Hãy thiết kế kiến trúc bất đồng bộ (HTTP `202 Accepted` + Job Queue + Polling/Webhook), cơ chế Retry với Exponential Backoff + Dead-Letter Queue (DLQ), và cách kiểm thử.",
            "constraints": [
                "Load Balancer có HTTP timeout 30 giây.",
                "Job thất bại tạm thời được retry tối đa 3 lần trước khi đưa vào DLQ."
            ],
            "criteria": [
                ("failure_analysis", "Phân tích lỗi HTTP 504 và nghẽn worker khi chạy đồng bộ", [
                    "Tác vụ 45s vượt ngưỡng timeout 30s của Load Balancer; nếu client retry liên tục còn tạo thêm các job nặng chạy chồng chéo làm sập server."
                ]),
                ("invariant_preservation", "Thiết kế Async Job Queue (`202 Accepted`), Backoff & DLQ", [
                    "`POST /reports/export` đẩy task vào hàng đợi (Redis/Celery/RQ) và trả ngay `202 Accepted` kèm `job_id` + endpoint `GET /jobs/{id}`. Worker thực thi với exponential backoff + jitter; quá 3 lần lỗi chuyển sang DLQ."
                ]),
                ("test_design", "Kiểm thử luồng `202 -> processing -> completed` và DLQ", [
                    "Test tạo job trả 202, polling trạng thái chuyển sang `completed` có file; test job lỗi liên tiếp 3 lần được đẩy vào DLQ thay vì retry vô tận."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["30s LB timeout.", "45s heavy export job."],
                "core_invariants": ["HTTP handler responds within ms; failed jobs bounded by max retries -> DLQ."],
                "decision_focus": ["202 Accepted + status endpoint.", "Exponential backoff + jitter + DLQ."],
                "reference_notes": ["Adapted from System Design Primer async queues."]
            },
            "hints": [
                ("Giới hạn Synchronous HTTP", "Không chạy tác vụ >30s trong luồng HTTP chính vì Load Balancer sẽ ngắt kết nối (504) và giữ nghẽn worker."),
                ("Mẫu Async 202 + Backoff + DLQ", "Trả ngay `202 Accepted` kèm `job_id` để client polling; cấu hình worker retry theo lũy thừa (Exponential Backoff + Jitter) và chuyển sang Dead-Letter Queue sau 3 lần lỗi."),
                ("Kiểm thử vòng đời Job", "Kiểm tra trạng thái `pending -> processing -> completed` và xác nhận job lỗi vĩnh viễn dừng ở DLQ.")
            ],
        },
        "en": {
            "prompt": "An endpoint `POST /reports/export` generating a PDF takes 45 seconds synchronously, causing 504 Load Balancer timeouts and starving workers. Design an asynchronous architecture (`202 Accepted` + Job Queue + Status Polling), Retry with Exponential Backoff + Dead-Letter Queue (DLQ), and tests.",
            "constraints": [
                "Load Balancer HTTP timeout is 30 seconds.",
                "Transient failures retry up to 3 times before moving to a DLQ."
            ],
            "criteria": [
                ("failure_analysis", "Analyze 504 timeouts and worker starvation", [
                    "45s exceeds the 30s LB timeout; client retries spawn duplicate heavy jobs that exhaust workers."
                ]),
                ("invariant_preservation", "Design Async `202` + Backoff + DLQ", [
                    "Enqueue the task and return `202 Accepted` with `job_id` and `GET /jobs/{id}`. Workers retry transient errors with exponential backoff + jitter and route exhausted jobs to a DLQ."
                ]),
                ("test_design", "Test `202` lifecycle and DLQ routing", [
                    "Test `POST` returns `202`, status transitions to `completed`, and 3 consecutive failures move the job into the DLQ."
                ]),
            ],
            "grounding": {
                "environment_assumptions": ["30s LB timeout.", "Background worker queue."],
                "core_invariants": ["HTTP returns fast; retries bounded by DLQ."],
                "decision_focus": ["202 Accepted + exponential backoff + DLQ."],
                "reference_notes": ["Adapted from System Design Primer."]
            },
            "hints": [
                ("Why Sync Fails", "Long 45s tasks hit the 30s LB timeout and tie up web workers."),
                ("Async 202 + Backoff + DLQ", "Enqueue the job, return `202 Accepted` with a `job_id`, use exponential backoff + jitter on retries, and move exhausted jobs to a DLQ."),
                ("Job Lifecycle Tests", "Test `pending -> completed` polling and verify a permanently failing job lands in the DLQ after 3 retries.")
            ],
        },
    },
]

