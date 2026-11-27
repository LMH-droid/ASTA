"""
风险维度评分器

评估股票的风险水平。得分越高=风险越低（与其余维度统一方向）。
使用因子：超买程度、涨幅极端性、波动率
"""
import pandas as pd
from .base_scorer import BaseScorer


class RiskScorer(BaseScorer):
    name = "risk"

    def get_factor_columns(self) -> list:
        return [
            'rsi14',           # 超买检测
            'pct_chg_5d',      # 短期涨幅极端性
            'pct_chg_20d',     # 中期涨幅极端性
            'atr14_pct',       # 波动率（相对于价格）
            'vol_ratio5',      # 放量极端性
        ]

    def get_factor_weights(self) -> dict:
        # 示例等权配置（原始权重已脱敏）
        return {
            'rsi_risk': 0.20,
            'pct_5d_risk': 0.20,
            'pct_20d_risk': 0.20,
            'atr_risk': 0.15,
            'dd_risk': 0.15,
            'vol_risk': 0.10,
        }

    def get_direction(self) -> dict:
        return {
            'rsi_risk': -1,
            'pct_5d_risk': -1,
            'pct_20d_risk': -1,
            'atr_risk': -1,
            'dd_risk': -1,
            'vol_risk': -1,
        }

    def compute(self, df: pd.DataFrame) -> pd.Series:
        """风险评分：因子值越大=风险越高"""
        if df.empty:
            return pd.Series()

        risk_factors = df.copy()

        # 直接使用factor_daily中的风险因子
        risk_factors['rsi_risk'] = risk_factors['rsi14'].clip(50, 100) - 50
        risk_factors['pct_5d_risk'] = risk_factors['pct_chg_5d'].abs()
        risk_factors['pct_20d_risk'] = risk_factors['pct_chg_20d'].abs()
        risk_factors['atr_risk'] = risk_factors['atr_pct'].fillna(0)  # atr_pct already computed
        risk_factors['dd_risk'] = risk_factors['max_drawdown_20d'].abs()
        risk_factors['vol_risk'] = risk_factors['volatility_20d'].fillna(0)

        return super().compute(risk_factors)
