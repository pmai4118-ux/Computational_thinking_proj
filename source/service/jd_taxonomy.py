"""Two-tier technical JD taxonomy mapping 26 canonical TopicIds to bank questions, exercises, and lessons."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal

from source.Model.ids import ExerciseId, QuestionId, SkillId
from source.Model.job_posting import (
    JDSectionKind,
    JDTopicEvidenceSpan,
    JDTopicExtraction,
    JobSkillEvidence,
    RequirementTier,
    UnmatchedJobTerm,
)
from source.service.jd_preprocessor import PreprocessedJD
from source.service.question_metadata_service import (
    get_dynamic_python_runtime_specific_ids,
    get_dynamic_topic_question_ids,
)

MAX_SPANS_PER_TOPIC = 8

# Token boundaries that properly match C#, CI/CD, Python/FastAPI, RESTful APIs, etc.
_LB = r"(?<![A-Za-z0-9_#+])"
_RB = r"(?![A-Za-z0-9_#+])"


def _tok(expr: str) -> re.Pattern[str]:
    return re.compile(f"{_LB}(?:{expr}){_RB}", flags=re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class LessonCatalogEntry:
    """Verified roadmap lesson metadata for deterministic JD-to-Roadmap mapping."""

    lesson_id: str
    language: Literal["python", "java"]
    title: str
    estimated_minutes: int
    title_en: str = ""


@dataclass(frozen=True, slots=True)
class JDTopicSpec:
    """Canonical definition of one technical JD topic and its deterministic content mappings."""

    topic_id: str
    label_vi: str
    label_en: str
    highlight_kind: Literal["in_scope", "out_of_scope"]
    coverage_kind: Literal["assessed_in_bank", "roadmap_and_checklist", "conceptual_advisory"]
    pattern: re.Pattern[str]
    related_skill_ids: tuple[SkillId, ...] = ()
    target_criterion_types: tuple[str, ...] = ()
    question_ids_vi: tuple[QuestionId, ...] = ()
    question_ids_en: tuple[QuestionId, ...] = ()
    exercise_ids: tuple[ExerciseId, ...] = ()
    python_lesson_ids: tuple[str, ...] = ()
    java_lesson_ids: tuple[str, ...] = ()
    default_role_usage: str = ""
    default_role_usage_en: str = ""
    default_subtopics_to_review: tuple[str, ...] = ()
    default_subtopics_to_review_en: tuple[str, ...] = ()
    default_interview_angles: tuple[str, ...] = ()
    default_interview_angles_en: tuple[str, ...] = ()
    default_mini_task: str | None = None
    default_mini_task_en: str | None = None
    out_of_scope_note: str = ""
    out_of_scope_note_en: str = ""
    legacy_unmatched_label: str | None = None


LESSON_CATALOG_METADATA: dict[str, LessonCatalogEntry] = {
    # Python Backend v1 (PY01-PY12)
    "PY01": LessonCatalogEntry("PY01", "python", "Môi trường Python, Virtualenv & Cấu trúc Dự án Backend", 180, "Python Environment, Virtualenv & Backend Project Structure"),
    "PY02": LessonCatalogEntry("PY02", "python", "Kiểu Dữ liệu Nâng cao, Mutability & Cơ chế Scope (LEGB)", 240, "Core Data Types, Mutability & LEGB Scope Rules"),
    "PY03": LessonCatalogEntry("PY03", "python", "OOP, Dunder Methods, Type Hints & Pydantic Validation", 240, "OOP, Dunder Methods, Type Hints & Pydantic Validation"),
    "PY04": LessonCatalogEntry("PY04", "python", "Giao thức HTTP, RESTful API & Xây dựng Service với FastAPI", 240, "HTTP Protocol, RESTful APIs & FastAPI Service Design"),
    "PY05": LessonCatalogEntry("PY05", "python", "Cơ sở Dữ liệu Quan hệ, SQLAlchemy 2.0 ORM & Migrations", 270, "Relational Databases, SQLAlchemy 2.0 ORM & Migrations"),
    "PY06": LessonCatalogEntry("PY06", "python", "Tối ưu Truy vấn, Xử lý Vấn đề N+1 & Giao dịch Dữ liệu", 300, "Query Optimization, Fixing N+1 Queries & Database Transactions"),
    "PY07": LessonCatalogEntry("PY07", "python", "Lập trình Bất đồng bộ với Asyncio, Tasks & Event Loop", 270, "Asynchronous Programming with Asyncio, Tasks & Event Loop"),
    "PY08": LessonCatalogEntry("PY08", "python", "Bản chất Python GIL, Concurrency & Quản lý Bộ nhớ", 240, "Python GIL Internals, Concurrency & Memory Management"),
    "PY09": LessonCatalogEntry("PY09", "python", "Hệ thống Caching với Redis & Rate Limiting Backend", 240, "Backend Caching with Redis & Rate Limiting"),
    "PY10": LessonCatalogEntry("PY10", "python", "Kiểm thử Tự động Chuyên sâu với Pytest, Mocking & Fixtures", 240, "Automated Backend Testing with Pytest, Mocking & Fixtures"),
    "PY11": LessonCatalogEntry("PY11", "python", "Docker hóa Ứng dụng Backend & Triển khai Production", 240, "Containerizing Backend Services with Docker & Production Deployment"),
    "PY12": LessonCatalogEntry("PY12", "python", "Bảo mật Backend, Logging Tập trung & Đánh giá Mã Nguồn", 270, "Backend Security, Structured Logging & Code Review"),
    # Java Backend v1 (JB01-JB24; JB20 = Messaging, JB21 = Docker/CI)
    "JB01": LessonCatalogEntry("JB01", "java", "Môi trường Java, IDE và Maven", 240, "Java Environment, IDE & Maven Setup"),
    "JB02": LessonCatalogEntry("JB02", "java", "Cú pháp, kiểu dữ liệu và xử lý giá trị", 240, "Syntax, Data Types & Value Semantics"),
    "JB03": LessonCatalogEntry("JB03", "java", "OOP, interface và dữ liệu bất biến", 240, "OOP, Interfaces & Immutable Data"),
    "JB04": LessonCatalogEntry("JB04", "java", "Exception, thời gian và ranh giới dữ liệu", 240, "Exceptions, Time APIs & Data Boundaries"),
    "JB05": LessonCatalogEntry("JB05", "java", "Generics, Collections và equals/hashCode", 240, "Generics, Collections & equals/hashCode Contract"),
    "JB06": LessonCatalogEntry("JB06", "java", "Lambda, Stream và phân tích chi phí", 240, "Lambdas, Streams & Cost Analysis"),
    "JB07": LessonCatalogEntry("JB07", "java", "Đặc tả, bất biến và kiểm thử nền tảng", 240, "Specifications, Invariants & Foundational Testing"),
    "JB08": LessonCatalogEntry("JB08", "java", "Concurrency, virtual thread và JVM tools", 300, "Concurrency, Virtual Threads & JVM Tooling"),
    "JB09": LessonCatalogEntry("JB09", "java", "HTTP và hợp đồng REST API", 240, "HTTP Semantics & REST API Contracts"),
    "JB10": LessonCatalogEntry("JB10", "java", "SQL, truy vấn và quan hệ dữ liệu", 240, "SQL Queries & Relational Modeling"),
    "JB11": LessonCatalogEntry("JB11", "java", "Thiết kế schema, index và tối ưu truy vấn", 240, "Schema Design, Indexing & Query Optimization"),
    "JB12": LessonCatalogEntry("JB12", "java", "Spring Core, Boot và cấu hình", 240, "Spring Core, Spring Boot & Configuration"),
    "JB13": LessonCatalogEntry("JB13", "java", "REST Controller, validation và xử lý lỗi", 240, "REST Controllers, Validation & Error Handling"),
    "JB14": LessonCatalogEntry("JB14", "java", "JDBC, JPA và truy vấn repository", 300, "JDBC, JPA & Repository Queries"),
    "JB15": LessonCatalogEntry("JB15", "java", "Transaction, isolation và tranh chấp dữ liệu", 300, "Transactions, Isolation Levels & Data Contention"),
    "JB16": LessonCatalogEntry("JB16", "java", "Spring Security, session và JWT", 300, "Spring Security, Sessions & JWT Auth"),
    "JB17": LessonCatalogEntry("JB17", "java", "Kiểm thử web, database và tích hợp", 300, "Web, Database & Integration Testing"),
    "JB18": LessonCatalogEntry("JB18", "java", "Gọi dịch vụ ngoài và phục hồi lỗi", 240, "External Service Calls & Resilience"),
    "JB19": LessonCatalogEntry("JB19", "java", "Cache, Redis và tính nhất quán", 240, "Caching, Redis & Cache Consistency"),
    "JB20": LessonCatalogEntry("JB20", "java", "Messaging, scheduler và batch", 360, "Messaging, Schedulers & Batch Processing"),
    "JB21": LessonCatalogEntry("JB21", "java", "Docker, build và CI cho Java", 240, "Docker, Build Packaging & CI for Java"),
    "JB22": LessonCatalogEntry("JB22", "java", "Quan sát hệ thống và kiểm tra hiệu năng", 300, "Observability & Performance Verification"),
    "JB23": LessonCatalogEntry("JB23", "java", "Capstone Java Backend và ôn phỏng vấn", 600, "Java Backend Capstone & Interview Review"),
    "JB24": LessonCatalogEntry("JB24", "java", "Tùy chọn: cloud, microservices và reactive", 360, "Optional: Cloud, Microservices & Reactive Systems"),
}

PYTHON_RUNTIME_SPECIFIC_QUESTION_IDS: frozenset[QuestionId] = frozenset(
    {
        QuestionId("prog.c02.mutable_default_arg.v1"),
        QuestionId("prog.c02.closure_late_binding.v1"),
        QuestionId("prog.bt.gil_multithreading.vi.v1"),
        QuestionId("prog.bt.gil_multithreading.en.v1"),
        QuestionId("prog.bt.is_vs_equals.vi.v1"),
        QuestionId("prog.bt.is_vs_equals.en.v1"),
        QuestionId("prog.bt.generators_yield.vi.v1"),
        QuestionId("prog.bt.generators_yield.en.v1"),
        QuestionId("prog.bt.shallow_vs_deep_copy.vi.v1"),
        QuestionId("prog.bt.shallow_vs_deep_copy.en.v1"),
        QuestionId("prog.bt.legb_nonlocal_global.vi.v1"),
        QuestionId("prog.bt.legb_nonlocal_global.en.v1"),
        QuestionId("prog.bt.context_manager_with.vi.v1"),
        QuestionId("prog.bt.context_manager_with.en.v1"),
        QuestionId("prog.bt.decorators_functools_wraps.vi.v1"),
        QuestionId("prog.bt.decorators_functools_wraps.en.v1"),
        QuestionId("prog.bt.dict_hashability_contract.vi.v1"),
        QuestionId("prog.bt.dict_hashability_contract.en.v1"),
        QuestionId("prog.bt.gc_reference_counting.vi.v1"),
        QuestionId("prog.bt.gc_reference_counting.en.v1"),
        QuestionId("prog.bt.asyncio_blocking_event_loop.vi.v1"),
        QuestionId("prog.bt.asyncio_blocking_event_loop.en.v1"),
        QuestionId("review.bt.asyncio_gather_timeout_leak.vi.v1"),
        QuestionId("review.bt.asyncio_gather_timeout_leak.en.v1"),
        QuestionId("review.bt.mutable_class_attribute_bug.vi.v1"),
        QuestionId("review.bt.mutable_class_attribute_bug.en.v1"),
        QuestionId("review.bt.blocking_requests_in_async_route.vi.v1"),
        QuestionId("review.bt.blocking_requests_in_async_route.en.v1"),
    }
)


JD_TOPIC_SPECS: tuple[JDTopicSpec, ...] = (
    # 1. Python Core, OOP & Typing
    JDTopicSpec(
        topic_id="topic.python.core_oop_typing",
        label_vi="Python cốt lõi, OOP & Type Hints",
        label_en="Core Python, OOP & Type Hints",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"python(?:\s*3(?:\.\d+)?)?|cpython|oop|object[- ]oriented(?:\s+programming)?|"
            r"type\s+hints?|typing|pydantic|dataclass(?:es)?|decorators?|closures?|"
            r"mutable|immutability|legb|scope|clean\s+code|exception\s+handling|"
            r"hướng\s+đối\s+tượng|ngữ\s+nghĩa(?:\s+của)?\s+mã|xử\s+lý\s+ngoại\s+lệ"
        ),
        related_skill_ids=(SkillId("skill.programming.code_semantics"),),
        target_criterion_types=("behavior_explanation", "contract_preservation"),
        question_ids_vi=(
            QuestionId("prog.c02.mutable_default_arg.v1"),
            QuestionId("prog.c02.closure_late_binding.v1"),
            QuestionId("prog.bt.decorators_functools_wraps.vi.v1"),
            QuestionId("prog.bt.dict_hashability_contract.vi.v1"),
            QuestionId("review.bt.mutable_class_attribute_bug.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("prog.bt.decorators_functools_wraps.en.v1"),
            QuestionId("prog.bt.dict_hashability_contract.en.v1"),
            QuestionId("review.bt.mutable_class_attribute_bug.en.v1"),
            QuestionId("prog.bt.is_vs_equals.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.programming.mutable_defaults_and_binding"),),
        python_lesson_ids=("PY01", "PY02", "PY03"),
        default_role_usage=(
            "Viết logic nghiệp vụ Backend rõ ràng, kiểm soát trạng thái đối tượng, tham số mặc định "
            "và xác thực dữ liệu đầu vào bằng Type Hints/Pydantic."
        ),
        default_role_usage_en=(
            "Write clear backend business logic, isolate mutable object state and default parameters, "
            "and validate input boundaries using Type Hints and Pydantic."
        ),
        default_subtopics_to_review=(
            "Tham số mặc định khả biến (mutable default arguments) và cách dùng sentinel None",
            "Cơ chế bắt biến trễ (late binding) trong closure/lambda và quy tắc phạm vi LEGB",
            "Thuộc tính lớp dùng chung so với thuộc tính thực thể và hợp đồng __hash__/__eq__",
            "Xác thực kiểu dữ liệu biên bằng Type Hints và Pydantic model",
        ),
        default_subtopics_to_review_en=(
            "Mutable default arguments in Python functions and safe None sentinel initialization",
            "Late binding in closures/lambdas and LEGB lexical scope lookup rules",
            "Shared class attributes vs per-instance attributes and the __hash__/__eq__ contract",
            "Boundary payload validation using Type Hints and Pydantic models",
        ),
        default_interview_angles=(
            "Giải thích vì sao hai lần gọi hàm liên tiếp lại dùng chung cùng một danh sách hoặc từ điển mặc định.",
            "Phân biệt biến cấp class và biến cấp instance khi thiết kế service hoặc model trong Python.",
        ),
        default_interview_angles_en=(
            "Explain why two consecutive function calls unexpectedly share the same default list or dict.",
            "Distinguish class-level attributes from instance-level state when designing Python services.",
        ),
        default_mini_task="Viết một module xác thực dữ liệu đầu vào bằng Pydantic kèm bộ pytest kiểm tra tính độc lập trạng thái giữa nhiều lần gọi.",
        default_mini_task_en="Build a Pydantic input-validation module with pytest cases verifying state isolation across repeated calls.",
    ),
    # 2. Python Async, Concurrency & GIL
    JDTopicSpec(
        topic_id="topic.python.async_concurrency_gil",
        label_vi="Asyncio, Concurrency & Python GIL",
        label_en="Asyncio, Concurrency & Python GIL",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"asyncio|async\s*/\s*await|async\s+await|event\s+loop|aiohttp|httpx|"
            r"uvicorn|gunicorn|gil|global\s+interpreter\s+lock|multithreading|multiprocessing|"
            r"lập\s+trình\s+bất\s+đồng\s+bộ|đa\s+luồng"
        ),
        related_skill_ids=(
            SkillId("skill.programming.code_semantics"),
            SkillId("skill.engineering.code_review_and_verification"),
        ),
        target_criterion_types=("behavior_explanation", "failure_analysis"),
        question_ids_vi=(
            QuestionId("prog.bt.asyncio_blocking_event_loop.vi.v1"),
            QuestionId("review.bt.asyncio_gather_timeout_leak.vi.v1"),
            QuestionId("review.bt.blocking_requests_in_async_route.vi.v1"),
            QuestionId("prog.bt.gil_multithreading.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("prog.bt.asyncio_blocking_event_loop.en.v1"),
            QuestionId("review.bt.asyncio_gather_timeout_leak.en.v1"),
            QuestionId("review.bt.blocking_requests_in_async_route.en.v1"),
            QuestionId("prog.bt.gil_multithreading.en.v1"),
        ),
        python_lesson_ids=("PY07", "PY08"),
        java_lesson_ids=("JB08",),
        default_role_usage=(
            "Xử lý đồng thời nhiều kết nối I/O mạng và truy vấn dịch vụ ngoài mà không làm nghẽn vòng lặp sự kiện (event loop)."
        ),
        default_role_usage_en=(
            "Handle concurrent network I/O and upstream service calls without blocking the asyncio event loop."
        ),
        default_subtopics_to_review=(
            "Tác động của lệnh đồng bộ (time.sleep, requests đồng bộ) làm nghẽn toàn bộ asyncio event loop",
            "Quản lý timeout và hủy tác vụ con an toàn khi dùng asyncio.gather hoặc TaskGroup",
            "Sự khác biệt giữa tác vụ I/O-bound và CPU-bound dưới cơ chế Python GIL",
        ),
        default_subtopics_to_review_en=(
            "How synchronous calls (time.sleep, blocking requests) stall the entire asyncio event loop",
            "Safe timeout propagation and child task cancellation with asyncio.gather or TaskGroup",
            "I/O-bound vs CPU-bound workloads under the CPython Global Interpreter Lock (GIL)",
        ),
        default_interview_angles=(
            "Chuyện gì xảy ra với độ trễ p99 của toàn server FastAPI nếu gọi thư viện requests đồng bộ bên trong hàm async def?",
            "Khi một nhánh trong asyncio.gather ném ngoại lệ hoặc quá hạn timeout, các tác vụ còn lại rò rỉ tài nguyên thế nào?",
        ),
        default_interview_angles_en=(
            "What happens to server-wide p99 latency in FastAPI if a synchronous requests call runs inside an async def route?",
            "When one branch in asyncio.gather raises an exception or times out, how can sibling tasks leak resources?",
        ),
        default_mini_task="Chuyển một route gọi 3 API tuần tự sang httpx.AsyncClient có giới hạn timeout và hủy task sạch khi lỗi.",
        default_mini_task_en="Refactor a sequential 3-call endpoint to httpx.AsyncClient with bounded timeouts and clean task cancellation.",
    ),
    # 3. Python Memory, Generators & Streaming
    JDTopicSpec(
        topic_id="topic.python.memory_streaming",
        label_vi="Quản lý bộ nhớ, Generators & Xử lý luồng dữ liệu lớn",
        label_en="Memory Management, Generators & Streaming I/O",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"generators?|yield|iterators?|context\s+managers?|garbage\s+collection|"
            r"reference\s+counting|memory\s+leak|streaming(?:\s+data|\s+api|\s+files?)?|"
            r"quản\s+lý\s+bộ\s+nhớ|rò\s+rỉ\s+bộ\s+nhớ"
        ),
        related_skill_ids=(
            SkillId("skill.programming.code_semantics"),
            SkillId("skill.engineering.code_review_and_verification"),
        ),
        target_criterion_types=("behavior_explanation", "failure_analysis", "contract_preservation"),
        question_ids_vi=(
            QuestionId("prog.bt.generators_yield.vi.v1"),
            QuestionId("prog.bt.gc_reference_counting.vi.v1"),
            QuestionId("prog.bt.context_manager_with.vi.v1"),
            QuestionId("review.bt.unbounded_in_memory_read.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("prog.bt.generators_yield.en.v1"),
            QuestionId("prog.bt.gc_reference_counting.en.v1"),
            QuestionId("prog.bt.context_manager_with.en.v1"),
            QuestionId("review.bt.unbounded_in_memory_read.en.v1"),
        ),
        python_lesson_ids=("PY02", "PY08"),
        java_lesson_ids=("JB04", "JB06"),
        default_role_usage=(
            "Đọc/xuất tệp báo cáo lớn hoặc luồng bản ghi DB theo từng lô nhỏ với bộ nhớ hằng số O(1), tránh tràn RAM (OOM)."
        ),
        default_role_usage_en=(
            "Stream large export files or batched database cursors in bounded O(1) memory without triggering OOM kills."
        ),
        default_subtopics_to_review=(
            "Cơ chế tạm dừng trạng thái của generator (yield) so với nạp toàn bộ danh sách vào RAM",
            "Đếm tham chiếu (reference counting) kết hợp bộ thu gom chu trình tham chiếu vòng trong CPython",
            "Bảo đảm giải phóng kết nối/tệp bằng giao thức context manager (__enter__/__exit__) ngay cả khi có ngoại lệ",
        ),
        default_subtopics_to_review_en=(
            "Lazy state suspension with generators (yield) vs materializing full lists in RAM",
            "Reference counting paired with cyclic garbage collection in CPython",
            "Deterministic file and socket cleanup via context managers (__enter__/__exit__) on exceptions",
        ),
        default_interview_angles=(
            "Làm sao xử lý tệp log hoặc CSV nặng 10GB trên container chỉ cấp 512MB RAM mà không bị OOMKilled?",
        ),
        default_interview_angles_en=(
            "How would you process a 10 GB CSV or log stream inside a container capped at 512 MB RAM without OOMKilled?",
        ),
    ),
    # 4. Java Core, JVM, OOP & Collections
    JDTopicSpec(
        topic_id="topic.java.jvm_oop_collections",
        label_vi="Java Core, OOP, Collections & JVM Concurrency",
        label_en="Java Core, OOP, Collections & JVM Concurrency",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"java(?!\s*script|-script)|jdk|jvm|java\s+collections?|generics|stream\s+api|"
            r"equals\s*/\s*hashcode|completablefuture|virtual\s+threads?|maven|gradle"
        ),
        related_skill_ids=(
            SkillId("skill.programming.code_semantics"),
            SkillId("skill.algorithms.correctness_and_complexity"),
        ),
        target_criterion_types=("behavior_explanation", "correctness_argument", "complexity_analysis"),
        question_ids_vi=(
            QuestionId("algo.bt.two_sum_hash_map.vi.v1"),
            QuestionId("algo.bt.lru_cache_ordered_dict.vi.v1"),
            QuestionId("review.bt.float_money_precision_bug.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("algo.bt.two_sum_hash_map.en.v1"),
            QuestionId("algo.bt.lru_cache_ordered_dict.en.v1"),
            QuestionId("review.bt.float_money_precision_bug.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.algorithms.loop_invariant_and_bounds"),),
        java_lesson_ids=("JB01", "JB02", "JB03", "JB05", "JB06", "JB08"),
        default_role_usage=(
            "Xây dựng tầng dịch vụ Java Backend vững chắc về kiểu dữ liệu, cấu trúc tập hợp (Collections) và an toàn luồng trên JVM."
        ),
        default_role_usage_en=(
            "Build reliable Java backend services with sound type modeling, JVM Collections usage, and thread-safe state handling."
        ),
        default_subtopics_to_review=(
            "Hợp đồng bất biến giữa equals() và hashCode() khi dùng đối tượng làm khóa trong HashMap/HashSet",
            "Độ phức tạp thao tác của ArrayList, LinkedList, HashMap, TreeMap và ConcurrentHashMap",
            "Xử lý số tiền chính xác bằng BigDecimal thay vì double/float và kiểm soát ngoại lệ checked/unchecked",
        ),
        default_subtopics_to_review_en=(
            "The equals() and hashCode() invariant when using custom objects as HashMap or HashSet keys",
            "Lookup and mutation complexity across ArrayList, LinkedList, HashMap, TreeMap, and ConcurrentHashMap",
            "Exact monetary arithmetic with BigDecimal instead of float/double and checked vs unchecked exceptions",
        ),
        default_interview_angles=(
            "Điều gì xảy ra nếu sửa đổi trường tham gia tính hashCode() của một object sau khi đã đưa vào HashMap?",
            "Vì sao tính toán tiền tệ trong hệ thống tài chính bắt buộc dùng BigDecimal thay cho kiểu dấu phẩy động?",
        ),
        default_interview_angles_en=(
            "What happens if you mutate a field used in hashCode() after inserting an object as a HashMap key?",
            "Why must financial calculations use BigDecimal rather than binary floating-point types?",
        ),
    ),
    # 5. Spring Boot, Spring MVC & JPA / Hibernate
    JDTopicSpec(
        topic_id="topic.java.spring_boot_jpa",
        label_vi="Spring Boot, Spring MVC & JPA / Hibernate",
        label_en="Spring Boot, Spring MVC & JPA / Hibernate",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"spring\s+boot|spring\s+framework|spring\s+mvc|spring\s+data|spring\s+cloud|"
            r"jpa|hibernate|jdbc|dependency\s+injection|inversion\s+of\s+control"
        ),
        related_skill_ids=(
            SkillId("skill.backend.data_consistency"),
            SkillId("skill.engineering.code_review_and_verification"),
        ),
        target_criterion_types=("failure_analysis", "invariant_preservation", "contract_preservation"),
        question_ids_vi=(
            QuestionId("case.bt.n_plus_one_orm_query.vi.v1"),
            QuestionId("case.bt.db_connection_pool_exhaustion.vi.v1"),
            QuestionId("case.bt.optimistic_vs_pessimistic_lock.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("case.bt.n_plus_one_orm_query.en.v1"),
            QuestionId("case.bt.db_connection_pool_exhaustion.en.v1"),
            QuestionId("case.bt.optimistic_vs_pessimistic_lock.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.backend.atomic_transaction_locking"),),
        java_lesson_ids=("JB12", "JB13", "JB14", "JB15"),
        default_role_usage=(
            "Phát triển REST service với Spring Boot, quản lý vòng đời Bean, truy cập CSDL qua JPA/Hibernate và giữ ranh giới @Transactional."
        ),
        default_role_usage_en=(
            "Develop Spring Boot REST services, manage Bean lifecycles, query relational stores via JPA/Hibernate, and enforce @Transactional boundaries."
        ),
        default_subtopics_to_review=(
            "Vòng đời Persistence Context, lỗi LazyInitializationException và bài toán truy vấn N+1 trong JPA/Hibernate",
            "Ranh giới proxy của @Transactional (lỗi tự gọi nội bộ self-invocation và rollback trên RuntimeException)",
            "Cấu hình HikariCP connection pool và tránh giữ kết nối DB mở trong lúc gọi HTTP sang dịch vụ ngoài",
        ),
        default_subtopics_to_review_en=(
            "JPA Persistence Context lifecycle, LazyInitializationException, and eliminating N+1 queries in Hibernate",
            "Spring @Transactional proxy boundaries (same-class self-invocation pitfalls and rollback rules)",
            "Sizing HikariCP connection pools and avoiding open DB transactions across slow outbound HTTP calls",
        ),
        default_interview_angles=(
            "Khi nào @Transactional trong Spring không tự động rollback dù phương thức ném ngoại lệ hoặc được gọi từ cùng một class?",
        ),
        default_interview_angles_en=(
            "When does Spring @Transactional fail to roll back despite an exception or an internal method call within the same class?",
        ),
    ),
    # 6. Polyglot Backend Runtime (C#, Golang, Node.js)
    JDTopicSpec(
        topic_id="topic.backend.polyglot_runtime",
        label_vi="Ngôn ngữ Backend (C#, Golang, Node.js) & Tư duy hệ thống chuyển giao",
        label_en="Backend Languages (C#, Go, Node.js) & Transferable Fundamentals",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=re.compile(
            rf"{_LB}(?:c#|asp\.net|\.net(?:\s+core|\s+\d+)?|dotnet|golang|node\.?js|nestjs|express\.?js|"
            rf"(?-i:Go)(?=\s*(?:,|/|\+|&|\)|backend|developer|engineer|lang|programming|service|api))){_RB}",
            flags=re.IGNORECASE,
        ),
        related_skill_ids=(
            SkillId("skill.programming.code_semantics"),
            SkillId("skill.backend.data_consistency"),
        ),
        target_criterion_types=("behavior_explanation", "contract_preservation", "invariant_preservation"),
        question_ids_vi=(
            QuestionId("case.c03.inventory_race.v1"),
            QuestionId("review.c05.sql_query_parameterization.v1"),
            QuestionId("algo.c04.bisect_left_bounds.v1"),
        ),
        question_ids_en=(
            QuestionId("case.bt.idempotent_payment_webhook.en.v1"),
            QuestionId("algo.bt.two_sum_hash_map.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.engineering.contract_and_security_review"),),
        python_lesson_ids=("PY04", "PY06"),
        java_lesson_ids=("JB09", "JB15"),
        default_role_usage=(
            "Áp dụng kiến thức nền tảng Backend chuyển giao được (hợp đồng API, giao dịch SQL, xử lý đồng thời và kiểm chứng mã) cho môi trường đa ngôn ngữ."
        ),
        default_role_usage_en=(
            "Apply transferable backend engineering fundamentals (API contracts, SQL transactions, concurrency control, and code verification) across polyglot runtimes."
        ),
        default_subtopics_to_review=(
            "Thiết kế hợp đồng đầu vào/đầu ra rõ ràng và xử lý lỗi nhất quán giữa các tầng Controller, Service, Repository",
            "Quản lý bất đồng bộ, giới hạn tài nguyên kết nối và tính nguyên tử dữ liệu độc lập với ngôn ngữ",
        ),
        default_subtopics_to_review_en=(
            "Explicit input/output contracts and consistent error boundaries across Controller, Service, and Repository layers",
            "Language-agnostic concurrency control, connection resource limits, and atomic database updates",
        ),
        default_interview_angles=(
            "Trình bày cách bạn giữ tính nhất quán dữ liệu và kiểm thử các ca biên khi nhiều yêu cầu chạy đồng thời.",
        ),
        default_interview_angles_en=(
            "Explain how you preserve data invariants and test boundary cases when concurrent requests mutate shared state.",
        ),
    ),
    # 7. RESTful API, FastAPI & Pagination
    JDTopicSpec(
        topic_id="topic.api.rest_fastapi_pagination",
        label_vi="Thiết kế RESTful API, FastAPI & Phân trang dữ liệu",
        label_en="RESTful APIs, FastAPI & Pagination",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"rest(?:ful)?\s+apis?|restful\s+services?|web\s+apis?|http\s+apis?|"
            r"fastapi|django(?:\s+rest(?:\s+framework)?)?|drf|flask|openapi|swagger|"
            r"pagination|cursor\s+pagination|offset\s+pagination|api\s+gateway|"
            r"thiết\s+kế\s+api|phân\s+trang"
        ),
        related_skill_ids=(
            SkillId("skill.programming.code_semantics"),
            SkillId("skill.backend.data_consistency"),
            SkillId("skill.engineering.code_review_and_verification"),
        ),
        target_criterion_types=("contract_preservation", "failure_analysis", "invariant_preservation"),
        question_ids_vi=(
            QuestionId("case.bt.cursor_vs_offset_pagination.vi.v1"),
            QuestionId("case.bt.rate_limiter_api_gateway.vi.v1"),
            QuestionId("case.bt.url_shortener_collision.vi.v1"),
            QuestionId("review.bt.blocking_requests_in_async_route.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("case.bt.cursor_vs_offset_pagination.en.v1"),
            QuestionId("case.bt.rate_limiter_api_gateway.en.v1"),
            QuestionId("case.bt.url_shortener_collision.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.engineering.contract_and_security_review"),),
        python_lesson_ids=("PY03", "PY04"),
        java_lesson_ids=("JB09", "JB13"),
        default_role_usage=(
            "Thiết kế hợp đồng HTTP/REST rõ nghĩa, chuẩn hóa mã lỗi, xác thực payload và phân trang hiệu quả trên tập dữ liệu lớn."
        ),
        default_role_usage_en=(
            "Design clear HTTP/REST contracts, standardize error responses, validate payloads, and paginate large datasets efficiently."
        ),
        default_subtopics_to_review=(
            "Ngữ nghĩa phương thức HTTP, mã trạng thái (400, 401, 403, 404, 409, 422, 429) và tính idempotent của PUT/DELETE",
            "So sánh phân trang Offset/Limit (chậm ở trang sâu, lệch dòng khi chèn mới) với Cursor/Keyset Pagination",
            "Tách biệt DTO/Schema ở ranh giới API với mô hình lưu trữ bên dưới và chống lộ thông tin lỗi nội bộ",
        ),
        default_subtopics_to_review_en=(
            "HTTP method semantics, status codes (400, 401, 403, 404, 409, 422, 429), and idempotency of PUT/DELETE",
            "Offset/Limit pagination pitfalls (deep-page scan cost and row drift) vs Cursor/Keyset pagination",
            "Decoupling API DTO schemas from persistence models without leaking internal stack traces",
        ),
        default_interview_angles=(
            "Vì sao truy vấn OFFSET 100000 LIMIT 20 chậm dần trên bảng triệu dòng và thiết kế keyset pagination cần index thế nào?",
        ),
        default_interview_angles_en=(
            "Why does OFFSET 100000 LIMIT 20 degrade on million-row tables, and what composite index supports keyset pagination?",
        ),
        default_mini_task="Thiết kế endpoint danh sách đơn hàng dùng cursor pagination theo (created_at, id) và viết test kiểm chứng không lặp/sót bản ghi khi có đơn mới.",
        default_mini_task_en="Implement an orders listing endpoint with (created_at, id) cursor pagination and tests proving zero duplicate or skipped rows under concurrent inserts.",
    ),
    # 8. Relational SQL, Schema & Indexing
    JDTopicSpec(
        topic_id="topic.db.sql_schema_indexing",
        label_vi="Cơ sở dữ liệu quan hệ (PostgreSQL/MySQL), Schema & Indexing",
        label_en="Relational Databases (PostgreSQL/MySQL), Schema & Indexing",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"postgresql|postgres|mysql|mariadb|sql\s+server|sqlite|sql|rdbms|"
            r"relational\s+databases?|database\s+design|schema\s+design|indexing|indexes|"
            r"b(?:\+\s*|-|\+-|\s+)?trees?(?:\s+index(?:es|ing)?)?|composite\s+index|"
            r"explain\s+analyze|explain\s+plan|"
            r"explain(?!(?:\s+(?:how|why|what|when|where|whether|the|your|our|their|complex|technical|design|system|ideas?|concepts?|decisions?|solutions?|trade[- ]offs?)\b))|"
            r"alembic|flyway|liquibase|migrations?|"
            r"cơ\s+sở\s+dữ\s+liệu|thiết\s+kế\s+csdl|đánh\s+chỉ\s+mục"
        ),
        related_skill_ids=(
            SkillId("skill.backend.data_consistency"),
            SkillId("skill.engineering.code_review_and_verification"),
        ),
        target_criterion_types=("invariant_preservation", "failure_analysis"),
        question_ids_vi=(
            QuestionId("case.bt.cursor_vs_offset_pagination.vi.v1"),
            QuestionId("case.bt.url_shortener_collision.vi.v1"),
            QuestionId("review.c05.sql_query_parameterization.v1"),
        ),
        question_ids_en=(
            QuestionId("case.bt.cursor_vs_offset_pagination.en.v1"),
            QuestionId("case.bt.url_shortener_collision.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.backend.atomic_transaction_locking"),),
        python_lesson_ids=("PY05", "PY06"),
        java_lesson_ids=("JB10", "JB11"),
        default_role_usage=(
            "Thiết kế bảng quan hệ, ràng buộc toàn vẹn (PK/FK/UNIQUE/CHECK) và chỉ mục B-Tree phục vụ truy vấn nghiệp vụ ổn định."
        ),
        default_role_usage_en=(
            "Design normalized relational schemas, enforce integrity constraints (PK/FK/UNIQUE/CHECK), and tune B-Tree indexes using EXPLAIN ANALYZE."
        ),
        default_subtopics_to_review=(
            "Nguyên tắc thứ tự cột ngoài cùng bên trái (leftmost prefix) trong Composite B-Tree Index",
            "Bảo vệ bất biến dữ liệu ở tầng CSDL bằng UNIQUE constraint kết hợp xử lý xung đột khi ghi đồng thời",
            "Đọc kế hoạch thực thi truy vấn (EXPLAIN ANALYZE: Seq Scan so với Index Scan) và tham số hóa câu lệnh SQL",
        ),
        default_subtopics_to_review_en=(
            "Leftmost-prefix rule and column selectivity in composite B-Tree indexes",
            "Enforcing data invariants at the database layer with UNIQUE/CHECK constraints under concurrent writes",
            "Reading query execution plans (EXPLAIN ANALYZE: Seq Scan vs Index Scan) and parameterizing SQL queries",
        ),
        default_interview_angles=(
            "Index ghép trên (status, created_at) có tăng tốc được truy vấn chỉ lọc theo created_at không? Giải thích vì sao.",
        ),
        default_interview_angles_en=(
            "Does a composite B-Tree index on (status, created_at) speed up a query filtering only by created_at? Why or why not?",
        ),
    ),
    # 9. DB Transactions, Concurrency & Locking
    JDTopicSpec(
        topic_id="topic.db.transactions_concurrency_locks",
        label_vi="Giao dịch ACID, Khóa dòng (Locking) & Xử lý tranh chấp dữ liệu",
        label_en="ACID Transactions, Row Locking & Concurrency Control",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"transactions?|acid|mvcc|isolation\s+levels?|read\s+committed|"
            r"repeatable\s+read|serializable|row[- ]level\s+locks?|select\s+for\s+update|"
            r"for\s+update|optimistic\s+lock(?:ing)?|pessimistic\s+lock(?:ing)?|"
            r"deadlocks?|race\s+conditions?|concurrency|data\s+consistency|rollback|"
            r"giao\s+dịch|nhất\s+quán\s+dữ\s+liệu|khóa\s+dữ\s+liệu|khóa\s+dòng|"
            r"tranh\s+chấp(?:\s+dữ\s+liệu)?|tồn\s+kho"
        ),
        related_skill_ids=(SkillId("skill.backend.data_consistency"),),
        target_criterion_types=("failure_analysis", "invariant_preservation", "test_design"),
        question_ids_vi=(
            QuestionId("case.c03.inventory_race.v1"),
            QuestionId("case.c03.transfer_deadlock.v1"),
            QuestionId("case.bt.optimistic_vs_pessimistic_lock.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("case.bt.optimistic_vs_pessimistic_lock.en.v1"),
        ),
        exercise_ids=(
            ExerciseId("exercise.backend.atomic_transaction_locking"),
            ExerciseId("exercise.backend.rollback_invariant_test"),
        ),
        python_lesson_ids=("PY06",),
        java_lesson_ids=("JB15",),
        default_role_usage=(
            "Bảo vệ tính toàn vẹn số dư, tồn kho và trạng thái đơn hàng khi nhiều request cập nhật cùng bản ghi đồng thời."
        ),
        default_role_usage_en=(
            "Protect wallet balances, inventory counts, and order state invariants when concurrent requests update shared rows."
        ),
        default_subtopics_to_review=(
            "Lỗi Lost Update do mẫu đọc-kiểm-tra-ghi (check-then-act) dưới mức cô lập Read Committed mặc định",
            "Khi nào chọn cập nhật nguyên tử có điều kiện (WHERE stock >= qty), Pessimistic Lock (SELECT FOR UPDATE) hay Optimistic Lock (cột version)",
            "Nguyên nhân vòng chờ Deadlock khi khóa nhiều bản ghi ngược chiều và cách phòng tránh bằng thứ tự khóa cố định",
        ),
        default_subtopics_to_review_en=(
            "Lost updates caused by check-then-act logic under the default Read Committed isolation level",
            "Choosing between conditional atomic updates (WHERE stock >= qty), pessimistic locking (SELECT FOR UPDATE), and optimistic version checks",
            "Deadlock cycles when locking multiple rows in opposite order and preventing them via canonical lock ordering",
        ),
        default_interview_angles=(
            "Hai người dùng cùng bấm mua món hàng cuối cùng một lúc: tại sao kiểm tra if stock > 0 trong code vẫn làm âm kho?",
            "Làm sao thiết kế giao dịch chuyển tiền giữa hai ví A và B để không bao giờ xảy ra deadlock khi A chuyển cho B đồng thời B chuyển cho A?",
        ),
        default_interview_angles_en=(
            "Two buyers click purchase on the last item simultaneously: why can checking if stock > 0 in application code still drive stock negative?",
            "How do you lock wallets A and B during concurrent A-to-B and B-to-A transfers so deadlocks cannot occur?",
        ),
        default_mini_task="Viết bài kiểm thử dùng hai kết nối DB song song cùng trừ tồn kho stock=1 và xác nhận đúng 1 giao dịch thành công.",
        default_mini_task_en="Write a concurrency test opening two parallel DB connections against stock=1 and assert that exactly one deduction succeeds.",
    ),
    # 10. ORM, N+1 Query Performance & Connection Pooling
    JDTopicSpec(
        topic_id="topic.db.orm_query_perf_pooling",
        label_vi="ORM (SQLAlchemy/Hibernate), Lỗi truy vấn N+1 & Connection Pool",
        label_en="ORM, N+1 Query Optimization & Connection Pooling",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"orm|sqlalchemy|n\+1|query\s+optimization|query\s+performance|"
            r"connection\s+pool(?:ing)?|pgbouncer|hikaricp|"
            r"tối\s+ưu\s+truy\s+vấn|hiệu\s+năng\s+truy\s+vấn"
        ),
        related_skill_ids=(
            SkillId("skill.backend.data_consistency"),
            SkillId("skill.engineering.code_review_and_verification"),
        ),
        target_criterion_types=("failure_analysis", "invariant_preservation", "contract_preservation"),
        question_ids_vi=(
            QuestionId("case.bt.n_plus_one_orm_query.vi.v1"),
            QuestionId("review.bt.n_plus_one_loop_query.vi.v1"),
            QuestionId("case.bt.db_connection_pool_exhaustion.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("case.bt.n_plus_one_orm_query.en.v1"),
            QuestionId("review.bt.n_plus_one_loop_query.en.v1"),
            QuestionId("case.bt.db_connection_pool_exhaustion.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.backend.atomic_transaction_locking"),),
        python_lesson_ids=("PY05", "PY06"),
        java_lesson_ids=("JB11", "JB14"),
        default_role_usage=(
            "Ánh xạ dữ liệu qua ORM hiệu quả, triệt tiêu truy vấn N+1 trên danh sách lớn và quản lý vòng đời kết nối CSDL dưới tải cao."
        ),
        default_role_usage_en=(
            "Map relational data cleanly through ORMs, eliminate N+1 query amplification on list endpoints, and manage DB connection pool lifecycles under load."
        ),
        default_subtopics_to_review=(
            "Nhận diện lỗi N+1 query do lazy loading trong vòng lặp và cách sửa bằng selectinload/joinedload hoặc JOIN batch",
            "Cơ chế cạn kiệt Connection Pool (TimeoutError) khi giữ session DB mở trong lúc chờ gọi API bên thứ ba chậm",
            "Giới hạn kích thước pool_size, max_overflow và pool_timeout phù hợp với giới hạn kết nối của PostgreSQL",
        ),
        default_subtopics_to_review_en=(
            "Spotting N+1 queries triggered by lazy-loaded relationships inside loops and fixing them with eager loading or batched JOINs",
            "Connection pool exhaustion caused by holding DB sessions open while awaiting slow third-party HTTP calls",
            "Tuning pool_size, max_overflow, and pool_timeout within PostgreSQL max_connections budgets",
        ),
        default_interview_angles=(
            "Endpoint trả danh sách 100 đơn hàng kèm chi tiết mặt hàng bỗng phát sinh 101 câu SELECT: bạn phát hiện và khắc phục thế nào?",
        ),
        default_interview_angles_en=(
            "An endpoint returning 100 orders with line items suddenly executes 101 SELECT statements: how do you diagnose and fix it?",
        ),
    ),
    # 11. Redis, Caching & Rate Limiting
    JDTopicSpec(
        topic_id="topic.caching.redis_rate_limiting",
        label_vi="Redis, Chiến lược Caching & Giới hạn tần suất (Rate Limiting)",
        label_en="Redis, Caching Strategies & Rate Limiting",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"redis|memcached|caching|cache(?:-aside|\s+invalidation)?|ttl|"
            r"rate\s*[- ]?limit(?:er|ing)?|token\s+bucket|sliding\s+window\s+rate|lru\s+cache|"
            r"bộ\s+nhớ\s+đệm|giới\s+hạn\s+tần\s+suất"
        ),
        related_skill_ids=(
            SkillId("skill.backend.data_consistency"),
            SkillId("skill.algorithms.correctness_and_complexity"),
        ),
        target_criterion_types=("failure_analysis", "invariant_preservation", "complexity_analysis"),
        question_ids_vi=(
            QuestionId("case.bt.cache_aside_invalidation.vi.v1"),
            QuestionId("case.bt.rate_limiter_api_gateway.vi.v1"),
            QuestionId("algo.bt.lru_cache_ordered_dict.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("case.bt.cache_aside_invalidation.en.v1"),
            QuestionId("case.bt.rate_limiter_api_gateway.en.v1"),
            QuestionId("algo.bt.lru_cache_ordered_dict.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.backend.atomic_transaction_locking"),),
        python_lesson_ids=("PY09",),
        java_lesson_ids=("JB19",),
        default_role_usage=(
            "Giảm tải đọc cho CSDL chính bằng bộ nhớ đệm Redis và bảo vệ các endpoint quan trọng bằng bộ giới hạn tần suất đa tiến trình."
        ),
        default_role_usage_en=(
            "Offload read traffic from the primary database with Redis caching and protect critical endpoints with distributed rate limiters."
        ),
        default_subtopics_to_review=(
            "Mô hình Cache-Aside và tranh chấp gây dữ liệu cũ (stale cache) giữa luồng cập nhật DB và luồng nạp lại cache",
            "Hiện tượng Cache Stampede (Thundering Herd) khi khóa nóng hết hạn đồng loạt và cách thêm TTL jitter hoặc khóa nạp đơn",
            "Thiết kế Rate Limiter nguyên tử trên Redis (Fixed/Sliding Window, Token Bucket) và phương án dự phòng khi Redis mất kết nối",
        ),
        default_subtopics_to_review_en=(
            "Cache-Aside read/write flows and race conditions causing stale cache entries during concurrent DB updates",
            "Cache stampede (thundering herd) when hot keys expire simultaneously, mitigated via TTL jitter or single-flight locks",
            "Atomic Redis rate limiters (Fixed/Sliding Window, Token Bucket) and fail-open vs fail-closed fallback policies",
        ),
        default_interview_angles=(
            "Tại sao xóa cache trước khi commit DB lại dễ sinh dữ liệu cũ hơn xóa cache sau khi commit, và xử lý sao nếu bước xóa cache lỗi mạng?",
            "Làm sao tránh lỗi race condition khi hai request cùng kiểm tra và tăng bộ đếm Rate Limiter trên nhiều instance API?",
        ),
        default_interview_angles_en=(
            "Why is deleting cache before DB commit more prone to stale reads than invalidating after commit, and how do you handle cache-delete network failures?",
            "How do you prevent race conditions when concurrent requests check and increment a rate-limit counter across multiple API instances?",
        ),
        default_mini_task="Cài đặt luồng đọc Cache-Aside có TTL ngẫu nhiên (jitter) và xóa khóa sau khi giao dịch DB commit thành công.",
        default_mini_task_en="Implement a Cache-Aside read helper with randomized TTL jitter and post-commit cache invalidation.",
    ),
    # 12. Messaging, Queues, Webhooks, Idempotency & Outbox
    JDTopicSpec(
        topic_id="topic.messaging.queues_webhooks_outbox",
        label_vi="Message Queue (Kafka/RabbitMQ), Webhook, Idempotency & Outbox",
        label_en="Message Queues (Kafka/RabbitMQ), Webhooks, Idempotency & Outbox",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"kafka|rabbitmq|celery|message\s+queues?|message\s+brokers?|sqs|pub/sub|"
            r"event[- ]driven|background\s+jobs?|worker\s+queues?|webhooks?|"
            r"idempoten(?:t|cy)|idempotency\s+key|outbox(?:\s+pattern)?|dead[- ]letter\s+queue|dlq|"
            r"hàng\s+đợi(?:\s+tin\s+nhắn)?|đối\s+soát\s+thanh\s+toán"
        ),
        related_skill_ids=(SkillId("skill.backend.data_consistency"),),
        target_criterion_types=("failure_analysis", "invariant_preservation"),
        question_ids_vi=(
            QuestionId("case.bt.idempotent_payment_webhook.vi.v1"),
            QuestionId("case.bt.outbox_pattern_consistency.vi.v1"),
            QuestionId("case.bt.async_job_queue_retry.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("case.bt.idempotent_payment_webhook.en.v1"),
            QuestionId("case.bt.outbox_pattern_consistency.en.v1"),
            QuestionId("case.bt.async_job_queue_retry.en.v1"),
        ),
        exercise_ids=(
            ExerciseId("exercise.backend.atomic_transaction_locking"),
            ExerciseId("exercise.backend.rollback_invariant_test"),
        ),
        python_lesson_ids=("PY07",),
        java_lesson_ids=("JB18", "JB20"),
        default_role_usage=(
            "Xử lý bất đồng bộ các tác vụ nền, nhận thông báo webhook thanh toán chống trùng lặp và đồng bộ sự kiện tin cậy giữa DB với Message Broker."
        ),
        default_role_usage_en=(
            "Process asynchronous background jobs, handle duplicate-safe payment webhooks, and publish domain events reliably between the DB and message brokers."
        ),
        default_subtopics_to_review=(
            "Cơ chế giao nhận At-Least-Once của broker/webhook và cách đảm bảo tính lũy đẳng (Idempotency Key + UNIQUE constraint)",
            "Lỗi ghi kép (Dual-Write) khi vừa commit DB vừa bắn sự kiện Kafka/RabbitMQ và cách khắc phục bằng Transactional Outbox",
            "Chiến lược thử lại có giãn cách mũ (Exponential Backoff + Jitter) và cách cô lập bản tin lỗi sang Dead-Letter Queue (DLQ)",
        ),
        default_subtopics_to_review_en=(
            "At-least-once broker/webhook delivery and enforcing idempotency via Idempotency Keys and DB UNIQUE constraints",
            "Dual-write inconsistencies between DB commits and Kafka/RabbitMQ publishes, solved via the Transactional Outbox pattern",
            "Exponential backoff with jitter for retries and isolating poison messages in a Dead-Letter Queue (DLQ)",
        ),
        default_interview_angles=(
            "Cổng thanh toán gửi lại cùng một webhook thành công 3 lần liên tiếp do timeout mạng: làm sao đảm bảo ví người dùng chỉ được cộng tiền đúng 1 lần?",
            "Nếu lưu đơn hàng vào PostgreSQL thành công nhưng tiến trình sập ngay trước khi gửi message lên Kafka thì khắc phục bằng mô hình nào?",
        ),
        default_interview_angles_en=(
            "A payment gateway retries the same webhook three times after network timeouts: how do you guarantee the user's wallet is credited only once?",
            "If an order commits to PostgreSQL but the worker crashes right before publishing to Kafka, what pattern prevents lost events?",
        ),
    ),
    # 13. Security: Auth, JWT & OWASP
    JDTopicSpec(
        topic_id="topic.security.auth_jwt_owasp",
        label_vi="Bảo mật API, Xác thực JWT/OAuth2 & Phòng chống lỗi OWASP",
        label_en="API Security, JWT/OAuth2 Auth & OWASP Mitigations",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"jwt|json\s+web\s+tokens?|oauth2?|oidc|authentication|authorization|rbac|"
            r"spring\s+security|cors|csrf|owasp|sql\s+injection|sqli|xss|hmac|"
            r"path\s+traversal|security|xác\s+thực|phân\s+quyền|bảo\s+mật|an\s+toàn\s+thông\s+tin"
        ),
        related_skill_ids=(SkillId("skill.engineering.code_review_and_verification"),),
        target_criterion_types=("failure_analysis", "contract_preservation", "test_design"),
        question_ids_vi=(
            QuestionId("review.bt.jwt_none_algorithm_bypass.vi.v1"),
            QuestionId("review.c05.sql_query_parameterization.v1"),
            QuestionId("review.bt.missing_constant_time_hmac.vi.v1"),
            QuestionId("review.bt.path_traversal_file_upload.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("review.bt.jwt_none_algorithm_bypass.en.v1"),
            QuestionId("review.bt.missing_constant_time_hmac.en.v1"),
            QuestionId("review.bt.path_traversal_file_upload.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.engineering.contract_and_security_review"),),
        python_lesson_ids=("PY12",),
        java_lesson_ids=("JB16",),
        default_role_usage=(
            "Bảo vệ API khỏi truy cập trái phép, xác thực chữ ký token/webhook đúng chuẩn và ngăn chặn các lỗ hổng đầu vào phổ biến theo OWASP."
        ),
        default_role_usage_en=(
            "Protect APIs from unauthorized access, verify token and webhook signatures properly, and mitigate OWASP input vulnerabilities."
        ),
        default_subtopics_to_review=(
            "Xác thực JWT an toàn: khóa cứng danh sách thuật toán cho phép (chống alg=none), kiểm tra hạn exp/aud và phân quyền cấp tài nguyên (chống IDOR)",
            "Tham số hóa truy vấn SQL tuyệt đối (Parameterized Queries) thay vì nối chuỗi f-string/format",
            "So sánh chữ ký HMAC theo thời gian hằng số (hmac.compare_digest) và chuẩn hóa đường dẫn chống Path Traversal khi tải tệp",
        ),
        default_subtopics_to_review_en=(
            "Safe JWT verification: allowlisting signing algorithms (blocking alg=none), validating exp/aud claims, and object-level authorization (anti-IDOR)",
            "Strict parameterized SQL queries instead of string interpolation or f-strings",
            "Constant-time HMAC verification (hmac.compare_digest) and canonical path validation against Path Traversal on uploads",
        ),
        default_interview_angles=(
            "Vì sao tin tưởng trường alg trong header của JWT từ client gửi lên lại dẫn tới lỗ hổng giả mạo tài khoản admin?",
        ),
        default_interview_angles_en=(
            "Why does trusting the alg header field from a client-supplied JWT enable forged admin tokens?",
        ),
    ),
    # 14. Automated Testing, Code Review & Edge-Case Verification
    JDTopicSpec(
        topic_id="topic.testing.pytest_verification",
        label_vi="Kiểm thử tự động (Pytest/JUnit), Code Review & Xử lý ca biên",
        label_en="Automated Testing (Pytest/JUnit), Code Review & Edge Cases",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"unit\s+tests?|unit\s+testing|integration\s+tests?|integration\s+testing|"
            r"pytest|unittest|junit|mockito|tdd|test[- ]driven|mocking|code\s+reviews?|"
            r"debugging|edge\s+cases?|verification|automated\s+tests?|static\s+analysis|"
            r"test\s+coverage|kiểm\s+thử|đánh\s+giá\s+mã|review\s+code|ca\s+biên|"
            r"trường\s+hợp\s+biên|gỡ\s+lỗi|kiểm\s+chứng"
        ),
        related_skill_ids=(SkillId("skill.engineering.code_review_and_verification"),),
        target_criterion_types=("test_design", "failure_analysis", "contract_preservation"),
        question_ids_vi=(
            QuestionId("review.c05.binary_search_precheck.v1"),
            QuestionId("review.bt.bare_except_swallowing_errors.vi.v1"),
            QuestionId("review.bt.float_money_precision_bug.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("review.bt.bare_except_swallowing_errors.en.v1"),
            QuestionId("review.bt.float_money_precision_bug.en.v1"),
        ),
        exercise_ids=(
            ExerciseId("exercise.engineering.contract_and_security_review"),
            ExerciseId("exercise.backend.rollback_invariant_test"),
        ),
        python_lesson_ids=("PY10", "PY12"),
        java_lesson_ids=("JB07", "JB17"),
        default_role_usage=(
            "Thiết kế bộ kiểm thử tự động tin cậy, bắt lỗi nuốt ngoại lệ hoặc sai lệch số học khi review code trước khi đưa lên môi trường thật."
        ),
        default_role_usage_en=(
            "Design reliable automated test suites and catch swallowed exceptions, contract drift, or precision bugs during code review before deployment."
        ),
        default_subtopics_to_review=(
            "Tách biệt Unit Test (cô lập phụ thuộc ngoài bằng fixture/mock vừa đủ) và Integration Test trên CSDL kiểm thử thực",
            "Danh sách ca biên bắt buộc khi kiểm chứng mã: đầu vào rỗng, biên 1 phần tử, giá trị trùng lặp, lỗi mạng và rollback giao dịch",
            "Tác hại của khối bare except nuốt lỗi ngầm và sai số biểu diễn nhị phân IEEE 754 trên số tiền float",
        ),
        default_subtopics_to_review_en=(
            "Balancing focused Unit Tests (isolating external I/O with minimal fixtures/mocks) and Integration Tests against real test databases",
            "Essential boundary test matrix: empty inputs, single-element bounds, duplicate values, network timeouts, and transaction rollbacks",
            "Risks of bare except blocks swallowing critical failures and IEEE 754 binary floating-point rounding on money values",
        ),
        default_interview_angles=(
            "Khi review một đoạn code do đồng nghiệp hoặc công cụ AI sinh ra, bạn kiểm tra những điều kiện biên nào trước tiên?",
        ),
        default_interview_angles_en=(
            "When reviewing code written by a teammate or an AI assistant, which boundary conditions and invariants do you verify first?",
        ),
    ),
    # 15. Data Structures, Core Algorithms & Complexity Analysis
    JDTopicSpec(
        topic_id="topic.algorithms.ds_complexity",
        label_vi="Cấu trúc dữ liệu, Thuật toán cốt lõi & Độ phức tạp Big-O",
        label_en="Data Structures, Core Algorithms & Big-O Complexity",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"algorithms?|data\s+structures?|dsa|big[- ]?o|time\s+complexity|"
            r"space\s+complexity|binary\s+search|hash\s*maps?|hash\s*tables?|sorting|"
            r"stacks?|sliding\s+window|two\s+pointers?|merge\s+intervals|dynamic\s+programming|"
            r"thuật\s+toán|cấu\s+trúc\s+dữ\s+liệu|độ\s+phức\s+tạp|tối\s+ưu\s+hiệu\s+năng|"
            r"tìm\s+kiếm\s+nhị\s+phân"
        ),
        related_skill_ids=(SkillId("skill.algorithms.correctness_and_complexity"),),
        target_criterion_types=("correctness_argument", "complexity_analysis", "test_design"),
        question_ids_vi=(
            QuestionId("algo.c04.bisect_left_bounds.v1"),
            QuestionId("algo.c04.balanced_brackets_stack.v1"),
            QuestionId("algo.bt.two_sum_hash_map.vi.v1"),
            QuestionId("algo.bt.sliding_window_longest_substring.vi.v1"),
            QuestionId("algo.bt.merge_intervals_sorting.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("algo.bt.two_sum_hash_map.en.v1"),
            QuestionId("algo.bt.sliding_window_longest_substring.en.v1"),
            QuestionId("algo.bt.merge_intervals_sorting.en.v1"),
            QuestionId("algo.bt.kadane_max_subarray.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.algorithms.loop_invariant_and_bounds"),),
        python_lesson_ids=("PY02",),
        java_lesson_ids=("JB05", "JB06"),
        default_role_usage=(
            "Lựa chọn cấu trúc dữ liệu phù hợp để giữ độ trễ ổn định khi kích thước dữ liệu đầu vào tăng lớn và lập luận chặt chẽ tính đúng đắn."
        ),
        default_role_usage_en=(
            "Select appropriate data structures to keep latency predictable as input sizes scale, backed by rigorous correctness and Big-O reasoning."
        ),
        default_subtopics_to_review=(
            "Đánh đổi thời gian và bộ nhớ phụ khi thay vòng lặp lồng O(n^2) bằng HashMap, Two Pointers hoặc Sliding Window O(n)",
            "Bất biến vòng lặp (loop invariant) và điều kiện dừng không rơi vào lặp vô hạn trong Binary Search",
            "Kiểm tra đầy đủ các trường hợp biên: mảng rỗng, 1 phần tử, mọi phần tử bằng nhau và giá trị nằm ngoài biên",
        ),
        default_subtopics_to_review_en=(
            "Time-space trade-offs when replacing nested O(n^2) scans with HashMaps, Two Pointers, or O(n) Sliding Windows",
            "Loop invariants and termination bounds that prevent off-by-one infinite loops in Binary Search",
            "Systematic edge-case verification: empty arrays, single-element inputs, all-duplicate values, and out-of-range targets",
        ),
        default_interview_angles=(
            "Chứng minh vì sao thuật toán tìm kiếm nhị phân biên trái của bạn luôn dừng và trả đúng vị trí đầu tiên khi mảng có phần tử trùng.",
        ),
        default_interview_angles_en=(
            "Prove why your left-boundary binary search always terminates and returns the first matching index when duplicates exist.",
        ),
    ),
    # 16. Graphs, Trees, Heaps & Topological Ordering
    JDTopicSpec(
        topic_id="topic.algorithms.graphs_trees_heaps",
        label_vi="Đồ thị, Cây tìm kiếm (Tree/Trie), Heap & Sắp xếp Tô-pô",
        label_en="Graphs, Trees/Tries, Heaps & Topological Sort",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"graphs?|(?<!\bb[- +])(?<!\bb\+[- ])(?<!\blsm[- ])(?<!\br[- ])(?<!\bdom[- ])(?<!decision[- ])\btrees?\b|"
            r"binary\s+trees?|bst|bfs|dfs|shortest\s+path|"
            r"topological\s+sort|dag|heaps?|priority\s+queues?|min[- ]heap|max[- ]heap|"
            r"tries?|autocomplete|đồ\s+thị|cây\s+nhị\s+phân|hàng\s+đợi\s+ưu\s+tiên"
        ),
        related_skill_ids=(SkillId("skill.algorithms.correctness_and_complexity"),),
        target_criterion_types=("correctness_argument", "complexity_analysis"),
        question_ids_vi=(
            QuestionId("algo.bt.bfs_shortest_path_grid.vi.v1"),
            QuestionId("algo.bt.topological_sort_kahn.vi.v1"),
            QuestionId("algo.bt.min_heap_top_k_elements.vi.v1"),
            QuestionId("algo.bt.trie_prefix_autocomplete.vi.v1"),
        ),
        question_ids_en=(
            QuestionId("algo.bt.bfs_shortest_path_grid.en.v1"),
            QuestionId("algo.bt.topological_sort_kahn.en.v1"),
            QuestionId("algo.bt.min_heap_top_k_elements.en.v1"),
            QuestionId("algo.bt.trie_prefix_autocomplete.en.v1"),
        ),
        exercise_ids=(ExerciseId("exercise.algorithms.loop_invariant_and_bounds"),),
        python_lesson_ids=("PY02",),
        java_lesson_ids=("JB05",),
        default_role_usage=(
            "Giải quyết các bài toán lập lịch phụ thuộc (DAG), tìm đường đi ngắn nhất, gợi ý tiền tố và truy xuất Top-K phần tử hiệu quả."
        ),
        default_role_usage_en=(
            "Solve dependency scheduling (DAG), shortest-path traversal, prefix autocomplete, and bounded Top-K selection problems efficiently."
        ),
        default_subtopics_to_review=(
            "Thuật toán Kahn (BFS theo bậc vào) để sắp xếp tô-pô và phát hiện chu trình phụ thuộc (cycle detection)",
            "Dùng Min-Heap kích thước K để giữ Top-K phần tử với thời gian O(n log K) thay vì sắp xếp toàn bộ O(n log n)",
            "Đánh dấu đỉnh đã thăm ngay khi đẩy vào hàng đợi BFS để tránh duyệt trùng làm nổ bộ nhớ",
        ),
        default_subtopics_to_review_en=(
            "Kahn's in-degree BFS algorithm for topological ordering and circular-dependency cycle detection",
            "Maintaining a bounded size-K Min-Heap for O(n log K) Top-K queries instead of full O(n log n) sorting",
            "Marking nodes visited upon enqueueing in BFS to prevent duplicate queue growth and memory blowups",
        ),
        default_interview_angles=(
            "Làm sao phát hiện tập tác vụ có phụ thuộc vòng (circular dependency) bằng thuật toán sắp xếp tô-pô?",
        ),
        default_interview_angles_en=(
            "How do you detect circular dependencies in a task graph using topological sort?",
        ),
    ),
    # 17. Docker, Containers & CI/CD Deployment (Roadmap-backed in-scope prep!)
    JDTopicSpec(
        topic_id="topic.devops.docker_ci_deployment",
        label_vi="Docker / Container & CI/CD Triển khai Backend",
        label_en="Docker / Containers & CI/CD Backend Deployment",
        highlight_kind="in_scope",
        coverage_kind="roadmap_and_checklist",
        pattern=_tok(
            r"docker|dockerfile|docker\s+compose|containers?|containerization|"
            r"ci/cd|github\s+actions|gitlab\s+ci|jenkins|continuous\s+integration|"
            r"continuous\s+delivery|continuous\s+deployment|triển\s+khai\s+hệ\s+thống"
        ),
        related_skill_ids=(),
        python_lesson_ids=("PY11",),
        java_lesson_ids=("JB21",),
        default_role_usage=(
            "Đóng gói ứng dụng Backend đồng nhất giữa môi trường phát triển với production và tự động hóa kiểm thử trên pipeline CI/CD."
        ),
        default_role_usage_en=(
            "Package backend services reproducibly across local and production environments and automate test verification in CI/CD pipelines."
        ),
        default_subtopics_to_review=(
            "Viết Dockerfile tối ưu bộ nhớ đệm tầng (layer caching), tách multi-stage build và chạy bằng non-root user",
            "Cấu hình Docker Compose kết nối ứng dụng với PostgreSQL/Redis kèm kiểm tra trạng thái sẵn sàng (healthcheck)",
            "Xử lý tín hiệu dừng êm (SIGTERM graceful shutdown) trên tiến trình Gunicorn/Uvicorn hoặc Spring Boot trong container",
            "Thiết lập pipeline CI tự động chạy linter và kiểm thử trước khi đóng gói image",
        ),
        default_subtopics_to_review_en=(
            "Writing Dockerfiles with effective layer caching, multi-stage builds, and non-root runtime users",
            "Composing backend services with PostgreSQL and Redis using readiness healthchecks in Docker Compose",
            "Handling SIGTERM graceful shutdown cleanly for Gunicorn/Uvicorn or Spring Boot inside containers",
            "Configuring CI pipelines to run linters and automated tests before building release images",
        ),
        default_interview_angles=(
            "Vì sao nên copy tệp khai báo thư viện (pyproject.toml/pom.xml) trước khi copy toàn bộ mã nguồn trong Dockerfile?",
            "Làm sao để container ứng dụng không bị ngắt ngang các request đang xử lý dở khi triển khai bản mới?",
        ),
        default_interview_angles_en=(
            "Why should dependency manifests (pyproject.toml or pom.xml) be copied before full source code in a Dockerfile?",
            "How do you prevent in-flight HTTP requests from dropping abruptly during rolling container deployments?",
        ),
        default_mini_task="Viết Dockerfile multi-stage và docker-compose.yml dựng ứng dụng Backend cùng PostgreSQL có cấu hình healthcheck.",
        default_mini_task_en="Write a multi-stage Dockerfile and docker-compose.yml wiring a backend API to PostgreSQL with healthchecks.",
        legacy_unmatched_label=None,
    ),
    # 18. Logging, Monitoring & Observability
    JDTopicSpec(
        topic_id="topic.observability.logging_monitoring",
        label_vi="Logging tập trung, Monitoring & Quan sát hệ thống",
        label_en="Structured Logging, Monitoring & Observability",
        highlight_kind="in_scope",
        coverage_kind="assessed_in_bank",
        pattern=_tok(
            r"structured\s+logging|logging|monitoring|observability|prometheus|grafana|"
            r"opentelemetry|elk|sentry|datadog|health\s*checks?|metrics|"
            r"giám\s+sát\s+hệ\s+thống|ghi\s+log"
        ),
        related_skill_ids=(SkillId("skill.engineering.code_review_and_verification"),),
        target_criterion_types=("failure_analysis", "contract_preservation"),
        question_ids_vi=(QuestionId("review.bt.bare_except_swallowing_errors.vi.v1"),),
        question_ids_en=(QuestionId("review.bt.bare_except_swallowing_errors.en.v1"),),
        python_lesson_ids=("PY11", "PY12"),
        java_lesson_ids=("JB22",),
        default_role_usage=(
            "Ghi nhận nhật ký có cấu trúc (request_id, độ trễ, mã lỗi) không lộ thông tin nhạy cảm để truy vết sự cố nhanh trên môi trường vận hành."
        ),
        default_role_usage_en=(
            "Emit structured logs (request_id, latency, error codes) without leaking secrets so production incidents can be traced rapidly."
        ),
        default_subtopics_to_review=(
            "Ghi log JSON có gắn mã tương quan (correlation/request ID) và che thông tin nhạy cảm (token, mật khẩu, PII)",
            "Phân biệt cấp độ log (INFO, WARNING, ERROR) và không nuốt ngoại lệ mà thiếu ngữ cảnh truy vết",
            "Theo dõi 3 chỉ số vận hành cốt lõi của API: lưu lượng, tỷ lệ lỗi 5xx và phân vị độ trễ p95/p99",
        ),
        default_subtopics_to_review_en=(
            "Structured JSON logging with correlation/request IDs and strict redaction of tokens, passwords, and PII",
            "Choosing appropriate log levels (INFO, WARNING, ERROR) and never swallowing exceptions without stack context",
            "Monitoring the core RED metrics for APIs: request rate, 5xx error ratio, and p95/p99 latency percentiles",
        ),
        default_interview_angles=(
            "Khi một giao dịch thất bại trên production, những thông tin nào cần có trong log để điều tra nhanh mà vẫn đảm bảo an toàn bảo mật?",
        ),
        default_interview_angles_en=(
            "When a production transaction fails, which fields belong in structured logs for fast root-cause analysis without exposing sensitive data?",
        ),
    ),
    # 19. Git, Linux CLI & Software Engineering Workflow
    JDTopicSpec(
        topic_id="topic.engineering.git_linux_collab",
        label_vi="Git Workflow, Linux CLI & Quy trình kỹ thuật phần mềm",
        label_en="Git Workflow, Linux CLI & Engineering Practices",
        highlight_kind="in_scope",
        coverage_kind="roadmap_and_checklist",
        pattern=_tok(
            r"git|github|gitlab|bitbucket|pull\s+requests?|merge\s+requests?|linux|unix|"
            r"bash|shell\s+script(?:ing)?|solid|clean\s+architecture|design\s+patterns?|"
            r"agile|scrum"
        ),
        related_skill_ids=(),
        python_lesson_ids=("PY01", "PY10"),
        java_lesson_ids=("JB01", "JB21"),
        default_role_usage=(
            "Phối hợp phát triển mã nguồn theo nhánh sạch sẽ, tách commit rõ trách nhiệm và thao tác thành thạo trên môi trường máy chủ Linux."
        ),
        default_role_usage_en=(
            "Collaborate cleanly via disciplined Git branching, atomic commits, and confident Linux CLI troubleshooting."
        ),
        default_subtopics_to_review=(
            "Quy trình phân nhánh Git, xử lý xung đột (merge conflict) và chia nhỏ Pull Request dễ kiểm duyệt",
            "Các lệnh chẩn đoán cơ bản trên Linux (kiểm tra tiến trình, cổng mạng, dung lượng đĩa, đọc luồng log)",
            "Áp dụng nguyên lý tách biệt trách nhiệm (SOLID / MVC-S) vừa đủ, tránh thiết kế thừa phức tạp",
        ),
        default_subtopics_to_review_en=(
            "Git branching workflows, resolving merge conflicts safely, and scoping small reviewable Pull Requests",
            "Core Linux diagnostic commands for inspecting processes, open ports, disk usage, and live log streams",
            "Pragmatic separation of concerns (SOLID / MVC-S) without premature over-engineering",
        ),
        default_interview_angles=(
            "Bạn xử lý thế nào khi nhánh tính năng của mình bị xung đột (conflict) với nhánh chính trước khi tạo Pull Request?",
        ),
        default_interview_angles_en=(
            "How do you safely resolve merge conflicts when your feature branch diverges from main before opening a Pull Request?",
        ),
    ),
    # 20. Out-of-Scope: Kubernetes / Orchestration
    JDTopicSpec(
        topic_id="topic.out_of_scope.kubernetes_orchestration",
        label_vi="Kubernetes / Orchestration",
        label_en="Kubernetes / Container Orchestration",
        highlight_kind="out_of_scope",
        coverage_kind="conceptual_advisory",
        pattern=_tok(r"kubernetes|k8s|helm|eks|gke|aks|istio|service\s+mesh"),
        out_of_scope_note=(
            "Ngân hàng câu hỏi hiện tập trung vào kỹ năng lập trình và kiến trúc Backend cốt lõi (Intern/Fresher), chưa chấm điểm vận hành Kubernetes; "
            "nếu JD ghi là điểm cộng, bạn chỉ cần nắm khái niệm Pod, Deployment, Service và ConfigMap."
        ),
        out_of_scope_note_en=(
            "The current question bank focuses on core Intern/Fresher backend engineering and does not score Kubernetes cluster administration; "
            "if listed as a bonus, review core Pod, Deployment, Service, and ConfigMap concepts."
        ),
        legacy_unmatched_label="Kubernetes / Orchestration",
    ),
    # 21. Out-of-Scope: Cloud Providers (AWS / GCP / Azure)
    JDTopicSpec(
        topic_id="topic.out_of_scope.cloud_aws_gcp_azure",
        label_vi="Cloud (AWS / GCP / Azure)",
        label_en="Cloud Platforms (AWS / GCP / Azure)",
        highlight_kind="out_of_scope",
        coverage_kind="conceptual_advisory",
        pattern=_tok(
            r"aws|amazon\s+web\s+services|ec2|s3|rds|lambda|gcp|google\s+cloud|"
            r"azure|terraform|ansible|serverless"
        ),
        out_of_scope_note=(
            "Các dịch vụ hạ tầng đám mây theo nhà cung cấp nằm ngoài phạm vi chấm điểm của bộ câu hỏi hiện tại; "
            "hệ thống không tự suy diễn mức độ sẵn sàng từ điểm câu hỏi ngôn ngữ hay SQL."
        ),
        out_of_scope_note_en=(
            "Vendor-specific cloud infrastructure services lie outside the current rubric-scored bank; "
            "readiness is never inferred from language or SQL question scores."
        ),
        legacy_unmatched_label="Cloud (AWS / GCP / Azure)",
    ),
    # 22. Out-of-Scope: Frontend Web UI
    JDTopicSpec(
        topic_id="topic.out_of_scope.frontend_web_ui",
        label_vi="Frontend (React / Vue / TypeScript)",
        label_en="Frontend (React / Vue / TypeScript)",
        highlight_kind="out_of_scope",
        coverage_kind="conceptual_advisory",
        pattern=_tok(
            r"react(?:\.?js)?|next\.?js|vue(?:\.?js)?|nuxt(?:\.?js)?|angular|"
            r"typescript|javascript|html5|css3|tailwind(?:\s*css)?"
        ),
        out_of_scope_note=(
            "Kỹ năng phát triển giao diện Frontend nằm ngoài bộ câu hỏi phỏng vấn Backend hiện tại; "
            "hệ thống ghi nhận minh bạch và không tính điểm thiếu cho mục này."
        ),
        out_of_scope_note_en=(
            "Frontend UI frameworks lie outside the current backend interview question bank; "
            "recorded transparently without penalizing your readiness."
        ),
        legacy_unmatched_label="Frontend (React / Vue / TypeScript)",
    ),
    # 23. Out-of-Scope: Mobile Development
    JDTopicSpec(
        topic_id="topic.out_of_scope.mobile_cross_platform",
        label_vi="Mobile (iOS / Android / Flutter)",
        label_en="Mobile Development (iOS / Android / Flutter)",
        highlight_kind="out_of_scope",
        coverage_kind="conceptual_advisory",
        pattern=_tok(r"flutter|react\s+native|ios\s+sdk|swift|android\s+sdk|jetpack\s+compose"),
        out_of_scope_note=(
            "Phát triển ứng dụng di động nằm ngoài phạm vi bộ câu hỏi Backend hiện tại; hệ thống giữ nguyên trạng thái trung lập."
        ),
        out_of_scope_note_en=(
            "Mobile application development lies outside the current backend question bank and remains neutral."
        ),
        legacy_unmatched_label="Mobile (iOS / Android / Flutter)",
    ),
    # 24. Out-of-Scope: GraphQL / gRPC
    JDTopicSpec(
        topic_id="topic.out_of_scope.graphql_grpc",
        label_vi="GraphQL / gRPC",
        label_en="GraphQL / gRPC Protocols",
        highlight_kind="out_of_scope",
        coverage_kind="conceptual_advisory",
        pattern=_tok(r"graphql|grpc|protobuf|protocol\s+buffers"),
        out_of_scope_note=(
            "Giao thức GraphQL và gRPC chưa có câu hỏi chấm điểm trực tiếp trong ngân hàng hiện tại; "
            "bạn có thể liên hệ từ nền tảng thiết kế hợp đồng API và phân tích N+1."
        ),
        out_of_scope_note_en=(
            "GraphQL and gRPC protocols are not directly scored in the current question bank; "
            "you can bridge from REST API contract design and N+1 query batching fundamentals."
        ),
        legacy_unmatched_label="GraphQL / gRPC",
    ),
    # 25. Out-of-Scope: Microservices Architecture
    JDTopicSpec(
        topic_id="topic.out_of_scope.microservices",
        label_vi="Microservices",
        label_en="Microservices Architecture",
        highlight_kind="out_of_scope",
        coverage_kind="conceptual_advisory",
        pattern=_tok(r"microservices?"),
        out_of_scope_note=(
            "Kiến trúc Microservices quy mô lớn nằm ngoài bộ câu hỏi cốt lõi cấp Intern/Fresher (có bài đọc định hướng tùy chọn ở JB24 cho nhánh Java); "
            "nên tập trung vững giao dịch CSDL, Idempotency và Outbox trước."
        ),
        out_of_scope_note_en=(
            "Large-scale Microservices architecture lies outside the core Intern/Fresher question bank (with optional orientation in JB24 for Java); "
            "prioritize database transactions, idempotency, and Outbox fundamentals first."
        ),
        legacy_unmatched_label="Microservices",
    ),
    # 26. Out-of-Scope: NoSQL & Search Engines
    JDTopicSpec(
        topic_id="topic.out_of_scope.nosql_search",
        label_vi="NoSQL & Search (MongoDB / Elasticsearch)",
        label_en="NoSQL & Search Engines (MongoDB / Elasticsearch)",
        highlight_kind="out_of_scope",
        coverage_kind="conceptual_advisory",
        pattern=_tok(r"mongodb|nosql|elasticsearch|opensearch|cassandra|dynamodb"),
        out_of_scope_note=(
            "Cơ sở dữ liệu NoSQL và công cụ tìm kiếm toàn văn chưa nằm trong bộ câu hỏi chấm điểm hiện tại; hệ thống không gán điểm suy diễn."
        ),
        out_of_scope_note_en=(
            "NoSQL stores and full-text search engines are not directly scored in the current question bank; no synthetic score is inferred."
        ),
        legacy_unmatched_label="NoSQL & Search (MongoDB / Elasticsearch)",
    ),
)

TOPIC_SPECS_BY_ID: dict[str, JDTopicSpec] = {spec.topic_id: spec for spec in JD_TOPIC_SPECS}
ALLOWED_TOPIC_IDS: frozenset[str] = frozenset(TOPIC_SPECS_BY_ID.keys())


def get_topic_question_ids(
    spec: JDTopicSpec,
    language: str,
) -> tuple[QuestionId, ...]:
    """Return data-driven (`question_catalog_meta.json`) + static question IDs for a JD topic.

    Dynamic auto-ingested questions are ordered ahead of legacy static IDs so newly
    approved questions immediately surface inside JD top-3 topic recommendations.
    """
    static_ids = spec.question_ids_en if language == "en" else spec.question_ids_vi
    dynamic_ids = get_dynamic_topic_question_ids(spec.topic_id, language)
    if not dynamic_ids:
        return static_ids
    merged: list[QuestionId] = list(dynamic_ids)
    for qid in static_ids:
        if qid not in merged:
            merged.append(qid)
    return tuple(merged)


def is_python_runtime_specific_question(question_id: QuestionId) -> bool:
    """Return True if a question tests CPython-specific runtime semantics unsuitable for Java track."""
    return (
        question_id in PYTHON_RUNTIME_SPECIFIC_QUESTION_IDS
        or question_id in get_dynamic_python_runtime_specific_ids()
    )

_SECTION_PRIORITY_RANK: dict[JDSectionKind, int] = {
    JDSectionKind.MUST_HAVE: 0,
    JDSectionKind.RESPONSIBILITIES: 1,
    JDSectionKind.HEADER_META: 2,
    JDSectionKind.NICE_TO_HAVE: 3,
    JDSectionKind.ABOUT_COMPANY: 4,
    JDSectionKind.BOILERPLATE_OR_BENEFITS: 99,
}


def resolve_requirement_tier(
    spans: tuple[JDTopicEvidenceSpan, ...],
    *,
    has_structured_requirements: bool,
) -> RequirementTier:
    """Derive `must_have`, `nice_to_have`, or `context_only` deterministically from section spans."""
    section_kinds = {sp.section_kind for sp in spans}
    if (
        JDSectionKind.MUST_HAVE in section_kinds
        or JDSectionKind.RESPONSIBILITIES in section_kinds
        or JDSectionKind.HEADER_META in section_kinds
    ):
        return RequirementTier.MUST_HAVE
    if JDSectionKind.NICE_TO_HAVE in section_kinds:
        return RequirementTier.NICE_TO_HAVE
    if JDSectionKind.ABOUT_COMPANY in section_kinds and has_structured_requirements:
        return RequirementTier.CONTEXT_ONLY
    return RequirementTier.MUST_HAVE


@dataclass(frozen=True, slots=True)
class TaxonomyExtractionResult:
    """Deterministic two-tier extraction output ready for persistence and gap calculation."""

    topic_extractions: tuple[JDTopicExtraction, ...]
    matched_skills: tuple[JobSkillEvidence, ...]
    unmatched_terms: tuple[UnmatchedJobTerm, ...]


def extract_jd_taxonomy(
    preprocessed: PreprocessedJD,
    *,
    known_skill_ids: set[SkillId] | None = None,
) -> TaxonomyExtractionResult:
    """Extract canonical topics, 4-skill evidence, and out-of-catalog terms non-destructively."""
    raw_text = preprocessed.raw_text
    text_index = preprocessed.text_index

    has_structured_requirements = any(
        sp.kind in {JDSectionKind.MUST_HAVE, JDSectionKind.RESPONSIBILITIES, JDSectionKind.NICE_TO_HAVE}
        for sp in preprocessed.line_spans
    )

    topic_extractions: list[JDTopicExtraction] = []
    for spec in JD_TOPIC_SPECS:
        candidates: list[tuple[int, int, JDSectionKind]] = []
        for match in spec.pattern.finditer(text_index.clean_text):
            r_start, r_end = text_index.resolve_raw_span(match.start(), match.end())
            if r_start >= r_end:
                continue
            section_kind = preprocessed.section_for_offset(r_start)
            if section_kind is JDSectionKind.BOILERPLATE_OR_BENEFITS:
                continue
            candidates.append((r_start, r_end, section_kind))

        if not candidates:
            continue

        # Prioritize must_have > responsibilities > header_meta > nice_to_have > about_company, then earliest offset.
        candidates.sort(key=lambda item: (_SECTION_PRIORITY_RANK.get(item[2], 50), item[0], -(item[1] - item[0])))

        selected_spans: list[JDTopicEvidenceSpan] = []
        seen_section_phrases: set[tuple[JDSectionKind, str]] = set()
        for r_start, r_end, section_kind in candidates:
            if any(not (r_end <= existing.start_offset or r_start >= existing.end_offset) for existing in selected_spans):
                continue
            quote_text = raw_text[r_start:r_end]
            norm_phrase = re.sub(r"\s+", " ", quote_text).strip().casefold()
            phrase_key = (section_kind, norm_phrase)
            if norm_phrase and phrase_key in seen_section_phrases:
                continue
            if norm_phrase:
                seen_section_phrases.add(phrase_key)
            selected_spans.append(
                JDTopicEvidenceSpan(
                    quote=quote_text,
                    start_offset=r_start,
                    end_offset=r_end,
                    matched_term=spec.label_vi,
                    section_kind=section_kind,
                    source_kind="deterministic_regex",
                )
            )
            if len(selected_spans) >= MAX_SPANS_PER_TOPIC:
                break

        if not selected_spans:
            continue

        # Sort chosen spans in reading order for clean display while keeping tier derived from all chosen spans.
        ordered_spans = tuple(sorted(selected_spans, key=lambda sp: (sp.start_offset, sp.end_offset)))
        tier = resolve_requirement_tier(
            ordered_spans,
            has_structured_requirements=has_structured_requirements,
        )
        # Skip pure company-blurb noise for out-of-scope buzzwords when real requirement sections exist.
        if tier is RequirementTier.CONTEXT_ONLY and spec.highlight_kind == "out_of_scope":
            continue

        topic_extractions.append(
            JDTopicExtraction(
                topic_id=spec.topic_id,
                requirement_tier=tier,
                evidence_spans=ordered_spans,
            )
        )

    # Project extracted in-scope topics onto the 4 canonical MVP SkillIds (without the old 4-span global cutoff!).
    skill_evidence_by_key: dict[tuple[SkillId, int, int], JobSkillEvidence] = {}
    for extraction in topic_extractions:
        if extraction.requirement_tier is RequirementTier.CONTEXT_ONLY:
            continue
        spec = TOPIC_SPECS_BY_ID[extraction.topic_id]
        for skill_id in spec.related_skill_ids:
            if known_skill_ids and skill_id not in known_skill_ids:
                continue
            for span in extraction.evidence_spans:
                key = (skill_id, span.start_offset, span.end_offset)
                if key not in skill_evidence_by_key:
                    skill_evidence_by_key[key] = JobSkillEvidence(
                        skill_id=skill_id,
                        matched_term=spec.label_vi,
                        quote=span.quote,
                        start_offset=span.start_offset,
                        end_offset=span.end_offset,
                    )

    # Fallback if a short JD only mentioned skills inside an "About Us" block with no other sections.
    if not skill_evidence_by_key:
        for extraction in topic_extractions:
            spec = TOPIC_SPECS_BY_ID[extraction.topic_id]
            for skill_id in spec.related_skill_ids:
                if known_skill_ids and skill_id not in known_skill_ids:
                    continue
                for span in extraction.evidence_spans:
                    key = (skill_id, span.start_offset, span.end_offset)
                    if key not in skill_evidence_by_key:
                        skill_evidence_by_key[key] = JobSkillEvidence(
                            skill_id=skill_id,
                            matched_term=spec.label_vi,
                            quote=span.quote,
                            start_offset=span.start_offset,
                            end_offset=span.end_offset,
                        )

    matched_skills = tuple(
        sorted(
            skill_evidence_by_key.values(),
            key=lambda ev: (str(ev.skill_id), ev.start_offset, ev.end_offset),
        )
    )

    # Build backward-compatible `unmatched_terms` ONLY for out-of-scope topics (never duplicate in-scope Docker!).
    unmatched_terms: list[UnmatchedJobTerm] = []
    seen_unmatched_labels: set[str] = set()
    for extraction in topic_extractions:
        spec = TOPIC_SPECS_BY_ID[extraction.topic_id]
        if (
            spec.highlight_kind != "out_of_scope"
            or spec.legacy_unmatched_label is None
            or spec.legacy_unmatched_label in seen_unmatched_labels
        ):
            continue
        seen_unmatched_labels.add(spec.legacy_unmatched_label)
        first_span = extraction.evidence_spans[0]
        reason = (
            spec.out_of_scope_note
            if spec.out_of_scope_note
            else (
                "Chủ đề này chưa có câu hỏi chấm điểm trực tiếp trong bộ 4 kỹ năng cốt lõi hiện tại; "
                "đã được ánh xạ sang bài học lộ trình và danh sách khái niệm cần chuẩn bị."
            )
        )
        unmatched_terms.append(
            UnmatchedJobTerm(
                term_label=spec.legacy_unmatched_label,
                quote=first_span.quote,
                start_offset=first_span.start_offset,
                end_offset=first_span.end_offset,
                reason=reason,
            )
        )

    return TaxonomyExtractionResult(
        topic_extractions=tuple(topic_extractions),
        matched_skills=matched_skills,
        unmatched_terms=tuple(unmatched_terms),
    )


__all__ = [
    "ALLOWED_TOPIC_IDS",
    "JDTopicSpec",
    "JD_TOPIC_SPECS",
    "LESSON_CATALOG_METADATA",
    "LessonCatalogEntry",
    "MAX_SPANS_PER_TOPIC",
    "PYTHON_RUNTIME_SPECIFIC_QUESTION_IDS",
    "TOPIC_SPECS_BY_ID",
    "TaxonomyExtractionResult",
    "extract_jd_taxonomy",
    "get_topic_question_ids",
    "is_python_runtime_specific_question",
    "resolve_requirement_tier",
]
