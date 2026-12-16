import logging
import random
import time

from src.api.plurk_api import PlurkUtils
from src.service.gen_content.llm_gen import handle_empty_reply, gen_response, gen_tarot, LLM_ERROR_MSG


logger = logging.getLogger(__name__)

_REPLY_MSG_DELAY = 0.5
_ANONYMOUS_PLURK_USER_ID = 99999  # Plurk shows every anonymous plurk (偷偷說) as owned by this user

_BOT_TAG = 'hotwaterbot'  # the bot's account ID, a post triggers with or without the '@'
# command -> reply style
_STYLES = {'!抽': 'tarot', '!抱怨': 'bad_answer', '!為什麼': 'rap', '!要不要': 'random_post'}
# command -> the qualifiers that trigger it without a tag (希望, 想要, 問)
_TRIGGER_QUALIFIERS = {
    '!抽': {'hopes', 'wishes'},
    '!抱怨': {'wants'},
    '!為什麼': {'asks'},
    '!要不要': {'asks'},
}
# the qualifier the bot "replies" with
_REPLY_QUALIFIERS = {
    'bad_answer': 'thinks', 
    'rap': 'feels',
    'random_post': 'feels'
}


def parse_command(content: str, qualifier: str) -> tuple[str, str] | None:
    """Pick the LLM command a post asks for.

    Returns (style, question), or None when the post should get the keyword replies instead.
    """
    content = content.replace('！', '!')
    found = [command for command in _STYLES if command in content]
    matching = [command for command in found if qualifier in _TRIGGER_QUALIFIERS[command]]
    if matching:
        candidates = matching
    elif found and _BOT_TAG in content:
        candidates = found
    else:
        return None
    command = min(candidates, key=content.find)  # the first one in the post
    question = content.replace('@' + _BOT_TAG, '').replace(_BOT_TAG, '').replace(' ', '').replace(command, '')
    return _STYLES[command], question


def respond_post(plurk, msgs):
    for msg in msgs:
        if (msg.get('type') == 'new_plurk') and (msg.get('plurk_type') == 0):
            pid = msg.get('plurk_id')
            user_id = msg.get('user_id')
            owner_id = msg.get('owner_id')
            content = msg.get('content_raw')
            qualifier = msg.get('qualifier')

            # logger.info(f"Got new message, start processing.", extra={'plurk_messages': msgs})

            _process(plurk, pid, owner_id, content, qualifier)
        else:
            continue

    # A plurk that mentions the bot comes only as an update_notification (see PlurkUtils.get_new_mentions)
    if any(msg.get('type') == 'update_notification' for msg in msgs):
        _respond_mentions(plurk)


def _respond_mentions(plurk: PlurkUtils):
    """Reply to new plurks that mention the bot, the same way as to a new_plurk from the comet channel."""
    try:
        alerts = plurk.get_new_mentions()
    except Exception as e:
        logger.error(f"Error while reading mention alerts: {e}")
        return

    for alert in alerts:
        data = plurk.get_plurk(alert['plurk_id'])
        # Gone (deleted), already replied to, or private: skip. new_plurk replies only to public plurks.
        if not data or data.get('responded') or data.get('limited_to'):
            continue
        _process(plurk, data['plurk_id'], data.get('owner_id'), data.get('content_raw'), data.get('qualifier'))


def _process(plurk: PlurkUtils, pid, owner_id, content, qualifier):
    post = content   # original text, for the log
    reply = None     # (resptype, response) once the bot has replied
    usage = {}       # LLM model, tokens and neurons, for LLM commands
    try:
        if owner_id == _ANONYMOUS_PLURK_USER_ID or not plurk.is_friend(owner_id):
            # logger.info(f"Plurk {owner_id} is not friend", extra={'plurk_id': owner_id, 'plurk_msg': content})
            return

        command = parse_command(content, qualifier)

        if command and command[0] == 'tarot':
            posts, usage = gen_tarot(command[1])
            if posts:
                for part in posts:
                    plurk.respond_post(pid, part, 'thinks')
                    time.sleep(_REPLY_MSG_DELAY)
                reply = ('llm.tarot', '\n\n'.join(posts))
            else:
                reply = _respond_llm_error(plurk, pid, 'thinks', 'llm.tarot')

        elif command:
            style, question = command
            reply, usage = _respond_llm(plurk, pid, style, question, _REPLY_QUALIFIERS[style])
        else:
            random_num = random.randint(1, 100)

            if '機器人' in content:
                # logger.info(f"Responding to '機器人' keyword", extra={'plurk_id': pid, 'plurk_msg': content, 'resptype': 'keyword'})
                plurk.respond_post(pid, "蛤", ':')
                reply = ('keyword', "蛤")
            elif '好不好' in content or '要不要' in content:
                # logger.info(f"Responding to '好不好' or '要不要' keyword", extra={'plurk_id': pid, 'plurk_msg': content, 'resptype': 'keyword'})
                random_yn = random.choice(['好', '不要', '[emo3]', '[emo4]'])
                plurk.respond_post(pid, random_yn, 'feels')
                reply = ('keyword', random_yn)
            elif '熱水' in content:
                # logger.info(f"Responding to '熱水' keyword", extra={'plurk_id': pid, 'plurk_msg': content, 'resptype': 'keyword'})
                plurk.respond_post(pid, '多喝熱水', 'says')
                reply = ('keyword', '多喝熱水')
            else:
                if random_num >= 90:
                    random_water = random.choice(['多喝熱水', '多喝冷水', '多喝冷水[emo5]', '多喝熱水[emo5]'])
                    # logger.info(f"Got random response", extra={'plurk_id': pid, 'plurk_msg': content, 'resptype': 'random', 'random_value': random_water})

                    plurk.respond_post(pid, random_water, 'says')
                    reply = ('random', random_water)

        if reply:
            resptype, response = reply
            # The LLM fallback (resptype "*.error") is a warning; every other reply is info
            level = logging.WARNING if resptype.endswith('.error') else logging.INFO
            logger.log(level, "Replied to plurk", extra={
                'event': 'reply', 'plurk_id': pid, 'owner_id': owner_id, 'qualifier': qualifier,
                'post': post, 'is_friend': True, 'resptype': resptype, 'response': response, **usage,
            })

    except Exception as e:
        logger.error(f"Error processing plurk: {e}", exc_info=True)
        return


def _respond_llm(plurk: PlurkUtils, pid, style, question, qualifier):
    """Reply to a bad_answer / rap / random_post command with one response.

    An empty question gets handle_empty_reply(style) without calling the LLM.
    """
    if not question.strip():
        response = handle_empty_reply(style)
        plurk.respond_post(pid, response, qualifier)
        return (f'llm.{style}.empty', response), {}

    response, usage = gen_response(style, question)
    if not response:
        return _respond_llm_error(plurk, pid, qualifier, f'llm.{style}'), usage
    plurk.respond_post(pid, response, qualifier)
    return (f'llm.{style}', response), usage


def _respond_llm_error(plurk: PlurkUtils, pid, qualifier, resptype):
    """The LLM gave no reply (quota used up, Cloudflare busy, timeout, ...): post a fixed message, no retry."""
    plurk.respond_post(pid, LLM_ERROR_MSG, qualifier)
    return f'{resptype}.error', LLM_ERROR_MSG
