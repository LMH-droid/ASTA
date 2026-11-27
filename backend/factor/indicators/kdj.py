"""
KDJ 指标计算
"""
import pandas as pd
import numpy as np


def calc_kdj(df: pd.DataFrame, n: int = 9) -> pd.DataFrame:
    """
    计算KDJ

    RSV = (close - LOWn) / (HIGHn - LOWn) * 100
    K   = 2/3 * K_prev + 1/3 * RSV
    D   = 2/3 * D_prev + 1/3 * K
    J   = 3 * K - 2 * D
    """
    result = df.copy()

    low_n = result['low'].rolling(window=n, min_periods=n).min()
    high_n = result['high'].rolling(window=n, min_periods=n).max()

    # 避免除零
    denominator = high_n - low_n
    rsv = np.where(
        denominator > 0,
        (result['close'] - low_n) / denominator * 100,
        50  # 如果 high=low 则RSV取中值
    )
    result['rsv'] = rsv

    # 递归计算 K, D
    k_values = np.full(len(result), 50.0)
    d_values = np.full(len(result), 50.0)

    for i in range(n, len(result)):
        if not np.isnan(rsv[i]):
            k_values[i] = 2/3 * k_values[i-1] + 1/3 * rsv[i]
            d_values[i] = 2/3 * d_values[i-1] + 1/3 * k_values[i]

    result['kdj_k'] = k_values
    result['kdj_d'] = d_values
    result['kdj_j'] = 3 * k_values - 2 * d_values

    result.drop('rsv', axis=1, inplace=True)
    return result
