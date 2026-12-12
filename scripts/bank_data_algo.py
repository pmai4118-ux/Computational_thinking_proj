"""10 concise bilingual (VI + EN) DSA & Math algorithm_explanation topics for Intern/Fresher."""

ALGORITHM_TOPICS = [
    {
        "slug": "two_sum_hash_map",
        "version": 2,
        "company": "DSA / Array",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def two_sum(nums: list[int], target: int) -> tuple[int, int] | None:\n    seen: dict[int, int] = {}\n    for idx, value in enumerate(nums):\n        need = target - value\n        if need in seen:\n            return (seen[need], idx)\n        seen[value] = idx\n    return None",
        "vi": {
            "prompt": "Giải thích cách hoạt động của hàm `two_sum` dùng `dict` bên dưới và cho biết độ phức tạp thời gian của nó so với cách dùng 2 vòng lặp lồng nhau.",
            "constraints": ["Mỗi phần tử chỉ dùng tối đa một lần."],
            "criteria": [
                ("correctness_argument", "Giải thích cơ chế lưu phần tử đã gặp vào seen", [
                    "Với mỗi số `value`, tính số còn thiếu `need = target - value`; kiểm tra `need in seen` trước khi lưu `seen[value] = idx` nên không ghép chính nó."
                ]),
                ("complexity_analysis", "So sánh O(n) với O(n^2)", [
                    "Dùng `dict` chỉ duyệt 1 vòng nên tốn `O(n)` thời gian và `O(n)` bộ nhớ, nhanh hơn 2 vòng lặp `O(n^2)`."
                ]),
                ("test_design", "Ca kiểm thử tiêu biểu", [
                    "`[3, 3], target=6 -> (0, 1)`, mảng không có cặp thỏa -> `None`."
                ]),
            ],
            "hints": [
                ("Ý tưởng chính", "Thay vì tìm `need` bằng vòng lặp thứ hai (`O(n)`), ta tra cứu trong `dict` với thời gian `O(1)`."),
                ("Thứ tự kiểm tra", "Kiểm tra `need in seen` trước khi gán `seen[value] = idx` giúp xử lý đúng mảng `[3, 3]` với `target = 6`."),
                ("Độ phức tạp", "Thời gian `O(n)`, bộ nhớ phụ `O(n)`.")
            ],
        },
        "en": {
            "prompt": "Explain how `two_sum` works using the `seen` dictionary below, and compare its time complexity with a nested-loop approach.",
            "constraints": ["Each element index may be used at most once."],
            "criteria": [
                ("correctness_argument", "Explain check-before-insert with seen dict", [
                    "For each `value`, check if `need = target - value` is already in `seen` before inserting `seen[value] = idx`."
                ]),
                ("complexity_analysis", "Compare O(n) vs O(n^2)", [
                    "Single pass with `O(1)` dict lookup gives `O(n)` time and `O(n)` space, compared to `O(n^2)` for nested loops."
                ]),
                ("test_design", "Representative test cases", [
                    "`[3, 3], target=6 -> (0, 1)`, and no matching pair -> `None`."
                ]),
            ],
            "hints": [
                ("Core idea", "Replace the inner `O(n)` scan with an `O(1)` hash-map lookup."),
                ("Check before insert", "Checking `need in seen` before saving `seen[value]` handles `[3, 3]` with `target = 6`."),
                ("Complexity", "`O(n)` time and `O(n)` auxiliary space.")
            ],
        },
    },
    {
        "slug": "binary_search_sorted",
        "company": "DSA / Search",
        "difficulty": "foundational",
        "source_id": "source.thealgorithms.python.bisect_left",
        "code": "def binary_search(nums: list[int], target: int) -> int:\n    left, right = 0, len(nums) - 1\n    while left <= right:\n        mid = (left + right) // 2\n        if nums[mid] == target:\n            return mid\n        if nums[mid] < target:\n            left = mid + 1\n        else:\n            right = mid - 1\n    return -1",
        "vi": {
            "prompt": "Giải thích thuật toán Tìm kiếm nhị phân (Binary Search) ở trên. Điều kiện bắt buộc của mảng `nums` là gì và vì sao độ phức tạp là `O(log n)`?",
            "constraints": ["Nêu điều kiện tiền đề của mảng đầu vào."],
            "criteria": [
                ("correctness_argument", "Nêu điều kiện mảng đã sắp xếp và cách thu hẹp nửa khoảng", [
                    "Mảng `nums` bắt buộc phải được sắp xếp tăng dần; mỗi bước so sánh `nums[mid]` với `target` để loại bỏ một nửa mảng không chứa đáp án."
                ]),
                ("complexity_analysis", "Giải thích độ phức tạp O(log n)", [
                    "Sau mỗi bước kích thước vùng tìm kiếm giảm một nửa (`n -> n/2 -> n/4 -> ... -> 1`), nên tối đa chỉ cần `O(log n)` bước."
                ]),
                ("test_design", "Kiểm thử ca biên", [
                    "Mảng rỗng `[] -> -1`, phần tử ở đầu/cuối mảng, và phần tử không tồn tại `-> -1`."
                ]),
            ],
            "hints": [
                ("Điều kiện tiên quyết", "Nếu mảng chưa sắp xếp, việc bỏ đi nửa trái hoặc nửa phải sẽ bị sai."),
                ("Tại sao là O(log n)?", "Mỗi lần lặp chia đôi kích thước vùng tìm kiếm."),
                ("Ca biên", "Kiểm tra mảng rỗng, mảng 1 phần tử, và giá trị không có trong mảng.")
            ],
        },
        "en": {
            "prompt": "Explain how Binary Search works in the code above. What precondition must `nums` satisfy, and why is its time complexity `O(log n)`?",
            "constraints": ["State the required precondition on the input array."],
            "criteria": [
                ("correctness_argument", "Explain sorted precondition and halving", [
                    "`nums` must be sorted in ascending order; each step compares `nums[mid]` with `target` and discards half the search space."
                ]),
                ("complexity_analysis", "Explain O(log n) complexity", [
                    "Halving the search range each step (`n -> n/2 -> ... -> 1`) takes at most `O(log n)` steps; space is `O(1)`."
                ]),
                ("test_design", "Boundary test cases", [
                    "Empty list `[] -> -1`, target at first/last index, and missing target `-> -1`."
                ]),
            ],
            "hints": [
                ("Precondition", "Binary search only works correctly if `nums` is sorted."),
                ("Why O(log n)", "Each iteration cuts the remaining range in half."),
                ("Edge cases", "Test empty list, single-element list, and missing target.")
            ],
        },
    },
    {
        "slug": "valid_palindrome_two_pointers",
        "company": "DSA / String",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def is_palindrome(s: str) -> bool:\n    left, right = 0, len(s) - 1\n    while left < right:\n        if s[left] != s[right]:\n            return False\n        left += 1\n        right -= 1\n    return True",
        "vi": {
            "prompt": "Giải thích kỹ thuật Hai con trỏ (Two Pointers) trong hàm `is_palindrome` bên dưới. Cách này tiết kiệm gì hơn so với việc viết `s == s[::-1]`?",
            "constraints": ["So sánh độ phức tạp bộ nhớ phụ giữa 2 cách."],
            "criteria": [
                ("correctness_argument", "Giải thích cách 2 con trỏ tiến từ 2 đầu vào giữa", [
                    "`left` đi từ đầu, `right` đi từ cuối, so sánh từng cặp ký tự đối xứng; khác nhau là trả `False` ngay."
                ]),
                ("complexity_analysis", "So sánh bộ nhớ O(1) vs O(n)", [
                    "Two Pointers tốn `O(n)` thời gian và chỉ tốn `O(1)` bộ nhớ phụ, còn `s[::-1]` tạo chuỗi đảo ngược mới tốn `O(n)` bộ nhớ."
                ]),
                ("test_design", "Kiểm thử chuỗi rỗng, độ dài chẵn/lẻ", [
                    "`'' -> True`, `'aba' -> True`, `'abca' -> False`."
                ]),
            ],
            "hints": [
                ("Hai con trỏ", "Một chỉ số ở đầu (`0`), một chỉ số ở cuối (`len(s)-1`), dịch dần vào giữa."),
                ("So sánh RAM", "`s[::-1]` phải cấp phát thêm một chuỗi mới dài bằng `s` (`O(n)` bộ nhớ)."),
                ("Dừng sớm", "Nếu ký tự đầu và cuối khác nhau, Two Pointers dừng ngay ở bước đầu tiên.")
            ],
        },
        "en": {
            "prompt": "Explain the Two Pointers technique in `is_palindrome` below. What does it save compared to writing `s == s[::-1]`?",
            "constraints": ["Compare auxiliary space complexity between the two approaches."],
            "criteria": [
                ("correctness_argument", "Explain inward comparison from both ends", [
                    "`left` starts at index `0` and `right` at `len(s) - 1`, moving inward and returning `False` on the first mismatch."
                ]),
                ("complexity_analysis", "Compare O(1) vs O(n) space", [
                    "Two Pointers uses `O(n)` time and `O(1)` extra space, whereas `s[::-1]` allocates a new `O(n)` reversed string."
                ]),
                ("test_design", "Test empty, odd, and even strings", [
                    "`'' -> True`, `'aba' -> True`, `'abca' -> False`."
                ]),
            ],
            "hints": [
                ("Two pointers", "Compare `s[left]` and `s[right]` while moving toward the center."),
                ("Space savings", "`s[::-1]` creates a full copy of the string in memory (`O(n)`)."),
                ("Early exit", "A mismatch at the ends returns `False` immediately.")
            ],
        },
    },
    {
        "slug": "count_frequency_dict",
        "company": "DSA / Thống kê",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def most_frequent(nums: list[int]) -> int | None:\n    if not nums:\n        return None\n    counts: dict[int, int] = {}\n    for x in nums:\n        counts[x] = counts.get(x, 0) + 1\n    return max(counts, key=counts.get)",
        "vi": {
            "prompt": "Giải thích cách hàm `most_frequent` đếm tần suất và tìm phần tử xuất hiện nhiều nhất (Mode trong thống kê). Độ phức tạp thời gian và không gian là bao nhiêu?",
            "constraints": ["Giải thích vai trò của `counts.get(x, 0)`."],
            "criteria": [
                ("correctness_argument", "Giải thích đếm tần suất bằng dict", [
                    "`counts.get(x, 0) + 1` giúp tăng số lần xuất hiện của `x` (khởi tạo bằng `0` nếu `x` chưa có trong `counts`), sau đó lấy key có số đếm lớn nhất."
                ]),
                ("complexity_analysis", "Phân tích O(n) thời gian và O(k) bộ nhớ", [
                    "Duyệt mảng và tìm max đều tốn `O(n)` thời gian; bộ nhớ `O(n)` (hoặc `O(k)` với `k` là số phần tử phân biệt)."
                ]),
                ("test_design", "Kiểm thử mảng rỗng và mảng có 1 phần tử", [
                    "`[] -> None`, `[1, 2, 2, 3] -> 2`."
                ]),
            ],
            "hints": [
                ("Tránh KeyError", "`counts.get(x, 0)` trả về `0` nếu `x` chưa từng xuất hiện trong `dict`."),
                ("Tìm Mode", "`max(counts, key=counts.get)` tìm key ứng với giá trị đếm lớn nhất."),
                ("Độ phức tạp", "Chỉ duyệt tuyến tính -> `O(n)` thời gian.")
            ],
        },
        "en": {
            "prompt": "Explain how `most_frequent` counts frequencies to find the statistical Mode, and state its time and space complexity.",
            "constraints": ["Explain what `counts.get(x, 0)` does."],
            "criteria": [
                ("correctness_argument", "Explain frequency counting with dict", [
                    "`counts.get(x, 0) + 1` safely initializes unseen keys to `0` before incrementing, then `max` selects the key with highest count."
                ]),
                ("complexity_analysis", "Analyze O(n) time and space", [
                    "Counting and finding the max each take `O(n)` time; space is `O(k)` where `k <= n` is the number of distinct elements."
                ]),
                ("test_design", "Test empty and typical lists", [
                    "`[] -> None`, `[1, 2, 2, 3] -> 2`."
                ]),
            ],
            "hints": [
                ("Avoid KeyError", "`counts.get(x, 0)` returns `0` when `x` is not yet in the dictionary."),
                ("Finding the max", "`max(counts, key=counts.get)` compares keys by their frequency values."),
                ("Complexity", "`O(n)` time and `O(n)` worst-case space.")
            ],
        },
    },
    {
        "slug": "find_second_largest",
        "company": "DSA / Array",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def second_largest(nums: list[int]) -> int | None:\n    first = second = float('-inf')\n    for x in nums:\n        if x > first:\n            first, second = x, first\n        elif first > x > second:\n            second = x\n    return None if second == float('-inf') else int(second)",
        "vi": {
            "prompt": "Giải thích cách tìm số lớn thứ hai (phân biệt với số lớn nhất) trong hàm `second_largest` bên dưới chỉ với 1 lần duyệt. Tại sao cần điều kiện `first > x > second` ở nhánh `elif`?",
            "constraints": ["Xét trường hợp mảng có các số lớn nhất bị trùng nhau, ví dụ `[5, 5, 3]`."],
            "criteria": [
                ("correctness_argument", "Giải thích cập nhật 2 biến first, second và tránh trùng max", [
                    "Khi `x > first`, giá trị cũ của `first` tụt xuống `second`. Điều kiện `first > x > second` đảm bảo `x == first` (như số `5` thứ hai trong `[5, 5, 3]`) không ghi đè làm `second == first`."
                ]),
                ("complexity_analysis", "Độ phức tạp O(n) thời gian, O(1) bộ nhớ", [
                    "Tốt hơn cách `sort()` (`O(n log n)`) vì chỉ duyệt 1 vòng `O(n)` và dùng `O(1)` bộ nhớ."
                ]),
                ("test_design", "Kiểm thử mảng trùng toàn bộ và mảng < 2 phần tử", [
                    "`[5, 5, 5] -> None`, `[5, 5, 3] -> 3`, `[10] -> None`."
                ]),
            ],
            "hints": [
                ("Cập nhật dây chuyền", "Khi có số mới lớn hơn `first`, số `first` cũ chính là số lớn nhì mới."),
                ("Tránh trùng max", "Với `[5, 5, 3]`, số lớn thứ hai phải là `3` chứ không phải `5`."),
                ("So với sort", "Không cần sắp xếp lại toàn bộ mảng nên đạt `O(n)` thời gian và `O(1)` bộ nhớ.")
            ],
        },
        "en": {
            "prompt": "Explain how `second_largest` finds the second largest distinct number in a single pass. Why does the `elif` branch check `first > x > second`?",
            "constraints": ["Consider arrays with duplicate maximum values like `[5, 5, 3]`."],
            "criteria": [
                ("correctness_argument", "Explain two-variable tracking and duplicate max guard", [
                    "When `x > first`, `first` shifts down to `second`. Checking `first > x > second` ensures a duplicate maximum (`x == first`) does not overwrite `second`."
                ]),
                ("complexity_analysis", "O(n) time and O(1) space", [
                    "Single pass takes `O(n)` time and `O(1)` space, beating sorting (`O(n log n)`)."
                ]),
                ("test_design", "Test all-equal and short arrays", [
                    "`[5, 5, 5] -> None`, `[5, 5, 3] -> 3`, `[10] -> None`."
                ]),
            ],
            "hints": [
                ("Shift down", "Whenever a new maximum arrives, the old maximum becomes the new second largest."),
                ("Duplicate max", "For `[5, 5, 3]`, the second largest distinct value is `3`, not `5`."),
                ("Complexity", "`O(n)` time, `O(1)` space.")
            ],
        },
    },
    {
        "slug": "merge_two_sorted_lists",
        "company": "DSA / Sorting",
        "difficulty": "foundational",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def merge_sorted(a: list[int], b: list[int]) -> list[int]:\n    res, i, j = [], 0, 0\n    while i < len(a) and j < len(b):\n        if a[i] <= b[j]:\n            res.append(a[i]); i += 1\n        else:\n            res.append(b[j]); j += 1\n    res.extend(a[i:])\n    res.extend(b[j:])\n    return res",
        "vi": {
            "prompt": "Giải thích cách gộp hai danh sách đã sắp xếp `a` và `b` trong hàm `merge_sorted`. Tại sao cần hai dòng `res.extend(...)` ở cuối vòng lặp?",
            "constraints": ["Nêu độ phức tạp thời gian theo độ dài `n = len(a)` và `m = len(b)`."],
            "criteria": [
                ("correctness_argument", "Giải thích 2 con trỏ i, j và xử lý phần dư", [
                    "Mỗi bước chọn phần tử nhỏ hơn giữa `a[i]` và `b[j]`. Khi một danh sách hết trước, vòng `while` dừng nên cần `extend` nốt phần còn lại của danh sách kia."
                ]),
                ("complexity_analysis", "Độ phức tạp O(n + m)", [
                    "Mỗi phần tử chỉ được xét và thêm vào `res` đúng 1 lần -> thời gian `O(n + m)`, bộ nhớ `O(n + m)`."
                ]),
                ("test_design", "Kiểm thử một danh sách rỗng hoặc độ dài lệch nhau", [
                    "`merge_sorted([], [1, 2]) == [1, 2]`, `merge_sorted([1, 4], [2, 3, 5]) == [1, 2, 3, 4, 5]`."
                ]),
            ],
            "hints": [
                ("Điều kiện dừng while", "Vòng lặp dừng ngay khi `a` hoặc `b` đi hết trước."),
                ("Phần còn lại", "Phần còn lại của danh sách chưa hết vốn đã được sắp xếp sẵn và lớn hơn mọi phần tử đã đưa vào `res`."),
                ("Độ phức tạp", "`O(n + m)`, nhanh hơn việc nối lại rồi gọi `sort()` (`O((n+m) log(n+m))`).")
            ],
        },
        "en": {
            "prompt": "Explain how `merge_sorted` combines two sorted lists `a` and `b`. Why are the two `res.extend(...)` lines needed after the `while` loop?",
            "constraints": ["State time complexity in terms of `n = len(a)` and `m = len(b)`."],
            "criteria": [
                ("correctness_argument", "Explain two-pointer merge and leftover elements", [
                    "Each step appends the smaller of `a[i]` and `b[j]`. The loop stops when one list finishes, so `extend` appends the remaining sorted tail of the other list."
                ]),
                ("complexity_analysis", "O(n + m) time and space", [
                    "Each item is visited once -> `O(n + m)` time and `O(n + m)` space."
                ]),
                ("test_design", "Test empty and unequal-length lists", [
                    "`merge_sorted([], [1, 2]) == [1, 2]`, `merge_sorted([1, 4], [2, 3, 5]) == [1, 2, 3, 4, 5]`."
                ]),
            ],
            "hints": [
                ("Loop termination", "The `while` loop ends as soon as either `i == len(a)` or `j == len(b)`."),
                ("Sorted tail", "Remaining elements in the unfinished list are already sorted and >= all merged items."),
                ("Complexity", "`O(n + m)` time instead of `O((n+m) log(n+m))` from sorting.")
            ],
        },
    },
    {
        "slug": "queue_bfs_level_order",
        "company": "DSA / Graph-Tree",
        "difficulty": "applied",
        "source_id": "source.thealgorithms.python.balanced_parentheses",
        "code": "from collections import deque\n\ndef bfs(graph: dict[str, list[str]], start: str) -> list[str]:\n    visited = {start}\n    queue = deque([start])\n    order = []\n    while queue:\n        node = queue.popleft()\n        order.append(node)\n        for nxt in graph.get(node, []):\n            if nxt not in visited:\n                visited.add(nxt)\n                queue.append(nxt)\n    return order",
        "vi": {
            "prompt": "Giải thích thuật toán duyệt theo chiều rộng (BFS) bên dưới. Tại sao ta nên dùng `collections.deque` (`popleft()`) thay vì dùng `list.pop(0)`, và tập `visited` dùng để làm gì?",
            "constraints": ["Nêu cấu trúc Queue (FIFO) và độ phức tạp."],
            "criteria": [
                ("correctness_argument", "Giải thích FIFO Queue và vai trò của visited", [
                    "BFS dùng hàng đợi FIFO để duyệt hết các đỉnh gần trước rồi mới ra xa. `visited.add(nxt)` ngay khi đưa vào hàng đợi giúp tránh thăm lặp lại hoặc lặp vô tận khi đồ thị có chu trình."
                ]),
                ("complexity_analysis", "Giải thích deque O(1) vs list.pop(0) O(n)", [
                    "`deque.popleft()` mất `O(1)`, còn `list.pop(0)` phải dịch toàn bộ phần tử nên mất `O(n)`. Tổng độ phức tạp BFS là `O(V + E)`."
                ]),
                ("test_design", "Kiểm thử đồ thị có chu trình", [
                    "Đồ thị tam giác `A-B-C-A` vẫn kết thúc và mỗi đỉnh chỉ xuất hiện 1 lần."
                ]),
            ],
            "hints": [
                ("Hiệu năng hàng đợi", "`list.pop(0)` tốn `O(n)` vì phải dời các phần tử phía sau lên trước, còn `deque.popleft()` tốn `O(1)`."),
                ("Tránh vòng lặp vô tận", "Đánh dấu `visited` ngay lúc đẩy vào `queue` giúp cùng một đỉnh không bị đẩy vào nhiều lần."),
                ("Độ phức tạp", "`O(V + E)` với `V` là số đỉnh và `E` là số cạnh.")
            ],
        },
        "en": {
            "prompt": "Explain the Breadth-First Search (BFS) function below. Why use `collections.deque` (`popleft()`) instead of `list.pop(0)`, and what is `visited` for?",
            "constraints": ["Explain FIFO queue behavior and complexity."],
            "criteria": [
                ("correctness_argument", "Explain FIFO traversal and visited set", [
                    "BFS uses a FIFO queue to visit nodes level by level. Marking `visited` on enqueue prevents duplicate visits and infinite loops on cycles."
                ]),
                ("complexity_analysis", "Explain deque O(1) vs list.pop(0) O(n) and O(V + E)", [
                    "`deque.popleft()` is `O(1)` whereas `list.pop(0)` shifts elements in `O(n)`. Total BFS complexity is `O(V + E)`."
                ]),
                ("test_design", "Test cyclic graph", [
                    "A cycle `A-B-C-A` terminates and visits each node once."
                ]),
            ],
            "hints": [
                ("Queue performance", "`list.pop(0)` takes `O(n)` time; `deque.popleft()` is `O(1)`."),
                ("Cycle protection", "`visited` prevents revisiting nodes in cyclic graphs."),
                ("Complexity", "`O(V + E)` time and `O(V)` space.")
            ],
        },
    },
    {
        "slug": "gcd_euclidean_math",
        "company": "Toán / DSA",
        "difficulty": "foundational",
        "source_id": "source.thealgorithms.python.bisect_left",
        "code": "def gcd(a: int, b: int) -> int:\n    while b != 0:\n        a, b = b, a % b\n    return abs(a)",
        "vi": {
            "prompt": "Giải thích cách thuật toán Euclid trong hàm `gcd(a, b)` tìm Ước chung lớn nhất của hai số nguyên. Vì sao phép gán `a, b = b, a % b` luôn dẫn đến lúc `b == 0`?",
            "constraints": ["Nêu tính chất chia lấy dư trong toán học."],
            "criteria": [
                ("correctness_argument", "Giải thích bất biến gcd(a, b) == gcd(b, a % b)", [
                    "Theo toán học, ước chung lớn nhất của `(a, b)` bằng ước chung lớn nhất của `(b, a % b)`. Khi `b == 0`, ước chung lớn nhất của `(a, 0)` chính là `|a|`."
                ]),
                ("complexity_analysis", "Đảm bảo dừng và độ phức tạp O(log(min(a, b)))", [
                    "Vì `0 <= a % b < |b|`, giá trị `|b|` giảm ngặt sau mỗi bước nên vòng lặp chắc chắn dừng trong `O(log(min(a, b)))` bước."
                ]),
                ("test_design", "Kiểm thử với số 0 và cặp nguyên tố cùng nhau", [
                    "`gcd(12, 18) == 6`, `gcd(7, 5) == 1`, `gcd(0, 5) == 5`."
                ]),
            ],
            "hints": [
                ("Tính chất số dư", "Nếu `d` chia hết cả `a` và `b` thì `d` cũng chia hết phần dư `a % b`."),
                ("Tính dừng", "Phần dư `a % b` luôn nhỏ hơn `b` nên `b` giảm dần về `0`."),
                ("Tốc độ", "Giảm rất nhanh theo cấp số logarit: `O(log(min(a, b)))`.")
            ],
        },
        "en": {
            "prompt": "Explain how the Euclidean algorithm in `gcd(a, b)` finds the Greatest Common Divisor. Why is `a, b = b, a % b` guaranteed to terminate at `b == 0`?",
            "constraints": ["Explain the remainder property mathematically."],
            "criteria": [
                ("correctness_argument", "Explain invariant gcd(a, b) == gcd(b, a % b)", [
                    "Any common divisor of `a` and `b` also divides `a % b`, so `gcd(a, b) == gcd(b, a % b)`. When `b == 0`, `gcd(a, 0) == |a|`."
                ]),
                ("complexity_analysis", "Termination and O(log(min(a, b))) time", [
                    "Because `0 <= a % b < |b|`, `|b|` strictly decreases each iteration, terminating in `O(log(min(a, b)))` steps."
                ]),
                ("test_design", "Test zero and coprime inputs", [
                    "`gcd(12, 18) == 6`, `gcd(7, 5) == 1`, `gcd(0, 5) == 5`."
                ]),
            ],
            "hints": [
                ("Divisor invariant", "If `d` divides both `a` and `b`, `d` also divides `a % b`."),
                ("Why it stops", "The remainder is strictly smaller than `b`, so `b` reaches `0`."),
                ("Complexity", "`O(log(min(a, b)))` time, `O(1)` space.")
            ],
        },
    },
    {
        "slug": "prime_check_sqrt_n",
        "company": "Toán / DSA",
        "difficulty": "foundational",
        "source_id": "source.thealgorithms.python.bisect_left",
        "code": "def is_prime(n: int) -> bool:\n    if n < 2:\n        return False\n    i = 2\n    while i * i <= n:\n        if n % i == 0:\n            return False\n        i += 1\n    return True",
        "vi": {
            "prompt": "Khi kiểm tra một số nguyên `n` có phải số nguyên tố hay không, vì sao ta chỉ cần kiểm tra các ước từ `2` đến $\\sqrt{n}$ (`i * i <= n`) thay vì kiểm tra tới `n - 1`?",
            "constraints": ["Chứng minh ngắn gọn bằng phản chứng hoặc cặp ước số `a * b = n`."],
            "criteria": [
                ("correctness_argument", "Chứng minh nếu n = a * b thì ít nhất một thừa số <= sqrt(n)", [
                    "Nếu `n` là hợp số (`n = a * b` với `1 < a <= b < n`), không thể cả `a` và `b` đều lớn hơn `sqrt(n)` vì khi đó `a * b > n`. Do đó luôn có ít nhất một ước `<= sqrt(n)`."
                ]),
                ("complexity_analysis", "Giảm từ O(n) xuống O(sqrt(n))", [
                    "Vòng lặp chỉ chạy tối đa `sqrt(n)` bước nên độ phức tạp là `O(sqrt(n))`."
                ]),
                ("test_design", "Kiểm thử số < 2 và số chính phương", [
                    "`is_prime(1) is False`, `is_prime(2) is True`, `is_prime(9) is False` (lưu ý dấu `<=` trong `i * i <= n`)."
                ]),
            ],
            "hints": [
                ("Cặp ước số", "Mọi ước lớn hơn `sqrt(n)` luôn đi kèm với một ước đối ứng nhỏ hơn `sqrt(n)`."),
                ("Dấu <=", "Nếu viết `i * i < n` thay vì `<=`, số chính phương như `4` hoặc `9` sẽ bị nhận nhầm là số nguyên tố!"),
                ("Độ phức tạp", "`O(sqrt(n))` thời gian, `O(1)` bộ nhớ.")
            ],
        },
        "en": {
            "prompt": "When checking whether an integer `n` is prime, why do we only need to test divisors up to $\\sqrt{n}$ (`i * i <= n`) instead of `n - 1`?",
            "constraints": ["Prove briefly using factor pairs `a * b = n`."],
            "criteria": [
                ("correctness_argument", "Prove one factor must be <= sqrt(n)", [
                    "If `n = a * b` with `1 < a <= b < n`, both factors cannot exceed `sqrt(n)` (otherwise `a * b > n`), so at least one factor is `<= sqrt(n)`."
                ]),
                ("complexity_analysis", "Reduce O(n) to O(sqrt(n))", [
                    "The loop runs at most `sqrt(n)` times -> `O(sqrt(n))` time and `O(1)` space."
                ]),
                ("test_design", "Test n < 2 and perfect squares", [
                    "`is_prime(1) is False`, `is_prime(2) is True`, `is_prime(9) is False` (note `<=` in `i * i <= n`)."
                ]),
            ],
            "hints": [
                ("Factor pairs", "Any factor larger than `sqrt(n)` has a partner factor smaller than `sqrt(n)`."),
                ("Why <=", "Using `<` instead of `<=` would misclassify perfect squares like `9` as prime."),
                ("Complexity", "`O(sqrt(n))` time.")
            ],
        },
    },
    {
        "slug": "max_subarray_kadane",
        "company": "DSA / Array",
        "difficulty": "applied",
        "source_id": "source.tech_interview_handbook.array_stack",
        "code": "def max_subarray_sum(nums: list[int]) -> int:\n    current = best = nums[0]\n    for x in nums[1:]:\n        current = max(x, current + x)\n        best = max(best, current)\n    return best",
        "vi": {
            "prompt": "Giải thích ý nghĩa dòng `current = max(x, current + x)` trong thuật toán Kadane tìm tổng đoạn con liên tiếp lớn nhất bên dưới.",
            "constraints": ["Xét trường hợp mảng có chứa cả số âm (ví dụ `[-2, 1, -3, 4, -1, 2, 1]`)."],
            "criteria": [
                ("correctness_argument", "Giải thích quyết định giữ hay bỏ đoạn cộng dồn cũ", [
                    "Nếu tổng đoạn trước (`current`) đã âm thì cộng thêm vào `x` chỉ làm giảm giá trị; khi đó `max(x, current + x)` chọn `x` để bắt đầu một đoạn con mới từ `x`."
                ]),
                ("complexity_analysis", "Phân tích O(n) thời gian, O(1) bộ nhớ", [
                    "Chỉ duyệt 1 vòng qua mảng nên đạt `O(n)` thời gian và `O(1)` bộ nhớ phụ."
                ]),
                ("test_design", "Kiểm thử mảng toàn số âm", [
                    "Với `[-5, -2, -8]`, nhờ khởi tạo `nums[0]` nên hàm trả về `-2` đúng thay vì `0`."
                ]),
            ],
            "hints": [
                ("Khi nào nên bỏ đoạn cũ?", "Nếu `current < 0`, việc kéo theo đoạn cũ sẽ làm tổng mới nhỏ hơn chính `x`."),
                ("Mảng toàn số âm", "Khởi tạo `current = best = nums[0]` (thay vì `0`) giúp trả đúng số âm lớn nhất khi cả mảng đều âm."),
                ("Độ phức tạp", "`O(n)` thời gian, `O(1)` bộ nhớ.")
            ],
        },
        "en": {
            "prompt": "Explain the meaning of `current = max(x, current + x)` in Kadane's algorithm below for finding the maximum contiguous subarray sum.",
            "constraints": ["Consider arrays containing negative numbers (e.g., `[-2, 1, -3, 4, -1, 2, 1]`)."],
            "criteria": [
                ("correctness_argument", "Explain extending vs restarting the subarray", [
                    "If the running sum `current` is negative, extending it lowers `x`; `max(x, current + x)` discards the negative prefix and starts fresh at `x`."
                ]),
                ("complexity_analysis", "Analyze O(n) time and O(1) space", [
                    "Single pass over the array takes `O(n)` time and `O(1)` auxiliary space."
                ]),
                ("test_design", "Test all-negative array", [
                    "For `[-5, -2, -8]`, initializing with `nums[0]` correctly returns `-2` instead of `0`."
                ]),
            ],
            "hints": [
                ("Discard negative prefix", "When `current < 0`, `x > current + x`, so starting a new subarray at `x` is better."),
                ("All-negative arrays", "Initializing `best = nums[0]` avoids wrongly returning `0`."),
                ("Complexity", "`O(n)` time, `O(1)` space.")
            ],
        },
    },
]
