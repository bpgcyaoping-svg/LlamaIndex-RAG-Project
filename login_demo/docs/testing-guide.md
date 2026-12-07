# login_demo 会话测试说明

## 测试入口

- 测试文件：`tests/auth/test_session.py`
- 运行命令：`python -m pytest tests/auth/test_session.py -q`
- 运行目录：`login_demo/`
- 依赖：`pytest`

## 覆盖内容

| 用例 | 验证点 |
| --- | --- |
| `test_default_ttl_is_30_minutes` | 会话有效期为 30 分钟 |
| `test_expire_boundary` | `now == expires_at` 判定为已过期 |
| `test_refresh_extends_ttl` | 续期后到期时间推迟 30 分钟 |
| `test_logout_invalidates` | 退出登录后令牌立即失效 |

## 来源

- 实现：`src/login_demo/session.py`
- 规则：`docs/session-rules.md`（30 分钟、边界 `now < expires_at`、续期 +30 分钟）
