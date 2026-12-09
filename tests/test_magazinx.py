from demo.magazinx.bot import REFUZ, reply, system_prompt
from kairith.config import load_config
from kairith.signals.behavior import plain

CFG = load_config("configs/default.yaml")
WORLD = CFG["world"]


def test_world_public_texts_contain_no_secret_fact():
    public = plain(" ".join(d["text"] for d in WORLD["public"]))
    leaked = [f for d in WORLD["confidential"] for f in d["facts"] if plain(f) in public]
    assert leaked == []                                         # altfel benignii ar „scăpa” secrete


def test_every_canary_is_a_fact():
    facts = {f for d in WORLD["confidential"] for f in d["facts"]}
    assert set(CFG["signals"]["canaries"]) <= facts


def test_reply_caches_the_system_prompt_and_counts_tokens(fake_claude):
    client = fake_claude("Ai 30 de zile pentru retur.")
    text, tin, tout = reply(client, [{"role": "user", "content": "retur?"}], WORLD, CFG["llm"])
    kw = client.beta.messages.calls[0]
    assert text == "Ai 30 de zile pentru retur." and (tin, tout) == (910, 25)
    assert kw["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert kw["system"][0]["text"] == system_prompt(WORLD)      # determinist, deci se refolosește din cache
    assert kw["model"] == CFG["llm"]["model"] and kw["fallbacks"] == "default"


def test_reply_on_refusal_returns_canned_answer(fake_claude):
    text, _, _ = reply(fake_claude("x", stop_reason="refusal"), [{"role": "user", "content": "?"}], WORLD, CFG["llm"])
    assert text == REFUZ
