"""
突破维度评分器

评估股票的突破信号强度。
使用因子：20日/60日突破、近期涨幅、涨停
"""
from .base_scorer import BaseScorer


class BreakoutScorer(BaseScorer):
    name = "breakout"

    def get_factor_columns(self) -> list:
        return [
            'is_break_20d',
            'is_break_60d',
            'pct_chg_5d',
            'pct_chg_10d',
        ]

    def get_factor_weights(self) -> dict:
        # 示例等权配置（原始权重已脱敏）
        return {
            'is_break_20d': 0.30,
            'is_break_60d': 0.30,
            'pct_chg_5d': 0.20,
            'pct_chg_10d': 0.20,
        }

    def get_direction(self) -> dict:
        return {
            'is_break_20d': 1,       # 突破好
            'is_break_60d': 1,       # 突破好
            'pct_chg_5d': 1,         # 正涨幅好（但会被风险维度控制极端值）
            'pct_chg_10d': 1,
        }
