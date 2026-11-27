import os
"""
快速回填 v2：akshare 腾讯API，20并发
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
import akshare as ak
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

def fetch_one(code, date_str):
    try:
        sym = code.replace('.','')  # sh.603988 -> sh603988
        df = ak.stock_zh_a_hist_tx(symbol=sym, start_date=date_str, end_date=date_str, adjust='')
        if df.empty: return None
        r = df.iloc[0]
        return (date_str, code,
                float(r['open']), float(r['high']), float(r['low']), float(r['close']),
                int(r.get('amount',0) or 0), '0')
    except Exception as e:
        return None

def main(target_date):
    conn = get_raw_connection()
    cur = conn.cursor()

    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%' ORDER BY stock_code")
    codes = [r[0] for r in cur.fetchall()]

    cur.execute("DELETE FROM stock_daily WHERE trade_date=%s", (target_date,))
    conn.commit()
    print(f'{target_date}: {len(codes)} stocks')

    total = 0; t0 = time.time()
    sql = '''INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)
             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,0,%s)'''
    batch = []

    with ThreadPoolExecutor(max_workers=20) as pool:
        d = target_date.replace('-','')
        futures = {pool.submit(fetch_one, c, d): c for c in codes}
        for i, f in enumerate(as_completed(futures)):
            row = f.result()
            if row: batch.append(row)
            if len(batch) >= 500:
                cur.executemany(sql, batch)
                conn.commit()
                total += len(batch)
                batch = []
            if (i+1) % 500 == 0:
                print(f'  {i+1}/{len(codes)} ({total} ok, {time.time()-t0:.0f}s)')
        if batch:
            cur.executemany(sql, batch)
            conn.commit()
            total += len(batch)

    print(f'Fetched: {total}/{len(codes)} in {time.time()-t0:.0f}s')

    # 补算涨跌幅：用前一个交易日的close (MySQL不支持同表子查询，用JOIN)
    print('Computing pct_chg...')
    cur.execute("""
        UPDATE stock_daily d
        JOIN (
            SELECT d1.stock_code, d1.trade_date,
                   (SELECT d2.close FROM stock_daily d2
                    WHERE d2.stock_code = d1.stock_code AND d2.trade_date < d1.trade_date
                    ORDER BY d2.trade_date DESC LIMIT 1) as prev_close
            FROM stock_daily d1
            WHERE d1.trade_date = %s
        ) sub ON d.stock_code = sub.stock_code AND d.trade_date = sub.trade_date
        SET d.pct_chg = ROUND((d.close - sub.prev_close) / sub.prev_close * 100, 2)
        WHERE d.trade_date = %s AND sub.prev_close > 0 AND d.close > 0
    """, (target_date, target_date))
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date=%s", (target_date,))
    print(f'Final: {cur.fetchone()[0]} stocks for {target_date}')
    conn.close()

if __name__ == '__main__':
    import argparse; ap = argparse.ArgumentParser(); ap.add_argument('date'); args = ap.parse_args()
    main(args.date)
