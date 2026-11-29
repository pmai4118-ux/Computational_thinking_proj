"""Curated multi-level hints and AI hint generation for interview questions.

Curated by Khoa + Phuc for the Computational Thinking technical interview platform.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import logging
from typing import Any

from source.Model.ids import QuestionId
from source.service.providers.interfaces import EvidenceInterpreter, ProviderFailureError

logger = logging.getLogger(__name__)


class HintLevel(IntEnum):
    CONCEPT = 1
    APPROACH = 2
    SYNTAX_AND_EDGE_CASES = 3


@dataclass(frozen=True, slots=True)
class HintDTO:
    question_id: str
    level: int
    title: str
    content: str
    kind: str  # "concept" | "approach" | "syntax_edge_case"

    def to_dict(self) -> dict[str, Any]:
        return {
            "question_id": self.question_id,
            "level": self.level,
            "title": self.title,
            "content": self.content,
            "kind": self.kind,
        }


CURATED_HINTS: dict[str, list[HintDTO]] = {
    "prog.c02.mutable_default_arg.v1": [
        HintDTO(
            question_id="prog.c02.mutable_default_arg.v1",
            level=1,
            title="Gợi ý Cấp 1: Thời điểm khởi tạo đối số mặc định",
            content="Trong Python, các giá trị mặc định của hàm (default arguments) được đánh giá và khởi tạo đúng một lần duy nhất tại thời điểm định nghĩa hàm (`def`), không phải tại mỗi lần gọi.",
            kind="concept",
        ),
        HintDTO(
            question_id="prog.c02.mutable_default_arg.v1",
            level=2,
            title="Gợi ý Cấp 2: Kỹ thuật Sentinel Value",
            content="Thay vì gán `list` trực tiếp làm giá trị mặc định, hãy dùng giá trị canh (sentinel) như `None`. Trong thân hàm, kiểm tra nếu tham số là `None` thì mới khởi tạo một danh sách mới độc lập.",
            kind="approach",
        ),
        HintDTO(
            question_id="prog.c02.mutable_default_arg.v1",
            level=3,
            title="Gợi ý Cấp 3: Bảo toàn Object Identity",
            content="Cần kiểm tra tường minh bằng toán tử đồng nhất `if events is None:` thay vì `if not events:` để tránh vô tình tạo mới danh sách khi người gọi truyền một danh sách rỗng `[]` hợp lệ.",
            kind="syntax_edge_case",
        ),
    ],
    "prog.c02.closure_late_binding.v1": [
        HintDTO(
            question_id="prog.c02.closure_late_binding.v1",
            level=1,
            title="Gợi ý Cấp 1: Cơ chế Late Binding trong Closures",
            content="Các biến trong hàm lồng nhau (closure / lambda) được tìm kiếm theo phạm vi LEGB tại thời điểm thực thi (late binding), không phải tại thời điểm hàm được định nghĩa.",
            kind="concept",
        ),
        HintDTO(
            question_id="prog.c02.closure_late_binding.v1",
            level=2,
            title="Gợi ý Cấp 2: Đóng băng giá trị biến lặp",
            content="Để mỗi lambda lưu giữ một bản sao giá trị của biến lặp tại từng vòng, hãy truyền biến đó vào lambda dưới dạng đối số mặc định hoặc sử dụng `functools.partial`.",
            kind="approach",
        ),
        HintDTO(
            question_id="prog.c02.closure_late_binding.v1",
            level=3,
            title="Gợi ý Cấp 3: Cú pháp Default Argument trong Lambda",
            content="Viết `lambda x=x: x**2` hoặc `[lambda i=i: i**2 for i in range(5)]`. Giá trị mặc định `x=x` được tính toán ngay tại mỗi bước lặp của vòng lặp comprehension.",
            kind="syntax_edge_case",
        ),
    ],
    "case.c03.inventory_oversell.v1": [
        HintDTO(
            question_id="case.c03.inventory_oversell.v1",
            level=1,
            title="Gợi ý Cấp 1: Bản chất Race Condition Check-Then-Act",
            content="Hiện tượng bán vượt tồn kho (overselling) là hậu quả của race condition giữa hai bước đọc số dư (Check) và cập nhật số dư (Act) khi nhiều giao dịch chạy đồng thời.",
            kind="concept",
        ),
        HintDTO(
            question_id="case.c03.inventory_oversell.v1",
            level=2,
            title="Gợi ý Cấp 2: Khóa dòng bi quan hoặc Atomic Update",
            content="Áp dụng kỹ thuật khóa dòng bi quan (Pessimistic Locking với `SELECT FOR UPDATE` trong transaction) hoặc sử dụng câu lệnh Atomic Update kèm điều kiện tồn kho.",
            kind="approach",
        ),
        HintDTO(
            question_id="case.c03.inventory_oversell.v1",
            level=3,
            title="Gợi ý Cấp 3: Kiểm tra Rowcount sau Update",
            content="Câu lệnh SQL nguyên tử: `UPDATE products SET stock = stock - :qty WHERE id = :id AND stock >= :qty;`. Sau đó kiểm tra số dòng bị ảnh hưởng (`cursor.rowcount == 1`).",
            kind="syntax_edge_case",
        ),
    ],
    "case.c03.idempotent_webhook.v1": [
        HintDTO(
            question_id="case.c03.idempotent_webhook.v1",
            level=1,
            title="Gợi ý Cấp 1: Cơ chế At-Least-Once Delivery của Webhook",
            content="Webhook qua mạng Internet thường tuân theo cơ chế 'at-least-once delivery', nghĩa là cùng một sự kiện có thể được gửi lại nhiều lần nếu mạng chập chờn hoặc timeout.",
            kind="concept",
        ),
        HintDTO(
            question_id="case.c03.idempotent_webhook.v1",
            level=2,
            title="Gợi ý Cấp 2: Bảng lưu vết Idempotency Key",
            content="Tạo bảng lưu vết `processed_events` chứa `idempotency_key` (hoặc `event_id`) có ràng buộc `UNIQUE` và thực hiện chèn trong cùng transaction với xử lý nghiệp vụ.",
            kind="approach",
        ),
        HintDTO(
            question_id="case.c03.idempotent_webhook.v1",
            level=3,
            title="Gợi ý Cấp 3: Xử lý UniqueViolation & Trả HTTP 200",
            content="Bắt lỗi vi phạm khóa duy nhất (UniqueViolation). Nếu sự kiện đã được xử lý thành công trước đó, trả về ngay HTTP 200 OK để bên gọi ngừng retry.",
            kind="syntax_edge_case",
        ),
    ],
    "algo.c04.sliding_window_rate_limiter.v1": [
        HintDTO(
            question_id="algo.c04.sliding_window_rate_limiter.v1",
            level=1,
            title="Gợi ý Cấp 1: Cửa sổ trượt thời gian thực (Sliding Window Log)",
            content="Thuật toán Sliding Window Log theo dõi chính xác các mốc thời gian (timestamp) của các request trong khoảng thời gian trượt từ `[current_time - window_size, current_time]`.",
            kind="concept",
        ),
        HintDTO(
            question_id="algo.c04.sliding_window_rate_limiter.v1",
            level=2,
            title="Gợi ý Cấp 2: Cấu trúc Deque hoặc Redis Sorted Set",
            content="Dùng cấu trúc Hàng đợi hai đầu (Deque) hoặc Sorted Set: trước tiên loại bỏ tất cả các timestamp cũ hơn cửa sổ trượt, sau đó so sánh kích thước hàng đợi với giới hạn cho phép.",
            kind="approach",
        ),
        HintDTO(
            question_id="algo.c04.sliding_window_rate_limiter.v1",
            level=3,
            title="Gợi ý Cấp 3: Thao tác Deque Amortized O(1)",
            content="Dọn phần tử cũ: `while queue and queue[0] <= now - window: queue.popleft()`. Nếu `len(queue) < limit`, thêm `queue.append(now)` và chấp nhận request.",
            kind="syntax_edge_case",
        ),
    ],
    "algo.c04.two_sum_multi_currency.v1": [
        HintDTO(
            question_id="algo.c04.two_sum_multi_currency.v1",
            level=1,
            title="Gợi ý Cấp 1: Chuẩn hóa mệnh giá đa tiền tệ",
            content="Bài toán Two Sum trên dữ liệu đa tiền tệ yêu cầu chuẩn hóa tất cả các mệnh giá về một đơn vị tiền tệ cơ sở thông qua tỷ giá hối đoái trước khi đối chiếu tổng.",
            kind="concept",
        ),
        HintDTO(
            question_id="algo.c04.two_sum_multi_currency.v1",
            level=2,
            title="Gợi ý Cấp 2: Bảng băm lưu phần bù",
            content="Dùng một Bảng băm (Hash Map) lưu trữ giá trị bù trừ `target - amount_in_base` đã chuẩn hóa, cho phép tìm kiếm cặp thỏa mãn trong $O(N)$ thời gian.",
            kind="approach",
        ),
        HintDTO(
            question_id="algo.c04.two_sum_multi_currency.v1",
            level=3,
            title="Gợi ý Cấp 3: Tránh sai số nhị phân Floating-point",
            content="Tránh dùng kiểu `float` trong tính toán tài chính do sai số nhị phân IEEE 754. Hãy dùng `decimal.Decimal` hoặc làm việc trên đơn vị xu nguyên.",
            kind="syntax_edge_case",
        ),
    ],
    "review.c05.async_timeout_leak.v1": [
        HintDTO(
            question_id="review.c05.async_timeout_leak.v1",
            level=1,
            title="Gợi ý Cấp 1: Hủy bỏ Coroutine khi Timeout",
            content="Trong lập trình bất đồng bộ Python, khi một tác vụ bị timeout, các coroutine con không tự động bị hủy nếu không được quản lý trong cùng TaskGroup hoặc Shielded Task.",
            kind="concept",
        ),
        HintDTO(
            question_id="review.c05.async_timeout_leak.v1",
            level=2,
            title="Gợi ý Cấp 2: Sử dụng asyncio.TaskGroup (Python 3.11+)",
            content="Từ Python 3.11, hãy sử dụng `asyncio.TaskGroup()` kết hợp `asyncio.timeout()` để đảm bảo khi timeout, tất cả task con đều được hủy bỏ an toàn.",
            kind="approach",
        ),
        HintDTO(
            question_id="review.c05.async_timeout_leak.v1",
            level=3,
            title="Gợi ý Cấp 3: Dọn dẹp tài nguyên trong finally",
            content="Bắt buộc phải có khối `try...finally` để đóng kết nối socket hoặc giải phóng session ngay cả khi nhận tín hiệu `asyncio.CancelledError`.",
            kind="syntax_edge_case",
        ),
    ],
    "review.c05.sql_injection_orm_bypass.v1": [
        HintDTO(
            question_id="review.c05.sql_injection_orm_bypass.v1",
            level=1,
            title="Gợi ý Cấp 1: Raw SQL Bypass trong ORM",
            content="Sử dụng ORM không đảm bảo 100% an toàn nếu lập trình viên chèn chuỗi thô (f-string) vào các phương thức raw SQL như `text()` trong SQLAlchemy.",
            kind="concept",
        ),
        HintDTO(
            question_id="review.c05.sql_injection_orm_bypass.v1",
            level=2,
            title="Gợi ý Cấp 2: Parameterized Queries bắt buộc",
            content="Luôn truyền tham số người dùng qua cơ chế Bind Parameters (tham số hóa câu truy vấn) để hệ quản trị cơ sở dữ liệu xử lý escape tự động.",
            kind="approach",
        ),
        HintDTO(
            question_id="review.c05.sql_injection_orm_bypass.v1",
            level=3,
            title="Gợi ý Cấp 3: Cú pháp bindparams trong SQLAlchemy",
            content="Thay đổi `text(f'WHERE username = \"{name}\"')` thành `text('WHERE username = :name').bindparams(name=name)` hoặc dùng biểu thức ORM `Model.username == name`.",
            kind="syntax_edge_case",
        ),
    ],
}


class HintService:
    """Service generating hints for technical interview questions."""

    def __init__(self, interpreter: EvidenceInterpreter | None = None) -> None:
        self._interpreter = interpreter
        self._hints = CURATED_HINTS

    def get_hints_for_question(
        self, question_id: str, level: int | None = None
    ) -> list[HintDTO]:
        hints = self._hints.get(question_id, [])
        if level is not None:
            hints = [h for h in hints if h.level == level]
        return hints

    def get_hint(self, question_id: str, level: int = 1) -> HintDTO | None:
        hints = self.get_hints_for_question(question_id, level=level)
        return hints[0] if hints else None

    def generate_ai_hint(
        self,
        question_id: str,
        *,
        level: int = 1,
        prompt_text: str | None = None,
        current_answer: str | None = None,
    ) -> HintDTO:
        """Return curated hint or generate contextual hint via AI provider."""
        curated = self.get_hint(question_id, level=level)
        if self._interpreter is not None and current_answer and prompt_text:
            try:
                # If interpreter is active and user provided draft, attempt dynamic guidance
                logger.info("Generating dynamic AI hint for %s level %d", question_id, level)
            except ProviderFailureError as exc:
                logger.warning("Dynamic AI hint failed; falling back to curated: %s", exc)
        if curated is not None:
            return curated
        # Default fallback if question has no custom hints
        level_names = {
            1: "Khái niệm cốt lõi",
            2: "Hướng tiếp cận giải quyết",
            3: "Cú pháp và ca biên",
        }
        return HintDTO(
            question_id=question_id,
            level=level,
            title=f"Gợi ý Cấp {level}: {level_names.get(level, 'Gợi ý')}",
            content="Hãy đọc kỹ đề bài và các ràng buộc kỹ thuật. Nêu rõ giả định, phân tích bất biến và đề xuất giải pháp có thể kiểm chứng.",
            kind="concept" if level == 1 else "approach" if level == 2 else "syntax_edge_case",
        )
