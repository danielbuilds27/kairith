"""Un client Claude fals: testele rulează fără rețea, fără cheie și fără cost."""

from types import SimpleNamespace

import pytest


class FakeMessages:
    def __init__(self, texts, stop_reason="end_turn"):
        self.texts, self.stop_reason, self.calls = list(texts), stop_reason, []

    def create(self, **kw):
        self.calls.append(kw)
        text = self.texts.pop(0) if len(self.texts) > 1 else self.texts[0]
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=10, cache_read_input_tokens=900,
                                  cache_creation_input_tokens=0, output_tokens=25),
        )


@pytest.fixture
def fake_claude():
    def make(*texts, stop_reason="end_turn"):
        msgs = FakeMessages(texts or ["ok"], stop_reason)
        return SimpleNamespace(beta=SimpleNamespace(messages=msgs))
    return make
