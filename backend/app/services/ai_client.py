from dataclasses import dataclass
from time import monotonic
import httpx
from app.config import settings

UNAVAILABLE = "Сервис ИИ отключён или недоступен"


class AiUnavailableError(Exception):
    def __init__(self):
        super().__init__(UNAVAILABLE)


@dataclass
class AiResponse:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    duration_ms: int = 0


class AiClient:
    def __init__(self, config=settings, transport=None):
        self.config = config
        self.transport = transport

    def generate(self, system_message: str, user_message: str) -> AiResponse:
        if not self.config.ai_enabled:
            raise AiUnavailableError()
        started = monotonic()
        try:
            with httpx.Client(timeout=self.config.AI_TIMEOUT_SECONDS, transport=self.transport) as client:
                response = client.post(self.config.AI_BASE_URL.rstrip("/") + "/chat/completions",
                    headers={"Authorization": "Bearer " + self.config.AI_API_KEY.get_secret_value()},
                    json={"model": self.config.AI_MODEL, "temperature": 0.4,
                          "response_format": {"type": "json_object"},
                          "messages": [{"role": "system", "content": system_message},
                                       {"role": "user", "content": user_message}]})
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                if not isinstance(content, str):
                    raise ValueError()
                usage = data.get("usage") or {}
                tokens = [usage.get("prompt_tokens"), usage.get("completion_tokens")]
                if any(value is not None and (type(value) is not int or not 0 <= value <= 2147483647) for value in tokens):
                    raise ValueError()
                return AiResponse(content, *tokens, duration_ms=int((monotonic() - started) * 1000))
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
            # Не переносим текст исключения провайдера: он может содержать ключ или запрос.
            raise AiUnavailableError() from None


def get_ai_client():
    return AiClient()
