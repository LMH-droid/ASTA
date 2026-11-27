"""
RSI 指标计算 (Wilder平滑法)
"""
import pandas as pd
import numpy as np


def calc_rsi(df: pd.DataFrame, periods: list = [6, 14, 24]) -> pd.DataFrame:
    """
    计算RSI

    使用Wilder平滑法（业界标准）：
    RSI = 100 - 100 / (1 + RS)
    RS  = EMA(涨幅, N) / EMA(跌幅, N)
    """
    result = df.copy()
    delta = result['close'].diff()

    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)

    for p in periods:
        avg_gain = gain.ewm(alpha=1/p, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1/p, adjust=False).mean()

        rs = avg_gain / avg_loss.replace(0, np.nan)
        result[f'rsi{p}'] = 100 - (100 / (1 + rs))

    return result
