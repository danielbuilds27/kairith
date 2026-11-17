from kairith.privacy.pseudonym import pseudonym


def test_hmac_is_stable_and_keyed():
    a = pseudonym("192.168.1.10", b"cheia-1")
    assert a == pseudonym("192.168.1.10", b"cheia-1")          # stabil
    assert a != pseudonym("192.168.1.10", b"cheia-2")          # depinde de cheie
    assert "192.168.1.10" not in a                             # nu conține valoarea
