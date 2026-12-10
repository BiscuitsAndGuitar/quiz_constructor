import json
import runpy
from pathlib import Path
from datetime import datetime, timedelta
from copy import deepcopy
import pytest
import httpx
from pydantic import SecretStr
from sqlalchemy import select, func, text
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.config import settings
from app.main import app
from app.models import AiRequest, AiRequestType, Form, Block, Question, QuestionChoice
from app.services.ai_client import AiResponse, AiUnavailableError, get_ai_client
from app.services import ai_forms
from app.services.form_validation import publication_problems
from test_forms import users, headers
from test_roles import administrator


class FakeClient:
    def __init__(self):
        self.answers = []
        self.calls = []

    def generate(self, system, message):
        self.calls.append((system, message))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return AiResponse(answer, 12, 34, 56)


@pytest.fixture
def ai(monkeypatch):
    for key, value in {"AI_ENABLED": True, "AI_BASE_URL": "https://example.invalid", "AI_MODEL": "fake",
                       "AI_API_KEY": SecretStr("test-secret-never-return"), "AI_DAILY_LIMIT": 20}.items():
        monkeypatch.setattr(settings, key, value)
    fake = FakeClient()
    app.dependency_overrides[get_ai_client] = lambda: fake
    # TestClient работает через собственный транспорт; любое настоящее HTTP-подключение запрещено.
    def no_network(*args, **kwargs):
        raise AssertionError("Тест пытается обратиться к сети")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", no_network)
    yield fake
    app.dependency_overrides.pop(get_ai_client, None)


def structure(is_test=False):
    questions = []
    for kind in ['single', 'multiple', 'text']:
        question = {'type': kind, 'text': 'Вопрос ' + kind, 'is_answer_required': True}
        if kind != 'text':
            question['options'] = [{'text': 'Да'}, {'text': 'Нет'}]
        if is_test:
            question['points'] = 3
            if kind != 'text':
                question['options'][0]['is_correct'] = True
            else:
                question['correct_text_answers'] = ['Москва']
            if kind == 'multiple':
                question['allow_partial_scoring'] = True
        questions.append(question)
    return {'title': 'Форма ИИ', 'description': 'Описание', 'blocks': [{'title': 'Блок', 'questions': questions}]}


def post(client, uid, **changes):
    return client.post('/ai/generate-form', headers=headers(uid), json={
        'prompt': 'Тема формы: учебный опрос', 'is_test': False, **changes})


def logs(db):
    return db.scalars(select(AiRequest).order_by(AiRequest.id)).all()


@pytest.mark.parametrize('is_test', [False, True])
def test_success(client, db_session, users, ai, is_test):
    ai.answers = [json.dumps(structure(is_test))]
    result = post(client, users[0], is_test=is_test)
    assert result.status_code == 201, result.text
    data = result.json()
    assert data['questions_count'] == 3
    assert data['warnings'] == ['Запрошено 8 вопросов, ИИ вернул 3']
    form = db_session.get(Form, data['form_id'])
    assert form.author_id == users[0] and not form.is_published
    saved = client.get(f'/forms/{form.id}', headers=headers(users[0])).json()
    assert publication_problems(saved) == []
    assert not saved['requires_login'] and not saved['take_by_blocks']
    assert saved['time_limit_minutes'] is None
    questions = saved['blocks'][0]['questions']
    assert [q['type'] for q in questions] == ['single', 'multiple', 'text']
    if is_test:
        assert [q['points'] for q in questions] == [3, 3, 3]
        assert questions[0]['options'][0]['is_correct'] is True
        assert questions[1]['allow_partial_scoring'] is True
        assert questions[2]['correct_text_answers'] == ['Москва']
        assert saved['grading_scale'] == []
    ai.answers = ['{"allowed":true,"reason":""}']
    assert client.post(f'/forms/{form.id}/publish', headers=headers(users[0])).status_code == 200
    row = logs(db_session)[0]
    assert row.is_success and row.form_id == form.id and row.error_text is None
    assert (row.input_tokens, row.output_tokens, row.duration_ms) == (12, 34, 56)
    assert 'Тема формы' not in row.details and 'Вопрос' not in row.details
    assert 'Тема формы: учебный опрос' in ai.calls[0][1]
    assert 'Тема формы' not in ai.calls[0][0]


@pytest.mark.parametrize('wrap', ['```json\n{}\n```', 'Пояснение до {} и после'])
def test_json_wrappers(client, users, ai, wrap):
    ai.answers = [wrap.format(json.dumps(structure()))]
    assert post(client, users[0]).status_code == 201
    assert len(ai.calls) == 1


def test_warnings(client, users, ai):
    data = structure(True)
    data['title'] = 'Я' * 300
    data['blocks'][0]['questions'][0]['options'][0]['text'] = 'А' * 600
    data['blocks'][0]['questions'][0]['points'] = 0
    data['blocks'][0]['questions'][1]['points'] = 10
    data['blocks'][0]['questions'] *= 8
    ai.answers = [json.dumps(data)]
    result = post(client, users[0], is_test=True, question_count=3)
    assert result.status_code == 201, result.text
    assert result.json()['questions_count'] == 3
    assert len(result.json()['title']) == 255
    assert any('лишние' in value for value in result.json()['warnings'])
    saved = client.get(f"/forms/{result.json()['form_id']}", headers=headers(users[0])).json()
    assert [q['points'] for q in saved['blocks'][0]['questions']] == [1, 5, 3]
    assert len(saved['blocks'][0]['questions'][0]['options'][0]['text']) == 500


