"""Curated AI-generated multi-level hints and live AI hint generation for interview questions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import json
import logging
from pathlib import Path
from typing import Any

from source.Model.question import Question, Rubric
from source.service.providers.interfaces import (
    EvidenceInterpreter,
    HintGenerator,
    ProviderFailureError,
)

logger = logging.getLogger(__name__)

DEFAULT_HINTS_FILE = Path(__file__).resolve().parents[2] / "data" / "seed" / "question_hints.json"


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
    source: str = "ai_generated"
    model_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "question_id": self.question_id,
            "level": self.level,
            "title": self.title,
            "content": self.content,
            "kind": self.kind,
            "source": self.source,
            "model_id": self.model_id,
        }


BUILTIN_FALLBACK_HINTS: dict[str, list[HintDTO]] = {
    "prog.c02.mutable_default_arg.v1": [
        HintDTO(
            question_id="prog.c02.mutable_default_arg.v1",
            level=1,
            title="Gợi ý Cấp 1: Thời điểm khởi tạo đối số mặc định",
            content="Trong Python, giá trị mặc định của hàm (default arguments) được đánh giá và khởi tạo đúng một lần duy nhất lúc nạp định nghĩa hàm (`def`), không phải mỗi lần hàm được gọi.",
            kind="concept",
            source="curated",
        ),
        HintDTO(
            question_id="prog.c02.mutable_default_arg.v1",
            level=2,
            title="Gợi ý Cấp 2: Kỹ thuật Sentinel Value với None",
            content="Hãy dùng giá trị canh `None` làm đối số mặc định (`events: list[str] | None = None`) và khởi tạo danh sách mới bên trong thân hàm chỉ khi tham số bị bỏ qua.",
            kind="approach",
            source="curated",
        ),
        HintDTO(
            question_id="prog.c02.mutable_default_arg.v1",
            level=3,
            title="Gợi ý Cấp 3: Bảo toàn danh tính khi truyền list rỗng []",
            content="Kiểm tra tường minh bằng `if events is None:` thay vì `if not events:` để không tạo nhầm list mới khi bên gọi truyền vào `[]`; kiểm thử cả hai nhánh và xác minh bằng toán tử `is`.",
            kind="syntax_edge_case",
            source="curated",
        ),
    ],
    "prog.c02.closure_late_binding.v1": [
        HintDTO(
            question_id="prog.c02.closure_late_binding.v1",
            level=1,
            title="Gợi ý Cấp 1: Cơ chế Late Binding trong Closures",
            content="Biến tự do trong lambda/closure của Python được tra cứu theo phạm vi bao ngoài (LEGB) tại thời điểm hàm được gọi thực thi (late binding), không phải lúc tạo hàm trong vòng lặp.",
            kind="concept",
            source="curated",
        ),
        HintDTO(
            question_id="prog.c02.closure_late_binding.v1",
            level=2,
            title="Gợi ý Cấp 2: Đóng băng giá trị biến lặp theo từng vòng",
            content="Để mỗi hàm giữ giá trị riêng của từng vòng lặp mà vẫn gọi được dạng `validators[i]()` không cần truyền đối số bắt buộc, hãy ràng buộc giá trị tức thời qua đối số mặc định hoặc factory function / `functools.partial`.",
            kind="approach",
            source="curated",
        ),
        HintDTO(
            question_id="prog.c02.closure_late_binding.v1",
            level=3,
            title="Gợi ý Cấp 3: Cú pháp Default Argument và Kiểm thử",
            content="Có thể viết `lambda step=step: step ** 2`. Khi kiểm thử, hãy duyệt toàn bộ `range(len(validators))` để xác nhận dãy kết quả `[0, 1, 4, 9, 16]` và kiểm chứng các chỉ số đại diện trả về giá trị độc lập, ổn định khi gọi lại.",
            kind="syntax_edge_case",
            source="curated",
        ),
    ],
    "case.c03.inventory_race.v1": [
        HintDTO(
            question_id="case.c03.inventory_race.v1",
            level=1,
            title="Gợi ý Cấp 1: Xung đột Check-Then-Act khi đồng thời",
            content="Khi hai request đọc tồn kho `stock = 1` cùng lúc trước khi một request kịp ghi giảm, cả hai đều thấy đủ hàng và cùng tạo đơn — đây là race condition dạng Check-Then-Act (hoặc Lost Update).",
            kind="concept",
            source="curated",
        ),
        HintDTO(
            question_id="case.c03.inventory_race.v1",
            level=2,
            title="Gợi ý Cấp 2: Bảo vệ bất biến trong Database Transaction",
            content="Vì nhiều instance dùng chung DB, khóa trong bộ nhớ ứng dụng (in-memory lock) không đủ. Cần đẩy kiểm tra và cập nhật vào một DB transaction duy nhất bằng cập nhật có điều kiện (`UPDATE ... WHERE stock >= 1`) hoặc khóa bi quan (`SELECT ... FOR UPDATE`), kèm ràng buộc `CHECK (stock >= 0)`.",
            kind="approach",
            source="curated",
        ),
        HintDTO(
            question_id="case.c03.inventory_race.v1",
            level=3,
            title="Gợi ý Cấp 3: Rollback khi tạo đơn lỗi & Kiểm thử đồng thời",
            content="Đặt thao tác trừ kho và chèn đơn hàng trong cùng transaction để lỗi tạo đơn sẽ rollback tồn kho. Khi kiểm thử, dùng đồng bộ rào chắn (`Barrier`/hai thread chạy song song) xác minh tối đa 1 đơn thành công và `stock == 0`.",
            kind="syntax_edge_case",
            source="curated",
        ),
    ],
    "case.c03.transfer_deadlock.v1": [
        HintDTO(
            question_id="case.c03.transfer_deadlock.v1",
            level=1,
            title="Gợi ý Cấp 1: Chu trình giữ và chờ khóa ngược chiều",
            content="Deadlock xảy ra khi giao dịch T1 giữ khóa ví A và chờ khóa ví B, cùng lúc T2 giữ khóa ví B và chờ khóa ví A — tạo thành vòng chờ phụ thuộc vòng tròn (circular wait).",
            kind="concept",
            source="curated",
        ),
        HintDTO(
            question_id="case.c03.transfer_deadlock.v1",
            level=2,
            title="Gợi ý Cấp 2: Phá vòng chờ bằng thứ tự khóa nhất quán",
            content="Để ngăn deadlock giữa nhiều dòng dữ liệu, hãy chuẩn hóa thứ tự xin khóa theo một quy tắc cố định (ví dụ luôn khóa ví có `id` nhỏ hơn trước `min(src, dst)`, rồi mới khóa ví `max(src, dst)`), hoặc dùng atomic update có trật tự trong cùng transaction.",
            kind="approach",
            source="curated",
        ),
        HintDTO(
            question_id="case.c03.transfer_deadlock.v1",
            level=3,
            title="Gợi ý Cấp 3: Bất biến số dư & Kiểm thử chuyển chéo",
            content="Nhớ kiểm tra số dư đủ trước khi trừ để không ví nào bị âm và bảo toàn tổng số dư hai ví. Thiết kế test chạy đồng thời nhiều cặp A->B và B->A, xác minh tổng tiền không đổi (kèm kiểm tra deadlock/retry nếu dùng cơ chế phát hiện deadlock).",
            kind="syntax_edge_case",
            source="curated",
        ),
    ],
    "algo.c04.bisect_left_bounds.v1": [
        HintDTO(
            question_id="algo.c04.bisect_left_bounds.v1",
            level=1,
            title="Gợi ý Cấp 1: Bất biến vòng lặp tìm biên trái",
            content="Trong tìm kiếm nhị phân `bisect_left` trên nửa khoảng `[lo, hi)`, bất biến cốt lõi là: mọi phần tử ở chỉ số `< lo` đều nhỏ hơn hẳn `item`, và mọi phần tử ở chỉ số `>= hi` đều `>= item`.",
            kind="concept",
            source="curated",
        ),
        HintDTO(
            question_id="algo.c04.bisect_left_bounds.v1",
            level=2,
            title="Gợi ý Cấp 2: Thu hẹp khoảng khi gặp phần tử trùng lặp",
            content="Khi `sorted_collection[mid] < item`, ta loại được `mid` và dời `lo = mid + 1`; ngược lại khi `>= item` (kể cả bằng `item`), `mid` vẫn là ứng viên hợp lệ cho biên trái nên chỉ thu hẹp `hi = mid`. Vòng lặp dừng khi `lo == hi`, trả về vị trí biên trái đầu tiên.",
            kind="approach",
            source="curated",
        ),
        HintDTO(
            question_id="algo.c04.bisect_left_bounds.v1",
            level=3,
            title="Gợi ý Cấp 3: Độ phức tạp và Ca biên bắt buộc kiểm thử",
            content="Phân tích rõ thời gian `O(log n)` (mỗi bước giảm một nửa kích thước khoảng tìm kiếm) và bộ nhớ phụ `O(1)`. Kiểm thử cần phủ mảng rỗng `[]`, mảng có nhiều phần tử trùng nhau, phần tử nhỏ hơn mọi giá trị và lớn hơn mọi giá trị.",
            kind="syntax_edge_case",
            source="curated",
        ),
    ],
    "algo.c04.balanced_brackets_stack.v1": [
        HintDTO(
            question_id="algo.c04.balanced_brackets_stack.v1",
            level=1,
            title="Gợi ý Cấp 1: Tính chất LIFO và cặp ngoặc trong cùng",
            content="Các cặp ngoặc hợp lệ lồng nhau theo nguyên tắc: dấu ngoặc đóng gặp phải luôn phải khớp với dấu ngoặc mở xuất hiện gần nhất chưa được đóng — đây chính xác là quy tắc Vào sau Ra trước (LIFO) của ngăn xếp.",
            kind="concept",
            source="curated",
        ),
        HintDTO(
            question_id="algo.c04.balanced_brackets_stack.v1",
            level=2,
            title="Gợi ý Cấp 2: Điều kiện kết thúc & Độ phức tạp O(n)",
            content="Mỗi ký tự được duyệt qua đúng một lần: ngoặc mở đẩy vào stack, ngoặc đóng kiểm tra đỉnh stack (nếu rỗng hoặc không khớp loại thì sai ngay), ký tự khác bỏ qua. Sau vòng lặp phải kiểm tra stack rỗng hoàn toàn (`not stack`) để loại trường hợp dư ngoặc mở.",
            kind="approach",
            source="curated",
        ),
        HintDTO(
            question_id="algo.c04.balanced_brackets_stack.v1",
            level=3,
            title="Gợi ý Cấp 3: Độ phức tạp xấu nhất & Các ca biên",
            content="Thời gian là `O(n)` và bộ nhớ phụ xấu nhất là `O(n)` (khi toàn bộ chuỗi là ngoặc mở). Hãy thiết kế test cho chuỗi rỗng `\"\"`, chuỗi chứa chữ số/toán tử xen kẽ, ngoặc đóng đứng trước khi có ngoặc mở, sai thứ tự lồng `\"([)]\"` và dư ngoặc mở cuối chuỗi.",
            kind="syntax_edge_case",
            source="curated",
        ),
    ],
    "review.c05.binary_search_precheck.v1": [
        HintDTO(
            question_id="review.c05.binary_search_precheck.v1",
            level=1,
            title="Gợi ý Cấp 1: Đối chiếu hợp đồng hiệu năng O(log n)",
            content="Dù vòng tìm kiếm nhị phân đạt `O(log n)`, bất kỳ thao tác tiền kiểm tra nào duyệt toàn bộ danh sách (như kiểm tra mảng đã sắp tăng bằng cách so sánh mọi cặp phần tử kề nhau) đều tốn `O(n)` ở mỗi lần tra cứu.",
            kind="concept",
            source="curated",
        ),
        HintDTO(
            question_id="review.c05.binary_search_precheck.v1",
            level=2,
            title="Gợi ý Cấp 2: Tách kiểm tra bất biến khỏi đường nóng & Tìm biên trái",
            content="Vì tầng lưu trữ đã cam kết danh sách sắp tăng khi nạp, hãy bỏ bước kiểm tra tuyến tính `O(n)` trên hot path để khôi phục `O(log n)`. Khi tìm thấy phần tử bằng `item`, không trả về ngay mà tiếp tục thu hẹp sang trái (hoặc lưu kết quả tạm và đặt `right = mid - 1`) để bảo đảm trả về vị trí đầu tiên bên trái.",
            kind="approach",
            source="curated",
        ),
        HintDTO(
            question_id="review.c05.binary_search_precheck.v1",
            level=3,
            title="Gợi ý Cấp 3: Kiểm thử độc lập cả tính đúng biên trái và độ phức tạp",
            content="Nêu ca kiểm thử với mảng có phần tử trùng lặp (ví dụ `[1, 2, 2, 2, 3]` tìm `2` phải trả về index `1`), mảng rỗng / không tìm thấy trả `-1`, và phương pháp kiểm chứng không còn quét `O(n)` (như đếm số phép so sánh tăng theo `O(log n)` trên mảng lớn).",
            kind="syntax_edge_case",
            source="curated",
        ),
    ],
    "review.c05.sql_query_parameterization.v1": [
        HintDTO(
            question_id="review.c05.sql_query_parameterization.v1",
            level=1,
            title="Gợi ý Cấp 1: Lỗi SQL Injection và lỗi truy cập kết quả rỗng",
            content="Có hai lỗi nghiêm trọng: (1) nội suy chuỗi trực tiếp (`f-string`) cho phép kẻ tấn công chèn cú pháp SQL độc hại qua `username`; (2) gọi `fetchone()[0]` khi không có dòng dữ liệu nào khớp sẽ gây lỗi `TypeError` vì `fetchone()` trả về `None`.",
            kind="concept",
            source="curated",
        ),
        HintDTO(
            question_id="review.c05.sql_query_parameterization.v1",
            level=2,
            title="Gợi ý Cấp 2: Truy vấn tham số hóa (Parameterized Query) & Kiểm tra None",
            content="Dùng placeholder `?` của SQLite DB-API 2.0 (`cursor.execute(\"SELECT account_balance FROM user_data WHERE user_name = ?\", (username,))`) để tách dữ liệu khỏi mã lệnh SQL. Gán `row = cursor.fetchone()` và kiểm tra `if row is None: return None` trước khi trả `row[0]`.",
            kind="approach",
            source="curated",
        ),
        HintDTO(
            question_id="review.c05.sql_query_parameterization.v1",
            level=3,
            title="Gợi ý Cấp 3: Kiểm thử độc lập 3 nhánh hợp đồng",
            content="Viết test trên SQLite thật (hoặc `:memory:`): (1) user tồn tại trả đúng `int`; (2) user không tồn tại trả `None` không crash; (3) chuỗi độc hại dạng `' OR '1'='1` phải bị coi là tên user bình thường và trả về `None` chứ không làm lộ số dư của tài khoản khác.",
            kind="syntax_edge_case",
            source="curated",
        ),
    ],
}


def _parse_hint_items(qid: str, record: dict[str, Any]) -> list[HintDTO]:
    raw_hints = record.get("hints", [])
    if not isinstance(raw_hints, list):
        return []
    parsed_hints: list[HintDTO] = []
    for item in raw_hints:
        if not isinstance(item, dict):
            continue
        try:
            parsed_hints.append(
                HintDTO(
                    question_id=str(item.get("question_id") or qid),
                    level=int(item["level"]),
                    title=str(item["title"]),
                    content=str(item["content"]),
                    kind=str(item["kind"]),
                    source=str(item.get("source") or "ai_generated"),
                    model_id=item.get("model_id") or record.get("model_id"),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(parsed_hints, key=lambda h: h.level)


def _load_hints_from_file(
    hints_path: Path,
) -> tuple[dict[str, list[HintDTO]], dict[tuple[str, int], list[HintDTO]], set[str]]:
    """Load pre-generated AI hints from JSON file, preserving versioned entries."""
    merged: dict[str, list[HintDTO]] = {
        qid: list(items) for qid, items in BUILTIN_FALLBACK_HINTS.items()
    }
    versioned: dict[tuple[str, int], list[HintDTO]] = {}
    versioned_qids: set[str] = set()
    if not hints_path.is_file():
        return merged, versioned, versioned_qids
    try:
        payload = json.loads(hints_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("Could not parse %s (%s); using built-in hints.", hints_path, exc)
        return merged, versioned, versioned_qids

    questions_map = payload.get("questions", {})
    if not isinstance(questions_map, dict):
        return merged, versioned, versioned_qids

    for qid, record in questions_map.items():
        if not isinstance(record, dict):
            continue
        parsed_hints = _parse_hint_items(qid, record)
        raw_version = record.get("question_version")
        raw_versions = record.get("versions")
        has_explicit_versioning = (
            (type(raw_version) is int and raw_version >= 1)
            or (isinstance(raw_versions, dict) and bool(raw_versions))
        )
        if parsed_hints:
            merged[qid] = parsed_hints
            if has_explicit_versioning:
                top_version = raw_version if type(raw_version) is int and raw_version >= 1 else 1
                versioned[(qid, top_version)] = parsed_hints
                versioned_qids.add(qid)

        if isinstance(raw_versions, dict):
            for ver_key, ver_record in raw_versions.items():
                if not isinstance(ver_record, dict):
                    continue
                try:
                    ver_int = int(ver_key)
                except (TypeError, ValueError):
                    continue
                if ver_int < 1:
                    continue
                ver_hints = _parse_hint_items(qid, ver_record)
                if ver_hints:
                    versioned[(qid, ver_int)] = ver_hints
                    versioned_qids.add(qid)
    return merged, versioned, versioned_qids


class HintService:
    """Service providing curated AI hints and live contextual AI hint generation."""

    def __init__(
        self,
        interpreter: EvidenceInterpreter | HintGenerator | None = None,
        hints_path: Path = DEFAULT_HINTS_FILE,
    ) -> None:
        self._interpreter = interpreter
        self._hints_path = hints_path
        self._hints, self._versioned_hints, self._versioned_qids = _load_hints_from_file(
            hints_path
        )

    def get_hints_for_question(
        self,
        question_id: str,
        level: int | None = None,
        *,
        question_version: int | None = None,
    ) -> list[HintDTO]:
        if question_version is not None and question_id in self._versioned_qids:
            hints = self._versioned_hints.get((question_id, question_version), [])
        else:
            hints = self._hints.get(question_id, [])
        if level is not None:
            hints = [h for h in hints if h.level == level]
        return list(hints)

    def get_hint(
        self,
        question_id: str,
        level: int = 1,
        *,
        question_version: int | None = None,
    ) -> HintDTO | None:
        hints = self.get_hints_for_question(
            question_id,
            level=level,
            question_version=question_version,
        )
        return hints[0] if hints else None

    def generate_ai_hint(
        self,
        question_id: str,
        *,
        level: int = 1,
        question: Question | None = None,
        rubric: Rubric | None = None,
        prompt_text: str | None = None,
        current_answer: str | None = None,
        question_version: int | None = None,
    ) -> HintDTO:
        """Generate a contextual AI hint when live HintGenerator is active, or return AI-curated hint."""
        effective_version = (
            question_version
            if question_version is not None
            else (question.version if question is not None else None)
        )
        curated = self.get_hint(
            question_id,
            level=level,
            question_version=effective_version,
        )
        has_draft = bool(current_answer and current_answer.strip())
        can_call_live = (
            isinstance(self._interpreter, HintGenerator)
            and question is not None
            and rubric is not None
            and (has_draft or curated is None)
        )
        if can_call_live:
            assert isinstance(self._interpreter, HintGenerator)
            assert question is not None and rubric is not None
            try:
                batch = self._interpreter.generate_hint(
                    question=question,
                    rubric=rubric,
                    level=level,
                    current_answer=current_answer,
                )
                matched = next((h for h in batch.hints if h.level == level), batch.hints[0] if batch.hints else None)
                if matched is not None:
                    return HintDTO(
                        question_id=question_id,
                        level=matched.level,
                        title=matched.title,
                        content=matched.content,
                        kind=matched.kind,
                        source="ai_live",
                        model_id=batch.model_id,
                    )
            except ProviderFailureError as exc:
                logger.warning("Dynamic AI hint failed for %s; falling back to curated: %s", question_id, exc)
            except Exception as exc:
                logger.warning("Unexpected error generating AI hint for %s; falling back to curated: %s", question_id, exc)

        if curated is not None:
            return curated

        is_en = bool(question is not None and question.language == "en")
        if is_en:
            en_names = {
                1: "Core Concept",
                2: "Solution Approach",
                3: "Syntax & Edge Cases",
            }
            return HintDTO(
                question_id=question_id,
                level=level,
                title=f"Hint Level {level}: {en_names.get(level, 'Guidance')}",
                content="Review the problem statement and constraints carefully. State your assumptions, analyze core invariants, and propose a verifiable solution with edge-case tests.",
                kind="concept" if level == 1 else "approach" if level == 2 else "syntax_edge_case",
                source="fallback",
            )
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
            source="fallback",
        )
