"""Deterministic Java Backend track adaptation for questions, rubrics, and hints.

Keeps canonical `QuestionId`, `RubricId`, `CriterionId`, versions, skill mappings,
and provenance intact while presenting idiomatic Java 17 / Spring Boot / JDBC
prompts, reference code snippets, coding-box starter configs, and rubric notes
whenever `session.track == "java_backend"`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import re

from source.Model.question import CodingConfig, Criterion, CriterionLevel, Question, Rubric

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


def _adapt_prose_for_java(text: str) -> str:
    """Replace Python-specific API names in rubric/hint text with Java Backend equivalents."""
    if not text:
        return text
    replacements = (
        ("FastAPI", "Spring Boot"),
        ("SQLAlchemy ORM", "JPA / Hibernate"),
        ("SQLAlchemy", "JPA / Hibernate"),
        ("joinedload / selectinload", "JOIN FETCH / @EntityGraph"),
        ("selectinload / joinedload", "JOIN FETCH / @EntityGraph"),
        ("PyJWT", "JJWT / Spring Security JWT"),
        ("sqlite3", "JDBC Connection"),
        ("DB-API 2.0", "JDBC"),
        ("decimal.Decimal", "BigDecimal"),
        ("hmac.compare_digest", "MessageDigest.isEqual"),
        ("OrderedDict", "LinkedHashMap"),
        ("collections.deque", "ArrayDeque"),
        ("heapq", "PriorityQueue"),
        ("FileNotFoundError", "NoSuchFileException"),
        ("BaseException", "Throwable"),
        ("is_relative_to", "startsWith"),
        ("__eq__", "equals()"),
        ("__hash__", "hashCode()"),
        ("copy.deepcopy", "deep copy"),
        ("pytest", "JUnit 5"),
        ("Python 3.11", "Java 17"),
        ("CPython 3.11", "Java 17 JVM"),
        ("CPython", "JVM"),
        ("trong Python", "trong Java"),
        ("in Python", "in Java"),
    )
    out = text
    for src, dst in replacements:
        out = out.replace(src, dst)
    return out


def adapt_question_for_track(question: Question, track: str | None) -> Question:
    """Return a Java-adapted `Question` when `track == 'java_backend'`, preserving IDs & provenance."""
    if track != "java_backend":
        return question

    is_en = question.language == "en"
    slug = canonical_question_slug(str(question.id))

    if slug in _JAVA_OVERRIDES:
        ov = _JAVA_OVERRIDES[slug]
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
    if question.code_language == "python" or (
        question.coding_config is not None and question.coding_config.language == "python"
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
            code_language="java" if question.code else None,
            constraints=tuple(_adapt_prose_for_java(c) for c in question.constraints),
            coding_config=next_coding,
        )

    return question


def adapt_rubric_for_track(
    rubric: Rubric,
    track: str | None,
    *,
    language: str = "vi",
) -> Rubric:
    """Return a Java-aware `Rubric` copy when `track == 'java_backend'`, keeping all IDs & score levels."""
    if track != "java_backend":
        return rubric

    is_en = language == "en"
    suffix = _JAVA_EQUIVALENCE_SUFFIX_EN if is_en else _JAVA_EQUIVALENCE_SUFFIX_VI
    adapted_criteria: list[Criterion] = []
    for crit in rubric.criteria:
        cid_str = str(crit.id)
        label = _CRITERION_LABEL_OVERRIDES_JAVA.get(
            cid_str, _adapt_prose_for_java(crit.label)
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


def adapt_hint_text_for_track(text: str, track: str | None) -> str:
    """Adapt curated hint prose so Java Backend learners receive Java terminology."""
    if track != "java_backend":
        return text
    return _adapt_prose_for_java(text)


__all__ = [
    "adapt_hint_text_for_track",
    "adapt_question_for_track",
    "adapt_rubric_for_track",
    "canonical_question_slug",
]
