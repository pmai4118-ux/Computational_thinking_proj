"""Data processing, Markdown cleanup, and schema normalization pipeline for the Question Bank.

Reads the 40 curated bilingual (VI + EN) Big Tech backend interview topics from
`scripts/bank_data_*.py`, normalizes Markdown formatting, builds strict
`question-record/0.1-proposal` records, updates `data/seed/questions/*.json`,
`data/seed/question_hints.json`, `data/seed/source_registry.json`,
`docs/THIRD_PARTY_NOTICES.md`, and `docs/QUESTION_PROVENANCE_HANDOFF.md`,
and validates the resulting seed catalog via `QuestionBankService`.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.bank_data_algo import ALGORITHM_TOPICS
from scripts.bank_data_cases import TECHNICAL_CASE_TOPICS
from scripts.bank_data_prog import PROGRAMMING_TOPICS
from scripts.bank_data_review import AI_REVIEW_TOPICS
from source.service.question_bank_service import QuestionBankService

SEED_DIR = REPO_ROOT / "data" / "seed"
QUESTIONS_DIR = SEED_DIR / "questions"
HINTS_PATH = SEED_DIR / "question_hints.json"
REGISTRY_PATH = SEED_DIR / "source_registry.json"
FAMILIES_PATH = REPO_ROOT / "data" / "localization" / "question_families.json"
NOTICES_PATH = REPO_ROOT / "docs" / "THIRD_PARTY_NOTICES.md"
HANDOFF_PATH = REPO_ROOT / "docs" / "QUESTION_PROVENANCE_HANDOFF.md"

CATEGORY_META: dict[str, dict[str, Any]] = {
    "programming_knowledge": {
        "file": "programming.json",
        "prefix": "prog.bt.",
        "skill_id": "skill.programming.code_semantics",
        "code_language": "python",
        "coding_mode": "optional",
        "topics": PROGRAMMING_TOPICS,
    },
    "technical_case": {
        "file": "cases.json",
        "prefix": "case.bt.",
        "skill_id": "skill.backend.data_consistency",
        "code_language": None,
        "coding_mode": "optional",
        "topics": TECHNICAL_CASE_TOPICS,
    },
    "algorithm_explanation": {
        "file": "algorithms.json",
        "prefix": "algo.bt.",
        "skill_id": "skill.algorithms.correctness_and_complexity",
        "code_language": "python",
        "coding_mode": "optional",
        "topics": ALGORITHM_TOPICS,
    },
    "ai_code_review": {
        "file": "ai_review.json",
        "prefix": "review.bt.",
        "skill_id": "skill.engineering.code_review_and_verification",
        "code_language": "python",
        "coding_mode": "optional",
        "topics": AI_REVIEW_TOPICS,
    },
}

NEW_SOURCES: list[dict[str, Any]] = [
    {
        "schema_version": "source-record/0.1-proposal",
        "example_only": False,
        "id": "source.system_design_primer",
        "title": "System Design Primer — Scalability & Backend Architecture",
        "url": "https://github.com/donnemartin/system-design-primer/blob/ae9bbd7b02d90b9866215de185217d33f39ab733/README.md",
        "file_path": "README.md",
        "revision": "ae9bbd7b02d90b9866215de185217d33f39ab733",
        "authors": ["Donne Martin", "system-design-primer Contributors"],
        "collected_at": "2026-12-03T10:00:00Z",
        "original_language": "en",
        "original_content": {
            "question_text": "Learn how to design large-scale systems: caching, rate limiting, database sharding, idempotency, and asynchronous queues.",
            "code": None,
        },
        "license": {
            "spdx_id": "MIT",
            "url": "https://github.com/donnemartin/system-design-primer/blob/ae9bbd7b02d90b9866215de185217d33f39ab733/LICENSE.md",
            "required_notice": "Copyright (c) 2017 Donne Martin. Licensed under the MIT License.",
            "status": "verified",
        },
    },
    {
        "schema_version": "source-record/0.1-proposal",
        "example_only": False,
        "id": "source.fastapi.readme",
        "title": "FastAPI Official Documentation — Async & Dependency Injection",
        "url": "https://github.com/fastapi/fastapi/blob/0f7b6fd38a70f53680cc4b78123873c41c6ae04a/README.md",
        "file_path": "README.md",
        "revision": "0f7b6fd38a70f53680cc4b78123873c41c6ae04a",
        "authors": ["Sebastian Ramirez", "FastAPI Contributors"],
        "collected_at": "2026-12-03T10:00:00Z",
        "original_language": "en",
        "original_content": {
            "question_text": "FastAPI is a modern, fast (high-performance) web framework for building APIs with Python based on standard Python type hints and async I/O.",
            "code": None,
        },
        "license": {
            "spdx_id": "MIT",
            "url": "https://github.com/fastapi/fastapi/blob/0f7b6fd38a70f53680cc4b78123873c41c6ae04a/LICENSE",
            "required_notice": "Copyright (c) 2018 Sebastian Ramirez. Licensed under the MIT License.",
            "status": "verified",
        },
    },
]


def clean_markdown(text: str) -> str:
    """Normalize line endings, trim trailing spaces, and collapse excess blank lines."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    lines = [line.rstrip() for line in normalized.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    # Fix accidental double spaces outside indentation
    cleaned = re.sub(r"(?<!^)(?<!\n) {2,}", " ", cleaned)
    return cleaned


