"""仅建 idx_post 索引"""
from src.utils.config import settings
import pymysql, time

c = pymysql.connect(host=settings.DB_HOST, user=settings.DB_USER,
                    password=settings.DB_PASSWORD, database=settings.DB_NAME, charset='utf8mb4')
cur = c.cursor()

t0 = time.time()
print(f"Creating idx_post on connections_no_threshold (1.5GB, ~3-5 min)...")
cur.execute("ALTER TABLE connections_no_threshold ADD INDEX idx_post (post_root_id)")
print(f"Done in {time.time()-t0:.0f}s")

# 验证
cur.execute("SHOW INDEX FROM connections_no_threshold")
print("Indexes now:")
for r in cur.fetchall():
    print(f"  {r[2]} ({r[4]})")
c.close()
