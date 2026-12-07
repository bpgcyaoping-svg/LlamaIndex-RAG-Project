"""login_demo 的登录会话实现（作业用最小可运行版本）。

规则来自 docs/session-rules.md：
- 登录会话有效期 30 分钟，从签发时刻开始计时；
- 到期边界 now == expires_at 视为已过期（有效条件 now < expires_at）；
- 续期后新的到期时间 = 刷新时刻 + 30 分钟；
- 退出登录后同一令牌立即失效。
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

SESSION_TTL_MINUTES = 30


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Session:
    user_id: str
    token: str
    issued_at: datetime
    expires_at: datetime


class SessionManager:
    """内存会话存储；令牌为不可预测随机串。"""

    def __init__(self, ttl_minutes: int = SESSION_TTL_MINUTES) -> None:
        self.ttl = timedelta(minutes=ttl_minutes)
        self._sessions: dict[str, Session] = {}

    def login(self, user_id: str, now: datetime | None = None) -> Session:
        moment = now or utcnow()
        session = Session(
            user_id=user_id,
            token=secrets.token_urlsafe(24),
            issued_at=moment,
            expires_at=moment + self.ttl,
        )
        self._sessions[session.token] = session
        return session

    def get(self, token: str) -> Session | None:
        return self._sessions.get(token)

    def is_valid(self, token: str, now: datetime | None = None) -> bool:
        session = self._sessions.get(token)
        if session is None:
            return False
        moment = now or utcnow()
        # 到期边界：now == expires_at 已经无效，有效条件写作 now < expires_at。
        return moment < session.expires_at

    def refresh(self, token: str, now: datetime | None = None) -> Session:
        moment = now or utcnow()
        if not self.is_valid(token, now=moment):
            raise ValueError("session is missing or expired")
        old = self._sessions[token]
        renewed = Session(
            user_id=old.user_id,
            token=old.token,
            issued_at=old.issued_at,
            expires_at=moment + self.ttl,
        )
        self._sessions[token] = renewed
        return renewed

    def logout(self, token: str) -> bool:
        return self._sessions.pop(token, None) is not None

    def remaining_minutes(self, token: str, now: datetime | None = None) -> float | None:
        session = self._sessions.get(token)
        if session is None:
            return None
        moment = now or utcnow()
        return (session.expires_at - moment).total_seconds() / 60
