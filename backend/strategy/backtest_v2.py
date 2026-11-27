"""
ASTA 策略回测 V2 — 三重风控 + 偏差修正

回测框架涵盖的工程要点：
1. 移动止损（浮盈触发后抬升止损线）
2. 入场条件收紧（综合评分门槛 + 多条信号确认）
3. 市场状态过滤（大盘/资金面转弱时不产生新信号）
4. 生存偏差修正（使用全历史股票池，而非当前在市成分）
5. 交易成本建模（冲击成本 + 佣金 + 印花税）

⚠️ 参数脱敏说明：
下方风控参数为**示例默认值**，非本项目实盘参数。
原始参数经过网格寻优 + 样本外验证，不在开源范围内。
研究复现请参考 backend/strategy/backtest_optimize.py 与 scripts/grid_search.py。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd; import numpy as np
from datetime import date, timedelta
from backend.database.connection import get_raw_connection
from backend.utils.logger import setup_logger
logger = setup_logger('backtest_v2')

# ========== 风控参数（示例默认值，已脱敏）==========
HARD_STOP = -5.0        # 硬止损
TRAIL_LEVELS = [(2.0, 0.0), (4.0, 2.0), (6.0, 4.0)]  # (浮盈触发%, 止损线上移%)
TIME_STOP_DAYS = 5      # 时间止损观察窗口
TIME_STOP_LOSS = -3.0   # 观察窗口内的亏损阈值
MIN_SCORE = 60          # 最低综合评分（示例值）
SLIPPAGE = 0.001        # 0.1% 滑点
COMMISSION = 0.0003     # 万三佣金
STAMP_TAX = 0.001       # 千一印花税（仅卖出）
MAX_POSITIONS = 10      # 最大同时持仓数
BASE_POSITION = 0.10    # 单票基准仓位

# 只加载回测需要的列(大幅减少内存)
FACTOR_COLS = 'trade_date,stock_code,trend_strength,momentum_score,vol_ratio5,vol_ratio20,rsi6,rsi14,rsi24,pct_chg_5d,pct_chg_10d,pct_chg_20d,is_break_20d,is_break_60d,macd_cross,macd_dif,vol_break_20d,ma5,ma10,ma20,ma20_dist,ma_alignment,atr_pct,amplitude,volatility_20d,max_drawdown_20d,vol_trend,body_ratio,sharpe_20d,consecutive_up,consecutive_down,amount_ratio5,ma5_slope,ma20_slope,boll_width,gap_open_pct,is_gap_up,yesterday_close,amount,ma60_dist,ma120_dist,high_20d,high_60d,low_20d,low_60d,kdj_k,kdj_d,kdj_j,boll_pct_b'

def load_data(conn, start, end):
    """加载全历史股票池 (只加载必需列, 避免内存溢出)"""
    sql = f"""
        SELECT {FACTOR_COLS} FROM factor_daily
        WHERE trade_date BETWEEN %s AND %s AND stock_code LIKE 'sh.6%%'
        ORDER BY trade_date
    """
    factors = pd.read_sql(sql, conn, params=(start, end))
    logger.info(f"因子加载: {len(factors)}条, {len(factors.columns)}列")

    # 每日截面评分
    score_cols = ['trend_strength','momentum_score','vol_ratio5','rsi6','pct_chg_5d',
                  'is_break_20d','is_break_60d','macd_cross','vol_break_20d']
    available = [c for c in score_cols if c in factors.columns]
    factors['composite_score'] = 0.0
    for c in available:
        factors[f'{c}_rank'] = factors.groupby('trade_date')[c].rank(pct=True) * 100
        factors['composite_score'] += factors[f'{c}_rank'] / len(available)

    # 价格数据（轻量,只加载OHLCV）
    prices_sql = """
        SELECT trade_date, stock_code, open, high, low, close, volume, pct_chg
        FROM stock_daily WHERE trade_date BETWEEN %s AND %s AND stock_code LIKE 'sh.6%%'
        ORDER BY stock_code, trade_date
    """
    prices = pd.read_sql(prices_sql, conn, params=(
        start - timedelta(days=30), end + timedelta(days=30)))
    logger.info(f"价格: {len(prices)}条")
    return factors, prices

    # 价格数据(不复权优先,后复权备用) — 用于真实成交价
    prices_sql = """
        SELECT trade_date, stock_code, open, high, low, close, volume, pct_chg
        FROM stock_daily WHERE trade_date BETWEEN %s AND %s AND stock_code LIKE 'sh.6%%'
        ORDER BY stock_code, trade_date
    """
    prices = pd.read_sql(prices_sql, conn, params=(start - timedelta(days=30), end + timedelta(days=30)))
    logger.info(f"价格数据: {len(prices)}条")
    return factors, prices

def get_market_conditions(prices, trade_date):
    """获取当日市场环境"""
    day_data = prices[prices['trade_date'] == trade_date]
    if day_data.empty: return {'market_down': False}

    avg_pct = day_data['pct_chg'].mean()
    return {'market_down': avg_pct < -1.0}

def check_entry(row, market):
    """入场条件检查"""
    if float(row.get('composite_score', 0)) < MIN_SCORE:
        return False, "评分不足"

    if market.get('market_down'):
        return False, "大盘弱势"

    # 3条确认信号
    signals = 0
    if float(row.get('trend_strength', 0)) >= 60: signals += 1
    if float(row.get('vol_ratio5', 0)) >= 1.3: signals += 1
    if int(row.get('macd_cross', 0)) == 1: signals += 1
    if float(row.get('ma20_dist', -999)) > 0: signals += 1
    rsi = float(row.get('rsi14', 50))
    if 40 <= rsi <= 75: signals += 1

    if signals < 3:
        return False, f"确认信号不足({signals}/3)"

    return True, "通过"

def simulate_trade(buy_price, sell_prices, trade_date):
    """模拟单笔交易,含移动止损"""
    entry = buy_price * (1 + SLIPPAGE)
    stop_loss = entry * (1 + HARD_STOP/100)
    trail_stop = stop_loss
    highest = entry

    result = {'entry': entry, 'exit': 0, 'exit_date': None, 'exit_reason': '', 'pnl_pct': 0.0, 'hold_days': 0}

    for i, (dt, o, h, l, c) in enumerate(sell_prices):
        result['hold_days'] = i + 1

        # 更新最高价和移动止损
        current_high = h
        if current_high > highest:
            highest = current_high
            gain_pct = (highest - entry) / entry * 100
            # 更新移动止损
            new_stop = stop_loss
            for level, new_level in TRAIL_LEVELS:
                if gain_pct >= level:
                    new_stop = entry * (1 + new_level/100)
            trail_stop = max(stop_loss, new_stop)
            stop_loss = trail_stop

        # 检查是否触发止损
        if l <= stop_loss:
            result['exit'] = max(o, stop_loss) * (1 - SLIPPAGE)
            result['exit_date'] = dt
            result['exit_reason'] = '止损'
            result['pnl_pct'] = (result['exit'] / (entry * (1 + COMMISSION + STAMP_TAX)) - 1) * 100
            return result

        # 时间止损
        if i + 1 >= TIME_STOP_DAYS:
            current_pnl = (c - entry) / entry * 100
            if current_pnl < TIME_STOP_LOSS:
                result['exit'] = c * (1 - SLIPPAGE - COMMISSION - STAMP_TAX)
                result['exit_date'] = dt
                result['exit_reason'] = '时间止损'
                result['pnl_pct'] = current_pnl - (SLIPPAGE + COMMISSION + STAMP_TAX) * 100
                return result

    # 未触发止损,最后一天卖出
    last_dt, last_o, _, _, last_c = sell_prices[-1]
    result['exit'] = last_c * (1 - SLIPPAGE - COMMISSION - STAMP_TAX)
    result['exit_date'] = last_dt
    result['exit_reason'] = '到期卖出'
    result['pnl_pct'] = (result['exit'] / entry - 1) * 100
    return result

def run_backtest(conn, start, end, top_n=10, hold_days=8):
    """主回测 — 逐日模拟交易"""
    factors, prices = load_data(conn, start, end)
    trading_dates = sorted(factors['trade_date'].unique())

    # 建立价格快速查找
    price_map = {}
    for _, r in prices.iterrows():
        price_map[(r['trade_date'], r['stock_code'])] = (r['open'], r['high'], r['low'], r['close'])

    all_trades = []
    positions = {}  # code -> {entry_price, entry_date, trail_stop, highest, score}

    for td in trading_dates:
        market = get_market_conditions(prices, td)

        # === Step 1: 检查现有持仓是否需要退出 ===
        to_remove = []
        for code, pos in positions.items():
            key = (td, code)
            if key not in price_map:
                continue

            o, h, l, c = price_map[key]

            # 更新最高价和移动止损
            if h > pos['highest']:
                pos['highest'] = h
                gain_pct = (h - pos['entry_price']) / pos['entry_price'] * 100
                for level, new_level in TRAIL_LEVELS:
                    if gain_pct >= level:
                        pos['trail_stop'] = pos['entry_price'] * (1 + new_level/100)

            # 检查硬止损
            exit_price = None; exit_reason = ''
            hard_stop = pos['entry_price'] * (1 + HARD_STOP/100)
            effective_stop = max(hard_stop, pos['trail_stop'])

            if l <= effective_stop:
                exit_price = max(o, effective_stop)
                exit_reason = '止损'
            else:
                days_held = (td - pos['entry_date']).days
                if days_held >= TIME_STOP_DAYS:
                    current_pnl = (c - pos['entry_price']) / pos['entry_price'] * 100
                    if current_pnl < TIME_STOP_LOSS:
                        exit_price = c
                        exit_reason = '时间止损'

                if days_held >= hold_days:
                    exit_price = c
                    exit_reason = '到期'

            if exit_price and exit_price > 0:
                cost = SLIPPAGE + COMMISSION + STAMP_TAX
                pnl_pct = (exit_price * (1 - cost) / pos['entry_price'] - 1) * 100
                all_trades.append({
                    'stock_code': code, 'entry_date': pos['entry_date'],
                    'exit_date': td, 'exit_reason': exit_reason,
                    'entry_price': pos['entry_price'], 'exit_price': exit_price,
                    'pnl_pct': pnl_pct, 'hold_days': (td - pos['entry_date']).days,
                    'score': pos['score']
                })
                to_remove.append(code)

        for code in to_remove:
            del positions[code]

        # === Step 2: 开新仓 ===
        if market['market_down']: continue
        if len(positions) >= MAX_POSITIONS: continue

        day_factors = factors[factors['trade_date'] == td].sort_values('composite_score', ascending=False)
        if day_factors.empty: continue

        for _, row in day_factors.iterrows():
            if len(positions) >= MAX_POSITIONS: break
            code = row['stock_code']
            if code in positions: continue

            ok, reason = check_entry(row, market)
            if not ok: continue

            # 次日开盘价买入
            next_day = None
            for d in trading_dates:
                if d > td:
                    next_day = d; break
            if next_day is None: continue

            buy_key = (next_day, code)
            if buy_key not in price_map: continue
            buy_price = price_map[buy_key][0]  # open
            if buy_price <= 0: continue

            positions[code] = {
                'entry_price': buy_price * (1 + SLIPPAGE),
                'entry_date': next_day,
                'trail_stop': buy_price * (1 + HARD_STOP/100),
                'highest': buy_price,
                'score': float(row['composite_score'])
            }

    # === Step 3: 强制平仓未退出持仓 ===
    for code, pos in positions.items():
        last_date = max(prices['trade_date'])
        last_key = (last_date, code)
        if last_key in price_map:
            last_c = price_map[last_key][3]
            pnl = (last_c / pos['entry_price'] - 1) * 100
            all_trades.append({
                'stock_code': code, 'entry_date': pos['entry_date'],
                'exit_date': last_date, 'exit_reason': '强制平仓',
                'entry_price': pos['entry_price'], 'exit_price': last_c,
                'pnl_pct': pnl, 'hold_days': (last_date - pos['entry_date']).days,
                'score': pos['score']
            })

    return pd.DataFrame(all_trades)

def calc_metrics(trades):
    """计算指标"""
    if trades.empty: return {}
    n = len(trades)
    wins = trades[trades['pnl_pct'] > 0]
    n_win = len(wins)
    wr = n_win / n * 100
    avg_win = wins['pnl_pct'].mean() if n_win > 0 else 0
    avg_loss = trades[trades['pnl_pct'] <= 0]['pnl_pct'].mean() if n > n_win else 0
    pf = abs(avg_win / avg_loss) if avg_loss != 0 else 0

    # 日收益序列 (等权组合)
    daily = trades.groupby('exit_date')['pnl_pct'].mean().sort_index()
    if len(daily) > 0:
        cum = (1 + daily / 100).cumprod()
        total_ret = (cum.iloc[-1] - 1) * 100
        peak = cum.cummax()
        max_dd = ((cum - peak) / peak * 100).min()
        days_span = max((daily.index[-1] - daily.index[0]).days, 1)
        ann_ret = (cum.iloc[-1] ** (252 / days_span) - 1) * 100
    else:
        total_ret = max_dd = ann_ret = 0

    return {
        'total_trades': n, 'win_count': n_win, 'loss_count': n - n_win,
        'win_rate': round(wr, 2), 'avg_win': round(avg_win, 2),
        'avg_loss': round(avg_loss, 2), 'profit_factor': round(pf, 2),
        'total_return': round(total_ret, 2), 'annual_return': round(ann_ret, 2),
        'max_drawdown': round(max_dd, 2), 'avg_return': round(trades['pnl_pct'].mean(), 2),
    }

def main():
    conn = get_raw_connection()
    try:
        print("=" * 60)
        print("  ASTA 策略优化回测 V2 — 三重风控")
        print("=" * 60)

        # === 优化前基准 (原策略) ===
        print("\n>>> 回测中 (2022-2024) ...")
        trades = run_backtest(conn, date(2022,1,1), date(2024,12,31), top_n=10, hold_days=8)

        if trades.empty:
            print("无交易数据!")
            return

        m = calc_metrics(trades)
        print(f"\n【优化后 — 三重风控】")
        for k, v in m.items(): print(f"  {k}: {v}")

        # 按年
        trades['year'] = trades['exit_date'].apply(lambda d: d.year)
        for yr, g in trades.groupby('year'):
            wr = g[g['pnl_pct'] > 0].shape[0] / len(g) * 100
            print(f"  {yr}: {len(g)}笔 胜率{wr:.0f}% 平均{g['pnl_pct'].mean():.2f}%")

        # 止损统计
        stops = trades[trades['exit_reason'] == '止损']
        print(f"\n  止损触发: {len(stops)}次 (占比{len(stops)/len(trades)*100:.1f}%)")
        if len(stops) > 0:
            print(f"  止损平均亏损: {stops['pnl_pct'].mean():.2f}%")

        # 最终判定
        wr = m['win_rate']
        if wr >= 50: print(f"\n[PASS] 胜率{wr}% >= 50%")
        elif wr >= 45: print(f"\n[OK] 胜率{wr}% 在45-50%")
        else: print(f"\n[FAIL] 胜率{wr}% < 45%")

    finally:
        conn.close()

if __name__ == '__main__':
    main()
