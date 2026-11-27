"""
ASTA Phase 7 — 个人交易学习系统

功能:
1. 交易日志: 记录每笔买卖决策
2. 系统推荐vs实际决策对比
3. 个人交易模式分析
4. 学习报告: 你的优势/弱点/最佳模式

存储: SQLite (本地文件，不依赖MySQL)
"""
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sqlite3
import os
import pandas as pd
import numpy as np
from datetime import date, datetime, timedelta
from typing import Optional, List, Dict

from backend.utils.logger import setup_logger

logger = setup_logger('trade_journal')

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'output', 'trade_journal.db')


class TradeJournal:
    """个人交易日志"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or DB_PATH
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _init_db(self):
        """初始化SQLite数据库"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_recommendations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rec_date DATE NOT NULL,
                    stock_code TEXT NOT NULL,
                    stock_name TEXT,
                    composite_score REAL,
                    score_rank INTEGER,
                    signal_type TEXT,
                    buy_price REAL,
                    target_price REAL,
                    stop_loss REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rec_id INTEGER REFERENCES system_recommendations(id),
                    stock_code TEXT NOT NULL,
                    trade_type TEXT NOT NULL,  -- buy / sell
                    trade_date DATE NOT NULL,
                    price REAL NOT NULL,
                    shares INTEGER DEFAULT 0,
                    reason TEXT,
                    followed_rec INTEGER DEFAULT 0,  -- 是否按系统建议操作
                    pnl REAL,  -- 平仓后填写盈亏
                    pnl_pct REAL,
                    hold_days INTEGER,
                    outcome_note TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_type TEXT NOT NULL,  -- max_position / max_loss / preferred_holding
                    rule_value TEXT NOT NULL,
                    is_active INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS learning_insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    insight_date DATE NOT NULL,
                    category TEXT NOT NULL,  -- strength / weakness / pattern
                    insight TEXT NOT NULL,
                    confidence REAL,  -- 0-1
                    data_points INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()

    # ===== 记录 =====

    def log_recommendation(self, rec_date: date, stock_code: str,
                           stock_name: str = '', composite_score: float = 0,
                           score_rank: int = 0, signal_type: str = '',
                           buy_price: float = 0, target_price: float = 0,
                           stop_loss: float = 0) -> int:
        """记录系统推荐"""
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute("""
                INSERT INTO system_recommendations
                    (rec_date, stock_code, stock_name, composite_score,
                     score_rank, signal_type, buy_price, target_price, stop_loss)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, (rec_date, stock_code, stock_name, composite_score,
                  score_rank, signal_type, buy_price, target_price, stop_loss))
            conn.commit()
            return cur.lastrowid

    def log_trade(self, stock_code: str, trade_type: str, trade_date: date,
                  price: float, shares: int = 0, reason: str = '',
                  rec_id: int = None, followed_rec: int = 0) -> int:
        """记录交易操作"""
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute("""
                INSERT INTO user_trades
                    (rec_id, stock_code, trade_type, trade_date, price,
                     shares, reason, followed_rec)
                VALUES (?,?,?,?,?,?,?,?)
            """, (rec_id, stock_code, trade_type, trade_date, price,
                  shares, reason, followed_rec))
            conn.commit()
            return cur.lastrowid

    def close_trade(self, trade_id: int, sell_price: float,
                    sell_date: date, outcome_note: str = ''):
        """平仓并计算盈亏"""
        with sqlite3.connect(self.db_path) as conn:
            buy = pd.read_sql(
                "SELECT * FROM user_trades WHERE id=? AND trade_type='buy'",
                conn, params=(trade_id,)
            )
            if buy.empty:
                logger.warning(f"找不到买入记录: {trade_id}")
                return

            buy_price = buy.iloc[0]['price']
            buy_date_str = buy.iloc[0]['trade_date']
            buy_date = datetime.strptime(buy_date_str, '%Y-%m-%d').date()
            hold_days = (sell_date - buy_date).days
            pnl = (sell_price - buy_price)
            pnl_pct = pnl / buy_price * 100

            conn.execute("""
                UPDATE user_trades SET
                    pnl=?, pnl_pct=?, hold_days=?, outcome_note=?
                WHERE id=?
            """, (pnl, pnl_pct, hold_days, outcome_note, trade_id))
            conn.commit()

            logger.info(f"平仓 #{trade_id}: PnL={pnl_pct:.2f}%, 持有{hold_days}天")

    # ===== 分析 =====

    def get_trade_history(self, days: int = 365) -> pd.DataFrame:
        """获取交易历史"""
        with sqlite3.connect(self.db_path) as conn:
            df = pd.read_sql("""
                SELECT * FROM user_trades
                WHERE trade_date >= date('now', ?)
                ORDER BY trade_date DESC
            """, conn, params=(f'-{days} days',))
            return df

    def get_stats(self) -> Dict:
        """获取个人交易统计"""
        with sqlite3.connect(self.db_path) as conn:
            df = pd.read_sql("""
                SELECT * FROM user_trades
                WHERE pnl IS NOT NULL
            """, conn)

            if df.empty:
                return {'total_trades': 0, 'message': '暂无交易记录'}

            wins = df[df['pnl'] > 0]
            losses = df[df['pnl'] < 0]

            # 对比: 按系统操作 vs 不按系统
            followed = df[df['followed_rec'] == 1]
            not_followed = df[df['followed_rec'] == 0]

            return {
                'total_trades': len(df),
                'win_count': len(wins),
                'loss_count': len(losses),
                'win_rate': len(wins) / len(df) * 100 if len(df) > 0 else 0,
                'avg_win': wins['pnl_pct'].mean() if len(wins) > 0 else 0,
                'avg_loss': losses['pnl_pct'].mean() if len(losses) > 0 else 0,
                'total_pnl': df['pnl'].sum(),
                'avg_hold_days': df['hold_days'].mean() if 'hold_days' in df.columns else 0,
                'followed_win_rate': len(followed[followed['pnl'] > 0]) / len(followed) * 100 if len(followed) > 0 else 0,
                'not_followed_win_rate': len(not_followed[not_followed['pnl'] > 0]) / len(not_followed) * 100 if len(not_followed) > 0 else 0,
                'followed_count': len(followed),
                'not_followed_count': len(not_followed),
            }

    def generate_learning_report(self) -> str:
        """生成个人交易学习报告"""
        stats = self.get_stats()

        if stats.get('total_trades', 0) == 0:
            return "尚无足够交易数据生成学习报告。至少需要10笔交易。"

        report = []
        report.append("=" * 50)
        report.append("  ASTA 个人交易学习报告")
        report.append(f"  生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        report.append("=" * 50)

        # 总体统计
        report.append(f"\n【交易统计】")
        report.append(f"  总交易: {stats['total_trades']} 笔")
        report.append(f"  胜率: {stats['win_rate']:.1f}%")
        report.append(f"  平均盈利: {stats['avg_win']:.2f}%")
        report.append(f"  平均亏损: {stats['avg_loss']:.2f}%")
        report.append(f"  平均持仓: {stats['avg_hold_days']:.0f} 天")

        # 跟随系统 vs 自主决策
        if stats['followed_count'] > 0:
            report.append(f"\n【跟随系统 vs 自主决策】")
            report.append(f"  跟随系统: {stats['followed_count']}笔, 胜率{stats['followed_win_rate']:.1f}%")
            report.append(f"  自主决策: {stats['not_followed_count']}笔, 胜率{stats['not_followed_win_rate']:.1f}%")

            if stats['followed_win_rate'] > stats['not_followed_win_rate']:
                report.append(f"  ✅ 跟随系统时胜率更高 (+{stats['followed_win_rate']-stats['not_followed_win_rate']:.1f}%)")
            else:
                report.append(f"  ⚠️ 自主决策胜率不输系统，你有自己的判断力")

        # 洞察
        report.append(f"\n【AI洞察】")

        if stats['total_trades'] >= 5:
            with sqlite3.connect(self.db_path) as conn:
                # 最佳持仓天数
                df = pd.read_sql(
                    "SELECT hold_days, pnl_pct FROM user_trades WHERE pnl IS NOT NULL",
                    conn
                )
                if not df.empty:
                    df['hold_bucket'] = pd.cut(df['hold_days'],
                        bins=[0, 3, 7, 14, 30, 999],
                        labels=['1-3天', '4-7天', '8-14天', '15-30天', '30天+'])
                    best_hold = df.groupby('hold_bucket')['pnl_pct'].mean().idxmax()
                    report.append(f"  最佳持仓周期: {best_hold}")

                    # 最佳月份
                    df['month'] = pd.to_datetime(df['trade_date']).dt.month
                    # (简化处理)

            # 写入insights
            if stats['win_rate'] > 55:
                report.append(f"  你的整体胜率{stats['win_rate']:.1f}%处于良好水平")
            elif stats['win_rate'] > 45:
                report.append(f"  你的胜率接近市场平均，注意控制亏损")
            else:
                report.append(f"  建议严格执行止损，当前亏损比例偏高")

        report.append(f"\n{'=' * 50}")
        return '\n'.join(report)

    def print_report(self):
        """打印学习报告"""
        print(self.generate_learning_report())


def main():
    journal = TradeJournal()

    # 如果有记录，打印报告
    journal.print_report()

    # 示例: 记录一笔交易
    if len(journal.get_trade_history()) == 0:
        print("\n(暂无交易记录。使用 log_trade() 记录第一笔交易)")

    print(f"数据库: {DB_PATH}")


if __name__ == '__main__':
    main()
