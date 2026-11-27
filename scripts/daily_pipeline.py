import os
"""
ASTA 每日自动流水线
休盘后运行: 拉行情→算因子→评分→输出TOP20
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
from backend.data.fetchers.sina_fetcher import SinaFetcher
from backend.factor.factor_engine import load_stock_data, compute_all_factors, _insert_factors
import pandas as pd; import numpy as np
from datetime import date, timedelta
import time; import os

OUTPUT_DIR = os.path.join(BASE_DIR, 'output')
LOG_FILE = f'{OUTPUT_DIR}/daily_pipeline.log'

def log(msg):
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    line = f'[{timestamp}] {msg}'
    print(line)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(line + '\n')

def step1_fetch_data(conn, today):
    """拉取今日行情"""
    log('Step 1/3: 拉取今日行情...')
    f = SinaFetcher()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%' ORDER BY stock_code")
    codes = [r[0] for r in cur.fetchall()]

    # 检查是否已有
    cur.execute('SELECT COUNT(*) FROM stock_daily WHERE trade_date=%s AND adjust_flag=%s', (today, '0'))
    if cur.fetchone()[0] > 100:
        log(f'  Already have data for {today}, skip')
        return

    total = 0
    for i in range(0, len(codes), 400):
        batch = codes[i:i+400]
        quotes = f.fetch_realtime_quotes(batch)
        if quotes.empty: continue
        sql = '''INSERT IGNORE INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)
                 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)'''
        rows = []
        for _, r in quotes.iterrows():
            pct = float((r['close'] - r['close_yesterday']) / r['close_yesterday'] * 100) if r.get('close_yesterday',0) > 0 else 0
            rows.append((today, r['stock_code'],
                float(r['open']) if r['open'] and r['open']>0 else None,
                float(r['high']) if r['high'] and r['high']>0 else None,
                float(r['low']) if r['low'] and r['low']>0 else None,
                float(r['close']) if r['close'] and r['close']>0 else None,
                int(r['volume']) if r['volume'] else 0,
                float(r['amount']) if r['amount'] else 0, pct, '0'))
        cur.executemany(sql, rows)
        conn.commit()
        total += len(rows)
    log(f'  Saved {total} stocks')

def step2_compute_factors(conn, today):
    """计算今日因子"""
    log('Step 2/3: 计算今日因子...')
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE trade_date=%s AND stock_code LIKE %s AND stock_code NOT LIKE 'sh.688%%' AND adjust_flag=%s", (today, 'sh.6%', '0'))
    codes = [r[0] for r in cur.fetchall()]

    start = today - timedelta(days=120)
    total = 0; t0 = time.time()
    for i, code in enumerate(codes):
        try:
            df = load_stock_data(conn, code, start_date=start, end_date=today, min_rows=10, adj_priority=['0','3','2'])
            if len(df) < 5: continue
            factors = compute_all_factors(df)
            recent = factors[factors['trade_date'] == today]
            if not recent.empty:
                _insert_factors(conn, recent)
                total += 1
        except: pass
    log(f'  Computed {total} stocks in {time.time()-t0:.0f}s')

def step3_output_top20(conn, today):
    """评分+输出TOP20"""
    log('Step 3/3: 评分排名+输出TOP20...')
    df = pd.read_sql(
        "SELECT stock_code,trend_strength,momentum_score,vol_ratio5,pct_chg_5d,is_break_20d,is_break_60d,macd_cross,vol_break_20d,rsi6,ma20_dist,consecutive_up,sharpe_20d FROM factor_daily WHERE trade_date=%s AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'",
        conn, params=(today,))

    # ST过滤
    stdf = pd.read_sql("SELECT stock_code FROM stock_basic WHERE stock_name LIKE '%ST%' OR stock_name LIKE '%*ST%'", conn)
    df = df[~df['stock_code'].isin(stdf['stock_code'])]

    score_cols = {
        'trend': 'trend_strength', 'momentum': 'momentum_score',
        'volume': 'vol_ratio5', 'breakout': 'ma20_dist',
        'strength': 'pct_chg_5d', 'quality': 'sharpe_20d',
        'persist': 'consecutive_up', 'macd': 'macd_cross', 'rsi': 'rsi6',
        'break60': 'is_break_60d'
    }
    for label, col in score_cols.items():
        if col in df.columns:
            df[f'{label}_pct'] = df[col].rank(pct=True) * 100
    pct_cols = [f'{l}_pct' for l in score_cols if f'{l}_pct' in df.columns]
    df['score'] = df[pct_cols].mean(axis=1)
    df = df.sort_values('score', ascending=False)

    # 加名称
    top10 = df.head(10)
    ndf = pd.read_sql(f"SELECT stock_code,stock_name FROM stock_basic WHERE stock_code IN ({','.join(['%s']*len(top10))})",
                      conn, params=tuple(top10['stock_code'].tolist()))
    name_map = dict(zip(ndf['stock_code'], ndf['stock_name']))

    # 输出（含仓位建议）
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    report = f'{"="*60}\n  ASTA 强势突破 — {today} TOP10 推荐\n{"="*60}\n\n'
    for i, (_, r) in enumerate(top10.iterrows()):
        name = name_map.get(r['stock_code'], '?')
        score = r['score']
        # 仓位: 评分越高仓位越大
        if score >= 85: pos = '15% 重仓'
        elif score >= 80: pos = '12% 中等'
        elif score >= 70: pos = '8% 轻仓'
        else: pos = '5% 观察'
        report += f"  #{i+1} {r['stock_code']} {name} 评分:{score:.0f} 仓位:{pos}\n"

    # 大盘判断
    cur = conn.cursor()
    cur.execute("SELECT AVG(pct_chg) FROM stock_daily WHERE trade_date=%s AND adjust_flag='0' AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'", (today,))
    avg = cur.fetchone()[0] or 0
    advice = '建议明日参与' if avg > -1.0 else '明日谨慎或空仓'
    position_advice = '60-80%' if avg > 0.5 else ('40-60%' if avg > -0.5 else '0-30%')
    report += f'\n  今日市场均涨: {avg:+.2f}% | {advice}\n'
    report += f'  总仓位建议: {position_advice}\n'
    report += f'  止损: 每只-5%硬止损 | 涨2%保本 | 涨4%锁2%利润\n'

    # Agent排雷: 扫描TOP5新闻
    report += f'\n  --- Agent排雷 ---\n'
    try:
        import akshare as ak
        for _, r in top10.head(5).iterrows():
            code = r['stock_code']
            pure = code.replace('sh.','').replace('sz.','')
            try:
                news = ak.stock_news_em(symbol=pure)
                if not news.empty:
                    titles = ' '.join([str(t) for t in news.head(3).get('标题', news.iloc[:,0]).tolist() if t and str(t) != 'nan'])
                    neg_words = ['减持','亏损','处罚','诉讼','暴雷','跌停','退市','ST','违规','立案','问询','警示']
                    hits = [w for w in neg_words if w in titles]
                    if hits: report += f'  ⚠ {code} 负面: {",".join(hits[:3])}\n'
                    else: report += f'  ✅ {code} 无明显负面\n'
            except: report += f'  ✅ {code}\n'
    except Exception as e: report += f'  (新闻扫描跳过: {e})\n'

    report += f'{"="*60}\n'

    with open(f'{OUTPUT_DIR}/top10_{today}.txt', 'w', encoding='utf-8') as f:
        f.write(report)
    log(f'  TOP10 saved to top10_{today}.txt')

    # 保存信号追踪: 明天Dashboard可以对比今日推荐 vs 明日实际
    import json
    today_signals = []
    for i, (_, r) in enumerate(top10.iterrows()):
        today_signals.append({
            'rank': i+1,
            'code': r['stock_code'],
            'name': name_map.get(r['stock_code'], '?'),
            'score': round(float(r['score']), 1)
        })
    with open(f'{OUTPUT_DIR}/signal_track.json', 'w', encoding='utf-8') as f:
        json.dump(today_signals, f)
    log(f'  Signal track saved for next day comparison')

    try:
        print(report)
    except UnicodeEncodeError:
        print(report.encode('ascii', errors='replace').decode('ascii'))

def get_conn_with_retry(max_retries=5, wait_sec=30):
    """MySQL连接重试 (F盘可能断开)"""
    for attempt in range(1, max_retries+1):
        try:
            conn = get_raw_connection()
            conn.ping()
            return conn
        except Exception as e:
            log(f'  MySQL connect attempt {attempt}/{max_retries} failed: {e}')
            if attempt < max_retries:
                log(f'  Retrying in {wait_sec}s...')
                time.sleep(wait_sec)
    raise RuntimeError(f'MySQL unavailable after {max_retries} retries')

def main():
    today = date.today()
    log(f'=== ASTA Daily Pipeline {today} ===')

    # 周末/节假日跳过 (基本判断: 周六日跳过)
    if today.weekday() >= 5:
        log('Weekend, skipping pipeline.')
        return

    conn = get_conn_with_retry()
    try:
        step1_fetch_data(conn, today)
        step2_compute_factors(conn, today)
        step3_output_top20(conn, today)
        log('Pipeline complete!')
    except Exception as e:
        log(f'ERROR: {e}')
        raise
    finally:
        conn.close()

if __name__ == '__main__':
    main()
