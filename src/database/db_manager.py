"""
[⚪ 遗留] SQLite 数据库管理器（未接线，保留参考）
重要性: ⭐ (遗留代码，未被任何活跃模块调用)
调用方: 无
说明: 实现了 SQLite 数据库初始化与 CRUD 操作（聊天历史、缓存、注释），功能已被 MemoryStore 覆盖
"""
import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from contextlib import contextmanager
import logging

logger = logging.getLogger(__name__)


class DatabaseManager:
    """SQLite 数据库管理器"""
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or "data/neurosystem.db"
        self._ensure_db_dir()
        self._init_tables()
    
    def _ensure_db_dir(self):
        """确保数据库目录存在"""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)
    
    @contextmanager
    def get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def _init_tables(self):
        """初始化数据库表"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # 会话历史表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    task_type TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 查询缓存表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS query_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    neuron_id INTEGER NOT NULL,
                    query_type TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP,
                    UNIQUE(neuron_id, query_type)
                )
            ''')
            
            # 神经元标注表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS neuron_annotations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    neuron_id INTEGER NOT NULL UNIQUE,
                    name TEXT,
                    cell_type TEXT,
                    brain_region TEXT,
                    tags TEXT,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 仿真记录表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS simulation_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_neuron_id INTEGER NOT NULL,
                    target_count INTEGER,
                    code_path TEXT,
                    parameters_json TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            logger.info(f"数据库表初始化完成: {self.db_path}")
    
    # ==================== 会话历史 ====================
    
    def save_message(
        self, 
        session_id: str, 
        role: str, 
        content: str, 
        task_type: str = None
    ):
        """保存聊天消息"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO chat_history (session_id, role, content, task_type)
                VALUES (?, ?, ?, ?)
            ''', (session_id, role, content, task_type))
    
    def get_session_history(
        self, 
        session_id: str, 
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """获取会话历史"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT role, content, task_type, created_at
                FROM chat_history
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            ''', (session_id, limit))
            
            rows = cursor.fetchall()
            return [dict(row) for row in reversed(rows)]
    
    def clear_session(self, session_id: str):
        """清空会话历史"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM chat_history WHERE session_id = ?', (session_id,))
    
    # ==================== 查询缓存 ====================
    
    def get_cached_query(
        self, 
        neuron_id: int, 
        query_type: str
    ) -> Optional[Dict[str, Any]]:
        """获取缓存的查询结果"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT result_json, created_at
                FROM query_cache
                WHERE neuron_id = ? AND query_type = ?
                AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
            ''', (neuron_id, query_type))
            
            row = cursor.fetchone()
            if row:
                return json.loads(row["result_json"])
            return None
    
    def cache_query_result(
        self, 
        neuron_id: int, 
        query_type: str, 
        result: Dict[str, Any],
        ttl_hours: int = 24
    ):
        """缓存查询结果"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            expires_at = datetime.now().timestamp() + (ttl_hours * 3600)
            
            cursor.execute('''
                INSERT OR REPLACE INTO query_cache 
                (neuron_id, query_type, result_json, expires_at)
                VALUES (?, ?, ?, datetime(?, 'unixepoch'))
            ''', (neuron_id, query_type, json.dumps(result), expires_at))
    
    def clear_cache(self):
        """清空所有缓存"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM query_cache')
    
    # ==================== 神经元标注 ====================
    
    def save_annotation(
        self,
        neuron_id: int,
        name: str = None,
        cell_type: str = None,
        brain_region: str = None,
        tags: List[str] = None,
        notes: str = None
    ):
        """保存神经元标注"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO neuron_annotations
                (neuron_id, name, cell_type, brain_region, tags, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (
                neuron_id, 
                name, 
                cell_type, 
                brain_region, 
                json.dumps(tags) if tags else None,
                notes
            ))
    
    def get_annotation(self, neuron_id: int) -> Optional[Dict[str, Any]]:
        """获取神经元标注"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM neuron_annotations WHERE neuron_id = ?
            ''', (neuron_id,))
            
            row = cursor.fetchone()
            if row:
                result = dict(row)
                if result.get("tags"):
                    result["tags"] = json.loads(result["tags"])
                return result
            return None
    
    # ==================== 仿真记录 ====================
    
    def save_simulation_record(
        self,
        source_neuron_id: int,
        target_count: int,
        code_path: str,
        parameters: Dict[str, Any]
    ):
        """保存仿真记录"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO simulation_records
                (source_neuron_id, target_count, code_path, parameters_json)
                VALUES (?, ?, ?, ?)
            ''', (source_neuron_id, target_count, code_path, json.dumps(parameters)))
    
    def get_simulation_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取仿真历史"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM simulation_records
                ORDER BY created_at DESC
                LIMIT ?
            ''', (limit,))
            
            return [dict(row) for row in cursor.fetchall()]


# 全局实例
_db_manager: Optional[DatabaseManager] = None


def get_db_manager() -> DatabaseManager:
    """获取数据库管理器实例"""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager


# ==================== MySQL 数据查询（新增） ====================
import pymysql


def query_mysql_pathways(source_region: str, target_region: str) -> str:
    """查询两个脑区之间的神经通路（AL 到 MB 等）"""
    # 请将下面的连接信息替换为你的实际 MySQL 配置
    conn = pymysql.connect(
        host='localhost',
        user='root',  # 你的用户名
        password='root123',  # 你的密码
        database='flywire',  # 你的数据库名
        charset='utf8mb4'
    )
    cursor = conn.cursor()

    # 查询：找出所有从 source_region 到 target_region 的直接连接
    sql = """
        SELECT 
            conn.pre_root_id,
            pre_class.side AS pre_side,
            pre_class.class AS pre_class,
            conn.post_root_id,
            post_class.side AS post_side,
            post_class.class AS post_class,
            conn.syn_count,
            conn.nt_type,
            conn.neuropil
        FROM connection conn
        JOIN classification pre_class ON conn.pre_root_id = pre_class.root_id
        JOIN classification post_class ON conn.post_root_id = post_class.root_id
        WHERE conn.neuropil LIKE %s 
           OR conn.neuropil LIKE %s
        LIMIT 20
    """
    # 模糊匹配 AL 和 MB（因为 neuropil 字段可能包含具体亚区，如 'AL_R'、'MB_CA' 等）
    cursor.execute(sql, (f'%{source_region}%', f'%{target_region}%'))

    rows = cursor.fetchall()
    conn.close()

    if not rows:
        return f"未找到从 {source_region} 到 {target_region} 的直接连接记录。"

    # 格式化返回结果
    result = f"从 {source_region} 到 {target_region} 的直接连接（前 20 条）：\n"
    result += f"{'pre_root_id':<18} {'pre_side':<6} {'pre_class':<20} -> {'post_root_id':<18} {'post_side':<6} {'post_class':<20} {'syn_count':<8} {'nt_type':<10}\n"
    result += "-" * 120 + "\n"

    for row in rows:
        result += f"{row[0]:<18} {row[1] or 'N/A':<6} {(row[2] or 'N/A')[:18]:<20} -> {row[3]:<18} {row[4] or 'N/A':<6} {(row[5] or 'N/A')[:18]:<20} {row[6]:<8} {row[7] or 'N/A':<10}\n"

    return result