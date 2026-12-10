import json
import re

class AiFormatError(Exception):
    def __init__(self):
        super().__init__("ИИ вернул неподходящий ответ. Измените формулировку или повторите")


def parse_object(text):
    candidates = [text]
    candidates.extend(re.findall(r"```json\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE))
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end >= start:
        candidates.append(text[start:end + 1])
    for candidate in candidates:
        try:
            result = json.loads(candidate)
        except (ValueError, TypeError):
            continue
        if not isinstance(result, dict):
            raise AiFormatError()
        return result
    raise AiFormatError()


