"""Check that the Plurk credentials in .env work."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from plurk_oauth import PlurkAPI

ROOT = Path(__file__).resolve().parents[2]
KEYS = ('PLURK_CONSUMER_KEY', 'PLURK_CONSUMER_SECRET', 'PLURK_ACCESS_TOKEN', 'PLURK_ACCESS_TOKEN_SECRET')
EXPECTED_ACCOUNT_NAME = 'hotwaterbot'


def main():
    load_dotenv(ROOT / '.env')
    missing = [k for k in KEYS if not os.getenv(k)]
    if missing:
        print(f"Set {', '.join(missing)} in the environment or .env")
        return 2

    plurk = PlurkAPI(os.environ['PLURK_CONSUMER_KEY'], os.environ['PLURK_CONSUMER_SECRET'])
    plurk.authorize(os.environ['PLURK_ACCESS_TOKEN'], os.environ['PLURK_ACCESS_TOKEN_SECRET'])

    me = plurk.callAPI('/APP/Users/me')
    if not me:
        print(f"FAILED: {plurk.error()}")  # {'code': ..., 'reason': ..., 'content': ...}
        return 1

    account = f"{me.get('display_name')} (@{me.get('nick_name')}, id {me.get('id')})"
    if me.get('nick_name') != EXPECTED_ACCOUNT_NAME:
        print(f"FAILED: connected as {account}, expected @{EXPECTED_ACCOUNT_NAME}")
        return 1

    print(f"OK: connected as {account}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
