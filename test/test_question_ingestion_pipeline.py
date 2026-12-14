"""Comprehensive tests for Phase 1 & Phase 2 Automated Question Bank Ingestion Pipeline."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from source.Control.question_controller import QuestionController
from source.Model.evaluation import CriterionStatus
from source.Model.ids import CriterionId, QuestionId
from source.Model.question_pack import QuestionPackStatus
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.service.github_source_fetcher import (
    DEFAULT_WHITELIST_FILE,
    GitHubSourceFetcher,
    SourceFetchError,
    load_whitelist,
)
from source.service.hint_service import HintService
from source.service.java_track_adapter import (
    adapt_question_for_track,
    adapt_rubric_for_track,
)
from source.service.jd_taxonomy import (
    ALLOWED_TOPIC_IDS,
    TOPIC_SPECS_BY_ID,
    get_topic_question_ids,
    is_python_runtime_specific_question,
)
from source.service.providers.fixture_provider import FixtureProvider
from source.service.providers.interfaces import CriterionObservation, InterpretationBatch
from source.service.question_bank_service import DEFAULT_SEED_DIR, QUESTION_FILES, QuestionBankService
from source.service.question_ingestion_service import (
    ApprovalError,
    QuestionIngestionService,
    main as ingestion_cli_main,
    render_pr_summary,
)
from source.service.question_pack_generator import (
    CATEGORY_TEMPLATE_SPECS,
    FixtureQuestionPackGenerator,
    GeminiRestQuestionPackGenerator,
)
from source.service.question_pack_validator import (
    GeminiRestEvidenceInterpreter,
    QuestionPackValidator,
)
from source.service.question_metadata_service import (
    get_card_copy,
    get_dynamic_python_runtime_specific_ids,
    get_dynamic_topic_question_ids,
)
from source.service.seed_loader import sync_seed_catalog_if_needed

REPO_ROOT = Path(__file__).resolve().parents[1]
FAKE_SHA = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"


def _make_mock_fetcher(seed_dir: Path, staging_dir: Path) -> GitHubSourceFetcher:
    def fake_get_json(url: str, _headers: dict[str, str], _timeout: float) -> Any:
        if "/commits?" in url:
            return [{"sha": FAKE_SHA}]
        if "/license" in url:
            if "disallowed-repo" in url:
                return {"path": "LICENSE", "license": {"spdx_id": "GPL-3.0"}}
            return {"path": "LICENSE", "license": {"spdx_id": "MIT"}}
        raise AssertionError(f"Unexpected JSON URL: {url}")

    def fake_get_text(url: str, _headers: dict[str, str], _timeout: float) -> str:
        return (
            "# Reference Open-Source Material\n\n"
            f"Fetched from {url}\n\n"
            "When multiple backend workers share state, invariants must be preserved atomically "
            "and resources cleaned up deterministically on timeout or cancellation.\n"
            "```python\n"
            "def safe_worker(items: list[int]) -> list[int]:\n"
            "    return list(items)\n"
            "```\n"
        )

    return GitHubSourceFetcher(
        whitelist_path=DEFAULT_WHITELIST_FILE,
        seed_dir=seed_dir,
        staging_dir=staging_dir,
        http_get_json=fake_get_json,
        http_get_text=fake_get_text,
    )


def test_source_whitelist_covers_all_categories_and_valid_metadata() -> None:
    allowed_spdx, candidates = load_whitelist(DEFAULT_WHITELIST_FILE)
    assert len(candidates) >= 12
    categories = {c.category for c in candidates}
    assert categories == set(QUESTION_FILES.keys())
    ids = [c.candidate_id for c in candidates]
    assert len(ids) == len(set(ids)), "Duplicate candidate_id in source_whitelist.json"
    for cand in candidates:
        assert cand.spdx_id in allowed_spdx
        assert cand.file_path and not cand.file_path.startswith("/")
        for tid in cand.jd_topic_ids:
            assert tid in ALLOWED_TOPIC_IDS, f"Unknown jd_topic_id '{tid}' on {cand.candidate_id}"


def test_fetcher_selects_balanced_categories_and_enforces_spdx_allowlist(tmp_path: Path) -> None:
    fetcher = _make_mock_fetcher(DEFAULT_SEED_DIR, tmp_path / "staging")
    selected = fetcher.select_candidates(count=3, category="all")
    assert len(selected) == 3
    assert len({c.category for c in selected}) == 3

    material = fetcher.fetch_candidate(selected[0])
    assert material.revision == FAKE_SHA
    assert FAKE_SHA in material.url
    assert material.file_path in material.url
    assert material.license_url.startswith("https://")

    with pytest.raises(SourceFetchError, match="not in allowed SPDX"):
        fetcher.fetch_from_github_url(
            "https://github.com/org/disallowed-repo/blob/main/doc.md",
            category="technical_case",
        )


def test_decoupled_catalog_meta_and_java_overrides_json(tmp_path: Path) -> None:
    meta_file = tmp_path / "question_catalog_meta.json"
    meta_file.write_text(
        json.dumps(
            {
                "schema_version": "question-catalog-meta/1.0",
                "questions": {
                    "prog.auto.sample_async": {
                        "question_id_vi": "prog.auto.sample_async.vi.v1",
                        "question_id_en": "prog.auto.sample_async.en.v1",
                        "card_title_vi": "Hủy tác vụ asyncio an toàn",
                        "card_summary_vi": "Kiểm soát CancelledError và cleanup tài nguyên.",
                        "card_title_en": "Safe asyncio task cancellation",
                        "card_summary_en": "Handle CancelledError and deterministic cleanup.",
                        "jd_topic_ids": ["topic.python.async_concurrency_gil"],
                        "python_runtime_specific": True,
                        "supported_tracks": ["python_backend"],
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    assert get_card_copy("prog.auto.sample_async.vi.v1", "vi", meta_path=meta_file) == (
        "Hủy tác vụ asyncio an toàn",
        "Kiểm soát CancelledError và cleanup tài nguyên.",
    )
    assert get_card_copy("prog.auto.sample_async.en.v1", "en", meta_path=meta_file) == (
        "Safe asyncio task cancellation",
        "Handle CancelledError and deterministic cleanup.",
    )
    assert QuestionId("prog.auto.sample_async.vi.v1") in get_dynamic_topic_question_ids(
        "topic.python.async_concurrency_gil", "vi", meta_path=meta_file
    )
    assert QuestionId("prog.auto.sample_async.vi.v1") in get_dynamic_python_runtime_specific_ids(
        meta_path=meta_file
    )

    # Verify external java_overrides.json hooks cleanly into java_track_adapter
    java_file = tmp_path / "java_overrides.json"
    java_file.write_text(
        json.dumps(
            {
                "schema_version": "java-overrides/1.0",
                "question_overrides": {
                    "algo.auto.heapq_top_k": {
                        "prompt_vi": "Giải thích PriorityQueue trong Java 17 khi tìm top-k phần tử.",
                        "prompt_en": "Explain Java 17 PriorityQueue invariants for streaming top-k selection.",
                        "code": "PriorityQueue<Integer> pq = new PriorityQueue<>();",
                        "code_language": "java",
                        "starter_code_vi": "// Java PriorityQueue solution",
                        "starter_code_en": "// Java PriorityQueue solution",
                        "constraints_vi": ["Chạy trên Java 17."],
                        "constraints_en": ["Assume Java 17."],
                        "coding_mode": "optional",
                    }
                },
                "criterion_label_overrides": {
                    "auto.heapq_top_k.vi.c1": "Giải thích bất biến min-heap của PriorityQueue"
                },
                "hint_overrides": {},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    catalog, _ = QuestionBankService().validate(DEFAULT_SEED_DIR)
    sample_q = replace(catalog.questions[0], id=QuestionId("algo.auto.heapq_top_k.vi.v1"), language="vi")
    adapted_q = adapt_question_for_track(sample_q, "java_backend", overrides_path=java_file)
    assert "PriorityQueue" in adapted_q.prompt
    assert adapted_q.code_language == "java"

    sample_rubric = catalog.rubrics[0]
    renamed_crit = replace(sample_rubric.criteria[0], id=CriterionId("auto.heapq_top_k.vi.c1"))
    custom_rubric = replace(sample_rubric, criteria=(renamed_crit, *sample_rubric.criteria[1:]))
    adapted_r = adapt_rubric_for_track(
        custom_rubric, "java_backend", language="vi", overrides_path=java_file
    )
    assert adapted_r.criteria[0].label == "Giải thích bất biến min-heap của PriorityQueue"


@pytest.mark.parametrize("category", tuple(CATEGORY_TEMPLATE_SPECS.keys()))
def test_fixture_generator_passes_all_five_gate_layers_per_category(
    tmp_path: Path, category: str
) -> None:
    fetcher = _make_mock_fetcher(DEFAULT_SEED_DIR, tmp_path / "staging")
    candidates = fetcher.select_candidates(count=1, category=category)
    assert len(candidates) == 1
    material = fetcher.fetch_candidate(candidates[0])
    pack = FixtureQuestionPackGenerator().generate(material)

    validator = QuestionPackValidator(
        seed_dir=DEFAULT_SEED_DIR,
        staging_dir=tmp_path / "staging",
        interpreter=FixtureProvider(),
        skip_calibration=False,
    )
    report = validator.validate(pack)
    assert report.passed, [c.to_dict() for c in report.blocking_errors]
    assert {c.layer for c in report.checks} == {1, 2, 3, 4, 5}
    assert len(report.calibration_scores) == 3
    by_tier = {s.tier: s for s in report.calibration_scores}
    assert by_tier["strong"].score_ratio is not None and by_tier["strong"].score_ratio >= 0.70
    assert by_tier["nonsense"].score_ratio is not None and by_tier["nonsense"].score_ratio <= 0.20


def test_five_layer_gate_blocks_corrupted_packs(tmp_path: Path) -> None:
    fetcher = _make_mock_fetcher(DEFAULT_SEED_DIR, tmp_path / "staging")
    # Pick a technical_case pack to test Layer 1 (replay_grounding), Layer 2 (parity), Layer 3 (AST + Java leak), Layer 4 (nonsense)
    case_cand = fetcher.select_candidates(count=1, category="technical_case")[0]
    case_pack = FixtureQuestionPackGenerator().generate(fetcher.fetch_candidate(case_cand))

    # Layer 1: missing replay_grounding on technical_case must fail
    broken_l1_q = dict(case_pack.question_vi)
    broken_l1_q.pop("replay_grounding", None)
    broken_l1 = replace(case_pack, question_vi=broken_l1_q)
    rep_l1 = QuestionPackValidator(seed_dir=DEFAULT_SEED_DIR, skip_calibration=True).validate(broken_l1)
    assert not rep_l1.passed
    assert any(c.layer == 1 and not c.passed for c in rep_l1.checks)

    # Layer 2: bilingual parity mismatch (different difficulty) must fail
    broken_l2_q = dict(case_pack.question_en)
    broken_l2_q["difficulty"] = "foundational" if case_pack.difficulty == "applied" else "applied"
    broken_l2 = replace(case_pack, question_en=broken_l2_q)
    rep_l2 = QuestionPackValidator(seed_dir=DEFAULT_SEED_DIR, skip_calibration=True).validate(broken_l2)
    assert not rep_l2.passed
    assert any(c.layer == 2 and c.name == "bilingual_parity" and not c.passed for c in rep_l2.checks)

    # Layer 3: invalid Python syntax & Python leak in Java override must fail
    algo_cand = fetcher.select_candidates(count=1, category="algorithm_explanation")[0]
    algo_pack = FixtureQuestionPackGenerator().generate(fetcher.fetch_candidate(algo_cand))
    broken_ast_q = dict(algo_pack.question_vi)
    broken_ast_q["code"] = "def broken_fn(:\n    pass"
    broken_java = dict(algo_pack.java_override or {})
    broken_java["code"] = "def leaked_python_func(x: list[str]) -> None:\n    pass"
    broken_l3 = replace(algo_pack, question_vi=broken_ast_q, java_override=broken_java)
    rep_l3 = QuestionPackValidator(seed_dir=DEFAULT_SEED_DIR, skip_calibration=True).validate(broken_l3)
    assert not rep_l3.passed
    assert any(c.layer == 3 and c.name == "code_syntax_ast" and not c.passed for c in rep_l3.checks)
    assert any(c.layer == 3 and c.name == "java_track_leak_guard" and not c.passed for c in rep_l3.checks)

    # Layer 4: broken rubric / evaluator that awards high score to nonsense must fail!
    class _BrokenLenientInterpreter:
        def interpret(self, *, question: Any, rubric: Any, answer_text: str) -> InterpretationBatch:
            snippet = answer_text[: min(20, len(answer_text))]
            return InterpretationBatch(
                observations=tuple(
                    CriterionObservation(
                        criterion_id=c.id,
                        status=CriterionStatus.MET,
                        explanation="Rubber-stamped met",
                        quote=snippet,
                        start_offset=0,
                        end_offset=len(snippet),
                        satisfied_expected_indexes=tuple(range(len(c.expected_evidence))),
                    )
                    for c in rubric.criteria
                ),
                model_id="broken-mock",
                prompt_version="test/1",
                elapsed_ms=1,
            )

    rep_l4 = QuestionPackValidator(
        seed_dir=DEFAULT_SEED_DIR,
        interpreter=_BrokenLenientInterpreter(),
        skip_calibration=False,
    ).validate(case_pack)
    assert not rep_l4.passed
    assert any(c.layer == 4 and not c.passed for c in rep_l4.checks)


def test_end_to_end_weekly_batch_generate_approve_and_sqlite_sync(tmp_path: Path) -> None:
    seed_copy = tmp_path / "seed"
    staging_dir = tmp_path / "staging"
    notices_copy = tmp_path / "THIRD_PARTY_NOTICES.md"
    shutil.copytree(DEFAULT_SEED_DIR, seed_copy)
    shutil.copy2(REPO_ROOT / "docs" / "THIRD_PARTY_NOTICES.md", notices_copy)

    # Pre-seed a simulated production SQLite database with the existing 96 questions
    prod_db = tmp_path / "prod_interview.sqlite3"
    store = SQLiteRepositoryStore(prod_db)
    initial_report = sync_seed_catalog_if_needed(store, seed_dir=seed_copy)
    assert initial_report is not None
    initial_vi_count = len(store.list_approved_questions(role="backend_developer", level="intern_fresher", language="vi"))
    initial_en_count = len(store.list_approved_questions(role="backend_developer", level="intern_fresher", language="en"))

    # Run automated weekly batch of 3 bilingual pairs (vi + en) = 6 questions
    fetcher = _make_mock_fetcher(seed_copy, staging_dir)
    service = QuestionIngestionService(
        seed_dir=seed_copy,
        staging_dir=staging_dir,
        whitelist_path=DEFAULT_WHITELIST_FILE,
        notices_file=notices_copy,
        fetcher=fetcher,
        generator=FixtureQuestionPackGenerator(),
        interpreter=FixtureProvider(),
        skip_calibration=False,
    )
    batch = service.generate_batch(count=3, category="all")
    assert len(batch.verified_packs) == 3
    assert len(batch.rejected_packs) == 0
    assert len(batch.saved_paths) == 3

    pr_md = render_pr_summary(batch)
    assert "3 cặp (6 câu hỏi)" in pr_md
    assert "Layer 4 Calibration" in pr_md
    assert "approve --all-verified --reviewer" in pr_md

    # Reject self-review (curator_id == reviewer_id)
    with pytest.raises(ApprovalError, match="must differ from curator_id"):
        service.approve_packs(reviewer_id="auto-ingestion-bot", all_verified=True)

    # Independent human approval promotes all 3 pairs atomically into seed_copy
    approval = service.approve_packs(reviewer_id="nkphuc-reviewer", all_verified=True)
    assert len(approval.promoted_pack_ids) == 3
    assert len(approval.added_question_ids) == 6
    assert len(service.list_staged_packs()) == 0
    assert len(list((staging_dir / "approved").glob("*.json"))) == 3

    # Verify sync_seed_catalog_if_needed auto-detects and imports the 6 new questions into existing DB!
    sync_report = sync_seed_catalog_if_needed(store, seed_dir=seed_copy)
    assert sync_report is not None
    assert sync_report.blocked is False
    assert sync_report.imported["questions"] == 6
    assert sync_report.imported["rubrics"] == 6

    new_vi_count = len(store.list_approved_questions(role="backend_developer", level="intern_fresher", language="vi"))
    new_en_count = len(store.list_approved_questions(role="backend_developer", level="intern_fresher", language="en"))
    assert new_vi_count == initial_vi_count + 3
    assert new_en_count == initial_en_count + 3

    # Verify decoupled hints & notices were updated automatically
    hint_svc = HintService(hints_path=seed_copy / "question_hints.json")
    for qid in approval.added_question_ids:
        assert len(hint_svc.get_hints_for_question(qid)) == 3
    notices_after = notices_copy.read_text(encoding="utf-8")
    for sid in approval.added_source_ids:
        assert sid in notices_after


def test_github_workflows_configured_for_weekly_three_pair_updates(tmp_path: Path) -> None:
    import importlib.util

    weekly = (REPO_ROOT / ".github" / "workflows" / "weekly-question-bank-update.yml").read_text(
        encoding="utf-8"
    )
    assert 'default: "3"' in weekly
    assert "workflow_dispatch:" in weekly
    assert "GEMINI_API_KEY" in weekly
    assert "source.service.question_ingestion_service" in weekly
    assert "gh pr create" in weekly
    assert "git fetch origin dev" in weekly
    assert 'git checkout -b "${BRANCH}" origin/dev' in weekly
    assert "--base dev" in weekly
    assert "secrets.AUTO_PR_TOKEN || secrets.GITHUB_TOKEN" in weekly
    assert "GITHUB_STEP_SUMMARY" in weekly
    assert "compare/dev..." in weekly

    deploy_dev = (REPO_ROOT / ".github" / "workflows" / "deploy-dev.yml").read_text(
        encoding="utf-8"
    )
    assert "WEEKLY_CRON_TOKEN" in deploy_dev
    assert "WEEKLY_CRON_UTC" in deploy_dev
    assert "53 4 * * 1" in deploy_dev
    assert "sync_weekly_cron.py" in deploy_dev

    trigger_sh = (REPO_ROOT / "deploy" / "gcp" / "trigger_weekly_questions.sh").read_text(
        encoding="utf-8"
    )
    assert "/dispatches" in trigger_sh
    assert "WEEKLY_CRON_TOKEN" in trigger_sh

    sync_path = REPO_ROOT / "deploy" / "gcp" / "sync_weekly_cron.py"
    spec = importlib.util.spec_from_file_location("sync_weekly_cron", sync_path)
    assert spec is not None and spec.loader is not None
    sync_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync_mod)

    env_file = tmp_path / "weekly-cron.env"
    cron_file = tmp_path / "user.crontab"
    summary = sync_mod.sync_weekly_cron_files(
        token="ghp_synthetic_test_token_12345",
        repo="pmai4118-ux/Computational_thinking_proj",
        workflow="weekly-question-bank-update.yml",
        ref="dev",
        cron_schedule="55 4 * * 1",
        env_file=env_file,
        install_crontab=False,
        crontab_preview_file=cron_file,
    )
    assert summary["cron_schedule"] == "55 4 * * 1"
    env_text = env_file.read_text(encoding="utf-8")
    assert "WEEKLY_CRON_TOKEN='ghp_synthetic_test_token_12345'" in env_text
    assert "\r\n" not in env_text
    cron_text = cron_file.read_text(encoding="utf-8")
    assert "55 4 * * 1 /bin/bash /opt/interviewus/deploy/gcp/trigger_weekly_questions.sh\n" in cron_text
    assert "ghp_synthetic_test_token_12345" not in cron_text

    with pytest.raises(ValueError, match="Invalid 5-field POSIX cron"):
        sync_mod.sync_weekly_cron_files(
            token="ghp_test",
            repo="pmai4118-ux/Computational_thinking_proj",
            cron_schedule="55 4 * * 1; rm -rf /",
            env_file=env_file,
            install_crontab=False,
            crontab_preview_file=cron_file,
        )

    pr_gate = (REPO_ROOT / ".github" / "workflows" / "validate-question-bank.yml").read_text(
        encoding="utf-8"
    )
    assert "pull_request:" in pr_gate
    assert "source.service.question_bank_service" in pr_gate
    assert "source.service.question_ingestion_service validate" in pr_gate


def test_gemini_rest_calibration_interpreter_conforms_to_protocol(tmp_path: Path) -> None:
    fetcher = _make_mock_fetcher(DEFAULT_SEED_DIR, tmp_path / "staging")
    cand = fetcher.select_candidates(count=1, category="technical_case")[0]
    pack = FixtureQuestionPackGenerator().generate(fetcher.fetch_candidate(cand))

    def fake_gemini_post(_url: str, body: dict[str, Any], _timeout: float) -> dict[str, Any]:
        prompt_text = body["contents"][0]["parts"][0]["text"]
        # Determine tier from calibration answer text
        is_nonsense = "cà phê sữa đá" in prompt_text or "pizza" in prompt_text
        is_partial = "người dùng" in prompt_text and "rollback" not in prompt_text
        criteria_ids = [c["id"] for c in pack.question_vi["rubric"]["criteria"]]
        criteria_out: dict[str, Any] = {}
        for idx, cid in enumerate(criteria_ids):
            if is_nonsense:
                criteria_out[cid] = {
                    "status": "unmet",
                    "quote": None,
                    "observation": "Answer is completely off-topic.",
                    "explanation": "Off-topic weather/coffee text.",
                    "unresolved_reason": None,
                    "satisfied_expected_indexes": [],
                }
            elif is_partial:
                criteria_out[cid] = {
                    "status": "unmet",
                    "quote": None,
                    "observation": "Mentions concurrency superficially." if idx == 0 else "Missing solution and tests.",
                    "explanation": "Partial answer." if idx == 0 else "Unmet criterion.",
                    "unresolved_reason": None,
                    "satisfied_expected_indexes": [0] if idx == 0 else [],
                }
            else:
                criteria_out[cid] = {
                    "status": "met",
                    "quote": "bảo toàn bất biến dữ liệu",
                    "observation": None,
                    "explanation": "Thoroughly covers all expected evidence.",
                    "unresolved_reason": None,
                    "satisfied_expected_indexes": [0, 1],
                }
        return {
            "candidates": [
                {"content": {"parts": [{"text": json.dumps({"criteria": criteria_out}, ensure_ascii=False)}]}}
            ]
        }

    interp = GeminiRestEvidenceInterpreter(api_key="test-fake-key", http_post_json=fake_gemini_post)
    validator = QuestionPackValidator(
        seed_dir=DEFAULT_SEED_DIR,
        interpreter=interp,
        skip_calibration=False,
    )
    report = validator.validate(pack)
    assert report.passed, [c.to_dict() for c in report.blocking_errors]
    scores = {s.tier: s.score_ratio for s in report.calibration_scores}
    assert scores["strong"] == 1.0
    assert 0.0 < (scores["partial"] or 0.0) < 1.0
    assert scores["nonsense"] == 0.0


def test_cli_list_validate_and_approve_roundtrip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    seed_copy = tmp_path / "seed"
    staging_dir = tmp_path / "staging"
    notices_copy = tmp_path / "THIRD_PARTY_NOTICES.md"
    shutil.copytree(DEFAULT_SEED_DIR, seed_copy)
    shutil.copy2(REPO_ROOT / "docs" / "THIRD_PARTY_NOTICES.md", notices_copy)

    # Seed one staged verified pack using mock fetcher + fixture generator
    fetcher = _make_mock_fetcher(seed_copy, staging_dir)
    svc = QuestionIngestionService(
        seed_dir=seed_copy,
        staging_dir=staging_dir,
        whitelist_path=DEFAULT_WHITELIST_FILE,
        notices_file=notices_copy,
        fetcher=fetcher,
        generator=FixtureQuestionPackGenerator(),
        interpreter=FixtureProvider(),
    )
    batch = svc.generate_batch(count=1, category="programming_knowledge")
    assert len(batch.verified_packs) == 1

    base_args = [
        "--seed-dir",
        str(seed_copy),
        "--staging-dir",
        str(staging_dir),
        "--notices-file",
        str(notices_copy),
    ]
    assert ingestion_cli_main([*base_args, "list"]) == 0
    list_out = json.loads(capsys.readouterr().out)
    assert list_out["total"] == 1
    assert list_out["packs"][0]["status"] == "verified_draft"

    assert ingestion_cli_main([*base_args, "validate", "--evaluator", "fixture"]) == 0
    val_out = json.loads(capsys.readouterr().out)
    assert val_out["validated"] == 1
    assert val_out["all_passed"] is True

    assert (
        ingestion_cli_main(
            [*base_args, "approve", "--all-verified", "--reviewer", "cli-human-reviewer"]
        )
        == 0
    )
    app_out = json.loads(capsys.readouterr().out)
    assert app_out["approved"] is True
    assert len(app_out["added_question_ids"]) == 2


def test_gemini_rest_404_automatic_model_fallback() -> None:
    from io import BytesIO
    from urllib.error import HTTPError
    from source.service.question_pack_generator import gemini_rest_generate_json

    seen_urls: list[str] = []

    def fake_post(url: str, _body: dict[str, Any], _timeout: float) -> dict[str, Any]:
        seen_urls.append(url)
        if "gemini-2.5-flash:" in url:
            raise HTTPError(url, 404, "Not Found", {}, BytesIO(b'{"error":{"code":404}}'))
        return {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}

    res, resolved = gemini_rest_generate_json(
        api_key="fake-key",
        model_id="gemini-2.5-flash",
        body={"contents": []},
        timeout=10.0,
        post_json_fn=fake_post,
    )
    assert resolved == "gemini-3.5-flash-lite"
    assert len(seen_urls) == 2
    assert res["candidates"]



