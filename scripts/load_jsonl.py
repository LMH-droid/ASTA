import os
# -*- coding: utf-8 -*-
"""读取 fetch_curl.sh 输出的 JSONL (code<TAB>新浪数组), 解析入库 + 后算涨跌幅"""
import sys, json; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection

DATAFILE = os.path.join(BASE_DIR, 'output', 'missing_data.jsonl')
DATES = ['2026-08-17', '2026-08-18']
TSET = set(DATES)

rows = []
with open(DATAFILE, encoding='utf-8') as f:
    for line in f:
        line = line.rstrip('\n')
        if not line or '\t' not in line:
            continue
        code, _, jsonstr = line.partition('\t')
        try:
            arr = json.loads(jsonstr)
        except Exception:
            continue
        if not isinstance(arr, list):
            continue
        for k in arr:
            day = k.get('day', '')
            if day not in TSET:
                continue
            o = float(k['open']); h = float(k['high']); l = float(k['low']); c = float(k['close'])
            v = int(float(k['volume']))
            rows.append((day, code, o, h, l, c, v, round(v * c, 2), 0.0, '0'))

print('解析到', len(rows), '行')
if not rows:
    print('无数据, 退出'); sys.exit(0)

conn = get_raw_connection(); cur = conn.cursor()
codes = sorted(set(r[1] for r in rows))
for d in DATES:
    for i in range(0, len(codes), 500):
        ch = codes[i:i+500]
        ph = ','.join(['%s'] * len(ch))
        cur.execute(f"DELETE FROM stock_daily WHERE trade_date=%s AND stock_code IN ({ph})", (d,) + tuple(ch))
ins = ('INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)'
       ' VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)')
cur.executemany(ins, rows)
conn.commit()

for d in DATES:
    cur.execute("""
        UPDATE stock_daily t
        JOIN (SELECT stock_code,
               (SELECT close FROM stock_daily p WHERE p.stock_code=x.stock_code
                AND p.trade_date<x.trade_date ORDER BY p.trade_date DESC LIMIT 1) prev
              FROM stock_daily x WHERE x.trade_date=%s) s
          ON t.stock_code=s.stock_code AND t.trade_date=%s
        SET t.pct_chg = ROUND((t.close-s.prev)/s.prev*100,4)
        WHERE s.prev>0 AND t.close>0""", (d, d))
    conn.commit()

for d in DATES:
    cur.execute("SELECT COUNT(*), ROUND(AVG(pct_chg),2) FROM stock_daily WHERE trade_date=%s", (d,))
    n, a = cur.fetchone()
    print(f'{d}: {n} 只, 均涨 {a}%')
conn.close()
