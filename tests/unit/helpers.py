"""Shared helpers for the unit tests."""
from pathlib import Path

import pytest
import yaml


CASES_DIR = Path(__file__).parent / 'cases'


def load_cases(name):
    """Load a YAML case list from tests/unit/cases as pytest params, each named by its 'id'."""
    with open(CASES_DIR / name, encoding='utf-8') as f:
        cases = yaml.safe_load(f)
    return [pytest.param(case, id=case['id']) for case in cases]


class FakePlurk:
    """Stands in for PlurkUtils: records replies, likes and other calls instead of sending them.

    friends: the owner ids that are friends of the bot; None means everyone is a friend.
    """

    def __init__(self, friends=None):
        self.friends = friends
        self.replies = []
        self.liked = []
        self.calls = []

    def is_friend(self, owner_id):
        return self.friends is None or owner_id in self.friends

    def respond_post(self, pid, content, qualifier):
        self.replies.append(content)

    def like_plurk(self, plurk_id_list):
        self.liked.extend(plurk_id_list)

    def get_new_message(self):
        self.calls.append('get_new_message')
        return []

    def post_new_plurk(self, content, qualifier='says'):
        self.calls.append('post_new_plurk')

    def add_all_as_friends(self):
        self.calls.append('add_all_as_friends')


def new_plurk(content, qualifier='says', owner_id=2, plurk_id=1):
    """A new public plurk as it arrives from the comet channel."""
    return {'type': 'new_plurk', 'plurk_type': 0, 'plurk_id': plurk_id, 'user_id': owner_id, 'owner_id': owner_id,
            'content_raw': content, 'qualifier': qualifier}


class FakePlurkApi:
    """Stands in for plurk_oauth.PlurkAPI under the real PlurkUtils.

    Owner 2 is a friend of the bot. responseAdd answers with `respond_result`, like plurk-oauth:
    the new response on success, None when Plurk rejects the request (the reason goes to error()),
    or raises it when it is an exception (a network failure).
    """

    def __init__(self, respond_result=None, error=None):
        self.respond_result = respond_result
        self._error = error or {'code': 200, 'reason': 'OK', 'content': None}
        self.responses = []

    def callAPI(self, path, options=None):
        if path == '/APP/Users/me':
            return {'id': 1}
        if path == '/APP/FriendsFans/getFriendsByOffset':
            return [{'id': 2}]
        if path == '/APP/Responses/responseAdd':
            self.responses.append(options['content'])
            if isinstance(self.respond_result, Exception):
                raise self.respond_result
            return self.respond_result
        raise AssertionError(f'unexpected Plurk API call: {path}')

    def error(self):
        return self._error


# What plurk-oauth reports when Plurk rejects a response
REJECTED = {'code': 400, 'reason': 'Bad Request', 'content': {'error_text': 'Response is too long'}}
ACCEPTED = {'id': 99, 'plurk_id': 1, 'content': '蛤'}
