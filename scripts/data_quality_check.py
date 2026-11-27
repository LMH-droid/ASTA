"""
数据质量检测脚本

检测项:
1. 缺失交易日 → 找出有数据断层的日期
2. 异常价格 → high<low, 涨跌幅超限等
3. 停牌标记 → volume=0的交易日
4. 复权一致性 → 各adjust_flag数据覆盖情况
5. 最新数据时效 → 最新交易日距今多少天
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import date, timedelta
from backend.database.connection import get_raw_connection
from backend.utils.logger import setup_logger

logger = setup_logger('data_quality')


def check_data_freshness(conn):
    """检查数据时效性"""
    print("=" * 60)
    print("1. 数据时效性检查")
    print("=" * 60)

    cursor = conn.cursor()

    # 最新不复权数据日期
    cursor.execute("""
        SELECT MAX(trade_date), COUNT(DISTINCT stock_code)
        FROM stock_daily
        WHERE adjust_flag = '0' AND stock_code LIKE 'sh.6%%'
    """)
    max_date_0, cnt_0 = cursor.fetchone()

    # 最新前复权数据日期
    cursor.execute("""
        SELECT MAX(trade_date), COUNT(DISTINCT stock_code)
        FROM stock_daily
        WHERE adjust_flag = '3' AND stock_code LIKE 'sh.6%%'
    """)
    max_date_3, cnt_3 = cursor.fetchone()

    # 最新后复权数据日期
    cursor.execute("""
        SELECT MAX(trade_date), COUNT(DISTINCT stock_code)
        FROM stock_daily
        WHERE adjust_flag = '2' AND stock_code LIKE 'sh.6%%'
    """)
    max_date_2, cnt_2 = cursor.fetchone()

    today = date.today()

    print(f"  不复权(0): 最新 {max_date_0}, {cnt_0}只股票, 滞后 {(today - max_date_0).days if max_date_0 else 'N/A'} 天")
    print(f"  前复权(3): 最新 {max_date_3}, {cnt_3}只股票, 滞后 {(today - max_date_3).days if max_date_3 else 'N/A'} 天")
    print(f"  后复权(2): 最新 {max_date_2}, {cnt_2}只股票, 滞后 {(today - max_date_2).days if max_date_2 else 'N/A'} 天")

    # 告警
    if max_date_0:
        lag = (today - max_date_0).days
        if lag > 3:
            print(f"  WARNING: 不复权数据滞后 {lag} 天，需要更新！")
        else:
            print(f"  OK: 数据在3天内")

    return max_date_0, max_date_3, max_date_2


def check_missing_dates(conn, lookback_days: int = 60):
    """检查最近N天是否有缺失交易日"""
    print()
    print("=" * 60)
    print(f"2. 缺失交易日检查 (最近{lookback_days}天)")
    print("=" * 60)

    today = date.today()
    start = today - timedelta(days=lookback_days)

    cursor = conn.cursor()
    cursor.execute("""
        SELECT trade_date, COUNT(DISTINCT stock_code) as cnt
        FROM stock_daily
        WHERE trade_date >= %s
          AND stock_code LIKE 'sh.6%%'
          AND adjust_flag = '0'
        GROUP BY trade_date
        ORDER BY trade_date
    """, (start,))

    data_dates = {}
    for row in cursor.fetchall():
        data_dates[row[0]] = row[1]

    # 对比交易日历
    cursor.execute("""
        SELECT trade_date FROM trade_calendar
        WHERE trade_date >= %s AND trade_date <= %s AND is_open = 1
        ORDER BY trade_date
    """, (start, today))

    missing = []
    low_count = []

    for row in cursor.fetchall():
        td = row[0]
        if td > today:
            continue
        count = data_dates.get(td, 0)
        if count == 0:
            missing.append(td)
        elif count < 100:
            low_count.append((td, count))

    if missing:
        print(f"  ERROR: {len(missing)} 个交易日完全缺失数据:")
        for d in missing[-10:]:  # 只显示最近10个
            print(f"    {d}")
    else:
        print(f"  OK: 无缺失交易日")

    if low_count:
        print(f"  WARNING: {len(low_count)} 个交易日数据偏少(<100只):")
        for d, cnt in low_count[-5:]:
            print(f"    {d}: 仅{cnt}只")

    return missing, low_count


def check_price_anomalies(conn, sample_date=None):
    """检查价格异常"""
    print()
    print("=" * 60)
    print("3. 价格异常检查")
    print("=" * 60)

    cursor = conn.cursor()

    if sample_date is None:
        cursor.execute("""
            SELECT MAX(trade_date) FROM stock_daily
            WHERE stock_code LIKE 'sh.6%' AND adjust_flag = '0'
        """)
        sample_date = cursor.fetchone()[0]

    if not sample_date:
        print("  无数据可检查")
        return

    # 检查 high < low
    cursor.execute("""
        SELECT COUNT(*) FROM stock_daily
        WHERE trade_date = %s
          AND stock_code LIKE 'sh.6%%'
          AND adjust_flag = '0'
          AND high < low
    """, (sample_date,))
    hl_error = cursor.fetchone()[0]

    # 检查 open 不在 high-low 范围
    cursor.execute("""
        SELECT COUNT(*) FROM stock_daily
        WHERE trade_date = %s
          AND stock_code LIKE 'sh.6%%'
          AND adjust_flag = '0'
          AND (open > high OR open < low OR close > high OR close < low)
    """, (sample_date,))
    range_error = cursor.fetchone()[0]

    # 检查极端涨跌幅
    cursor.execute("""
        SELECT COUNT(*) FROM stock_daily
        WHERE trade_date = %s
          AND stock_code LIKE 'sh.6%%'
          AND adjust_flag = '0'
          AND ABS(pct_chg) > 20
    """, (sample_date,))
    pct_error = cursor.fetchone()[0]

    # 检查价格为0或负
    cursor.execute("""
        SELECT COUNT(*) FROM stock_daily
        WHERE trade_date = %s
          AND stock_code LIKE 'sh.6%%'
          AND adjust_flag = '0'
          AND (open <= 0 OR high <= 0 OR low <= 0 OR close <= 0)
    """, (sample_date,))
    zero_error = cursor.fetchone()[0]

    print(f"  采样日期: {sample_date}")
    print(f"  high<low错误: {hl_error} 条 {'ERROR' if hl_error > 0 else 'OK'}")
    print(f"  open/close超出high-low: {range_error} 条 {'ERROR' if range_error > 0 else 'OK'}")
    print(f"  涨跌幅>20%: {pct_error} 条 (可能是新股/复牌)")
    print(f"  价格为0或负: {zero_error} 条 {'ERROR' if zero_error > 0 else 'OK'}")

    return hl_error, range_error, pct_error


def check_suspended_stocks(conn, sample_date=None):
    """检查停牌股票"""
    print()
    print("=" * 60)
    print("4. 停牌股票检查")
    print("=" * 60)

    cursor = conn.cursor()

    if sample_date is None:
        cursor.execute("""
            SELECT MAX(trade_date) FROM stock_daily
            WHERE stock_code LIKE 'sh.6%' AND adjust_flag = '0'
        """)
        sample_date = cursor.fetchone()[0]

    if not sample_date:
        return

    # volume=0 的股票
    cursor.execute("""
        SELECT stock_code FROM stock_daily
        WHERE trade_date = %s
          AND stock_code LIKE 'sh.6%%'
          AND adjust_flag = '0'
          AND volume = 0
        LIMIT 10
    """, (sample_date,))
    suspended = [row[0] for row in cursor.fetchall()]

    if suspended:
        print(f"  停牌股票(volume=0): {len(suspended)} 只")
        print(f"  样例: {', '.join(suspended[:5])}")
    else:
        print(f"  OK: 无停牌股票")


def check_adjust_flag_coverage(conn):
    """检查复权类型覆盖"""
    print()
    print("=" * 60)
    print("5. 复权类型覆盖检查")
    print("=" * 60)

    cursor = conn.cursor()
    cursor.execute("""
        SELECT adjust_flag,
               COUNT(*) as total_rows,
               COUNT(DISTINCT stock_code) as stocks,
               MIN(trade_date) as min_date,
               MAX(trade_date) as max_date
        FROM stock_daily
        WHERE stock_code LIKE 'sh.6%'
        GROUP BY adjust_flag
        ORDER BY adjust_flag
    """)

    for row in cursor.fetchall():
        flag, total, stocks, min_d, max_d = row
        flag_name = {'0': '不复权', '2': '后复权', '3': '前复权'}.get(flag, flag)
        print(f"  {flag_name}({flag}): {total:>10,}条 | {stocks}只 | {min_d} ~ {max_d}")


def run_all_checks():
    """运行所有质量检查"""
    conn = get_raw_connection()
    try:
        print()
        print("=" * 60)
        print("  ASTA 数据质量检测报告")
        print(f"  运行时间: {date.today()}")
        print("=" * 60)

        check_data_freshness(conn)
        check_missing_dates(conn, lookback_days=60)
        check_price_anomalies(conn)
        check_suspended_stocks(conn)
        check_adjust_flag_coverage(conn)

        print()
        print("=" * 60)
        print("  检测完成")
        print("=" * 60)

    finally:
        conn.close()


if __name__ == '__main__':
    run_all_checks()
