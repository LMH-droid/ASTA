# -*- coding: utf-8 -*-
"""基于指定日期的因子, 生成次日 TOP10 预测 (复用 daily_pipeline.step3 的评分口径)"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backend.database.connection import get_raw_connection
import pandas as pd
from datetime import date
import os

OUTPUT_DIR = os.path.join(BASE_DIR, 'output')

def predict(base_date, top_n=10):
    conn = get_raw_connection()
    df = pd.read_sql(
        "SELECT stock_code,trend_strength,momentum_score,vol_ratio5,pct_chg_5d,is_break_20d,is_break_60d,"
        "macd_cross,vol_break_20d,rsi6,ma20_dist,consecutive_up,sharpe_20d,rsi14 "
        "FROM factor_daily WHERE trade_date=%s AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'",
        conn, params=(base_date,))

    if df.empty:
        print(f'{base_date} 无因子数据, 请先重算因子'); conn.close(); return

    # ST 过滤
    stdf = pd.read_sql("SELECT stock_code FROM stock_basic WHERE stock_name LIKE '%ST%' OR stock_name LIKE '%*ST%'", conn)
    df = df[~df['stock_code'].isin(stdf['stock_code'])]

    # 评分 (与 daily_pipeline.step3 一致)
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
    top = df.head(top_n)

    ndf = pd.read_sql("SELECT stock_code,stock_name FROM stock_basic", conn)
    name_map = dict(zip(ndf['stock_code'], ndf['stock_name']))

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    report = f'{"="*60}\n  ASTA 强势突破 — {base_date} 收盘 → 次日 TOP{top_n} 推荐\n{"="*60}\n\n'
    for i, (_, r) in enumerate(top.iterrows()):
        code = r['stock_code']
        name = name_map.get(code, '?')
        score = r['score']
        rsi = r.get('rsi14', r.get('rsi6', 0))
        ma20 = r.get('ma20_dist', 0)
        up = r.get('consecutive_up', 0)
        if score >= 85: pos = '15% 重仓'
        elif score >= 80: pos = '12% 中等'
        elif score >= 70: pos = '8% 轻仓'
        else: pos = '5% 观察'
        report += f"  #{i+1} {code} {name}\n"
        report += f"      评分:{score:.0f}  仓位:{pos}  RSI:{rsi:.1f}  距MA20:{ma20:+.1f}%  连涨:{up}天\n"

    # 大盘判断 (基于 base_date 收盘)
    cur = conn.cursor()
    cur.execute("SELECT AVG(pct_chg) FROM stock_daily WHERE trade_date=%s AND adjust_flag='0' AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'", (base_date,))
    avg = cur.fetchone()[0] or 0
    advice = '建议次日参与' if avg > -1.0 else '次日谨慎或空仓'
    position_advice = '60-80%' if avg > 0.5 else ('40-60%' if avg > -0.5 else '0-30%')
    report += f'\n  {base_date} 市场均涨: {avg:+.2f}% | {advice}\n'
    report += f'  总仓位建议: {position_advice}\n'
    report += f'  止损: 每只 -5% 硬止损 | 涨2%保本 | 涨4%锁2%利润\n'
    report += f'{"="*60}\n'

    out = f'{OUTPUT_DIR}/top10_{base_date}.txt'
    with open(out, 'w', encoding='utf-8') as f:
        f.write(report)
    conn.close()
    print(report)
    print(f'\n已保存: {out}')

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('date', nargs='?', default='2026-08-18'); a = ap.parse_args()
    predict(a.date)
