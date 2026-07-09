"""逐项验证所有项目核心功能"""
import sys, requests, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from src.utils.config import settings
from src.tools.definitions import get_tool_definitions

API = "http://127.0.0.1:8000"

results = []

def check(name, ok, detail=""):
    s = "OK" if ok else "FAIL"
    results.append((s, name, detail))
    print(f"  [{s}] {name}: {detail[:80] if detail else ''}")

print("=" * 60)
print("NeuroSystem 全功能验证")
print("=" * 60)

# 1. API 连接
print("\n--- API 连接 ---")
try:
    r = requests.get(f"{API}/health", timeout=3)
    check("API /health", r.status_code == 200, f"HTTP {r.status_code}")
    if r.status_code == 200:
        j = r.json()
        check("API status", j.get("status") == "healthy")
        agents = j.get("services", {}).get("agents", {})
        check("Agent 注册", len(agents) == 4, f"agents: {list(agents.keys())}")
except Exception as e:
    check("API 连接", False, f"未启动: {e}")
    print("\n⚠️  API 未启动，无法继续。请运行: python main.py api")
    sys.exit(1)

# 2. 工具定义
tools = get_tool_definitions()
check("FC 工具数", len(tools) == 6, f"{len(tools)} 个: {[t['function']['name'] for t in tools]}")
has_cave = any(t["function"]["name"] == "cave_query" for t in tools)
check("cave_query 工具", has_cave)

# 3. 配置
check("CAVE_DATASTACK", settings.CAVE_DATASTACK == "flywire_fafb_public")
check("CHROMA 目录", "data/chroma" in settings.CHROMA_PERSIST_DIR)
check("SYNAPSE_SCALING", settings.SYNAPSE_SCALING_FACTOR == 0.05)
check("API Key 长度", len(settings.DEEPSEEK_API_KEY) > 10)

# 4. MySQL 连接
print("\n--- MySQL ---")
import pymysql
try:
    c = pymysql.connect(host=settings.DB_HOST, user=settings.DB_USER,
                        password=settings.DB_PASSWORD, database=settings.DB_NAME,
                        charset='utf8mb4', connect_timeout=5)
    cur = c.cursor()
    cur.execute("SELECT COUNT(*) FROM connection")
    check("connection 表", True, f"{cur.fetchone()[0]:,} 行")
    
    cur.execute("SELECT COUNT(*) FROM connections_no_threshold")
    check("connections_no_threshold", True, f"{cur.fetchone()[0]:,} 行")
    
    cur.execute("SELECT COUNT(*) FROM names UNION ALL SELECT COUNT(*) FROM neurons UNION ALL SELECT COUNT(*) FROM classification")
    rows = cur.fetchall()
    check("names/neurons/classification", True, f"{rows[0][0]}/{rows[1][0]}/{rows[2][0]}")
    
    c.close()
except Exception as e:
    check("MySQL 连接", False, str(e)[:60])

# 5. SQL 执行器
print("\n--- SQL Executor ---")
from src.services.sql_executor import get_sql_executor
exe = get_sql_executor()
r = exe.execute("SELECT COUNT(*) FROM connection")
check("SELECT 执行", r["success"], f"total={r.get('total',0)}")
r2 = exe.execute("SELECT 1; DROP TABLE connection")
check("多语句拦截", not r2["success"], r2.get("error",""))
r3 = exe.execute("DROP TABLE connection")
check("非SELECT拦截", not r3["success"], r3.get("error",""))

# 6. FlyWire
print("\n--- FlyWire CAVE ---")
from src.services.flywire_service import get_flywire_service
srv = get_flywire_service()
check("数据栈配置", "public" in srv.datastack, srv.datastack)

# 7. Coordinator 路由
print("\n--- Coordinator ---")
from src.agents.coordinator import Coordinator
coord = Coordinator(project_root=Path("."))
check("Coordinator 初始化", True, f"6 tools")

# 8. Schema 缓存
from src.tools.db_schema import get_db_schema, _schema_cache
_schema_cache["text"] = ""
t0 = __import__('time').time()
s = get_db_schema()
check("Schema 获取", len(s) > 1000, f"{len(s)} 字符")

print("\n" + "=" * 60)
print("验证汇总:")
ok = sum(1 for r in results if r[0] == "OK")
fail = sum(1 for r in results if r[0] == "FAIL")
print(f"  ✅ 通过: {ok}/{len(results)}")
print(f"  ❌ 失败: {fail}/{len(results)}")
for s, name, d in results:
    if s == "FAIL":
        print(f"    - {name}: {d}")
