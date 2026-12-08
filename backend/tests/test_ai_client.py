import json
import pytest
import httpx
from pydantic import SecretStr
from app.config import settings
from app.services.ai_client import AiClient, AiUnavailableError


@pytest.fixture
def config():
    return settings.model_copy(update={'AI_ENABLED': True, 'AI_BASE_URL': 'https://example.invalid/v1/',
        'AI_MODEL': 'fake-model', 'AI_API_KEY': SecretStr('private-test-key'), 'AI_TIMEOUT_SECONDS': 60})


def test_http_success(config):
    def reply(request):
        assert str(request.url) == 'https://example.invalid/v1/chat/completions'
        assert request.headers['Authorization'] == 'Bearer private-test-key'
        data = json.loads(request.content)
        assert data == {'model': 'fake-model', 'temperature': 0.4, 'response_format': {'type': 'json_object'},
                        'messages': [{'role': 'system', 'content': 'Системное'}, {'role': 'user', 'content': 'Пользовательское'}]}
        assert request.extensions['timeout']['read'] == 60
        return httpx.Response(200, json={'choices': [{'message': {'content': '{}'}}], 'usage': {'prompt_tokens': 10, 'completion_tokens': 20}})
    result = AiClient(config, httpx.MockTransport(reply)).generate('Системное', 'Пользовательское')
    assert (result.text, result.input_tokens, result.output_tokens) == ('{}', 10, 20)
    assert result.duration_ms >= 0


@pytest.mark.parametrize('mode', [401, 429, 500, 'timeout', 'network', 'garbage', 'missing', 'content', 'tokens'])
def test_http_failure_is_safe(config, mode, caplog):
    def reply(request):
        if mode == 'timeout':
            raise httpx.ReadTimeout('private-test-key user-prompt')
        if mode == 'network':
            raise httpx.ConnectError('private-test-key user-prompt')
        if isinstance(mode, int):
            return httpx.Response(mode, text='private-test-key user-prompt')
        if mode == 'garbage':
            return httpx.Response(200, text='private-test-key user-prompt')
        if mode == 'missing':
            return httpx.Response(200, json={})
        return httpx.Response(200, json={'choices': [{'message': {'content': None if mode == 'content' else '{}'}}],
                                        'usage': {'prompt_tokens': 'not-number'} if mode == 'tokens' else {}})
    with pytest.raises(AiUnavailableError) as caught:
        AiClient(config, httpx.MockTransport(reply)).generate('system', 'user-prompt')
    assert 'private-test-key' not in str(caught.value) + caplog.text
    assert 'user-prompt' not in str(caught.value) + caplog.text


def test_disabled_never_connects(config):
    config.AI_ENABLED = False
    def fail(request):
        pytest.fail('Не должно быть обращения к провайдеру')
    with pytest.raises(AiUnavailableError):
        AiClient(config, httpx.MockTransport(fail)).generate('system', 'user')


def test_missing_usage(config):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={'choices': [{'message': {'content': '{}'}}]}))
    result = AiClient(config, transport).generate('system', 'user')
    assert result.input_tokens is None and result.output_tokens is None


@pytest.mark.parametrize('field,value,reason', [('AI_ENABLED', False, 'ИИ выключен в настройках'),
    ('AI_API_KEY', SecretStr(''), 'не задан ключ, адрес или модель'),
    ('AI_BASE_URL', '', 'не задан ключ, адрес или модель'), ('AI_MODEL', '', 'не задан ключ, адрес или модель')])
def test_configuration_reason(config, field, value, reason):
    setattr(config, field, value)
    with pytest.raises(AiUnavailableError) as error:
        AiClient(config).generate('system', 'user')
    assert error.value.reason == reason
    assert str(error.value) == 'Сервис ИИ отключён или недоступен'


def test_key_crossing_message_limit_is_removed(config):
    message = 'x' * 195 + 'private-test-key' + 'y' * 100
    transport = httpx.MockTransport(lambda request: httpx.Response(401, json={'error': {'message': message}}))
    with pytest.raises(AiUnavailableError) as error:
        AiClient(config, transport).generate('system', 'user')
    assert error.value.reason == 'HTTP 401: ' + message.replace('private-test-key', '[ключ скрыт]')[:200]
    assert 'private' not in error.value.reason
