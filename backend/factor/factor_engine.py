"""
ASTA 量化因子引擎 V2

一次计算94个因子，5大类:
- 趋势类 (23): MA/EMA/MACD/均线排列/斜率/距离
- 突破类 (16): 20/60/120/250日新高/突破幅度/持续天数
- 动量类 (16): 多周期涨跌幅/动量/相对强度/跳空
- 成交量类 (18): 量比/换手率/量价相关/涨停/放量突破
- 波动风险 (22): ATR/波动率/回撤/VaR/BOLL/RSI/KDJ

全部向量化计算，单只股票毫秒级完成。
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from typing import Optional, List
from datetime import date, timedelta

from backend.database.connection import get_raw_connection
from backend.utils.logger import setup_logger

logger = setup_logger('factor_engine')

# 完整因子列（与 factor_daily 表对应）
FACTOR_COLUMNS = [
    'trade_date', 'stock_code',
    # trend
    'ma5','ma10','ma20','ma60','ma120','ma250',
    'ma5_slope','ma20_slope','ma5_dist','ma20_dist','ma60_dist','ma120_dist','ma250_dist',
    'ma5_cross_ma20','ma10_cross_ma20','ma_alignment',
    'ema12','ema26','macd_dif','macd_dea','macd_bar','macd_cross','trend_strength',
    # breakout
    'high_20d','high_60d','high_120d','high_250d','low_20d','low_60d',
    'is_break_20d','is_break_60d','is_break_120d','is_break_250d',
    'break_20d_amp','break_60d_amp','break_20d_days',
    'dist_high20','dist_high60','dist_high120',
    # momentum
    'pct_chg_1d','pct_chg_3d','pct_chg_5d','pct_chg_10d','pct_chg_20d','pct_chg_30d','pct_chg_60d',
    'momentum_5_20','momentum_score',
    'consecutive_up','consecutive_down',
    'rs_strength_5d','rs_strength_20d',
    'yesterday_close','gap_open_pct','is_gap_up',
    # volume
    'vol_ma5','vol_ma10','vol_ma20','vol_ratio5','vol_ratio10','vol_ratio20',
    'amount_ma5','amount_ratio5','turnover_rate','vol_change_5d',
    'vol_trend','vol_price_corr','vol_break_20d','amount',
    'is_limit_up','is_limit_down','vol_ratio_extreme',
    # risk
    'atr14','atr_pct','amplitude','amplitude_ma5',
    'volatility_20d','volatility_60d',
    'max_drawdown_20d','max_drawdown_60d',
    'upside_vol','downside_vol','sharpe_20d','sortino_20d','var_95',
    'rsi6','rsi12','rsi14','rsi24',
    'kdj_k','kdj_d','kdj_j',
    'boll_upper','boll_mid','boll_lower','boll_width','boll_pct_b',
    'body_ratio','high_low_ratio',
]


def compute_all_factors(df: pd.DataFrame) -> pd.DataFrame:
    """
    对单只股票计算全部94个因子（向量化）

    Args:
        df: [trade_date, open, high, low, close, volume, amount, pct_chg]
            sorted by trade_date ascending, reset_index

    Returns:
        DataFrame with all 94 factors
    """
    if df.empty or len(df) < 5:
        return pd.DataFrame()

    df = df.sort_values('trade_date').reset_index(drop=True)
    result = df[['trade_date', 'stock_code']].copy()

    o, h, l, c, v = df['open'], df['high'], df['low'], df['close'], df['volume']
    amount_col = df['amount'] if 'amount' in df.columns else pd.Series(0, index=df.index)

    # ============================================================
    # 1. TREND FACTORS (趋势类 23个)
    # ============================================================
    result['ma5'] = c.rolling(5, min_periods=5).mean()
    result['ma10'] = c.rolling(10, min_periods=10).mean()
    result['ma20'] = c.rolling(20, min_periods=20).mean()
    result['ma60'] = c.rolling(60, min_periods=60).mean()
    result['ma120'] = c.rolling(120, min_periods=120).mean()
    result['ma250'] = c.rolling(250, min_periods=250).mean()

    # MA斜率 (线性回归斜率)
    result['ma5_slope'] = (result['ma5'] - result['ma5'].shift(5)) / result['ma5'].shift(5).replace(0, np.nan)
    result['ma20_slope'] = (result['ma20'] - result['ma20'].shift(10)) / result['ma20'].shift(10).replace(0, np.nan)

    # 价格距均线距离(%)
    result['ma5_dist'] = (c - result['ma5']) / result['ma5'].replace(0, np.nan) * 100
    result['ma20_dist'] = (c - result['ma20']) / result['ma20'].replace(0, np.nan) * 100
    result['ma60_dist'] = (c - result['ma60']) / result['ma60'].replace(0, np.nan) * 100
    result['ma120_dist'] = (c - result['ma120']) / result['ma120'].replace(0, np.nan) * 100
    result['ma250_dist'] = (c - result['ma250']) / result['ma250'].replace(0, np.nan) * 100

    # MA金叉死叉
    result['ma5_cross_ma20'] = 0
    cross_up = (result['ma5'] > result['ma20']) & (result['ma5'].shift(1) <= result['ma20'].shift(1))
    cross_down = (result['ma5'] < result['ma20']) & (result['ma5'].shift(1) >= result['ma20'].shift(1))
    result.loc[cross_up, 'ma5_cross_ma20'] = 1
    result.loc[cross_down, 'ma5_cross_ma20'] = -1

    result['ma10_cross_ma20'] = 0
    cross_up10 = (result['ma10'] > result['ma20']) & (result['ma10'].shift(1) <= result['ma20'].shift(1))
    cross_down10 = (result['ma10'] < result['ma20']) & (result['ma10'].shift(1) >= result['ma20'].shift(1))
    result.loc[cross_up10, 'ma10_cross_ma20'] = 1
    result.loc[cross_down10, 'ma10_cross_ma20'] = -1

    # 均线排列
    result['ma_alignment'] = 0
    bullish = (result['ma5'] > result['ma10']) & (result['ma10'] > result['ma20']) & (result['ma20'] > result['ma60'])
    bearish = (result['ma5'] < result['ma10']) & (result['ma10'] < result['ma20']) & (result['ma20'] < result['ma60'])
    result.loc[bullish, 'ma_alignment'] = 1
    result.loc[bearish, 'ma_alignment'] = -1

    # EMA
    result['ema12'] = c.ewm(span=12, adjust=False).mean()
    result['ema26'] = c.ewm(span=26, adjust=False).mean()

    # MACD
    result['macd_dif'] = result['ema12'] - result['ema26']
    result['macd_dea'] = result['macd_dif'].ewm(span=9, adjust=False).mean()
    result['macd_bar'] = 2 * (result['macd_dif'] - result['macd_dea'])

    result['macd_cross'] = 0
    macd_up = (result['macd_dif'] > result['macd_dea']) & (result['macd_dif'].shift(1) <= result['macd_dea'].shift(1))
    macd_down = (result['macd_dif'] < result['macd_dea']) & (result['macd_dif'].shift(1) >= result['macd_dea'].shift(1))
    result.loc[macd_up, 'macd_cross'] = 1
    result.loc[macd_down, 'macd_cross'] = -1

    # 趋势强度
    result['trend_strength'] = (
        np.where(c > result['ma20'], 20, 0) +
        np.where(result['ma5'] > result['ma10'], 20, 0) +
        np.where(result['ma10'] > result['ma20'], 20, 0) +
        np.where(result['ma20'] > result['ma60'], 20, 0) +
        np.where(result['macd_dif'] > result['macd_dea'], 20, 0)
    )

    # ============================================================
    # 2. BREAKOUT FACTORS (突破类 16个)
    # ============================================================
    result['high_20d'] = h.shift(1).rolling(20, min_periods=20).max()
    result['high_60d'] = h.shift(1).rolling(60, min_periods=60).max()
    result['high_120d'] = h.shift(1).rolling(120, min_periods=120).max()
    result['high_250d'] = h.shift(1).rolling(250, min_periods=250).max()
    result['low_20d'] = l.shift(1).rolling(20, min_periods=20).min()
    result['low_60d'] = l.shift(1).rolling(60, min_periods=60).min()

    result['is_break_20d'] = (c > result['high_20d']).astype(int)
    result['is_break_60d'] = (c > result['high_60d']).astype(int)
    result['is_break_120d'] = (c > result['high_120d']).astype(int)
    result['is_break_250d'] = (c > result['high_250d']).astype(int)

    result['break_20d_amp'] = np.where(
        result['high_20d'] > 0,
        (c - result['high_20d']) / result['high_20d'] * 100, 0
    )
    result['break_60d_amp'] = np.where(
        result['high_60d'] > 0,
        (c - result['high_60d']) / result['high_60d'] * 100, 0
    )

    # 持续突破天数
    result['break_20d_days'] = 0
    bd = (c > result['high_20d']).values
    for i in range(1, len(bd)):
        if bd[i]:
            result.loc[i, 'break_20d_days'] = result.loc[i-1, 'break_20d_days'] + 1

    # 距高点距离
    result['dist_high20'] = np.where(result['high_20d'] > 0, (c - result['high_20d']) / result['high_20d'] * 100, 0)
    result['dist_high60'] = np.where(result['high_60d'] > 0, (c - result['high_60d']) / result['high_60d'] * 100, 0)
    result['dist_high120'] = np.where(result['high_120d'] > 0, (c - result['high_120d']) / result['high_120d'] * 100, 0)

    # ============================================================
    # 3. MOMENTUM FACTORS (动量类 16个)
    # ============================================================
    for period, col in [(1,'pct_chg_1d'),(3,'pct_chg_3d'),(5,'pct_chg_5d'),(10,'pct_chg_10d'),
                         (20,'pct_chg_20d'),(30,'pct_chg_30d'),(60,'pct_chg_60d')]:
        prev_c = c.shift(period)
        result[col] = np.where(prev_c > 0, (c - prev_c) / prev_c * 100, 0)

    # 动量差和动量评分
    result['momentum_5_20'] = result['pct_chg_5d'] - result['pct_chg_20d']
    result['momentum_score'] = (
        result['pct_chg_5d'].clip(-10, 20) * 0.35 +
        result['pct_chg_20d'].clip(-20, 40) * 0.30 +
        result['momentum_5_20'].clip(-10, 10) * 0.20 +
        result['trend_strength'] * 0.15
    )

    # 连续涨跌天数
    result['consecutive_up'] = 0
    result['consecutive_down'] = 0
    chg = c.diff().values
    for i in range(1, len(chg)):
        if chg[i] > 0:
            result.loc[i, 'consecutive_up'] = result.loc[i-1, 'consecutive_up'] + 1
            result.loc[i, 'consecutive_down'] = 0
        elif chg[i] < 0:
            result.loc[i, 'consecutive_down'] = result.loc[i-1, 'consecutive_down'] + 1
            result.loc[i, 'consecutive_up'] = 0

    # 相对强度 (简化版: 自身动量)
    result['rs_strength_5d'] = result['pct_chg_5d']
    result['rs_strength_20d'] = result['pct_chg_20d']

    # 昨收 + 跳空
    result['yesterday_close'] = c.shift(1)
    result['gap_open_pct'] = np.where(
        result['yesterday_close'] > 0,
        (o - result['yesterday_close']) / result['yesterday_close'] * 100, 0
    )
    result['is_gap_up'] = (result['gap_open_pct'] > 1).astype(int)

    # ============================================================
    # 4. VOLUME FACTORS (成交量类 18个)
    # ============================================================
    result['vol_ma5'] = v.rolling(5, min_periods=5).mean()
    result['vol_ma10'] = v.rolling(10, min_periods=10).mean()
    result['vol_ma20'] = v.rolling(20, min_periods=20).mean()

    result['vol_ratio5'] = np.where(result['vol_ma5'] > 0, v / result['vol_ma5'], 0)
    result['vol_ratio10'] = np.where(result['vol_ma10'] > 0, v / result['vol_ma10'], 0)
    result['vol_ratio20'] = np.where(result['vol_ma20'] > 0, v / result['vol_ma20'], 0)

    result['amount_ma5'] = amount_col.rolling(5, min_periods=5).mean()
    result['amount_ratio5'] = np.where(result['amount_ma5'] > 0, amount_col / result['amount_ma5'], 0)

    result['turnover_rate'] = None  # 需要流通股本数据，后续从stock_basic获取
    result['vol_change_5d'] = np.where(v.shift(5) > 0, (v - v.shift(5)) / v.shift(5) * 100, 0)

    # 量能趋势
    result['vol_trend'] = 0
    result.loc[result['vol_ratio5'] > 1.5, 'vol_trend'] = 1
    result.loc[result['vol_ratio5'] < 0.5, 'vol_trend'] = -1

    # 量价相关系数(20日)
    result['vol_price_corr'] = c.rolling(20).corr(v)

    # 放量突破
    result['vol_break_20d'] = (
        (result['vol_ratio5'] > 2) & (result['is_break_20d'] == 1)
    ).astype(int)

    result['amount'] = amount_col

    # 涨跌停
    result['is_limit_up'] = (result['pct_chg_1d'] >= 9.8).astype(int)
    result['is_limit_down'] = (result['pct_chg_1d'] <= -9.8).astype(int)
    result['vol_ratio_extreme'] = (result['vol_ratio5'] > 5).astype(int)

    # ============================================================
    # 5. RISK / VOLATILITY FACTORS (波动风险类 22个)
    # ============================================================
    # ATR
    prev_c = c.shift(1)
    tr1 = h - l
    tr2 = abs(h - prev_c)
    tr3 = abs(l - prev_c)
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    result['atr14'] = tr.ewm(alpha=1/14, adjust=False).mean()
    result['atr_pct'] = result['atr14'] / c.replace(0, np.nan) * 100

    # 振幅
    result['amplitude'] = np.where(prev_c > 0, (h - l) / prev_c * 100, 0)
    result['amplitude_ma5'] = result['amplitude'].rolling(5, min_periods=5).mean()

    # 波动率 (年化)
    daily_ret = c.pct_change()
    result['volatility_20d'] = daily_ret.rolling(20).std() * np.sqrt(252) * 100
    result['volatility_60d'] = daily_ret.rolling(60).std() * np.sqrt(252) * 100

    # 最大回撤
    result['max_drawdown_20d'] = _rolling_drawdown(c, 20)
    result['max_drawdown_60d'] = _rolling_drawdown(c, 60)

    # 上行/下行波动率
    result['upside_vol'] = daily_ret.clip(lower=0).rolling(20).std() * np.sqrt(252) * 100
    result['downside_vol'] = daily_ret.clip(upper=0).rolling(20).std() * np.sqrt(252) * 100

    # 夏普/索提诺 (假设无风险利率=2%)
    rf_daily = 0.02 / 252
    excess = daily_ret - rf_daily
    result['sharpe_20d'] = excess.rolling(20).mean() / daily_ret.rolling(20).std().replace(0, np.nan) * np.sqrt(252)
    result['sortino_20d'] = excess.rolling(20).mean() / result['downside_vol'].replace(0, np.nan) / 100 * np.sqrt(252)

    # VaR 95%
    result['var_95'] = daily_ret.rolling(60).quantile(0.05) * 100

    # RSI (Wilder)
    delta = c.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    for p in [6, 12, 14, 24]:
        avg_gain = gain.ewm(alpha=1/p, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1/p, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        result[f'rsi{p}'] = 100 - (100 / (1 + rs))

    # KDJ
    low_n = l.rolling(9, min_periods=9).min()
    high_n = h.rolling(9, min_periods=9).max()
    denom = high_n - low_n
    rsv = np.where(denom > 0, (c - low_n) / denom * 100, 50)
    k_vals = np.full(len(df), 50.0)
    d_vals = np.full(len(df), 50.0)
    for i in range(9, len(df)):
        if not np.isnan(rsv[i]):
            k_vals[i] = 2/3 * k_vals[i-1] + 1/3 * rsv[i]
            d_vals[i] = 2/3 * d_vals[i-1] + 1/3 * k_vals[i]
    result['kdj_k'] = k_vals
    result['kdj_d'] = d_vals
    result['kdj_j'] = 3 * k_vals - 2 * d_vals

    # BOLL
    result['boll_mid'] = c.rolling(20, min_periods=20).mean()
    boll_std = c.rolling(20, min_periods=20).std()
    result['boll_upper'] = result['boll_mid'] + 2 * boll_std
    result['boll_lower'] = result['boll_mid'] - 2 * boll_std
    result['boll_width'] = (result['boll_upper'] - result['boll_lower']) / result['boll_mid'].replace(0, np.nan) * 100
    boll_range = result['boll_upper'] - result['boll_lower']
    result['boll_pct_b'] = np.where(boll_range > 0, (c - result['boll_lower']) / boll_range * 100, 50)

    # K线形态
    body = abs(c - o)
    upper_shadow = h - np.maximum(c, o)
    lower_shadow = np.minimum(c, o) - l
    total_range = h - l
    result['body_ratio'] = np.where(total_range > 0, body / total_range * 100, 50)
    result['high_low_ratio'] = np.where(l > 0, h / l, 1)

    # 清理NaN为None
    result.replace([np.inf, -np.inf], np.nan, inplace=True)

    return result


def _rolling_drawdown(series: pd.Series, window: int) -> pd.Series:
    """计算滚动最大回撤"""
    result = pd.Series(0.0, index=series.index)
    for i in range(window, len(series)):
        window_data = series.iloc[i-window+1:i+1]
        peak = window_data.cummax()
        dd = (window_data - peak) / peak * 100
        result.iloc[i] = abs(dd.min())
    return result


def load_stock_data(conn, stock_code: str, start_date=None, end_date=None, min_rows=20, adj_priority=None):
    """
    加载日K数据

    adj_priority: 复权优先级列表，默认 ['0','3','2'] (不复权优先，适合每日更新)
                  回测时用 ['2','3','0'] (后复权优先，覆盖更长历史)
    """
    if adj_priority is None:
        adj_priority = ['0', '3', '2']

    conditions = [f"stock_code = '{stock_code}'"]
    if start_date:
        conditions.append(f"trade_date >= '{start_date}'")
    if end_date:
        conditions.append(f"trade_date <= '{end_date}'")
    where = " AND ".join(conditions)

    for adj in adj_priority:
        sql = f"""
            SELECT trade_date, stock_code, open, high, low, close, volume, amount, pct_chg
            FROM stock_daily WHERE {where} AND adjust_flag = '{adj}' ORDER BY trade_date
        """
        df = pd.read_sql(sql, conn)
        if len(df) >= min_rows:
            return df

    # 都不够则合并所有复权类型
    sql = f"""
        SELECT trade_date, stock_code, open, high, low, close, volume, amount, pct_chg
        FROM stock_daily WHERE {where} ORDER BY trade_date
    """
    return pd.read_sql(sql, conn)


def get_shanghai_stocks(conn) -> List[str]:
    df = pd.read_sql(
        "SELECT DISTINCT stock_code FROM stock_daily WHERE stock_code LIKE 'sh.6%' ORDER BY stock_code",
        conn
    )
    return df['stock_code'].tolist()


def _insert_factors(conn, df: pd.DataFrame):
    """批量写入因子 (REPLACE INTO)"""
    if df.empty:
        return

    cursor = conn.cursor()
    cols = FACTOR_COLUMNS + ['created_at', 'updated_at']
    placeholders = ', '.join(['%s'] * len(cols))
    sql = f"REPLACE INTO factor_daily ({', '.join(cols)}) VALUES ({placeholders})"

    now = pd.Timestamp.now()
    rows = []
    for _, row in df.iterrows():
        vals = []
        for col in FACTOR_COLUMNS:
            v = row.get(col)
            if v is None or (isinstance(v, float) and np.isnan(v)):
                vals.append(None)
            elif isinstance(v, (np.floating,)):
                vals.append(float(v))
            elif isinstance(v, (np.integer,)):
                vals.append(int(v))
            elif isinstance(v, pd.Timestamp):
                vals.append(v.to_pydatetime())
            else:
                vals.append(v)
        vals.append(now)
        vals.append(now)
        rows.append(tuple(vals))

    cursor.executemany(sql, rows)
    conn.commit()


def incremental_update(conn, lookback_days: int = 300):
    """增量更新因子"""
    logger.info(f"增量因子更新: 回溯{lookback_days}天")

    cursor = conn.cursor()
    cursor.execute("SELECT MAX(trade_date) FROM stock_daily WHERE stock_code LIKE 'sh.6%'")
    max_date = cursor.fetchone()[0]
    if not max_date:
        logger.error("无数据")
        return

    end_date = max_date
    start_date = end_date - timedelta(days=lookback_days)
    stocks = get_shanghai_stocks(conn)
    logger.info(f"上海股票: {len(stocks)}只, {start_date}~{end_date}")

    total = 0
    for i, code in enumerate(stocks):
        try:
            df = load_stock_data(conn, code, start_date=start_date, end_date=end_date, min_rows=20)
            if len(df) < 20:
                continue
            factors = compute_all_factors(df)
            # 写入最近5天因子（基于因子数据自身的最新日期）
            if not factors.empty:
                factor_max_date = factors['trade_date'].max()
                recent = factors[factors['trade_date'] >= factor_max_date - timedelta(days=5)]
                if not recent.empty:
                    _insert_factors(conn, recent)
                    total += len(recent)
        except Exception as e:
            if i < 3:
                logger.warning(f"{code} error: {e}")
        if i % 500 == 0:
            logger.info(f"进度: {i}/{len(stocks)}")

    logger.info(f"增量完成: {len(stocks)}只, {total}条因子")


def full_build(conn):
    """全量因子计算（后复权优先，覆盖最长历史）"""
    logger.info("全量因子计算 (后复权优先)...")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM factor_daily WHERE stock_code LIKE 'sh.6%'")
    conn.commit()

    stocks = get_shanghai_stocks(conn)
    logger.info(f"上海股票: {len(stocks)}只")

    total = 0
    for i, code in enumerate(stocks):
        try:
            df = load_stock_data(conn, code, min_rows=20, adj_priority=['2', '3', '0'])
            if len(df) < 20:
                continue
            factors = compute_all_factors(df)
            if not factors.empty:
                _insert_factors(conn, factors)
                total += len(factors)
        except Exception as e:
            if i < 3:
                logger.warning(f"{code} error: {e}")
        if i % 500 == 0:
            logger.info(f"全量: {i}/{len(stocks)} ({total}条)")

    logger.info(f"全量完成: {total}条")


def main():
    conn = get_raw_connection()
    try:
        incremental_update(conn, lookback_days=300)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
