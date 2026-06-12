"""
[🔴 核心] step5 — 单文件 AI 科研助手（独立 CLI 工具）
重要性: ⭐⭐⭐ (本项目的架构蓝本，保留为独立调试入口)
功能: AST 代码分块索引 + 项目架构分析 + MySQL 元数据索引 + 三源 RAG + 防幻觉 Prompt + 长程记忆
说明: 保持原样不删除，src/analysis/ 和 src/retrieval/ 的核心代码均从中提取
"""

"""
step5_architecture_analysis.py
单文件版本的 AI 科研助手，整合以下功能：
- 基于 AST 的代码按函数/类切分索引
- 在检索结果中显式标注来源文件路径
- 生成项目架构分析报告（模块清单、依赖关系、循环检测）
- MySQL 数据库元数据检索（表结构向量化 + SQL 生成）
- System Prompt 防幻觉约束
- 对话循环和长期记忆管理
- 三源检索：对话历史 + 项目代码 + 数据库结构
"""
import os
import ast
from pathlib import Path
from collections import defaultdict
from datetime import datetime

from dotenv import load_dotenv
from openai import OpenAI
import chromadb
from sentence_transformers import SentenceTransformer
import pymysql

# ==================== 配置区 ====================
load_dotenv()

# --- DeepSeek API ---
MODEL_NAME = "deepseek-v4-flash"          # 也可使用 deepseek-v4-flash
TEMPERATURE = 0.3
MAX_TOKENS = 2000
SYSTEM_PROMPT = "你是一位神经科学和计算建模专家。"
API_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")

# --- 本地嵌入模型 ---
EMBEDDING_MODEL_PATH = "sentence-transformers/all-MiniLM-L6-v2"

# --- 向量数据库 ---
CHROMA_PERSIST_DIR = "./chroma_memory"
COLLECTION_CONVERSATION = "conversation_history"   # 长期对话记忆
COLLECTION_CODE = "project_code_ast"               # AST 分块后的项目代码
COLLECTION_DATABASE_SCHEMA = "database_schema"     # MySQL 表结构元数据

# --- MySQL 连接参数（请在 .env 中配置实际值）---
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "mydb")

# --- 项目分析目标 ---
ANALYZE_PROJECT_ROOT = Path("F:/NeuroSystem/NeuroSystem")  # 要分析的目录，可以改成你的大创项目路径

# 排除模式（支持文件名或目录名部分匹配）
EXCLUDE_PATTERNS = [
    ".git", "__pycache__", "chroma_memory", "local_model",
    "env", "venv", ".venv", ".env", ".gitignore",
    # 过滤开发过程自身脚本（避免分析自己）
    "step1_api_test.py",
    "step2_memory.py",
    "step3_longterm_memory.py",
    "step4_file_index.py",
    "step5_architecture_analysis.py",  # 当前文件自身
]

# --- 检索参数 ---
RETRIEVAL_K_HISTORY = 3      # 从对话历史中检索的条数
RETRIEVAL_K_CODE = 5         # 从代码库中检索的代码块数
RETRIEVAL_K_DATABASE = 3     # 从数据库结构库中检索的条数

# --- Token 预算控制 ---
MAX_CONTEXT_TOKENS = 6000    # 发送给 API 的上下文总 token 上限（含 system + user + history）
MAX_CODE_CHUNK_CHARS = 800   # 单个代码块截断后的最大字符数

# ==================== 初始化层 ====================

# OpenAI 客户端
api_client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=API_BASE_URL)

# 嵌入模型（单例）
print("正在加载嵌入模型（首次运行会下载约80MB）...")
embedding_model = SentenceTransformer(EMBEDDING_MODEL_PATH)

# Chroma 客户端
chroma_client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)

# 获取或创建集合
conversation_col = chroma_client.get_or_create_collection(name=COLLECTION_CONVERSATION)

# 代码集合（将在首次索引时重建）
try:
    code_col = chroma_client.get_collection(COLLECTION_CODE)
except Exception:
    code_col = None

