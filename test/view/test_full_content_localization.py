"""Presentation-only localization across bank, original sessions and evaluations."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from source.config import load_settings
from source.main import create_app
from source.Model.ids import SessionId
from source.Model.interview import SessionKind
from source.service.content_localization_service import bank, catalog, families, present, translate, remember_feedback
import source.service.content_localization_service as localization
from source.service.question_bank_service import QuestionBankService


@pytest.fixture
def client(tmp_path):
    app = create_app(settings=load_settings({'EVALUATION_PROVIDER': 'fixture', 'DATABASE_PATH': str(tmp_path / 'full-language.sqlite3')}))
    with TestClient(app) as session:
        registered = session.post('/auth/register', headers={'Origin': 'http://testserver'}, data={
            'display_name': 'Language regression', 'email': 'language-check@example.test',
            'password': 'Test-User!2026-Strong', 'password_confirm': 'Test-User!2026-Strong', 'next': '/setup',
        })
        assert registered.status_code == 200
        yield session


def test_manifest_and_all_question_prompts_have_both_presentations():
    seed, issues = QuestionBankService().validate()
    assert not issues
    questions = {str(item.id): item for item in seed.questions}
    expected_families = sum(1 for item in seed.questions if item.language == 'vi')
    assert expected_families >= 48
    assert len(families()) == expected_families
    for family in families():
        assert set(family['variants']) == {'vi', 'en'}
        assert family['english_display_adaptation_only'] is False
        for locale, ref in family['variants'].items():
            source = questions[ref['id']]
            assert source.version == ref['version']
            other = 'vi' if locale == 'en' else 'en'
            assert translate(source.prompt, other) != source.prompt
            assert translate(translate(source.prompt, other), locale) == source.prompt


def test_detached_payload_preserves_answers_quotes_ids_scores_and_input():
    vi = next(iter(catalog('public')['en']))
    payload = {'question': {'id': 'original.id', 'version': 3, 'prompt': vi},
               'answer_text': vi, 'current_draft': vi, 'score': 0, 'total_score': None,
               'response_text': vi, 'outcome_quote': vi,
               'evidence': [{'quote': vi, 'start_offset': 0, 'end_offset': len(vi)}]}
    before = deepcopy(payload)
    shown = present(payload, 'en')
    assert shown['question']['prompt'] != vi
    assert shown['answer_text'] == shown['current_draft'] == vi
    assert shown['response_text'] == shown['outcome_quote'] == vi
    assert shown['evidence'] == payload['evidence']
    assert shown['score'] == 0 and shown['total_score'] is None
    assert shown['question']['id'] == 'original.id' and shown['question']['version'] == 3
    assert payload == before


def test_bank_follows_display_locale_but_raw_api_remains_compatible(client):
    seed, _ = QuestionBankService().validate()
    expected_total = len(seed.questions)
    expected_families = sum(1 for item in seed.questions if item.language == 'vi')
    assert client.get('/api/questions').json()['total'] == expected_total
    for locale in ('vi', 'en', 'vi'):
        response = client.get('/api/questions', headers={'X-Display-Locale': locale})
        assert response.headers['content-language'] == locale
        assert 'X-Display-Locale' in response.headers['vary']
        assert int(response.headers['content-length']) == len(response.content)
        result = response.json()
        assert result['total'] == len(result['questions']) == expected_families
        assert all(item['display_language'] == locale for item in result['questions'])
        assert len({item['id'] for item in result['questions']}) == expected_families
        if locale == 'en':
            assert all(not localization.VI_TEXT.search(label) for item in result['questions'] for label in item['skill_labels'])
        html = client.get(f'/question-bank?lang={locale}&question_language=vi').text
        assert f'data-question-display-language="{locale}"' in html
        assert html.count('class="qb-card"') == expected_families
        assert 'id="qb-language"' not in html


def test_session_source_is_immutable_when_display_locale_changes(client):
    created = client.post('/api/sessions', json={'language': 'en'})
    assert created.status_code == 201
    session = created.json()
    sid = session['session_id']
    original = session['current_question']
    text = 'Keep my original draft 🧪. Không tự dịch bài tôi viết.'
    assert client.put(f'/api/sessions/{sid}/draft', json={'question_id': original['id'], 'question_version': original['version'], 'text': text}).status_code == 200
    for locale in ('vi', 'en', 'vi'):
        shown = client.get(f'/api/sessions/{sid}', headers={'X-Display-Locale': locale}).json()
        assert shown['current_question']['id'] == original['id']
        assert shown['current_question']['version'] == original['version']
        assert shown['current_question']['language'] == 'en'
        assert shown['current_question']['prompt'] == translate(original['prompt'], locale)
        assert shown['current_draft'] == text
        html = client.get(f'/sessions/{sid}?lang={locale}').text
        assert '<html lang="'+locale+'">' in html
    raw = client.get(f'/api/sessions/{sid}').json()
    assert raw['current_question'] == original
    assert raw['current_draft'] == text


def test_private_translation_corpus_is_not_bootstrapped_or_returned_in_preview(client):
    html = client.get('/').text
    bootstrap = html.split('<script id="ui-i18n" type="application/json">', 1)[1].split('</script>', 1)[0]
    data = json.loads(bootstrap)
    assert data['content'] == catalog('public')
    assert 'assessment' not in data
    client.cookies.clear()
    question_id = next(iter(families()))['variants']['vi']['id']
    response = client.get(f'/api/questions/{question_id}/preview', headers={'X-Display-Locale': 'en'})
    assert response.status_code == 200
    assert 'rubric' not in response.json()
    assert 'hints' not in response.json()


def test_display_header_cannot_bypass_session_ownership(client):
    sid = client.post('/api/sessions', json={'language': 'vi'}).json()['session_id']
    client.cookies.clear()
    response = client.get(f'/api/sessions/{sid}', headers={'X-Display-Locale': 'en'})
    assert response.status_code == 401
    assert 'current_question' not in response.json()
    assert client.post('/auth/register', headers={'Origin': 'http://testserver'}, data={
        'display_name': 'Another owner', 'email': 'another-owner@example.test',
        'password': 'Test-User!2026-Strong', 'password_confirm': 'Test-User!2026-Strong',
    }).status_code == 200
    assert client.get(f'/api/sessions/{sid}', headers={'X-Display-Locale': 'vi'}).status_code == 403


def test_feedback_cache_is_local_and_missing_translation_retains_separate_original(tmp_path, monkeypatch):
    monkeypatch.setattr(localization, 'FEEDBACK_CACHE', tmp_path / 'cache')
    localization._prose_parts.cache_clear()
    source = 'A unique English assessment about a synthetic answer.'
    missing = present({'explanation': source, 'score': 2}, 'vi')
    assert missing['translation_originals']['explanation'] == source
    assert 'Bản dịch' in missing['explanation']
    remember_feedback(source, {'en': source, 'vi': 'Nhận xét tiếng Việt về bài kiểm thử tổng hợp.'})
    shown = present({'explanation': source, 'score': 2}, 'vi')
    assert shown['explanation'] == 'Nhận xét tiếng Việt về bài kiểm thử tổng hợp.'
    assert 'translation_originals' not in shown
    assert shown['score'] == 2
    assert len(list((tmp_path / 'cache').glob('*.json'))) == 1
    original = "Nhận xét tổng hợp giữ chuỗi 'đấ' của dữ liệu kiểm thử."
    english = "Synthetic feedback retains the input literal 'đấ'."
    remember_feedback(original, {'vi': original, 'en': english})
    assert present({'explanation': original}, 'en')['explanation'] == english
    composed = present({'message': '1/2 điểm. ' + original, 'score': 1}, 'en')
    assert composed['message'] == '1/2 points. ' + english
    assert 'translation_originals' not in composed
    localization._prose_parts.cache_clear()


def test_all_learning_prose_is_translated_without_changing_ids_or_urls():
    for file in Path('data/learning').glob('*.json'):
        raw = json.loads(file.read_text(encoding='utf-8'))
        shown = present(raw, 'en', assessment=False)
        assert shown['title'] != raw['title']
        for source, target in zip(raw['lessons'], shown['lessons']):
            assert source['id'] == target['id']
            assert source['prerequisite_ids'] == target['prerequisite_ids']
            for a, b in zip(source['practices'], target['practices']):
                assert a['instructions'] != b['instructions']
                assert a['resource_ids'] == b['resource_ids']
        for source, target in zip(raw['resources'], shown['resources']):
            assert source['url'] == target['url']
        def untranslated(value):
            if isinstance(value, dict):
                return any(untranslated(item) for key, item in value.items() if key not in localization.PROTECTED_FIELDS)
            if isinstance(value, list):
                return any(untranslated(item) for item in value)
            return isinstance(value, str) and bool(localization.VI_TEXT.search(value))
        assert not untranslated(shown), file


def test_decision_replay_hub_and_standalone_run_localize_in_english(client):
    hub_res = client.get('/replays?lang=en')
    assert hub_res.status_code == 200
    assert '<html lang="en">' in hub_res.text
    assert 'case.bt.cursor_vs_offset_pagination.en.v1' in hub_res.text
    assert 'Inventory race condition with 1 item remaining' in hub_res.text
    assert 'replay-case-card__summary" data-md-inline>' in hub_res.text
    assert 'API bảng tin' not in hub_res.text

    run_res = client.post('/api/replays/cases/case.bt.cursor_vs_offset_pagination.en.v1/runs')
    assert run_res.status_code == 201
    detail = run_res.json()
    assert detail['generation_status'] == 'ready'
    assert detail['demo_mode_label'] == 'Sample simulation (Fixture — no AI call)'
    assert not any(localization.VI_TEXT.search(node['title']) for node in detail['nodes'])
    assert not any(localization.VI_TEXT.search(node['situation']) for node in detail['nodes'])

    custom_res = client.post(
        f"/api/replays/runs/{detail['run_id']}/custom-branch",
        json={
            'parent_node_id': detail['root_node_id'],
            'proposal_text': 'Use keyset pagination WHERE id < last_id ORDER BY id DESC LIMIT 20.',
        },
    )
    assert custom_res.status_code == 200
    custom_detail = custom_res.json()
    active = next(n for n in custom_detail['nodes'] if n['id'] == custom_detail['active_node_id'])
    assert active['origin'] == 'custom_user_branch'
    assert not localization.VI_TEXT.search(active['title'])
    assert not localization.VI_TEXT.search(active['situation'])


def test_deterministic_feedback_and_fixture_explanations_localize_to_english_without_placeholder(
    client,
):
    localization._prose_parts.cache_clear()
    created = client.post('/api/sessions', json={'language': 'en'}).json()
    sid = created['session_id']
    total = created['progress']['total_questions']
    session = created
    answers = []
    for idx in range(total):
        q = session['current_question']
        text = 'tệp đính kèm' if idx == 0 else 'Short incomplete answer.'
        saved = client.post(
            f'/api/sessions/{sid}/answers',
            json={
                'question_id': q['id'],
                'question_version': q['version'],
                'client_submission_id': f'en-loc-{idx}',
                'text': text,
            },
        ).json()['answer']
        answers.append(saved)
        session = client.post(
            f'/api/sessions/{sid}/next', json={'from_question_index': idx}
        ).json()

    from test.fixtures.session_flow import wait_for_evaluation_queue
    wait_for_evaluation_queue(client.app)

    for idx in (0, 1):
        ev = client.get(
            f"/api/sessions/{sid}/answers/{answers[idx]['answer_id']}/evaluations/1",
            headers={'X-Display-Locale': 'en'},
        ).json()
        for fb in ev['feedback_items']:
            assert 'A translation of this feedback is not available yet' not in fb['message']
            assert not localization.VI_TEXT.search(fb['message'])
            if fb['suggestion']:
                assert 'A translation of this feedback is not available yet' not in fb['suggestion']
                assert not localization.VI_TEXT.search(fb['suggestion'])


@pytest.mark.parametrize('session_kind', [SessionKind.PRACTICE_SINGLE, SessionKind.STANDARD])
def test_quick_practice_constraints_follow_display_locale_in_workspace_and_saved_review(client, session_kind):
    seed, issues = QuestionBankService().validate()
    assert not issues
    original_constraints = (
        "Xét trình thông dịch chuẩn CPython 3.11.",
        "Phân biệt rõ tác vụ CPU-bound và I/O-bound cùng cơ chế giải phóng GIL.",
    )
    expected_en = [
        "Assume standard CPython 3.11.",
        "Contrast CPU-bound vs I/O-bound behavior and GIL release.",
    ]
    question = next(item for item in seed.questions if item.constraints == original_constraints)
    started = client.post(f"/api/questions/{question.id}/practice")
    assert started.status_code == 200
    sid = started.json()["session_id"]
    if session_kind == SessionKind.STANDARD:
        # Legacy practice rows received the default `standard` kind during migration.
        repository = client.app.state.container.session_repo
        stored = repository.get_session(SessionId(sid))
        assert stored is not None
        repository.update_session(replace(stored, session_kind=session_kind))
    session = client.get(f"/api/sessions/{sid}").json()
    current = session["current_question"]
    assert current["constraints"] == list(original_constraints)

    workspace = client.get(f"/sessions/{sid}?lang=en")
    assert workspace.status_code == 200
    for constraint in expected_en:
        assert constraint in workspace.text

    # User-authored text matching a source constraint remains verbatim.
    answer_text = "**Bài kiểm thử** " + original_constraints[0]
    submitted = client.post(f"/api/sessions/{sid}/answers", json={
        "question_id": current["id"], "question_version": current["version"],
        "client_submission_id": "constraints-locale-regression", "text": answer_text,
    })
    assert submitted.status_code == 201
    aid = submitted.json()["answer"]["answer_id"]
    assert client.post(f"/api/sessions/{sid}/next", json={"from_question_index": 0}).status_code == 200
    assert client.post(f"/api/sessions/{sid}/answers/{aid}/evaluate", json={"answer_revision": 1}).status_code == 200

    path = f"/api/sessions/{sid}/answers/{aid}/evaluations/1"
    english = client.get(path, headers={"X-Display-Locale": "en"})
    assert english.status_code == 200
    assert english.json()["result"]["question_constraints"] == expected_en
    assert english.json()["result"]["answer_text"] == answer_text

    vietnamese = client.get(path, headers={"X-Display-Locale": "vi"}).json()["result"]
    assert vietnamese["question_constraints"] == list(original_constraints)
    canonical = client.get(path).json()["result"]
    assert canonical["question_constraints"] == list(original_constraints)
    assert canonical["answer_text"] == answer_text

    result_page = client.get(f"/sessions/{sid}/answers/{aid}/result?lang=en")
    assert result_page.status_code == 200
    for constraint in expected_en:
        assert constraint in result_page.text
