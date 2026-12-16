import pytest

from src.api.plurk_api import PlurkUtils
from tests.unit.helpers import ACCEPTED, REJECTED, FakePlurkApi


class TestRespondPost:

    def test_accepted_reply_is_sent(self):
        api = FakePlurkApi(respond_result=ACCEPTED)
        PlurkUtils(api).respond_post(1, '蛤', ':')
        assert api.responses == ['蛤']

    def test_rejected_reply_raises_with_plurk_error(self):
        # plurk-oauth returns None on an HTTP error instead of raising
        api = FakePlurkApi(respond_result=None, error=REJECTED)
        with pytest.raises(RuntimeError, match='Response is too long'):
            PlurkUtils(api).respond_post(1, '很長的回覆', 'says')

    def test_network_error_is_not_swallowed(self):
        api = FakePlurkApi(respond_result=ConnectionError('connection reset'))
        with pytest.raises(ConnectionError):
            PlurkUtils(api).respond_post(1, '蛤', ':')
