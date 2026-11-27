import os
"""
用 proxy.finance.qq.com 端点直连回填最终收盘价 (不复权)
单日查询 0.53s/只, 返回 OHLCV + 涨跌幅 + 成交额
字段: [date, open, close, high, low, volume(手), {}, pct_chg, amount(万元), ...]
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
import requests
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

_session = requests.Session()
_session.headers['User-Agent'] = 'Mozilla/5.0'
URL = 'https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get'
WORKERS = 12

def fetch_one(code, date_str):
    sym = code.replace('.', '')  # sh.600036 -> sh600036
    try:
        r = _session.get(URL, params={'_var': 'kline_day', 'param': f'{sym},day,{date_str},{date_str},1,'}, timeout=10)
        txt = r.text
        start = txt.find('=') + 1
        end = txt.rfind('}') + 1
        data = json.loads(txt[start:end])['data'].get(sym, {})
        k = data.get('day')
        if not k:
            return None
        row = k[-1]  # [date, open, close, high, low, volume(手), {}, pct_chg, amount(万元)]
        o, cl, h, l = float(row[1]), float(row[2]), float(row[3]), float(row[4])
        vol = int(float(row[5]) * 100)      # 手 -> 股
        amt = float(row[8]) * 10000         # 万元 -> 元
        pct = float(row[7]) if row[7] else 0.0
        return (date_str, code, o, h, l, cl, vol, amt, pct, '0')
    except Exception:
        return None

def backfill_one(target_date):
    conn = get_raw_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%' ORDER BY stock_code")
    codes = [r[0] for r in cur.fetchall()]
    t0 = time.time()

    rows = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(fetch_one, c, target_date): c for c in codes}
        for f in as_completed(futures):
            r = f.result()
            if r: rows.append(r)

    cur.execute("DELETE FROM stock_daily WHERE trade_date=%s AND adjust_flag='0'", (target_date,))
    conn.commit()

    sql = '''INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)
             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)'''
    cur.executemany(sql, rows)
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date=%s", (target_date,))
    n = cur.fetchone()[0]
    conn.close()
    return n, time.time() - t0

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('dates', nargs='+'); args = ap.parse_args()
    for d in args.dates:
        try:
            n, el = backfill_one(d)
            print(f'{d}: {n} 只, {el:.0f}s', flush=True)
        except Exception as e:
            print(f'{d}: 失败 {e}', flush=True)
