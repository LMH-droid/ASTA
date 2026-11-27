"""
BOLL 布林带指标
"""
import pandas as pd
import numpy as np


def calc_boll(
    df: pd.DataFrame,
    period: int = 20,
    n_std: float = 2.0,
) -> pd.DataFrame:
    """
    计算布林带

    MID   = MA(close, period)
    STD   = rolling_std(close, period)
    UPPER = MID + n_std * STD
    LOWER = MID - n_std * STD
    WIDTH = (UPPER - LOWER) / MID * 100
    """
    result = df.copy()

    result['boll_mid'] = result['close'].rolling(window=period, min_periods=period).mean()
    std = result['close'].rolling(window=period, min_periods=period).std()

    result['boll_upper'] = result['boll_mid'] + n_std * std
    result['boll_lower'] = result['boll_mid'] - n_std * std
    result['boll_width'] = (result['boll_upper'] - result['boll_lower']) / result['boll_mid'] * 100

    return result