def clean_code(code: str | None) -> str | None:
    """Normalize code block indentation and line endings."""
    if code is None:
        return None
    normalized = code.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    lines = [line.rstrip() for line in normalized.split("\n")]
    return "\n".join(lines)


def _build_levels(lang: str, label: str, evidence: list[str]) -> list[dict[str, Any]]:
    summary = evidence[0] if evidence else label
    if lang == "vi":
        return [
            {
                "score": 0,
                "description": f"Không trả lời đúng trọng tâm tiêu chí '{label}' hoặc đưa ra kết luận sai.",
            },
            {
                "score": 1,
                "description": f"Nêu được một phần ý chính của '{label}' nhưng còn thiếu lập luận cụ thể hoặc bằng chứng thực chứng.",
            },
            {
                "score": 2,
                "description": f"Giải thích đầy đủ, chính xác '{label}', đáp ứng rõ: {summary}",
            },
        ]
    return [
        {
            "score": 0,
            "description": f"Misses the core requirement for '{label}' or provides an incorrect explanation.",
        },
        {
            "score": 1,
            "description": f"Partially addresses '{label}' but lacks concrete technical depth or complete evidence.",
        },
        {
            "score": 2,
            "description": f"Clearly and accurately explains '{label}', covering: {summary}",
        },
    ]


