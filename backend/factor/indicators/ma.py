"""
均线计算
"""
import pandas as pd
import numpy as np


def calc_ma(df: pd.DataFrame, periods: list = [5, 10, 20, 60]) -> pd.DataFrame:
    """
    计算均线

    Args:
        df: 包含 'close' 列的DataFrame，按 trade_date 排序
        periods: 均线周期列表

    Returns:
        添加了 ma5, ma10, ma20, ma60 列的DataFrame
    """
    result = df.copy()
    for p in periods:
        result[f'ma{p}'] = result['close'].rolling(window=p, min_periods=p).mean()
    return result
