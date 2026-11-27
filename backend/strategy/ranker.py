import os
"""
每日排名生成器

功能：
1. 对指定日期范围的所有交易日进行评分
2. 批量写入 stock_score_daily 表
3. 输出每日TOP N 推荐
"""
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import date, timedelta
from typing import Optional, List
from tqdm import tqdm

from backend.database.connection import get_raw_connection
from backend.strategy.score_aggregator import ScoreAggregator
from backend.utils.logger import setup_logger

logger = setup_logger('ranker')


class Ranker:
    """排名生成器"""

    def __init__(self):
        self.aggregator = ScoreAggregator()

    def get_trading_dates(self, conn, start: date, end: date) -> List[date]:
        """获取日期范围内的交易日"""
        sql = """
            SELECT DISTINCT f.trade_date
            FROM factor_daily f
            WHERE f.trade_date BETWEEN %s AND %s
              AND f.stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'
            ORDER BY trade_date
        """
        df = pd.read_sql(sql, conn, params=(start, end))
        return [d.date() for d in pd.to_datetime(df['trade_date'])]

    def run_date_range(self, conn, start_date: date, end_date: date):
        """批量评分+写入"""
        trading_dates = self.get_trading_dates(conn, start_date, end_date)
        logger.info(f"交易日数: {len(trading_dates)}")

        total_records = 0

        for td in tqdm(trading_dates, desc="评分排名"):
            try:
                result = self.aggregator.score_date(conn, td)
                if not result.empty:
                    self._save_scores(conn, result)
                    total_records += len(result)
            except Exception as e:
                logger.warning(f"{td} 评分失败: {e}")

        logger.info(f"评分完成: {len(trading_dates)}天, 共{total_records}条记录")

    def run_latest(self, conn):
        """只跑最新交易日"""
        cursor = conn.cursor()
        cursor.execute("""
            SELECT MAX(f.trade_date) FROM factor_daily f
            WHERE f.stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'
        """)
        latest = cursor.fetchone()[0]
        if not latest:
            logger.error("无因子数据")
            return None

        logger.info(f"最新交易日: {latest}")
        result = self.aggregator.score_date(conn, latest)
        if not result.empty:
            self._save_scores(conn, result)
        return result

    def _save_scores(self, conn, df: pd.DataFrame):
        """批量写入评分"""
        if df.empty:
            return

        cursor = conn.cursor()
        sql = """
            REPLACE INTO stock_score_daily
                (trade_date, stock_code, trend_pct, breakout_pct, volume_pct,
                 strength_pct, risk_pct, composite_score, score_rank, signal_type)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        rows = []
        for _, row in df.iterrows():
            rows.append((
                row['trade_date'],
                row['stock_code'],
                float(row['trend_pct']) if pd.notna(row['trend_pct']) else None,
                float(row['breakout_pct']) if pd.notna(row['breakout_pct']) else None,
                float(row['volume_pct']) if pd.notna(row['volume_pct']) else None,
                float(row['strength_pct']) if pd.notna(row['strength_pct']) else None,
                float(row['risk_pct']) if pd.notna(row['risk_pct']) else None,
                float(row['composite_score']) if pd.notna(row['composite_score']) else None,
                int(row['score_rank']),
                row['signal_type'],
            ))

        cursor.executemany(sql, rows)
        conn.commit()

    def print_top_n(self, conn, trade_date: date, n: int = 20):
        """打印TOP N推荐"""
        result = self.aggregator.score_date(conn, trade_date)
        if result.empty:
            print(f"{trade_date} 无数据")
            return

        top = result.head(n)
        names = self.aggregator.get_stock_names(conn, top['stock_code'].tolist())

        print(f"\n{'='*80}")
        print(f"  ASTA 强势突破模型 — {trade_date} TOP {n} 推荐")
        print(f"{'='*80}")
        print(f"{'排名':<6}{'代码':<14}{'名称':<12}{'综合':<8}{'趋势':<8}{'突破':<8}{'量能':<8}{'强度':<8}{'风险':<8}{'信号'}")
        print(f"{'-'*80}")

        for _, row in top.iterrows():
            code = row['stock_code']
            name = names.get(code, '?')[:10]
            print(
                f"{int(row['score_rank']):<6}{code:<14}{name:<12}"
                f"{row['composite_score']:<8.1f}"
                f"{row['trend_pct']:<8.1f}{row['breakout_pct']:<8.1f}"
                f"{row['volume_pct']:<8.1f}{row['strength_pct']:<8.1f}"
                f"{row['risk_pct']:<8.1f}{row['signal_type']}"
            )

        print(f"{'='*80}\n")
        return top


def main():
    conn = get_raw_connection()
    try:
        ranker = Ranker()
        result = ranker.run_latest(conn)
        if result is not None and not result.empty:
            # 打印TOP 20
            cursor = conn.cursor()
            cursor.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
            latest = cursor.fetchone()[0]
            ranker.print_top_n(conn, latest, n=20)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
