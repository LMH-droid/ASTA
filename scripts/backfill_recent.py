import os
"""
回填最近交易日最终收盘价 (东财直连接口, 快)
kline 字段: date,open,close,high,low,volume(股),amount(元),amplitude,pct_chg,change,turnover
用法: python scripts/backfill_recent.py 2026-08-17 2026-08-18
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
import requests, time
from concurrent.futures import ThreadPoolExecutor, as_completed

def fetch_one(code, beg, end):
    secid = '1.' + code.split('.')[1]  # sh.600613 -> 1.600613
    url = ('http://push2his.eastmoney.com/api/qt/stock/kline/get'
           '?secid=%s&fields1=f1,f2,f3,f4,f5,f6'
           '&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61'
           '&klt=101&fqt=0&beg=%s&end=%s' % (secid, beg, end))
    out = []
    for i in range(5):
        try:
            r = requests.get(url, timeout=10)
            d = r.json().get('data')
            if d and d.get('klines'):
                for k in d['klines']:
                    p = k.split(',')
                    out.append((p[0], code, float(p[1]), float(p[3]), float(p[4]),
                                float(p[2]), int(float(p[5])), round(float(p[6]), 2),
                                float(p[8]), '0'))
            return out
        except Exception:
            time.sleep(0.8 * (i + 1))
    return out

def backfill(dates):
    conn = get_raw_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%' ORDER BY stock_code")
    codes = [r[0] for r in cur.fetchall()]
    beg = dates[0].replace('-', ''); end = dates[-1].replace('-', '')
    t0 = time.time()

    rows = []
    failed = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch_one, c, beg, end): c for c in codes}
        for f in as_completed(futures):
            c = futures[f]
            r = f.result()
            if r:
                rows.extend(r)
            else:
                failed.append(c)

    print(f'拉到 {len(rows)} 行 / 失败 {len(failed)} 只', flush=True)
    if not rows:
        print('拉到 0 条'); conn.close(); return
    for d in dates:
        cur.execute("DELETE FROM stock_daily WHERE trade_date=%s", (d,))
    conn.commit()

    sql = '''INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)
             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)'''
    cur.executemany(sql, rows)
    conn.commit()

    for d in dates:
        cur.execute("SELECT COUNT(*), ROUND(AVG(pct_chg),2) FROM stock_daily WHERE trade_date=%s", (d,))
        n, avg = cur.fetchone()
        print(f'{d}: {n} 只, 市场均涨 {avg}%', flush=True)
    print(f'总耗时 {time.time()-t0:.0f}s', flush=True)
    conn.close()

if __name__ == '__main__':
    import argparse; ap = argparse.ArgumentParser(); ap.add_argument('dates', nargs='+'); args = ap.parse_args()
    backfill(args.dates)
