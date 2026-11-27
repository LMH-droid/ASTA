"""
突破检测
"""
import pandas as pd
import numpy as np


def calc_breakout(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算突破指标

    high_20d: 前20日最高价（不含当日）
    high_60d: 前60日最高价（不含当日）
    is_break_20d: 收盘突破20日高点
    is_break_60d: 收盘突破60日高点
    """
    result = df.copy()

    # 滚动窗口计算历史最高价（不含当日，用shift）
    result['high_20d'] = (
        result['high'].shift(1)
        .rolling(window=20, min_periods=20).max()
    )
    result['high_60d'] = (
        result['high'].shift(1)
        .rolling(window=60, min_periods=60).max()
    )

    # 突破判断
    result['is_break_20d'] = (
        (result['close'] > result['high_20d']) &
        result['high_20d'].notna()
    ).astype(int)

    result['is_break_60d'] = (
        (result['close'] > result['high_60d']) &
        result['high_60d'].notna()
    ).astype(int)

    return result
