"""Deterministic Java Backend track adaptation for questions, rubrics, and hints.

Keeps canonical `QuestionId`, `RubricId`, `CriterionId`, versions, skill mappings,
and provenance intact while presenting idiomatic Java 17 / Spring Boot / JDBC
prompts, reference code snippets, coding-box starter configs, and rubric notes
whenever `session.track == "java_backend"`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import json
import logging
from pathlib import Path
import re

from source.Model.question import CodingConfig, Criterion, CriterionLevel, Question, Rubric

logger = logging.getLogger(__name__)
DEFAULT_JAVA_OVERRIDES_FILE = (
    Path(__file__).resolve().parents[2] / "data" / "seed" / "java_overrides.json"
)

_SLUG_VERSION_SUFFIX_RE = re.compile(r"\.(?:vi|en)\.v\d+$|\.v\d+$")


@dataclass(frozen=True, slots=True)
class _JavaQuestionOverride:
    prompt_vi: str
    prompt_en: str
    code: str | None
    code_language: str | None
    starter_code_vi: str | None
    starter_code_en: str | None
    constraints_vi: tuple[str, ...] | None = None
    constraints_en: tuple[str, ...] | None = None
    coding_mode: str = "optional"


def canonical_question_slug(question_id: str) -> str:
    """Strip `.vi.v1` / `.en.v1` / `.v1` suffix from a `QuestionId`."""
    return _SLUG_VERSION_SUFFIX_RE.sub("", str(question_id).strip().lower())


_JAVA_PLACEHOLDER_VI = "Viết mã Java minh họa hoặc phương thức kiểm thử JUnit 5 tại đây…"
_JAVA_PLACEHOLDER_EN = "Write illustrative Java code or JUnit 5 test cases here…"


_JAVA_OVERRIDES: dict[str, _JavaQuestionOverride] = {
    # ------------------------------------------------------------------
    # 1. Programming Knowledge (Transferable + Constrained-Bank Fallbacks)
    # ------------------------------------------------------------------
    "prog.bt.is_vs_equals": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích sự khác biệt giữa toán tử `==` và phương thức `.equals()` trong Java. "
            "Vì sao `a == b` trả về `true` với `Integer` giá trị `127` nhưng lại trả về `false` "
            "với `1000` hoặc giữa hai `List` có cùng phần tử? Khi nào bắt buộc dùng `==` (ví dụ kiểm tra `null` hoặc `enum`) "
            "và khi nào nên dùng `Objects.equals(x, y)`?"
        ),
        prompt_en=(
            "Explain the difference between `==` and `.equals()` in Java. "
            "Why does `a == b` evaluate to `true` for boxed `Integer` `127` yet `false` for `1000` "
            "or two `List` instances with identical elements? When must you use `==` (such as `null` or `enum` checks) "
            "and when should you prefer `Objects.equals(x, y)`?"
        ),
        code=(
            "Integer a = 127;\n"
            "Integer b = 127;\n"
            "System.out.println((a == b) + \" \" + a.equals(b));\n\n"
            "Integer x = 1000;\n"
            "Integer y = 1000;\n"
            "System.out.println((x == y) + \" \" + x.equals(y));\n\n"
            "List<Integer> l1 = new ArrayList<>(List.of(1, 2));\n"
            "List<Integer> l2 = new ArrayList<>(List.of(1, 2));\n"
            "System.out.println((l1 == l2) + \" \" + l1.equals(l2));"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.util.*;\n\n"
            "public class EqualityCheck {\n"
            "    public static boolean sameAccountId(Integer left, Integer right) {\n"
            "        // So sánh giá trị an toàn với null cho kiểu wrapper Integer\n"
            "        return Objects.equals(left, right);\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.util.*;\n\n"
            "public class EqualityCheck {\n"
            "    public static boolean sameAccountId(Integer left, Integer right) {\n"
            "        // Null-safe value comparison for boxed Integer IDs\n"
            "        return Objects.equals(left, right);\n"
            "    }\n"
            "}"
        ),
        constraints_vi=(
            "Xét chuẩn Java 17 (JVM IntegerCache mặc định từ -128 đến 127 khi autoboxing).",
            "Nêu quy tắc kiểm tra `== null` và so sánh an toàn bằng `Objects.equals`.",
        ),
        constraints_en=(
            "Assume Java 17 (default JVM IntegerCache range -128 to 127 during autoboxing).",
            "State the `== null` check rule and null-safe comparison with `Objects.equals`.",
        ),
    ),
    "prog.bt.shallow_vs_deep_copy": _JavaQuestionOverride(
        prompt_vi=(
            "Đoạn mã Java bên dưới in ra gì cho `order.get(\"items\")` và `deepItems`? "
            "Giải thích sự khác biệt giữa sao chép nông (`new HashMap<>(order)`, `Object.clone()`) "
            "và sao chép sâu / sao chép phòng thủ (defensive copy) khi cấu trúc dữ liệu chứa các đối tượng mutable lồng nhau."
        ),
        prompt_en=(
            "What does the Java snippet below print for `order.get(\"items\")` and `deepItems`? "
            "Explain the difference between shallow copying (`new HashMap<>(order)`, `Object.clone()`) "
            "and deep / defensive copying when data structures hold nested mutable collections."
        ),
        code=(
            "Map<String, List<String>> order = new HashMap<>();\n"
            "order.put(\"items\", new ArrayList<>(List.of(\"laptop\")));\n\n"
            "Map<String, List<String>> shallow = new HashMap<>(order);\n"
            "List<String> deepItems = new ArrayList<>(order.get(\"items\"));\n\n"
            "shallow.get(\"items\").add(\"mouse\");\n"
            "System.out.println(order.get(\"items\"));\n"
            "System.out.println(deepItems);"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.util.*;\n\n"
            "public class OrderSnapshot {\n"
            "    public static Map<String, List<String>> deepCopyOrder(Map<String, List<String>> src) {\n"
            "        // Tạo bản sao độc lập cho cả Map ngoài và List bên trong\n"
            "        Map<String, List<String>> copy = new HashMap<>();\n"
            "        src.forEach((k, v) -> copy.put(k, new ArrayList<>(v)));\n"
            "        return copy;\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.util.*;\n\n"
            "public class OrderSnapshot {\n"
            "    public static Map<String, List<String>> deepCopyOrder(Map<String, List<String>> src) {\n"
            "        // Copy both outer Map entries and inner mutable Lists\n"
            "        Map<String, List<String>> copy = new HashMap<>();\n"
            "        src.forEach((k, v) -> copy.put(k, new ArrayList<>(v)));\n"
            "        return copy;\n"
            "    }\n"
            "}"
        ),
        constraints_vi=(
            "Chạy trên Java 17.",
            "Phân tích tham chiếu ở tầng Map ngoài và tầng List mutable lồng bên trong.",
        ),
        constraints_en=(
            "Assume Java 17.",
            "Analyze top-level Map references vs nested mutable List references.",
        ),
    ),
    "prog.bt.dict_hashability_contract": _JavaQuestionOverride(
        prompt_vi=(
            "Đoạn mã Java bên dưới in ra gì khi gọi `cache.get(new ApiKey(\"k1\"))`? "
            "Giải thích hợp đồng `equals()` và `hashCode()` trong Java khi dùng đối tượng làm khóa `HashMap`/`HashSet`, "
            "rủi ro khi trường khóa bị thay đổi (mutable key), và cách sửa chuẩn (bằng `final` + `Objects.hash` hoặc Java `record`)."
        ),
        prompt_en=(
            "What does the Java snippet below print for `cache.get(new ApiKey(\"k1\"))`? "
            "Explain Java's `equals()` and `hashCode()` contract for `HashMap`/`HashSet` keys, "
            "the danger of mutating key fields after insertion, and the idiomatic fix (`final` + `Objects.hash` or a Java `record`)."
        ),
        code=(
            "public final class ApiKey {\n"
            "    private final String keyId;\n"
            "    public ApiKey(String keyId) { this.keyId = keyId; }\n\n"
            "    @Override\n"
            "    public boolean equals(Object other) {\n"
            "        return (other instanceof ApiKey k) && Objects.equals(this.keyId, k.keyId);\n"
            "    }\n"
            "}\n\n"
            "Map<ApiKey, String> cache = new HashMap<>();\n"
            "cache.put(new ApiKey(\"k1\"), \"active\");\n"
            "System.out.println(cache.get(new ApiKey(\"k1\")));"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.util.Objects;\n\n"
            "public record ApiKey(String keyId) {\n"
            "    // Hoặc cài đặt class bất biến với cả equals() và hashCode() nhất quán\n"
            "}"
        ),
        starter_code_en=(
            "import java.util.Objects;\n\n"
            "public record ApiKey(String keyId) {\n"
            "    // Or implement an immutable class overriding both equals() and hashCode()\n"
            "}"
        ),
        constraints_vi=(
            "Chạy trên Java 17.",
            "Nêu rõ bất biến hợp đồng giữa `equals()` và `hashCode()` cùng tính bất biến của khóa.",
        ),
        constraints_en=(
            "Assume Java 17.",
            "Explain the `equals()` / `hashCode()` invariant and key immutability.",
        ),
    ),
    # Constrained-bank fallback overrides so Java track NEVER displays Python code even in synthetic fallback tests:
    "prog.c02.mutable_default_arg": _JavaQuestionOverride(
        prompt_vi=(
            "Xét lớp tiện ích ghi nhật ký kiểm toán bằng Java bên dưới. Khi một buffer dùng chung `SHARED_BUFFER` "
            "được dùng làm danh sách mặc định lúc gọi `appendAuditEvent(action)` không truyền list, hai lần gọi liên tiếp sẽ in ra gì? "
            "Hãy chỉ ra lỗi chia sẻ trạng thái mutable giữa các lời gọi, sửa lại bằng method overloading tạo `new ArrayList<>()` mới cho mỗi lượt gọi mặc định (vẫn giữ nguyên tham chiếu list khi bên gọi truyền tường minh, kể cả list rỗng), và nêu ca kiểm thử."
        ),
        prompt_en=(
            "Consider the Java audit helper below. When a shared `SHARED_BUFFER` list is reused by the default overload "
            "`appendAuditEvent(action)`, what do two consecutive calls print? Explain the shared mutable state bug, "
            "fix it so each default call allocates a fresh `ArrayList<>()` while preserving caller-supplied list identity (even an empty list), and state unit tests."
        ),
        code=(
            "public class AuditLogger {\n"
            "    private static final List<String> SHARED_BUFFER = new ArrayList<>();\n\n"
            "    public static List<String> appendAuditEvent(String action) {\n"
            "        return appendAuditEvent(action, SHARED_BUFFER);\n"
            "    }\n\n"
            "    public static List<String> appendAuditEvent(String action, List<String> events) {\n"
            "        List<String> target = (events != null) ? events : SHARED_BUFFER;\n"
            "        target.add(action);\n"
            "        return target;\n"
            "    }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.util.*;\n\n"
            "public class AuditLogger {\n"
            "    public static List<String> appendAuditEvent(String action) {\n"
            "        return appendAuditEvent(action, null);\n"
            "    }\n\n"
            "    public static List<String> appendAuditEvent(String action, List<String> events) {\n"
            "        List<String> target = (events != null) ? events : new ArrayList<>();\n"
            "        target.add(action);\n"
            "        return target;\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.util.*;\n\n"
            "public class AuditLogger {\n"
            "    public static List<String> appendAuditEvent(String action) {\n"
            "        return appendAuditEvent(action, null);\n"
            "    }\n\n"
            "    public static List<String> appendAuditEvent(String action, List<String> events) {\n"
            "        List<String> target = (events != null) ? events : new ArrayList<>();\n"
            "        target.add(action);\n"
            "        return target;\n"
            "    }\n"
            "}"
        ),
        constraints_vi=(
            "Chạy trên Java 17.",
            "Bản sửa phải giữ nguyên tham chiếu (`==`) của `List` khi người gọi truyền tường minh, kể cả `new ArrayList<>()`.",
        ),
        constraints_en=(
            "Run on Java 17.",
            "The fix must preserve the reference identity (`==`) of any explicitly supplied `List`, including an empty list.",
        ),
        coding_mode="required",
    ),
    "prog.c02.closure_late_binding": _JavaQuestionOverride(
        prompt_vi=(
            "Xét hàm `buildValidators()` trong Java bên dưới dùng mảng `int[] stepHolder = {0}` để lách quy tắc biến `effectively final` của lambda trong vòng lặp. "
            "Khi gọi lần lượt 5 `IntSupplier` sau vòng lặp thì kết quả trả về là gì? Giải thích vì sao cả 5 closure cùng đọc giá trị cuối của ô nhớ chung, "
            "sửa lại bằng biến cục bộ bất biến theo từng vòng lặp và nêu kiểm thử."
        ),
        prompt_en=(
            "Consider `buildValidators()` in Java below, which uses a mutable `int[] stepHolder = {0}` to bypass lambda `effectively final` rules inside a loop. "
            "What do the 5 `IntSupplier` instances return after the loop finishes? Explain why all closures observe the final mutated value, "
            "fix it by capturing a per-iteration local variable, and design unit tests."
        ),
        code=(
            "public static List<IntSupplier> buildValidators() {\n"
            "    List<IntSupplier> validators = new ArrayList<>();\n"
            "    int[] step = {0};\n"
            "    for (; step[0] < 5; step[0]++) {\n"
            "        validators.add(() -> step[0] * step[0]);\n"
            "    }\n"
            "    return validators;\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.util.*;\nimport java.util.function.IntSupplier;\n\n"
            "public class ValidatorFactory {\n"
            "    public static List<IntSupplier> buildValidators() {\n"
            "        List<IntSupplier> validators = new ArrayList<>();\n"
            "        for (int i = 0; i < 5; i++) {\n"
            "            final int captured = i;\n"
            "            validators.add(() -> captured * captured);\n"
            "        }\n"
            "        return validators;\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.util.*;\nimport java.util.function.IntSupplier;\n\n"
            "public class ValidatorFactory {\n"
            "    public static List<IntSupplier> buildValidators() {\n"
            "        List<IntSupplier> validators = new ArrayList<>();\n"
            "        for (int i = 0; i < 5; i++) {\n"
            "            final int captured = i;\n"
            "            validators.add(() -> captured * captured);\n"
            "        }\n"
            "        return validators;\n"
            "    }\n"
            "}"
        ),
        constraints_vi=(
            "Chạy trên Java 17.",
            "Bản sửa vẫn phải trả về danh sách gồm 5 `IntSupplier` gọi được không cần tham số (`getAsInt()`).",
        ),
        constraints_en=(
            "Run on Java 17.",
            "The fix must still return five zero-argument `IntSupplier` callables.",
        ),
        coding_mode="required",
    ),
    "prog.bt.gil_multithreading": _JavaQuestionOverride(
        prompt_vi=(
            "Trong Java bên dưới, hai luồng cùng tăng biến `count++` 1.000.000 lần mà không đồng bộ. "
            "Vì sao kết quả cuối thường nhỏ hơn 2.000.000 (lost update và visibility trong Java Memory Model), "
            "và khi nào nên dùng `AtomicInteger`, `synchronized` hoặc tách thread pool riêng cho tác vụ CPU-bound vs I/O-bound?"
        ),
        prompt_en=(
            "In the Java snippet below, two threads increment `count++` 1,000,000 times without synchronization. "
            "Why is the final value often less than 2,000,000 (non-atomic read-modify-write and Java Memory Model visibility), "
            "and how should you choose `AtomicInteger`, `synchronized`, and separate executors for CPU-bound vs I/O-bound tasks?"
        ),
        code=(
            "public class CounterRace {\n"
            "    private static int count = 0;\n"
            "    public static void cpuWork() {\n"
            "        for (int i = 0; i < 1_000_000; i++) {\n"
            "            count++;\n"
            "        }\n"
            "    }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.concurrent.atomic.AtomicInteger;\n\npublic class SafeCounter {\n    private final AtomicInteger count = new AtomicInteger(0);\n}",
        starter_code_en="import java.util.concurrent.atomic.AtomicInteger;\n\npublic class SafeCounter {\n    private final AtomicInteger count = new AtomicInteger(0);\n}",
        constraints_vi=("Xét chuẩn Java 17 và Java Memory Model.", "Phân biệt rõ tác vụ CPU-bound và I/O-bound khi cấu hình ExecutorService."),
        constraints_en=("Assume Java 17 and the Java Memory Model.", "Contrast CPU-bound vs I/O-bound thread-pool sizing."),
    ),
    "prog.bt.generators_yield": _JavaQuestionOverride(
        prompt_vi=(
            "So sánh việc đọc tệp log 10 GB bằng `Files.readAllLines(path)` với luồng lười (lazy stream) `try (Stream<String> lines = Files.lines(path))` trong Java. "
            "Phân tích mức tiêu thụ bộ nhớ Heap và lý do bắt buộc đóng `Stream` bằng `try-with-resources`."
        ),
        prompt_en=(
            "Compare reading a 10 GB log file via `Files.readAllLines(path)` against lazy streaming with `try (Stream<String> lines = Files.lines(path))` in Java. "
            "Analyze JVM Heap usage and why `Files.lines` must be closed inside `try-with-resources`."
        ),
        code=(
            "public static List<String> readLargeLogsEager(Path path) throws IOException {\n"
            "    return Files.readAllLines(path); // Nạp toàn bộ 10 GB vào JVM Heap\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.io.IOException;\nimport java.nio.file.*;\nimport java.util.stream.Stream;\n\npublic class LogReader {\n    public static long countErrors(Path path) throws IOException {\n        try (Stream<String> lines = Files.lines(path)) {\n            return lines.filter(l -> l.contains(\"ERROR\")).count();\n        }\n    }\n}",
        starter_code_en="import java.io.IOException;\nimport java.nio.file.*;\nimport java.util.stream.Stream;\n\npublic class LogReader {\n    public static long countErrors(Path path) throws IOException {\n        try (Stream<String> lines = Files.lines(path)) {\n            return lines.filter(l -> l.contains(\"ERROR\")).count();\n        }\n    }\n}",
        constraints_vi=("Chạy trên Java 17 với JVM Heap giới hạn 512 MB.", "Đảm bảo không rò rỉ file descriptor khi stream gặp lỗi."),
        constraints_en=("Run on Java 17 with a 512 MB JVM Heap limit.", "Ensure file descriptors are never leaked on exceptions."),
    ),
    "prog.bt.legb_nonlocal_global": _JavaQuestionOverride(
        prompt_vi=(
            "Vì sao đoạn mã Java bên dưới báo lỗi biên dịch `local variables referenced from a lambda expression must be final or effectively final`? "
            "Giải thích cơ chế chụp biến cục bộ trên stack của lambda trong Java và cách thiết kế bộ đếm an toàn."
        ),
        prompt_en=(
            "Why does the Java snippet below fail to compile with `local variables referenced from a lambda expression must be final or effectively final`? "
            "Explain Java lambda variable capture semantics and how to implement a stateful counter cleanly."
        ),
        code=(
            "public static IntSupplier makeCounter() {\n"
            "    int total = 0;\n"
            "    return () -> {\n"
            "        total += 1; // Lỗi biên dịch: biến không effectively final\n"
            "        return total;\n"
            "    };\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.concurrent.atomic.AtomicInteger;\nimport java.util.function.IntSupplier;\n\npublic class Counters {\n    public static IntSupplier makeCounter() {\n        AtomicInteger total = new AtomicInteger(0);\n        return total::incrementAndGet;\n    }\n}",
        starter_code_en="import java.util.concurrent.atomic.AtomicInteger;\nimport java.util.function.IntSupplier;\n\npublic class Counters {\n    public static IntSupplier makeCounter() {\n        AtomicInteger total = new AtomicInteger(0);\n        return total::incrementAndGet;\n    }\n}",
        constraints_vi=("Chạy trên Java 17.", "Giải thích cơ chế kiểm tra `effectively final` lúc biên dịch."),
        constraints_en=("Assume Java 17.", "Explain compile-time `effectively final` verification."),
    ),
    "prog.bt.context_manager_with": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích cơ chế `try-with-resources` và giao diện `AutoCloseable` trong Java. "
            "Khi cả khối `try` và phương thức `close()` cùng ném ngoại lệ, ngoại lệ nào được ném ra ngoài và ngoại lệ nào được gắn vào `getSuppressed()`?"
        ),
        prompt_en=(
            "Explain Java's `try-with-resources` statement and the `AutoCloseable` contract. "
            "If both the `try` body and `close()` throw exceptions, which exception propagates and how is the other preserved via `getSuppressed()`?"
        ),
        code=(
            "public class DbConnection implements AutoCloseable {\n"
            "    @Override\n"
            "    public void close() {\n"
            "        System.out.println(\"closed\");\n"
            "    }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="public class ResourceDemo {\n    public static void runQuery() {\n        try (DbConnection conn = new DbConnection()) {\n            // Thực thi truy vấn an toàn\n        }\n    }\n}",
        starter_code_en="public class ResourceDemo {\n    public static void runQuery() {\n        try (DbConnection conn = new DbConnection()) {\n            // Execute query safely\n        }\n    }\n}",
        constraints_vi=("Chạy trên Java 17.", "Nêu rõ thứ tự gọi `close()` và cơ chế `suppressed exceptions`."),
        constraints_en=("Assume Java 17.", "Address reverse `close()` ordering and suppressed exceptions."),
    ),
    "prog.bt.decorators_functools_wraps": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích cơ chế Proxy / Spring AOP `@Around` khi bọc một phương thức dịch vụ trong Java. "
            "Vì sao tự gọi nội bộ `this.TargetMethod()` (self-invocation) làm mất hiệu lực `@Transactional` / `@Cacheable` của proxy và cần lưu ý gì khi chuyển tiếp ngoại lệ / kết quả?"
        ),
        prompt_en=(
            "Explain Dynamic Proxy / Spring AOP `@Around` interception in Java. "
            "Why does internal `this.targetMethod()` self-invocation bypass `@Transactional` / `@Cacheable` proxies, and how do you preserve arguments, return values, and exceptions?"
        ),
        code=(
            "@Aspect\npublic class AuditAspect {\n"
            "    @Around(\"@annotation(Audited)\")\n"
            "    public Object logCalls(ProceedingJoinPoint pjp) throws Throwable {\n"
            "        System.out.println(\"Calling \" + pjp.getSignature().getName());\n"
            "        return pjp.proceed();\n"
            "    }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="// Minh họa chuyển tiếp lời gọi qua ProceedingJoinPoint hoặc Decorator interface",
        starter_code_en="// Illustrate forwarding calls via ProceedingJoinPoint or a Decorator interface",
        constraints_vi=("Chạy trên Java 17 / Spring AOP.", "Giữ nguyên đối số và ngoại lệ gốc từ phương thức đích."),
        constraints_en=("Assume Java 17 / Spring AOP.", "Preserve original arguments, return value, and thrown exceptions."),
    ),
    "prog.bt.gc_reference_counting": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích vì sao JVM Garbage Collector (Tracing GC dựa trên GC Roots) thu hồi được hai đối tượng tham chiếu vòng `a.peer = b; b.peer = a` khi không còn biến gốc nào trỏ tới, "
            "nhưng ứng dụng Java vẫn có thể bị rò rỉ bộ nhớ (memory leak) khi giữ tham chiếu trong `static Map` hoặc `ThreadLocal`?"
        ),
        prompt_en=(
            "Explain why JVM's Tracing Garbage Collector (reachability from GC Roots) reclaims cyclic objects `a.peer = b; b.peer = a` once unreachable, "
            "yet Java services can still suffer memory leaks via `static Map` caches or uncleaned `ThreadLocal` variables."
        ),
        code=(
            "class Node { Node peer; }\n\n"
            "Node a = new Node();\nNode b = new Node();\n"
            "a.peer = b;\nb.peer = a;\n"
            "a = null;\nb = null;"
        ),
        code_language="java",
        starter_code_vi="// Minh họa dọn dẹp ThreadLocal.remove() trong khối finally",
        starter_code_en="// Illustrate cleaning up ThreadLocal.remove() inside a finally block",
        constraints_vi=("Xét JVM Java 17 (G1GC).", "Phân biệt Reachability từ GC Roots với rò rỉ tham chiếu logic trong static/ThreadLocal."),
        constraints_en=("Assume Java 17 JVM (G1GC).", "Contrast GC Root reachability with logical reference leaks in static maps or ThreadLocal."),
    ),
    "prog.bt.asyncio_blocking_event_loop": _JavaQuestionOverride(
        prompt_vi=(
            "Trong dịch vụ Java dùng `CompletableFuture.supplyAsync(...)` trên `ForkJoinPool.commonPool()` (hoặc event-loop thread của Netty/WebFlux), "
            "vì sao gọi `Thread.sleep(2000)` hay I/O đồng bộ chặn luồng chung sẽ làm nghẽn toàn hệ thống? Nêu cách tách `ExecutorService` riêng cho tác vụ I/O chặn."
        ),
        prompt_en=(
            "In a Java service running `CompletableFuture.supplyAsync(...)` on `ForkJoinPool.commonPool()` (or Netty event-loop threads), "
            "why does calling `Thread.sleep(2000)` or blocking JDBC/HTTP starve concurrent requests? Show how to isolate blocking work onto a dedicated `ExecutorService`."
        ),
        code=(
            "public CompletableFuture<String> fetchData(String name) {\n"
            "    return CompletableFuture.supplyAsync(() -> {\n"
            "        try { Thread.sleep(2000); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }\n"
            "        return \"done:\" + name;\n"
            "    }); // Chạy trực tiếp trên ForkJoinPool.commonPool()\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.concurrent.*;\n\npublic class AsyncFetcher {\n    private final ExecutorService ioPool = Executors.newFixedThreadPool(16);\n}",
        starter_code_en="import java.util.concurrent.*;\n\npublic class AsyncFetcher {\n    private final ExecutorService ioPool = Executors.newFixedThreadPool(16);\n}",
        constraints_vi=("Chạy trên Java 17.", "Bao quát cả bất đồng bộ non-blocking và cô lập blocking I/O sang thread pool riêng."),
        constraints_en=("Assume Java 17.", "Cover both non-blocking async calls and offloading blocking I/O to a bounded executor."),
    ),

    # ------------------------------------------------------------------
    # 2. Algorithm Explanation (All 12 Slugs -> Idiomatic Java 17)
    # ------------------------------------------------------------------
    "algo.c04.bisect_left_bounds": _JavaQuestionOverride(
        prompt_vi=(
            "Hàm Java `bisectLeft` bên dưới tìm vị trí chèn bên trái nhất cho `item` trên danh sách `sortedList` đã sắp không giảm trong phạm vi chỉ số `[lo, hi)`. "
            "Hãy giải thích bất biến vòng lặp của `lo` và `hi` giúp hàm luôn trả về vị trí biên trái ngay cả khi có nhiều phần tử trùng giá trị `item`, "
            "phân tích độ phức tạp thời gian và bộ nhớ phụ theo `n = hi - lo`, và nêu các trường hợp biên cần kiểm thử."
        ),
        prompt_en=(
            "The Java method `bisectLeft` below finds the leftmost insertion index for `item` in a nondecreasing `sortedList` within `[lo, hi)`. "
            "Explain the loop invariant on `lo` and `hi` that guarantees returning the leftmost index even with duplicate values, "
            "analyze time and auxiliary space complexity in terms of `n = hi - lo`, and list key boundary test cases."
        ),
        code=(
            "public static int bisectLeft(List<Integer> sortedList, int item, int lo, int hi) {\n"
            "    if (lo < 0) {\n"
            "        throw new IllegalArgumentException(\"lo must be non-negative\");\n"
            "    }\n"
            "    while (lo < hi) {\n"
            "        int mid = lo + (hi - lo) / 2;\n"
            "        if (sortedList.get(mid) < item) {\n"
            "            lo = mid + 1;\n"
            "        } else {\n"
            "            hi = mid;\n"
            "        }\n"
            "    }\n"
            "    return lo;\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.util.List;\n\n"
            "public class BinarySearchBounds {\n"
            "    public static int bisectLeft(List<Integer> sortedList, int item, int lo, int hi) {\n"
            "        // Minh họa ca kiểm thử hoặc trace bất biến [lo, hi)\n"
            "        return lo;\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.util.List;\n\n"
            "public class BinarySearchBounds {\n"
            "    public static int bisectLeft(List<Integer> sortedList, int item, int lo, int hi) {\n"
            "        // Illustrate boundary tests or trace the [lo, hi) invariant\n"
            "        return lo;\n"
            "    }\n"
            "}"
        ),
    ),
    "algo.c04.balanced_brackets_stack": _JavaQuestionOverride(
        prompt_vi=(
            "Hàm Java `balancedParentheses` bên dưới kiểm tra tính cân bằng và đúng thứ tự đóng-mở của ba loại ngoặc `()`, `[]`, `{}` trong chuỗi `expr`. "
            "Hãy lập luận vì sao cấu trúc ngăn xếp LIFO (`ArrayDeque`) cùng hai điều kiện kiểm tra đảm bảo tính đúng đắn, "
            "phân tích độ phức tạp thời gian và bộ nhớ phụ trong trường hợp xấu nhất theo độ dài `n`, và nêu các ca biên quan trọng."
        ),
        prompt_en=(
            "The Java method `balancedParentheses` below checks balanced and properly nested `()`, `[]`, and `{}` brackets in `expr`. "
            "Explain why a LIFO stack (`ArrayDeque`) together with the mismatch and final emptiness checks guarantees correctness, "
            "analyze worst-case time and auxiliary space complexity for length `n`, and list critical edge cases."
        ),
        code=(
            "public static boolean balancedParentheses(String expr) {\n"
            "    Deque<Character> stack = new ArrayDeque<>();\n"
            "    Map<Character, Character> pairs = Map.of('(', ')', '[', ']', '{', '}');\n"
            "    for (int i = 0; i < expr.length(); i++) {\n"
            "        char ch = expr.charAt(i);\n"
            "        if (pairs.containsKey(ch)) {\n"
            "            stack.push(ch);\n"
            "        } else if (ch == ')' || ch == ']' || ch == '}') {\n"
            "            if (stack.isEmpty() || pairs.get(stack.pop()) != ch) {\n"
            "                return false;\n"
            "            }\n"
            "        }\n"
            "    }\n"
            "    return stack.isEmpty();\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class BracketChecker {\n    public static boolean balancedParentheses(String expr) {\n        return true;\n    }\n}",
        starter_code_en="import java.util.*;\n\npublic class BracketChecker {\n    public static boolean balancedParentheses(String expr) {\n        return true;\n    }\n}",
        constraints_vi=(
            "Chuỗi đầu vào có thể chứa cả ký tự không phải dấu ngoặc (như chữ số, toán tử) và có thể rỗng.",
            "Mỗi thao tác `push`, `pop` trên `ArrayDeque` trong Java có chi phí trung bình `O(1)`.",
        ),
        constraints_en=(
            "Input may contain non-bracket characters such as digits/operators and may be empty.",
            "Each `push` or `pop` on Java's `ArrayDeque` has amortized cost `O(1)`.",
        ),
    ),
    "algo.bt.two_sum_hash_map": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích vì sao hàm Java `twoSum` dùng `HashMap<Integer, Integer>` bên dưới luôn tìm đúng cặp chỉ số có tổng bằng `target` chỉ trong một vòng duyệt mà không dùng lại cùng một phần tử hai lần. "
            "Phân tích độ phức tạp thời gian, bộ nhớ và các ca biên cần kiểm thử."
        ),
        prompt_en=(
            "Explain why the Java `twoSum` method using `HashMap<Integer, Integer>` below finds a valid index pair summing to `target` in a single pass without reusing the same element twice. "
            "Analyze time and space complexity and key edge cases."
        ),
        code=(
            "public static int[] twoSum(int[] nums, int target) {\n"
            "    Map<Integer, Integer> seen = new HashMap<>();\n"
            "    for (int i = 0; i < nums.length; i++) {\n"
            "        int need = target - nums[i];\n"
            "        if (seen.containsKey(need)) {\n"
            "            return new int[]{seen.get(need), i};\n"
            "        }\n"
            "        seen.put(nums[i], i);\n"
            "    }\n"
            "    return new int[0];\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class TwoSumSolver {\n    public static int[] twoSum(int[] nums, int target) {\n        return new int[0];\n    }\n}",
        starter_code_en="import java.util.*;\n\npublic class TwoSumSolver {\n    public static int[] twoSum(int[] nums, int target) {\n        return new int[0];\n    }\n}",
    ),
    "algo.bt.sliding_window_longest_substring": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích bất biến cửa sổ trượt `[left..right]` trong hàm Java `longestUniqueSubstring` bên dưới. "
            "Vì sao cập nhật `left` phải có điều kiện `lastSeen.get(ch) >= left` (hoặc `Math.max(left, ...)`), "
            "độ phức tạp thời gian/không gian là bao nhiêu, và cần kiểm thử những ca biên nào?"
        ),
        prompt_en=(
            "Explain the sliding-window invariant `[left..right]` in the Java `longestUniqueSubstring` method below. "
            "Why must updating `left` check `lastSeen.get(ch) >= left` (or `Math.max(left, ...)`), "
            "what are the time and space complexities, and which edge cases require testing?"
        ),
        code=(
            "public static int longestUniqueSubstring(String s) {\n"
            "    Map<Character, Integer> lastSeen = new HashMap<>();\n"
            "    int left = 0, best = 0;\n"
            "    for (int right = 0; right < s.length(); right++) {\n"
            "        char ch = s.charAt(right);\n"
            "        if (lastSeen.containsKey(ch) && lastSeen.get(ch) >= left) {\n"
            "            left = lastSeen.get(ch) + 1;\n"
            "        }\n"
            "        lastSeen.put(ch, right);\n"
            "        best = Math.max(best, right - left + 1);\n"
            "    }\n"
            "    return best;\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class SlidingWindowUnique {\n    public static int longestUniqueSubstring(String s) {\n        return 0;\n    }\n}",
        starter_code_en="import java.util.*;\n\npublic class SlidingWindowUnique {\n    public static int longestUniqueSubstring(String s) {\n        return 0;\n    }\n}",
    ),
    "algo.bt.merge_intervals_sorting": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích vì sao bước sắp xếp các đoạn `[start, end]` tăng dần theo `start` giúp hàm Java `mergeIntervals` bên dưới chỉ cần so sánh từng đoạn với phần tử cuối của danh sách `merged`. "
            "Phân tích độ phức tạp thời gian, bộ nhớ và các ca biên (đoạn chạm biên `end == nextStart`, đoạn lồng hoàn toàn)."
        ),
        prompt_en=(
            "Explain why sorting intervals `[start, end]` by ascending `start` allows `mergeIntervals` in Java below to compare each interval only against the last interval in `merged`. "
            "Analyze time and space complexity and boundary cases (touching endpoints `end == nextStart`, nested intervals)."
        ),
        code=(
            "public static List<int[]> mergeIntervals(int[][] intervals) {\n"
            "    if (intervals.length == 0) return List.of();\n"
            "    Arrays.sort(intervals, Comparator.comparingInt(a -> a[0]));\n"
            "    List<int[]> merged = new ArrayList<>();\n"
            "    merged.add(intervals[0].clone());\n"
            "    for (int i = 1; i < intervals.length; i++) {\n"
            "        int[] last = merged.get(merged.size() - 1);\n"
            "        if (intervals[i][0] <= last[1]) {\n"
            "            last[1] = Math.max(last[1], intervals[i][1]);\n"
            "        } else {\n"
            "            merged.add(intervals[i].clone());\n"
            "        }\n"
            "    }\n"
            "    return merged;\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class IntervalMerger {\n    public static List<int[]> mergeIntervals(int[][] intervals) {\n        return List.of();\n    }\n}",
        starter_code_en="import java.util.*;\n\npublic class IntervalMerger {\n    public static List<int[]> mergeIntervals(int[][] intervals) {\n        return List.of();\n    }\n}",
    ),
    "algo.bt.lru_cache_ordered_dict": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích cấu trúc dữ liệu bên trong `LinkedHashMap(capacity, 0.75f, true)` (bảng băm kết hợp danh sách liên kết đôi theo thứ tự truy cập `accessOrder = true`) giúp lớp Java `LRUCache` bên dưới đạt `O(1)` trung bình cho cả `get` và `put`. "
            "Phân tích cơ chế trục xuất `removeEldestEntry`, độ phức tạp bộ nhớ và các ca biên cần kiểm thử."
        ),
        prompt_en=(
            "Explain how `LinkedHashMap(capacity, 0.75f, true)` (hash table + doubly linked list with `accessOrder = true`) enables the Java `LRUCache` below to achieve average `O(1)` `get` and `put`. "
            "Analyze `removeEldestEntry` eviction, space complexity, and boundary test cases."
        ),
        code=(
            "public class LRUCache {\n"
            "    private final int capacity;\n"
            "    private final LinkedHashMap<Integer, Integer> store;\n\n"
            "    public LRUCache(int capacity) {\n"
            "        this.capacity = capacity;\n"
            "        this.store = new LinkedHashMap<>(capacity, 0.75f, true) {\n"
            "            @Override\n"
            "            protected boolean removeEldestEntry(Map.Entry<Integer, Integer> eldest) {\n"
            "                return size() > LRUCache.this.capacity;\n"
            "            }\n"
            "        };\n"
            "    }\n\n"
            "    public int get(int key) { return store.getOrDefault(key, -1); }\n"
            "    public void put(int key, int value) { store.put(key, value); }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class LRUCache {\n    // Cài đặt hoặc viết kiểm thử cho get/put và trục xuất LRU\n}",
        starter_code_en="import java.util.*;\n\npublic class LRUCache {\n    // Implement or write unit tests for get/put and LRU eviction\n}",
    ),
    "algo.bt.bfs_shortest_path_grid": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích vì sao thuật toán BFS trên lưới không trọng số trong hàm Java `shortestPath` bên dưới đảm bảo tìm được đường đi ngắn nhất từ `(0, 0)` tới `(R-1, C-1)`, "
            "và vì sao phải đánh dấu `visited[nr][nc] = true` ngay khi đẩy vào hàng đợi `queue` thay vì đợi lúc lấy ra? Phân tích độ phức tạp và ca biên."
        ),
        prompt_en=(
            "Explain why BFS on an unweighted grid in Java's `shortestPath` below guarantees the shortest path from `(0, 0)` to `(R-1, C-1)`, "
            "and why `visited[nr][nc] = true` must be marked immediately upon enqueuing rather than when dequeuing. Analyze complexity and edge cases."
        ),
        code=(
            "public static int shortestPath(int[][] grid) {\n"
            "    int rows = grid.length, cols = grid[0].length;\n"
            "    if (grid[0][0] == 1 || grid[rows - 1][cols - 1] == 1) return -1;\n"
            "    boolean[][] visited = new boolean[rows][cols];\n"
            "    Deque<int[]> queue = new ArrayDeque<>();\n"
            "    queue.offer(new int[]{0, 0, 0});\n"
            "    visited[0][0] = true;\n"
            "    int[][] dirs = {{1,0}, {-1,0}, {0,1}, {0,-1}};\n"
            "    while (!queue.isEmpty()) {\n"
            "        int[] cur = queue.poll();\n"
            "        if (cur[0] == rows - 1 && cur[1] == cols - 1) return cur[2];\n"
            "        for (int[] d : dirs) {\n"
            "            int nr = cur[0] + d[0], nc = cur[1] + d[1];\n"
            "            if (nr >= 0 && nr < rows && nc >= 0 && nc < cols && grid[nr][nc] == 0 && !visited[nr][nc]) {\n"
            "                visited[nr][nc] = true;\n"
            "                queue.offer(new int[]{nr, nc, cur[2] + 1});\n"
            "            }\n"
            "        }\n"
            "    }\n"
            "    return -1;\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class GridBfs {\n    public static int shortestPath(int[][] grid) {\n        return -1;\n    }\n}",
        starter_code_en="import java.util.*;\n\npublic class GridBfs {\n    public static int shortestPath(int[][] grid) {\n        return -1;\n    }\n}",
    ),
    "algo.bt.topological_sort_kahn": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích thuật toán Kahn sắp xếp topo bằng bán bậc vào (`inDegree`) trong hàm Java `topoOrder` bên dưới. "
            "Vì sao kiểm tra `order.size() == numNodes` phát hiện chính xác đồ thị có chu trình (cycle)? Phân tích độ phức tạp `O(V + E)` và các ca kiểm thử."
        ),
        prompt_en=(
            "Explain Kahn's in-degree topological sort in the Java `topoOrder` method below. "
            "Why does checking `order.size() == numNodes` reliably detect directed cycles? Analyze `O(V + E)` complexity and test cases."
        ),
        code=(
            "public static List<Integer> topoOrder(int numNodes, int[][] edges) {\n"
            "    List<List<Integer>> graph = new ArrayList<>();\n"
            "    for (int i = 0; i < numNodes; i++) graph.add(new ArrayList<>());\n"
            "    int[] inDegree = new int[numNodes];\n"
            "    for (int[] e : edges) {\n"
            "        graph.get(e[0]).add(e[1]);\n"
            "        inDegree[e[1]]++;\n"
            "    }\n"
            "    Deque<Integer> queue = new ArrayDeque<>();\n"
            "    for (int i = 0; i < numNodes; i++) if (inDegree[i] == 0) queue.offer(i);\n"
            "    List<Integer> order = new ArrayList<>();\n"
            "    while (!queue.isEmpty()) {\n"
            "        int u = queue.poll();\n"
            "        order.add(u);\n"
            "        for (int v : graph.get(u)) {\n"
            "            if (--inDegree[v] == 0) queue.offer(v);\n"
            "        }\n"
            "    }\n"
            "    return order.size() == numNodes ? order : List.of();\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class TopologicalSort {\n    public static List<Integer> topoOrder(int numNodes, int[][] edges) {\n        return List.of();\n    }\n}",
        starter_code_en="import java.util.*;\n\npublic class TopologicalSort {\n    public static List<Integer> topoOrder(int numNodes, int[][] edges) {\n        return List.of();\n    }\n}",
    ),
    "algo.bt.min_heap_top_k_elements": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích vì sao dùng Min-Heap kích thước `k` (`PriorityQueue<Integer>` trong Java) bên dưới giúp tìm `k` phần tử lớn nhất với thời gian `O(n log k)` và bộ nhớ `O(k)` thay vì sắp xếp toàn bộ mảng `O(n log n)`. "
            "Nêu bất biến của `minHeap.peek()` và các ca biên cần kiểm thử."
        ),
        prompt_en=(
            "Explain why maintaining a size-`k` Min-Heap (`PriorityQueue<Integer>` in Java) below finds the `k` largest elements in `O(n log k)` time and `O(k)` space instead of sorting the full array in `O(n log n)`. "
            "State the invariant on `minHeap.peek()` and key boundary cases."
        ),
        code=(
            "public static List<Integer> topKLargest(int[] nums, int k) {\n"
            "    if (k <= 0) return List.of();\n"
            "    PriorityQueue<Integer> minHeap = new PriorityQueue<>(k);\n"
            "    for (int x : nums) {\n"
            "        if (minHeap.size() < k) {\n"
            "            minHeap.offer(x);\n"
            "        } else if (x > minHeap.peek()) {\n"
            "            minHeap.poll();\n"
            "            minHeap.offer(x);\n"
            "        }\n"
            "    }\n"
            "    return new ArrayList<>(minHeap);\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class TopKFinder {\n    public static List<Integer> topKLargest(int[] nums, int k) {\n        return List.of();\n    }\n}",
        starter_code_en="import java.util.*;\n\npublic class TopKFinder {\n    public static List<Integer> topKLargest(int[] nums, int k) {\n        return List.of();\n    }\n}",
    ),
    "algo.bt.kadane_max_subarray": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích quy hoạch động trong thuật toán Kadane (`maxSubarraySum` bằng Java bên dưới). "
            "Vì sao công thức `current = Math.max(x, current + x)` vẫn hoạt động đúng ngay cả khi toàn bộ mảng gồm số âm (miễn khởi tạo từ `nums[0]`)? Phân tích độ phức tạp và ca biên."
        ),
        prompt_en=(
            "Explain the dynamic-programming recurrence in Kadane's algorithm (`maxSubarraySum` in Java below). "
            "Why does `current = Math.max(x, current + x)` remain correct even when all elements are negative (given initialization from `nums[0]`)? Analyze complexity and edge cases."
        ),
        code=(
            "public static int maxSubarraySum(int[] nums) {\n"
            "    int current = nums[0], best = nums[0];\n"
            "    for (int i = 1; i < nums.length; i++) {\n"
            "        current = Math.max(nums[i], current + nums[i]);\n"
            "        best = Math.max(best, current);\n"
            "    }\n"
            "    return best;\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="public class KadaneSolver {\n    public static int maxSubarraySum(int[] nums) {\n        return nums[0];\n    }\n}",
        starter_code_en="public class KadaneSolver {\n    public static int maxSubarraySum(int[] nums) {\n        return nums[0];\n    }\n}",
    ),
    "algo.bt.trie_prefix_autocomplete": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích cấu trúc cây tiền tố (`Trie`) bằng Java bên dưới trong hệ thống gợi ý tìm kiếm (Autocomplete). "
            "Vì sao kiểm tra tiền tố `startsWith(prefix)` dùng Trie đạt `O(L)` theo độ dài tiền tố và vượt trội hơn duyệt `Set<String>` khi kho từ có hàng triệu từ, và vai trò của cờ `isEnd` là gì?"
        ),
        prompt_en=(
            "Explain the Java prefix tree (`Trie`) below for an Autocomplete service. "
            "Why does `startsWith(prefix)` achieve `O(L)` in prefix length and outperform scanning a `Set<String>` over millions of words, and what invariant does `isEnd` maintain?"
        ),
        code=(
            "public class Trie {\n"
            "    private static class TrieNode {\n"
            "        final Map<Character, TrieNode> children = new HashMap<>();\n"
            "        boolean isEnd = false;\n"
            "    }\n"
            "    private final TrieNode root = new TrieNode();\n\n"
            "    public void insert(String word) {\n"
            "        TrieNode node = root;\n"
            "        for (int i = 0; i < word.length(); i++) {\n"
            "            node = node.children.computeIfAbsent(word.charAt(i), k -> new TrieNode());\n"
            "        }\n"
            "        node.isEnd = true;\n"
            "    }\n\n"
            "    public boolean startsWith(String prefix) {\n"
            "        TrieNode node = root;\n"
            "        for (int i = 0; i < prefix.length(); i++) {\n"
            "            node = node.children.get(prefix.charAt(i));\n"
            "            if (node == null) return false;\n"
            "        }\n"
            "        return true;\n"
            "    }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class Trie {\n    // Mở rộng phương thức search(String word) phân biệt tiền tố với từ hoàn chỉnh\n}",
        starter_code_en="import java.util.*;\n\npublic class Trie {\n    // Extend with search(String word) distinguishing prefixes from complete words\n}",
    ),
    "algo.bt.merge_sort_divide_conquer": _JavaQuestionOverride(
        prompt_vi=(
            "Giải thích chiến lược Chia để trị (Divide and Conquer) trong hàm Java `mergeSort` bên dưới và điều kiện dừng `arr.length <= 1`. "
            "Vì sao Merge Sort đảm bảo độ phức tạp xấu nhất luôn là `O(n log n)` và giữ được tính ổn định (stable sort) khi gộp `if (left[i] <= right[j])`? Phân tích bộ nhớ phụ và ca biên."
        ),
        prompt_en=(
            "Explain the Divide-and-Conquer strategy in Java's `mergeSort` below and its base case `arr.length <= 1`. "
            "Why does Merge Sort guarantee `O(n log n)` worst-case time and preserve stability when merging with `if (left[i] <= right[j])`? Analyze auxiliary space and edge cases."
        ),
        code=(
            "public static int[] mergeSort(int[] arr) {\n"
            "    if (arr.length <= 1) return arr;\n"
            "    int mid = arr.length / 2;\n"
            "    int[] left = mergeSort(Arrays.copyOfRange(arr, 0, mid));\n"
            "    int[] right = mergeSort(Arrays.copyOfRange(arr, mid, arr.length));\n"
            "    return merge(left, right); // gộp ổn định với điều kiện left[i] <= right[j]\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.Arrays;\n\npublic class MergeSorter {\n    public static int[] merge(int[] left, int[] right) {\n        return new int[0];\n    }\n}",
        starter_code_en="import java.util.Arrays;\n\npublic class MergeSorter {\n    public static int[] merge(int[] left, int[] right) {\n        return new int[0];\n    }\n}",
    ),

    # ------------------------------------------------------------------
    # 3. AI Code Review (All 9 Transferable + 3 Fallback Slugs -> Java 17 / Spring Boot / JDBC)
    # ------------------------------------------------------------------
    "review.c05.binary_search_precheck": _JavaQuestionOverride(
        prompt_vi=(
            "Trong một endpoint tra cứu trên danh sách chỉ mục `sortedList` đã được tầng lưu trữ bảo đảm sắp tăng dần (có thể tới hàng triệu phần tử), "
            "bạn đang review đoạn mã Java gợi ý cho phương thức `binarySearch` bên dưới với yêu cầu: thời gian chạy mỗi lần tra cứu là `O(log n)`, "
            "trả về vị trí xuất hiện đầu tiên bên trái của `item`, hoặc trả `-1` nếu không tìm thấy. "
            "Hãy chỉ ra vấn đề khiến đoạn mã vi phạm hợp đồng hiệu năng dù kết quả trả về đúng, đề xuất bản sửa giữ đúng hành vi tìm biên trái, và nêu các ca kiểm thử độc lập."
        ),
        prompt_en=(
            "In a hot-path lookup endpoint over `sortedList` guaranteed by the storage layer to be sorted in ascending order (up to millions of items), "
            "you are reviewing the proposed Java `binarySearch` method below, which must run in `O(log n)` per call and return the leftmost index of `item` or `-1` if absent. "
            "Identify why this code violates the `O(log n)` performance contract despite returning accurate indices, provide a fix preserving leftmost behavior, and design independent tests."
        ),
        code=(
            "public static int binarySearch(List<Integer> sortedList, int item) {\n"
            "    for (int i = 0; i + 1 < sortedList.size(); i++) {\n"
            "        if (sortedList.get(i) > sortedList.get(i + 1)) {\n"
            "            throw new IllegalArgumentException(\"sortedList must be sorted in ascending order\");\n"
            "        }\n"
            "    }\n"
            "    int left = 0, right = sortedList.size() - 1, result = -1;\n"
            "    while (left <= right) {\n"
            "        int mid = left + (right - left) / 2;\n"
            "        int current = sortedList.get(mid);\n"
            "        if (current == item) {\n"
            "            result = mid;\n"
            "            right = mid - 1;\n"
            "        } else if (item < current) {\n"
            "            right = mid - 1;\n"
            "        } else {\n"
            "            left = mid + 1;\n"
            "        }\n"
            "    }\n"
            "    return result;\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.util.List;\n\n"
            "public class IndexLookup {\n"
            "    public static int binarySearch(List<Integer> sortedList, int item) {\n"
            "        // Sửa phương thức giữ đúng O(log n) mỗi lượt gọi và trả về biên trái hoặc -1\n"
            "        return -1;\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.util.List;\n\n"
            "public class IndexLookup {\n"
            "    public static int binarySearch(List<Integer> sortedList, int item) {\n"
            "        // Fix to preserve O(log n) per lookup and return leftmost index or -1\n"
            "        return -1;\n"
            "    }\n"
            "}"
        ),
        constraints_vi=(
            "Hợp đồng của tầng gọi đã cam kết `sortedList` được sắp không giảm một lần khi nạp dữ liệu; phương thức này được gọi lặp lại trên đường nóng (hot path) cần `O(log n)` mỗi lượt.",
            " Giữ nguyên hành vi trả về chỉ số xuất hiện đầu tiên bên trái của `item` hoặc `-1` khi không tìm thấy.",
        ),
        constraints_en=(
            "The caller guarantees that `sortedList` is sorted in nondecreasing order once at ingestion; repeated hot-path lookups must each run in `O(log n)`.",
            "Preserve exact leftmost match behavior and `-1` when not found.",
        ),
        coding_mode="required",
    ),
    "review.c05.sql_query_parameterization": _JavaQuestionOverride(
        prompt_vi=(
            "Bạn đang review đoạn mã Java JDBC đề xuất cho phương thức `getAccountBalance(conn, username)`. "
            "Yêu cầu hợp đồng: nhận `username` là chuỗi đầu vào trực tiếp từ HTTP request chưa tin cậy, trả về số dư `Integer` của đúng tài khoản đó, "
            "hoặc trả về `null` nếu không tồn tại người dùng. Hãy chỉ ra lỗ hổng bảo mật SQL Injection, lỗi xử lý `ResultSet` khi không có bản ghi và rò rỉ tài nguyên JDBC, "
            "viết bản sửa dùng `PreparedStatement` + `try-with-resources`, và thiết kế bộ kiểm thử độc lập."
        ),
        prompt_en=(
            "You are reviewing a proposed Java JDBC method `getAccountBalance(conn, username)`. "
            "Contract: accept untrusted `username` from an HTTP request and return the matching account's `Integer` balance, or `null` if no user exists. "
            "Identify the SQL Injection vulnerability, the empty-`ResultSet` bug, and resource leak risk; write a safe `PreparedStatement` fix, and design independent tests."
        ),
        code=(
            "public static Integer getAccountBalance(Connection conn, String username) throws SQLException {\n"
            "    Statement stmt = conn.createStatement();\n"
            "    String sql = \"SELECT account_balance FROM user_data WHERE user_name = '\" + username + \"'\";\n"
            "    ResultSet rs = stmt.executeQuery(sql);\n"
            "    rs.next();\n"
            "    return rs.getInt(1);\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.sql.*;\n\n"
            "public class AccountRepository {\n"
            "    public static Integer getAccountBalance(Connection conn, String username) throws SQLException {\n"
            "        // Dùng PreparedStatement tham số hóa (?) và xử lý khi không có dòng kết quả\n"
            "        return null;\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.sql.*;\n\n"
            "public class AccountRepository {\n"
            "    public static Integer getAccountBalance(Connection conn, String username) throws SQLException {\n"
            "        // Parameterize with PreparedStatement (?) and handle empty ResultSet safely\n"
            "        return null;\n"
            "    }\n"
            "}"
        ),
        coding_mode="required",
    ),
    "review.bt.n_plus_one_loop_query": _JavaQuestionOverride(
        prompt_vi=(
            "Bạn đang review endpoint Spring Boot + Spring Data JPA do AI gợi ý bên dưới. "
            "Hãy chỉ ra hai lỗi nghiêm trọng (lỗi hiệu năng N+1 queries trong vòng lặp và lỗi `NullPointerException` khi tài khoản user đã bị xóa / `null`), "
            "viết lại cách truy vấn tối ưu (`JOIN FETCH` / `@EntityGraph` hoặc truy vấn batch `findAllById`), và nêu kiểm thử độc lập."
        ),
        prompt_en=(
            "You are reviewing the AI-suggested Spring Boot + Spring Data JPA endpoint below. "
            "Identify two critical defects (the N+1 query loop performance bug and potential `NullPointerException` when a referenced user was deleted / `null`), "
            "rewrite an optimized batch/eager query (`JOIN FETCH`, `@EntityGraph`, or `findAllById`), and describe independent tests."
        ),
        code=(
            "@GetMapping(\"/orders\")\n"
            "public List<Map<String, Object>> listOrders() {\n"
            "    List<Order> orders = orderRepository.findTop50ByOrderByIdDesc();\n"
            "    return orders.stream()\n"
            "        .map(o -> Map.<String, Object>of(\n"
            "            \"id\", o.getId(),\n"
            "            \"email\", userRepository.findById(o.getUserId()).orElse(null).getEmail()\n"
            "        ))\n"
            "        .toList();\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.util.*;\n\n"
            "public class OrderQueryService {\n"
            "    // Viết lại truy vấn gom batch userIds hoặc JOIN FETCH và xử lý user == null an toàn\n"
            "}"
        ),
        starter_code_en=(
            "import java.util.*;\n\n"
            "public class OrderQueryService {\n"
            "    // Rewrite with batch user lookup or JOIN FETCH and null-safe email fallback\n"
            "}"
        ),
        coding_mode="required",
    ),
    "review.bt.jwt_none_algorithm_bypass": _JavaQuestionOverride(
        prompt_vi=(
            "Bạn đang review hàm xác thực JWT trong dịch vụ Java Spring Boot do AI gợi ý bên dưới (cắt bỏ phần chữ ký để gọi `parseClaimsJwt` không kiểm tra chữ ký / chấp nhận `alg: none`). "
            "Hãy chỉ ra lỗ hổng bảo mật nghiêm trọng khiến kẻ tấn công có thể giả mạo bất kỳ `sub` / `role=admin` nào, "
            "viết bản sửa chuẩn an toàn theo khuyến nghị OWASP (bắt buộc xác minh chữ ký với khóa bí mật và cố định thuật toán HMAC như `HS256`), và nêu kiểm thử độc lập."
        ),
        prompt_en=(
            "You are reviewing an AI-suggested JWT verification helper in a Java Spring Boot service below (stripping the signature and calling unsigned `parseClaimsJwt` / accepting `alg: none`). "
            "Explain how an attacker can forge arbitrary `sub` / `role=admin` claims, write an OWASP-compliant signed verification fix enforcing an explicit HMAC algorithm allowlist (`HS256`), and list unit tests."
        ),
        code=(
            "public Claims verifyToken(String token, SecretKey secretKey) {\n"
            "    String unsignedToken = token.substring(0, token.lastIndexOf('.') + 1);\n"
            "    // Bỏ qua xác minh chữ ký để tránh lỗi lệch thuật toán!\n"
            "    return Jwts.parserBuilder().build().parseClaimsJwt(unsignedToken).getBody();\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import io.jsonwebtoken.*;\nimport javax.crypto.SecretKey;\n\n"
            "public class JwtVerifier {\n"
            "    public Claims verifyToken(String token, SecretKey secretKey) {\n"
            "        // Bắt buộc verify chữ ký bằng parseClaimsJws(token), khóa chuẩn và kiểm tra exp/alg\n"
            "        return Jwts.parserBuilder().setSigningKey(secretKey).build().parseClaimsJws(token).getBody();\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import io.jsonwebtoken.*;\nimport javax.crypto.SecretKey;\n\n"
            "public class JwtVerifier {\n"
            "    public Claims verifyToken(String token, SecretKey secretKey) {\n"
            "        // Enforce cryptographic signature verification via parseClaimsJws and explicit key/alg check\n"
            "        return Jwts.parserBuilder().setSigningKey(secretKey).build().parseClaimsJws(token).getBody();\n"
            "    }\n"
            "}"
        ),
        coding_mode="required",
    ),
    "review.bt.float_money_precision_bug": _JavaQuestionOverride(
        prompt_vi=(
            "Review đoạn mã Java tính tiền tệ dùng kiểu `double` do AI gợi ý bên dưới. "
            "Giải thích vì sao `0.1 + 0.2 == 0.3` trả về `false` trong Java (sai số biểu diễn nhị phân dấu phẩy động IEEE 754) "
            "và vì sao `Math.round(v * 100.0) / 100.0` không giải quyết triệt để lỗi làm tròn tích lũy trong kế toán, "
            "đề xuất bản sửa chuẩn dùng `BigDecimal` khởi tạo từ `String` kèm `RoundingMode` rõ ràng (hoặc `long` theo đơn vị tiền nhỏ nhất), và nêu kiểm thử."
        ),
        prompt_en=(
            "Review the AI-suggested Java monetary calculation using `double` below. "
            "Explain why `0.1 + 0.2 == 0.3` evaluates to `false` under IEEE 754 binary floating-point representation "
            "and why `Math.round(v * 100.0) / 100.0` still accumulates rounding drift, "
            "propose an exact fix using `BigDecimal` constructed from `String` with explicit `RoundingMode` (or `long` minor units), and list tests."
        ),
        code=(
            "public static double computeTotalWithTax(double subtotal, double taxRate) {\n"
            "    double raw = subtotal + (subtotal * taxRate);\n"
            "    return Math.round(raw * 100.0) / 100.0;\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.math.BigDecimal;\nimport java.math.RoundingMode;\n\n"
            "public class BillingCalculator {\n"
            "    public static BigDecimal computeTotalWithTax(String subtotal, String taxRate) {\n"
            "        // Dùng BigDecimal(String) và setScale(2, RoundingMode.HALF_UP)\n"
            "        return BigDecimal.ZERO;\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.math.BigDecimal;\nimport java.math.RoundingMode;\n\n"
            "public class BillingCalculator {\n"
            "    public static BigDecimal computeTotalWithTax(String subtotal, String taxRate) {\n"
            "        // Use BigDecimal(String) and setScale(2, RoundingMode.HALF_UP)\n"
            "        return BigDecimal.ZERO;\n"
            "    }\n"
            "}"
        ),
        constraints_vi=("Yêu cầu chính xác tuyệt đối với phép cộng/nhân tiền tệ và thuế.", "Chạy trên Java 17; tránh khởi tạo `new BigDecimal(double)`."),
        constraints_en=("Financial totals and taxes require exact decimal precision.", "Assume Java 17; avoid `new BigDecimal(double)`."),
        coding_mode="required",
    ),
    "review.bt.bare_except_swallowing_errors": _JavaQuestionOverride(
        prompt_vi=(
            "Review phương thức Java `loadConfig` bên dưới. Hãy chỉ ra tác hại của việc dùng `catch (Throwable t)` (hoặc `catch (Exception e)`) rồi âm thầm trả về `Map.of()` mà không phân loại lỗi hay ghi log, "
            "đề xuất bản sửa bắt riêng `NoSuchFileException` khi tệp cấu hình tùy chọn chưa tồn tại đồng thời ghi log / lan truyền lỗi JSON hỏng (`JsonProcessingException`) và `Error` hệ thống, kèm kiểm thử."
        ),
        prompt_en=(
            "Review the Java `loadConfig` method below. Explain the danger of catching broad `Throwable` / `Exception` and silently returning `Map.of()` without logging or distinguishing failure modes, "
            "propose a fix that handles optional missing files (`NoSuchFileException`) separately while logging/propagating corrupt JSON and JVM `Error`s, and list unit tests."
        ),
        code=(
            "public Map<String, Object> loadConfig(Path path) {\n"
            "    try {\n"
            "        String raw = Files.readString(path);\n"
            "        return objectMapper.readValue(raw, new TypeReference<>() {});\n"
            "    } catch (Throwable t) {\n"
            "        return Map.of();\n"
            "    }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.io.IOException;\nimport java.nio.file.*;\nimport java.util.*;\n\n"
            "public class ConfigLoader {\n"
            "    public Map<String, Object> loadConfig(Path path) throws IOException {\n"
            "        // Xử lý riêng NoSuchFileException; không nuốt lỗi JSON hỏng hoặc JVM Error\n"
            "        return Map.of();\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.io.IOException;\nimport java.nio.file.*;\nimport java.util.*;\n\n"
            "public class ConfigLoader {\n"
            "    public Map<String, Object> loadConfig(Path path) throws IOException {\n"
            "        // Catch NoSuchFileException specifically; never swallow corrupt JSON or JVM Errors\n"
            "        return Map.of();\n"
            "    }\n"
            "}"
        ),
        coding_mode="required",
    ),
    "review.bt.path_traversal_file_upload": _JavaQuestionOverride(
        prompt_vi=(
            "Review endpoint tải tệp trong Spring Boot bên dưới. Hãy chỉ ra lỗ hổng Path Traversal (ví dụ `filename = \"../../etc/passwd\"`), "
            "viết bản sửa chuẩn hóa đường dẫn bằng `BASE_DIR.resolve(filename).normalize()` kết hợp kiểm tra `.startsWith(BASE_DIR)` trước khi mở tệp, và nêu bộ kiểm thử độc lập."
        ),
        prompt_en=(
            "Review the Spring Boot file-download endpoint below. Identify the Path Traversal vulnerability (e.g. `filename = \"../../etc/passwd\"`), "
            "write a safe fix canonicalizing via `BASE_DIR.resolve(filename).normalize()` and verifying `target.startsWith(BASE_DIR)` before reading, and design unit tests."
        ),
        code=(
            "private static final Path BASE_DIR = Paths.get(\"/var/app/uploads\").toAbsolutePath().normalize();\n\n"
            "@GetMapping(\"/files\")\n"
            "public ResponseEntity<Resource> downloadFile(@RequestParam String filename) {\n"
            "    File file = new File(\"/var/app/uploads/\" + filename);\n"
            "    return ResponseEntity.ok(new FileSystemResource(file));\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.nio.file.*;\n\n"
            "public class SafeFileResolver {\n"
            "    public static Path resolveSafePath(Path baseDir, String filename) {\n"
            "        Path normalizedBase = baseDir.toAbsolutePath().normalize();\n"
            "        Path target = normalizedBase.resolve(filename).normalize();\n"
            "        if (!target.startsWith(normalizedBase)) {\n"
            "            throw new SecurityException(\"Path traversal attempt rejected\");\n"
            "        }\n"
            "        return target;\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.nio.file.*;\n\n"
            "public class SafeFileResolver {\n"
            "    public static Path resolveSafePath(Path baseDir, String filename) {\n"
            "        Path normalizedBase = baseDir.toAbsolutePath().normalize();\n"
            "        Path target = normalizedBase.resolve(filename).normalize();\n"
            "        if (!target.startsWith(normalizedBase)) {\n"
            "            throw new SecurityException(\"Path traversal attempt rejected\");\n"
            "        }\n"
            "        return target;\n"
            "    }\n"
            "}"
        ),
        coding_mode="required",
    ),
    "review.bt.unbounded_in_memory_read": _JavaQuestionOverride(
        prompt_vi=(
            "Review endpoint xuất tệp nhật ký CSV lớn (có thể tới 5 GB) trong Spring Boot bên dưới. "
            "Chỉ ra nguy cơ `OutOfMemoryError: Java heap space` khi dùng `Files.readString`, "
            "viết bản sửa truyền phát theo luồng (`StreamingResponseBody` hoặc `InputStreamResource` đọc theo chunk), và nêu cách kiểm thử."
        ),
        prompt_en=(
            "Review the Spring Boot CSV audit-log export endpoint below (files up to 5 GB). "
            "Explain why `Files.readString` triggers `OutOfMemoryError: Java heap space` in a 512 MB container, "
            "rewrite it using chunked streaming (`StreamingResponseBody` or `InputStreamResource`), and describe tests."
        ),
        code=(
            "@GetMapping(value = \"/export/audit-logs\", produces = \"text/csv\")\n"
            "public String exportLogs() throws IOException {\n"
            "    return Files.readString(Path.of(\"/var/log/audit.csv\"));\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.io.*;\nimport java.nio.file.*;\nimport org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;\n\n"
            "public class LogExportController {\n"
            "    public StreamingResponseBody streamLogs(Path csvPath) {\n"
            "        return outputStream -> {\n"
            "            try (InputStream in = Files.newInputStream(csvPath)) {\n"
            "                in.transferTo(outputStream);\n"
            "            }\n"
            "        };\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.io.*;\nimport java.nio.file.*;\nimport org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;\n\n"
            "public class LogExportController {\n"
            "    public StreamingResponseBody streamLogs(Path csvPath) {\n"
            "        return outputStream -> {\n"
            "            try (InputStream in = Files.newInputStream(csvPath)) {\n"
            "                in.transferTo(outputStream);\n"
            "            }\n"
            "        };\n"
            "    }\n"
            "}"
        ),
        constraints_vi=("Dịch vụ Spring Boot chạy trong container giới hạn JVM Heap 512 MB.", "Giữ nguyên định dạng CSV và `Content-Type: text/csv`."),
        constraints_en=("Spring Boot service runs in a 512 MB RAM container.", "Preserve `text/csv` content type and exact file contents."),
        coding_mode="required",
    ),
    "review.bt.missing_constant_time_hmac": _JavaQuestionOverride(
        prompt_vi=(
            "Review hàm kiểm tra chữ ký HMAC-SHA256 cho Webhook trong Java bên dưới. "
            "Vì sao so sánh chuỗi chữ ký bằng `computedHex.equals(headerSig)` bị lộ kênh kề thời gian (Timing Attack do dừng sớm ở byte khác đầu tiên), "
            "cách sửa bằng `MessageDigest.isEqual(a, b)` theo thời gian hằng số, và các ca kiểm thử biên cần có?"
        ),
        prompt_en=(
            "Review the Java webhook HMAC-SHA256 verification helper below. "
            "Explain why `computedHex.equals(headerSig)` leaks timing side-channel information via early exit on the first mismatched character, "
            "rewrite it using constant-time `MessageDigest.isEqual`, and list boundary tests."
        ),
        code=(
            "public static boolean isValidSignature(byte[] secret, byte[] body, String headerSig) throws Exception {\n"
            "    Mac mac = Mac.getInstance(\"HmacSHA256\");\n"
            "    mac.init(new SecretKeySpec(secret, \"HmacSHA256\"));\n"
            "    String computedHex = HexFormat.of().formatHex(mac.doFinal(body));\n"
            "    return computedHex.equals(headerSig);\n"
            "}"
        ),
        code_language="java",
        starter_code_vi=(
            "import java.nio.charset.StandardCharsets;\nimport java.security.MessageDigest;\nimport java.util.HexFormat;\nimport javax.crypto.Mac;\nimport javax.crypto.spec.SecretKeySpec;\n\n"
            "public class WebhookVerifier {\n"
            "    public static boolean isValidSignature(byte[] secret, byte[] body, String headerSig) throws Exception {\n"
            "        if (headerSig == null) return false;\n"
            "        Mac mac = Mac.getInstance(\"HmacSHA256\");\n"
            "        mac.init(new SecretKeySpec(secret, \"HmacSHA256\"));\n"
            "        byte[] expected = HexFormat.of().formatHex(mac.doFinal(body)).getBytes(StandardCharsets.UTF_8);\n"
            "        byte[] provided = headerSig.getBytes(StandardCharsets.UTF_8);\n"
            "        return MessageDigest.isEqual(expected, provided);\n"
            "    }\n"
            "}"
        ),
        starter_code_en=(
            "import java.nio.charset.StandardCharsets;\nimport java.security.MessageDigest;\nimport java.util.HexFormat;\nimport javax.crypto.Mac;\nimport javax.crypto.spec.SecretKeySpec;\n\n"
            "public class WebhookVerifier {\n"
            "    public static boolean isValidSignature(byte[] secret, byte[] body, String headerSig) throws Exception {\n"
            "        if (headerSig == null) return false;\n"
            "        Mac mac = Mac.getInstance(\"HmacSHA256\");\n"
            "        mac.init(new SecretKeySpec(secret, \"HmacSHA256\"));\n"
            "        byte[] expected = HexFormat.of().formatHex(mac.doFinal(body)).getBytes(StandardCharsets.UTF_8);\n"
            "        byte[] provided = headerSig.getBytes(StandardCharsets.UTF_8);\n"
            "        return MessageDigest.isEqual(expected, provided);\n"
            "    }\n"
            "}"
        ),
        coding_mode="required",
    ),
    # Constrained-bank fallback AI review overrides:
    "review.bt.asyncio_gather_timeout_leak": _JavaQuestionOverride(
        prompt_vi=(
            "Review hàm Java gọi tác vụ bất đồng bộ có giới hạn thời gian bên dưới. "
            "Vì sao `future.get(2, TimeUnit.SECONDS)` ném `TimeoutException` nhưng không tự hủy tác vụ nền đang chạy nếu thiếu `future.cancel(true)`, gây rò rỉ luồng và kết nối?"
        ),
        prompt_en=(
            "Review the Java timed async wrapper below. Why does `future.get(2, TimeUnit.SECONDS)` throw `TimeoutException` while leaking the underlying running task unless `future.cancel(true)` is invoked?"
        ),
        code=(
            "public <T> T fetchWithTimeout(ExecutorService pool, Callable<T> task) throws Exception {\n"
            "    Future<T> future = pool.submit(task);\n"
            "    return future.get(2, TimeUnit.SECONDS);\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.concurrent.*;\n\npublic class TimedRunner {\n    // Đảm bảo gọi future.cancel(true) khi TimeoutException xảy ra\n}",
        starter_code_en="import java.util.concurrent.*;\n\npublic class TimedRunner {\n    // Ensure future.cancel(true) is called on TimeoutException\n}",
        constraints_vi=("Chạy trên Java 17.", "Khi timeout, tác vụ nền phải được hủy sạch sẽ (`cancel(true)`), không chạy ngầm vô chủ."),
        constraints_en=("Assume Java 17.", "Timed-out background tasks must be cleanly cancelled rather than leaked."),
        coding_mode="required",
    ),
    "review.bt.mutable_class_attribute_bug": _JavaQuestionOverride(
        prompt_vi=(
            "Review lớp Java `UserSession` bên dưới. Chỉ ra lỗi nghiêm trọng khiến quyền (`permissions`) của quản trị viên bị rò rỉ sang phiên của người dùng thường do trường `static List<String>`, viết bản sửa và nêu kiểm thử."
        ),
        prompt_en=(
            "Review the Java `UserSession` class below. Identify the bug causing admin permissions to leak across all user sessions due to the shared `static List<String>`, write the fix, and list unit tests."
        ),
        code=(
            "public class UserSession {\n"
            "    private static final List<String> permissions = new ArrayList<>();\n"
            "    private final String userId;\n\n"
            "    public UserSession(String userId) { this.userId = userId; }\n"
            "    public void grant(String role) { permissions.add(role); }\n"
            "    public List<String> getPermissions() { return permissions; }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="import java.util.*;\n\npublic class UserSession {\n    private final List<String> permissions = new ArrayList<>();\n}",
        starter_code_en="import java.util.*;\n\npublic class UserSession {\n    private final List<String> permissions = new ArrayList<>();\n}",
        constraints_vi=("Mỗi `UserSession` phải có danh sách quyền độc lập.", "Chạy trên Java 17; trả bản sao bất biến `List.copyOf(permissions)` khi đọc."),
        constraints_en=("Each `UserSession` instance must own an independent permissions list.", "Assume Java 17; return an unmodifiable view `List.copyOf(permissions)`."),
        coding_mode="required",
    ),
    "review.bt.blocking_requests_in_async_route": _JavaQuestionOverride(
        prompt_vi=(
            "Review endpoint Spring WebFlux reactive bên dưới. Chỉ ra vì sao gọi `RestTemplate` đồng bộ bên trong luồng event-loop của Netty làm nghẽn toàn bộ các request song song, và viết lại bằng `WebClient` non-blocking (hoặc `subscribeOn(Schedulers.boundedElastic())`)."
        ),
        prompt_en=(
            "Review the Spring WebFlux endpoint below. Explain why invoking synchronous `RestTemplate` on a Netty event-loop thread blocks concurrent traffic, and rewrite it using non-blocking `WebClient` (or `Schedulers.boundedElastic()`)."
        ),
        code=(
            "@GetMapping(\"/proxy/weather\")\n"
            "public Mono<String> getWeather() {\n"
            "    return Mono.fromCallable(() -> restTemplate.getForObject(\"https://api.example.com/weather\", String.class));\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="// Sử dụng WebClient non-blocking kèm timeout rõ ràng",
        starter_code_en="// Use non-blocking WebClient with an explicit timeout",
        coding_mode="required",
    ),
    "case.bt.cache_dictionary_lookup": _JavaQuestionOverride(
        prompt_vi=(
            "Việc dùng `cache` (kiểu `Map<Integer, Long>`) trong phương thức `fib(int n)` bên dưới giúp giảm độ phức tạp thời gian từ bao nhiêu xuống bao nhiêu? "
            "Cách lưu tạm kết quả này gọi là gì?"
        ),
        prompt_en=(
            "How does using the `Map<Integer, Long>` cache in `fib(int n)` reduce time complexity from exponential to linear? "
            "What is this caching technique called?"
        ),
        code=(
            "private final Map<Integer, Long> cache = new HashMap<>();\n"
            "\n"
            "public long fib(int n) {\n"
            "    if (n <= 1) {\n"
            "        return n;\n"
            "    }\n"
            "    return cache.computeIfAbsent(n, k -> fib(k - 1) + fib(k - 2));\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="// Giải thích độ phức tạp hoặc viết kiểm thử JUnit 5 cho fib(n)",
        starter_code_en="// Explain complexity or write JUnit 5 tests for fib(n)",
        coding_mode="optional",
    ),
    "case.bt.percentage_growth_zero_div": _JavaQuestionOverride(
        prompt_vi=(
            "Viết hoặc giải thích cách tính phần trăm tăng trưởng doanh thu từ tháng trước (`prev`) sang tháng này (`curr`) trong Java. "
            "Cần xử lý trường hợp đặc biệt nào khi `prev == 0`?"
        ),
        prompt_en=(
            "Explain how to calculate the percentage revenue growth from last month (`prev`) to this month (`curr`) in Java. "
            "What special case must be handled when `prev == 0`?"
        ),
        code=(
            "public OptionalDouble growthRate(double prev, double curr) {\n"
            "    if (prev == 0.0) {\n"
            "        return OptionalDouble.empty();\n"
            "    }\n"
            "    return OptionalDouble.of((curr - prev) / prev * 100.0);\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="// Minh họa kiểm tra prev == 0 hoặc dùng BigDecimal trong Java",
        starter_code_en="// Illustrate guarding prev == 0 or using BigDecimal in Java",
        coding_mode="optional",
    ),
    "case.bt.csv_encoding_utf8": _JavaQuestionOverride(
        prompt_vi=(
            "Khi đọc một file CSV xuất từ Excel có chứa tiếng Việt trong Java, tại sao thường gặp lỗi font chữ hoặc ký tự lạ `\\uFEFF` (BOM) ở cột đầu tiên, "
            "và cần chỉ định `StandardCharsets.UTF_8` kèm xử lý BOM như thế nào?"
        ),
        prompt_en=(
            "When reading a Vietnamese CSV exported from Excel in Java, why do mojibake errors or a leading `\\uFEFF` (UTF-8 BOM) appear on the first header column, "
            "and how should `StandardCharsets.UTF_8` plus BOM stripping be handled?"
        ),
        code=(
            "try (BufferedReader reader = Files.newBufferedReader(\n"
            "        Path.of(\"students.csv\"), StandardCharsets.UTF_8)) {\n"
            "    String header = reader.readLine();\n"
            "    if (header != null && header.startsWith(\"\\uFEFF\")) {\n"
            "        header = header.substring(1);\n"
            "    }\n"
            "}"
        ),
        code_language="java",
        starter_code_vi="// Minh họa đọc CSV với StandardCharsets.UTF_8 và loại bỏ UTF-8 BOM",
        starter_code_en="// Illustrate reading CSV with StandardCharsets.UTF_8 and stripping UTF-8 BOM",
        coding_mode="optional",
    ),
}


# Technical case wording adaptations (removing Python/FastAPI/SQLAlchemy references while keeping SQL/architecture intact)
_CASE_TEXT_OVERRIDES: dict[str, tuple[str, str, tuple[str, ...] | None, tuple[str, ...] | None]] = {
    "case.bt.idempotent_payment_webhook": (
        (
            "Hệ thống thanh toán (kiểu Stripe) gửi webhook `payment.succeeded` tới dịch vụ Java Spring Boot của bạn với cơ chế at-least-once. "
            "Khi mạng chập chờn, cùng một `event_id` bị gửi lặp lại 2 lần song song khiến khách hàng bị cộng tiền ví 2 lần. "
            "Hãy phân tích nguyên nhân, thiết kế cơ chế xử lý Idempotent an toàn trong Database Transaction, và nêu cách kiểm thử."
        ),
        (
            "A payment provider (Stripe-style) delivers `payment.succeeded` webhooks to your Java Spring Boot backend with at-least-once delivery. "
            "During network retries, the same `event_id` arrives twice concurrently and credits the user's wallet twice. "
            "Analyze the race condition, design an atomic database-backed idempotency mechanism, and describe how to test it."
        ),
        (
            "Nhiều instance Spring Boot dùng chung một cơ sở dữ liệu PostgreSQL.",
            "Nếu bước cộng tiền ví thất bại thì bản ghi đánh dấu đã xử lý `event_id` cũng phải rollback.",
        ),
        (
            "Multiple Spring Boot backend instances share one PostgreSQL database.",
            "If crediting the wallet fails, the processed-event record must also roll back.",
        ),
    ),
    "case.bt.cache_aside_invalidation": (
        "",
        "",
        (
            "Nhiều instance Spring Boot dùng chung một cụm Redis và PostgreSQL.",
            "Chấp nhận eventual consistency trong vài giây nhưng không được kẹt dữ liệu cũ vĩnh viễn.",
        ),
        (
            "Multiple Spring Boot instances share Redis and PostgreSQL.",
            "Short bounded staleness is acceptable, but stale cache must never persist indefinitely.",
        ),
    ),
    "case.bt.rate_limiter_api_gateway": (
        (
            "Cần thiết kế bộ giới hạn tần suất (Rate Limiter) cho API Java Spring Boot cho phép tối đa 100 request/phút mỗi `api_key` trên hệ thống nhiều server. "
            "Vì sao lưu bộ đếm trong `ConcurrentHashMap` của từng JVM lại bị sai lệch khi scale ngang, chọn giải pháp phân tán nguyên tử nào với Redis (Token Bucket / Sliding Window), và kiểm thử ra sao?"
        ),
        (
            "Design an API Rate Limiter for a Java Spring Boot service allowing at most 100 requests/minute per `api_key` across multiple app instances. "
            "Why does an in-JVM `ConcurrentHashMap` counter fail under horizontal scaling, which Redis-backed atomic algorithm (Token Bucket / Sliding Window) prevents races, and how do you test it?"
        ),
        (
            "Hệ thống chạy nhiều instance Spring Boot sau Load Balancer.",
            "Không được để race condition khi tăng bộ đếm khiến vượt ngưỡng 100.",
        ),
        (
            "Multiple Spring Boot instances behind a Load Balancer.",
            "Concurrent bursts must not exceed the 100-request cap.",
        ),
    ),
    "case.bt.n_plus_one_orm_query": (
        (
            "Một endpoint Spring Boot lấy danh sách 100 đơn hàng gần nhất kèm tên khách hàng bằng JPA / Hibernate bất ngờ tạo ra tới 101 câu truy vấn SQL (1 query lấy 100 đơn + 100 query lấy từng khách hàng). "
            "Hãy giải thích bản chất lỗi N+1 query do cơ chế lazy loading, đề xuất cách sửa bằng Eager Loading (`JOIN FETCH` / `@EntityGraph` / `@BatchSize`), và nêu cách viết kiểm thử đếm số câu SQL."
        ),
        (
            "A Spring Boot endpoint fetching 100 recent orders with customer names via JPA / Hibernate unexpectedly executes 101 SQL queries (1 for orders + 100 for individual customers). "
            "Explain why lazy loading causes this N+1 query problem, how to fix it with `JOIN FETCH` / `@EntityGraph` / batch fetching, and how to assert SQL query counts in tests."
        ),
        (
            "Sử dụng Spring Data JPA / Hibernate trên PostgreSQL.",
            "Không làm sai lệch dữ liệu JSON trả về hoặc phân trang.",
        ),
        (
            "Assume Spring Data JPA / Hibernate with PostgreSQL.",
            "Preserve identical JSON response payload and pagination correctness.",
        ),
    ),
    "case.bt.outbox_pattern_consistency": (
        (
            "Service Java Spring Boot thực hiện tạo đơn hàng trong PostgreSQL rồi ngay sau đó bắn event `order.created` sang Kafka/RabbitMQ. "
            "Nếu DB đã commit nhưng mạng gửi Kafka bị sập (hoặc gửi Kafka xong mà `@Transactional` bị rollback), dữ liệu giữa hai hệ thống bị lệch nhau (Dual-Write problem). "
            "Đề xuất giải pháp Transactional Outbox và cách kiểm thử."
        ),
        (
            "A Java Spring Boot service inserts an order into PostgreSQL and then publishes `order.created` to Kafka/RabbitMQ. "
            "If Kafka fails after DB commit (or the `@Transactional` method rolls back after publishing), state diverges (Dual-Write problem). "
            "Propose the Transactional Outbox pattern and how to test failure recovery."
        ),
        None,
        None,
    ),
    "case.bt.db_connection_pool_exhaustion": (
        (
            "Dịch vụ Java Spring Boot bị treo toàn bộ API và báo lỗi `SQLTransientConnectionException: HikariPool-1 - Connection is not available, request timed out` khi lưu lượng tăng nhẹ. "
            "Kiểm tra cho thấy một phương thức `@Transactional` đang giữ kết nối DB mở trong lúc gọi HTTP sang cổng thanh toán bên thứ ba chậm mất 15 giây. "
            "Hãy phân tích nguyên nhân cạn kiệt Connection Pool, cách tách ranh giới giao dịch khỏi lời gọi HTTP ngoài, và cách kiểm thử."
        ),
        (
            "A Java Spring Boot service stalls across all endpoints with `SQLTransientConnectionException: HikariPool-1 - Connection is not available, request timed out` under moderate traffic. "
            "Logs show a `@Transactional` method holds a DB connection open while making a slow 15-second external payment HTTP call. "
            "Analyze the connection pool exhaustion, decouple transaction boundaries from external HTTP I/O, and design a test."
        ),
        None,
        None,
    ),
}


_CRITERION_LABEL_OVERRIDES_JAVA: dict[str, str] = {
    "prog.bt.is_vs_equals.vi.c1": "Phân biệt `==` (tham chiếu ô nhớ) và `.equals()` (bằng giá trị) cùng IntegerCache",
    "prog.bt.is_vs_equals.vi.c2": "Quy tắc kiểm tra `== null` và so sánh an toàn bằng `Objects.equals`",
    "prog.bt.is_vs_equals.en.c1": "Distinguish `==` (reference identity) from `.equals()` (value equality) and IntegerCache",
    "prog.bt.is_vs_equals.en.c2": "Apply `== null` and null-safe `Objects.equals` properly",
    "prog.bt.dict_hashability_contract.vi.c1": "Phát hiện vi phạm hợp đồng `equals()` thiếu `hashCode()` trên khóa `HashMap`",
    "prog.bt.dict_hashability_contract.vi.c2": "Cài đặt `hashCode()` nhất quán với `equals()` hoặc dùng Java `record` bất biến",
    "prog.bt.dict_hashability_contract.vi.c3": "Kiểm thử tra cứu `HashMap` giữa hai thực thể khóa độc lập có cùng `keyId`",
    "prog.bt.dict_hashability_contract.en.c1": "Identify broken `HashMap` lookup caused by overriding `equals()` without `hashCode()`",
    "prog.bt.dict_hashability_contract.en.c2": "Implement consistent `hashCode()` + immutability or use a Java `record`",
    "prog.bt.dict_hashability_contract.en.c3": "Test `HashMap` lookup across distinct key instances with equal `keyId`",
    "review.bt.jwt_none_algorithm_bypass.vi.c1": "Phát hiện lỗi bỏ qua xác minh chữ ký (`parseClaimsJwt` / `alg: none`) và thiếu khóa thuật toán",
    "review.bt.jwt_none_algorithm_bypass.en.c1": "Identify bypassed signature verification (`parseClaimsJwt` / `alg: none`) and missing algorithm enforcement",
    "review.bt.float_money_precision_bug.vi.c2": "Sửa bằng `BigDecimal` (khởi tạo từ `String` + `RoundingMode`) hoặc `long` đơn vị nhỏ nhất",
    "review.bt.float_money_precision_bug.en.c2": "Fix using `BigDecimal` (from `String` + `RoundingMode`) or `long` minor units",
    "review.bt.bare_except_swallowing_errors.vi.c1": "Phát hiện lỗi bắt gộp `catch (Throwable)` / `catch (Exception)` và nuốt lỗi ngầm",
    "review.bt.bare_except_swallowing_errors.vi.c2": "Bắt ngoại lệ cụ thể (`NoSuchFileException`) và ghi log / lan truyền lỗi JSON hỏng",
    "review.bt.bare_except_swallowing_errors.en.c1": "Identify overly broad `catch (Throwable)` swallowing bugs and system errors",
    "review.bt.path_traversal_file_upload.vi.c2": "Chuẩn hóa bằng `baseDir.resolve(name).normalize()` và kiểm tra `.startsWith(baseDir)`",
    "review.bt.path_traversal_file_upload.en.c2": "Canonicalize via `baseDir.resolve(name).normalize()` and verify `.startsWith(baseDir)`",
}


_JAVA_EQUIVALENCE_SUFFIX_VI = (
    " Chấp nhận đầy đủ thuật ngữ, API và mã nguồn chuẩn Java 17 / Spring Boot / JDBC / JPA / JUnit 5 "
    "(ví dụ `==` vs `.equals()` / `Objects.equals` / `IntegerCache`, `equals()` & `hashCode()` / `record`, "
    "`new HashMap<>` / defensive copy, `PreparedStatement`, `JOIN FETCH` / `@EntityGraph`, `BigDecimal`, "
    "`Path.normalize().startsWith(...)`, `MessageDigest.isEqual`, `LinkedHashMap`, `PriorityQueue`, `ArrayDeque`, `StreamingResponseBody`)."
)

_JAVA_EQUIVALENCE_SUFFIX_EN = (
    " Fully accept idiomatic Java 17 / Spring Boot / JDBC / JPA / JUnit 5 terminology, APIs, and code "
    "(e.g. `==` vs `.equals()` / `Objects.equals` / `IntegerCache`, `equals()` & `hashCode()` / `record`, "
    "`new HashMap<>` / defensive copy, `PreparedStatement`, `JOIN FETCH` / `@EntityGraph`, `BigDecimal`, "
    "`Path.normalize().startsWith(...)`, `MessageDigest.isEqual`, `LinkedHashMap`, `PriorityQueue`, `ArrayDeque`, `StreamingResponseBody`)."
)


_JAVA_HINT_OVERRIDES: dict[tuple[str, str, int], tuple[str, str]] = {
    # prog.bt.dict_hashability_contract
    ("prog.bt.dict_hashability_contract", "vi", 1): (
        "Quy tắc equals() và hashCode() trong Java",
        "Trong Java, `HashMap` tìm bucket theo `hashCode()` trước rồi mới so khớp khóa bằng `equals()`. Khi ghi đè `equals()` mà không ghi đè `hashCode()`, hai đối tượng `new ApiKey(\"k1\")` vẫn kế thừa `Object.hashCode()` khác nhau theo địa chỉ ô nhớ nên `cache.get(...)` trả về `null`.",
    ),
    ("prog.bt.dict_hashability_contract", "vi", 2): (
        "Hợp đồng HashMap & Tính bất biến",
        "Hai đối tượng `a.equals(b)` bắt buộc phải có `a.hashCode() == b.hashCode()`, và các trường tham gia tính hash phải `final` (hoặc dùng Java `record ApiKey(String keyId) {}`) để không đổi bucket khi đang nằm trong `HashMap`/`HashSet`.",
    ),
    ("prog.bt.dict_hashability_contract", "vi", 3): (
        "Kiểm thử tra cứu HashMap",
        "Viết kiểm thử JUnit 5 tạo hai thực thể độc lập `k1 = new ApiKey(\"k1\")` và `k2 = new ApiKey(\"k1\")`, xác nhận `k1.equals(k2)`, `k1.hashCode() == k2.hashCode()`, và `cache.get(k2)` tìm thấy giá trị đã lưu qua `k1`.",
    ),
    ("prog.bt.dict_hashability_contract", "en", 1): (
        "Java equals() and hashCode() Rule",
        "In Java, `HashMap` locates the bucket via `hashCode()` before checking equality with `equals()`. Overriding `equals()` without `hashCode()` leaves `Object.hashCode()` returning distinct identity hashes for two `new ApiKey(\"k1\")` instances, so `cache.get(...)` returns `null`.",
    ),
    ("prog.bt.dict_hashability_contract", "en", 2): (
        "Hash Contract & Immutability",
        "Equal objects (`a.equals(b)`) must share identical `hashCode()` values, and key fields should be `final` (or modeled as a Java `record ApiKey(String keyId) {}`) so mutating a key never strands an entry inside `HashMap`/`HashSet`.",
    ),
    ("prog.bt.dict_hashability_contract", "en", 3): (
        "HashMap Lookup Test",
        "In JUnit 5, construct two distinct instances `k1` and `k2` with `\"k1\"`, assert `k1.equals(k2)` and identical `hashCode()`, and verify `cache.get(k2)` retrieves the entry inserted with `k1`.",
    ),
    # prog.bt.is_vs_equals
    ("prog.bt.is_vs_equals", "vi", 1): (
        "Khái niệm == (tham chiếu) và .equals() (giá trị)",
        "Trong Java, toán tử `==` so sánh địa chỉ tham chiếu đối với kiểu object (trừ kiểu nguyên thủy), còn `.equals()` so sánh bình đẳng theo nội dung giá trị của đối tượng.",
    ),
    ("prog.bt.is_vs_equals", "vi", 2): (
        "Bộ đệm IntegerCache (-128..127)",
        "JVM lưu sẵn các đối tượng `Integer` trong khoảng `-128..127` (`IntegerCache`), nên boxing `127` dùng chung một instance (`==` là `true`); với `1000` hoặc `new ArrayList<>(...)`, các đối tượng tách biệt nên `==` trả về `false` dù `.equals()` là `true`.",
    ),
    ("prog.bt.is_vs_equals", "vi", 3): (
        "Kiểm tra null và Objects.equals an toàn",
        "Luôn dùng `x == null` hoặc `status == Status.ACTIVE` với hằng `enum` (an toàn null và nhanh), còn khi so sánh hai object có thể null hãy dùng `Objects.equals(x, y)` để tránh `NullPointerException`.",
    ),
    ("prog.bt.is_vs_equals", "en", 1): (
        "Reference Identity (==) vs Value Equality (.equals)",
        "In Java, `==` compares object reference addresses (for reference types), whereas `.equals()` compares logical value equality.",
    ),
    ("prog.bt.is_vs_equals", "en", 2): (
        "IntegerCache (-128..127)",
        "The JVM caches boxed `Integer` values from `-128` to `127` (`IntegerCache`), so `127` shares a single instance (`==` is `true`); values like `1000` or two `List` instances allocate distinct objects (`==` is `false` while `.equals()` is `true`).",
    ),
    ("prog.bt.is_vs_equals", "en", 3): (
        "Null-Safe Equality Checks",
        "Use `==` for `null` and `enum` comparisons, and prefer `Objects.equals(x, y)` when comparing nullable objects so null references never throw `NullPointerException`.",
    ),
    # prog.bt.shallow_vs_deep_copy
    ("prog.bt.shallow_vs_deep_copy", "vi", 1): (
        "Chia sẻ tham chiếu khi sao chép nông",
        "`new HashMap<>(order)` chỉ tạo `Map` ngoài mới nhưng vẫn giữ nguyên tham chiếu tới cùng đối tượng `ArrayList` bên trong; mọi thay đổi qua `shallow.get(\"items\").add(...)` sẽ ảnh hưởng trực tiếp tới `order`.",
    ),
    ("prog.bt.shallow_vs_deep_copy", "vi", 2): (
        "Chiến lược Deep / Defensive Copy",
        "Muốn cô lập dữ liệu lồng nhau, cần tạo bản sao riêng cho từng collection mutable bên trong (`new ArrayList<>(order.get(\"items\"))` hoặc copy đệ quy / `List.copyOf`) thay vì chỉ copy lớp `Map` ngoài.",
    ),
    ("prog.bt.shallow_vs_deep_copy", "vi", 3): (
        "Kiểm chứng tham chiếu độc lập",
        "Trong JUnit 5, kiểm tra `shallow.get(\"items\") == order.get(\"items\")` là `true` còn `deepItems != order.get(\"items\")`, đồng thời xác nhận `order.get(\"items\")` chứa `[\"laptop\", \"mouse\"]` và `deepItems` chỉ giữ `[\"laptop\"]`.",
    ),
    ("prog.bt.shallow_vs_deep_copy", "en", 1): (
        "Shared Nested References in Shallow Copy",
        "`new HashMap<>(order)` allocates a new outer `Map` but copies the same inner `ArrayList` reference, so mutating `shallow.get(\"items\")` mutates `order` too.",
    ),
    ("prog.bt.shallow_vs_deep_copy", "en", 2): (
        "Deep / Defensive Copy Strategy",
        "To isolate nested mutable state, copy every nested mutable collection explicitly (`new ArrayList<>(order.get(\"items\"))` or `List.copyOf(...)`) instead of relying on a single-level map copy or `Object.clone()`.",
    ),
    ("prog.bt.shallow_vs_deep_copy", "en", 3): (
        "Reference Independence Assertions",
        "Assert `shallow.get(\"items\") == order.get(\"items\")` while `deepItems != order.get(\"items\")`, verifying `order.get(\"items\")` prints `[laptop, mouse]` and `deepItems` stays `[laptop]`.",
    ),
    # prog.c02.mutable_default_arg
    ("prog.c02.mutable_default_arg", "vi", 1): (
        "Trạng thái mutable dùng chung qua static field",
        "Khi overload `appendAuditEvent(action)` ủy quyền sang một `static final List<String> SHARED_BUFFER` dùng chung, mọi lời gọi không truyền list đều ghi nối vào cùng một `ArrayList` tồn tại suốt vòng đời class trong JVM.",
    ),
    ("prog.c02.mutable_default_arg", "vi", 2): (
        "Khởi tạo danh sách mới trong overload mặc định",
        "Hãy sửa `appendAuditEvent(String action)` thành `return appendAuditEvent(action, new ArrayList<>());` (hoặc nhận tham số `List<String> target` nullable và tạo mới khi `target == null`), để mỗi lượt gọi mặc định có buffer riêng trong khi vẫn cập nhật trực tiếp nếu caller truyền list tường minh.",
    ),
    ("prog.c02.mutable_default_arg", "vi", 3): (
        "Kiểm thử danh tính tham chiếu với list rỗng",
        "Tránh dùng `if (target == null || target.isEmpty())` vì sẽ bỏ qua một `ArrayList` rỗng do caller chủ động truyền vào; cần kiểm tra riêng `target == null` và viết test JUnit 5 với `List<String> out = new ArrayList<>(); assertSame(out, appendAuditEvent(\"ev\", out))`.",
    ),
    ("prog.c02.mutable_default_arg", "en", 1): (
        "Shared Mutable Static Buffer",
        "Delegating the no-list overload `appendAuditEvent(action)` to a shared `static final List<String> SHARED_BUFFER` makes consecutive calls append into the exact same JVM-lifetime list.",
    ),
    ("prog.c02.mutable_default_arg", "en", 2): (
        "Allocate Fresh List per Default Call",
        "Change the default overload to `return appendAuditEvent(action, new ArrayList<>());` (or check `target == null` explicitly) so default calls stay isolated while caller-supplied lists are mutated in place.",
    ),
    ("prog.c02.mutable_default_arg", "en", 3): (
        "Preserve Caller Empty-List Identity",
        "Never replace `target.isEmpty()` with a fresh list; check `target == null` only, and add a JUnit 5 test passing an empty `ArrayList<>` and asserting `assertSame(supplied, result)`.",
    ),
    # prog.c02.closure_late_binding
    ("prog.c02.closure_late_binding", "vi", 1): (
        "Đọc chung ô nhớ mutable trong Java Lambda",
        "Lambda trong Java đòi hỏi biến cục bộ phải là `final` hoặc `effectively final`; khi lách bằng mảng `int[] stepHolder = {0}`, cả 5 `IntSupplier` đều trỏ tới cùng một mảng trên Heap nên sau vòng lặp đều đọc giá trị cuối `5` (kết quả `[25, 25, 25, 25, 25]`).",
    ),
    ("prog.c02.closure_late_binding", "vi", 2): (
        "Chụp biến cục bộ bất biến theo từng vòng lặp",
        "Gán `final int step = i;` bên trong thân vòng `for` rồi dùng `() -> step * step` để mỗi lambda giữ bản sao giá trị riêng của vòng lặp đó mà không cần dùng mảng mutable `int[]`.",
    ),
    ("prog.c02.closure_late_binding", "vi", 3): (
        "Kiểm thử tính độc lập của danh sách IntSupplier",
        "Giữ nguyên chữ ký trả về `List<IntSupplier>` không nhận tham số khi gọi `getAsInt()`, và kiểm thử toàn bộ 5 phần tử trả về `[0, 1, 4, 9, 16]` ổn định dù gọi lặp lại nhiều lần.",
    ),
    ("prog.c02.closure_late_binding", "en", 1): (
        "Shared Mutable Array Capture in Java Lambdas",
        "Bypassing Java's `effectively final` rule with `int[] stepHolder = {0}` causes all 5 `IntSupplier` lambdas to share the same heap array reference, so after the loop every supplier reads `5` and returns `25`.",
    ),
    ("prog.c02.closure_late_binding", "en", 2): (
        "Capture a Per-Iteration Final Local Variable",
        "Bind `final int step = i;` inside the loop and capture `() -> step * step` so each lambda binds its own iteration value cleanly.",
    ),
    ("prog.c02.closure_late_binding", "en", 3): (
        "Verify Independent IntSupplier Results",
        "Preserve the zero-argument `IntSupplier::getAsInt` contract and test in JUnit 5 that the 5 suppliers return `[0, 1, 4, 9, 16]` consistently across repeated calls.",
    ),
    # prog.bt.gil_multithreading
    ("prog.bt.gil_multithreading", "vi", 1): (
        "Lost Update và Java Memory Model",
        "Phép `count++` trong Java không phải thao tác nguyên tử (gồm 3 bước đọc–cộng–ghi) và thiếu đồng bộ hóa `happens-before` trong Java Memory Model, nên hai luồng chạy song song ghi đè kết quả của nhau khiến tổng nhỏ hơn 2.000.000.",
    ),
    ("prog.bt.gil_multithreading", "vi", 2): (
        "AtomicInteger, synchronized và tách Executor",
        "Dùng `AtomicInteger.incrementAndGet()` (CAS lock-free) cho bộ đếm đơn giản hoặc khối `synchronized` khi cập nhật nhiều biến liên quan; đồng thời tách `ForkJoinPool` / pool theo số nhân CPU cho tác vụ CPU-bound và pool riêng (hoặc Virtual Threads ở Java 21) cho tác vụ I/O-bound.",
    ),
    ("prog.bt.gil_multithreading", "vi", 3): (
        "Kiểm thử đồng thời & Đo thông lượng",
        "Dùng `CountDownLatch` đồng bộ thời điểm xuất phát của hai luồng trong JUnit 5 để tái hiện race condition, sau đó xác nhận `AtomicInteger` luôn đạt đúng `2_000_000`.",
    ),
    ("prog.bt.gil_multithreading", "en", 1): (
        "Lost Updates & Java Memory Model Visibility",
        "`count++` compiles to a non-atomic read-modify-write sequence without a `happens-before` guarantee, causing concurrent threads to overwrite each other's updates and finish below 2,000,000.",
    ),
    ("prog.bt.gil_multithreading", "en", 2): (
        "AtomicInteger, synchronized & Executor Isolation",
        "Use `AtomicInteger` (CAS) for single counters or `synchronized` / `ReentrantLock` for multi-field invariants, and isolate CPU-bound pools (sized to cores) from blocking I/O pools.",
    ),
    ("prog.bt.gil_multithreading", "en", 3): (
        "Concurrency Reproduction & Verification",
        "Coordinate both threads with a `CountDownLatch` in JUnit 5 to demonstrate lost updates on plain `int` and prove `AtomicInteger` deterministically reaches `2_000_000`.",
    ),
    # prog.bt.legb_nonlocal_global
    ("prog.bt.legb_nonlocal_global", "vi", 1): (
        "Quy tắc Effectively Final của Java Lambda",
        "Biến cục bộ trong phương thức nằm trên stack frame và có thể bị hủy khi phương thức trả về; vì vậy trình biên dịch Java cấm lambda hoặc anonymous class gán lại biến cục bộ (`count++`) trừ khi biến đó là `final` hoặc `effectively final`.",
    ),
    ("prog.bt.legb_nonlocal_global", "vi", 2): (
        "Thiết kế bộ đếm an toàn trong Java",
        "Thay vì sửa biến cục bộ trực tiếp, hãy đóng gói trạng thái trên Heap qua `AtomicInteger` (hoặc một lớp `Counter` riêng có phương thức đồng bộ) để vừa vượt qua ràng buộc biên dịch vừa an toàn đa luồng.",
    ),
    ("prog.bt.legb_nonlocal_global", "en", 1): (
        "Effectively Final Variable Capture",
        "Local variables live on a method stack frame that outlives nothing once returned, so `javac` requires any captured local variable in a lambda to be `final` or `effectively final` and rejects `count++`.",
    ),
    ("prog.bt.legb_nonlocal_global", "en", 2): (
        "Heap-Backed Stateful Counter",
        "Encapsulate mutable counter state on the heap via `AtomicInteger` or a dedicated class field instead of mutating a stack-local primitive inside a lambda.",
    ),
    # prog.bt.context_manager_with
    ("prog.bt.context_manager_with", "vi", 1): (
        "Cơ chế try-with-resources & AutoCloseable",
        "Mọi tài nguyên triển khai `AutoCloseable` được khai báo trong `try (...)` đều tự động gọi `close()` theo thứ tự ngược lại khi thoát khối, kể cả khi có ngoại lệ xảy ra.",
    ),
    ("prog.bt.context_manager_with", "vi", 2): (
        "Xử lý Suppressed Exceptions",
        "Nếu cả khối `try` lẫn `close()` đều ném ngoại lệ, ngoại lệ từ thân `try` là ngoại lệ chính được ném ra ngoài, còn ngoại lệ từ `close()` được gắn vào `primary.getSuppressed()` để không bị nuốt mất.",
    ),
    ("prog.bt.context_manager_with", "en", 1): (
        "try-with-resources & AutoCloseable",
        "Resources implementing `AutoCloseable` declared inside `try (...)` automatically invoke `close()` in reverse declaration order regardless of normal exit or exceptions.",
    ),
    ("prog.bt.context_manager_with", "en", 2): (
        "Suppressed Exception Preservation",
        "When both the `try` block and `close()` throw, the `try` exception propagates as primary while the `close()` exception is attached to `primary.getSuppressed()`.",
    ),
    # prog.bt.decorators_functools_wraps
    ("prog.bt.decorators_functools_wraps", "vi", 1): (
        "Cơ chế Proxy trong Spring AOP",
        "Spring tạo JDK Dynamic Proxy hoặc CGLIB subclass bọc quanh bean mục tiêu để chặn lời gọi từ bên ngoài và thực thi advice (`@Transactional`, `@Cacheable`, `@Around`) trước/sau phương thức gốc.",
    ),
    ("prog.bt.decorators_functools_wraps", "vi", 2): (
        "Bẫy Self-Invocation (this.method())",
        "Khi gọi nội bộ `this.targetMethod()`, lời gọi đi thẳng tới instance thật mà không đi qua proxy, khiến `@Transactional` hay `@Around` bị bỏ qua; hãy tách sang bean khác hoặc inject proxy, đồng thời luôn `proceed()` và lan truyền ngoại lệ nguyên bản trong aspect.",
    ),
    ("prog.bt.decorators_functools_wraps", "en", 1): (
        "Spring AOP Proxy Interception",
        "Spring wraps target beans in JDK Dynamic or CGLIB proxies so external callers hit advice (`@Around`, `@Transactional`, `@Cacheable`) before delegating to the target method.",
    ),
    ("prog.bt.decorators_functools_wraps", "en", 2): (
        "Self-Invocation Pitfall",
        "Internal `this.targetMethod()` calls bypass the proxy entirely; move the advised method to a separate bean and ensure `@Around` aspects invoke `joinPoint.proceed()` without swallowing exceptions.",
    ),
    # review.c05.sql_query_parameterization
    ("review.c05.sql_query_parameterization", "vi", 1): (
        "Tham số hóa PreparedStatement và kiểm tra ResultSet",
        "Tách biệt hoàn toàn cú pháp SQL và dữ liệu người dùng bằng `PreparedStatement` (`?` + `setString`) thay vì cộng chuỗi. Đồng thời lưu ý `ResultSet` ban đầu trỏ trước dòng đầu tiên: phải gọi `if (rs.next())` và trả về `null` nếu không có bản ghi khớp.",
    ),
    ("review.c05.sql_query_parameterization", "vi", 2): (
        "Quản lý tài nguyên JDBC an toàn với try-with-resources",
        "Bọc cả `PreparedStatement` và `ResultSet` trong `try-with-resources` để tự động đóng cursor khi hoàn tất hoặc gặp lỗi. Dùng cơ sở dữ liệu nhúng H2/SQLite qua JDBC trong JUnit 5 để kiểm thử độc lập 3 kịch bản: tài khoản hợp lệ, không tồn tại (trả `null`), và chuỗi injection.",
    ),
    ("review.c05.sql_query_parameterization", "vi", 3): (
        "Kiểm thử biên SQL Injection & Null",
        "Bổ sung test truyền chuỗi độc hại như `' OR '1'='1` hoặc `'` vào `getAccountBalance(conn, username)` để xác nhận JDBC xem chuỗi đó như literal thuần túy, trả về `null` an toàn và không rò rỉ dữ liệu hay lỗi cú pháp SQL.",
    ),
    ("review.c05.sql_query_parameterization", "en", 1): (
        "PreparedStatement Parameterization & ResultSet Checks",
        "Separate SQL syntax from untrusted input with `PreparedStatement` (`?` placeholders and `setString`). Always check `if (rs.next())` before reading columns and return `null` when no row matches.",
    ),
    ("review.c05.sql_query_parameterization", "en", 2): (
        "try-with-resources & Embedded JDBC Testing",
        "Wrap both `PreparedStatement` and `ResultSet` in `try-with-resources` to prevent cursor leaks, and use an in-memory H2/SQLite JDBC fixture in JUnit 5 to test valid users, missing users (`null`), and injection strings.",
    ),
    ("review.c05.sql_query_parameterization", "en", 3): (
        "SQL Injection & Empty Result Edge Tests",
        "Assert payloads like `' OR '1'='1` or `'` are bound as literal values by `PreparedStatement`, safely returning `null` without syntax errors or cross-account leaks.",
    ),
    # review.bt.mutable_class_attribute_bug
    ("review.bt.mutable_class_attribute_bug", "vi", 1): (
        "Lỗi chia sẻ trường static giữa mọi phiên người dùng",
        "Biến `static List<String> permissions` thuộc về class `UserSession` chứ không thuộc về từng instance, nên mọi đối tượng `new UserSession(...)` đều đọc chung một danh sách quyền trong JVM.",
    ),
    ("review.bt.mutable_class_attribute_bug", "vi", 2): (
        "Chuyển sang trường instance bất biến riêng từng đối tượng",
        "Bỏ từ khóa `static` và khởi tạo `private final List<String> permissions = new ArrayList<>();` riêng cho mỗi instance (hoặc nhận bản sao phòng thủ trong constructor `UserSession`).",
    ),
    ("review.bt.mutable_class_attribute_bug", "vi", 3): (
        "Kiểm thử cô lập quyền giữa các UserSession",
        "Trong JUnit 5, cấp quyền `\"ADMIN\"` cho `adminSession` và kiểm tra `userSession.getPermissions().isEmpty()` đồng thời `assertNotSame(adminSession.getPermissions(), userSession.getPermissions())`.",
    ),
    ("review.bt.mutable_class_attribute_bug", "en", 1): (
        "Shared Static Field Across All User Sessions",
        "Declaring `permissions` as `static` binds a single `List<String>` to the `UserSession` class, causing every user instance to share and mutate the same permission list.",
    ),
    ("review.bt.mutable_class_attribute_bug", "en", 2): (
        "Per-Instance Encapsulated List Fix",
        "Remove `static` and allocate `private final List<String> permissions = new ArrayList<>();` per instance (returning an unmodifiable view from the getter).",
    ),
    ("review.bt.mutable_class_attribute_bug", "en", 3): (
        "Session Permission Isolation Test",
        "Grant `\"ADMIN\"` on `u1` and assert `u2.getPermissions().isEmpty()` and `u1.getPermissions() != u2.getPermissions()` in JUnit 5.",
    ),
    # review.bt.n_plus_one_loop_query
    ("review.bt.n_plus_one_loop_query", "vi", 1): (
        "Hai lỗi nghiêm trọng: N+1 query và NullPointerException",
        "Gọi `userRepository.findById(...)` bên trong vòng lặp `orders` tạo thêm N truy vấn SQL dư thừa, và `.orElse(null)` không kiểm tra null trước khi gọi `user.getEmail()` sẽ ném `NullPointerException` nếu user đã bị xóa.",
    ),
    ("review.bt.n_plus_one_loop_query", "vi", 2): (
        "Chiến lược JOIN FETCH / @EntityGraph / Batch findAllById",
        "Dùng `JOIN FETCH` hoặc `@EntityGraph` trên query `Order`, hoặc gom `Set<Long> userIds` gọi một lần `findAllById(userIds)` rồi map thành `Map<Long, User>` kèm xử lý an toàn khi `user == null`.",
    ),
    ("review.bt.n_plus_one_loop_query", "vi", 3): (
        "Kiểm thử số lượng SQL query & dữ liệu khuyết user",
        "Dùng Hibernate Statistics / SQL counter trong JUnit 5 để chứng minh số câu SQL là hằng số `O(1)` không tăng theo số lượng đơn hàng, và test đơn hàng có `user == null` trả `email = null` thay vì NPE.",
    ),
    ("review.bt.n_plus_one_loop_query", "en", 1): (
        "Two Defects: N+1 SQL Queries and NullPointerException",
        "Calling `userRepository.findById(...)` inside the `orders` loop fires N extra queries, and `.orElse(null)` followed by `user.getEmail()` throws `NullPointerException` when a user was deleted.",
    ),
    ("review.bt.n_plus_one_loop_query", "en", 2): (
        "JOIN FETCH, @EntityGraph, or Batch findAllById",
        "Fetch orders with `JOIN FETCH` / `@EntityGraph` or batch-load `findAllById(userIds)` into a `Map<Long, User>` while guarding `user != null ? user.getEmail() : null`.",
    ),
    ("review.bt.n_plus_one_loop_query", "en", 3): (
        "Query Count & Null-User Tests",
        "Assert constant SQL query count regardless of order volume via Hibernate statistics and test an orphan order (`user == null`) returns `email = null` safely.",
    ),
    # review.bt.jwt_none_algorithm_bypass
    ("review.bt.jwt_none_algorithm_bypass", "vi", 1): (
        "Lỗi bỏ qua xác minh chữ ký JWT (parseClaimsJwt / alg: none)",
        "Cắt bỏ phần chữ ký hoặc gọi hàm parse không xác minh chữ ký (`parseClaimsJwt`) cho phép kẻ tấn công sửa payload thành `role=admin` và đặt `\"alg\": \"none\"` mà server vẫn tin cậy.",
    ),
    ("review.bt.jwt_none_algorithm_bypass", "vi", 2): (
        "Xác minh chữ ký & cố định thuật toán theo OWASP",
        "Dùng `Jwts.parser().verifyWith(secretKey).build().parseSignedClaims(token)` (JJWT) và kiểm tra chặt thuật toán `HS256`, kích hoạt kiểm tra `exp`, không bao giờ chấp nhận `parseClaimsJwt` cho token đầu vào.",
    ),
    ("review.bt.jwt_none_algorithm_bypass", "vi", 3): (
        "Kiểm thử bảo mật JWT độc lập",
        "Viết JUnit 5 test cho 4 ca: token HS256 hợp lệ, token bị sửa 1 ký tự chữ ký, token giả mạo `alg: none` không chữ ký, và token đã hết hạn `exp`.",
    ),
    ("review.bt.jwt_none_algorithm_bypass", "en", 1): (
        "Unsigned JWT Bypass (parseClaimsJwt / alg: none)",
        "Stripping the signature or calling `parseClaimsJwt` disables cryptographic verification, letting an attacker forge `role=admin` payloads with `\"alg\": \"none\"`.",
    ),
    ("review.bt.jwt_none_algorithm_bypass", "en", 2): (
        "OWASP Signed Verification & Algorithm Enforcement",
        "Use `Jwts.parser().verifyWith(hmacSecretKey).build().parseSignedClaims(token)` enforcing `HS256` and `exp` validation so unsigned tokens are rejected.",
    ),
    ("review.bt.jwt_none_algorithm_bypass", "en", 3): (
        "JWT Security Test Matrix",
        "Test valid HS256 tokens, tampered signatures, `alg: none` unsigned payloads, and expired tokens in JUnit 5.",
    ),
    # review.bt.missing_constant_time_hmac
    ("review.bt.missing_constant_time_hmac", "vi", 2): (
        "Hàm so sánh thời gian hằng số trong Java",
        "Chuyển chữ ký nhận được và chữ ký tính toán sang mảng `byte[]` (UTF-8 hoặc đã decode hex) và so sánh bằng `MessageDigest.isEqual(expectedBytes, actualBytes)` của `java.security.MessageDigest`.",
    ),
    ("review.bt.missing_constant_time_hmac", "en", 2): (
        "Constant-Time Comparison in Java",
        "Replace `equals()` with `MessageDigest.isEqual(expectedBytes, actualBytes)` from `java.security.MessageDigest` so comparison time stays constant regardless of where bytes differ.",
    ),
    # review.bt.asyncio_gather_timeout_leak
    ("review.bt.asyncio_gather_timeout_leak", "vi", 1): (
        "Rò rỉ luồng khi thiếu future.cancel(true)",
        "`future.get(2, TimeUnit.SECONDS)` chỉ làm luồng gọi thoát ra với `TimeoutException`, còn tác vụ nền trong `ExecutorService` vẫn tiếp tục chạy ngầm chiếm dụng luồng và kết nối nếu không gọi `future.cancel(true)` trong khối `catch`/`finally`.",
    ),
    ("review.bt.asyncio_gather_timeout_leak", "vi", 2): (
        "Hủy tác vụ nền và xử lý ngắt đúng cách",
        "Trong khối `catch (TimeoutException ex)` hoặc `finally`, gọi `future.cancel(true)` để gửi tín hiệu `interrupt()` tới tác vụ đang chạy, đồng thời đảm bảo tác vụ phản hồi với `InterruptedException` và giải phóng tài nguyên.",
    ),
    ("review.bt.asyncio_gather_timeout_leak", "vi", 3): (
        "Kiểm thử hủy tác vụ khi hết timeout",
        "Viết JUnit 5 test với tác vụ chậm (ví dụ `Thread.sleep(5_000)`), xác nhận ngoại lệ timeout trả về đúng hạn và kiểm tra cờ `future.isCancelled()` / `CountDownLatch` chứng minh luồng nền đã dừng.",
    ),
    ("review.bt.asyncio_gather_timeout_leak", "en", 1): (
        "Background Thread Leak Without future.cancel(true)",
        "`future.get(2, TimeUnit.SECONDS)` unblocks the caller on `TimeoutException`, but the submitted task keeps running on the executor unless `future.cancel(true)` is explicitly called.",
    ),
    ("review.bt.asyncio_gather_timeout_leak", "en", 2): (
        "Cancel & Interrupt Running Future",
        "Invoke `future.cancel(true)` on `TimeoutException` (and ensure the worker respects `InterruptedException`) so background threads and sockets are released promptly.",
    ),
    ("review.bt.asyncio_gather_timeout_leak", "en", 3): (
        "Timeout Cancellation Test",
        "Test a slow task in JUnit 5, assert the timeout returns promptly, and verify `future.isCancelled()` and task interruption occur cleanly.",
    ),
    # review.bt.bare_except_swallowing_errors
    ("review.bt.bare_except_swallowing_errors", "vi", 1): (
        "Tác hại của catch (Throwable t) nuốt lỗi ngầm",
        "Bắt gộp `Throwable` hoặc `Exception` rồi âm thầm trả `Map.of()` sẽ che giấu cả `OutOfMemoryError`, lỗi cú pháp JSON hỏng, lẫn lỗi phân quyền tệp khiến hệ thống chạy sai cấu hình mà không có log.",
    ),
    ("review.bt.bare_except_swallowing_errors", "en", 1): (
        "Why Catching Broad Throwable Is Dangerous",
        "Catching `Throwable` / `Exception` and silently returning `Map.of()` hides JVM `Error`s, corrupt JSON (`JsonProcessingException`), and permission errors without any log trail.",
    ),
    # algo.c04.balanced_brackets_stack
    ("algo.c04.balanced_brackets_stack", "en", 2): (
        "Complexity analysis and a correctness argument",
        "Relate `push` and `pop` counts on `ArrayDeque<Character>` to string length `n` to explain `O(n)` runtime and worst-case space. Prove rejection for closing with an empty/mismatched stack and for a non-empty stack after traversal. Separate valid nesting, ordinary-character mixtures, and invalid bracket structures in tests.",
    ),
    # prog.bt.asyncio_blocking_event_loop
    ("prog.bt.asyncio_blocking_event_loop", "vi", 1): (
        "Nghẽn Thread Pool chung / Netty Event Loop",
        "`CompletableFuture.supplyAsync(...)` mặc định chạy trên `ForkJoinPool.commonPool()` giới hạn theo số nhân CPU (còn WebFlux dùng rất ít event-loop thread); gọi I/O chặn hoặc `Thread.sleep(2000)` sẽ chiếm dụng hết luồng dùng chung.",
    ),
    ("prog.bt.asyncio_blocking_event_loop", "vi", 2): (
        "Tách ExecutorService riêng cho tác vụ I/O chặn",
        "Truyền một `ExecutorService` riêng (hoặc Virtual Threads ở Java 21 / `Schedulers.boundedElastic()` ở WebFlux) vào tham số thứ hai của `supplyAsync(fn, ioExecutor)` để không làm nghẽn `commonPool` hoặc event loop.",
    ),
    ("prog.bt.asyncio_blocking_event_loop", "vi", 3): (
        "Kiểm thử thực thi đồng thời bằng Completes Within",
        "Chạy đồng thời 2 tác vụ I/O chậm 2 giây qua `CompletableFuture.allOf(...)` trên executor riêng và đo thời gian tổng ~2 giây thay vì ~4 giây như khi chạy tuần tự/nghẽn pool.",
    ),
    ("prog.bt.asyncio_blocking_event_loop", "en", 1): (
        "Starving ForkJoinPool.commonPool() / Netty Event Loop",
        "`CompletableFuture.supplyAsync(...)` defaults to `ForkJoinPool.commonPool()` (sized to CPU cores), and WebFlux uses a tiny event-loop pool; blocking I/O or `Thread.sleep(2000)` stalls concurrent requests.",
    ),
    ("prog.bt.asyncio_blocking_event_loop", "en", 2): (
        "Dedicated Blocking I/O Executor",
        "Supply a dedicated `ExecutorService` to `supplyAsync(fn, ioExecutor)` (or `Schedulers.boundedElastic()` / Java 21 Virtual Threads) so blocking calls never starve shared CPU/event-loop threads.",
    ),
    ("prog.bt.asyncio_blocking_event_loop", "en", 3): (
        "Concurrent Wall-Clock Verification",
        "Dispatch concurrent 2-second I/O tasks with `CompletableFuture.allOf(...)` on the dedicated executor and assert total elapsed wall time stays near ~2s rather than serializing to ~4s.",
    ),
    # case.bt.rate_limiter_api_gateway
    ("case.bt.rate_limiter_api_gateway", "vi", 1): (
        "Hạn chế của ConcurrentHashMap nội bộ",
        "Khi chạy nhiều instance/container Spring Boot sau Load Balancer, mỗi JVM giữ một `ConcurrentHashMap` riêng khiến hạn mức bị nhân lên theo số instance.",
    ),
}


def _adapt_prose_for_java(text: str) -> str:
    """Replace Python-specific API names in rubric/hint text with Java Backend equivalents."""
    if not text:
        return text
    replacements = (
        ("FastAPI", "Spring Boot"),
        ("fastapi", "Spring Boot"),
        ("SQLAlchemy ORM", "JPA / Hibernate"),
        ("SQLAlchemy", "JPA / Hibernate"),
        ("sqlalchemy", "JPA / Hibernate"),
        ("Pydantic", "Jakarta Bean Validation"),
        ("pydantic", "Jakarta Bean Validation"),
        ("joinedload / selectinload", "JOIN FETCH / @EntityGraph"),
        ("selectinload / joinedload", "JOIN FETCH / @EntityGraph"),
        ("PyJWT", "JJWT / Spring Security JWT"),
        ("sqlite3", "JDBC Connection"),
        ("DB-API 2.0", "JDBC"),
        ("decimal.Decimal", "BigDecimal"),
        ("hmac.compare_digest", "MessageDigest.isEqual"),
        ("from Python's standard `hmac` module", "from Java's `java.security.MessageDigest`"),
        ("asyncio.CancelledError", "InterruptedException / CancellationException"),
        ("CancelledError", "InterruptedException / CancellationException"),
        ("asyncio.Task", "CompletableFuture / Future"),
        ("asyncio.Queue", "BlockingQueue"),
        ("asyncio", "CompletableFuture / ExecutorService"),
        ("Asyncio", "CompletableFuture / ExecutorService"),
        ("OrderedDict", "LinkedHashMap"),
        ("collections.deque", "ArrayDeque"),
        ("heapq", "PriorityQueue"),
        ("FileNotFoundError", "NoSuchFileException"),
        ("BaseException", "Throwable"),
        ("is_relative_to", "startsWith"),
        ("__eq__", "equals()"),
        ("__hash__", "hashCode()"),
        ("__init__", "constructor"),
        ("__exit__", "close()"),
        ("@dataclass", "Java record"),
        ("fetchone", "ResultSet.next()"),
        ("copy.deepcopy", "deep copy"),
        ("pytest", "JUnit 5"),
        ("unittest", "JUnit 5"),
        ("Python 3.11", "Java 17"),
        ("Python 3", "Java 17"),
        ("CPython 3.11", "Java 17 JVM"),
        ("CPython", "JVM"),
        ("In-Memory Dict", "In-Memory ConcurrentHashMap"),
        ("in-memory dict", "in-memory ConcurrentHashMap"),
        ("trong Python", "trong Java"),
        ("Trong Python", "Trong Java"),
        ("của Python", "của Java"),
        ("in Python", "in Java"),
        ("Python's", "Java's"),
        ("Python", "Java"),
        ("python", "Java"),
    )
    out = text
    for src, dst in replacements:
        out = out.replace(src, dst)
    out = re.sub(r"\bdict\[", "Map<", out)
    out = re.sub(r"\bGIL\b", "JVM thread scheduling", out)
    return out


@dataclass(frozen=True, slots=True)
class _ExternalJavaOverrides:
    question_overrides: dict[str, _JavaQuestionOverride]
    criterion_label_overrides: dict[str, str]
    hint_overrides: dict[tuple[str, str, int], tuple[str, str]]


def _load_external_java_overrides_from_path(path: Path) -> _ExternalJavaOverrides:
    empty = _ExternalJavaOverrides({}, {}, {})
    if not path.is_file():
        return empty
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        logger.warning("Could not parse %s (%s); ignoring external Java overrides.", path, exc)
        return empty
    if not isinstance(payload, dict):
        return empty

    q_overrides: dict[str, _JavaQuestionOverride] = {}
    raw_q = payload.get("question_overrides", {})
    if isinstance(raw_q, dict):
        for raw_slug, item in raw_q.items():
            if not isinstance(raw_slug, str) or not isinstance(item, dict):
                continue
            slug = canonical_question_slug(raw_slug)
            prompt_vi = item.get("prompt_vi")
            prompt_en = item.get("prompt_en")
            if not isinstance(prompt_vi, str) or not prompt_vi.strip():
                continue
            if not isinstance(prompt_en, str) or not prompt_en.strip():
                prompt_en = prompt_vi
            c_vi = item.get("constraints_vi")
            c_en = item.get("constraints_en")
            q_overrides[slug] = _JavaQuestionOverride(
                prompt_vi=prompt_vi.strip(),
                prompt_en=prompt_en.strip(),
                code=item.get("code") if isinstance(item.get("code"), str) else None,
                code_language=(
                    item.get("code_language")
                    if isinstance(item.get("code_language"), str)
                    else ("java" if isinstance(item.get("code"), str) and item.get("code").strip() else None)
                ),
                starter_code_vi=(
                    item.get("starter_code_vi")
                    if isinstance(item.get("starter_code_vi"), str)
                    else None
                ),
                starter_code_en=(
                    item.get("starter_code_en")
                    if isinstance(item.get("starter_code_en"), str)
                    else None
                ),
                constraints_vi=(
                    tuple(str(x).strip() for x in c_vi if isinstance(x, str) and x.strip())
                    if isinstance(c_vi, list)
                    else None
                ),
                constraints_en=(
                    tuple(str(x).strip() for x in c_en if isinstance(x, str) and x.strip())
                    if isinstance(c_en, list)
                    else None
                ),
                coding_mode=str(item.get("coding_mode") or "optional"),
            )

    crit_overrides: dict[str, str] = {}
    raw_crit = payload.get("criterion_label_overrides", {})
    if isinstance(raw_crit, dict):
        for cid, label in raw_crit.items():
            if isinstance(cid, str) and isinstance(label, str) and label.strip():
                crit_overrides[cid.strip()] = label.strip()

    hint_overrides: dict[tuple[str, str, int], tuple[str, str]] = {}
    raw_hints = payload.get("hint_overrides", {})
    if isinstance(raw_hints, dict):
        for composite_key, val in raw_hints.items():
            if not isinstance(composite_key, str) or not isinstance(val, dict):
                continue
            parts = composite_key.split("|")
            if len(parts) != 3 or not parts[2].isdigit():
                continue
            title = val.get("title")
            content = val.get("content")
            if isinstance(title, str) and title.strip() and isinstance(content, str) and content.strip():
                hint_overrides[(canonical_question_slug(parts[0]), parts[1].strip().lower(), int(parts[2]))] = (
                    title.strip(),
                    content.strip(),
                )
    return _ExternalJavaOverrides(q_overrides, crit_overrides, hint_overrides)


class _ExternalJavaOverridesCache:
    def __init__(self, path: Path = DEFAULT_JAVA_OVERRIDES_FILE) -> None:
        self._path = path
        self._mtime_ns: int | None = None
        self._data = _ExternalJavaOverrides({}, {}, {})

    def load(self, path: Path | None = None) -> _ExternalJavaOverrides:
        target = path or self._path
        if target != self._path:
            return _load_external_java_overrides_from_path(target)
        try:
            mtime_ns = target.stat().st_mtime_ns
        except OSError:
            self._mtime_ns = None
            self._data = _ExternalJavaOverrides({}, {}, {})
            return self._data
        if self._mtime_ns != mtime_ns:
            self._data = _load_external_java_overrides_from_path(target)
            self._mtime_ns = mtime_ns
        return self._data


_EXTERNAL_JAVA_CACHE = _ExternalJavaOverridesCache()


def adapt_question_for_track(
    question: Question,
    track: str | None,
    *,
    overrides_path: Path | None = None,
) -> Question:
    """Return a Java-adapted `Question` when `track == 'java_backend'`, preserving IDs & provenance."""
    if track != "java_backend":
        return question

    is_en = question.language == "en"
    slug = canonical_question_slug(str(question.id))
    external = _EXTERNAL_JAVA_CACHE.load(overrides_path)

    ov = external.question_overrides.get(slug) or _JAVA_OVERRIDES.get(slug)
    if ov is not None:
        next_prompt = ov.prompt_en if is_en else ov.prompt_vi
        next_constraints = (
            (ov.constraints_en if is_en else ov.constraints_vi)
            if (ov.constraints_en if is_en else ov.constraints_vi) is not None
            else tuple(_adapt_prose_for_java(c) for c in question.constraints)
        )
        base_mode = (
            question.coding_config.mode
            if question.coding_config is not None
            else ov.coding_mode
        )
        next_coding = CodingConfig(
            mode=base_mode,
            language="java",
            starter_code=ov.starter_code_en if is_en else ov.starter_code_vi,
            placeholder=_JAVA_PLACEHOLDER_EN if is_en else _JAVA_PLACEHOLDER_VI,
        )
        return replace(
            question,
            prompt=next_prompt,
            code=ov.code,
            code_language=ov.code_language,
            constraints=next_constraints,
            coding_config=next_coding,
        )

    if slug in _CASE_TEXT_OVERRIDES:
        p_vi, p_en, c_vi, c_en = _CASE_TEXT_OVERRIDES[slug]
        raw_prompt = (p_en if is_en else p_vi) or question.prompt
        next_prompt = _adapt_prose_for_java(raw_prompt)
        override_c = c_en if is_en else c_vi
        next_constraints = (
            override_c
            if override_c is not None
            else tuple(_adapt_prose_for_java(c) for c in question.constraints)
        )
        next_coding = question.coding_config
        if next_coding is not None and next_coding.language == "python":
            next_coding = CodingConfig(
                mode=next_coding.mode,
                language="java",
                starter_code=None,
                placeholder=_JAVA_PLACEHOLDER_EN if is_en else _JAVA_PLACEHOLDER_VI,
            )
        return replace(
            question,
            prompt=next_prompt,
            constraints=next_constraints,
            coding_config=next_coding,
        )

    # Generic safeguard for any future question added to the bank if code_language == "python"
    # or if a technical_case embeds raw Python syntax without an explicit code_language.
    has_python_snippet = bool(
        question.code
        and (
            "def " in question.code
            or "import sqlite3" in question.code
            or "from fastapi" in question.code
            or "from collections import" in question.code
        )
    )
    if (
        question.code_language == "python"
        or has_python_snippet
        or (question.coding_config is not None and question.coding_config.language == "python")
    ):
        next_coding = (
            CodingConfig(
                mode=question.coding_config.mode,
                language="java",
                starter_code=None,
                placeholder=_JAVA_PLACEHOLDER_EN if is_en else _JAVA_PLACEHOLDER_VI,
            )
            if question.coding_config is not None
            else None
        )
        return replace(
            question,
            prompt=_adapt_prose_for_java(question.prompt),
            code=None,
            code_language=None,
            constraints=tuple(_adapt_prose_for_java(c) for c in question.constraints),
            coding_config=next_coding,
        )

    return question


def adapt_rubric_for_track(
    rubric: Rubric,
    track: str | None,
    *,
    language: str = "vi",
    overrides_path: Path | None = None,
) -> Rubric:
    """Return a Java-aware `Rubric` copy when `track == 'java_backend'`, keeping all IDs & score levels."""
    if track != "java_backend":
        return rubric

    is_en = language == "en"
    suffix = _JAVA_EQUIVALENCE_SUFFIX_EN if is_en else _JAVA_EQUIVALENCE_SUFFIX_VI
    external = _EXTERNAL_JAVA_CACHE.load(overrides_path)
    adapted_criteria: list[Criterion] = []
    for crit in rubric.criteria:
        cid_str = str(crit.id)
        label = (
            external.criterion_label_overrides.get(cid_str)
            or _CRITERION_LABEL_OVERRIDES_JAVA.get(cid_str)
            or _adapt_prose_for_java(crit.label)
        )
        expected = tuple(_adapt_prose_for_java(ev) for ev in crit.expected_evidence)
        levels = tuple(
            CriterionLevel(
                score=lvl.score,
                description=_adapt_prose_for_java(lvl.description),
            )
            for lvl in crit.levels
        )
        eq_note = _adapt_prose_for_java(crit.equivalent_answers_note) + suffix
        adapted_criteria.append(
            replace(
                crit,
                label=label,
                expected_evidence=expected,
                levels=levels,
                equivalent_answers_note=eq_note,
            )
        )
    return replace(rubric, criteria=tuple(adapted_criteria))


def _resolve_hint_override(
    question_id: str | None,
    level: int | None,
    language: str | None,
    *,
    overrides_path: Path | None = None,
) -> tuple[str, str] | None:
    if not question_id or level is None:
        return None
    slug = canonical_question_slug(question_id)
    lang = language or ("en" if ".en." in str(question_id).lower() else "vi")
    key = (slug, lang, int(level))
    external = _EXTERNAL_JAVA_CACHE.load(overrides_path)
    return external.hint_overrides.get(key) or _JAVA_HINT_OVERRIDES.get(key)


def adapt_hint_text_for_track(
    text: str,
    track: str | None,
    *,
    question_id: str | None = None,
    level: int | None = None,
    language: str | None = None,
    field: str = "content",
) -> str:
    """Adapt curated hint prose so Java Backend learners receive Java terminology."""
    if track != "java_backend":
        return text
    override = _resolve_hint_override(question_id, level, language)
    if override is not None:
        return override[0] if field == "title" else override[1]
    return _adapt_prose_for_java(text)


def adapt_hint_item_for_track(
    item: dict[str, object],
    track: str | None,
    *,
    question_id: str | None = None,
    language: str | None = None,
) -> dict[str, object]:
    """Return a copy of a serialized hint dict adapted for `track`."""
    if track != "java_backend":
        return item
    is_ai_generated = item.get("source") == "ai_live"
    raw_level = item.get("level")
    level = int(raw_level) if isinstance(raw_level, (int, str)) and str(raw_level).isdigit() else None
    qid = None if is_ai_generated else (question_id or (str(item["question_id"]) if item.get("question_id") else None))
    return {
        **item,
        "title": adapt_hint_text_for_track(
            str(item.get("title", "")),
            track,
            question_id=qid,
            level=level,
            language=language,
            field="title",
        ),
        "content": adapt_hint_text_for_track(
            str(item.get("content", "")),
            track,
            question_id=qid,
            level=level,
            language=language,
            field="content",
        ),
    }


__all__ = [
    "DEFAULT_JAVA_OVERRIDES_FILE",
    "adapt_hint_item_for_track",
    "adapt_hint_text_for_track",
    "adapt_question_for_track",
    "adapt_rubric_for_track",
    "canonical_question_slug",
]
