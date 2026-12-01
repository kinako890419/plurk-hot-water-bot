import json
import logging
import random
from pathlib import Path

from src.api.llm_api import LLMApi
from src.service.gen_content.get_random_tarot_info import get_random_tarot_info


PROMPTS_PATH = Path(__file__).resolve().parent.parent.parent.parent / 'prompts.json'

with open(PROMPTS_PATH, 'r', encoding='utf-8') as f:
    _prompts_data = json.load(f)

TAROT_PROMPT = '\n'.join(_prompts_data['prompts']['tarot'])
BAD_ANS_PROMPT = '\n'.join(_prompts_data['prompts']['bad_answer'])
RAP_PROMPT = '\n'.join(_prompts_data['prompts']['rap'])
DECISION_PROMPT = '\n'.join(_prompts_data['prompts']['decision'])
BAD_ADVICES = _prompts_data['random']['bad_advices']
YES_NO = _prompts_data['random']['yes_or_no']
LLM_ERROR_MSG = _prompts_data['fixed']['llm_error']


logger = logging.getLogger(__name__)

def gen_response(style: str, content: str) -> tuple[str | None, dict]:
    """Returns (reply text or None, LLM usage: model, tokens, neurons)."""
    match style:
        case 'tarot':
            prompt = _tarot_prompt(content)
        case 'bad_answer':
            prompt = _bad_ans_prompt(content)
        case 'rap':
            prompt = _rap_prompt(content)
        case 'random_post':
            prompt = _random_post_prompt(content)
        case _:
            return None, {}
    text, usage = LLMApi().create_response(prompt)
    return text or None, usage


def _tarot_prompt(content: str) -> str:
    result, _ = get_random_tarot_info()
    # logger.info(f"Generating tarot response with cards.", extra={'cards': result, 'resptype': 'llm.tarot'})
    return TAROT_PROMPT.format(card_result=result, cleaned_content=content)


def _bad_ans_prompt(content: str) -> str:
    # logger.info(f"Generating bad ans response.", extra={'resptype': 'llm.bad_answer'})

    bad_ans = random.choice(BAD_ADVICES)
    return BAD_ANS_PROMPT.format(cleaned_content=content, bad_ans=bad_ans)


def _rap_prompt(content: str) -> str:
    # logger.info(f"Generating rap response.", extra={'resptype': 'llm.rap'})

    return RAP_PROMPT.format(cleaned_content=content)


def _random_post_prompt(content: str) -> str:
    # logger.info(f"Generating random post response.", extra={'resptype': 'llm.random_post'})

    choice = random.choice(YES_NO)
    return DECISION_PROMPT.format(cleaned_content=content, choice=choice)


if __name__ == "__main__":
    print(gen_response('tarot', '測試'))
