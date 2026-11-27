"""
多日涨跌幅
"""
import pandas as pd
import numpy as np


def calc_returns(df: pd.DataFrame, periods: list = [5, 10, 20]) -> pd.DataFrame:
    """
    计算多日累计涨跌幅

    pct_chg_5d  = (close - close_5d_ago) / close_5d_ago * 100
    """
    result = df.copy()

    for p in periods:
        result[f'pct_chg_{p}d'] = (
            (result['close'] - result['close'].shift(p))
            / result['close'].shift(p).replace(0, np.nan)
            * 100
        )

    return result
