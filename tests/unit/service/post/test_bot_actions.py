from src.service.post import bot_actions
from src.service.post.bot_actions import random_like_post
from tests.unit.helpers import FakePlurk, new_plurk


class TestRandomLikePost:

    def test_non_friend_plurk_does_not_cancel_the_batch(self, monkeypatch):
        monkeypatch.setattr(bot_actions.random, 'randint', lambda a, b: 1)  # always within the 30% to like
        plurk = FakePlurk(friends={2})
        random_like_post(plurk, [
            new_plurk('stranger', owner_id=3, plurk_id=10),
            new_plurk('friend', owner_id=2, plurk_id=11),
        ])
        assert plurk.liked == [11]
