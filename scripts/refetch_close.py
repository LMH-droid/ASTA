import os
"""
用 Sina 实时接口重拉某日的最终收盘价（仅适用于最近一个交易日，如周六拉周五收盘）
400只/批, ~40s 拉完全市场。比 akshare 历史接口快一个数量级。
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
from backend.data.fetchers.sina_fetcher import SinaFetcher
import time

def main(target_date):
    conn = get_raw_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%' ORDER BY stock_code")
    codes = [r[0] for r in cur.fetchall()]
    print(f'{target_date}: {len(codes)} 只待拉取')

    t0 = time.time()
    f = SinaFetcher()
    quotes = f.fetch_realtime_quotes(codes)
    print(f'  拉到 {len(quotes)} 只, 耗时 {time.time()-t0:.0f}s')

    if quotes.empty:
        print('  ERROR: Sina 返回空')
        conn.close(); return

    cur.execute("DELETE FROM stock_daily WHERE trade_date=%s AND adjust_flag='0'", (target_date,))
    conn.commit()

    sql = '''INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)
             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)'''
    rows = []
    for _, r in quotes.iterrows():
        prev = float(r['close_yesterday']) if r.get('close_yesterday') and r['close_yesterday'] > 0 else 0
        pct = float((r['close'] - prev) / prev * 100) if prev > 0 else 0
        rows.append((target_date, r['stock_code'],
            float(r['open']) if r['open'] and r['open'] > 0 else None,
            float(r['high']) if r['high'] and r['high'] > 0 else None,
            float(r['low']) if r['low'] and r['low'] > 0 else None,
            float(r['close']) if r['close'] and r['close'] > 0 else None,
            int(r['volume']) if r['volume'] else 0,
            float(r['amount']) if r['amount'] else 0, pct, '0'))
    cur.executemany(sql, rows)
    conn.commit()

    cur.execute("SELECT COUNT(*), ROUND(AVG(pct_chg),2) FROM stock_daily WHERE trade_date=%s", (target_date,))
    n, avg = cur.fetchone()
    print(f'  完成: 入库 {len(rows)} 只, 市场均涨 {avg}%')
    conn.close()

if __name__ == '__main__':
    import argparse; ap = argparse.ArgumentParser(); ap.add_argument('date'); args = ap.parse_args()
    main(args.date)
