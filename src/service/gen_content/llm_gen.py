import json
import logging
import random
from pathlib import Path

from src.api.llm_api import LLMApi
from src.service.gen_content.tarot import (
    TAROT_RESPONSE_FORMAT, build_tarot_prompt, get_random_tarot_info, render_tarot_posts,
)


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
RAP_EMPTY_MSG = _prompts_data['fixed']['rap_empty']

REPLY_MAX_CHARS = 150
REPLY_MAX_TOKENS = 200


logger = logging.getLogger(__name__)

def handle_empty_reply(style: str) -> str | None:
    """The reply to a command posted with no question; no LLM call."""
    match style:
        case 'bad_answer':
            return random.choice(BAD_ADVICES)
        case 'rap':
            return RAP_EMPTY_MSG
        case 'random_post':
            return random.choice(YES_NO)
    return None


def gen_response(style: str, content: str) -> tuple[str | None, dict]:
    """Returns (reply text or None, LLM usage: model, finish_reason, tokens, neurons).

    A reply cut off at REPLY_MAX_TOKENS or longer than REPLY_MAX_CHARS
    is dropped (None), so the caller posts LLM_ERROR_MSG.
    """
    match style:
        case 'bad_answer':
            prompt = _bad_ans_prompt(content)
        case 'rap':
            prompt = _rap_prompt(content)
        case 'random_post':
            prompt = _random_post_prompt(content)
        case _:
            return None, {}
    text, usage = LLMApi().create_response(prompt, max_tokens=REPLY_MAX_TOKENS)
    if text and (usage.get('finish_reason') == 'length' or len(text) > REPLY_MAX_CHARS):
        logger.warning(f"LLM reply over the length limit ({len(text)} chars), dropped",
                       extra={'resptype': f'llm.{style}', 'response': text, **usage})
        return None, usage
    return text or None, usage


def gen_tarot(content: str) -> tuple[list[str] | None, dict]:
    """Draw 3 cards and generate the tarot reading.

    Returns (the 4 posts, LLM usage), or (None, usage) when the request fails or
    the reply is not in TAROT_RESPONSE_FORMAT. No retry.
    """
    cards = get_random_tarot_info()
    prompt = build_tarot_prompt(TAROT_PROMPT, content, cards)
    text, usage = LLMApi().create_response(prompt, TAROT_RESPONSE_FORMAT)
    if not text:
        return None, usage
    try:
        return render_tarot_posts(text, cards), usage
    except ValueError as e:
        logger.warning(f"Tarot reply not in the expected format: {e}", extra={'response': text})
        return None, usage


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
