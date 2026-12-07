"""login_demo 会话测试。

运行命令：python -m pytest tests/auth/test_session.py -q
"""

from datetime import datetime, timedelta, timezone

from login_demo.session import SESSION_TTL_MINUTES, SessionManager

T0 = datetime(2026, 12, 7, 9, 0, 0, tzinfo=timezone.utc)


def make_manager() -> SessionManager:
    return SessionManager()


def test_default_ttl_is_30_minutes() -> None:
    manager = make_manager()
    session = manager.login("u_1001", now=T0)
    assert SESSION_TTL_MINUTES == 30
    assert session.expires_at - session.issued_at == timedelta(minutes=30)
    assert manager.is_valid(session.token, now=T0) is True


def test_expire_boundary() -> None:
    manager = make_manager()
    session = manager.login("u_1001", now=T0)
    assert manager.is_valid(session.token, now=session.expires_at - timedelta(microseconds=1)) is True
    assert manager.is_valid(session.token, now=session.expires_at) is False
    assert manager.is_valid(session.token, now=session.expires_at + timedelta(seconds=1)) is False


def test_refresh_extends_ttl() -> None:
    manager = make_manager()
    session = manager.login("u_1001", now=T0)
    moment = T0 + timedelta(minutes=10)
    renewed = manager.refresh(session.token, now=moment)
    assert renewed.expires_at == moment + timedelta(minutes=30)
    assert manager.is_valid(session.token, now=moment) is True


def test_logout_invalidates() -> None:
    manager = make_manager()
    session = manager.login("u_1001", now=T0)
    assert manager.logout(session.token) is True
    assert manager.is_valid(session.token, now=T0) is False
    assert manager.logout(session.token) is False
