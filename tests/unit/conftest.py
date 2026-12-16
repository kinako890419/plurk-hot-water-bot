"""Pytest fixtures for the unit tests; pytest loads this file automatically."""
import pytest

from src.service import respond_plurk


@pytest.fixture
def llm_calls(monkeypatch):
    """Replace the LLM with a stub that records (style, question) and answers 'LLM reply'."""
    calls = []

    def fake_gen_response(style, question):
        calls.append((style, question))
        return 'LLM reply', {}

    def fake_gen_tarot(question):
        calls.append(('tarot', question))
        return ['LLM reply'], {}

    monkeypatch.setattr(respond_plurk, 'gen_response', fake_gen_response)
    monkeypatch.setattr(respond_plurk, 'gen_tarot', fake_gen_tarot)
    monkeypatch.setattr(respond_plurk, '_REPLY_MSG_DELAY', 0)
    return calls
