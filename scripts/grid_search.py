"""
ASTA 策略参数网格搜索 — 预分组优化版

用途：演示如何在回测框架上做参数搜索（搜索空间定义 + 分组并行 + 结果排序）。
本文件使用的是**通用示例搜索空间**，不是本项目最终采用的参数组合。

研究复现建议：
1. 用自己的数据替换 load_data() 中的数据源
2. 调整 ROUND1 搜索空间与日期区间
3. 注意样本内/样本外切分，避免过拟合
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd; import numpy as np
from datetime import date, timedelta
from itertools import product
import time

START = date(2023, 1, 1)
END = date(2025, 12, 31)

# 示例搜索空间（通用取值，非原始寻优空间）
ROUND1 = {
    'min_score': [50, 60, 70],
    'hard_stop': [-4, -5, -6],
    'trail_style': ['conservative', 'balanced', 'aggressive'],
    'hold_days': [5, 8, 12],
    'top_n': [5, 10, 15],
    'signal_count': [2, 3],
}

def get_trail(style):
    """三种通用移动止损模板"""
    if style == 'conservative': return [(2, 0), (4, 2), (6, 4)]
    if style == 'balanced': return [(3, 0), (5, 2), (8, 5)]
    return [(5, 0), (8, 5), (12, 8)]

def load_data():
    from backend.database.connection import get_engine
    engine = get_engine()

    cols = 'trade_date,stock_code,trend_strength,momentum_score,vol_ratio5,rsi6,rsi14,pct_chg_5d,is_break_20d,is_break_60d,macd_cross,vol_break_20d,ma20_dist'
    print('Loading factors...'); t0 = time.time()
    factors = pd.read_sql(
        f"SELECT {cols} FROM factor_daily WHERE trade_date BETWEEN %(s)s AND %(e)s",
        engine, params={'s': START, 'e': END})
    print(f'  {len(factors)} rows in {time.time()-t0:.0f}s')

    print('Loading prices...'); t0 = time.time()
    prices = pd.read_sql(
        """SELECT trade_date, stock_code, open, high, low, close, pct_chg
           FROM stock_daily WHERE trade_date BETWEEN %(s)s AND %(e)s""",
        engine, params={'s': START - timedelta(days=30), 'e': END + timedelta(days=60)})
    print(f'  {len(prices)} rows in {time.time()-t0:.0f}s')
    engine.dispose()
    return factors, prices

def preprocess(factors, prices):
    """预计算: 评分、按日分组、市场环境 — 只做一次"""
    print('Preprocessing...'); t0 = time.time()

    # 1. 截面评分 (rank)
    score_cols = ['trend_strength','momentum_score','vol_ratio5','rsi6','pct_chg_5d',
                  'is_break_20d','is_break_60d','macd_cross','vol_break_20d']
    available = [c for c in score_cols if c in factors.columns]
    factors['score'] = 0.0
    for c in available:
        factors['score'] += factors.groupby('trade_date')[c].rank(pct=True) * 100
    factors['score'] /= len(available)

    # 2. 只保留回测区间
    factors = factors[(factors['trade_date'] >= START) & (factors['trade_date'] <= END)]

    # 3. 按日分组 (预排序)
    factors_by_date = {}
    for dt, g in factors.groupby('trade_date'):
        factors_by_date[dt] = g.sort_values('score', ascending=False)

    # 4. 价格map + 每日市场环境
    price_map = {}
    for r in prices.itertuples(index=False):
        price_map[(r.trade_date, r.stock_code)] = (r.open, r.high, r.low, r.close)

    market_down_map = {}
    for dt, g in prices.groupby('trade_date'):
        market_down_map[dt] = g['pct_chg'].mean() < -1.0

    trading_dates = sorted(factors_by_date.keys())
    print(f'  Done in {time.time()-t0:.0f}s. {len(trading_dates)} trading days, '
          f'{len(price_map)} price points')

    return factors_by_date, price_map, market_down_map, trading_dates

def run_combo(factors_by_date, price_map, market_down_map, trading_dates,
              min_score, hard_stop, trail_levels, hold_days, top_n, signal_count):
    positions = {}
    all_trades = []
    SLIP = 0.001; COMM = 0.0003; TAX = 0.001
    TIME_STOP_DAYS = 5; TIME_STOP_LOSS = -3.0

    for td in trading_dates:
        if market_down_map.get(td, False):
            pass
        # 检查持仓
        to_remove = []
        for code, pos in list(positions.items()):
            key = (td, code)
            if key not in price_map: continue
            o, h, l, c = price_map[key]

            if h > pos['highest']:
                pos['highest'] = h
                gain = (h - pos['entry']) / pos['entry'] * 100
                for lv, nlv in trail_levels:
                    if gain >= lv:
                        pos['trail'] = max(pos['trail'], pos['entry'] * (1 + nlv/100))

            hard = pos['entry'] * (1 + hard_stop/100)
            eff = max(hard, pos['trail'])
            exit_p = None; reason = ''

            if l <= eff:
                exit_p = max(o, eff); reason = '止损'
            else:
                held = (td - pos['entry_date']).days
                if held >= TIME_STOP_DAYS and (c - pos['entry']) / pos['entry'] * 100 < TIME_STOP_LOSS:
                    exit_p = c; reason = '时间止损'
                if held >= hold_days:
                    exit_p = c; reason = '到期'

            if exit_p and exit_p > 0:
                cost = SLIP + COMM + TAX
                pnl = (exit_p * (1 - cost) / pos['entry'] - 1) * 100
                all_trades.append((pnl, (td - pos['entry_date']).days))
                to_remove.append(code)

        for code in to_remove:
            del positions[code]

        # 开仓
        if market_down_map.get(td, False): continue
        if len(positions) >= top_n: continue

        day_df = factors_by_date.get(td)
        if day_df is None or day_df.empty: continue

        # 预找次日
        next_day = None
        for d in trading_dates:
            if d > td: next_day = d; break
        if next_day is None: continue

        for _, row in day_df.iterrows():
            if len(positions) >= top_n: break
            code = row['stock_code']
            if code in positions: continue

            if float(row['score']) < min_score: continue

            sigs = 0
            if float(row.get('trend_strength', 0)) >= 60: sigs += 1
            if float(row.get('vol_ratio5', 0)) >= 1.3: sigs += 1
            if int(row.get('macd_cross', 0)) == 1: sigs += 1
            if float(row.get('ma20_dist', -999)) > 0: sigs += 1
            rsi = float(row.get('rsi14', 50))
            if 40 <= rsi <= 75: sigs += 1
            if sigs < signal_count: continue

            key = (next_day, code)
            if key not in price_map: continue
            buy = price_map[key][0]
            if buy <= 0: continue

            positions[code] = {
                'entry': buy * (1 + SLIP),
                'entry_date': next_day,
                'trail': buy * (1 + hard_stop/100),
                'highest': buy,
            }

    # 强平
    last_date = trading_dates[-1]
    for code, pos in positions.items():
        key = (last_date, code)
        if key in price_map:
            pnl = (price_map[key][3] / pos['entry'] - 1) * 100
            all_trades.append((pnl, (last_date - pos['entry_date']).days))

    return all_trades

def metrics(trades):
    if not trades: return {}
    arr = np.array(trades)
    pnls = arr[:, 0]
    n = len(pnls)
    wins = pnls[pnls > 0]
    nw = len(wins)
    wr = nw / n * 100
    aw = wins.mean() if nw > 0 else 0
    losses = pnls[pnls <= 0]
    al = losses.mean() if len(losses) > 0 else 0
    pf = abs(aw / al) if al != 0 else 0
    # 平均单笔收益 (不复利, 等权固定仓位)
    avg_ret = pnls.mean()
    # 总收益 = 简单累加 (每笔等权)
    total_ret = pnls.sum()
    # 简化最大回撤: 按累计收益曲线
    cum = np.cumsum(pnls)
    dd = (cum - np.maximum.accumulate(cum)).min()
    return {'total_trades': n, 'win_rate': round(wr, 2), 'profit_factor': round(pf, 2),
            'total_return': round(total_ret, 2), 'max_drawdown': round(dd, 2),
            'avg_return': round(avg_ret, 2),
            'avg_win': round(aw, 2), 'avg_loss': round(al, 2)}

def score(r):
    if r.get('total_trades', 0) < 50: return -999
    return (r['win_rate'] * 0.35 + min(r['profit_factor'], 3) * 8
            + min(r['total_return'], 200) * 0.05 - abs(r['max_drawdown']) * 0.2)

if __name__ == '__main__':
    print('='*60)
    print('  ASTA Grid Search v3 — Pre-grouped')
    print('='*60)

    factors, prices = load_data()
    fbd, pmap, mdm, tdates = preprocess(factors, prices)

    keys = list(ROUND1.keys())
    combos = [dict(zip(keys, v)) for v in product(*ROUND1.values())]
    print(f'\nRunning {len(combos)} combos...')
    t1 = time.time()
    results = []

    for i, p in enumerate(combos):
        trades = run_combo(fbd, pmap, mdm, tdates,
                           p['min_score'], p['hard_stop'], get_trail(p['trail_style']),
                           p['hold_days'], p['top_n'], p['signal_count'])
        m = metrics(trades)
        m.update(p)
        m['composite'] = score(m)
        results.append(m)

        if (i+1) % 50 == 0:
            elapsed = time.time() - t1
            rate = (i+1) / elapsed
            remain = (len(combos) - i - 1) / rate
            best = max([r for r in results if r.get('total_trades',0) >= 50],
                       key=lambda x: x['composite'], default={'win_rate':0,'composite':0})
            print(f'  {i+1}/{len(combos)} ({elapsed:.0f}s, ~{remain/60:.0f}min left) '
                  f'| best WR={best["win_rate"]:.1f}% C={best["composite"]:.1f}', flush=True)

    df = pd.DataFrame([r for r in results if r.get('total_trades', 0) >= 50])
    df = df.sort_values('composite', ascending=False)
    df.to_csv(os.path.join(BASE_DIR, 'output', 'grid_search_r1.csv'), index=False)

    print(f'\nTotal: {(time.time()-t1)/60:.1f}min. {len(df)} valid combos.')
    print('\n=== TOP 15 ===')
    for i, (_, r) in enumerate(df.head(15).iterrows()):
        print(f'  #{i+1} MS={r["min_score"]} STOP={r["hard_stop"]} T={r["trail_style"]:>13s} '
              f'H={r["hold_days"]} N={r["top_n"]} S={r["signal_count"]} '
              f'| WR={r["win_rate"]:.1f}% PF={r["profit_factor"]:.2f} '
              f'DD={r["max_drawdown"]:.1f}% Ret={r["total_return"]:.1f}% '
              f'Trades={r["total_trades"]} C={r["composite"]:.1f}')