# 数据库元数据集合（将在首次抓取时填充）
try:
    db_schema_col = chroma_client.get_collection(COLLECTION_DATABASE_SCHEMA)
except Exception:
    db_schema_col = None

# ==================== 工具函数：文件排除检查 ====================
def is_excluded(file_path: Path, root: Path) -> bool:
    """判断文件是否在排除列表中"""
    rel_path = file_path.relative_to(root).as_posix()
    for pattern in EXCLUDE_PATTERNS:
        if pattern in file_path.parts or rel_path.endswith(pattern):
            return True
    return False

# ==================== AST 代码分块逻辑 ====================
def extract_code_chunks(file_path: Path) -> list:
    """用 AST 解析单个 Python 文件，按函数和类边界切分成代码块（O(n)，避免重复 walk）"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            source = f.read()
    except Exception:
        return []

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    lines = source.splitlines(keepends=True)
    chunks = []

    # 只遍历顶层节点，方法会通过类体内部遍历收集，避免 O(n²)
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.FunctionDef):
            docstring = ast.get_docstring(node) or ""
            start = node.lineno - 1
            end = (node.end_lineno - 1) if node.end_lineno else start
            code_snippet = "".join(lines[start:end+1])
            chunks.append({
                "type": "function",
                "name": node.name,
                "start_line": node.lineno,
                "end_line": node.end_lineno or node.lineno,
                "code": code_snippet,
                "docstring": docstring[:200]
            })
        elif isinstance(node, ast.ClassDef):
            # 类本身作为一个代码块
            docstring = ast.get_docstring(node) or ""
            start = node.lineno - 1
            end = (node.end_lineno - 1) if node.end_lineno else start
            code_snippet = "".join(lines[start:end+1])
            chunks.append({
                "type": "class",
                "name": node.name,
                "start_line": node.lineno,
                "end_line": node.end_lineno or node.lineno,
                "code": code_snippet,
                "docstring": docstring[:200]
            })
            # 同时将类内的方法也作为独立块（便于细粒度检索）
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.FunctionDef):
                    docstring = ast.get_docstring(child) or ""
                    cs = child.lineno - 1
                    ce = (child.end_lineno - 1) if child.end_lineno else cs
                    code_snippet = "".join(lines[cs:ce+1])
                    chunks.append({
                        "type": "method",
                        "name": f"{node.name}.{child.name}",
                        "start_line": child.lineno,
                        "end_line": child.end_lineno or child.lineno,
                        "code": code_snippet,
                        "docstring": docstring[:200]
                    })

    if not chunks and lines:
        chunks.append({
            "type": "module",
            "name": "__main__",
            "start_line": 1,
            "end_line": len(lines),
            "code": source,
            "docstring": ""
        })

    return chunks

# ==================== 项目代码索引（AST 分块 + 元数据） ====================
def build_project_code_index(root: Path):
    """扫描项目目录，对所有 .py 文件进行 AST 分块，并存入 Chroma"""
    global code_col
    try:
        chroma_client.delete_collection(COLLECTION_CODE)
    except Exception:
        pass
    code_col = chroma_client.create_collection(name=COLLECTION_CODE)

    indexed_count = 0
    for py_file in root.rglob("*.py"):
        if is_excluded(py_file, root):
            continue
        chunks = extract_code_chunks(py_file)
        if not chunks:
            continue
        rel_path = py_file.relative_to(root).as_posix()
        for chunk in chunks:
            embedding_text = f"{chunk['type']} {chunk['name']}: {chunk['docstring']}\n{chunk['code']}"[:1000]
            metadata = {
                "filename": py_file.name,
                "relative_path": rel_path,
                "type": chunk["type"],
                "name": chunk["name"],
                "start_line": chunk["start_line"],
                "end_line": chunk["end_line"],
                "docstring": chunk["docstring"]
            }
            code_col.add(
                documents=[embedding_text],
                metadatas=[metadata],
                ids=[f"{rel_path}:{chunk['type']}:{chunk['name']}:{chunk['start_line']}"]
            )
            indexed_count += 1

    print(f"项目代码索引完成，共 {indexed_count} 个代码块（函数/类）。")

def get_code_col():
    """懒加载：如果代码集合不存在则重新索引"""
    global code_col
    if code_col is None or code_col.count() == 0:
        print("正在构建项目代码索引（AST 分块）...")
        build_project_code_index(ANALYZE_PROJECT_ROOT)
    return code_col

def retrieve_code_blocks(query: str, k: int = RETRIEVAL_K_CODE) -> list:
    """语义检索相关的代码块，返回带完整路径和行号的字典列表"""
    col = get_code_col()
    if col.count() == 0:
        return []
    results = col.query(query_texts=[query], n_results=k)
    snippets = []
    for doc, meta in zip(results['documents'][0], results['metadatas'][0]):
        snippets.append({
            "content": doc,
            "relative_path": meta.get("relative_path", ""),
            "filename": meta.get("filename", ""),
            "type": meta.get("type", ""),
            "name": meta.get("name", ""),
            "start_line": meta.get("start_line", 0),
            "end_line": meta.get("end_line", 0),
        })
    return snippets

# ==================== MySQL 元数据抓取与索引 ====================
def fetch_mysql_metadata():
    """
    连接 MySQL，获取所有表的字段结构，
    将每个表格式化为 Markdown 文本，向量化后存入 database_schema 集合。
    """
    global db_schema_col

    # 删除旧集合（确保数据最新）
    try:
        chroma_client.delete_collection(COLLECTION_DATABASE_SCHEMA)
    except Exception:
        pass
    db_schema_col = chroma_client.create_collection(name=COLLECTION_DATABASE_SCHEMA)

    print(f"正在连接 MySQL ({DB_HOST}:{DB_PORT}/{DB_NAME}) ...")
    conn = None
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            charset='utf8mb4'
        )
    except pymysql.MySQLError:
        # 只打印自定义提示，不泄露连接参数（主机、用户、库名在上一行 print 已显示）
        print("MySQL 连接失败，请检查 .env 中的数据库配置是否正确。")
        print("数据库元数据索引为空，配置正确后重启程序即可自动填充。")
        return

    try:
        with conn.cursor() as cursor:
            # 获取所有表名
            cursor.execute("SHOW TABLES")
            tables = [row[0] for row in cursor.fetchall()]
            print(f"发现 {len(tables)} 张表: {', '.join(tables)}")

            indexed_count = 0
            for table_name in tables:
                # 获取每张表的完整字段信息
                cursor.execute(f"SHOW FULL COLUMNS FROM `{table_name}`")
                columns = cursor.fetchall()
                # SHOW FULL COLUMNS 返回格式：
                # Field, Type, Collation, Null, Key, Default, Extra, Privileges, Comment
                lines = []
                lines.append(f"## 表: `{table_name}`\n")
                lines.append("| 字段名 | 类型 | 允许空 | 键 | 默认值 | 额外 | 注释 |")
                lines.append("|--------|------|--------|-----|--------|------|------|")
                for col in columns:
                    field = col[0]
                    col_type = col[1]
                    nullable = "YES" if col[3] == "YES" else "NO"
                    key = col[4] if col[4] else ""
                    default = str(col[5]) if col[5] is not None else "NULL"
                    extra = col[6] if col[6] else ""
                    comment = col[8] if col[8] else ""
                    lines.append(f"| {field} | {col_type} | {nullable} | {key} | {default} | {extra} | {comment} |")
                lines.append("")
                # 也用自然语言描述一遍，提高语义检索质量
                desc_lines = [f"表 `{table_name}` 包含以下字段："]
                for col in columns:
                    desc_lines.append(f"- **{col[0]}** ({col[1]})" + (f" - {col[8]}" if col[8] else ""))
                natural_text = "\n".join(desc_lines)

                # 合并两种格式作为索引文本
                full_text = "\n".join(lines) + "\n" + natural_text

                # 向量化并存入
                embedding_text = full_text[:2000]  # 截断以防止过长
                db_schema_col.add(
                    documents=[embedding_text],
                    metadatas=[{
                        "table_name": table_name,
                        "column_count": len(columns),
                        "type": "table_schema"
                    }],
                    ids=[f"mysql:{table_name}"]
                )
                indexed_count += 1

            # 存储全表列表块，方便检索所有表名
            all_tables_text = f"当前数据库 '{DB_NAME}' 中共包含 {len(tables)} 张表：{', '.join(tables)}"
            db_schema_col.add(
                documents=[all_tables_text],
                metadatas=[{"type": "all_tables", "table_count": len(tables)}],
                ids=["all_tables_info"]
            )

            print(f"数据库元数据索引完成，共 {indexed_count} 张表。")
    except pymysql.MySQLError:
        print("MySQL 查询执行失败，请检查数据库连接和权限。")
    finally:
        if conn:
            conn.close()

def get_db_schema_col():
    """懒加载：如果数据库元数据集合为空，则自动抓取"""
    global db_schema_col
    if db_schema_col is None or db_schema_col.count() == 0:
        print("数据库元数据为空，正在从 MySQL 抓取...")
        fetch_mysql_metadata()
    return db_schema_col

def retrieve_database_schema(query: str, k: int = RETRIEVAL_K_DATABASE) -> list:
    """语义检索相关的数据库表结构"""
    col = get_db_schema_col()
    if col is None or col.count() == 0:
        return []
    results = col.query(query_texts=[query], n_results=k)
    snippets = []
    for doc, meta in zip(results['documents'][0], results['metadatas'][0]):
        entry = {
            "content": doc,
            "type": meta.get("type", ""),
        }
        if meta.get("type") == "all_tables":
            entry["table_name"] = "__all_tables__"
            entry["column_count"] = meta.get("table_count", 0)
        else:
            entry["table_name"] = meta.get("table_name", "")
            entry["column_count"] = meta.get("column_count", 0)
        snippets.append(entry)
    return snippets

# ==================== 架构分析器 ====================
class ProjectAnalyzer:
    """扫描项目文件，生成架构报告（模块清单、依赖关系、循环依赖）"""
    def __init__(self, root: Path):
        self.root = root
        # modules: rel_path -> 模块信息
        self.modules = {}
        # module_name -> rel_path 映射表，用于将导入名匹配到文件路径
        self._module_map = {}
        self.dep_graph = defaultdict(set)

    @staticmethod
    def _rel_path_to_module_name(rel_path: str) -> str:
        """将相对文件路径转换为 Python 模块名（如 'utils/helpers.py' -> 'utils.helpers'）"""
        name = rel_path.replace("\\", "/")
        if name.endswith(".py"):
            name = name[:-3]
        # __init__.py 对应其父目录名
        if name.endswith("/__init__"):
            name = name[:-9]  # 去掉 "/__init__"
        return name.replace("/", ".")

    def _build_module_map(self):
        """第一遍扫描：建立所有 .py 文件的 rel_path，构建 module_name -> rel_path 映射"""
        self.modules = {}
        self._module_map = {}
        for py_file in self.root.rglob("*.py"):
            if is_excluded(py_file, self.root):
                continue
            rel_path = py_file.relative_to(self.root).as_posix()
            module_name = self._rel_path_to_module_name(rel_path)
            self._module_map[module_name] = rel_path
            # 预占位（第二遍填充详细信息）
            self.modules[rel_path] = {
                "source": "",
                "imports": [],
                "classes": [],
                "functions": [],
                "line_count": 0,
                "module_name": module_name,
            }

    def _is_project_module(self, name: str) -> bool:
        """判断一个导入名是否对应项目内的模块（支持 'os'、'utils.helpers' 等形式）"""
        if name in self._module_map:
            return True
        # import foo.bar -> 取顶层 foo 判断
        top = name.split(".")[0]
        return top in self._module_map

    def _resolve_relative_import(self, rel_path: str, level: int, module: str | None) -> str | None:
        """将相对导入（from .xxx import yyy）转换为模块名，仅返回项目内存在的依赖"""
        # 先把当前文件的模块名算出来
        current_module = self._rel_path_to_module_name(rel_path)
        parts = current_module.split(".")
        # level=1 表示当前包，level=2 表示父包...
        for _ in range(level - 1):
            if parts:
                parts.pop()
            else:
                return None
        if module:
            parts.append(module)
        if not parts:
            return None
        candidate = ".".join(parts)
        # 通过 _module_map 检查是否为项目内模块
        return candidate if candidate in self._module_map else None

    def _analyze_file_imports(self, file_path: Path, rel_path: str) -> tuple:
        """解析单个文件的 AST，返回 (imports列表, classes列表, functions列表, 源代码)"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                source = f.read()
        except Exception:
            return [], [], [], ""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return [], [], [], source

        imports = []
        classes = []
        functions = []

        # 预收集类内方法名
        class_method_names = set()
        for cls_node in ast.walk(tree):
            if isinstance(cls_node, ast.ClassDef):
                for item in cls_node.body:
                    if isinstance(item, ast.FunctionDef):
                        class_method_names.add(item.name)

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level > 0:
                    resolved = self._resolve_relative_import(rel_path, node.level, node.module)
                    if resolved:
                        imports.append(resolved)
                elif node.module:
                    imports.append(node.module)
            elif isinstance(node, ast.ClassDef):
                methods = [m.name for m in node.body if isinstance(m, ast.FunctionDef)]
                classes.append({
                    "name": node.name,
                    "line": node.lineno,
                    "methods": methods,
                    "bases": [self._name(b) for b in node.bases]
                })
            elif isinstance(node, ast.FunctionDef):
                if node.name not in class_method_names:
                    functions.append({
                        "name": node.name,
                        "line": node.lineno,
                        "args": [a.arg for a in node.args.args],
                        "decorators": [d.id for d in node.decorator_list if isinstance(d, ast.Name)]
                    })

        return imports, classes, functions, source

    def scan(self):
        """两遍扫描：① 构建模块名映射 ② 解析所有文件的依赖关系"""
        # ----- 第一遍：构建模块映射（此时 _module_map 已完整）-----
        self._build_module_map()

        # ----- 第二遍：解析每个文件的导入和结构 -----
        for rel_path in list(self.modules.keys()):
            py_file = self.root / rel_path
            imports, classes, functions, source = self._analyze_file_imports(py_file, rel_path)
            line_count = len(source.splitlines()) if source else 0
            self.modules[rel_path] = {
                "source": source,
                "imports": imports,
                "classes": classes,
                "functions": functions,
                "line_count": line_count,
                "module_name": self._module_map.get(rel_path, rel_path),
            }
            # 构建依赖图：只保留项目内的模块
            for imp in imports:
                if imp in self._module_map:
                    self.dep_graph[rel_path].add(imp)

        # 构建反向依赖
        self.reverse_deps = defaultdict(set)
        for mod, deps in self.dep_graph.items():
            for dep in deps:
                dep_path = self._module_map.get(dep)
                if dep_path and dep_path in self.modules:
                    self.reverse_deps[dep_path if dep_path else dep].add(mod)

    @staticmethod
    def _name(node):
        """将 AST 节点转为字符串表示（静态方法，不可使用 self）"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{ProjectAnalyzer._name(node.value)}.{node.attr}"
        return str(node)

    def detect_circular(self) -> list:
        circular = []
        visited = set()
        stack = []

        def dfs(mod):
            if mod in stack:
                cycle = stack[stack.index(mod):] + [mod]
                circular.append(cycle)
                return
            if mod in visited or mod not in self.modules:
                return
            visited.add(mod)
            stack.append(mod)
            for dep in self.dep_graph.get(mod, set()):
                dep_path = self._module_map.get(dep)
                if dep_path:
                    dfs(dep_path)
            stack.pop()

        for mod in self.modules:
            dfs(mod)
        return circular

    def generate_report(self) -> str:
        report = []
        report.append("# 项目架构分析报告\n")
        report.append(f"**分析根目录**: {self.root}")
        report.append(f"**模块总数**: {len(self.modules)}")
        total_lines = sum(m["line_count"] for m in self.modules.values())
        report.append(f"**总代码行数**: {total_lines}")
        total_classes = sum(len(m["classes"]) for m in self.modules.values())
        total_funcs = sum(len(m["functions"]) for m in self.modules.values())
        report.append(f"**独立类数量**: {total_classes}")
        report.append(f"**独立函数数量**: {total_funcs}\n")

        report.append("## 模块清单\n")
        for rel_path, info in self.modules.items():
            mod_name = info.get("module_name", rel_path)
            report.append(f"### {mod_name} (`{rel_path}`, {info['line_count']} 行)")
            if info['classes']:
                for c in info['classes']:
                    report.append(f"- **类** `{c['name']}` (行 {c['line']}), 方法: {', '.join(c['methods'])}")
            if info['functions']:
                for f in info['functions']:
                    report.append(f"- **函数** `{f['name']}` (行 {f['line']}), 参数: {f['args']}")
            report.append("")

        report.append("## 模块间依赖关系\n")
        for mod, deps in self.dep_graph.items():
            # 将模块名转为更可读的形式
            mod_label = self.modules.get(mod, {}).get("module_name", mod)
            project_deps = []
            for d in deps:
                d_path = self._module_map.get(d)
                if d_path and d_path in self.modules:
                    project_deps.append(self.modules[d_path].get("module_name", d))
            if project_deps:
                report.append(f"- `{mod_label}` 依赖: {', '.join(project_deps)}")
        report.append("")

        circular = self.detect_circular()
        if circular:
            report.append("## ⚠️ 循环依赖警告")
            for cycle in circular:
                path_str = " → ".join(cycle)
                report.append(f"- {path_str}")
        else:
            report.append("## ✅ 未检测到循环依赖")
        report.append("")

        long_files = [(m, info["line_count"]) for m, info in self.modules.items() if info["line_count"] > 300]
        if long_files:
            report.append("## 过长文件（>300行）")
            for m, cnt in long_files:
                label = self.modules[m].get("module_name", m)
                report.append(f"- `{label}` (`{m}`): {cnt} 行")
        return "\n".join(report)

# ==================== 长期记忆管理 ====================
def save_conversation(user_input: str, ai_answer: str):
    text = f"用户: {user_input}\nAI: {ai_answer}"
    timestamp = datetime.now().isoformat()
    conversation_col.add(
        documents=[text],
        metadatas=[{"timestamp": timestamp, "type": "chat"}],
        ids=[timestamp + "_chat"]
    )

def retrieve_conversation(query: str, k: int = RETRIEVAL_K_HISTORY) -> list:
    if conversation_col.count() == 0:
        return []
    results = conversation_col.query(query_texts=[query], n_results=k)
    return results['documents'][0] if results['documents'] else []

# ==================== 架构报告生成（按需，带 mtime 缓存） ====================
_report_cache_text: str | None = None
_report_cache_mtime: float = 0.0  # 上次缓存时项目内最新 .py 文件的 mtime

def get_architecture_report() -> str:
    """生成架构报告，如果项目文件未被修改则复用缓存"""
    global _report_cache_text, _report_cache_mtime

    # 扫描所有项目 .py 文件的最新 mtime
    latest_mtime = 0.0
    for py_file in ANALYZE_PROJECT_ROOT.rglob("*.py"):
        if is_excluded(py_file, ANALYZE_PROJECT_ROOT):
            continue
        try:
            mtime = os.path.getmtime(py_file)
            if mtime > latest_mtime:
                latest_mtime = mtime
        except OSError:
            continue

    # 如果缓存有效且项目文件未变化，直接返回缓存
    if _report_cache_text is not None and latest_mtime <= _report_cache_mtime:
        print("  [缓存] 项目文件未变化，复用上次架构报告。")
        return _report_cache_text

    # 重新生成报告
    print("  [扫描] 检测到文件变化或首次运行，正在全量分析项目...")
    analyzer = ProjectAnalyzer(ANALYZE_PROJECT_ROOT)
    analyzer.scan()
    _report_cache_text = analyzer.generate_report()
    _report_cache_mtime = latest_mtime
    return _report_cache_text

# ==================== Token 估算 ====================
def _estimate_tokens(text: str) -> int:
    """粗略估算 token 数（中英文混合场景，按字符数/4 近似）"""
    return len(text) // 4


def _truncate_context_by_budget(messages: list, max_token_budget: int) -> list:
    """从后往前保留消息，确保总 token 不超过预算（至少保留 user 消息）"""
    if not messages:
        return messages
    total = sum(_estimate_tokens(m.get("content", "")) for m in messages)
    if total <= max_token_budget:
        return messages

    # 保留最后一条 user 消息，从前面依次丢弃 system 上下文
    budget = max_token_budget
    result = []
    # 从后往前遍历，保证至少最后一条 user 消息能留下
    for m in reversed(messages):
        tokens = _estimate_tokens(m.get("content", ""))
        if budget - tokens >= 0 or not result:
            result.insert(0, m)
            budget -= tokens
        else:
            break
    # 如果截断后仍超预算，强制裁剪最后一条消息的内容
    if _estimate_tokens(result[-1].get("content", "")) > max_token_budget // 2:
        content = result[-1]["content"]
        max_chars = max_token_budget * 4 // 2
        result[-1]["content"] = content[:max_chars] + "\n\n# ... [截断：上下文过长]"
    return result


# ==================== 三源检索 + 防幻觉 Prompt 构建 ====================
def build_system_context(user_input: str) -> list:
    """
    构建增强系统上下文：
    - 长期记忆（历史对话）
    - 项目代码片段
    - 数据库表结构（关键词触发）
    - 架构报告（关键词触发）
    - 防幻觉指令 / SQL 生成指令
    """
    context_messages = []

    # 1. 长期记忆
    memory_snippets = retrieve_conversation(user_input)
    if memory_snippets:
        memory_text = "【与当前问题相关的历史讨论】\n" + "\n---\n".join(memory_snippets)
        context_messages.append({"role": "system", "content": memory_text})

    # 2. 代码片段检索（在源头截断每个代码块，避免事后解析代码围栏）
    code_blocks = retrieve_code_blocks(user_input)
    if code_blocks:
        code_text_parts = []
        for block in code_blocks:
            content = block['content']
            if len(content) > MAX_CODE_CHUNK_CHARS:
                content = content[:MAX_CODE_CHUNK_CHARS] + "\n    # ... [截断：代码过长]"
            code_text_parts.append(
                f"### {block['type']} `{block['name']}`\n"
                f"**文件**: `{block['relative_path']}` (行 {block['start_line']}-{block['end_line']})\n"
                f"```python\n{content}\n```"
            )
        code_text = "【相关项目代码片段】\n\n" + "\n\n".join(code_text_parts)
        context_messages.append({"role": "system", "content": code_text})

    # 3. 数据库元数据检索（关键词触发）
    db_keywords = ["SQL", "查询", "数据表", "表结构", "字段", "连接", "MySQL", "数据库", "SELECT", "INSERT", "UPDATE", "DELETE", "JOIN", "建表"]
    if any(kw.lower() in user_input.lower() for kw in db_keywords):
        schema_snippets = retrieve_database_schema(user_input)
        if schema_snippets:
            schema_text_parts = []
            for snip in schema_snippets:
                if snip.get("type") == "all_tables":
                    schema_text_parts.append(
                        f"### 📋 全表列表\n{snip['content']}"
                    )
                else:
                    schema_text_parts.append(
                        f"### 表: `{snip['table_name']}` ({snip['column_count']} 个字段)\n"
                        f"{snip['content']}"
                    )
            schema_text = "【相关数据库表结构】\n\n" + "\n\n".join(schema_text_parts)
            context_messages.append({"role": "system", "content": schema_text})

            # SQL 生成指令
            sql_instruction = (
                "请基于上述【数据库表结构】，生成准确的 MySQL 查询语句。"
                "确保：\n"
                "- 字段名和表名与上述结构完全一致\n"
                "- 使用合理的 JOIN 条件\n"
                "- 添加必要的注释\n"
                "- 如果用户需求不明确，请先列出需要确认的假设"
            )
            context_messages.append({"role": "system", "content": sql_instruction})

    # 4. 架构报告触发
    architecture_keywords = ["架构", "结构", "设计", "依赖", "重构", "改进建议", "分析项目", "循环依赖", "模块划分"]
    if any(kw in user_input for kw in architecture_keywords):
        print("检测到架构分析请求，正在生成报告...")
        report = get_architecture_report()
        context_messages.append({"role": "system", "content": "【项目架构分析报告】\n" + report})
        architecture_instruction = (
            "你是一位资深 Python 项目架构师。请严格依据上面提供的【项目架构分析报告】和【代码片段】回答用户问题。\n"
            "要求：\n"
            "- 只使用报告中明确提供的事实，不得编造不存在于报告中的信息。\n"
            "- 对于报告未覆盖的方面，请明确说明“根据现有信息无法确定”。\n"
            "- 对于分析到的问题，按优先级（高/中/低）列出建议，并给出具体的重构示例。\n"
            "- 所有引用代码时，请注明文件路径和行号。"
        )
        context_messages.append({"role": "system", "content": architecture_instruction})
    else:
        normal_instruction = (
            "请根据提供的对话历史、代码片段和数据库结构回答用户的问题。"
            "如果引用了代码，请注明来源文件路径。如果不确定，请如实说明。"
        )
        context_messages.append({"role": "system", "content": normal_instruction})

    return context_messages

# ==================== 对话循环 ====================
def chat_with_memory(user_input: str, recent_history: list = None):
    if recent_history is None:
        recent_history = [{"role": "system", "content": SYSTEM_PROMPT}]

    extra_context = build_system_context(user_input)
    full_messages = recent_history.copy()
    full_messages.extend(extra_context)
    full_messages.append({"role": "user", "content": user_input})

    # Token 预算截断：防止上下文超长导致 API 拒绝
    full_messages = _truncate_context_by_budget(full_messages, MAX_CONTEXT_TOKENS)

    try:
        response = api_client.chat.completions.create(
            model=MODEL_NAME,
            messages=full_messages,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS
        )
        ai_answer = response.choices[0].message.content
    except Exception as e:
        ai_answer = f"API 调用失败: {str(e)}"

    recent_history.append({"role": "user", "content": user_input})
    recent_history.append({"role": "assistant", "content": ai_answer})
    save_conversation(user_input, ai_answer)
    return ai_answer, recent_history

# ==================== 交互主循环 ====================
if __name__ == "__main__":
    print("\n===== 第五步：项目架构分析助手（三源检索版） =====\n")

    # 首次启动时构建代码索引
    get_code_col()
    # 尝试连接数据库并抓取元数据（如果集合为空）
    get_db_schema_col()

    conv_count = conversation_col.count()
    code_count = code_col.count() if code_col else 0
    db_count = db_schema_col.count() if db_schema_col else 0
    print(f"向量数据库状态：")
    print(f"  对话历史记忆: {conv_count} 条")
    print(f"  项目代码块 (AST): {code_count} 个")
    print(f"  数据库元数据: {db_count} 个表结构\n")

    print("提示：")
    print("  - 输入 'memory' 查看统计")
    print("  - 输入 'exit' 退出")
    print("  - 输入 'fetch_db' 重新抓取数据库元数据")
    print("  - 当问题包含“架构”“依赖”等词时自动生成分析报告")
    print("  - 当问题包含“SQL”“查询”“表结构”等词时自动检索数据库结构\n")

    messages = None
    while True:
        try:
            user_input = input("你: ")
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input:
            continue
        if user_input.lower() == "exit":
            break
        elif user_input.lower() == "memory":
            conv_count = conversation_col.count()
            code_count = code_col.count() if code_col else 0
            db_count = db_schema_col.count() if db_schema_col else 0
            print(f"对话历史: {conv_count} 条 | 项目代码块: {code_count} 个 | 数据库元数据: {db_count} 个表结构")
            continue
        elif user_input.lower() == "fetch_db":
            fetch_mysql_metadata()
            continue

        ai_answer, messages = chat_with_memory(user_input, messages)
        print(f"AI: {ai_answer}\n")

    print("对话已保存。再见！")