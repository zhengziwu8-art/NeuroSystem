"""
[🟢 工具] 对话持久化
功能: 基于 JSON 文件的用户对话存储（登录后跨会话保留）
"""
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

_DATA_DIR = Path(__file__).parent.parent.parent / "data" / "conversations"


def _user_file(username: str) -> Path:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    return _DATA_DIR / f"{username}.json"


def load_conversations(username: str) -> List[Dict]:
    """加载用户的历史对话列表"""
    path = _user_file(username)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []


def save_conversations(username: str, conversations: List[Dict]):
    """保存用户的对话列表"""
    path = _user_file(username)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(conversations, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def export_conversation(conversation: Dict) -> str:
    """导出单条对话为 JSON 字符串"""
    return json.dumps(conversation, ensure_ascii=False, indent=2)
