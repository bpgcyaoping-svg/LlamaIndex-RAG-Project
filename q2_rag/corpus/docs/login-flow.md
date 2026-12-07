# 登录调用链

```
POST /api/login
  -> routes/login.py        读取 email/password
  -> services/auth_service  校验密码
  -> repositories/users     查询用户
  -> session.py             签发令牌并设置 expires_at
  -> 200 { access_token }
```

鉴权：

```
GET /api/profile
  -> middleware/auth.py     读取 Authorization: Bearer <token>
  -> session.py             判断 now < expires_at
  -> 200 { user }
```

会话核心在 `app/session.py`：有效期常量 `SESSION_TTL_SECONDS`，判定函数 `is_session_valid`。
