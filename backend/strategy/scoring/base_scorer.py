"""
评分器基类

核心方法论：Cross-Sectional Percentile Ranking（截面百分位排名）

对每个交易日，所有上海股票在同一截面上进行百分位排名。
这保证了：
1. 每天都有评分（不存在"零推荐"问题）
2. 排名基于相对强弱，而非绝对阈值
3. 自适应市场环境变化
"""
import pandas as pd
import numpy as np
from abc import ABC, abstractmethod


class BaseScorer(ABC):
    """评分器基类"""

    name: str = "base"

    @abstractmethod
    def get_factor_columns(self) -> list:
        """返回该维度使用的因子列名列表"""
        pass

    @abstractmethod
    def get_factor_weights(self) -> dict:
        """返回因子权重 {factor_name: weight}"""
        pass

    @abstractmethod
    def get_direction(self) -> dict:
        """
        返回因子方向 {factor_name: 1 or -1}
        1 = 值越大越好（如趋势强度）
        -1 = 值越小越好（如风险指标）
        """
        pass

    def compute(self, df: pd.DataFrame) -> pd.Series:
        """
        计算该维度的百分位得分 (0-100)

        方法：
        1. 对每个原始因子计算截面百分位排名
        2. 按方向调整（正向/反向）
        3. 加权平均得到维度得分

        Args:
            df: 单日的截面数据（所有股票的因子）

        Returns:
            百分位得分 Series (index=stock_code, values=0-100)
        """
        if df.empty:
            return pd.Series()

        weights = self.get_factor_weights()
        directions = self.get_direction()
        scores = pd.DataFrame(index=df.index)

        for factor, weight in weights.items():
            if factor not in df.columns:
                continue

            values = df[factor].copy()

            # 处理NaN：设为中位数
            median_val = values.median()
            values = values.fillna(median_val)

            # 计算截面百分位排名 (0-100)
            # 使用 rank(pct=True) * 100
            pct_rank = values.rank(pct=True, method='average') * 100

            # 按方向调整
            direction = directions.get(factor, 1)
            if direction == -1:
                pct_rank = 100 - pct_rank

            scores[f'{factor}_pct'] = pct_rank * weight

        # 加权求和
        return scores.sum(axis=1)
