import json
import random
from pathlib import Path

TAROT_DATA_PATH = Path(__file__).resolve().parent.parent.parent.parent / 'tarot_zhtw.json'

# Each paragraph of the reply is its own field, capped with maxLength
TAROT_RESPONSE_FORMAT = {
    'type': 'json_schema',
    'json_schema': {
        'name': 'tarot_reading',
        'strict': True,
        'schema': {
            'type': 'object',
            'properties': {
                'content_analysis': {
                    'type': 'array',
                    'minItems': 3,
                    'maxItems': 3,
                    'items': {
                        'type': 'object',
                        'properties': {
                            'meaning': {'type': 'string', 'maxLength': 40},
                            'advice': {'type': 'string', 'maxLength': 20},
                        },
                        'required': ['meaning', 'advice'],
                    },
                },
                'overall': {
                    'type': 'object',
                    'properties': {
                        'trend': {'type': 'string', 'maxLength': 60},
                        'action_plan': {'type': 'string', 'maxLength': 60},
                        'warning': {'type': 'string', 'maxLength': 60},
                    },
                    'required': ['trend', 'action_plan', 'warning'],
                },
                'summary': {'type': 'string', 'maxLength': 180},
            },
            'required': ['content_analysis', 'overall', 'summary'],
        },
    },
}

POST_LIMIT = 250


def get_random_tarot_info() -> list[tuple[str, bool]]:

    with open(TAROT_DATA_PATH, 'r', encoding='utf-8') as file:
        data = json.load(file)

    return [(data[f'{card_id:02d}']['name'], random.randint(0, 1) == 1)
            for card_id in random.sample(range(0, 78), 3)]


def format_cards(cards: list[tuple[str, bool]]) -> str:
    """Format card draw results into a string."""
    return ', '.join(_card_label(name, upright) for name, upright in cards)


def build_tarot_prompt(template: str, content: str, cards: list[tuple[str, bool]]) -> str:
    return template.format(card_result=format_cards(cards), cleaned_content=content)


def render_tarot_posts(reply: str, cards: list[tuple[str, bool]]) -> list[str]:
    """Turn the model's JSON reply into the 4 posts.

    Raises ValueError if the reply is not JSON in the TAROT_RESPONSE_FORMAT shape.
    """
    data = json.loads(reply)

    try:
        analysis = data['content_analysis']
        overall = data['overall']
        if not isinstance(analysis, list) or len(analysis) != len(cards):
            raise ValueError(f'content_analysis is not a list of {len(cards)} items: {analysis!r}')
        bullets = [
            f"- {_card_label(name, upright)}：{_require_text(item, 'meaning')}\n{_require_text(item, 'advice')}"
            for (name, upright), item in zip(cards, analysis)
        ]
        return [
            f'你抽到的牌是：{format_cards(cards)}',
            '1. 內容分析\n' + '\n'.join(bullets),
            f"2. 整體統整\n2.1. 趨勢分析：{_require_text(overall, 'trend')}\n\n"
            f"2.2. 執行方案：{_require_text(overall, 'action_plan')}\n\n"
            f"2.3. 警訊：{_require_text(overall, 'warning')}",
            f"3. 總結與建議\n{_require_text(data, 'summary')}",
        ]
    except (KeyError, TypeError) as e:
        raise ValueError(f'reply does not match the schema: {e!r}') from e


def _require_text(obj: dict, key: str) -> str:
    value = obj[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{key!r} is empty or not a string: {value!r}')
    return value


def _card_label(name: str, upright: bool) -> str:
    return f"{name} ({'正位' if upright else '逆位'})"