@pytest.mark.parametrize('bad', ['', 'текст без JSON', '[]', '{"blocks": []}',
    '{"blocks":[{"questions":[{"type":"unknown","text":"Вопрос"}]}]}',
    '{"blocks":[{"questions":[{"type":"text","text":""}]}]}'])
def test_bad_twice(client, db_session, users, ai, bad):
    ai.answers = [bad, bad]
    result = post(client, users[0])
    assert result.status_code == 502
    for model in [Form, Block, Question, QuestionChoice]:
        assert db_session.scalar(select(func.count()).select_from(model)) == 0
    assert len(logs(db_session)) == 2
    assert all(not row.is_success and row.form_id is None for row in logs(db_session))


def test_retry_and_limit_not_rechecked(client, db_session, users, ai, monkeypatch):
    monkeypatch.setattr(settings, 'AI_DAILY_LIMIT', 1)
    ai.answers = ['bad', json.dumps(structure())]
    assert post(client, users[0]).status_code == 201
    assert [row.is_success for row in logs(db_session)] == [False, True]
    assert post(client, users[0]).json() == {'detail': 'Лимит запросов к ИИ исчерпан', 'limit': 1, 'used': 2}
    assert len(ai.calls) == 2


def test_single_without_correct(client, db_session, users, ai):
    data = structure(True)
    data['blocks'][0]['questions'][0]['options'][0]['is_correct'] = False
    ai.answers = [json.dumps(data)] * 2
    assert post(client, users[0], is_test=True).status_code == 502
    assert len(logs(db_session)) == 2


def test_publication_failure_rolls_back_but_keeps_logs(client, db_session, users, ai, monkeypatch):
    monkeypatch.setattr(ai_forms, 'publication_problems', lambda form: ['Ошибка полноты'])
    ai.answers = [json.dumps(structure())] * 2
    assert post(client, users[0]).status_code == 502
    assert db_session.scalar(select(func.count(Form.id))) == 0
    assert db_session.scalar(select(func.count(Question.id))) == 0
    assert len(logs(db_session)) == 2


def test_provider_failure_and_limits(client, db_session, users, ai, monkeypatch, caplog):
    monkeypatch.setattr(settings, 'AI_DAILY_LIMIT', 1)
    ai.answers = [AiUnavailableError()]
    result = post(client, users[0])
    assert result.status_code == 503
    row = logs(db_session)[0]
    assert not row.is_success and row.form_id is None
    assert 'test-secret-never-return' not in result.text + row.error_text + row.details + caplog.text
    assert post(client, users[0]).status_code == 429
    limits = client.get('/ai/limits', headers=headers(users[0])).json()
    assert limits == {'enabled': True, 'daily_limit': 1, 'used': 1, 'remaining': 0}
    row.created_at = datetime.utcnow() - timedelta(hours=24, seconds=1)
    db_session.commit()
    assert client.get('/ai/limits', headers=headers(users[0])).json()['used'] == 0
    assert len(ai.calls) == 1


@pytest.mark.parametrize('field,value', [('AI_ENABLED', False), ('AI_API_KEY', SecretStr('')), ('AI_MODEL', ''), ('AI_BASE_URL', '')])
def test_disabled(client, db_session, users, ai, monkeypatch, field, value):
    monkeypatch.setattr(settings, field, value)
    assert client.get('/ai/limits', headers=headers(users[0])).json()['enabled'] is False
    assert post(client, users[0]).status_code == 503
    assert not logs(db_session) and not ai.calls


def test_roles(client, users, administrator, ai):
    for auth, expected in [({}, 401), (headers(users[2]), 403), (headers(administrator.id), 403)]:
        assert client.get('/ai/limits', headers=auth).status_code == expected
        assert client.post('/ai/generate-form', headers=auth, json={}).status_code == expected
    assert not ai.calls


@pytest.mark.parametrize('change', [{'prompt': 'short'}, {'prompt': 'x' * 2001}, {'question_count': 2}, {'question_count': 21}, {'question_count': True}])
def test_validation(client, users, ai, change):
    assert post(client, users[0], **change).status_code == 422
    assert not ai.calls


def test_missing_type(client, users, ai):
    assert client.post('/ai/generate-form', headers=headers(users[0]), json={'prompt': 'Описание формы'}).status_code == 422


def test_migration(db_session):
    migration = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'alembic/versions/0006_ai_requests.py'))
    connection = db_session.connection()
    savepoint = connection.begin_nested()
    try:
        with Operations.context(MigrationContext.configure(connection)):
            migration['downgrade']()
            assert connection.scalar(text("SELECT to_regclass('ai_requests')")) is None
            migration['upgrade']()
            assert set(connection.scalars(text('SELECT code FROM ai_request_types'))) == {'generate_form', 'moderate_form', 'review_results'}
    finally:
        savepoint.rollback()


