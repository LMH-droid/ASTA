"""
量化因子计算主引擎

支持：
- 全量计算：历史所有数据
- 增量计算：仅计算最近N天(默认120天，覆盖MA60)

对每只股票独立计算，然后汇总写入 stock_daily_factor 表。
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import date, timedelta
from typing import Optional, List
from tqdm import tqdm

from backend.database.connection import get_raw_connection
from backend.factor.indicators.ma import calc_ma
from backend.factor.indicators.macd import calc_macd
from backend.factor.indicators.rsi import calc_rsi
from backend.factor.indicators.kdj import calc_kdj
from backend.factor.indicators.boll import calc_boll
from backend.factor.indicators.atr import calc_atr
from backend.factor.indicators.volume import calc_volume_indicators
from backend.factor.breakout import calc_breakout
from backend.factor.returns import calc_returns
from backend.utils.logger import setup_logger

logger = setup_logger('factor_calculator')

# 因子输出列（与 stock_daily_factor 表对应）
FACTOR_COLUMNS = [
    'trade_date', 'stock_code',
    'ma5', 'ma10', 'ma20', 'ma60',
    'macd_dif', 'macd_dea', 'macd_bar',
    'rsi6', 'rsi14', 'rsi24',
    'kdj_k', 'kdj_d', 'kdj_j',
    'boll_upper', 'boll_mid', 'boll_lower', 'boll_width',
    'atr14',
    'vol_ma5', 'vol_ma20', 'vol_ratio5', 'vol_ratio20',
    'high_20d', 'high_60d', 'is_break_20d', 'is_break_60d',
    'pct_chg_5d', 'pct_chg_10d', 'pct_chg_20d',
    'trend_strength',
]


def calc_trend_strength(df: pd.DataFrame) -> pd.Series:
    """
    计算趋势强度 0-100

    5个维度各20分：
    - close > ma20
    - ma5 > ma10
    - ma10 > ma20
    - ma20 > ma60
    - macd_dif > macd_dea
    """
    score = pd.Series(0.0, index=df.index)

    score += np.where(df['close'] > df['ma20'], 20, 0)
    score += np.where(df['ma5'] > df['ma10'], 20, 0)
    score += np.where(df['ma10'] > df['ma20'], 20, 0)
    score += np.where(df['ma20'] > df['ma60'], 20, 0)
    score += np.where(df['macd_dif'] > df['macd_dea'], 20, 0)

    return score


def calc_all_factors(df: pd.DataFrame) -> pd.DataFrame:
    """
    对单只股票计算所有因子

    Args:
        df: 单只股票的日K线数据，包含 [trade_date, open, high, low, close, volume]

    Returns:
        包含所有因子的DataFrame
    """
    if df.empty:
        return pd.DataFrame()

    # 确保按日期排序
    df = df.sort_values('trade_date').reset_index(drop=True)

    # 流水线式计算
    result = calc_ma(df)
    result = calc_macd(result)
    result = calc_rsi(result)
    result = calc_kdj(result)
    result = calc_boll(result)
    result = calc_atr(result)
    result = calc_volume_indicators(result)
    result = calc_breakout(result)
    result = calc_returns(result)

    # 趋势强度（依赖均线和MACD，放最后）
    result['trend_strength'] = calc_trend_strength(result)

    # 只保留因子列
    for col in FACTOR_COLUMNS:
        if col not in result.columns:
            result[col] = np.nan

    return result[FACTOR_COLUMNS]


def load_stock_data(
    conn,
    stock_code: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    min_rows: int = 120,
) -> pd.DataFrame:
    """
    从数据库加载单只股票的日K线

    优先不复权('0')贴近真实交易，其次前复权('3')，最后后复权('2')
    """
    conditions = [f"stock_code = '{stock_code}'"]

    if start_date:
        conditions.append(f"trade_date >= '{start_date}'")
    if end_date:
        conditions.append(f"trade_date <= '{end_date}'")

    where = " AND ".join(conditions)

    # 优先不复权（真实交易价格），其次前复权，最后后复权
    for adj in ['0', '3', '2']:
        sql = f"""
            SELECT trade_date, stock_code, open, high, low, close, volume, amount, pct_chg
            FROM stock_daily
            WHERE {where} AND adjust_flag = '{adj}'
            ORDER BY trade_date
        """
        df = pd.read_sql(sql, conn)
        if len(df) >= min_rows:
            return df

    # 如果各复权类型都不够，取记录最多的
    sql = f"""
        SELECT trade_date, stock_code, open, high, low, close, volume, amount, pct_chg
        FROM stock_daily
        WHERE {where}
        ORDER BY trade_date
    """
    return pd.read_sql(sql, conn)


def get_shanghai_stocks(conn) -> List[str]:
    """获取所有上海6开头股票代码"""
    sql = """
        SELECT DISTINCT stock_code
        FROM stock_daily
        WHERE stock_code LIKE 'sh.6%'
        ORDER BY stock_code
    """
    df = pd.read_sql(sql, conn)
    return df['stock_code'].tolist()


def incremental_update(conn, lookback_days: int = 120):
    """
    增量更新因子：重新计算最近N天的因子

    由于MA60需要60天前数据，加上安全余量取120天。
    对于最近交易日，更新所有上海股票的因子。
    """
    logger.info(f"增量因子更新: 回溯 {lookback_days} 天")

    # 获取最新交易日
    cursor = conn.cursor()
    cursor.execute("""
        SELECT MAX(trade_date) FROM stock_daily
        WHERE stock_code LIKE 'sh.6%'
    """)
    max_date = cursor.fetchone()[0]
    if not max_date:
        logger.error("无上海股票数据")
        return

    end_date = max_date
    start_date = end_date - timedelta(days=lookback_days)

    # 获取上海股票列表
    stocks = get_shanghai_stocks(conn)
    logger.info(f"上海股票总数: {len(stocks)}")

    total = 0
    for code in tqdm(stocks, desc="计算因子"):
        try:
            df = load_stock_data(conn, code, start_date=start_date, end_date=end_date)
            if len(df) < 20:
                continue

            factors = calc_all_factors(df)

            # 只写入最近5天的因子（保证覆盖最新）
            recent_factors = factors[factors['trade_date'] >= end_date - timedelta(days=5)]

            if not recent_factors.empty:
                _insert_factors(conn, recent_factors)
                total += len(recent_factors)

        except Exception as e:
            logger.warning(f"计算 {code} 因子失败: {e}")

    logger.info(f"增量更新完成: {len(stocks)}只股票, 写入{total}条因子")


def full_build(conn, batch_size: int = 100):
    """
    全量计算所有历史因子

    对每只上海股票，加载全部历史数据，计算因子，写入数据库。
    """
    logger.info("全量因子计算开始...")

    # 清空因子表
    cursor = conn.cursor()
    cursor.execute("DELETE FROM stock_daily_factor WHERE stock_code LIKE 'sh.6%'")
    conn.commit()

    stocks = get_shanghai_stocks(conn)
    logger.info(f"上海股票总数: {len(stocks)}")

    total_factors = 0

    for i, code in enumerate(tqdm(stocks, desc="全量计算")):
        try:
            df = load_stock_data(conn, code, min_rows=20)
            if len(df) < 20:
                continue

            factors = calc_all_factors(df)

            if not factors.empty:
                _insert_factors(conn, factors)
                total_factors += len(factors)

        except Exception as e:
            logger.warning(f"全量计算 {code} 失败: {e}")

    logger.info(f"全量计算完成: {len(stocks)}只股票, 写入{total_factors}条因子")


def _insert_factors(conn, df: pd.DataFrame):
    """批量写入因子数据 (REPLACE INTO 支持覆盖更新)"""
    if df.empty:
        return

    cursor = conn.cursor()

    columns_sql = [
        'trade_date', 'stock_code',
        'ma5', 'ma10', 'ma20', 'ma60',
        'macd_dif', 'macd_dea', 'macd_bar',
        'rsi6', 'rsi14', 'rsi24',
        'kdj_k', 'kdj_d', 'kdj_j',
        'boll_upper', 'boll_mid', 'boll_lower', 'boll_width',
        'atr14',
        'vol_ma5', 'vol_ma20', 'vol_ratio5', 'vol_ratio20',
        'high_20d', 'high_60d', 'is_break_20d', 'is_break_60d',
        'pct_chg_5d', 'pct_chg_10d', 'pct_chg_20d',
        'trend_strength',
        'created_at', 'updated_at'
    ]

    placeholders = ', '.join(['%s'] * len(columns_sql))
    sql = f"""
        REPLACE INTO stock_daily_factor ({', '.join(columns_sql)})
        VALUES ({placeholders})
    """

    now = pd.Timestamp.now()
    rows = []
    for _, row in df.iterrows():
        vals = [
            row.get('trade_date'),
            row.get('stock_code'),
            row.get('ma5'), row.get('ma10'), row.get('ma20'), row.get('ma60'),
            row.get('macd_dif'), row.get('macd_dea'), row.get('macd_bar'),
            row.get('rsi6'), row.get('rsi14'), row.get('rsi24'),
            row.get('kdj_k'), row.get('kdj_d'), row.get('kdj_j'),
            row.get('boll_upper'), row.get('boll_mid'), row.get('boll_lower'), row.get('boll_width'),
            row.get('atr14'),
            row.get('vol_ma5'), row.get('vol_ma20'), row.get('vol_ratio5'), row.get('vol_ratio20'),
            row.get('high_20d'), row.get('high_60d'), row.get('is_break_20d'), row.get('is_break_60d'),
            row.get('pct_chg_5d'), row.get('pct_chg_10d'), row.get('pct_chg_20d'),
            row.get('trend_strength'),
            now, now,
        ]
        # 转换numpy类型为Python原生类型
        clean_vals = []
        for v in vals:
            if v is None:
                clean_vals.append(None)
            elif isinstance(v, float) and np.isnan(v):
                clean_vals.append(None)
            elif isinstance(v, (np.floating,)):
                clean_vals.append(float(v))
            elif isinstance(v, (np.integer,)):
                clean_vals.append(int(v))
            elif isinstance(v, pd.Timestamp):
                clean_vals.append(v.to_pydatetime())
            else:
                clean_vals.append(v)
        rows.append(tuple(clean_vals))

    cursor.executemany(sql, rows)
    conn.commit()


def main():
    conn = get_raw_connection()
    try:
        # 默认增量更新
        incremental_update(conn, lookback_days=120)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
