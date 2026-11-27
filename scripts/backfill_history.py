import os
"""
回填历史行情：用 akshare 拉取指定日期范围的历史日K线
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
import akshare as ak
import pandas as pd
import time
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

def fetch_one_stock(code, start_date, end_date):
    """拉取单只股票历史数据"""
    try:
        pure = code.replace('sh.','').replace('sz.','')
        df = ak.stock_zh_a_hist(symbol=pure, period='daily',
                                start_date=start_date.replace('-',''),
                                end_date=end_date.replace('-',''),
                                adjust='')
        if df.empty:
            return None
        # 列名标准化
        df = df.rename(columns={
            '日期': 'trade_date', '开盘': 'open', '最高': 'high',
            '最低': 'low', '收盘': 'close', '成交量': 'volume',
            '成交额': 'amount', '涨跌幅': 'pct_chg'
        })
        df['stock_code'] = code
        df['trade_date'] = pd.to_datetime(df['trade_date']).dt.date
        df['adjust_flag'] = '0'
        return df[['trade_date','stock_code','open','high','low','close','volume','amount','pct_chg','adjust_flag']]
    except Exception as e:
        return None

def main(start_date, end_date):
    conn = get_raw_connection()
    cur = conn.cursor()

    # 获取60系股票列表
    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%' ORDER BY stock_code")
    codes = [r[0] for r in cur.fetchall()]
    print(f'目标: {len(codes)} stocks, {start_date} ~ {end_date}')

    # 检查已有数据
    cur.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date BETWEEN %s AND %s AND adjust_flag='0'", (start_date, end_date))
    existing = cur.fetchone()[0]
    if existing > 100:
        print(f'  Already have {existing} rows, skip fetch')
        return

    total = 0; t0 = time.time()

    # 多线程拉取
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(fetch_one_stock, c, str(start_date), str(end_date)): c for c in codes}
        for i, f in enumerate(as_completed(futures)):
            rows = f.result()
            if rows is not None and not rows.empty:
                data = []
                for _, r in rows.iterrows():
                    td = r['trade_date']
                    if isinstance(td, pd.Timestamp):
                        td = td.date()
                    data.append((
                        td, r['stock_code'],
                        float(r['open']) if pd.notna(r['open']) and r['open'] > 0 else None,
                        float(r['high']) if pd.notna(r['high']) and r['high'] > 0 else None,
                        float(r['low']) if pd.notna(r['low']) and r['low'] > 0 else None,
                        float(r['close']) if pd.notna(r['close']) and r['close'] > 0 else None,
                        int(r['volume']) if pd.notna(r['volume']) else 0,
                        float(r['amount']) if pd.notna(r['amount']) else 0,
                        float(r['pct_chg']) if pd.notna(r['pct_chg']) else 0,
                        '0'
                    ))
                sql = '''INSERT IGNORE INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)
                         VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)'''
                cur.executemany(sql, data)
                conn.commit()
                total += len(data)
            if (i+1) % 200 == 0:
                elapsed = time.time() - t0
                print(f'  {i+1}/{len(codes)} ({total} rows, {elapsed:.0f}s)')

    elapsed = time.time() - t0
    print(f'Done: {total} rows in {elapsed:.0f}s')
    conn.close()

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', required=True)
    ap.add_argument('--end', required=True)
    args = ap.parse_args()
    main(args.start, args.end)
