import os
"""
直连腾讯K线接口批量回填最终收盘价 (不复权)
0.8s/只, 40并发, 约1分钟/日期 — 比 akshare 快 5 倍
字段格式: [date, open, close, high, low, volume(手)]
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
import requests
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

_session = requests.Session()
_session.headers['User-Agent'] = 'Mozilla/5.0'

DATES = [
    '2026-08-13',  # 盘中→最终收盘
    '2026-08-10',  # 缺失
    '2026-08-04',  # 缺失
    '2026-07-27',  # 缺失
    '2026-07-24',  # 缺失
    '2026-08-03',  # 500只不完整
    '2026-07-31',  # 500只不完整
    '2026-07-30',  # 500只不完整
    '2026-07-29',  # 500只不完整
    '2026-07-28',  # 500只不完整
]

def fetch_one(code, date_str):
    sym = code.replace('.', '')  # sh.600036 -> sh600036
    d = date_str.replace('-', '')
    try:
        url = 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get'
        params = {'param': f'{sym},day,{d},{d},1,'}  # 空=不复权
        r = _session.get(url, params=params, timeout=10)
        data = r.json()['data'].get(sym, {})
        k = data.get('day') or data.get('qfqday')
        if not k: return None
        row = k[-1]  # [date, open, close, high, low, volume(手)]
        o, cl, h, l = float(row[1]), float(row[2]), float(row[3]), float(row[4])
        vol = int(float(row[5]) * 100)  # 手 -> 股 (与Sina一致)
        amt = vol * cl                    # 近似成交额(元)
        return (date_str, code, o, h, l, cl, vol, amt, '0')
    except Exception:
        return None

def backfill_one(target_date):
    conn = get_raw_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%' ORDER BY stock_code")
    codes = [r[0] for r in cur.fetchall()]
    t0 = time.time()

    rows = []
    with ThreadPoolExecutor(max_workers=40) as pool:
        futures = {pool.submit(fetch_one, c, target_date): c for c in codes}
        for f in as_completed(futures):
            r = f.result()
            if r: rows.append(r)

    cur.execute("DELETE FROM stock_daily WHERE trade_date=%s", (target_date,))
    conn.commit()

    sql = '''INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)
             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,0,%s)'''
    cur.executemany(sql, rows)
    conn.commit()

    # 补算涨跌幅
    cur.execute("""
        UPDATE stock_daily d
        JOIN (SELECT d1.stock_code, d1.trade_date,
                     (SELECT d2.close FROM stock_daily d2
                      WHERE d2.stock_code=d1.stock_code AND d2.trade_date<d1.trade_date
                      ORDER BY d2.trade_date DESC LIMIT 1) prev
              FROM stock_daily d1 WHERE d1.trade_date=%s) s
          ON d.stock_code=s.stock_code AND d.trade_date=s.trade_date
        SET d.pct_chg = ROUND((d.close - s.prev)/s.prev*100, 2)
        WHERE d.trade_date=%s AND s.prev>0 AND d.close>0
    """, (target_date, target_date))
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date=%s", (target_date,))
    n = cur.fetchone()[0]
    conn.close()
    return n, time.time() - t0

if __name__ == '__main__':
    print(f'=== 直连回填 {len(DATES)} 个日期 ===', flush=True)
    for i, d in enumerate(DATES):
        try:
            n, el = backfill_one(d)
            print(f'({i+1}/{len(DATES)}) {d}: {n} 只, {el:.0f}s', flush=True)
        except Exception as e:
            print(f'({i+1}/{len(DATES)}) {d}: 失败 {e}', flush=True)
    print('=== 全部结束 ===', flush=True)