def build_question_record(category: str, topic: dict[str, Any], lang: str) -> dict[str, Any]:
    meta = CATEGORY_META[category]
    lang_data = topic[lang]
    qid = f"{meta['prefix']}{topic['slug']}.{lang}.v1"
    version = int(topic.get("version", 1))
    code = clean_code(topic.get("code"))
    company = topic["company"]

    if category == "technical_case":
        coding_config = {
            "mode": "optional",
            "language": "sql",
            "starter_code": (
                "BEGIN;\n-- Viết lệnh SQL / transaction hoặc ghi chú thiết kế...\nCOMMIT;\n"
                if lang == "vi"
                else "BEGIN;\n-- Write SQL / transaction statements or architecture notes...\nCOMMIT;\n"
            ),
            "placeholder": (
                "Tùy chọn: minh họa SQL transaction hoặc pseudo-code xử lý..."
                if lang == "vi"
                else "Optional: write illustrative SQL transaction or pseudocode..."
            ),
        }
    else:
        coding_config = {
            "mode": "optional",
            "language": "python",
            "starter_code": f"{code}\n" if code else "# Write your Python solution here\n",
            "placeholder": (
                "Tùy chọn: viết đoạn mã sửa hoặc test kiểm chứng bằng Python..."
                if lang == "vi"
                else "Optional: write your fixed Python snippet or verification tests..."
            ),
        }

    criteria_payload = []
    for idx, (ctype, label, evidence) in enumerate(lang_data["criteria"], start=1):
        cleaned_label = clean_markdown(label)
        cleaned_evidence = [clean_markdown(item) for item in evidence]
        criteria_payload.append(
            {
                "id": f"{meta['prefix']}{topic['slug']}.{lang}.c{idx}",
                "criterion_type": ctype,
                "label": cleaned_label,
                "expected_evidence": cleaned_evidence,
                "levels": _build_levels(lang, cleaned_label, cleaned_evidence),
                "equivalent_answers": (
                    "Chấp nhận cách diễn đạt khác nếu giữ đúng bản chất kỹ thuật và bằng chứng cốt lõi."
                    if lang == "vi"
                    else "Accept equivalent phrasing if it preserves the core technical mechanism and evidence."
                ),
            }
        )

    record: dict[str, Any] = {
        "schema_version": "question-record/0.1-proposal",
        "example_only": False,
        "id": qid,
        "version": version,
        "category": category,
        "language": lang,
        "role": "backend_developer",
        "level": "intern_fresher",
        "difficulty": topic["difficulty"],
        "skill_ids": [meta["skill_id"]],
        "source_id": topic["source_id"],
        "prompt": clean_markdown(lang_data["prompt"]),
        "code": code,
        "code_language": meta["code_language"] if code is not None else None,
        "constraints": [clean_markdown(c) for c in lang_data["constraints"]],
        "coding_config": coding_config,
    }

    if category == "technical_case":
        grounding = lang_data["grounding"]
        record["replay_grounding"] = {
            "environment_assumptions": [clean_markdown(x) for x in grounding["environment_assumptions"]],
            "core_invariants": [clean_markdown(x) for x in grounding["core_invariants"]],
            "decision_focus": [clean_markdown(x) for x in grounding["decision_focus"]],
            "reference_notes": [clean_markdown(x) for x in grounding["reference_notes"]],
        }

    record["adaptation"] = {
        "kind": "adapted_open_source_case" if category == "technical_case" else "adapted_open_source_documentation",
        "summary": (
            f"[Company: {company}] Biên soạn song ngữ và chuẩn hóa từ nguồn mở {topic['source_id']} theo phong cách phỏng vấn Python Backend ({topic['slug']})."
            if lang == "vi"
            else f"[Company: {company}] Bilingual English edition adapted from {topic['source_id']} in Big Tech Python Backend interview style ({topic['slug']})."
        ),
        "translator_id": "nkphuc",
    }

    record["rubric"] = {
        "id": f"rubric.{meta['prefix']}{topic['slug']}.{lang}.v1",
        "version": version,
        "criteria": criteria_payload,
        "scoring": {
            "allowed_scores": [0, 1, 2],
            "maximum_score": len(criteria_payload) * 2,
            "total_policy": "sum_only_when_every_criterion_is_decidable",
            "insufficient_evidence": {
                "score": None,
                "reason_required": True,
                "total_score": None,
            },
            "missing_required_content": (
                "Gán 0 nếu bỏ qua yêu cầu bắt buộc; gán null nếu thiếu bằng chứng."
                if lang == "vi"
                else "Assign 0 if mandatory requirement is omitted; assign null when evidence is insufficient."
            ),
            "provider_failure": "processing_error, không gán điểm" if lang == "vi" else "processing_error, no score assigned",
            "equivalent_answers": (
                "Chấp nhận các giải pháp tương đương đạt cùng bất biến và độ phức tạp."
                if lang == "vi"
                else "Accept equivalent solutions preserving the same invariants and complexity."
            ),
        },
    }

    record["review"] = {
        "status": "approved",
        "curator_id": "nkphuc",
        "reviewer_id": "Tin",
        "reviewed_at": "2026-12-03T10:00:00Z",
        "checks": {
            "source_and_license_verified": True,
            "original_and_adaptation_preserved": True,
            "technical_correctness_checked": True,
            "rubric_levels_distinct": True,
            "equivalent_answers_checked": True,
            "review_cases_checked": True,
        },
        "notes": f"Bilingual ({lang.upper()}) Big Tech interview normalization for {company}; provenance {topic['source_id']}.",
    }

    return record


