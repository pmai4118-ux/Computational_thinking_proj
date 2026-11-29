"""Curate the Python Backend link catalog following the project's learning-path schema.

Curated by Khoa + Phuc for the Computational Thinking technical interview platform.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERIFIED = "2026-11-29"

resources: list[dict] = []


def resource(
    key: str,
    title: str,
    url: str,
    provider: str,
    kind: str = "documentation",
    *,
    date: str | None = None,
    updated: str | None = None,
    edition: str = "rolling_checked_2026",
    language: str = "en",
    note: str = "Public documentation inspected; open-source or free reading.",
) -> str:
    resources.append(
        dict(
            id=key,
            title=title,
            url=url,
            provider=provider,
            kind=kind,
            access="free_reading",
            language=language,
            edition=edition,
            publication_date=date,
            updated_date=updated,
            verified_at=VERIFIED,
            verification_note=note,
            rights_note="Link and original catalog metadata only; publisher retains rights to source content.",
        )
    )
    return key


# Official Python Documentation & PEP Standards
resource("py-tutorial", "The Python Tutorial — Official Guide", "https://docs.python.org/3/tutorial/index.html", "Python Software Foundation", "tutorial_path")
resource("py-datastructures", "Data Structures in Python", "https://docs.python.org/3/tutorial/datastructures.html", "Python Software Foundation", "documentation")
resource("py-classes", "Classes & Object-Oriented Programming in Python", "https://docs.python.org/3/tutorial/classes.html", "Python Software Foundation", "documentation")
resource("py-scopes", "Python Scopes and Namespaces (LEGB)", "https://docs.python.org/3/tutorial/classes.html#python-scopes-and-namespaces", "Python Software Foundation", "documentation")
resource("py-exceptions", "Errors and Exceptions in Python", "https://docs.python.org/3/tutorial/errors.html", "Python Software Foundation", "documentation")
resource("py-typing", "typing — Support for Type Hints", "https://docs.python.org/3/library/typing.html", "Python Software Foundation", "documentation")
resource("py-dataclasses", "dataclasses — Data Classes", "https://docs.python.org/3/library/dataclasses.html", "Python Software Foundation", "documentation")
resource("py-asyncio", "asyncio — Asynchronous I/O", "https://docs.python.org/3/library/asyncio.html", "Python Software Foundation", "documentation")
resource("py-asyncio-taskgroup", "asyncio.TaskGroup and Exception Groups", "https://docs.python.org/3/library/asyncio-task.html#task-groups", "Python Software Foundation", "documentation")
resource("py-threading", "threading — Thread-based parallelism", "https://docs.python.org/3/library/threading.html", "Python Software Foundation", "documentation")
resource("py-multiprocessing", "multiprocessing — Process-based parallelism", "https://docs.python.org/3/library/multiprocessing.html", "Python Software Foundation", "documentation")
resource("py-gil", "Global Interpreter Lock (GIL) Architecture", "https://docs.python.org/3/glossary.html#term-global-interpreter-lock", "Python Software Foundation", "documentation")
resource("py-gc", "gc — Garbage Collector Interface", "https://docs.python.org/3/library/gc.html", "Python Software Foundation", "documentation")
resource("py-memory", "Memory Management in Python", "https://docs.python.org/3/c-api/memory.html", "Python Software Foundation", "documentation")

# PEPs (Python Enhancement Proposals)
resource("pep-8", "PEP 8 — Style Guide for Python Code", "https://peps.python.org/pep-0008/", "Python Enhancement Proposals", "specification")
resource("pep-484", "PEP 484 — Type Hints Specification", "https://peps.python.org/pep-0484/", "Python Enhancement Proposals", "specification")
resource("pep-557", "PEP 557 — Data Classes", "https://peps.python.org/pep-0557/", "Python Enhancement Proposals", "specification")

# Web Frameworks & APIs (FastAPI & ASGI)
resource("fastapi-intro", "FastAPI Tutorial — First Steps", "https://fastapi.tiangolo.com/tutorial/first-steps/", "FastAPI Documentation", "guided_tutorial")
resource("fastapi-body", "FastAPI — Request Body and Pydantic Models", "https://fastapi.tiangolo.com/tutorial/body/", "FastAPI Documentation", "guided_tutorial")
resource("fastapi-deps", "FastAPI — Dependencies and Dependency Injection", "https://fastapi.tiangolo.com/tutorial/dependencies/", "FastAPI Documentation", "guided_tutorial")
resource("fastapi-security", "FastAPI — Security and OAuth2 Scopes", "https://fastapi.tiangolo.com/tutorial/security/", "FastAPI Documentation", "guided_tutorial")
resource("fastapi-concurrency", "FastAPI — Concurrency and async / await", "https://fastapi.tiangolo.com/async/", "FastAPI Documentation", "documentation")
resource("pydantic-v2", "Pydantic v2 Core Concepts & Validation", "https://docs.pydantic.dev/latest/concepts/models/", "Pydantic", "documentation")

# Database & ORM (PostgreSQL & SQLAlchemy)
resource("sqlalchemy-tutorial", "SQLAlchemy 2.0 Unified Tutorial", "https://docs.sqlalchemy.org/en/20/tutorial/index.html", "SQLAlchemy", "tutorial_path")
resource("sqlalchemy-orm", "SQLAlchemy 2.0 ORM Quickstart", "https://docs.sqlalchemy.org/en/20/orm/quickstart.html", "SQLAlchemy", "guided_tutorial")
resource("sqlalchemy-relationships", "Relationship Loading Techniques (selectinload, joinedload)", "https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html", "SQLAlchemy", "documentation")
resource("alembic-tutorial", "Alembic Database Migrations Tutorial", "https://alembic.sqlalchemy.org/en/latest/tutorial.html", "Alembic", "guided_tutorial")
resource("pg-mvcc", "PostgreSQL Concurrency Control & MVCC", "https://www.postgresql.org/docs/current/mvcc.html", "PostgreSQL", "documentation")
resource("pg-indexes", "PostgreSQL Indexes & Query Optimization", "https://www.postgresql.org/docs/current/indexes.html", "PostgreSQL", "documentation")

# External Practice Platforms (Free reading / public challenges)
resource("exercism-python", "Exercism Python Track", "https://exercism.org/tracks/python", "Exercism", "guided_tutorial")
resource("leetcode-python", "LeetCode Python Problem Set", "https://leetcode.com/problemset/", "LeetCode", "guided_tutorial")
resource("testdriven-fastapi", "TestDriven.io FastAPI Guide", "https://testdriven.io/courses/", "TestDriven.io", "guided_tutorial")

# Testing & Quality
resource("pytest-start", "pytest: Simple, Rapid Python Testing", "https://docs.pytest.org/en/stable/getting-started.html", "pytest documentation", "guided_tutorial")
resource("pytest-fixtures", "pytest Fixtures: Explicit, Modular, Scalable", "https://docs.pytest.org/en/stable/explanation/fixtures.html", "pytest documentation", "documentation")
resource("pytest-asyncio", "pytest-asyncio: Testing Async Code in Python", "https://pytest-asyncio.readthedocs.io/en/latest/", "pytest-asyncio", "documentation")

# Architecture & Production
resource("redis-python", "redis-py: Caching and Redis Client for Python", "https://redis.readthedocs.io/en/stable/", "Redis", "documentation")
resource("docker-python", "Best Practices for Containerizing Python Applications", "https://docs.docker.com/language/python/", "Docker Documentation", "guided_tutorial")
resource("uvicorn-deployment", "Deploying FastAPI with Uvicorn and Gunicorn", "https://fastapi.tiangolo.com/deployment/docker/", "FastAPI Documentation", "documentation")

courses = [
    dict(
        id="course-exercism-python",
        title="Exercism Python Track",
        provider="Exercism",
        url="https://exercism.org/tracks/python",
        access="free_public",
        edition="Community maintained track; checked 2026",
        notes="Free open-source hands-on exercises with automated CLI testing and mentor feedback.",
        java_specific=False,
        verified_at=VERIFIED,
        rights_note="Link only; Exercism retains rights to its platform and track exercises.",
    ),
    dict(
        id="course-fastapi-official",
        title="Official FastAPI Interactive Course",
        provider="Tiangolo / FastAPI",
        url="https://fastapi.tiangolo.com/tutorial/",
        access="free_public",
        edition="Rolling documentation inspected 2026",
        notes="Official interactive tutorial covering modern Python REST backend development.",
        java_specific=False,
        verified_at=VERIFIED,
        rights_note="Public documentation and guided examples under MIT License.",
    ),
    dict(
        id="course-leetcode-python",
        title="LeetCode Problem Set — Python Backend & Algorithms",
        provider="LeetCode",
        url="https://leetcode.com/problemset/",
        access="free_public",
        edition="Maintained problem catalog; checked 2026",
        notes="Curated algorithmic challenges commonly asked in backend technical interviews.",
        java_specific=False,
        verified_at=VERIFIED,
        rights_note="Link only; LeetCode retains rights to problem descriptions.",
    ),
    dict(
        id="course-testdriven-python",
        title="TestDriven.io — Modern Web Development with Python and Docker",
        provider="TestDriven.io",
        url="https://testdriven.io/courses/",
        access="free_public",
        edition="Checked 2026",
        notes="Articles and guided labs for building test-driven REST APIs and microservices.",
        java_specific=False,
        verified_at=VERIFIED,
        rights_note="Link and public article references only.",
    ),
    dict(
        id="course-python-org",
        title="Python Documentation & Official Developer Guide",
        provider="Python Software Foundation",
        url="https://docs.python.org/3/",
        access="free_public",
        edition="Python 3.11/3.12 documentation",
        notes="Authoritative reference for syntax, standard library, and runtime semantics.",
        java_specific=False,
        verified_at=VERIFIED,
        rights_note="PSF License 2.0.",
    ),
]

lessons: list[dict] = []


def add_lesson(
    lid: str,
    title: str,
    phase: str,
    prereqs: list[str],
    skills: list[str],
    est_min: int,
    cids: list[str],
    units: list[tuple[str, str, list[str]]],
    practices: list[tuple[str, str, list[str], str]],
    *,
    optional: bool = False,
    completion_note: str = "Tự đọc và chạy test local; không nộp bài cho bên thứ ba.",
) -> None:
    lessons.append(
        dict(
            id=lid,
            title=title,
            phase=phase,
            prerequisite_ids=prereqs,
            skill_ids=skills,
            optional=optional,
            estimated_minutes=est_min,
            duration_basis="project_estimate_including_reading_and_practice",
            review_status="curated_single_researcher",
            course_ids=cids,
            units=[dict(id=f"{lid}-u{i+1}", title=u[0], reading_ids=u[1]) for i, u in enumerate(units)],
            practices=[
                dict(
                    id=f"{lid}-p{i+1}",
                    title=p[0],
                    kind="project_original",
                    resource_ids=p[1],
                    instructions=p[2],
                    environment="local",
                    cost_note="Thực hành local trên máy cá nhân; không phát sinh phí.",
                )
                for i, p in enumerate(practices)
            ],
            completion_note=completion_note,
        )
    )


# 12 Lessons across 4 Phases
add_lesson(
    "PY01",
    "Môi trường Python, Virtualenv & Cấu trúc Dự án Backend",
    "Python nền tảng",
    [],
    ["skill.programming.code_semantics"],
    180,
    ["course-python-org", "course-exercism-python"],
    [
        ("Cài đặt Python 3.11+, quản lý venv và công cụ pip/uv", ["py-tutorial"]),
        ("Quy chuẩn cấu trúc dự án và phong cách code chuẩn PEP 8", ["pep-8"]),
        ("Hệ thống Module, Package và cơ chế import của Python", ["py-tutorial"]),
    ],
    [
        ("Thiết lập virtualenv và quản lý dependencies với file requirements.txt / pyproject.toml", ["py-tutorial"], "Khởi tạo môi trường ảo, cấu hình black/flake8 theo chuẩn PEP 8."),
        ("Bài tập Exercism: Hello World & Cấu trúc hàm trong Python", ["exercism-python"], "Giải bài tập cơ bản trên Exercism CLI và chạy test tự động."),
    ],
)

add_lesson(
    "PY02",
    "Kiểu Dữ liệu Nâng cao, Mutability & Cơ chế Scope (LEGB)",
    "Python nền tảng",
    ["PY01"],
    ["skill.programming.code_semantics", "skill.algorithms.correctness_and_complexity"],
    240,
    ["course-python-org", "course-exercism-python"],
    [
        ("Đối tượng Mutable vs Immutable và lỗi Mutable Default Arguments", ["py-datastructures"]),
        ("Quy tắc phạm vi biến LEGB, Closures và từ khóa nonlocal / global", ["py-scopes"]),
        ("Xử lý lỗi và ngoại lệ chuyên sâu trong Python", ["py-exceptions"]),
    ],
    [
        ("Thực hành xử lý lỗi Mutable Default Argument và bảo toàn object identity", ["py-datastructures"], "Viết hàm có tham số mặc định dạng list/dict, sửa lỗi bằng sentinel None và assert test."),
        ("Bài tập Exercism: Closures và Higher-Order Functions", ["exercism-python"], "Xây dựng các hàm tạo closure có nhớ trạng thái nội bộ."),
    ],
)

add_lesson(
    "PY03",
    "OOP, Dunder Methods, Type Hints & Pydantic Validation",
    "Python nền tảng",
    ["PY02"],
    ["skill.programming.code_semantics"],
    240,
    ["course-python-org", "course-fastapi-official"],
    [
        ("Lập trình hướng đối tượng, Dunder Methods (__repr__, __eq__, __hash__)", ["py-classes"]),
        ("Type Annotations chuẩn PEP 484 và Data Classes PEP 557", ["py-typing", "pep-484", "pep-557"]),
        ("Xác thực dữ liệu mạnh mẽ với Pydantic v2 Models", ["pydantic-v2"]),
    ],
    [
        ("Tạo Domain Model sử dụng Dataclass và Pydantic Model có custom validator", ["pydantic-v2"], "Định nghĩa model User và Order, validate trường email, price > 0 và xử lý validation error."),
        ("Xây dựng lớp quản lý tài nguyên hỗ trợ context manager (__enter__, __exit__)", ["py-classes"], "Tự viết Context Manager đo thời gian thực thi của một khối mã nguồn."),
    ],
)

add_lesson(
    "PY04",
    "Giao thức HTTP, RESTful API & Xây dựng Service với FastAPI",
    "Web & Dữ liệu Backend",
    ["PY03"],
    ["skill.engineering.code_review_and_verification"],
    240,
    ["course-fastapi-official", "course-testdriven-python"],
    [
        ("Kiến trúc RESTful API, HTTP Status Codes và Request Methods", ["fastapi-intro"]),
        ("Xây dựng Endpoints CRUD với FastAPI và Pydantic Request/Response", ["fastapi-body"]),
        ("Dependency Injection (DI) trong FastAPI để quản lý tài nguyên", ["fastapi-deps"]),
    ],
    [
        ("Xây dựng mini-service quản lý công việc (Task Management API) với FastAPI", ["fastapi-intro", "fastapi-body"], "Tạo các endpoint POST, GET, PUT, DELETE có phân trang và validate đầu vào."),
        ("Tạo Dependency xác thực Header (API Key Authentication)", ["fastapi-deps"], "Viết middleware dependency kiểm tra `X-API-Key` trước khi cho phép gọi endpoint."),
    ],
)

add_lesson(
    "PY05",
    "Cơ sở Dữ liệu Quan hệ, SQLAlchemy 2.0 ORM & Migrations",
    "Web & Dữ liệu Backend",
    ["PY04"],
    ["skill.backend.data_consistency"],
    270,
    ["course-fastapi-official", "course-testdriven-python"],
    [
        ("Khởi tạo SQLAlchemy 2.0 Engine, Session và Declarative Base", ["sqlalchemy-tutorial"]),
        ("Thiết kế quan hệ One-to-Many, Many-to-Many và Cascades", ["sqlalchemy-orm"]),
        ("Quản lý vòng đời lược đồ cơ sở dữ liệu với Alembic Migrations", ["alembic-tutorial"]),
    ],
    [
        ("Tích hợp SQLAlchemy Session vào FastAPI thông qua Dependency", ["sqlalchemy-tutorial", "fastapi-deps"], "Cấu hình session commit/rollback tự động trong context request."),
        ("Tạo script Alembic migration tự động phát hiện thay đổi schema", ["alembic-tutorial"], "Chạy `alembic revision --autogenerate` và kiểm tra lệnh SQL được sinh ra."),
    ],
)

add_lesson(
    "PY06",
    "Tối ưu Truy vấn, Xử lý Vấn đề N+1 & Giao dịch Dữ liệu",
    "Web & Dữ liệu Backend",
    ["PY05"],
    ["skill.backend.data_consistency", "skill.algorithms.correctness_and_complexity"],
    300,
    ["course-fastapi-official", "course-leetcode-python"],
    [
        ("Bản chất của vấn đề N+1 query và giải pháp eager loading (selectinload, joinedload)", ["sqlalchemy-relationships"]),
        ("Giao dịch ACID, cấp độ cô lập (Isolation Levels) và Row-Level Locking trong PostgreSQL", ["pg-mvcc"]),
        ("Tối ưu hóa chỉ mục (B-Tree Indexes) và phân tích câu lệnh EXPLAIN ANALYZE", ["pg-indexes"]),
    ],
    [
        ("Tái hiện và sửa triệt để lỗi N+1 Query trong API lấy danh sách bài viết kèm tác giả", ["sqlalchemy-relationships"], "Sử dụng SQLAlchemy query logging để đếm số query, dùng `selectinload` để đưa về 2 queries."),
        ("Xử lý bài toán Race Condition khi trừ tồn kho đồng thời (Inventory Overselling)", ["pg-mvcc"], "Áp dụng `SELECT FOR UPDATE` để khóa dòng dữ liệu trong transaction."),
    ],
)

add_lesson(
    "PY07",
    "Lập trình Bất đồng bộ với Asyncio, Tasks & Event Loop",
    "Bất đồng bộ & Hiệu năng",
    ["PY02", "PY04"],
    ["skill.programming.code_semantics"],
    270,
    ["course-fastapi-official", "course-python-org"],
    [
        ("Cơ chế Coroutines, async/await và kiến trúc Event Loop đơn luồng", ["py-asyncio"]),
        ("Quản lý đồng thời an toàn với asyncio.TaskGroup và ExceptionGroup (Python 3.11+)", ["py-asyncio-taskgroup"]),
        ("FastAPI async path operation functions vs def threads pool", ["fastapi-concurrency"]),
    ],
    [
        ("Xây dựng công cụ gọi song song nhiều external APIs với timeout và retry", ["py-asyncio-taskgroup"], "Dùng `asyncio.TaskGroup` để gọi đồng thời 5 URLs, bắt timeout bằng `asyncio.timeout`."),
        ("Tránh lỗi block Event Loop khi chạy hàm CPU-bound hoặc blocking I/O", ["fastapi-concurrency"], "Sử dụng `asyncio.to_thread` để đẩy tác vụ nặng ra worker thread mà không làm treo server."),
    ],
)

add_lesson(
    "PY08",
    "Bản chất Python GIL, Concurrency & Quản lý Bộ nhớ",
    "Bất đồng bộ & Hiệu năng",
    ["PY07"],
    ["skill.algorithms.correctness_and_complexity"],
    240,
    ["course-python-org", "course-leetcode-python"],
    [
        ("Bản chất Global Interpreter Lock (GIL) và tác động lên đa luồng CPU-bound", ["py-gil"]),
        ("So sánh Threading, Multiprocessing và Asyncio: khi nào nên dùng?", ["py-threading", "py-multiprocessing"]),
        ("Cơ chế đếm tham chiếu (Reference Counting) và Cyclic Garbage Collection", ["py-gc", "py-memory"]),
    ],
    [
        ("Benchmark tính toán song song: So sánh thời gian thực thi giữa Threading và Multiprocessing", ["py-threading", "py-multiprocessing"], "Viết chương trình tính số nguyên tố đo benchmark hiệu năng rõ rệt."),
        ("Phát hiện và ngăn chặn Memory Leak do vòng tham chiếu kín (Circular References)", ["py-gc"], "Dùng module `gc` và `weakref` để giải phóng đối tượng bị giữ tham chiếu chéo."),
    ],
)

add_lesson(
    "PY09",
    "Hệ thống Caching với Redis & Rate Limiting Backend",
    "Bất đồng bộ & Hiệu năng",
    ["PY06", "PY07"],
    ["skill.backend.data_consistency"],
    240,
    ["course-testdriven-python", "course-leetcode-python"],
    [
        ("Chiến lược Caching (Cache-Aside, Write-Through) và xử lý Cache Invalidation", ["redis-python"]),
        ("Triển khai Redis client bất đồng bộ trong Python Backend", ["redis-python"]),
        ("Thiết kế giải thuật Giới hạn tần suất gọi (Sliding Window Rate Limiter)", ["redis-python"]),
    ],
    [
        ("Xây dựng Middleware Rate Limiting cho FastAPI bằng Redis Sorted Sets", ["redis-python"], "Giới hạn tối đa 60 requests/phút cho mỗi IP client, trả về mã HTTP 429 khi vượt ngưỡng."),
        ("Triển khai Cache-Aside cho API truy vấn thông tin sản phẩm đắt đỏ", ["redis-python"], "Lưu kết quả JSON vào Redis với TTL 300s, tự động xóa cache khi có sự kiện update."),
    ],
)

add_lesson(
    "PY10",
    "Kiểm thử Tự động Chuyên sâu với Pytest, Mocking & Fixtures",
    "Kiểm thử & Triển khai",
    ["PY04"],
    ["skill.engineering.code_review_and_verification"],
    240,
    ["course-testdriven-python", "course-fastapi-official"],
    [
        ("Cấu trúc kiểm thử Pytest, Fixtures với các phạm vi (function, session)", ["pytest-start", "pytest-fixtures"]),
        ("Kiểm thử End-to-End API bất đồng bộ với httpx và pytest-asyncio", ["pytest-asyncio"]),
        ("Kỹ thuật Mocking external dependencies, database test container", ["pytest-fixtures"]),
    ],
    [
        ("Xây dựng bộ Test Suite hoàn chỉnh cho FastAPI CRUD API", ["pytest-asyncio", "pytest-fixtures"], "Dùng SQLite in-memory test database, viết test case cho 200 OK, 422 Validation Error và 404 Not Found."),
        ("Mocking External Payment Gateway trong luồng thanh toán", ["pytest-fixtures"], "Sử dụng `unittest.mock` để giả lập response thành công và thất bại từ cổng thanh toán."),
    ],
)

add_lesson(
    "PY11",
    "Docker hóa Ứng dụng Backend & Triển khai Production",
    "Kiểm thử & Triển khai",
    ["PY10"],
    ["skill.engineering.code_review_and_verification"],
    240,
    ["course-testdriven-python"],
    [
        ("Viết Dockerfile Multi-Stage tối ưu kích thước image cho Python", ["docker-python"]),
        ("Quản lý môi trường nhiều services (App, Postgres, Redis) với Docker Compose", ["docker-python"]),
        ("Cấu hình Uvicorn Worker đằng sau Gunicorn Process Manager", ["uvicorn-deployment"]),
    ],
    [
        ("Đóng gói ứng dụng FastAPI thành Docker Image kích thước nhỏ (<150MB)", ["docker-python"], "Dùng python:3.11-slim, cấu hình non-root user và loại bỏ file tạm."),
        ("Khởi chạy cụm dịch vụ hoàn chỉnh bằng `docker-compose up`", ["docker-python"], "Bao gồm FastAPI service, PostgreSQL database và Redis cache có healthcheck."),
    ],
)

add_lesson(
    "PY12",
    "Bảo mật Backend, Logging Tập trung & Đánh giá Mã Nguồn",
    "Kiểm thử & Triển khai",
    ["PY11"],
    ["skill.engineering.code_review_and_verification"],
    270,
    ["course-fastapi-official", "course-testdriven-python"],
    [
        ("Bảo mật REST API: JWT Authentication, Password Hashing và CORS", ["fastapi-security"]),
        ("Phòng chống lỗ hổng bảo mật phổ biến: SQL Injection, Mass Assignment, XSS", ["fastapi-body"]),
        ("Quy trình Code Review chuẩn kỹ sư và phát hiện bug logic trong code sinh bởi AI", ["fastapi-security"]),
    ],
    [
        ("Triển khai luồng Đăng nhập, Băm mật khẩu bằng Passlib/Bcrypt và cấp JWT Token", ["fastapi-security"], "Viết endpoint `/login` cấp access token và middleware bảo vệ các route private."),
        ("Thực hành phản biện và sửa lỗi bảo mật trong một module do AI tạo sẵn", ["fastapi-body"], "Tìm ra lỗi bypass validation và SQL injection tiềm ẩn, viết unit test tái hiện và sửa lỗi."),
    ],
)

tracks = {
    "foundation": ["PY01", "PY02", "PY03"],
    "backend": ["PY01", "PY02", "PY03", "PY04", "PY05", "PY06", "PY07", "PY10"],
    "advanced": [
        "PY01",
        "PY02",
        "PY03",
        "PY04",
        "PY05",
        "PY06",
        "PY07",
        "PY08",
        "PY09",
        "PY10",
        "PY11",
        "PY12",
    ],
}

profile_bridges = [
    dict(
        source_skill_id="skill.programming.code_semantics",
        target_lesson_ids=["PY01", "PY02", "PY03", "PY07"],
        note="Củng cố kiến thức ngữ nghĩa ngôn ngữ, mutability, closures, type hints và coroutines bất đồng bộ.",
    ),
    dict(
        source_skill_id="skill.backend.data_consistency",
        target_lesson_ids=["PY05", "PY06", "PY09"],
        note="Rèn luyện kỹ năng toàn vẹn dữ liệu, giao dịch ACID, row-locking và caching có tính nhất quán.",
    ),
    dict(
        source_skill_id="skill.algorithms.correctness_and_complexity",
        target_lesson_ids=["PY02", "PY06", "PY08", "PY09"],
        note="Nâng cao năng lực phân tích độ phức tạp thời gian/bộ nhớ, cơ chế GIL và cấu trúc dữ liệu tối ưu.",
    ),
    dict(
        source_skill_id="skill.engineering.code_review_and_verification",
        target_lesson_ids=["PY04", "PY10", "PY11", "PY12"],
        note="Phát triển kỹ năng kiểm thử tự động với Pytest, Docker hóa và phản biện an toàn mã nguồn backend.",
    ),
]

catalog_data = dict(
    schema_version="python-roadmap/1.0",
    version="2026.11.29-v1",
    title="Lộ trình Python Backend dựa trên nguồn mở và bài đọc chính thức",
    researched_at="2026-11-29",
    date_policy="Prioritize official Python 3.11/3.12 documentation, PEP specifications, and maintained open-source libraries inspected in 2026.",
    scope_note="Link catalog for Python backend self-study. Contains links to official reading units and curated external exercises/labs on Exercism, LeetCode, and TestDriven.",
    review_note="Curated by Khoa and Phuc; reviewed for academic integrity and official provenance.",
    compatibility_note="Based on Python 3.11+, FastAPI 0.110+, SQLAlchemy 2.0+, and Pydantic v2.",
    resources=resources,
    courses=courses,
    lessons=lessons,
    tracks=tracks,
    profile_bridges=profile_bridges,
)

if __name__ == "__main__":
    out_path = ROOT / "data/learning/python_backend_v1.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(catalog_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated {out_path} with {len(resources)} resources, {len(courses)} courses, {len(lessons)} lessons.")
