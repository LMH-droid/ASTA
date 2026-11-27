"""
ASTA 历史回测系统

模拟策略:
- 每天买入评分TOP N股票
- 持有K个交易日
- 不复权价格成交（贴近真实交易）

输出指标:
- 总收益 / 年化收益
- 胜率 / 平均盈亏
- 最大回撤
- 夏普比率 / 盈亏比
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import date, timedelta
from typing import Optional, List, Dict, Tuple
from tqdm import tqdm

from backend.database.connection import get_raw_connection
from backend.strategy.strategy_v1 import StrategyV1
from backend.utils.logger import setup_logger

logger = setup_logger('backtest')


class BacktestEngine:
    """历史回测引擎"""

    def __init__(
        self,
        top_n: int = 10,
        hold_days: int = 5,
        max_positions: int = 10,
        commission: float = 0.0003,  # 万三手续费
        slippage: float = 0.001,      # 千一滑点
    ):
        self.top_n = top_n
        self.hold_days = hold_days
        self.max_positions = max_positions
        self.commission = commission
        self.slippage = slippage
        self.strategy = StrategyV1()

    def get_trading_dates(self, conn, start: date, end: date) -> List[date]:
        """获取有因子数据的交易日"""
        sql = """
            SELECT DISTINCT trade_date FROM factor_daily
            WHERE trade_date BETWEEN %s AND %s
              AND stock_code LIKE 'sh.6%%'
            ORDER BY trade_date
        """
        df = pd.read_sql(sql, conn, params=(start, end))
        return sorted(pd.to_datetime(df['trade_date']).dt.date.tolist())

    def get_next_day_prices(self, conn, stock_codes: List[str], trade_date: date) -> pd.DataFrame:
        """
        获取次日开盘价（用于买入）和N日后收盘价（用于卖出）

        返回 DataFrame: stock_code, buy_price, sell_price, sell_date
        """
        if not stock_codes:
            return pd.DataFrame()

        # 找到下一个交易日
        cursor = conn.cursor()
        cursor.execute("""
            SELECT MIN(trade_date) FROM trade_calendar
            WHERE trade_date > %s AND is_open = 1
        """, (trade_date,))
        next_day = cursor.fetchone()[0]

        # 找到hold_days后的交易日
        cursor.execute("""
            SELECT trade_date FROM trade_calendar
            WHERE trade_date > %s AND is_open = 1
            ORDER BY trade_date
            LIMIT %s
        """, (trade_date, self.hold_days))
        sell_dates = [r[0] for r in cursor.fetchall()]
        sell_date = sell_dates[-1] if sell_dates else None

        if not next_day or not sell_date:
            return pd.DataFrame()

        # 获取价格：优先不复权(0)，其次前复权(3)，最后后复权(2)
        code_list = "','".join(stock_codes)

        for adj in ['0', '3', '2']:
            sql_buy = f"""
                SELECT stock_code, open as buy_price
                FROM stock_daily
                WHERE trade_date = %s
                  AND stock_code IN ('{code_list}')
                  AND adjust_flag = '{adj}'
            """
            buy_df = pd.read_sql(sql_buy, conn, params=(next_day,))

            sql_sell = f"""
                SELECT stock_code, close as sell_price
                FROM stock_daily
                WHERE trade_date = %s
                  AND stock_code IN ('{code_list}')
                  AND adjust_flag = '{adj}'
            """
            sell_df = pd.read_sql(sql_sell, conn, params=(sell_date,))

            if not buy_df.empty and not sell_df.empty:
                break

        if buy_df.empty or sell_df.empty:
            return pd.DataFrame()

        result = buy_df.merge(sell_df, on='stock_code', how='inner')
        result['sell_date'] = sell_date
        result['buy_date'] = next_day

        return result

    def run_single_day(
        self, conn, trade_date: date
    ) -> List[Dict]:
        """
        模拟单日交易:
        1. 获取当日TOP N推荐
        2. 次日开盘买入
        3. 持有hold_days天后收盘卖出
        4. 计算每笔交易盈亏
        """
        # 获取推荐
        try:
            picks = self.strategy.run(conn, trade_date, top_n=self.top_n)
        except Exception as e:
            logger.warning(f"{trade_date} 策略运行失败: {e}")
            return []

        if picks.empty:
            return []

        stock_codes = picks['stock_code'].tolist()

        # 获取实际成交价格
        prices = self.get_next_day_prices(conn, stock_codes, trade_date)
        if prices.empty:
            return []

        # 合并评分和价格
        trades = picks.merge(prices, on='stock_code', how='inner')

        results = []
        for _, t in trades.iterrows():
            buy = float(t['buy_price'])
            sell = float(t['sell_price'])

            if buy <= 0 or sell <= 0:
                continue

            # 扣除成本
            cost = buy * (1 + self.commission + self.slippage)
            revenue = sell * (1 - self.commission)

            pnl = revenue - cost
            pnl_pct = pnl / cost * 100

            results.append({
                'signal_date': trade_date,
                'buy_date': t['buy_date'],
                'sell_date': t['sell_date'],
                'stock_code': t['stock_code'],
                'stock_name': t.get('stock_name', '?'),
                'buy_price': buy,
                'sell_price': sell,
                'pnl': pnl,
                'pnl_pct': pnl_pct,
                'score': t['composite_score'],
                'is_win': pnl > 0,
            })

        return results

    def run(
        self,
        conn,
        start_date: date,
        end_date: date,
    ) -> Tuple[pd.DataFrame, Dict]:
        """
        运行回测

        Returns:
            (trades_df, metrics_dict)
        """
        trading_dates = self.get_trading_dates(conn, start_date, end_date)
        logger.info(f"回测: {start_date} ~ {end_date}, {len(trading_dates)} 个交易日")
        logger.info(f"参数: TOP{self.top_n}, 持有{self.hold_days}天")

        if len(trading_dates) < self.hold_days + 5:
            logger.error("交易天数不足")
            return pd.DataFrame(), {}

        # 逐日模拟
        all_trades = []
        for td in tqdm(trading_dates[:-self.hold_days], desc="回测中"):
            trades = self.run_single_day(conn, td)
            all_trades.extend(trades)

        if not all_trades:
            logger.warning("无交易记录")
            return pd.DataFrame(), {}

        trades_df = pd.DataFrame(all_trades)

        # 计算指标
        metrics = self.calculate_metrics(trades_df)

        return trades_df, metrics

    def calculate_metrics(self, trades: pd.DataFrame) -> Dict:
        """计算回测指标"""
        if trades.empty:
            return {}

        wins = trades[trades['is_win']]
        losses = trades[~trades['is_win']]

        n_trades = len(trades)
        n_wins = len(wins)
        n_losses = len(losses)

        win_rate = n_wins / n_trades * 100 if n_trades > 0 else 0

        avg_win = wins['pnl_pct'].mean() if n_wins > 0 else 0
        avg_loss = losses['pnl_pct'].mean() if n_losses > 0 else 0
        avg_return = trades['pnl_pct'].mean()

        # 盈亏比
        profit_factor = abs(avg_win / avg_loss) if avg_loss != 0 and n_wins > 0 else 0

        # 最大单笔盈利/亏损
        max_win = trades['pnl_pct'].max()
        max_loss = trades['pnl_pct'].min()

        # 每日收益(10只等权分配，日收益=平均), 复利计算
        daily_pnl = trades.groupby('sell_date')['pnl_pct'].mean().sort_index()
        cumulative = (1 + daily_pnl / 100).cumprod()
        total_return = (cumulative.iloc[-1] - 1) * 100 if len(cumulative) > 0 else 0

        # 最大回撤(%)
        peak = cumulative.cummax()
        drawdown = (cumulative - peak) / peak * 100
        max_drawdown = drawdown.min()

        # 年化收益
        if len(daily_pnl) > 0:
            days_span = (daily_pnl.index[-1] - daily_pnl.index[0]).days
            if days_span > 0:
                annual_return = (cumulative.iloc[-1] ** (252 / days_span) - 1) * 100
            else:
                annual_return = 0
        else:
            annual_return = 0

        # 夏普比率
        daily_returns = daily_pnl / 100  # 转为小数
        sharpe = daily_returns.mean() / daily_returns.std() * np.sqrt(252) if daily_returns.std() > 0 else 0

        # 卡尔玛比率
        calmar = abs(annual_return / max_drawdown) if max_drawdown != 0 else 0

        metrics = {
            '总交易次数': n_trades,
            '盈利次数': n_wins,
            '亏损次数': n_losses,
            '胜率(%)': round(win_rate, 2),
            '平均收益(%)': round(avg_return, 2),
            '平均盈利(%)': round(avg_win, 2),
            '平均亏损(%)': round(avg_loss, 2),
            '盈亏比': round(profit_factor, 2),
            '最大单笔盈利(%)': round(max_win, 2),
            '最大单笔亏损(%)': round(max_loss, 2),
            '累计收益(%)': round(total_return, 2),
            '年化收益(%)': round(annual_return, 2),
            '最大回撤(%)': round(max_drawdown, 2),
            '夏普比率': round(sharpe, 3),
            '卡尔玛比率': round(calmar, 3),
        }

        return metrics

    def print_report(self, trades: pd.DataFrame, metrics: Dict):
        """打印回测报告"""
        print(f"\n{'='*60}")
        print(f"  ASTA V1 回测报告")
        print(f"{'='*60}")

        if not metrics:
            print("  无交易数据")
            return

        print(f"\n  --- 交易概况 ---")
        print(f"  总交易次数:    {metrics['总交易次数']}")
        print(f"  盈利次数:      {metrics['盈利次数']}")
        print(f"  亏损次数:      {metrics['亏损次数']}")
        print(f"  胜率:          {metrics['胜率(%)']}%")
        print(f"  盈亏比:        {metrics['盈亏比']}")

        print(f"\n  --- 收益指标 ---")
        print(f"  平均收益:      {metrics['平均收益(%)']}%")
        print(f"  平均盈利:      {metrics['平均盈利(%)']}%")
        print(f"  平均亏损:      {metrics['平均亏损(%)']}%")
        print(f"  累计收益:      {metrics['累计收益(%)']}%")
        print(f"  年化收益:      {metrics['年化收益(%)']}%")
        print(f"  最大单笔盈利:  {metrics['最大单笔盈利(%)']}%")
        print(f"  最大单笔亏损:  {metrics['最大单笔亏损(%)']}%")

        print(f"\n  --- 风险指标 ---")
        print(f"  最大回撤:      {metrics['最大回撤(%)']}%")
        print(f"  夏普比率:      {metrics['夏普比率']}")
        print(f"  卡尔玛比率:    {metrics['卡尔玛比率']}")

        # 评价
        print(f"\n  --- 模型评价 ---")
        wr = metrics['胜率(%)']
        if wr >= 55:
            print(f"  ✅ 胜率 {wr}% >= 55% — 可继续优化")
        elif wr >= 45:
            print(f"  ⚠️ 胜率 {wr}% 在45-55%之间 — 接近随机，需调整")
        else:
            print(f"  ❌ 胜率 {wr}% < 45% — 需重新设计策略")

        if metrics['夏普比率'] >= 1.0:
            print(f"  ✅ 夏普 {metrics['夏普比率']} >= 1.0 — 风险调整收益良好")
        elif metrics['夏普比率'] >= 0.5:
            print(f"  ⚠️ 夏普 {metrics['夏普比率']} 一般")
        else:
            print(f"  ❌ 夏普 {metrics['夏普比率']} 偏低")

        print(f"{'='*60}\n")


def main():
    conn = get_raw_connection()
    try:
        engine = BacktestEngine(top_n=10, hold_days=5)

        # 用可用数据范围回测
        cursor = conn.cursor()
        cursor.execute("SELECT MIN(trade_date), MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%'")
        min_dt, max_dt = cursor.fetchone()

        # 回测最近可用的数据
        end = max_dt - timedelta(days=10)  # 留出卖出日期空间
        start = end - timedelta(days=30)   # 先测一个月

        logger.info(f"回测范围: {start} ~ {end}")
        trades, metrics = engine.run(conn, start, end)
        engine.print_report(trades, metrics)

    finally:
        conn.close()


if __name__ == '__main__':
    main()
