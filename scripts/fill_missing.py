import os
"""
自动补齐最近交易日数据 (新浪直连 K线接口, 带超时, 幂等可重跑)
字段: day,open,high,low,close,volume(股); amount=volume*close 近似, pct_chg 由 SQL 后算
用法: python scripts/fill_missing.py 2026-08-17 2026-08-18
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
import requests, time

URL = 'https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData'

def _fetch(code, target_dates):
    sym = code.replace('.', '')  # sh.601089 -> sh601089
    try:
        r = requests.get(URL, params={'symbol': sym, 'scale': 240, 'ma': 'no', 'datalen': 10}, timeout=15)
        arr = r.json()
        if not isinstance(arr, list):
            return 'fail', []
        rows = []
        for k in arr:
            d = k['day']
            if d not in target_dates:
                continue
            o, h, l, c = float(k['open']), float(k['high']), float(k['low']), float(k['close'])
            v = int(float(k['volume']))
            rows.append((d, code, o, h, l, c, v, round(v * c, 2), 0.0, '0'))
        return ('ok', rows) if rows else ('empty', [])
    except Exception:
        return 'fail', []

def main(dates):
    conn = get_raw_connection(); cur = conn.cursor()
    tset = set(dates)
    in_ph = ','.join(['%s'] * len(dates))
    sql = f"""SELECT DISTINCT a.stock_code FROM (
                  SELECT DISTINCT stock_code FROM stock_daily
                  WHERE stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%' AND trade_date < %s
              ) a LEFT JOIN (
                  SELECT DISTINCT stock_code FROM stock_daily WHERE trade_date IN ({in_ph})
              ) b ON a.stock_code=b.stock_code WHERE b.stock_code IS NULL"""
    cur.execute(sql, tuple([dates[0]] + dates))
    missing = [r[0] for r in cur.fetchall()]
    print(f'待补 {len(missing)} 只', flush=True)

    all_rows, skipped = [], 0
    t0 = time.time()
    for i, c in enumerate(missing, 1):
        st, rows = _fetch(c, tset)
        if st == 'ok': all_rows.extend(rows)
        else: skipped += 1
        if i % 300 == 0:
            print(f'  {i}/{len(missing)}, 累计 {len(all_rows)} 行, 跳过 {skipped}, 已用时 {time.time()-t0:.0f}s', flush=True)

    ok_codes = set(r[1] for r in all_rows)
    print(f'完成: {len(all_rows)} 行 / {len(ok_codes)} 只, 跳过 {skipped} 只, 耗时 {time.time()-t0:.0f}s', flush=True)

    if all_rows:
        codes = sorted(ok_codes)
        for d in dates:
            for i in range(0, len(codes), 500):
                ch = codes[i:i+500]
                cur.execute("DELETE FROM stock_daily WHERE trade_date=%s AND stock_code IN (%s)"
                            % ('%s', ','.join(['%s'] * len(ch))), (d,) + tuple(ch))
        ins = ('INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)'
               ' VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)')
        cur.executemany(ins, all_rows)
        conn.commit()
        for d in dates:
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
    for d in dates:
        cur.execute("SELECT COUNT(*), ROUND(AVG(pct_chg),2) FROM stock_daily WHERE trade_date=%s", (d,))
        n, a = cur.fetchone(); print(f'{d}: {n} 只, 均涨 {a}%', flush=True)
    conn.close()

if __name__ == '__main__':
    import argparse; ap = argparse.ArgumentParser(); ap.add_argument('dates', nargs='*'); a = ap.parse_args()
    main(a.dates if a.dates else ['2026-08-17', '2026-08-18'])
