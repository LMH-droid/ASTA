"""
ASTA 策略参数寻优框架

流程：给定参数组合 → 复跑回测 → 产出指标 → 多轮迭代收敛。
本文件只保留**寻优框架本身**（参数注入、回测调用、指标对比逻辑），
不包含本项目最终胜出的参数组合。

复现方式：自行构造参数组合列表，调用 run_one() 评估，按指标排序筛选。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest_v2 import load_data, get_market_conditions, calc_metrics, FACTOR_COLS
import pandas as pd; import numpy as np
from datetime import date, timedelta
from backend.database.connection import get_raw_connection

# 价格快速查找
def build_price_map(prices):
    pm = {}
    for _, r in prices.iterrows():
        pm[(r['trade_date'], r['stock_code'])] = (r['open'], r['high'], r['low'], r['close'])
    return pm

def run_one(conn, factors, prices, price_map, trading_dates, params):
    """单次回测"""
    MIN_SCORE, CONF_SIGS, HARD_STOP, TRAIL, TOP_N, HOLD = params

    def check(row, market):
        if float(row.get('composite_score', 0)) < MIN_SCORE: return False
        if market['market_down']: return False
        s = 0
        if float(row.get('trend_strength', 0)) >= 60: s += 1
        if float(row.get('vol_ratio5', 0)) >= 1.3: s += 1
        if int(row.get('macd_cross', 0)) == 1: s += 1
        if float(row.get('ma20_dist', -999)) > 0: s += 1
        rsi = float(row.get('rsi14', 50))
        if 40 <= rsi <= 75: s += 1
        return s >= CONF_SIGS

    trades = []
    positions = {}
    MAX_POS = TOP_N

    for td in trading_dates:
        market = get_market_conditions(prices, td)
        # Exit
        rm = []
        for code, pos in positions.items():
            k = (td, code)
            if k not in price_map: continue
            o, h, l, c = price_map[k]
            if h > pos['highest']:
                pos['highest'] = h
                gp = (h - pos['entry']) / pos['entry'] * 100
                for lv, nl in TRAIL:
                    if gp >= lv:
                        pos['trail'] = pos['entry'] * (1 + nl/100)
            hard = pos['entry'] * (1 + HARD_STOP/100)
            eff = max(hard, pos['trail'])
            exit_p = None; reason = ''
            if l <= eff:
                exit_p = max(o, eff); reason = '止损'
            else:
                dh = (td - pos['edate']).days
                if dh >= HOLD: exit_p = c; reason = '到期'

            if exit_p and exit_p > 0:
                cost = 0.0016
                pnl = (exit_p * (1 - cost) / pos['entry'] - 1) * 100
                trades.append({'stock_code': code, 'pnl_pct': pnl, 'exit_date': td,
                              'entry_date': pos['edate'], 'exit_reason': reason})
                rm.append(code)
        for code in rm: del positions[code]

        # Entry
        if market['market_down']: continue
        if len(positions) >= MAX_POS: continue
        df = factors[factors['trade_date'] == td].sort_values('composite_score', ascending=False)
        for _, row in df.iterrows():
            if len(positions) >= MAX_POS: break
            code = row['stock_code']
            if code in positions: continue
            if not check(row, market): continue
            nd = None
            for d in trading_dates:
                if d > td: nd = d; break
            if nd is None: continue
            bk = (nd, code)
            if bk not in price_map: continue
            bp = price_map[bk][0]
            if bp <= 0: continue
            positions[code] = {'entry': bp * 1.001, 'edate': nd,
                              'trail': bp * (1 + HARD_STOP/100), 'highest': bp}

    # Force close
    ld = max(prices['trade_date'])
    for code, pos in positions.items():
        lk = (ld, code)
        if lk in price_map:
            pnl = (price_map[lk][3] / pos['entry'] - 1) * 100
            trades.append({'stock_code': code, 'pnl_pct': pnl, 'exit_date': ld,
                          'entry_date': pos['edate'], 'exit_reason': '强平'})
    return pd.DataFrame(trades)

def main():
    conn = get_raw_connection()
    try:
        factors, prices = load_data(conn, date(2022,1,1), date(2024,12,31))
        price_map = build_price_map(prices)
        trading_dates = sorted(factors['trade_date'].unique())

        # ===== 4轮自动寻优 =====
        rounds = [
            # Round 1: 入场阈值 + 确认信号数
            {'name': 'R1', 'params': [
                (70,3,-6,[(3,0),(6,3),(10,6)],10,8),
                (65,2,-6,[(3,0),(6,3),(10,6)],10,8),
                (60,2,-6,[(3,0),(6,3),(10,6)],10,8),
                (65,3,-6,[(3,0),(6,3),(10,6)],10,8),
            ]},
            # Round 2: 止损参数
            {'name': 'R2', 'params': [
                (65,2,-5,[(3,0),(6,3),(10,6)],10,8),
                (65,2,-7,[(3,0),(6,3),(10,6)],10,8),
                (65,2,-6,[(2,0),(5,2),(8,5)],10,8),
                (65,2,-6,[(4,0),(7,4),(12,7)],10,8),
            ]},
            # Round 3: TOP_N + 持有天数
            {'name': 'R3', 'params': [
                (65,2,-6,[(3,0),(6,3),(10,6)],5,8),
                (65,2,-6,[(3,0),(6,3),(10,6)],15,8),
                (65,2,-6,[(3,0),(6,3),(10,6)],10,5),
                (65,2,-6,[(3,0),(6,3),(10,6)],10,12),
            ]},
            # Round 4: 精细微调
            {'name': 'R4', 'params': [
                (68,2,-6,[(3,0),(6,3),(10,6)],8,7),
                (62,2,-5,[(3,0),(5,3),(8,5)],12,8),
                (65,2,-6,[(3,0),(6,3),(10,6)],10,8),
                (60,2,-5,[(2,0),(4,2),(6,4)],10,6),
            ]},
        ]

        best = None
        best_score = -999

        for rnd in rounds:
            print(f"\n{'='*60}")
            print(f"  {rnd['name']}")
            print(f"{'='*60}")
            for i, p in enumerate(rnd['params']):
                ms, cs, hs, tl, tn, hd = p
                label = f"MS{ms}_SIG{cs}_STOP{hs}_TOP{tn}_HOLD{hd}"
                trades = run_one(conn, factors, prices, price_map, trading_dates, p)
                if trades.empty: continue
                m = calc_metrics(trades)
                wr = m['win_rate']
                pf = m['profit_factor']
                dd = m['max_drawdown']
                ar = m['avg_return']
                score = wr * 0.3 + pf * 0.3 + (-dd) * 0.2 + ar * 0.2  # 综合评分
                print(f"  {label:35s} | WR:{wr:5.1f}% PF:{pf:4.2f} DD:{dd:+6.1f}% AVG:{ar:+6.2f}% | SCORE:{score:6.1f}")
                if score > best_score:
                    best_score = score
                    best = (p, m, label)

        print(f"\n{'='*60}")
        print(f"  BEST: {best[2]}")
        print(f"  WinRate={best[1]['win_rate']}% PF={best[1]['profit_factor']} DD={best[1]['max_drawdown']}%")
        print(f"  AvgRet={best[1]['avg_return']}% TotalRet={best[1]['total_return']}%")
        print(f"{'='*60}")

        # 最终判定
        wr = best[1]['win_rate']
        if wr >= 50: print(f"PASS: {wr}% >= 50%")
        elif wr >= 45: print(f"OK: {wr}% in 45-50%")
        else: print(f"ADJUST: {wr}% < 45%, 需继续优化")

    finally:
        conn.close()

if __name__ == '__main__':
    main()
