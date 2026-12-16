from src import main
from src.service.post import bot_actions
from tests.unit.helpers import FakePlurk, new_plurk


class TestHandleNewMessages:

    def test_a_batch_is_both_replied_to_and_liked(self, monkeypatch):
        monkeypatch.setattr(bot_actions.random, 'randint', lambda a, b: 1)  # always within the 30% to like
        plurk = FakePlurk()
        main.handle_new_messages(plurk, [new_plurk('機器人', plurk_id=11)])
        assert plurk.replies == ['蛤']
        assert plurk.liked == [11]
