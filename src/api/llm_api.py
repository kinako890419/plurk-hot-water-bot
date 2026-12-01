import logging
import os

import requests
from dotenv import load_dotenv

load_dotenv()
LLM_BASE_URL = os.getenv('LLM_BASE_URL', '').rstrip('/')
LLM_API_KEY = os.getenv('LLM_API_KEY')
LLM_MODEL = os.getenv('LLM_MODEL', '@cf/google/gemma-4-26b-a4b-it')
LLM_DISABLE_THINKING = os.getenv('LLM_DISABLE_THINKING', 'false').lower() == 'true'

_TIMEOUT = 60

logger = logging.getLogger(__name__)


class LLMApi:

    def create_response(self, prompt) -> tuple[str, dict]:
        """Returns (text, usage). usage has model, prompt_tokens, completion_tokens and neurons
        (Cloudflare reports the Neurons spent); both are empty on failure."""
        body = {
            'model': LLM_MODEL,
            'messages': [{'role': 'user', 'content': prompt}],
        }
        if LLM_DISABLE_THINKING:
            body['chat_template_kwargs'] = {'enable_thinking': False}

        try:
            resp = requests.post(
                f'{LLM_BASE_URL}/chat/completions',
                headers={'Authorization': f'Bearer {LLM_API_KEY}'},
                json=body,
                timeout=_TIMEOUT,
            )
            if resp.status_code != 200:
                logger.error(f"LLM API error: HTTP {resp.status_code}",
                             extra={'model': LLM_MODEL, 'body': resp.text[:500], 'prompt': prompt})
                return "", {}

            data = resp.json()
            text = (data['choices'][0]['message'].get('content') or '').strip()
            raw_usage = data.get('usage') or {}
            usage = {'model': LLM_MODEL, **{k: raw_usage[k] for k in ('prompt_tokens', 'completion_tokens', 'neurons') if k in raw_usage}}
            # logger.info(f"LLM API response", extra={'model': LLM_MODEL, 'response': text, 'prompt': prompt})
            return text, usage

        except Exception as e:
            logger.error(f"Error in LLM API: {e}", extra={'model': LLM_MODEL, 'prompt': prompt})
            return "", {}
