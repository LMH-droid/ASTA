"""
市场强度维度评分器

评估股票的短期动能和相对强弱。
使用因子：RSI短周期、MACD金叉、KDJ状态、BOLL位置
"""
from .base_scorer import BaseScorer


class StrengthScorer(BaseScorer):
    name = "strength"

    def get_factor_columns(self) -> list:
        return [
            'rsi6',
            'macd_bar',
            'boll_position',   # 衍生：价格在BOLL中的位置
            'kdj_j',
        ]

    def get_factor_weights(self) -> dict:
        # 示例等权配置（原始权重已脱敏）
        return {
            'rsi6': 0.20,
            'macd_bar': 0.20,
            'boll_pct_b': 0.20,
            'pct_chg_5d': 0.20,
            'kdj_j': 0.20,
        }

    def get_direction(self) -> dict:
        return {
            'rsi6': 1,
            'macd_bar': 1,
            'boll_pct_b': 1,
            'pct_chg_5d': 1,
            'kdj_j': 1,
        }
