"""LLM evaluation: run each command's prompt against the configured model and
save the replies for manual review.

Reads LLM_BASE_URL, LLM_API_KEY, LLM_MODEL and LLM_DISABLE_THINKING from the
environment or the repo's .env, and builds the request the same way as
src/api/llm_api.py.

Each case is cases/<name>.json, whose name matches a prompt key in prompts.json.
Results go to tests/eval/results/<time>_<model>.json.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = Path(__file__).resolve().parent
CASES_DIR = EVAL_DIR / 'cases'
RESULTS_DIR = EVAL_DIR / 'results'

DEFAULT_MODEL = '@cf/google/gemma-4-26b-a4b-it'


def load_test_cases(case: str) -> list[dict]:
    """Load cases/<case>.json into one test case per input set.

    The file has any fields plus "inputs": one object, or a list of objects to
    run the same prompt with several inputs (e.g. both 要 and 不要). Each test
    case keeps the file's other fields and gets its prompt rendered from
    prompts.json[<case>] the same way llm_gen.py does.
    """
    with open(CASES_DIR / f'{case}.json', encoding='utf-8') as f:
        spec = json.load(f)
    with open(ROOT / 'prompts.json', encoding='utf-8') as f:
        template = '\n'.join(json.load(f)['prompts'][case])

    inputs = spec.pop('inputs')
    return [
        {'case': case, **spec, 'inputs': item, 'prompt': template.format(**item)}
        for item in (inputs if isinstance(inputs, list) else [inputs])
    ]


def call(prompt: str) -> dict:
    """Send one prompt to {LLM_BASE_URL}/chat/completions."""

    model = os.getenv('LLM_MODEL') or DEFAULT_MODEL
    body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}]}
    if os.getenv('LLM_DISABLE_THINKING', 'false').lower() == 'true':
        body['chat_template_kwargs'] = {'enable_thinking': False}

    req = urllib.request.Request(
        f"{os.environ['LLM_BASE_URL'].rstrip('/')}/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
        headers={
            'Authorization': f"Bearer {os.environ['LLM_API_KEY']}",
            'Content-Type': 'application/json',
            'User-Agent': 'plurk-hot-water-bot-eval',
        },
        method='POST',
    )
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            status, data = resp.status, json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        status, data = e.code, {'error': e.read().decode('utf-8', 'replace')[:1000]}
    except Exception as e:
        status, data = None, {'error': str(e)}

    choice = (data.get('choices') or [{}])[0] if status == 200 else {}
    return {
        'model': model,
        'status': status,
        'seconds': round(time.monotonic() - start, 1),
        'reply': (choice.get('message', {}).get('content') or '').strip(),
        'finish_reason': choice.get('finish_reason'),
        'usage': data.get('usage'),
        'error': data.get('error'),
    }


def write_results(model: str, runs: list) -> Path:
    RESULTS_DIR.mkdir(exist_ok=True)
    now = datetime.now()
    path = RESULTS_DIR / f"{now:%Y%m%d-%H%M%S}_{re.sub(r'[^A-Za-z0-9.-]+', '-', model).strip('-')}.json"
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'model': model, 'run_at': now.isoformat(timespec='seconds'), 'results': runs},
                  f, ensure_ascii=False, indent=2)
        f.write('\n')
    return path


def main(args):
    load_dotenv(ROOT / '.env')
    missing = [k for k in ('LLM_BASE_URL', 'LLM_API_KEY') if not os.getenv(k)]
    if missing:
        print(f"Set {', '.join(missing)} in the environment or .env")
        return 2

    available = sorted(p.stem for p in CASES_DIR.glob('*.json'))
    cases = args or available
    unknown = [c for c in cases if c not in available]
    if unknown:
        print(f"Unknown case(s): {', '.join(unknown)}. Choose from: {', '.join(available)}")
        return 2

    runs = []
    for case in cases:
        specs = load_test_cases(case)
        for i, spec in enumerate(specs, 1):
            label = f'{case}[{i}]' if len(specs) > 1 else case
            result = call(spec['prompt'])
            ok = result['status'] == 200 and result['reply'] and result['finish_reason'] == 'stop'
            print(f"{'ok ' if ok else 'ERR'} {label:<13} HTTP {result['status']}  {result['seconds']}s  "
                  f"finish_reason={result['finish_reason']}" + (f"  {result['error']}" if result['error'] else ''))
            model = result.pop('model')
            runs.append({**spec, **result})

    path = write_results(model, runs)
    print(f'\nReplies saved to {path.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
