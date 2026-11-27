"""
ATR 平均真实波幅
"""
import pandas as pd
import numpy as np


def calc_atr(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    计算ATR

    TR = MAX(high-low, abs(high-prev_close), abs(low-prev_close))
    ATR = EMA(TR, period)  (Wilder平滑)
    """
    result = df.copy()

    prev_close = result['close'].shift(1)

    tr1 = result['high'] - result['low']
    tr2 = abs(result['high'] - prev_close)
    tr3 = abs(result['low'] - prev_close)

    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # Wilder平滑 (alpha = 1/period)
    result['atr14'] = tr.ewm(alpha=1/period, adjust=False).mean()

    return result
