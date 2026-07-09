import sys; sys.path.insert(0,'.')
from src.utils.config import Settings
import pymysql

s = Settings()
print(f'DB: {s.DB_USER}@{s.DB_HOST}:{s.DB_PORT}/{s.DB_NAME} pass={bool(s.DB_PASSWORD)}')

conn = pymysql.connect(host=s.DB_HOST, port=s.DB_PORT, user=s.DB_USER, password=s.DB_PASSWORD, db=s.DB_NAME)
cursor = conn.cursor()

cursor.execute('SHOW TABLES')
tables = [r[0] for r in cursor.fetchall()]
print(f'\n=== Tables ({len(tables)}) ===')
for t in tables:
    cursor.execute(f'SELECT COUNT(*) FROM `{t}`')
    cnt = cursor.fetchone()[0]
    cursor.execute(f'DESCRIBE `{t}`')
    cols = [f'{r[0]} ({r[1]})' for r in cursor.fetchall()]
    print(f'  {t}: {cnt} rows')
    for c in cols:
        print(f'    {c}')

# Check neurons table for position data
if 'neurons' in tables:
    print('\n=== Sample neuron data (first 3) ===')
    cursor.execute('SELECT * FROM neurons LIMIT 3')
    r = cursor.fetchone()
    if r:
        col_names = [d[0] for d in cursor.description]
        print(f'Columns: {col_names}')
        for row in cursor.fetchmany(3):
            for name, val in zip(col_names, row):
                print(f'  {name}: {val}')
            print('---')

conn.close()