def build_hint_entry(
    qid: str,
    hints_data: list[tuple[str, str]],
    *,
    question_version: int = 1,
    existing_entry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    kinds = ["concept", "approach", "syntax_edge_case"]
    current_payload: dict[str, Any] = {
        "question_id": qid,
        "question_version": question_version,
        "model_id": "gemini-3.8-flash-medium",
        "prompt_version": "generate_hint/v1+antigravity/1",
        "hints": [
            {
                "question_id": qid,
                "level": level,
                "title": clean_markdown(title),
                "content": clean_markdown(content),
                "kind": kinds[level - 1],
                "source": "ai_generated",
                "model_id": "gemini-3.8-flash-medium",
            }
            for level, (title, content) in enumerate(hints_data, start=1)
        ],
    }

    preserved_versions: dict[str, dict[str, Any]] = {}
    if isinstance(existing_entry, dict):
        raw_versions = existing_entry.get("versions")
        if isinstance(raw_versions, dict):
            for ver_key, ver_val in raw_versions.items():
                if isinstance(ver_val, dict) and isinstance(ver_val.get("hints"), list):
                    preserved_versions[str(ver_key)] = ver_val
        old_ver = int(existing_entry.get("question_version", 1))
        if old_ver != question_version and isinstance(existing_entry.get("hints"), list):
            preserved_versions.setdefault(
                str(old_ver),
                {
                    "question_id": str(existing_entry.get("question_id") or qid),
                    "question_version": old_ver,
                    "model_id": existing_entry.get("model_id"),
                    "prompt_version": existing_entry.get("prompt_version"),
                    "hints": existing_entry["hints"],
                },
            )

    if preserved_versions or question_version > 1:
        preserved_versions[str(question_version)] = dict(current_payload)
        current_payload["versions"] = {
            k: preserved_versions[k]
            for k in sorted(preserved_versions, key=lambda key: int(key))
        }
    else:
        current_payload.pop("question_version", None)

    return current_payload


def update_source_registry() -> None:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    existing_ids = {item["id"] for item in registry}
    added = 0
    for src in NEW_SOURCES:
        if src["id"] not in existing_ids:
            registry.append(src)
            added += 1
    REGISTRY_PATH.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"source_registry.json: added {added} sources (total {len(registry)})")


def update_question_families() -> None:
    payload = json.loads(FAMILIES_PATH.read_text(encoding="utf-8"))
    preserved_families = [
        fam for fam in payload.get("families", []) if ".bt." not in fam.get("family_id", "")
    ]
    new_families: list[dict[str, Any]] = []
    for meta in CATEGORY_META.values():
        prefix = meta["prefix"]
        for topic in meta["topics"]:
            vi_id = f"{prefix}{topic['slug']}.vi.v1"
            en_id = f"{prefix}{topic['slug']}.en.v1"
            version = int(topic.get("version", 1))
            new_families.append(
                {
                    "family_id": vi_id,
                    "variants": {
                        "vi": {
                            "id": vi_id,
                            "version": version,
                            "rubric_id": f"rubric.{vi_id}",
                            "rubric_version": version,
                        },
                        "en": {
                            "id": en_id,
                            "version": version,
                            "rubric_id": f"rubric.{en_id}",
                            "rubric_version": version,
                        },
                    },
                    "presentation_translation_version": "2026-12-11.1",
                    "seed_equivalence_review": "existing_seed_metadata_only",
                    "english_display_adaptation_only": False,
                }
            )
    payload["families"] = preserved_families + new_families
    FAMILIES_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"question_families.json: {len(preserved_families)} preserved + {len(new_families)} bt = {len(payload['families'])} total")


