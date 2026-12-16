import logging

import pytest

from src.api.plurk_api import PlurkUtils
from src.service.respond_plurk import parse_command, respond_post
from tests.unit.helpers import ACCEPTED, REJECTED, FakePlurk, FakePlurkApi, load_cases, new_plurk


class TestParseCommand:

    @pytest.mark.parametrize('case', load_cases('parse_command.yaml'))
    def test_parse_command(self, case):
        expected = tuple(case['expected']) if case['expected'] is not None else None
        assert parse_command(case['content'], case['qualifier']) == expected


class TestRespondPost:

    def test_repeated_command_replies_once(self, llm_calls):
        plurk = FakePlurk()
        respond_post(plurk, [new_plurk('@hotwaterbot !要不要去 !要不要買')])
        assert llm_calls == [('random_post', '去買')]
        assert plurk.replies == ['LLM reply']

    def test_command_without_question_gets_empty_reply_without_llm(self, llm_calls):
        plurk = FakePlurk()
        respond_post(plurk, [new_plurk('@hotwaterbot !為什麼')])
        assert llm_calls == []
        assert plurk.replies == ['沒有為什麼']

    def test_tag_with_tarot_command_draws_cards(self, llm_calls):
        plurk = FakePlurk()
        respond_post(plurk, [new_plurk('@hotwaterbot !抽 我下週面試順利嗎')])
        assert llm_calls == [('tarot', '我下週面試順利嗎')]
        assert plurk.replies == ['LLM reply']

    def test_tag_without_command_gets_keyword_reply(self, llm_calls):
        plurk = FakePlurk()
        respond_post(plurk, [new_plurk('@hotwaterbot 今天要不要吃火鍋')])
        assert llm_calls == []
        assert len(plurk.replies) == 1
        assert plurk.replies[0] in {'好', '不要', '[emo3]', '[emo4]'}

    def test_anonymous_plurk_gets_no_reply(self, llm_calls):
        plurk = FakePlurk()
        # Plurk shows every anonymous plurk as owned by user 99999
        respond_post(plurk, [new_plurk('@hotwaterbot !為什麼 天氣那麼熱', owner_id=99999)])
        assert llm_calls == []
        assert plurk.replies == []


class TestReplyLogging:
    """With the real PlurkUtils: 'Replied to plurk' is logged only when Plurk accepted the reply."""

    @staticmethod
    def replied_logs(caplog):
        return [r for r in caplog.records if r.getMessage() == 'Replied to plurk']

    def test_accepted_reply_is_logged_as_sent(self, caplog):
        caplog.set_level(logging.INFO)
        respond_post(PlurkUtils(FakePlurkApi(respond_result=ACCEPTED)), [new_plurk('機器人')])
        assert len(self.replied_logs(caplog)) == 1

    def test_rejected_keyword_reply_is_not_logged_as_sent(self, caplog):
        caplog.set_level(logging.INFO)
        respond_post(PlurkUtils(FakePlurkApi(respond_result=None, error=REJECTED)), [new_plurk('機器人')])
        assert self.replied_logs(caplog) == []
        assert any(r.levelno >= logging.WARNING and 'Response is too long' in r.getMessage()
                   for r in caplog.records)

    def test_rejected_llm_reply_is_not_logged_as_sent(self, caplog, llm_calls):
        caplog.set_level(logging.INFO)
        respond_post(PlurkUtils(FakePlurkApi(respond_result=None, error=REJECTED)),
                     [new_plurk('@hotwaterbot !為什麼 天氣那麼熱')])
        assert llm_calls == [('rap', '天氣那麼熱')]
        assert self.replied_logs(caplog) == []
        assert any(r.levelno >= logging.WARNING and 'Response is too long' in r.getMessage()
                   for r in caplog.records)
