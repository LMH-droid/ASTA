"""
趋势维度评分器

评估股票的趋势强度和方向。
使用因子：均线位置、趋势强度、MACD状态
"""
from .base_scorer import BaseScorer


class TrendScorer(BaseScorer):
    name = "trend"

    def get_factor_columns(self) -> list:
        return [
            'trend_strength',
            'rsi24',
            'close_vs_ma60',    # 衍生因子
            'ma20_slope',       # 衍生因子
        ]

    def get_factor_weights(self) -> dict:
        # 示例等权配置（原始权重已脱敏）
        return {
            'trend_strength': 0.25,
            'ma_alignment': 0.20,
            'ma20_dist': 0.15,
            'ma60_dist': 0.15,
            'ma20_slope': 0.15,
            'rsi24': 0.10,
        }

    def get_direction(self) -> dict:
        return {
            'trend_strength': 1,
            'ma_alignment': 1,
            'ma20_dist': 1,
            'ma60_dist': 1,
            'ma20_slope': 1,
            'rsi24': 1,
        }
