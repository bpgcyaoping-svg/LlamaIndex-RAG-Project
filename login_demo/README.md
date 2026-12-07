# login_demo（Python 版）

登录会话示例项目，用于作业一（pi 项目长期记忆）与作业二（RAG 语料来源）。

## 结构

- `src/login_demo/session.py`：会话签发、到期判定、续期与退出。
- `tests/auth/test_session.py`：会话测试。
- `docs/testing-guide.md`：测试入口与运行命令。
- `docs/session-rules.md`：会话有效期规则。

## 运行测试

```bash
cd login_demo
python -m pytest tests/auth/test_session.py -q
```

## 会话规则

- 有效期 30 分钟，从签发时刻开始计时。
- `now == expires_at` 判定为已过期。
- 续期后到期时间 = 刷新时刻 + 30 分钟。
- 退出登录后令牌立即失效。
