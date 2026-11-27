import os
# -*- coding: utf-8 -*-
"""
ASTA 行情数据一键补齐工具
=========================
运行后自动: 定位缺失数据 → 探测可用数据源 → 补齐 → 报告

特性:
  1. 幂等可重跑: 只补缺失的 (日期, 股票), 已存在的不动
  2. 多源自动切换: 新浪直连 → 东财直连 → akshare腾讯
  3. 自诊断错误并明确提示:
       - "IP 被封"  (新浪返回456/拒绝访问, 东财连续空数据)
       - "接口失效"  (腾讯 param error)
       - "退市股"    (name 含"退", 自动跳过, 不算缺失)
  4. 串行 + 节流, 避免触发限流

用法:
  python sync_data.py                 # 自动补齐最近 3 个不完整交易日
  python sync_data.py 2026-08-17 2026-08-18   # 补齐指定日期
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
import requests, time, warnings
from datetime import date, datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
warnings.filterwarnings('ignore')

# 目标股票池: 沪市主板 (600/601/603/605), 排除688科创板与689等其他非主板
POOL_SQL = ("SELECT DISTINCT stock_code FROM stock_daily WHERE "
            "stock_code LIKE 'sh.600%%' OR stock_code LIKE 'sh.601%%' "
            "OR stock_code LIKE 'sh.603%%' OR stock_code LIKE 'sh.605%%'")
# 判定"某日数据不完整"的阈值 (低于该行数视为缺失)
FULL_ROW_THRESHOLD = 1500
# 并发线程数
MAX_WORKERS = 20
# 节流: 每只股票请求间隔秒数 (并发下=每线程间隔, 总速率≈MAX_WORKERS/THROTTLE_SEC)
THROTTLE_SEC = 0.5
# 连续 N 只返回封禁特征就判定该源被封
BLOCK_STREAK = 20

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

def norm_row(d, code, o, h, l, c, vol, amt):
    """归一化为 stock_daily 10 列: (trade_date, code, open, high, low, close, volume, amount, pct_chg, adjust_flag)"""
    return (d, code, float(o), float(h), float(l), float(c),
            int(vol), round(float(amt), 2), 0.0, '0')

# ---------------- 数据源 ----------------

def src_sina(code, tset):
    """新浪直连 K线. 返回 (status, rows). status ∈ ok/empty/blocked/fail"""
    sym = code.replace('.', '')
    try:
        r = requests.get('https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData',
                         params={'symbol': sym, 'scale': 240, 'ma': 'no', 'datalen': 10},
                         timeout=15, headers=HEADERS)
        if r.status_code == 456 or '拒绝访问' in r.text or '封禁' in r.text:
            return 'blocked', []
        arr = r.json()
        if not isinstance(arr, list):
            return 'blocked', []   # 非预期响应, 视作被封/失效
        rows = []
        for k in arr:
            d = k['day']
            if d not in tset:
                continue
            c = float(k['close']); v = int(float(k['volume']))
            rows.append(norm_row(d, code, k['open'], k['high'], k['low'], k['close'], v, v * c))
        return ('ok', rows) if rows else ('empty', [])
    except Exception:
        return 'fail', []

def src_eastmoney(code, tset):
    """东财直连 kline. 返回 (status, rows)"""
    secid = '1.' + code.split('.')[1]
    try:
        r = requests.get('http://push2his.eastmoney.com/api/qt/stock/kline/get',
                         params={'secid': secid,
                                 'fields1': 'f1,f2,f3,f4,f5,f6',
                                 'fields2': 'f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61',
                                 'klt': 101, 'fqt': 0, 'beg': min(tset).replace('-', ''), 'end': max(tset).replace('-', '')},
                         timeout=15, headers=HEADERS)
        d = r.json().get('data')
        if not d:
            return 'blocked', []   # data 为 None 通常是封禁/限流
        kl = d.get('klines') or []
        if not kl:
            return ('delisted' if '退' in (d.get('name') or '') else 'empty'), []
        rows = []
        for k in kl:
            p = k.split(',')
            if p[0] not in tset:
                continue
            # p = date,open,close,high,low,volume,amount,amplitude,pct_chg,change,turnover
            rows.append(norm_row(p[0], code, p[1], p[3], p[4], p[2], p[5], p[6]))
        return ('ok', rows) if rows else ('empty', [])
    except Exception:
        return 'fail', []

def src_tx(code, tset):
    """akshare 腾讯源 (慢但通常稳定). 返回 (status, rows)"""
    import akshare as ak
    sym = code.replace('.', '')
    try:
        df = ak.stock_zh_a_hist_tx(symbol=sym,
                                   start_date=min(tset).replace('-', ''),
                                   end_date=max(tset).replace('-', ''),
                                   adjust='')
        if df is None or df.empty:
            return 'empty', []
        rows = []
        for _, r in df.iterrows():
            d = r['date'].strftime('%Y-%m-%d') if hasattr(r['date'], 'strftime') else str(r['date'])
            if d not in tset:
                continue
            c = float(r['close']); v = int(r['amount']) * 100   # amount 是手 -> 股
            rows.append(norm_row(d, code, r['open'], r['high'], r['low'], r['close'], v, v * c))
        return ('ok', rows) if rows else ('empty', [])
    except Exception:
        return 'fail', []

SOURCES = [('新浪直连', src_sina), ('东财直连', src_eastmoney), ('腾讯akshare', src_tx)]

# ---------------- 工具 ----------------

def render_progress(cur, total, done_cnt, delisted_cnt, block_streak, src_name):
    """单行进度条: [####----] 45.2%  452/1000  成功400 退市30 封禁5"""
    frac = cur / total if total else 0
    w = 30
    filled = int(w * frac)
    bar = '#' * filled + '-' * (w - filled)
    sys.stdout.write(f'\r  [{bar}] {frac*100:5.1f}%  {cur}/{total}  '
                     f'成功{done_cnt} 退市{delisted_cnt} 封禁{block_streak}  [{src_name}]')
    sys.stdout.flush()

def _throttle_call(fn, code, tset):
    """在 worker 线程内节流后调用数据源, 打散请求节奏避免瞬时并发打满"""
    time.sleep(THROTTLE_SEC)
    return fn(code, tset)


def probe_source(name, fn, tset, sample_codes):
    """用 3 只样本股探测源是否可用"""
    ok = blocked = 0
    for c in sample_codes[:3]:
        st, _ = fn(c, tset)
        if st == 'ok': ok += 1
        elif st == 'blocked': blocked += 1
        time.sleep(THROTTLE_SEC)
    if ok > 0:
        return f'{name}: 可用'
    if blocked > 0:
        return f'{name}: IP 被封/限流'
    return f'{name}: 无数据(可能退市样本)'

def find_missing_dates():
    """找最近 3 个交易日中数据不完整的日期"""
    conn = get_raw_connection(); cur = conn.cursor()
    cur.execute("SELECT DISTINCT trade_date FROM stock_daily ORDER BY trade_date DESC LIMIT 10")
    recent = [r[0] for r in cur.fetchall()]
    # 候选: 最近 3 个工作日
    candidates = []
    d = date.today()
    while len(candidates) < 3:
        if d.weekday() < 5:
            candidates.append(d)
        d -= timedelta(days=1)
    targets = []
    for d in candidates:
        ds = d.strftime('%Y-%m-%d')
        cur.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date=%s AND adjust_flag='0'", (ds,))
        n = cur.fetchone()[0]
        if n < FULL_ROW_THRESHOLD:
            targets.append(ds)
    conn.close()
    return sorted(targets)

def get_missing(dates):
    """返回 {date: [缺失的 code 列表]}"""
    conn = get_raw_connection(); cur = conn.cursor()
    missing = {}
    for ds in dates:
        cur.execute(f"""SELECT DISTINCT a.stock_code FROM ({POOL_SQL}) a
                        LEFT JOIN (SELECT DISTINCT stock_code FROM stock_daily WHERE trade_date=%s) b
                        ON a.stock_code=b.stock_code WHERE b.stock_code IS NULL""", (ds,))
        missing[ds] = [r[0] for r in cur.fetchall()]
    conn.close()
    return missing

def backfill_pct_chg(dates):
    """后算涨跌幅 (基于前一交易日 close)"""
    conn = get_raw_connection(); cur = conn.cursor()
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
    conn.close()

def write_rows(rows, dates):
    """幂等写入: 先删该(日期,股票)再插"""
    if not rows:
        return
    conn = get_raw_connection(); cur = conn.cursor()
    codes = sorted(set(r[1] for r in rows))
    for d in dates:
        for i in range(0, len(codes), 500):
            ch = codes[i:i+500]
            cur.execute("DELETE FROM stock_daily WHERE trade_date=%s AND stock_code IN (%s)"
                        % ('%s', ','.join(['%s'] * len(ch))), (d,) + tuple(ch))
    # 去重 (trade_date, stock_code): 多日期批量拉取时同一只股票可能被多个日期任务重复返回
    seen = set(); dedup = []
    for r in rows:
        k = (r[0], r[1])
        if k not in seen:
            seen.add(k); dedup.append(r)
    rows = dedup
    ins = ('INSERT INTO stock_daily (trade_date,stock_code,open,high,low,close,volume,amount,pct_chg,adjust_flag)'
           ' VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)')
    cur.executemany(ins, rows)
    conn.commit(); conn.close()

# ---------------- 主流程 ----------------

def main(dates):
    if not dates:
        dates = find_missing_dates()
    if not dates:
        print('无需补齐: 最近交易日数据完整')
        return
    tset = set(dates)
    print(f'目标日期: {dates}')

    missing = get_missing(dates)
    total_missing = sum(len(v) for v in missing.values())
    print(f'待补股票: {total_missing} 只')

    # 样本股 (用于探测源)
    sample = list(missing.get(dates[0], []))[:3]
    if not sample:
        print('无缺失股票, 退出'); return

    # 探测各源
    print('\n=== 数据源探测 ===')
    for name, fn in SOURCES:
        print('  ' + probe_source(name, fn, tset, sample))

    # 串行补齐: 遍历源, 第一个可用的源为主源, 封禁则切换
    done = set(); delisted = set(); rows_all = []
    source_idx = 0
    streak_block = 0
    per_date = {d: set() for d in dates}

    while source_idx < len(SOURCES) and len(done) + len(delisted) < total_missing:
        name, fn = SOURCES[source_idx]
        print(f'\n=== 使用源: {name} (并发 {MAX_WORKERS}) ===')
        remaining = sorted(set(c for d in dates for c in missing[d] if c not in done and c not in delisted))
        streak_block = 0
        completed = 0
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            future_map = {ex.submit(_throttle_call, fn, c, tset): c for c in remaining}
            for fut in as_completed(future_map):
                completed += 1
                c = future_map[fut]
                try:
                    st, rows = fut.result()
                except Exception:
                    st, rows = 'fail', []
                if st == 'ok':
                    rows_all.extend(rows); done.add(c); streak_block = 0
                    for r in rows:
                        per_date[r[0]].add(r[1])
                elif st == 'delisted':
                    delisted.add(c); streak_block = 0
                elif st == 'blocked':
                    streak_block += 1
                # empty/fail 暂不标记, 留给下一个源
                render_progress(completed, len(remaining), len(done), len(delisted), streak_block, name)
                if streak_block >= BLOCK_STREAK:
                    for f in future_map:
                        f.cancel()
                    print()
                    print(f'  [警告] {name} 连续 {streak_block} 只被封, 判定 IP 被封, 切换下一源')
                    break
        print()
        source_idx += 1

    # 写入 + 后算涨跌幅
    print(f'\n=== 汇总 ===')
    print(f'成功补齐: {len(done)} 只 ({len(rows_all)} 行)')
    print(f'退市/停牌跳过: {len(delisted)} 只')
    print(f'仍缺失: {total_missing - len(done) - len(delisted)} 只')
    if delisted:
        print(f'  退市样本: {sorted(delisted)[:10]}')

    if rows_all:
        write_rows(rows_all, dates)
        backfill_pct_chg(dates)
        conn = get_raw_connection(); cur = conn.cursor()
        for d in dates:
            cur.execute("SELECT COUNT(*), ROUND(AVG(pct_chg),2) FROM stock_daily WHERE trade_date=%s", (d,))
            n, a = cur.fetchone()
            print(f'  {d}: 库内 {n} 只, 市场均涨 {a}%')
        conn.close()

    # 给出明确结论
    if total_missing - len(done) - len(delisted) > 0:
        print('\n[结论] 仍有数据未补齐, 可能原因: 所有数据源 IP 均被封, 或股票停牌')
        print('  建议: 停止运行 30-60 分钟等待解封, 或稍后重新运行本脚本(幂等, 只补剩余)')
    else:
        print('\n[结论] 数据已补齐完毕 ✓')

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('dates', nargs='*'); a = ap.parse_args()
    main(a.dates)
