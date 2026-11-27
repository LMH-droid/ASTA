"""
MACD 指标计算
"""
import pandas as pd
import numpy as np


def calc_macd(
    df: pd.DataFrame,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """
    计算MACD

    DIF = EMA(fast) - EMA(slow)
    DEA = EMA(DIF, signal)
    BAR = 2 * (DIF - DEA)
    """
    result = df.copy()

    ema_fast = result['close'].ewm(span=fast, adjust=False).mean()
    ema_slow = result['close'].ewm(span=slow, adjust=False).mean()

    result['macd_dif'] = ema_fast - ema_slow
    result['macd_dea'] = result['macd_dif'].ewm(span=signal, adjust=False).mean()
    result['macd_bar'] = 2 * (result['macd_dif'] - result['macd_dea'])

    return result
