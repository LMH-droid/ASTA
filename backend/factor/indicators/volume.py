"""
成交量指标
"""
import pandas as pd
import numpy as np


def calc_volume_indicators(
    df: pd.DataFrame,
    ma_periods: list = [5, 20],
) -> pd.DataFrame:
    """
    计算成交量相关指标

    vol_ma5, vol_ma20: 均量
    vol_ratio5, vol_ratio20: 量比
    """
    result = df.copy()

    for p in ma_periods:
        result[f'vol_ma{p}'] = result['volume'].rolling(window=p, min_periods=p).mean()
        result[f'vol_ratio{p}'] = result['volume'] / result[f'vol_ma{p}'].replace(0, np.nan)

    return result
