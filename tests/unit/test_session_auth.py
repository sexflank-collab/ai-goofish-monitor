from src.api.session_auth import (
    SESSION_TTL_SECONDS,
    create_session,
    verify_session,
)


def test_signed_session_round_trip():
    token = create_session("admin", now=1_700_000_000)
    assert verify_session(token, now=1_700_000_001) == "admin"


def test_session_rejects_expired_token():
    token = create_session("admin", now=1_700_000_000)
    assert verify_session(token, now=1_700_000_000 + SESSION_TTL_SECONDS) is None


def test_session_rejects_tampering():
    token = create_session("admin", now=1_700_000_000)
    replacement = "A" if token[-1] != "A" else "B"
    tampered = token[:-1] + replacement
    assert verify_session(tampered, now=1_700_000_001) is None


def test_session_rejects_malformed_tokens():
    assert verify_session(None) is None
    assert verify_session("not-a-session") is None
    assert verify_session("abc.not-a-signature") is None
