"""
[🟢 工具] 简易用户认证 + 会话管理
功能: 基于 JSON 文件的用户管理（登录/注册/会话持久化）
      会话 Token 用于浏览器刷新后免登录（5 分钟内有效）
"""
import json
import os
import hashlib
import uuid
import time
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict

_USERS_FILE = Path(__file__).parent.parent.parent / "data" / "users.json"
_SESSIONS_FILE = Path(__file__).parent.parent.parent / "data" / "sessions.json"

# 会话有效期 5 分钟
_SESSION_TTL = 300  # 5 * 60


def _hash_password(password: str) -> str:
    """简单密码哈希（生产环境应使用 bcrypt）"""
    return hashlib.sha256(password.encode()).hexdigest()


def _load_users() -> Dict:
    if _USERS_FILE.exists():
        try:
            return json.loads(_USERS_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"users": []}
    return {"users": []}


def _save_users(data: Dict):
    _USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    _USERS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_sessions() -> Dict:
    if _SESSIONS_FILE.exists():
        try:
            return json.loads(_SESSIONS_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"sessions": []}
    return {"sessions": []}


def _save_sessions(data: Dict):
    _SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    _SESSIONS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _cleanup_expired_sessions():
    """清理过期会话"""
    data = _load_sessions()
    now = time.time()
    data["sessions"] = [s for s in data["sessions"] if s["expires_at"] > now]
    _save_sessions(data)


def register(username: str, password: str) -> dict:
    """注册新用户"""
    data = _load_users()
    if any(u["username"] == username for u in data["users"]):
        return {"success": False, "error": "用户名已存在"}
    data["users"].append({
        "username": username,
        "password_hash": _hash_password(password),
        "created_at": datetime.now().isoformat(),
    })
    _save_users(data)
    return {"success": True, "username": username}


def login(username: str, password: str) -> dict:
    """用户登录验证，成功后颁发会话 token"""
    data = _load_users()
    for u in data["users"]:
        if u["username"] == username and u["password_hash"] == _hash_password(password):
            token = str(uuid.uuid4())
            now = time.time()
            session_data = _load_sessions()
            session_data["sessions"].append({
                "token": token,
                "username": username,
                "created_at": now,
                "expires_at": now + _SESSION_TTL,
            })
            _save_sessions(session_data)
            return {"success": True, "username": username, "token": token}
    return {"success": False, "error": "用户名或密码错误"}


def validate_token(token: str) -> Optional[str]:
    """验证会话 token，返回用户名或 None"""
    _cleanup_expired_sessions()
    data = _load_sessions()
    now = time.time()
    for s in data["sessions"]:
        if s["token"] == token and s["expires_at"] > now:
            return s["username"]
    return None


def logout(token: str):
    """删除指定 token 的会话"""
    data = _load_sessions()
    data["sessions"] = [s for s in data["sessions"] if s["token"] != token]
    _save_sessions(data)
