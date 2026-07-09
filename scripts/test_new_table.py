"""索引检查 + AL→MB 通路查询"""
from src.utils.config import settings
import pymysql

c = pymysql.connect(
    host=settings.DB_HOST, user=settings.DB_USER,
    password=settings.DB_PASSWORD, database=settings.DB_NAME,
    charset='utf8mb4'
)
cur = c.cursor()
tbl = "connections_no_threshold"

# 1. 索引状态
cur.execute(f"SHOW INDEX FROM `{tbl}`")
idxs = cur.fetchall()
print(f"Indexes: {len(idxs)}")
for r in idxs:
    print(f"  {r[2]} ({r[4]})")

# 2. 如果有 pre 索引，跑通路查询
has_pre = any("pre" in str(r[2]).lower() for r in idxs)
if has_pre:
    print("\n=== AL->MB 通路查询 ===")
    import time
    t0 = time.time()
    cur.execute(f"""
        SELECT COUNT(*) FROM `{tbl}` c
        JOIN names n1 ON c.pre_root_id = n1.root_id
        JOIN names n2 ON c.post_root_id = n2.root_id
        WHERE n1.`group` LIKE 'AL%%' AND n2.`group` LIKE 'MB%%'
    """)
    print(f"  AL->MB: {cur.fetchone()[0]:,} 条 ({time.time()-t0:.1f}s)")

    # 分布
    cur.execute("""
        SELECT n2.`group`, COUNT(*) cnt
        FROM `connections_no_threshold` c
        JOIN names n1 ON c.pre_root_id = n1.root_id
        JOIN names n2 ON c.post_root_id = n2.root_id
        WHERE n1.`group` LIKE 'AL%%' AND n2.`group` NOT LIKE 'AL%%'
        GROUP BY n2.`group` ORDER BY cnt DESC LIMIT 10
    """)
    rows = cur.fetchall()
    print("\n  AL top targets:")
    for r in rows:
        print(f"    -> {r[0]}: {r[1]:,}")
else:
    print("\n索引未就绪，请等待 ALTER TABLE 完成后再试")

c.close()
