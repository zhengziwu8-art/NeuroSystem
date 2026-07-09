"""通路查询 — 索引已存在，直接查"""
from src.utils.config import settings
import pymysql, time

c = pymysql.connect(host=settings.DB_HOST, user=settings.DB_USER,
                    password=settings.DB_PASSWORD, database=settings.DB_NAME, charset='utf8mb4')
cur = c.cursor()
tbl = "connections_no_threshold"

# 确认索引
cur.execute(f"SHOW INDEX FROM `{tbl}`")
print("Indexes:")
for r in cur.fetchall():
    print(f"  {r[2]} ({r[4]})")

# AL->MB
print("\n=== AL->MB pathway ===")
t0 = time.time()
cur.execute(f"""
    SELECT COUNT(*) FROM `{tbl}` c
    JOIN names n1 ON c.pre_root_id = n1.root_id
    JOIN names n2 ON c.post_root_id = n2.root_id
    WHERE n1.group LIKE 'AL%%' AND n2.group LIKE 'MB%%'
""")
print(f"  AL->MB: {cur.fetchone()[0]:,} ({time.time()-t0:.1f}s)")

# Top targets
cur.execute("""
    SELECT n2.group, COUNT(*) cnt FROM `connections_no_threshold` c
    JOIN names n1 ON c.pre_root_id = n1.root_id
    JOIN names n2 ON c.post_root_id = n2.root_id
    WHERE n1.group LIKE 'AL%%' AND n2.group NOT LIKE 'AL%%'
    GROUP BY n2.group ORDER BY cnt DESC LIMIT 10
""")
print("\nAL top targets:")
for r in cur.fetchall():
    print(f"  -> {r[0]}: {r[1]:,}")

c.close()
print("Done")
