"""
成交量维度评分器

评估股票的量能特征。
放量突破是短线强势的重要信号。
"""
from .base_scorer import BaseScorer


class VolumeScorer(BaseScorer):
    name = "volume"

    def get_factor_columns(self) -> list:
        return [
            'vol_ratio5',
            'vol_ratio20',
        ]

    def get_factor_weights(self) -> dict:
        # 示例等权配置（原始权重已脱敏）
        return {
            'vol_ratio5': 0.50,
            'vol_ratio20': 0.50,
        }

    def get_direction(self) -> dict:
        return {
            'vol_ratio5': 1,         # 放量好
            'vol_ratio20': 1,        # 放量好
        }
