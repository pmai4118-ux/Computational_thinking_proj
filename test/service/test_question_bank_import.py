"""C08 acceptance checks for contextual rejection and atomic seed import."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

import pytest
from fastapi.testclient import TestClient

from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.config import ProviderMode, Settings
from source.main import create_app
from source.service.question_bank_service import (
    DEFAULT_SEED_DIR, QuestionBankService, SeedImportBlockedError, main,
)
from test.fixtures.session_flow import ensure_authenticated_client


def _seed_copy(tmp_path: Path) -> Path:
    target = tmp_path / "seed"
    shutil.copytree(DEFAULT_SEED_DIR, target)
    return target


def _edit(path: Path, edit) -> None:
    records = json.loads(path.read_text(encoding="utf-8"))
    edit(records)
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def _baseline_counts() -> dict[str, int]:
    catalog, issues = QuestionBankService().validate(DEFAULT_SEED_DIR)
    assert issues == ()
    return catalog.counts()


def _baseline_file_len(relative: str) -> int:
    return len(json.loads((DEFAULT_SEED_DIR / relative).read_text(encoding="utf-8")))


def test_normal_app_import_is_reviewed_and_idempotent(tmp_path: Path) -> None:
    expected = _baseline_counts()
    expected_per_lang = expected["questions"] // 2
    path = tmp_path / "bank.sqlite3"
    app = create_app(settings=Settings(ProviderMode.FIXTURE, path, 30.0))
    store = SQLiteRepositoryStore(path)
    assert len(store.list_skills()) == expected["skills"]
    assert len(store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    )) == expected_per_lang
    assert len(store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="en"
    )) == expected_per_lang
    assert len(store.list_approved_exercises()) == expected["exercises"]
    report = QuestionBankService().import_seed(store)
    assert report.blocked is False
    assert report.issues == ()
    assert report.accepted == expected
    assert all(count == 0 for count in report.imported.values())
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        started = client.post("/api/sessions", json={})
        assert started.status_code == 201
        assert started.json()["progress"]["total_questions"] == 6


def test_bad_unreviewed_record_is_reported_and_not_imported(tmp_path: Path) -> None:
    expected = _baseline_counts()
    prog_len = _baseline_file_len("questions/programming.json")
    seed = _seed_copy(tmp_path)
    questions_path = seed / "questions" / "programming.json"

    def add_draft(records):
        draft = json.loads(json.dumps(records[0]))
        draft["id"] = "prog.c02.unreviewed.v1"
        draft["rubric"]["id"] = "rubric.c02.unreviewed.v1"
        draft["review"]["status"] = "draft"
        records.append(draft)

    _edit(questions_path, add_draft)
    store = SQLiteRepositoryStore(tmp_path / "partial.sqlite3")
    report = QuestionBankService().import_seed(store, seed)
    assert report.blocked is False
    assert report.imported["questions"] == expected["questions"]
    assert report.imported["rubrics"] == expected["rubrics"]
    assert any(issue.code == "INVALID_QUESTION"
               and issue.file == "questions/programming.json"
               and issue.index == prog_len
               and issue.record_id == "prog.c02.unreviewed.v1"
               for issue in report.issues)
    assert len(store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    )) == expected["questions"] // 2


def test_extra_question_with_unverified_source_is_excluded(tmp_path: Path) -> None:
    expected = _baseline_counts()
    prog_len = _baseline_file_len("questions/programming.json")
    src_len = _baseline_file_len("source_registry.json")
    seed = _seed_copy(tmp_path)
    source_path = seed / "source_registry.json"
    question_path = seed / "questions" / "programming.json"

    def add_source(records):
        unverified = json.loads(json.dumps(records[0]))
        unverified["id"] = "source.unverified.extra"
        unverified["license"]["status"] = "not_checked"
        records.append(unverified)

    def add_question(records):
        question = json.loads(json.dumps(records[0]))
        question["id"] = "prog.c02.unlicensed.v1"
        question["rubric"]["id"] = "rubric.c02.unlicensed.v1"
        question["source_id"] = "source.unverified.extra"
        records.append(question)

    _edit(source_path, add_source)
    _edit(question_path, add_question)
    store = SQLiteRepositoryStore(tmp_path / "unlicensed.sqlite3")
    report = QuestionBankService().import_seed(store, seed)
    assert report.blocked is False
    assert report.imported["sources"] == expected["sources"]
    assert report.imported["questions"] == expected["questions"]
    assert report.to_dict()["excluded"]["sources"] == 1
    assert report.to_dict()["excluded"]["questions"] == 1
    assert {(issue.code, issue.index) for issue in report.issues} == {
        ("INVALID_SOURCE", src_len), ("INVALID_QUESTION", prog_len),
    }
    assert len(store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    )) == expected["questions"] // 2


def test_bad_rubric_and_prerequisite_have_record_locations(tmp_path: Path) -> None:
    prog_len = _baseline_file_len("questions/programming.json")
    ex_len = _baseline_file_len("exercises.json")
    seed = _seed_copy(tmp_path)
    question_path = seed / "questions" / "programming.json"
    exercise_path = seed / "exercises.json"

    def add_bad_question(records):
        bad = json.loads(json.dumps(records[0]))
        bad["id"] = "prog.c02.bad_rubric.v1"
        bad["rubric"]["id"] = "rubric.c02.bad_rubric.v1"
        bad["rubric"]["scoring"]["maximum_score"] = 99
        records.append(bad)

    def add_bad_exercise(records):
        bad = json.loads(json.dumps(records[0]))
        bad["id"] = "exercise.bad_prerequisite"
        bad["prerequisite_ids"] = ["exercise.missing"]
        records.append(bad)

    _edit(question_path, add_bad_question)
    _edit(exercise_path, add_bad_exercise)
    report = QuestionBankService().import_seed(
        SQLiteRepositoryStore(tmp_path / "record_errors.sqlite3"), seed
    )
    assert report.blocked is False
    assert {(issue.code, issue.file, issue.index, issue.record_id) for issue in report.issues} == {
        ("INVALID_QUESTION", "questions/programming.json", prog_len, "prog.c02.bad_rubric.v1"),
        ("INVALID_PREREQUISITE", "exercises.json", ex_len, "exercise.bad_prerequisite"),
    }


def test_unknown_skill_bad_version_and_example_are_reported(tmp_path: Path) -> None:
    expected = _baseline_counts()
    cases_len = _baseline_file_len("questions/cases.json")
    seed = _seed_copy(tmp_path)
    question_path = seed / "questions" / "cases.json"

    def add_invalid(records):
        unknown = json.loads(json.dumps(records[0]))
        unknown["id"] = "case.c03.unknown_skill.v1"
        unknown["rubric"]["id"] = "rubric.c03.unknown_skill.v1"
        unknown["skill_ids"] = ["skill.unknown"]
        records.append(unknown)
        bad_version = json.loads(json.dumps(records[0]))
        bad_version["id"] = "case.c03.bad_version.v1"
        bad_version["rubric"]["id"] = "rubric.c03.bad_version.v1"
        bad_version["version"] = 0
        records.append(bad_version)
        example = json.loads(json.dumps(records[0]))
        example["id"] = "example.c03.illustration"
        example["example_only"] = True
        records.append(example)

    _edit(question_path, add_invalid)
    catalog, issues = QuestionBankService().validate(seed)
    assert len(catalog.questions) == expected["questions"]
    assert [(issue.code, issue.index, issue.record_id) for issue in issues] == [
        ("INVALID_QUESTION", cases_len, "case.c03.unknown_skill.v1"),
        ("INVALID_QUESTION", cases_len + 1, "case.c03.bad_version.v1"),
        ("EXAMPLE_ONLY", cases_len + 2, "example.c03.illustration"),
    ]
    assert "unknown" in issues[0].message
    assert "version" in issues[1].message


def test_unverified_source_blocks_whole_bank_before_any_write(tmp_path: Path) -> None:
    seed = _seed_copy(tmp_path)
    prog_sources = {
        rec["source_id"]
        for rec in json.loads((seed / "questions" / "programming.json").read_text(encoding="utf-8"))
        if isinstance(rec, dict) and "source_id" in rec
    }

    def mark_prog_sources_unclear(records):
        for rec in records:
            if isinstance(rec, dict) and rec.get("id") in prog_sources:
                rec["license"].update(status="unclear")

    _edit(seed / "source_registry.json", mark_prog_sources_unclear)
    store = SQLiteRepositoryStore(tmp_path / "blocked.sqlite3")
    with pytest.raises(SeedImportBlockedError) as caught:
        QuestionBankService().import_seed(store, seed)
    report = caught.value.report
    assert report.blocked is True
    assert all(count == 0 for count in report.imported.values())
    assert any(issue.code == "INVALID_SOURCE" and issue.index == 0 for issue in report.issues)
    assert any(issue.code == "COVERAGE_MISSING" for issue in report.issues)
    assert store.list_skills() == ()
    assert store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    ) == ()


def test_duplicate_core_id_and_malformed_file_block_release(tmp_path: Path) -> None:
    seed = _seed_copy(tmp_path)
    _edit(seed / "skills.json", lambda records: records.append(dict(records[0])))
    with pytest.raises(SeedImportBlockedError) as caught:
        QuestionBankService().import_seed(SQLiteRepositoryStore(tmp_path / "dup.sqlite3"), seed)
    assert any(issue.code == "CORE_ID_CONFLICT" for issue in caught.value.report.issues)
    assert all(count == 0 for count in caught.value.report.imported.values())

    (seed / "questions" / "cases.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(SeedImportBlockedError) as caught:
        QuestionBankService().import_seed(SQLiteRepositoryStore(tmp_path / "bad_json.sqlite3"), seed)
    assert any(issue.code == "CORE_FILE_INVALID" and issue.file == "questions/cases.json"
               for issue in caught.value.report.issues)


def test_existing_version_conflict_rolls_back_skill_update(tmp_path: Path) -> None:
    store = SQLiteRepositoryStore(tmp_path / "atomic.sqlite3")
    service = QuestionBankService()
    service.import_seed(store)
    original_label = store.list_skills()[0].label
    seed = _seed_copy(tmp_path)
    _edit(seed / "skills.json", lambda records: records[0].update(label="Changed label"))
    _edit(seed / "questions" / "programming.json",
          lambda records: records[0].update(prompt="A conflicting revision"))

    with pytest.raises(SeedImportBlockedError) as caught:
        service.import_seed(store, seed)
    assert caught.value.report.imported["skills"] == 0
    assert any(issue.code == "PERSISTENCE_CONFLICT" for issue in caught.value.report.issues)
    assert store.list_skills()[0].label == original_label


def test_import_command_prints_machine_readable_blocked_report(tmp_path: Path, capsys) -> None:
    seed = _seed_copy(tmp_path)
    (seed / "questions" / "algorithms.json").unlink()
    result = main(["--seed-dir", str(seed), "--database", str(tmp_path / "command.sqlite3")])
    report = json.loads(capsys.readouterr().out)
    assert result == 1
    assert report["blocked"] is True
    assert report["imported"]["questions"] == 0
    assert any(issue["file"] == "questions/algorithms.json" for issue in report["issues"])


def test_non_object_seed_records_are_rejected_without_aborting_validation(tmp_path: Path) -> None:
    expected = _baseline_counts()
    skills_len = _baseline_file_len("skills.json")
    src_len = _baseline_file_len("source_registry.json")
    ex_len = _baseline_file_len("exercises.json")
    prog_len = _baseline_file_len("questions/programming.json")
    seed = _seed_copy(tmp_path)
    _edit(seed / "skills.json", lambda records: records.extend([None, ["not-an-object"]]))
    _edit(seed / "source_registry.json", lambda records: records.append(None))
    _edit(seed / "exercises.json", lambda records: records.append(None))

    def add_malformed_questions(records):
        records.append(None)
        bad_criteria = json.loads(json.dumps(records[0]))
        bad_criteria["id"] = "prog.c02.null_criterion.v1"
        bad_criteria["rubric"]["id"] = "rubric.c02.null_criterion.v1"
        bad_criteria["rubric"]["criteria"] = [None]
        records.append(bad_criteria)

    _edit(seed / "questions" / "programming.json", add_malformed_questions)

    store = SQLiteRepositoryStore(tmp_path / "non_object_records.sqlite3")
    report = QuestionBankService().import_seed(store, seed)
    assert report.blocked is False
    assert report.imported == expected
    assert {(issue.code, issue.file, issue.index, issue.record_id) for issue in report.issues} == {
        ("INVALID_SKILL", "skills.json", skills_len, None),
        ("INVALID_SKILL", "skills.json", skills_len + 1, None),
        ("INVALID_SOURCE", "source_registry.json", src_len, None),
        ("INVALID_EXERCISE", "exercises.json", ex_len, None),
        ("INVALID_QUESTION", "questions/programming.json", prog_len, None),
        ("INVALID_QUESTION", "questions/programming.json", prog_len + 1, "prog.c02.null_criterion.v1"),
    }


def test_pool_import_enforces_coding_config_and_technical_case_replay_grounding(
    tmp_path: Path,
) -> None:
    expected = _baseline_counts()
    seed = _seed_copy(tmp_path)

    def add_missing_coding(records):
        bad = json.loads(json.dumps(records[0]))
        bad["id"] = "prog.c02.missing_coding.v1"
        bad["rubric"]["id"] = "rubric.c02.missing_coding.v1"
        bad.pop("coding_config", None)
        records.append(bad)

    def add_missing_grounding(records):
        bad = json.loads(json.dumps(records[0]))
        bad["id"] = "case.c03.missing_grounding.v1"
        bad["rubric"]["id"] = "rubric.c03.missing_grounding.v1"
        bad.pop("replay_grounding", None)
        records.append(bad)

    _edit(seed / "questions" / "programming.json", add_missing_coding)
    _edit(seed / "questions" / "cases.json", add_missing_grounding)

    store = SQLiteRepositoryStore(tmp_path / "metadata_rules.sqlite3")
    report = QuestionBankService().import_seed(store, seed)
    assert report.blocked is False
    assert report.imported["questions"] == expected["questions"]
    assert any(
        issue.code == "INVALID_QUESTION"
        and issue.record_id == "prog.c02.missing_coding.v1"
        and "coding_config" in issue.message
        for issue in report.issues
    )
    assert any(
        issue.code == "INVALID_QUESTION"
        and issue.record_id == "case.c03.missing_grounding.v1"
        and "replay_grounding" in issue.message
        for issue in report.issues
    )


def test_seed_upgrade_bumps_version_retires_removed_ids_and_preserves_history(
    tmp_path: Path,
) -> None:
    from datetime import UTC, datetime
    from source.Model.ids import AnswerId, QuestionId, RubricId, SessionId, VersionedRef
    from source.Model.interview import Answer, Session, SessionState
    from source.service.seed_loader import sync_seed_catalog_if_needed

    seed_v1 = _seed_copy(tmp_path / "v1")
    prog_v1_path = seed_v1 / "questions" / "programming.json"
    prog_v1_records = json.loads(prog_v1_path.read_text(encoding="utf-8"))
    target_id = prog_v1_records[0]["id"]
    target_rubric_id = prog_v1_records[0]["rubric"]["id"]
    original_version = int(prog_v1_records[0]["version"])
    original_prompt = prog_v1_records[0]["prompt"]

    retired = json.loads(json.dumps(prog_v1_records[0]))
    retired["id"] = "prog.legacy.retired_in_v2.vi.v1"
    retired["version"] = 1
    retired["rubric"]["id"] = "rubric.prog.legacy.retired_in_v2.vi.v1"
    retired["rubric"]["version"] = 1
    prog_v1_records.append(retired)
    prog_v1_path.write_text(json.dumps(prog_v1_records, ensure_ascii=False, indent=2), encoding="utf-8")

    store = SQLiteRepositoryStore(tmp_path / "upgrade.sqlite3")
    initial_report = sync_seed_catalog_if_needed(store, seed_dir=seed_v1)
    assert initial_report is not None and not initial_report.blocked

    retired_ref = VersionedRef(QuestionId("prog.legacy.retired_in_v2.vi.v1"), 1)
    target_v1_ref = VersionedRef(QuestionId(target_id), original_version)
    target_v1_rubric_ref = VersionedRef(RubricId(target_rubric_id), original_version)
    retired_rubric_ref = VersionedRef(RubricId("rubric.prog.legacy.retired_in_v2.vi.v1"), 1)

    now = datetime.now(UTC)
    session = store.create_session(
        Session(
            id=SessionId("session.legacy.history.1"),
            owner_token_hash="owner-history-hash",
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=(retired_ref, target_v1_ref),
            current_index=0,
            created_at=now,
            updated_at=now,
        )
    )
    store.save_answer(
        Answer(
            id=AnswerId("answer.legacy.1"),
            revision=1,
            session_id=session.id,
            question_ref=retired_ref,
            rubric_ref=retired_rubric_ref,
            text="Legacy answer on retired question.",
            submitted_at=now,
            client_submission_id="sub-legacy-1",
        )
    )
    store.advance_session(session.id, 0)
    store.save_answer(
        Answer(
            id=AnswerId("answer.legacy.2"),
            revision=1,
            session_id=session.id,
            question_ref=target_v1_ref,
            rubric_ref=target_v1_rubric_ref,
            text="Legacy answer on v1 question.",
            submitted_at=now,
            client_submission_id="sub-legacy-2",
        )
    )

    seed_v2 = _seed_copy(tmp_path / "v2")
    prog_v2_path = seed_v2 / "questions" / "programming.json"
    prog_v2_records = json.loads(prog_v2_path.read_text(encoding="utf-8"))
    next_version = original_version + 1
    prog_v2_records[0]["version"] = next_version
    prog_v2_records[0]["prompt"] = original_prompt + " (Revised edition)"
    prog_v2_records[0]["rubric"]["version"] = next_version
    prog_v2_records[0]["rubric"]["criteria"][0]["label"] += " (v2)"

    added = json.loads(json.dumps(prog_v2_records[0]))
    added["id"] = "prog.next.brand_new.vi.v1"
    added["version"] = 1
    added["rubric"]["id"] = "rubric.prog.next.brand_new.vi.v1"
    added["rubric"]["version"] = 1
    prog_v2_records.append(added)
    prog_v2_path.write_text(json.dumps(prog_v2_records, ensure_ascii=False, indent=2), encoding="utf-8")

    upgrade_report = sync_seed_catalog_if_needed(store, seed_dir=seed_v2)
    assert upgrade_report is not None
    assert upgrade_report.blocked is False
    assert upgrade_report.issues == ()
    assert upgrade_report.imported["questions"] == 2
    assert upgrade_report.imported["rubrics"] == 2

    # Subsequent startup sync is a clean no-op.
    assert sync_seed_catalog_if_needed(store, seed_dir=seed_v2) is None

    active_vi = store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    )
    active_by_id = {str(q.id): q for q in active_vi}
    assert "prog.legacy.retired_in_v2.vi.v1" not in active_by_id
    assert "prog.next.brand_new.vi.v1" in active_by_id
    assert active_by_id[target_id].version == next_version
    assert active_by_id[target_id].rubric_ref.version == next_version

    # Historical references remain intact and readable by exact (id, version).
    preserved_retired = store.get_question(retired_ref)
    assert preserved_retired is not None
    assert preserved_retired.id == retired_ref.id
    preserved_v1 = store.get_question(target_v1_ref)
    assert preserved_v1 is not None
    assert preserved_v1.prompt == original_prompt
    preserved_v1_rubric = store.get_rubric(target_v1_rubric_ref)
    assert preserved_v1_rubric is not None
    assert preserved_v1_rubric.version == original_version
    assert len(store.list_answers_for_session(session.id)) == 2


@pytest.mark.parametrize("already_upgraded", [False, True])
def test_closure_english_seed_v2_preserves_legacy_rubric_and_answer(
    tmp_path: Path, already_upgraded: bool,
) -> None:
    """Reopening dev must never write the revised EN rubric over the old v1."""
    from datetime import UTC, datetime
    from source.Model.ids import AnswerId, QuestionId, RubricId, SessionId, VersionedRef
    from source.Model.interview import Answer, Session, SessionState
    from source.service.seed_loader import sync_seed_catalog_if_needed

    question_id = "prog.c02.closure_late_binding.en.v1"
    rubric_id = "rubric.c02.closure_late_binding.en.v1"
    legacy_seed = _seed_copy(tmp_path / "legacy")
    source = legacy_seed / "questions" / "programming.json"
    records = json.loads(source.read_text(encoding="utf-8"))
    target = next(q for q in records if q["id"] == question_id)
    assert target["version"] == target["rubric"]["version"] == 2
    target["version"] = target["rubric"]["version"] = 1
    target["rubric"]["criteria"][-1]["label"] = "Test the full function list and independence from outer variables"
    source.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    db = tmp_path / "legacy-closure.sqlite3"
    store = SQLiteRepositoryStore(db)
    QuestionBankService().import_seed(store, legacy_seed)
    old_question_ref = VersionedRef(QuestionId(question_id), 1)
    old_rubric_ref = VersionedRef(RubricId(rubric_id), 1)
    original_question = store.get_question(old_question_ref)
    original_rubric = store.get_rubric(old_rubric_ref)
    now = datetime.now(UTC)
    session = store.create_session(Session(
        id=SessionId("session.legacy.closure"), owner_token_hash="closure-test-owner",
        role="backend_developer", level="intern_fresher", language="en",
        state=SessionState.IN_PROGRESS, question_refs=(old_question_ref,),
        current_index=0, created_at=now, updated_at=now,
    ))
    answer, _ = store.save_answer(Answer(
        id=AnswerId("answer.legacy.closure"), revision=1, session_id=session.id,
        question_ref=old_question_ref, rubric_ref=old_rubric_ref,
        text="**Late binding** keeps a reference to the outer variable.",
        submitted_at=now, client_submission_id="closure-legacy-submission",
    ))
    if already_upgraded:
        QuestionBankService().import_seed(store)

    for _ in range(2):
        with TestClient(create_app(settings=Settings(ProviderMode.FIXTURE, db, 30.0))) as client:
            assert client.get("/health").status_code == 200
    assert sync_seed_catalog_if_needed(store) is None
    assert store.get_question(old_question_ref) == original_question
    assert store.get_rubric(old_rubric_ref) == original_rubric
    assert store.list_answers_for_session(session.id) == (answer,)
    active = store.list_approved_questions(role="backend_developer", level="intern_fresher", language="en")
    upgraded = next(q for q in active if q.id == question_id)
    assert upgraded.version == upgraded.rubric_ref.version == 2


def test_sqlite_migration_adds_is_active_column_to_legacy_questions_table(tmp_path: Path) -> None:
    import sqlite3

    db_path = tmp_path / "legacy_schema.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
        CREATE TABLE skills (id TEXT PRIMARY KEY, label TEXT NOT NULL, description TEXT);
        CREATE TABLE sources (
            id TEXT PRIMARY KEY, url TEXT, revision TEXT, author TEXT,
            license_identifier TEXT, license_url TEXT, license_status TEXT NOT NULL,
            collected_at TEXT, required_notice TEXT
        );
        CREATE TABLE rubrics (
            id TEXT NOT NULL, version INTEGER NOT NULL, criteria_json TEXT NOT NULL,
            review_json TEXT NOT NULL, PRIMARY KEY (id, version)
        );
        CREATE TABLE questions (
            id TEXT NOT NULL, version INTEGER NOT NULL, category TEXT NOT NULL,
            language TEXT NOT NULL, role TEXT NOT NULL, level TEXT NOT NULL,
            difficulty TEXT NOT NULL, prompt TEXT NOT NULL, skill_ids_json TEXT NOT NULL,
            rubric_id TEXT NOT NULL, rubric_version INTEGER NOT NULL, source_id TEXT NOT NULL,
            review_status TEXT NOT NULL, review_json TEXT NOT NULL, original_content TEXT,
            adaptation_note TEXT, code TEXT, code_language TEXT, constraints_json TEXT NOT NULL,
            PRIMARY KEY (id, version)
        );
        """
    )
    conn.commit()
    conn.close()

    store = SQLiteRepositoryStore(db_path)
    with sqlite3.connect(db_path) as check_conn:
        cols = {row[1] for row in check_conn.execute("PRAGMA table_info(questions);")}
    assert "is_active" in cols
    report = QuestionBankService().import_seed(store)
    assert not report.blocked
    assert not report.issues


