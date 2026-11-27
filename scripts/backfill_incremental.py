import os
"""
增量补齐缺失股票 (东财直连接口, 低并发+间隔防限流)
只对 8/17 缺失于 8/14 的股票补拉, INSERT 不删已有
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
import requests, time
from concurrent.futures import ThreadPoolExecutor, as_completed

DATES = ('2026-08-17', '2026-08-18')
BEG, END = '20260817', '20260818'

def fetch_one(code):
    secid = '1.' + code.split('.')[1]
    url = ('http://push2his.eastmoney.com/api/qt/stock/kline/get'
           '?secid=%s&fields1=f1,f2,f3,f4,f5,f6'
           '&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61'
           '&klt=101&fqt=0&beg=%s&end=%s' % (secid, BEG, END))
    for i in range(3):
        try:
            r = requests.get(url, timeout=10)
            d = r.json().get('data')
            if d is None:
                time.sleep(0.5); continue
            kl = d.get('klines') or []
            name = d.get('name') or ''
            if not kl:
                # 退市/停牌股: name 含"退"则永久跳过, 否则标记为无数据
                if '退' in name:
                    return ('delisted', code, name, [])
                return ('empty', code, name, [])
            rows = []
            for k in kl:
                p = k.split(',')
                rows.append((p[0], code, float(p[1]), float(p[3]), float(p[4]),
                             float(p[2]), int(float(p[5])), round(float(p[6]), 2),
                             float(p[8]), '0'))
            return ('ok', code, name, rows)
        except Exception:
            time.sleep(0.6)
    return ('fail', code, '', [])

def main():
    conn = get_raw_connection()
    cur = conn.cursor()
    # 目标: 8/14 有数据但 8/17 缺失的股票
    cur.execute("""
        SELECT a.stock_code FROM (
          SELECT DISTINCT stock_code FROM stock_daily WHERE trade_date='2026-08-14'
        ) a LEFT JOIN (
          SELECT DISTINCT stock_code FROM stock_daily WHERE trade_date='2026-08-17'
        ) b ON a.stock_code=b.stock_code WHERE b.stock_code IS NULL
    """)
    missing = [r[0] for r in cur.fetchall()]
    print(f'待补 {len(missing)} 只', flush=True)

    ok_rows, delisted, empty, failed = [], [], [], []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(fetch_one, c): c for c in missing}
        for i, f in enumerate(as_completed(futures), 1):
            st, code, name, rows = f.result()
            if st == 'ok':
                ok_rows.extend(rows)
            elif st == 'delisted':
                delisted.append((code, name))
            elif st == 'empty':
                empty.append((code, name))
            else:
                failed.append(code)
            if i % 100 == 0:
                print(f'  {i}/{len(missing)} 完成, 累计 {len(ok_rows)} 行, 已退市 {len(delisted)}, 空 {len(empty)}, 失败 {len(failed)}', flush=True)

    print(f'拉取完成: 成功 {len(ok_rows)} 行, 退市 {len(delisted)}, 空 {len(empty)}, 失败 {len(failed)}, 耗时 {time.time()-t0:.0f}s', flush=True)

    if ok_rows:
        sql = '''INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)
                 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                 ON DUPLICATE KEY UPDATE open=VALUES(open),high=VALUES(high),low=VALUES(low),
                 close=VALUES(close),volume=VALUES(volume),amount=VALUES(amount),pct_chg=VALUES(pct_chg)'''
        cur.executemany(sql, ok_rows)
        conn.commit()
        print('已写入', flush=True)

    for d in DATES:
        cur.execute("SELECT COUNT(*), ROUND(AVG(pct_chg),2) FROM stock_daily WHERE trade_date=%s", (d,))
        n, avg = cur.fetchone()
        print(f'{d}: {n} 只, 均涨 {avg}%', flush=True)

    if delisted:
        print('退市/停牌样本:', delisted[:20], flush=True)
    if empty:
        print('正常无数据样本:', empty[:20], flush=True)
    if failed:
        print('失败样本:', failed[:20], flush=True)
    conn.close()

if __name__ == '__main__':
    main()
