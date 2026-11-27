"""
评分汇总器

对每个交易日，执行截面百分位排名：
1. 加载所有上海股票的因子数据
2. 计算衍生因子
3. 各维度独立评分（截面百分位）
4. 加权汇总 → 综合评分
5. 排名 → TOP N

设计要点：
- 采用截面百分位法而非绝对阈值，天然规避不同市场状态下的量纲漂移
- 每个维度独立 percentile 化后再加权，避免量纲大的因子主导结果
- 每天必定输出排名，不存在「零推荐」（空仓信号由上层策略层给出）

⚠️ 权重脱敏说明：
下方 DIMENSION_WEIGHTS 中的数值是**等权/近似等权的示例值**，
不是本项目实盘使用的原始权重。原始权重经过了多轮网格寻优与
样本外验证，属于策略核心资产，不在开源范围内。
如需复现研究流程，请用你自己的数据重新做寻优
（参考 backend/strategy/backtest_optimize.py 与 scripts/grid_search.py）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import date, timedelta
from typing import Optional, List, Tuple

from backend.database.connection import get_raw_connection
from backend.strategy.scoring.trend_scorer import TrendScorer
from backend.strategy.scoring.breakout_scorer import BreakoutScorer
from backend.strategy.scoring.volume_scorer import VolumeScorer
from backend.strategy.scoring.strength_scorer import StrengthScorer
from backend.strategy.scoring.risk_scorer import RiskScorer
from backend.utils.logger import setup_logger

logger = setup_logger('score_aggregator')

# 维度权重（示例值，非实盘原始权重；原始权重已脱敏，见文件头说明）
# 注意：这里的数值仅用于演示加权流程，等权即可跑通链路。
DIMENSION_WEIGHTS = {
    'trend': 1 / 7,
    'breakout': 1 / 7,
    'volume': 1 / 7,
    'strength': 1 / 7,
    'risk': 1 / 7,
    'north_flow': 1 / 7,
    'ml_prob': 1 / 7,
}

# ML模型(单例)
_ml_trainer = None


def get_ml_trainer():
    global _ml_trainer
    if _ml_trainer is None:
        from backend.model.ml_trainer import MLTrainer
        _ml_trainer = MLTrainer()
        if not _ml_trainer.load():
            logger.warning("ML模型未加载，使用纯量化评分")
            _ml_trainer = None
    return _ml_trainer


class ScoreAggregator:
    """评分汇总器"""

    def __init__(self):
        self.scorers = {
            'trend': TrendScorer(),
            'breakout': BreakoutScorer(),
            'volume': VolumeScorer(),
            'strength': StrengthScorer(),
            'risk': RiskScorer(),
        }

    def load_cross_section(self, conn, trade_date: date) -> pd.DataFrame:
        """加载某日的截面因子数据（SELECT * 确保ML模型有所有列）"""
        sql = """
            SELECT * FROM factor_daily
            WHERE trade_date = %s AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'
        """
        df = pd.read_sql(sql, conn, params=(trade_date,))

        if df.empty:
            logger.warning(f"{trade_date} 无因子数据")
            return df

        return df.set_index('stock_code')

    def score_date(self, conn, trade_date: date) -> pd.DataFrame:
        """
        对单个交易日进行评分

        Returns:
            DataFrame with columns: stock_code, trend_pct, breakout_pct,
            volume_pct, strength_pct, risk_pct, composite_score, score_rank, signal_type
        """
        df = self.load_cross_section(conn, trade_date)
        if df.empty:
            return pd.DataFrame()

        # 各维度独立评分
        dimension_scores = {}
        for dim_name, scorer in self.scorers.items():
            try:
                dim_scores = scorer.compute(df)
                dimension_scores[dim_name] = dim_scores
            except Exception as e:
                logger.warning(f"{trade_date} {dim_name} 评分失败: {e}")
                dimension_scores[dim_name] = pd.Series(0, index=df.index)

        # 构建结果
        result = pd.DataFrame(index=df.index)
        result.index.name = 'stock_code'

        for dim_name, scores in dimension_scores.items():
            result[f'{dim_name}_pct'] = scores

        # 北向资金维度
        try:
            north = self._load_north_flow_scores(conn, trade_date, df.index.tolist())
            result['north_flow_pct'] = north
        except Exception as e:
            result['north_flow_pct'] = 50

        # ML预测概率
        ml = get_ml_trainer()
        if ml and ml.model:
            try:
                ml_probs = ml.predict(df.reset_index())
                # 转为0-100百分位
                result['ml_prob'] = pd.Series(ml_probs * 100, index=df.index)
                result['ml_prob_pct'] = result['ml_prob'].rank(pct=True) * 100
            except Exception as e:
                logger.warning(f"ML预测失败: {e}")
                result['ml_prob'] = 50
                result['ml_prob_pct'] = 50
        else:
            result['ml_prob'] = 50
            result['ml_prob_pct'] = 50

        # 加权综合评分
        result['composite_score'] = sum(
            result[f'{dim}_pct'] * weight
            for dim, weight in DIMENSION_WEIGHTS.items()
        )

        # 排名（分数越高越好）
        result['score_rank'] = result['composite_score'].rank(
            ascending=False, method='min'
        ).astype(int)

        # 信号分类（基于百分位）
        result['signal_type'] = 'normal'
        top_10_pct = len(result) * 0.10
        top_25_pct = len(result) * 0.25

        result.loc[result['score_rank'] <= top_10_pct, 'signal_type'] = 'strong_break'
        result.loc[
            (result['score_rank'] > top_10_pct) & (result['score_rank'] <= top_25_pct),
            'signal_type'
        ] = 'trend_follow'

        result['trade_date'] = trade_date

        # 打散股票代码列表
        result = result.reset_index()

        # 重新排列
        cols = [
            'trade_date', 'stock_code',
            'trend_pct', 'breakout_pct', 'volume_pct', 'strength_pct', 'risk_pct',
            'composite_score', 'score_rank', 'signal_type'
        ]
        return result[cols].sort_values('score_rank')

    def _load_north_flow_scores(self, conn, trade_date: date, stock_codes: List[str]) -> pd.Series:
        """计算北向资金百分位得分"""
        if not stock_codes: return pd.Series()
        code_list = "','".join(stock_codes)
        sql = f"""
            SELECT stock_code,
                   hold_ratio,
                   change_ratio,
                   (change_ratio * 100 + hold_ratio * 5) AS north_score
            FROM north_flow
            WHERE trade_date = (
                SELECT MAX(trade_date) FROM north_flow
                WHERE trade_date <= %s
            )
            AND stock_code IN ('{code_list}')
        """
        df = pd.read_sql(sql, conn, params=(trade_date,))
        if df.empty: return pd.Series(50, index=stock_codes)
        df = df.set_index('stock_code')
        pct = df['north_score'].rank(pct=True) * 100
        return pct.reindex(stock_codes).fillna(50)

    def get_stock_names(self, conn, stock_codes: List[str]) -> dict:
        """获取股票名称映射"""
        if not stock_codes:
            return {}
        placeholders = ','.join(['%s'] * len(stock_codes))
        sql = f"""
            SELECT stock_code, stock_name
            FROM stock_basic
            WHERE stock_code IN ({placeholders})
        """
        df = pd.read_sql(sql, conn, params=tuple(stock_codes))
        if df.empty:
            return {}
        return dict(zip(df['stock_code'], df['stock_name']))


def main():
    """单日评分测试"""
    conn = get_raw_connection()
    try:
        agg = ScoreAggregator()

        # 获取最新交易日
        cursor = conn.cursor()
        cursor.execute("""
            SELECT MAX(trade_date) FROM stock_daily_factor
            WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'
        """)
        latest_date = cursor.fetchone()[0]

        if latest_date:
            logger.info(f"评分日期: {latest_date}")
            result = agg.score_date(conn, latest_date)
            logger.info(f"评分完成，共 {len(result)} 只股票")
            logger.info(f"\nTOP 20:\n{result.head(20).to_string()}")
        else:
            logger.error("无因子数据，请先运行因子计算")

    finally:
        conn.close()


if __name__ == '__main__':
    main()
