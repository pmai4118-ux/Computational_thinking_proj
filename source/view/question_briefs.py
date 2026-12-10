"""Readable versions of selected workspace prompts, keyed by question revision."""

from dataclasses import dataclass


@dataclass(frozen=True)
class QuestionBrief:
    title: str
    context: str
    tasks: tuple[str, ...]


_BRIEFS: dict[tuple[str, int], QuestionBrief] = {
    ("prog.c02.closure_late_binding.v1", 2): QuestionBrief(
        "Hàm tạo trong vòng lặp",
        "Đoạn Python tạo danh sách các hàm tính bình phương, mỗi hàm được tạo ở một lượt lặp.",
        (
            "Nêu kết quả của `validators[1]()` và `validators[3]()`. Giải thích thời điểm mỗi hàm tra cứu biến trong closure.",
            "Đề xuất cách sửa để `validators[i]()` trả về đúng `i ** 2`.",
            "Nêu ca kiểm thử để xác nhận bản sửa.",
        ),
    ),
    ("prog.c02.closure_late_binding.en.v1", 1): QuestionBrief(
        "Functions created in a loop",
        "The Python snippet builds a list of square-computing functions, one per loop iteration.",
        (
            "Give the results of `validators[1]()` and `validators[3]()`. Explain when each function looks up its closure variable.",
            "Propose a fix so `validators[i]()` returns `i ** 2`.",
            "Give tests that verify the fix.",
        ),
    ),
    ("prog.c02.mutable_default_arg.v1", 1): QuestionBrief(
        "Tham số mặc định là danh sách",
        "Đoạn mã gọi `append_audit_event` hai lần mà không truyền `events`.",
        (
            "Hai lệnh in cho kết quả gì? Giải thích quy tắc của Python dẫn tới kết quả đó.",
            "Sửa hàm để mỗi lần bỏ qua `events` đều tạo danh sách mới. Nếu người gọi truyền danh sách, kể cả `[]`, hãy cập nhật chính danh sách đó.",
            "Nêu ca kiểm thử cụ thể cho cả hai cách gọi.",
        ),
    ),
    ("prog.c02.mutable_default_arg.en.v1", 1): QuestionBrief(
        "A list as a default parameter",
        "The snippet calls `append_audit_event` twice without passing `events`.",
        (
            "What do the two print statements output? Explain the Python rule behind the result.",
            "Make omitted `events` create a new list per call. If a caller supplies a list, including `[]`, update that list in place.",
            "Give concrete tests for both ways to call the function.",
        ),
    ),
    ("prog.bt.shallow_vs_deep_copy.vi.v1", 1): QuestionBrief(
        "Sao chép nông và sao chép sâu",
        "Đoạn Python tạo hai bản sao của một đơn hàng rồi thêm một món vào danh sách trong bản sao nông.",
        (
            'Hai lệnh in cho `order["items"]` và `deep["items"]` trả về gì?',
            "Với `dict.copy()`, `copy.copy()` và slice `[:]` (trên danh sách), tầng nào được sao chép và tầng nào còn dùng chung tham chiếu?",
            "Đối chiếu hành vi đó với `copy.deepcopy()` khi có đối tượng có thể thay đổi (mutable) lồng bên trong.",
        ),
    ),
    ("prog.bt.shallow_vs_deep_copy.en.v1", 1): QuestionBrief(
        "Shallow and deep copies",
        "The Python snippet makes two copies of an order and appends an item through the shallow copy.",
        (
            'What is printed for `order["items"]` and `deep["items"]`?',
            "With `dict.copy()`, `copy.copy()` and list slicing `[:]`, which layer is copied and which references are shared?",
            "Compare this with `copy.deepcopy()` when the object contains nested mutable collections.",
        ),
    ),
    ("algo.bt.merge_sort_divide_conquer.vi.v1", 1): QuestionBrief(
        "Merge Sort và tính ổn định",
        "Xem đoạn mã `merge_sort` và giả sử bước gộp chọn theo điều kiện `left[i] <= right[j]`.",
        (
            "Mô tả cách chia mảng, sắp xếp từng nửa rồi gộp. Vì sao dừng khi `len(arr) <= 1`?",
            "Giải thích vì sao thời gian xấu nhất là `O(n log n)` và điều gì xảy ra với thứ tự ban đầu của hai phần tử bằng nhau.",
            "Phân tích bộ nhớ phụ và nêu các ca kiểm thử biên.",
        ),
    ),
    ("algo.bt.merge_sort_divide_conquer.en.v1", 1): QuestionBrief(
        "Merge Sort and stability",
        "Read the `merge_sort` snippet and assume the merge uses the condition `left[i] <= right[j]`.",
        (
            "Explain how the array is split, how each half is sorted and how the halves are merged. Why stop at `len(arr) <= 1`?",
            "Explain the `O(n log n)` worst-case time and what happens to the original order of equal elements.",
            "Analyze auxiliary space and give boundary tests.",
        ),
    ),
    ("algo.bt.kadane_max_subarray.vi.v1", 1): QuestionBrief(
        "Kadane và tổng mảng con lớn nhất",
        "Hàm `max_subarray_sum` tìm tổng lớn nhất của một đoạn liên tiếp có ít nhất một phần tử.",
        (
            "Giải thích ý nghĩa của `current` và `best`. Vì sao tại mỗi phần tử `x`, hàm chọn giữa `x` và `current + x`?",
            "Vì sao khởi tạo cả hai biến bằng `nums[0]`? Điều gì xảy ra nếu dùng `0` với mảng toàn số âm?",
            "Phân tích thời gian và bộ nhớ phụ của đoạn mã. Nêu các ca kiểm thử biên.",
        ),
    ),
    ("algo.bt.kadane_max_subarray.en.v1", 1): QuestionBrief(
        "Kadane and the maximum subarray sum",
        "The function `max_subarray_sum` finds the largest sum of a nonempty contiguous subarray.",
        (
            "Explain what `current` and `best` represent. Why does the function choose between `x` and `current + x` for each element `x`?",
            "Why initialize both variables with `nums[0]`? What happens if you use `0` for an all-negative array?",
            "Analyze the snippet's time and auxiliary space. Give boundary tests.",
        ),
    ),
    ("case.c03.transfer_deadlock.v1", 1): QuestionBrief(
        "Deadlock khi chuyển điểm hai chiều",
        "A chuyển điểm cho B cùng lúc B chuyển cho A. Mỗi giao dịch khóa và cập nhật ví nguồn trước, rồi mới tới ví đích. Đôi lúc cơ sở dữ liệu báo deadlock và hủy một giao dịch.",
        (
            "Mô tả giao dịch nào giữ khóa nào và phải chờ khóa nào khi xảy ra deadlock.",
            "Đề xuất cách tránh vòng chờ và bảo toàn tổng số dư khi giao dịch thành công hoặc thất bại.",
            "Nêu cách kiểm thử hai yêu cầu chạy đồng thời và những kết quả cần kiểm tra.",
        ),
    ),
    ("case.c03.transfer_deadlock.en.v1", 1): QuestionBrief(
        "Deadlock during simultaneous transfers",
        "A transfers points to B while B transfers points to A. Each transaction locks and updates its source wallet before its destination. Occasionally the database reports a deadlock and aborts one transaction.",
        (
            "Identify the lock each transaction holds and the lock it waits for during a deadlock.",
            "Propose a way to prevent circular waits and preserve the total balance when transfers succeed or fail.",
            "Describe a concurrent test and what results it should check.",
        ),
    ),
    ("review.bt.float_money_precision_bug.vi.v1", 1): QuestionBrief(
        "Sai số khi tính tiền bằng float",
        "Hàm Python trong đoạn mã dùng `float` để tính tiền sau thuế rồi làm tròn đến hai chữ số.",
        (
            "Giải thích vì sao `0.1 + 0.2 == 0.3` là `False` trong biểu diễn nhị phân IEEE 754 và vì sao `round(..., 2)` chưa xử lý được sai số tích lũy.",
            "Đề xuất cách tính bằng `Decimal` tạo từ chuỗi hoặc bằng đơn vị tiền nguyên nhỏ nhất.",
            "Nêu các ca kiểm thử cho bản sửa.",
        ),
    ),
    ("review.bt.float_money_precision_bug.en.v1", 1): QuestionBrief(
        "Rounding errors in money calculations",
        "The Python function uses `float` to calculate the total with tax and rounds it to two decimal places.",
        (
            "Explain why `0.1 + 0.2 == 0.3` is `False` with IEEE 754 binary floating-point and why `round(..., 2)` cannot eliminate cumulative errors.",
            "Propose a fix using `Decimal` from strings or integer minor units.",
            "Write tests for the fix.",
        ),
    ),
    ("algo.c04.bisect_left_bounds.v1", 1): QuestionBrief(
        "Tìm vị trí chèn bên trái",
        "Với mảng số nguyên đã sắp xếp, `bisect_left` trả về vị trí đầu tiên có giá trị `>= item`. Nếu mọi giá trị đều nhỏ hơn, hàm trả về độ dài mảng.",
        (
            "Nêu điều luôn đúng sau mỗi vòng lặp (bất biến) và dùng nó để giải thích vì sao hàm tìm đúng vị trí bên trái khi có giá trị trùng.",
            "Phân tích thời gian chạy và bộ nhớ phụ.",
            "Đề xuất các ca kiểm thử biên.",
        ),
    ),
    ("algo.c04.bisect_left_bounds.en.v1", 1): QuestionBrief(
        "Finding the leftmost insertion point",
        "On a sorted integer array, `bisect_left` returns the first position with a value `>= item`. If all values are smaller, it returns the array length.",
        (
            "State the loop invariant and use it to explain why the function finds the leftmost position when duplicates exist.",
            "Analyze the running time and auxiliary space.",
            "Propose boundary tests.",
        ),
    ),
}


def question_brief(question_id: str, version: int, track: str) -> QuestionBrief | None:
    """Use the authored brief only for the matching Python question revision."""
    if track != "python_backend":
        return None
    return _BRIEFS.get((question_id, version))
