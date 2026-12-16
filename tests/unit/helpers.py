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
    """Stands in for PlurkUtils: every owner is a friend, replies are recorded instead of sent."""

    def __init__(self):
        self.replies = []

    def is_friend(self, owner_id):
        return True

    def respond_post(self, pid, content, qualifier):
        self.replies.append(content)


def new_plurk(content, qualifier='says', owner_id=2):
    """A new public plurk as it arrives from the comet channel."""
    return {'type': 'new_plurk', 'plurk_type': 0, 'plurk_id': 1, 'user_id': owner_id, 'owner_id': owner_id,
            'content_raw': content, 'qualifier': qualifier}
