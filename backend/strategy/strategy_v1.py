"""
ASTA Strategy V1 — 强势突破选股策略

流程:
1. 加载当日因子截面数据
2. 过滤垃圾股 (ST/新股/停牌/低价)
3. 五维百分位评分
4. TOP N 输出观察池（含推荐理由）
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import date, timedelta
from typing import Optional, List, Dict

from backend.database.connection import get_raw_connection
from backend.strategy.score_aggregator import ScoreAggregator, DIMENSION_WEIGHTS
from backend.utils.logger import setup_logger

logger = setup_logger('strategy_v1')


class StrategyV1:
    """强势突破选股策略 V1"""

    def __init__(self):
        self.aggregator = ScoreAggregator()

    # ===== 过滤规则 =====

    def get_filters(self, conn, trade_date: date) -> pd.DataFrame:
        """获取当日上海股票及其过滤状态"""
        sql = """
            SELECT
                f.stock_code,
                b.stock_name,
                b.is_st,
                b.ipo_date,
                f.is_limit_up,
                f.is_limit_down,
                f.vol_ratio5,
                f.vol_ratio20,
                f.turnover_rate,
                f.trend_strength,
                f.momentum_score,
                f.volatility_20d,
                f.max_drawdown_20d,
                f.consecutive_up
            FROM factor_daily f
            LEFT JOIN stock_basic b ON f.stock_code = b.stock_code
            WHERE f.trade_date = %s AND f.stock_code LIKE 'sh.6%%'
        """
        return pd.read_sql(sql, conn, params=(trade_date,))

    def apply_filters(self, df: pd.DataFrame, trade_date: date) -> pd.DataFrame:
        """
        应用垃圾股过滤器

        返回: (passed_df, filtered_out_reasons)
        """
        result = df.copy()
        total = len(result)
        filter_log = {}

        # 1. ST股票
        st_mask = result['is_st'] > 0
        filter_log['ST股票'] = st_mask.sum()
        result = result[~st_mask]

        # 2. 新股(上市<60交易日)
        if 'ipo_date' in result.columns:
            ipo_mask = result['ipo_date'].notna() & (
                result['ipo_date'].apply(
                    lambda d: (trade_date - d).days < 60 if d and pd.notna(d) else False
                )
            )
            filter_log['新股(<60天)'] = ipo_mask.sum()
            result = result[~ipo_mask]

        # 3. 跌停
        limit_down_mask = result['is_limit_down'] == 1
        filter_log['跌停'] = limit_down_mask.sum()
        result = result[~limit_down_mask]

        logger.info(f"过滤: {total} -> {len(result)} "
                     f"(ST:{filter_log.get('ST股票',0)} "
                     f"新股:{filter_log.get('新股(<60天)',0)} "
                     f"跌停:{filter_log.get('跌停',0)})")

        return result

    # ===== 推荐理由生成 =====

    def generate_reasons(self, row: pd.Series, dimension_scores: Dict[str, float]) -> List[str]:
        """根据因子数据生成推荐理由"""
        reasons = []

        # 趋势
        if row.get('trend_strength', 0) >= 80:
            reasons.append(f"强趋势(趋势分{dimension_scores.get('trend',0):.0f})")
        elif row.get('ma_alignment', 0) == 1:
            reasons.append("多头排列")

        # 突破
        breaks = []
        if row.get('is_break_250d', 0) == 1:
            breaks.append("年度新高")
        elif row.get('is_break_120d', 0) == 1:
            breaks.append("半年新高")
        elif row.get('is_break_60d', 0) == 1:
            breaks.append("60日新高")
        elif row.get('is_break_20d', 0) == 1:
            breaks.append("20日新高")

        if row.get('break_20d_days', 0) >= 3:
            breaks.append(f"连续突破{int(row['break_20d_days'])}天")

        if breaks:
            reasons.append(' | '.join(breaks))
        elif row.get('dist_high20', -100) > -3:
            reasons.append(f"逼近20日高点(距{row['dist_high20']:.1f}%)")

        # 量能
        if row.get('vol_break_20d', 0) == 1:
            reasons.append("放量突破")
        elif row.get('vol_ratio5', 0) >= 2:
            reasons.append("成交放量2倍+")
        elif row.get('vol_ratio5', 0) >= 1.5:
            reasons.append("温和放量")

        # 强度
        rsi = row.get('rsi6', 50)
        if 60 <= rsi <= 80:
            reasons.append(f"强势RSI({rsi:.0f})")
        elif rsi > 80:
            reasons.append(f"超强RSI({rsi:.0f})")

        # 动量
        mom = row.get('momentum_score', 0)
        if mom >= 70:
            reasons.append(f"强动量({mom:.0f})")

        if row.get('consecutive_up', 0) >= 3:
            reasons.append(f"连涨{int(row['consecutive_up'])}日")

        # 如果没有突出理由
        if not reasons:
            reasons.append("综合评分领先")

        return reasons[:4]  # 最多4条理由

    # ===== 主流程 =====

    def run(self, conn, trade_date: date, top_n: int = 20) -> pd.DataFrame:
        """
        运行选股策略

        Returns:
            DataFrame with columns: rank, stock_code, stock_name, score,
            trend, breakout, volume, strength, risk, signal, reasons
        """
        logger.info(f"Strategy V1 run: {trade_date}")

        # 1. 获取基础过滤信息
        filter_df = self.apply_filters(
            self.get_filters(conn, trade_date), trade_date
        )
        valid_codes = set(filter_df['stock_code'].tolist())

        # 2. 评分
        score_df = self.aggregator.score_date(conn, trade_date)
        if score_df.empty:
            logger.warning(f"{trade_date} 无评分数据")
            return pd.DataFrame()

        # 3. 只保留通过过滤的股票
        score_df = score_df[score_df['stock_code'].isin(valid_codes)]

        # 4. 按综合评分排序，取TOP N
        result = score_df.nlargest(top_n, 'composite_score').copy()
        result['score_rank'] = range(1, len(result) + 1)

        # 5. 添加名称
        names = dict(zip(filter_df['stock_code'], filter_df['stock_name']))
        result['stock_name'] = result['stock_code'].map(names).fillna('?')

        # 6. 生成推荐理由
        # 合并因子数据
        factor_cols = ['stock_code', 'trend_strength', 'ma_alignment',
                       'is_break_20d', 'is_break_60d', 'is_break_120d', 'is_break_250d',
                       'break_20d_days', 'dist_high20',
                       'vol_ratio5', 'vol_break_20d',
                       'rsi6', 'momentum_score', 'consecutive_up']
        available_cols = [c for c in factor_cols if c in filter_df.columns]
        factor_map = filter_df[available_cols].set_index('stock_code')

        reasons_list = []
        for _, row in result.iterrows():
            code = row['stock_code']
            dim_scores = {
                'trend': row.get('trend_pct', 0),
                'breakout': row.get('breakout_pct', 0),
                'volume': row.get('volume_pct', 0),
                'strength': row.get('strength_pct', 0),
                'risk': row.get('risk_pct', 0),
            }
            if code in factor_map.index:
                reasons_list.append(self.generate_reasons(factor_map.loc[code], dim_scores))
            else:
                reasons_list.append(['综合评分领先'])

        result['reasons'] = ['; '.join(r) for r in reasons_list]

        return result

    def print_observation_pool(self, result: pd.DataFrame):
        """打印观察池"""
        if result.empty:
            print("无推荐股票")
            return

        print(f"\n{'='*90}")
        print(f"  ASTA V1 强势突破观察池 — {result.iloc[0].get('trade_date', '')} TOP {len(result)}")
        print(f"{'='*90}")
        print(f"{'排名':<5}{'代码':<14}{'名称':<10}{'综合':<7}{'趋势':<6}{'突破':<6}{'量能':<6}{'强度':<6}{'风险':<6} 推荐理由")
        print(f"{'-'*90}")

        for _, r in result.iterrows():
            print(
                f"{r['score_rank']:<5}{r['stock_code']:<14}{str(r['stock_name'])[:8]:<10}"
                f"{r['composite_score']:<7.1f}"
                f"{r['trend_pct']:<6.0f}{r['breakout_pct']:<6.0f}"
                f"{r['volume_pct']:<6.0f}{r['strength_pct']:<6.0f}{r['risk_pct']:<6.0f}"
                f" {r.get('reasons','')}"
            )

        print(f"{'='*90}\n")


def main():
    conn = get_raw_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%'")
        dt = cursor.fetchone()[0]

        s = StrategyV1()
        result = s.run(conn, dt, top_n=20)
        s.print_observation_pool(result)

    finally:
        conn.close()


if __name__ == '__main__':
    main()