def test_one_question_fallback_and_untrusted_fields(client, db_session, users, ai):
    data = structure()
    data.pop('title')
    data.update(is_test=True, author_id=users[1], is_published=True, requires_login=True)
    data['blocks'][0]['questions'] = [data['blocks'][0]['questions'][2]]
    question = data['blocks'][0]['questions'][0]
    question.update(key='foreign', image_id=999, condition={'items': []}, finish_rules=[{}])
    ai.answers = [json.dumps(data)]
    result = post(client, users[0])
    assert result.status_code == 201, result.text
    assert result.json()['title'] == 'Форма, созданная ИИ'
    assert result.json()['questions_count'] == 1
    assert result.json()['warnings'] == ['Запрошено 8 вопросов, ИИ вернул 1']
    form = db_session.get(Form, result.json()['form_id'])
    assert form.author_id == users[0] and not form.is_test and not form.is_published and not form.requires_login
    saved = client.get(f'/forms/{form.id}', headers=headers(users[0])).json()['blocks'][0]['questions'][0]
    assert saved['key'] != 'foreign' and saved['image'] is None
    assert not saved.get('condition') and not saved.get('finish_rules')
    assert client.delete(f'/forms/{form.id}', headers=headers(users[0])).status_code == 204
    db_session.expire_all()
    assert len(logs(db_session)) == 1 and logs(db_session)[0].form_id is None


def test_limits_count_all_types_and_only_this_user(client, db_session, users, ai, monkeypatch):
    monkeypatch.setattr(settings, 'AI_DAILY_LIMIT', 3)
    for code, uid, age in [('generate_form', users[0], 1), ('moderate_form', users[0], 1),
                           ('review_results', users[0], 25), ('review_results', users[1], 1)]:
        db_session.add(AiRequest(user_id=uid, request_type_id=db_session.scalar(select(AiRequestType.id).where(AiRequestType.code == code)),
            is_success=False, error_text='Ошибка', duration_ms=0, details='Проверка', created_at=datetime.utcnow() - timedelta(hours=age)))
    db_session.commit()
    assert client.get('/ai/limits', headers=headers(users[0])).json() == {'enabled': True, 'daily_limit': 3, 'used': 1, 'remaining': 2}


@pytest.mark.parametrize('change', ['unknown-list', 'no-options', 'nine-options', 'zero-questions', 'no-text-answer', 'fractional-points'])
def test_other_invalid_structures(client, db_session, users, ai, change):
    data = structure(True)
    questions = data['blocks'][0]['questions']
    if change == 'unknown-list': questions[0]['type'] = []
    if change == 'no-options': questions[0]['options'] = []
    if change == 'nine-options': questions[0]['options'] *= 5
    if change == 'zero-questions': data['blocks'][0]['questions'] = []
    if change == 'no-text-answer': questions[2]['correct_text_answers'] = []
    if change == 'fractional-points': questions[0]['points'] = 1.5
    ai.answers = [json.dumps(data)] * 2
    assert post(client, users[0], is_test=True).status_code == 502
    assert db_session.scalar(select(func.count(Form.id))) == 0
    assert len(logs(db_session)) == 2


def test_network_guard_is_active(ai):
    with pytest.raises(AssertionError, match='Тест пытается обратиться к сети'):
        httpx.get('https://example.invalid')


@pytest.mark.parametrize('mode,expected', [(401, 'HTTP 401'), (402, 'HTTP 402'), (404, 'HTTP 404'),
    (429, 'HTTP 429'), (500, 'HTTP 500'), ('timeout', 'таймаут (60 с)'),
    ('network', 'ошибка соединения (ConnectError)'), ('garbage', 'неверное тело ответа')])
def test_provider_reason_in_database(client, db_session, users, ai, mode, expected, caplog):
    from app.services.ai_client import AiClient, UNAVAILABLE
    def reply(request):
        if mode == 'timeout':
            raise httpx.ReadTimeout('test-secret-never-return private-prompt')
        if mode == 'network':
            raise httpx.ConnectError('test-secret-never-return private-prompt')
        if mode == 'garbage':
            return httpx.Response(200, text='test-secret-never-return private-prompt')
        return httpx.Response(mode, json={'error': {'message': 'test-secret-never-return ' + 'x' * 250},
                                          'other': 'private-prompt'})
    app.dependency_overrides[get_ai_client] = lambda: AiClient(settings, httpx.MockTransport(reply))
    response = post(client, users[0])
    assert response.status_code == 503
    assert response.json() == {'detail': UNAVAILABLE}
    row = logs(db_session)[0]
    assert not row.is_success
    if isinstance(mode, int):
        assert row.error_text == expected + ': ' + ('[ключ скрыт] ' + 'x' * 250)[:200]
    else:
        assert row.error_text == expected
    assert 'test-secret-never-return' not in row.error_text + response.text + caplog.text
    assert 'private-prompt' not in row.error_text + response.text + caplog.text
