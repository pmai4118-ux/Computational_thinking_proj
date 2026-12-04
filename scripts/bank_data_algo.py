"""10 bilingual (VI + EN) Python algorithm_explanation topics modeled on Big Tech interviews."""

ALGORITHM_TOPICS = [
    {
        "slug": "two_sum_hash_map",
        "company": "Google / Meta",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def two_sum(nums: list[int], target: int) -> tuple[int, int] | None:\n    seen: dict[int, int] = {}\n    for idx, value in enumerate(nums):\n        need = target - value\n        if need in seen:\n            return (seen[need], idx)\n        seen[value] = idx\n    return None",
        "vi": {
            "prompt": "Giải thích thuật toán `two_sum` dùng Hash Map bên dưới. Vì sao việc kiểm tra `if need in seen:` trước khi ghi `seen[value] = idx` đảm bảo không bao giờ dùng lại cùng một phần tử hai lần mà vẫn xử lý đúng khi mảng có hai phần tử bằng nhau (ví dụ `[3, 3]`, `target = 6`)? Phân tích độ phức tạp và ca kiểm thử biên.",
            "constraints": [
                "Mỗi chỉ số trong `nums` chỉ được dùng tối đa một lần.",
                "Trả về `None` nếu không có cặp nào có tổng bằng `target`."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích bất biến kiểm tra trước khi lưu và xử lý phần tử trùng", [
                    "Tại bước `idx`, `seen` chỉ chứa các phần tử có chỉ số `< idx`, nên `seen[need]` luôn khác `idx`.",
                    "Với `[3, 3], target=6`, phần tử đầu được lưu `seen[3]=0`, phần tử hai tìm thấy `need=3` ở chỉ số `0` và trả `(0, 1)`."
                ]),
                ("complexity_analysis", "Phân tích thời gian O(n) và bộ nhớ O(n)", [
                    "Duyệt 1 vòng `O(n)` với tra cứu/chèn `dict` trung bình `O(1)` -> thời gian `O(n)` (xấu nhất `O(n^2)` khi đụng độ hash cực đoan), bộ nhớ phụ `O(n)`."
                ]),
                ("test_design", "Thiết kế kiểm thử biên đầy đủ", [
                    "Bao gồm `[3, 3], target=6 -> (0, 1)`, mảng rỗng/1 phần tử -> `None`, không có cặp thỏa -> `None`, và số âm."
                ]),
            ],
            "hints": [
                ("Bất biến của Hash Map `seen`", "Tại bước lặp `idx`, `seen` chỉ lưu các giá trị ở chỉ số nhỏ hơn `idx`, giúp tách biệt hoàn toàn với phần tử hiện tại."),
                ("Thứ tự Check trước, Insert sau", "Kiểm tra `need in seen` trước khi gán `seen[value] = idx` tránh tự ghép một phần tử với chính nó (như `target = 6` khi chỉ có một số `3`)."),
                ("Độ phức tạp & Ca biên", "Nêu rõ thời gian trung bình `O(n)`, bộ nhớ `O(n)` và kiểm thử mảng trùng `[3, 3]`, mảng rỗng `[]`, số âm.")
            ],
        },
        "en": {
            "prompt": "Explain the Hash Map `two_sum` algorithm below. Why does checking `if need in seen:` before inserting `seen[value] = idx` guarantee an index is never reused twice while still handling duplicate values (e.g., `[3, 3]`, `target = 6`)? Analyze complexity and edge cases.",
            "constraints": [
                "Each index in `nums` may be used at most once.",
                "Return `None` if no valid pair sums to `target`."
            ],
            "criteria": [
                ("correctness_argument", "Explain check-before-insert invariant and duplicates", [
                    "At index `idx`, `seen` contains only indices `< idx`, guaranteeing `seen[need] != idx`.",
                    "For `[3, 3], target=6`, index 0 stores `seen[3]=0`, and index 1 finds `need=3` at index 0, returning `(0, 1)`."
                ]),
                ("complexity_analysis", "Analyze O(n) time and O(n) space complexity", [
                    "Single pass `O(n)` with average `O(1)` dict lookup/insert yields `O(n)` average time and `O(n)` auxiliary space."
                ]),
                ("test_design", "Design comprehensive boundary tests", [
                    "Cover duplicates `[3, 3], 6 -> (0, 1)`, empty/single-element arrays -> `None`, no-match -> `None`, and negative integers."
                ]),
            ],
            "hints": [
                ("Invariant of `seen`", "At iteration `idx`, `seen` only holds indices strictly less than `idx`, preventing self-pairing."),
                ("Check-Before-Insert Order", "Looking up `need` before writing `seen[value] = idx` handles duplicates like `[3, 3]` cleanly without reusing one element."),
                ("Complexity & Edge Cases", "State `O(n)` average time and `O(n)` space, plus tests for empty arrays, duplicates, negatives, and no-match.")
            ],
        },
    },
    {
        "slug": "sliding_window_longest_substring",
        "company": "Amazon / Netflix",
        "difficulty": "applied",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def longest_unique_substring(s: str) -> int:\n    last_seen: dict[str, int] = {}\n    left = 0\n    best = 0\n    for right, ch in enumerate(s):\n        if ch in last_seen and last_seen[ch] >= left:\n            left = last_seen[ch] + 1\n        last_seen[ch] = right\n        best = max(best, right - left + 1)\n    return best",
        "vi": {
            "prompt": "Giải thích kỹ thuật Cửa sổ trượt (Sliding Window) trong hàm `longest_unique_substring`. Tại sao điều kiện `and last_seen[ch] >= left` là bắt buộc khi cập nhật biên trái `left`? Phân tích độ phức tạp thời gian/bộ nhớ và nêu các ca kiểm thử biên.",
            "constraints": [
                "Chuỗi có thể rỗng, chứa 1 ký tự hoặc toàn ký tự giống nhau.",
                "Không được lùi con trỏ `left` về bên trái."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích bất biến cửa sổ không trùng và điều kiện `>= left`", [
                    "Cửa sổ `[left, right]` luôn không chứa ký tự trùng; `last_seen[ch] >= left` đảm bảo chỉ nhảy `left` tiến lên khi ký tự trùng nằm bên trong cửa sổ hiện tại, tránh `left` bị kéo lùi (ví dụ `'abba'`)."
                ]),
                ("complexity_analysis", "Phân tích O(n) thời gian và O(min(n, |Sigma|)) bộ nhớ", [
                    "Mỗi ký tự được `right` thăm đúng 1 lần và `left` chỉ tiến tới -> `O(n)` thời gian; bộ nhớ `O(min(n, kích thước bảng chữ cái))`."
                ]),
                ("test_design", "Thiết kế kiểm thử ca biên chuẩn", [
                    "Test `'abba' -> 2` (bẫy lùi `left`), `'' -> 0`, `'aaaa' -> 1`, `'abcabcbb' -> 3`."
                ]),
            ],
            "hints": [
                ("Bất biến cửa sổ [left, right]", "Luôn duy trì đoạn `s[left:right+1]` không có ký tự nào lặp lại."),
                ("Cạm bẫy lùi biên trái (`'abba'`)", "Nếu không kiểm tra `last_seen[ch] >= left`, khi gặp lại `'a'` ở cuối chuỗi `'abba'`, `left` sẽ bị kéo lùi từ `2` về `1` gây sai kết quả."),
                ("Độ phức tạp & Test", "Thời gian `O(n)`, bộ nhớ `O(min(n, |Sigma|))`, nhớ test chuỗi `'abba'`, chuỗi rỗng `''` và toàn ký tự trùng.")
            ],
        },
        "en": {
            "prompt": "Explain the Sliding Window invariant in `longest_unique_substring`. Why is the condition `and last_seen[ch] >= left` mandatory when advancing `left`? Analyze time and space complexity and design boundary tests.",
            "constraints": [
                "Input may be empty, single-char, or all identical characters.",
                "`left` must move monotonically forward."
            ],
            "criteria": [
                ("correctness_argument", "Explain unique-window invariant and `>= left` guard", [
                    "Window `[left, right]` contains only unique characters; `last_seen[ch] >= left` ensures stale indices outside the current window never move `left` backward (e.g., `'abba'`)."
                ]),
                ("complexity_analysis", "Analyze O(n) time and O(min(n, alphabet)) space", [
                    "`right` scans each character once and `left` never decreases -> `O(n)` time; `last_seen` uses `O(min(n, |Sigma|))` space."
                ]),
                ("test_design", "Design boundary test cases", [
                    "Include `'abba' -> 2`, `'' -> 0`, `'aaaa' -> 1`, and `'abcabcbb' -> 3`."
                ]),
            ],
            "hints": [
                ("Window Invariant", "Maintain the invariant that `s[left:right+1]` always has distinct characters."),
                ("Monotonic `left` Guard (`'abba'`)", "Checking `last_seen[ch] >= left` prevents jumping `left` backward to an outdated occurrence outside the current window."),
                ("Complexity & Edge Cases", "`O(n)` time, `O(min(n, |Sigma|))` space; test `'abba'`, `''`, and `'aaaa'`." )
            ],
        },
    },
    {
        "slug": "merge_intervals_sorting",
        "company": "Uber / Google",
        "difficulty": "applied",
        "source_id": "source.thealgorithms.python.bisect_left",
        "code": "def merge_intervals(intervals: list[list[int]]) -> list[list[int]]:\n    if not intervals:\n        return []\n    intervals.sort(key=lambda x: x[0])\n    merged = [intervals[0][:]]\n    for start, end in intervals[1:]:\n        if start <= merged[-1][1]:\n            merged[-1][1] = max(merged[-1][1], end)\n        else:\n            merged.append([start, end])\n    return merged",
        "vi": {
            "prompt": "Giải thích vì sao sắp xếp các khoảng theo thời điểm bắt đầu (`x[0]`) trong `merge_intervals` đảm bảo mọi khoảng chồng lấp đều nằm kề nhau và gộp chính xác trong một lượt duyệt. Tại sao phải dùng `max(merged[-1][1], end)` thay vì gán thẳng `end`? Phân tích độ phức tạp và ca biên.",
            "constraints": [
                "Khoảng `[a, b]` thỏa `a <= b`; chạm biên `[1, 4]` và `[4, 5]` cũng được tính là chồng lấp.",
                "Xử lý cả khoảng lồng hoàn toàn như `[1, 10]` và `[2, 5]`."
            ],
            "criteria": [
                ("correctness_argument", "Chứng minh tính đúng đắn sau sắp xếp và lý do dùng `max`", [
                    "Sau khi sort theo `start`, mọi khoảng có thể giao với `merged[-1]` đều có `start <= merged[-1][1]`.",
                    "Dùng `max(merged[-1][1], end)` để không bị thu hẹp đầu mút phải khi gặp khoảng con nằm lọt bên trong như `[1, 10]` và `[2, 5]`."
                ]),
                ("complexity_analysis", "Phân tích O(n log n) thời gian và O(n) bộ nhớ", [
                    "Chi phí sắp xếp `O(n log n)` chi phối lượt duyệt gộp tuyến tính `O(n)`; bộ nhớ kết quả `O(n)`."
                ]),
                ("test_design", "Thiết kế ca biên đầy đủ", [
                    "Test danh sách rỗng `[]`, chạm biên `[[1,4],[4,5]] -> [[1,5]]`, lồng nhau `[[1,10],[2,5]] -> [[1,10]]`, đầu vào chưa sắp xếp."
                ]),
            ],
            "hints": [
                ("Vai trò của bước Sắp xếp theo `start`", "Khi các khoảng được sắp theo điểm đầu tăng dần, bạn chỉ cần so sánh khoảng đang xét với khoảng cuối cùng vừa gộp (`merged[-1]`)."),
                ("Trường hợp khoảng lồng nhau", "Nếu `[1, 10]` gặp `[2, 5]`, gán thẳng `end = 5` sẽ làm mất đoạn `[5, 10]`, do đó phải lấy `max(merged[-1][1], end)`."),
                ("Độ phức tạp & Ca biên", "Sort tốn `O(n log n)`, duyệt gộp `O(n)`. Nhớ test `[]`, chạm biên `<=`, và khoảng lồng hoàn toàn.")
            ],
        },
        "en": {
            "prompt": "Explain why sorting intervals by start time (`x[0]`) guarantees all overlapping intervals can be merged in a single pass. Why must we use `max(merged[-1][1], end)` instead of assigning `end` directly? Analyze complexity and edge cases.",
            "constraints": [
                "Intervals `[a, b]` satisfy `a <= b`; touching boundaries `[1, 4]` and `[4, 5]` overlap.",
                "Must handle fully contained intervals such as `[1, 10]` and `[2, 5]`."
            ],
            "criteria": [
                ("correctness_argument", "Explain sorted merge invariant and `max` update", [
                    "Sorting by `start` ensures any overlapping interval satisfies `start <= merged[-1][1]`.",
                    "`max(merged[-1][1], end)` prevents shrinking the right endpoint when a sub-interval like `[2, 5]` lies inside `[1, 10]`."
                ]),
                ("complexity_analysis", "Analyze O(n log n) time and O(n) space", [
                    "Sorting dominates at `O(n log n)` followed by an `O(n)` merge scan; output storage is `O(n)`."
                ]),
                ("test_design", "Design boundary test cases", [
                    "Include `[] -> []`, touching `[[1,4],[4,5]] -> [[1,5]]`, nested `[[1,10],[2,5]] -> [[1,10]]`, and unsorted inputs."
                ]),
            ],
            "hints": [
                ("Why Sort by Start Time", "Sorting by `start` lets you check overlap against only the latest merged interval `merged[-1]`."),
                ("Nested Interval Trap", "For `[1, 10]` followed by `[2, 5]`, assigning `end` directly would shrink `10` to `5`; `max(...)` preserves `[1, 10]`."),
                ("Complexity & Edge Cases", "`O(n log n)` time from sorting, `O(n)` space; test empty input, touching endpoints, and nested intervals.")
            ],
        },
    },
    {
        "slug": "lru_cache_ordered_dict",
        "company": "Netflix / Meta",
        "difficulty": "applied",
        "source_id": "source.thealgorithms.python.balanced_parentheses",
        "code": "from collections import OrderedDict\n\nclass LRUCache:\n    def __init__(self, capacity: int):\n        self.cap = capacity\n        self.cache: OrderedDict[int, int] = OrderedDict()\n\n    def get(self, key: int) -> int:\n        if key not in self.cache:\n            return -1\n        self.cache.move_to_end(key)\n        return self.cache[key]\n\n    def put(self, key: int, value: int) -> None:\n        if key in self.cache:\n            self.cache.move_to_end(key)\n        self.cache[key] = value\n        if len(self.cache) > self.cap:\n            self.cache.popitem(last=False)",
        "vi": {
            "prompt": "Giải thích cách `LRUCache` đạt được độ phức tạp `O(1)` cho cả `get` và `put` bằng cách kết hợp Hash Map và Doubly Linked List (cài đặt sẵn bên trong `OrderedDict` của Python). Tại sao khi `get(key)` hoặc `put(key)` đã tồn tại đều phải gọi `move_to_end(key)` và khi đầy lại gọi `popitem(last=False)`?",
            "constraints": [
                "`capacity >= 1`.",
                "Độ phức tạp mỗi thao tác `get` và `put` phải là `O(1)`."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích cấu trúc Hash Map + Doubly Linked List & thứ tự LRU", [
                    "Hash Map giúp tìm node theo key trong `O(1)`; Doubly Linked List giúp di chuyển node về đầu/cuối và xóa node cũ nhất trong `O(1)` mà không phải dời mảng.",
                    "`move_to_end` đánh dấu key vừa dùng gần nhất; `popitem(last=False)` loại bỏ phần tử ở đầu danh sách (ít dùng nhất)."
                ]),
                ("complexity_analysis", "Phân tích O(1) thời gian và O(capacity) bộ nhớ", [
                    "Cả `get` và `put` đều chạy `O(1)` trung bình; bộ nhớ `O(capacity)`."
                ]),
                ("test_design", "Kiểm thử thứ tự eviction sau `get` và `put` ghi đè", [
                    "Với `cap=2`, `put(1,1)`, `put(2,2)`, `get(1)` (đẩy 1 lên mới nhất), `put(3,3)` phải loại `2` chứ không phải `1`; kiểm tra cập nhật key cũ cũng làm mới thứ tự."
                ]),
            ],
            "hints": [
                ("Cấu trúc lõi đằng sau OrderedDict", "Để vừa tra cứu `O(1)` vừa đổi thứ tự sử dụng `O(1)`, cần kết hợp Hash Map (trỏ tới node) và Doubly Linked List (xóa/chèn đầu-cuối `O(1)`)."),
                ("Ý nghĩa move_to_end & popitem(last=False)", "`move_to_end` chuyển phần tử vừa truy cập sang phía mới nhất (MRU); khi vượt `capacity`, `popitem(last=False)` xóa đầu còn lại là phần tử ít dùng nhất (LRU)."),
                ("Ca test Eviction kinh điển", "Kiểm thử `get(key)` làm key đó không bị đẩy ra khi thêm phần tử mới vượt `capacity`.")
            ],
        },
        "en": {
            "prompt": "Explain how `LRUCache` achieves `O(1)` time for both `get` and `put` by combining a Hash Map and a Doubly Linked List (backing Python's `OrderedDict`). Why must both `get(key)` and existing-key `put(key)` call `move_to_end(key)`, and why `popitem(last=False)` on overflow?",
            "constraints": [
                "Assume `capacity >= 1`.",
                "Both `get` and `put` must run in `O(1)` time."
            ],
            "criteria": [
                ("correctness_argument", "Explain Hash Map + Doubly Linked List and recency tracking", [
                    "The Hash Map gives `O(1)` lookup while the Doubly Linked List enables `O(1)` unlink/append without array shifting.",
                    "`move_to_end` marks a key as most-recently-used; `popitem(last=False)` evicts the least-recently-used head."
                ]),
                ("complexity_analysis", "Analyze O(1) time and O(capacity) space", [
                    "Both `get` and `put` run in `O(1)` average time; space is bounded by `O(capacity)`."
                ]),
                ("test_design", "Test eviction order after `get` and key overwrite", [
                    "With `cap=2`, `put(1,1)`, `put(2,2)`, `get(1)`, `put(3,3)` must evict `2` (returning `-1` for `get(2)`) while keeping `1`."
                ]),
            ],
            "hints": [
                ("Underlying Data Structures", "`OrderedDict` pairs a Hash Map (`O(1)` lookup) with a Doubly Linked List (`O(1)` reorder and head eviction)."),
                ("Recency & Eviction", "Every `get` or update promotes the entry via `move_to_end`, while `popitem(last=False)` evicts the oldest entry."),
                ("Eviction Test", "Verify that calling `get(1)` saves key `1` from eviction when a new key overflows capacity.")
            ],
        },
    },
    {
        "slug": "bfs_shortest_path_grid",
        "company": "Uber / Grab",
        "difficulty": "applied",
        "source_id": "source.thealgorithms.python.bisect_left",
        "code": "from collections import deque\n\ndef shortest_path(grid: list[list[int]]) -> int:\n    rows, cols = len(grid), len(grid[0])\n    if grid[0][0] == 1 or grid[rows - 1][cols - 1] == 1:\n        return -1\n    queue = deque([(0, 0, 0)])\n    visited = {(0, 0)}\n    while queue:\n        r, c, dist = queue.popleft()\n        if (r, c) == (rows - 1, cols - 1):\n            return dist\n        for dr, dc in ((1,0), (-1,0), (0,1), (0,-1)):\n            nr, nc = r + dr, c + dc\n            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == 0 and (nr, nc) not in visited:\n                visited.add((nr, nc))\n                queue.append((nr, nc, dist + 1))\n    return -1",
        "vi": {
            "prompt": "Giải thích vì sao tìm kiếm theo chiều rộng (BFS) đảm bảo tìm được đường đi ngắn nhất trên lưới không trọng số trong hàm `shortest_path`, và tại sao phải thêm `(nr, nc)` vào `visited` ngay lúc đẩy vào `queue` (thay vì đợi lúc `popleft`)? Phân tích độ phức tạp thời gian/bộ nhớ và các ca biên.",
            "constraints": [
                "Lưới kích thước `R x C` gồm `0` (đi được) và `1` (vật cản), đi 4 hướng.",
                "Trả `-1` nếu không có đường đi."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích tính chất duyệt theo lớp của BFS và đánh dấu `visited` sớm", [
                    "BFS duyệt theo từng lớp khoảng cách tăng dần `0, 1, 2, ...` nên lần đầu tiên chạm đích luôn là đường đi ngắn nhất.",
                    "Đánh dấu `visited` ngay khi enqueue tránh cùng một ô bị đẩy vào hàng đợi nhiều lần bởi các ô lân cận (gây bùng nổ bộ nhớ/thời gian)."
                ]),
                ("complexity_analysis", "Phân tích O(R * C) thời gian và bộ nhớ", [
                    "Mỗi ô vào hàng đợi tối đa 1 lần với 4 cạnh kề -> thời gian `O(R * C)`, bộ nhớ `visited` và `queue` tối đa `O(R * C)`."
                ]),
                ("test_design", "Thiết kế kiểm thử biên cho lưới", [
                    "Test lưới 1x1 `[[0]] -> 0`, ô xuất phát hoặc đích bị chặn `1 -> -1`, đường bị bịt kín -> `-1`, và đường vòng tìm lối ngắn nhất."
                ]),
            ],
            "hints": [
                ("Tính chất theo lớp (Level-order) của BFS", "Mọi bước có cùng trọng số 1, nên hàng đợi FIFO của BFS luôn xử lý hết các ô ở khoảng cách `d` trước khi sang `d + 1`."),
                ("Tại sao phải `visited.add` lúc Enqueue", "Nếu đợi lúc `popleft()` mới đánh dấu `visited`, một ô có thể bị nhiều ô hàng xóm đẩy trùng vào `queue` gây quá tải bộ nhớ."),
                ("Độ phức tạp & Ca biên", "Thời gian và bộ nhớ `O(R * C)`. Nhớ test lưới `1x1`, ô đầu/cuối là `1`, và không có đường đi.")
            ],
        },
        "en": {
            "prompt": "Explain why Breadth-First Search (BFS) guarantees the shortest path on an unweighted grid in `shortest_path`, and why `(nr, nc)` must be added to `visited` upon enqueueing rather than when popping. Analyze time/space complexity and boundary tests.",
            "constraints": [
                "`R x C` grid with `0` (open) and `1` (blocked), 4-directional moves.",
                "Return `-1` if unreachable."
            ],
            "criteria": [
                ("correctness_argument", "Explain BFS level-order property and mark-on-enqueue", [
                    "BFS explores cells in non-decreasing distance layers `0, 1, 2, ...`, so the first time the target is reached is guaranteed shortest.",
                    "Marking `visited` on enqueue prevents neighbors from pushing duplicate coordinates into the queue."
                ]),
                ("complexity_analysis", "Analyze O(R * C) time and space", [
                    "Each cell is enqueued at most once with 4 neighbor checks -> `O(R * C)` time and `O(R * C)` space."
                ]),
                ("test_design", "Design grid boundary tests", [
                    "Test `[[0]] -> 0`, blocked start/end -> `-1`, unreachable target -> `-1`, and choosing shortest among multiple paths."
                ]),
            ],
            "hints": [
                ("Level-Order Shortest Path", "Because every edge has unit weight 1, the FIFO queue visits all nodes at distance `d` before `d + 1`."),
                ("Mark Visited on Enqueue", "Adding to `visited` before `queue.append` avoids duplicate queue entries from multiple neighbors."),
                ("Complexity & Edge Cases", "`O(R * C)` time and space; test `1x1` grid, blocked start/end, and unreachable paths.")
            ],
        },
    },
    {
        "slug": "topological_sort_kahn",
        "company": "Google / Meta",
        "difficulty": "applied",
        "source_id": "source.thealgorithms.python.balanced_parentheses",
        "code": "from collections import deque\n\ndef topo_order(num_nodes: int, edges: list[tuple[int, int]]) -> list[int]:\n    adj = [[] for _ in range(num_nodes)]\n    indeg = [0] * num_nodes\n    for u, v in edges:\n        adj[u].append(v)\n        indeg[v] += 1\n    q = deque([i for i in range(num_nodes) if indeg[i] == 0])\n    order = []\n    while q:\n        u = q.popleft()\n        order.append(u)\n        for v in adj[u]:\n            indeg[v] -= 1\n            if indeg[v] == 0:\n                q.append(v)\n    return order if len(order) == num_nodes else []",
        "vi": {
            "prompt": "Giải thích thuật toán Kahn (Topological Sort theo bậc vào `indegree`) dùng để sắp xếp thứ tự thực hiện công việc/bài học có điều kiện tiên quyết. Vì sao điều kiện `len(order) == num_nodes` ở cuối hàm phát hiện được đồ thị có chu trình (cycle)? Phân tích độ phức tạp `O(V + E)` và ca biên.",
            "constraints": [
                "Mỗi cạnh `(u, v)` có nghĩa `u` phải làm trước `v`.",
                "Trả về `[]` nếu tồn tại chu trình phụ thuộc."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích bất biến bậc vào `indeg == 0` và phát hiện chu trình", [
                    "Một đỉnh chỉ vào hàng đợi khi mọi đỉnh tiên quyết của nó đã được xử lý (`indeg == 0`).",
                    "Nếu có chu trình, mọi đỉnh trong chu trình luôn còn `indeg >= 1` nên không bao giờ vào hàng đợi -> `len(order) < num_nodes`."
                ]),
                ("complexity_analysis", "Phân tích O(V + E) thời gian và bộ nhớ", [
                    "Mỗi đỉnh vào/ra hàng đợi tối đa 1 lần (`O(V)`) và mỗi cạnh được duyệt đúng 1 lần khi giảm `indeg[v]` (`O(E)`) -> `O(V + E)` thời gian và không gian."
                ]),
                ("test_design", "Thiết kế ca biên có chu trình, không cạnh và đỉnh rời", [
                    "Test DAG hợp lệ, chu trình 2 hoặc 3 đỉnh `[(0,1),(1,0)] -> []`, đồ thị không có cạnh, và đỉnh tự trỏ `(0, 0)`."
                ]),
            ],
            "hints": [
                ("Ý nghĩa của bậc vào `indegree`", "`indeg[v]` đếm số công việc tiên quyết chưa xong của `v`; chỉ khi `indeg[v] == 0` thì `v` mới sẵn sàng thực thi."),
                ("Phát hiện chu trình (Cycle Detection)", "Các nút nằm trong chu trình phụ thuộc lẫn nhau nên bậc vào không bao giờ giảm về `0`, khiến `len(order) < num_nodes`."),
                ("Độ phức tạp O(V + E) & Test", "Mỗi đỉnh và cạnh chỉ xử lý 1 lần. Kiểm thử DAG chuẩn, chu trình `0->1->0`, tự vòng `0->0` và đồ thị rỗng cạnh.")
            ],
        },
        "en": {
            "prompt": "Explain Kahn's Topological Sort algorithm (`indegree` BFS) for dependency/prerequisite scheduling. Why does checking `len(order) == num_nodes` at the end reliably detect cycles? Analyze `O(V + E)` complexity and boundary test cases.",
            "constraints": [
                "Each directed edge `(u, v)` means `u` must precede `v`.",
                "Return `[]` if a dependency cycle exists."
            ],
            "criteria": [
                ("correctness_argument", "Explain zero-indegree invariant and cycle detection", [
                    "A node enters the queue only when all prerequisites are resolved (`indeg == 0`).",
                    "Nodes inside a cycle retain `indeg >= 1` forever, so `len(order) < num_nodes` detects cycles."
                ]),
                ("complexity_analysis", "Analyze O(V + E) time and space", [
                    "Each vertex is enqueued once and each edge decrements `indeg` once -> `O(V + E)` time and `O(V + E)` space."
                ]),
                ("test_design", "Design tests for DAG, cycles, self-loop, and disconnected nodes", [
                    "Test a valid DAG, cycle `[(0,1),(1,0)] -> []`, self-loop `[(0,0)] -> []`, and edgeless graph."
                ]),
            ],
            "hints": [
                ("Zero-Indegree Invariant", "`indeg[v]` counts unresolved prerequisites; a node is ready only when `indeg[v] == 0`."),
                ("Cycle Detection", "Nodes in a cycle wait on each other forever so their indegree never hits 0, leaving `len(order) < num_nodes`."),
                ("Complexity & Edge Cases", "`O(V + E)` time and space; test valid DAGs, 2-node cycles, self-loops, and disconnected graphs.")
            ],
        },
    },
    {
        "slug": "min_heap_top_k_elements",
        "company": "Amazon / Spotify",
        "difficulty": "applied",
        "source_id": "source.thealgorithms.python.bisect_left",
        "code": "import heapq\n\ndef top_k_largest(nums: list[int], k: int) -> list[int]:\n    if k <= 0:\n        return []\n    heap: list[int] = []\n    for x in nums:\n        if len(heap) < k:\n            heapq.heappush(heap, x)\n        elif x > heap[0]:\n            heapq.heapreplace(heap, x)\n    return sorted(heap, reverse=True)",
        "vi": {
            "prompt": "Giải thích vì sao để tìm `k` phần tử lớn nhất trong luồng dữ liệu `n` phần tử (`k << n`), ta lại dùng **Min-Heap** kích thước `k` thay vì Max-Heap hay sắp xếp toàn bộ mảng? Phân tích độ phức tạp `O(n log k)` và bộ nhớ `O(k)` cùng các ca kiểm thử biên.",
            "constraints": [
                "`n` có thể rất lớn (hàng triệu phần tử stream), `k` nhỏ.",
                "Xử lý `k <= 0`, `k >= len(nums)` và phần tử trùng lặp."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích bất biến Min-Heap giữ K phần tử lớn nhất", [
                    "Đỉnh `heap[0]` là phần tử nhỏ nhất trong top `k` hiện tại; bất kỳ phần tử mới `x <= heap[0]` chắc chắn không thuộc top `k`, còn `x > heap[0]` sẽ thay thế `heap[0]`."
                ]),
                ("complexity_analysis", "Phân tích O(n log k) thời gian và O(k) bộ nhớ", [
                    "Mỗi phần tử trong `n` phần tử tốn tối đa `O(log k)` đẩy/thay thế heap -> `O(n log k)` (nhanh hơn `O(n log n)` khi `k << n`), bộ nhớ chỉ `O(k)`."
                ]),
                ("test_design", "Thiết kế kiểm thử biên cho `k` và dữ liệu trùng", [
                    "Test `k=0 -> []`, `k > len(nums)`, mảng có giá trị trùng nhau, số âm, và mảng đã sắp ngược."
                ]),
            ],
            "hints": [
                ("Nghịch lý Min-Heap cho Top-K Largest", "Dùng Min-Heap size `k` để giữ sẵn ngưỡng sàn (`heap[0]`) là phần tử nhỏ nhất trong nhóm `k` số lớn nhất: ai nhỏ hơn ngưỡng sàn thì loại ngay."),
                ("Lợi thế O(n log k) và O(k) RAM", "So với sort toàn mảng tốn `O(n log n)` và `O(n)` RAM, Min-Heap kích thước `k` chỉ giữ đúng `k` phần tử trong bộ nhớ."),
                ("Ca biên cần kiểm thử", "Kiểm tra `k <= 0`, `k >= len(nums)`, phần tử trùng lặp và số âm.")
            ],
        },
        "en": {
            "prompt": "Explain why finding the `k` largest elements from a stream of `n` numbers (`k << n`) uses a **Min-Heap** of size `k` instead of a Max-Heap or sorting the full array. Analyze `O(n log k)` time, `O(k)` space, and edge cases.",
            "constraints": [
                "`n` may be millions of streamed items while `k` is small.",
                "Handle `k <= 0`, `k >= len(nums)`, and duplicate values."
            ],
            "criteria": [
                ("correctness_argument", "Explain Min-Heap top-k threshold invariant", [
                    "`heap[0]` is the smallest among the current top `k`; any `x <= heap[0]` cannot enter the top `k`, while `x > heap[0]` evicts `heap[0]` via `heapreplace`."
                ]),
                ("complexity_analysis", "Analyze O(n log k) time and O(k) space", [
                    "Each of `n` items takes `O(log k)` heap work -> `O(n log k)` time (beating `O(n log n)` when `k << n`) and `O(k)` memory."
                ]),
                ("test_design", "Design boundary tests for k and duplicates", [
                    "Test `k=0 -> []`, `k > len(nums)`, duplicate elements, and negative numbers."
                ]),
            ],
            "hints": [
                ("Why Min-Heap for Top-K Largest", "A size-`k` Min-Heap tracks the smallest of the top `k` at `heap[0]` as a quick admission threshold."),
                ("Time & Memory Advantage", "Maintaining a size-`k` heap runs in `O(n log k)` time and `O(k)` space vs `O(n log n)` sorting."),
                ("Edge Case Tests", "Test `k <= 0`, `k >= len(nums)`, duplicates, and negative inputs.")
            ],
        },
    },
    {
        "slug": "kadane_max_subarray",
        "company": "Meta / Microsoft",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def max_subarray_sum(nums: list[int]) -> int:\n    current = best = nums[0]\n    for x in nums[1:]:\n        current = max(x, current + x)\n        best = max(best, current)\n    return best",
        "vi": {
            "prompt": "Giải thích thuật toán Kadane tìm tổng mảng con liên tiếp lớn nhất trong `max_subarray_sum`. Vì sao quyết định `max(x, current + x)` là đúng đắn và tại sao phải khởi tạo `current = best = nums[0]` (thay vì `0`) khi mảng có thể chứa toàn số âm? Phân tích độ phức tạp và ca biên.",
            "constraints": [
                "Mảng `nums` có ít nhất 1 phần tử (`len(nums) >= 1`).",
                "Mảng con phải chứa ít nhất 1 phần tử (không lấy mảng con rỗng)."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích bất biến DP và lý do khởi tạo `nums[0]`", [
                    "`current` là tổng lớn nhất của mảng con kết thúc tại vị trí đang xét; nếu `current` trước đó âm thì cộng vào chỉ làm giảm tổng nên bắt đầu lại từ `x`.",
                    "Khởi tạo `nums[0]` (không phải `0`) đảm bảo nếu mọi phần tử đều âm thì vẫn trả về số âm lớn nhất thay vì `0` sai."
                ]),
                ("complexity_analysis", "Phân tích O(n) thời gian và O(1) bộ nhớ phụ", [
                    "Duyệt mảng 1 lần `O(n)`, chỉ dùng 2 biến vô hướng `O(1)` (hoặc lưu ý slice `nums[1:]` tạo bản sao; dùng index/islice để giữ đúng `O(1)` bộ nhớ)."
                ]),
                ("test_design", "Thiết kế kiểm thử toàn số âm, 1 phần tử và hỗn hợp", [
                    "Test `[-5, -2, -8] -> -2`, `[4] -> 4`, `[-2, 1, -3, 4, -1, 2, 1, -5, 4] -> 6`."
                ]),
            ],
            "hints": [
                ("Bất biến Quy hoạch động của Kadane", "`current` đại diện cho tổng mảng con lớn nhất kết thúc ngay tại phần tử hiện tại: nếu phần trước âm (`current < 0`), bỏ phần trước và bắt đầu mới từ `x`."),
                ("Cạm bẫy mảng toàn số âm", "Nếu khởi tạo `best = 0`, mảng `[-5, -2, -8]` sẽ trả về `0` thay vì `-2`; luôn khởi tạo từ `nums[0]`."),
                ("Tối ưu bộ nhớ O(1) & Test", "Lưu ý `nums[1:]` tạo copy mảng trong Python (nên lặp bằng `range(1, len(nums))` để đạt đúng `O(1)` bộ nhớ phụ); test mảng toàn số âm.")
            ],
        },
        "en": {
            "prompt": "Explain Kadane's algorithm for Maximum Subarray Sum in `max_subarray_sum`. Why is the recurrence `max(x, current + x)` optimal, and why must `current = best = nums[0]` (not `0`) when all numbers may be negative? Analyze complexity and edge cases.",
            "constraints": [
                "`nums` is non-empty (`len(nums) >= 1`).",
                "Subarray must contain at least one element."
            ],
            "criteria": [
                ("correctness_argument", "Explain DP subarray invariant and `nums[0]` initialization", [
                    "`current` tracks the max subarray ending at the current index; a negative prefix only hurts so starting fresh at `x` is optimal.",
                    "Initializing with `nums[0]` instead of `0` prevents returning `0` on all-negative arrays."
                ]),
                ("complexity_analysis", "Analyze O(n) time and O(1) auxiliary space", [
                    "Single `O(n)` pass; note that `nums[1:]` copies a slice in Python, so iterating with an index `range(1, len(nums))` achieves true `O(1)` space."
                ]),
                ("test_design", "Design tests for all-negatives, single-element, and mixed", [
                    "Test `[-5, -2, -8] -> -2`, `[4] -> 4`, and `[-2, 1, -3, 4, -1, 2, 1, -5, 4] -> 6`."
                ]),
            ],
            "hints": [
                ("Kadane's DP Invariant", "`current` holds the maximum sum ending at the current element; drop negative prefixes via `max(x, current + x)`."),
                ("All-Negative Trap", "Initializing `best = 0` fails on `[-5, -2, -8]` (should be `-2`); always initialize from `nums[0]`."),
                ("True O(1) Space & Tests", "Iterate with `range(1, len(nums))` to avoid `nums[1:]` slice copy; test all-negative and single-item inputs.")
            ],
        },
    },
    {
        "slug": "trie_prefix_autocomplete",
        "company": "Google / Shopee",
        "difficulty": "applied",
        "source_id": "source.thealgorithms.python.balanced_parentheses",
        "code": "class TrieNode:\n    def __init__(self):\n        self.children: dict[str, TrieNode] = {}\n        self.is_end: bool = False\n\nclass Trie:\n    def __init__(self):\n        self.root = TrieNode()\n    def insert(self, word: str) -> None:\n        node = self.root\n        for ch in word:\n            node = node.children.setdefault(ch, TrieNode())\n        node.is_end = True\n    def starts_with(self, prefix: str) -> bool:\n        node = self.root\n        for ch in prefix:\n            if ch not in node.children:\n                return False\n            node = node.children[ch]\n        return True",
        "vi": {
            "prompt": "Giải thích cấu trúc cây tiền tố (Trie) trong hệ thống gợi ý tìm kiếm (Autocomplete). Vì sao kiểm tra tiền tố `starts_with(prefix)` dùng Trie vượt trội hơn `set[str]` khi kho từ có hàng triệu từ, và vai trò của cờ `is_end` là gì? Phân tích độ phức tạp và ca biên.",
            "constraints": [
                "Phân biệt `search(word)` (khớp toàn từ) và `starts_with(prefix)` (khớp tiền tố).",
                "Độ dài tiền tố là `L`, số lượng từ là `N`."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích chia sẻ tiền tố chung và cờ `is_end`", [
                    "Các từ chung tiền tố dùng chung đường đi từ gốc, giúp duyệt theo độ dài `L` của prefix độc lập với `N` từ.",
                    "`is_end` phân biệt một từ hoàn chỉnh (`'app'`) với tiền tố của từ dài hơn (`'apple'`)."
                ]),
                ("complexity_analysis", "Phân tích O(L) truy vấn và không gian theo tổng ký tự", [
                    "`insert` và `starts_with` tốn `O(L)` với `L` là độ dài từ/prefix (so với `O(N * L)` khi quét `set`); bộ nhớ tối đa bằng tổng số ký tự duy nhất ở các tiền tố."
                ]),
                ("test_design", "Kiểm thử từ lồng tiền tố và chuỗi rỗng", [
                    "Insert `'apple'`: kiểm tra `starts_with('app') == True`, `search('app') == False`, sau khi insert `'app'` thì `search('app') == True`; test tiền tố rỗng `''`."
                ]),
            ],
            "hints": [
                ("Lợi thế của Prefix Tree so với Hash Set", "Hash Set kiểm tra khớp nguyên từ rất nhanh nhưng để tìm theo tiền tố (`starts_with`) phải quét toàn bộ tập hợp; Trie chỉ duyệt đúng `L` ký tự của tiền tố."),
                ("Vai trò của cờ `is_end`", "Nếu chỉ có `'apple'` trong Trie, `starts_with('app')` đúng nhưng `search('app')` phải là `False` nhờ `node.is_end`."),
                ("Độ phức tạp & Ca biên", "Thời gian `O(L)` không phụ thuộc số lượng từ `N`; nhớ kiểm thử từ là tiền tố của từ khác (`app` vs `apple`).")
            ],
        },
        "en": {
            "prompt": "Explain how a Trie (Prefix Tree) powers search autocomplete. Why does `starts_with(prefix)` outperform a `set[str]` on millions of words, and what role does `is_end` play? Analyze complexity and boundary tests.",
            "constraints": [
                "Distinguish exact `search(word)` from `starts_with(prefix)`.",
                "Let `L` be query length and `N` be dictionary size."
            ],
            "criteria": [
                ("correctness_argument", "Explain shared prefix paths and `is_end` flag", [
                    "Words sharing prefixes share tree edges, allowing traversal in `O(L)` independent of `N`.",
                    "`is_end` distinguishes an actual inserted word (`'app'`) from a mere prefix of `'apple'`."
                ]),
                ("complexity_analysis", "Analyze O(L) query time and prefix-compressed space", [
                    "`insert` and `starts_with` run in `O(L)` time vs `O(N * L)` scanning a `set`; space is bounded by total non-shared characters."
                ]),
                ("test_design", "Test prefix vs exact word and empty string", [
                    "Insert `'apple'`: assert `starts_with('app')` is `True`, `search('app')` is `False`, then insert `'app'` and assert `search('app')` is `True`."
                ]),
            ],
            "hints": [
                ("Trie vs Hash Set for Prefixes", "A `set` requires scanning all `N` words for prefix matches, whereas a Trie walks only `L` characters."),
                ("Purpose of `is_end`", "`is_end` separates complete words from intermediate prefix nodes (`'app'` vs `'apple'`)."),
                ("Complexity & Edge Cases", "`O(L)` time per operation; test overlapping prefixes (`app`/`apple`) and empty prefix `''`.")
            ],
        },
    },
    {
        "slug": "merge_sort_divide_conquer",
        "company": "Google / Apple",
        "difficulty": "foundational",
        "source_id": "source.thealgorithms.python.bisect_left",
        "code": "def merge_sort(arr: list[int]) -> list[int]:\n    if len(arr) <= 1:\n        return arr\n    mid = len(arr) // 2\n    left = merge_sort(arr[:mid])\n    right = merge_sort(arr[mid:])\n    return merge(left, right)",
        "vi": {
            "prompt": "Giải thích chiến lược Chia để trị (Divide and Conquer) trong `merge_sort` và điều kiện dừng `len(arr) <= 1`. Vì sao Merge Sort đảm bảo độ phức tạp xấu nhất luôn là `O(n log n)` và có tính ổn định (stable) khi gộp `if left[i] <= right[j]:`? Phân tích bộ nhớ phụ và ca biên.",
            "constraints": [
                "Phân tích cả cây đệ quy `log n` tầng và chi phí gộp `O(n)` mỗi tầng.",
                "Nêu rõ điều kiện giữ tính ổn định (stability)."
            ],
            "criteria": [
                ("correctness_argument", "Giải thích đệ quy, bước gộp và tính ổn định `<=`", [
                    "Mảng được chia đôi liên tiếp tới mảng độ dài <= 1 (mặc nhiên đã sắp), sau đó gộp hai mảng con đã sắp theo thứ tự tăng.",
                    "Dùng `left[i] <= right[j]` ưu tiên phần tử bên trái khi bằng nhau để giữ nguyên thứ tự tương đối ban đầu (stable sort)."
                ]),
                ("complexity_analysis", "Phân tích O(n log n) xấu nhất và O(n) bộ nhớ phụ", [
                    "Chiều cao cây đệ quy `log2(n)`, mỗi tầng trộn hết `n` phần tử -> luôn `O(n log n)` kể cả trường hợp xấu nhất; cần `O(n)` bộ nhớ phụ cho mảng gộp."
                ]),
                ("test_design", "Thiết kế kiểm thử biên và stability", [
                    "Test `[]`, `[1]`, mảng đảo ngược, phần tử trùng (ví dụ list tuple `(key, original_idx)` để chứng minh giữ nguyên thứ tự `original_idx`)."
                ]),
            ],
            "hints": [
                ("Cấu trúc Chia để trị", "Chia mảng thành hai nửa đệ quy đến khi còn 0 hoặc 1 phần tử, rồi trộn (merge) hai danh sách đã sắp xếp."),
                ("Bí quyết giữ Stability", "Trong hàm `merge`, sử dụng dấu `<=` khi so sánh phần tử mảng trái và phải để phần tử đứng trước vẫn được chọn trước khi bằng nhau."),
                ("Độ phức tạp & Kiểm thử", "Thời gian luôn là `O(n log n)` ở mọi trường hợp (tốt hơn QuickSort ở worst-case), bộ nhớ phụ `O(n)`; test stability với cặp `(key, id)`.")
            ],
        },
        "en": {
            "prompt": "Explain the Divide-and-Conquer strategy in `merge_sort` and its base case `len(arr) <= 1`. Why does Merge Sort guarantee `O(n log n)` worst-case time, and how does `left[i] <= right[j]` preserve sort stability? Analyze auxiliary space and edge cases.",
            "constraints": [
                "Analyze the `log n` recursion levels and `O(n)` merge cost per level.",
                "Explain the stability condition."
            ],
            "criteria": [
                ("correctness_argument", "Explain recursion, merging, and `<=` stability", [
                    "Splitting down to length `<= 1` produces trivially sorted lists merged back in sorted order.",
                    "Using `<=` picks the left element on ties, preserving relative order of equal keys (stable)."
                ]),
                ("complexity_analysis", "Analyze worst-case O(n log n) time and O(n) space", [
                    "`log2(n)` tree levels with `O(n)` merge work per level guarantees `O(n log n)` worst-case time; merging allocates `O(n)` auxiliary space."
                ]),
                ("test_design", "Design boundary and stability tests", [
                    "Test `[]`, `[1]`, reverse-sorted lists, and `(key, index)` pairs to verify equal keys preserve input order."
                ]),
            ],
            "hints": [
                ("Divide and Conquer", "Halve the list until size `<= 1`, then merge pairs of sorted sublists in linear time."),
                ("Preserving Stability", "Compare with `<=` (not `<`) during merge so equal elements from the left half stay ahead of the right half."),
                ("Complexity & Stability Test", "Always `O(n log n)` worst-case time and `O(n)` auxiliary space; test with `(key, original_index)` tuples.")
            ],
        },
    },
]