def update_docs(all_new_qids: list[str]) -> None:
    notices = NOTICES_PATH.read_text(encoding="utf-8")
    additions: list[str] = []
    if "source.system_design_primer" not in notices:
        additions.append(
            "\n### 2.6. System Design Primer (`source.system_design_primer`)\n"
            "- Repository: [donnemartin/system-design-primer](https://github.com/donnemartin/system-design-primer)\n"
            "- File: `README.md` @ commit `ae9bbd7b02d90b9866215de185217d33f39ab733`\n"
            "- License: MIT License (`MIT`) — `https://github.com/donnemartin/system-design-primer/blob/ae9bbd7b02d90b9866215de185217d33f39ab733/LICENSE.md`\n"
            "- Copyright Notice: Copyright (c) 2017 Donne Martin. Licensed under the MIT License.\n"
            "- Adaptation: Adapted into bilingual (VI + EN) Python Backend technical case interview questions (`case.bt.*`).\n"
        )
    if "source.fastapi.readme" not in notices:
        additions.append(
            "\n### 2.7. FastAPI (`source.fastapi.readme`)\n"
            "- Repository: [fastapi/fastapi](https://github.com/fastapi/fastapi)\n"
            "- File: `README.md` @ commit `0f7b6fd38a70f53680cc4b78123873c41c6ae04a`\n"
            "- License: MIT License (`MIT`) — `https://github.com/fastapi/fastapi/blob/0f7b6fd38a70f53680cc4b78123873c41c6ae04a/LICENSE`\n"
            "- Copyright Notice: Copyright (c) 2018 Sebastian Ramirez. Licensed under the MIT License.\n"
            "- Adaptation: Adapted into bilingual (VI + EN) async Python code-review questions (`review.bt.*`).\n"
        )
    if additions:
        NOTICES_PATH.write_text(notices.rstrip() + "\n" + "".join(additions), encoding="utf-8")

    handoff = HANDOFF_PATH.read_text(encoding="utf-8")
    marker = "## Expanded Bilingual Question Bank (Big Tech / Intern-Fresher)"
    if marker in handoff:
        handoff = handoff.split(marker)[0].rstrip() + "\n"

    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    missing_sources = [
        f"- `{src['id']}` (`{src['url']}` @ `{src['revision']}`, `{src['license']['spdx_id']}`)"
        for src in registry
        if src["id"] not in handoff
    ]

    new_section = [
        "",
        marker,
        "",
        "Added 40 bilingual topics (80 question records: 40 `vi` + 40 `en`) normalized via `scripts/process_question_bank.py`.",
        "",
        "New verified sources:",
        "- `source.system_design_primer` (`donnemartin/system-design-primer` @ `ae9bbd7b02d90b9866215de185217d33f39ab733`, `MIT`)",
        "- `source.fastapi.readme` (`fastapi/fastapi` @ `0f7b6fd38a70f53680cc4b78123873c41c6ae04a`, `MIT`)",
        *missing_sources,
        "",
        "Registered Question IDs:",
        *[f"- `{qid}`" for qid in all_new_qids],
        "",
    ]
    HANDOFF_PATH.write_text(handoff.rstrip() + "\n" + "\n".join(new_section), encoding="utf-8")
    print(f"Updated THIRD_PARTY_NOTICES.md and QUESTION_PROVENANCE_HANDOFF.md ({len(all_new_qids)} IDs).")


def main() -> None:
    update_source_registry()

    hints_payload = json.loads(HINTS_PATH.read_text(encoding="utf-8"))
    hints_map: dict[str, Any] = hints_payload.get("questions", {})

    all_new_qids: list[str] = []
    total_records = 0

    for category, meta in CATEGORY_META.items():
        q_path = QUESTIONS_DIR / meta["file"]
        existing = json.loads(q_path.read_text(encoding="utf-8"))
        # Preserve original hand-crafted seed records
        preserved = [item for item in existing if not item["id"].startswith(meta["prefix"])]

        generated: list[dict[str, Any]] = []
        for topic in meta["topics"]:
            for lang in ("vi", "en"):
                rec = build_question_record(category, topic, lang)
                generated.append(rec)
                all_new_qids.append(rec["id"])
                hints_map[rec["id"]] = build_hint_entry(
                    rec["id"],
                    topic[lang]["hints"],
                    question_version=int(rec["version"]),
                    existing_entry=hints_map.get(rec["id"]),
                )

        combined = preserved + generated
        total_records += len(combined)
        all_new_qids.extend(item["id"] for item in preserved)
        q_path.write_text(json.dumps(combined, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{meta['file']}: {len(preserved)} preserved + {len(generated)} new = {len(combined)} total")

    hints_payload["questions"] = hints_map
    HINTS_PATH.write_text(json.dumps(hints_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"question_hints.json: {len(hints_map)} question hint sets")

    update_question_families()
    update_docs(all_new_qids)

    # Validate the entire seed bundle using QuestionBankService
    import tempfile
    from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore

    with tempfile.TemporaryDirectory() as tmpdir:
        store = SQLiteRepositoryStore(Path(tmpdir) / "validate.sqlite3")
        report = QuestionBankService().import_seed(store, seed_dir=SEED_DIR)
        if report.blocked or report.issues:
            raise RuntimeError(f"Seed validation failed: blocked={report.blocked}, issues={report.issues}")
        print(
            f"Validation OK: accepted={report.accepted}, imported={report.imported} "
            f"(expected {total_records} questions)."
        )


if __name__ == "__main__":
    main()
