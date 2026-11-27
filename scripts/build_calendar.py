"""
交易日历构建器

功能:
1. 从 stock_daily 提取已有交易日
2. 从 akshare 获取A股交易日历
3. 写入 trade_calendar 表
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from datetime import date, datetime, timedelta
from backend.database.connection import get_raw_connection
from backend.utils.logger import setup_logger

logger = setup_logger('calendar_builder')


def build_from_stock_daily(conn) -> set:
    """从现有stock_daily数据中提取交易日"""
    sql = "SELECT DISTINCT trade_date FROM stock_data.stock_daily ORDER BY trade_date"
    df = pd.read_sql(sql, conn)
    dates = set(pd.to_datetime(df['trade_date']).dt.date)
    logger.info(f"从 stock_daily 提取 {len(dates)} 个交易日")
    return dates


def build_from_akshare() -> set:
    """从akshare获取A股交易日历"""
    try:
        import akshare as ak
        df = ak.tool_trade_date_hist_sina()
        dates = set(pd.to_datetime(df['trade_date']).dt.date)
        logger.info(f"从 akshare 获取 {len(dates)} 个交易日")
        return dates
    except Exception as e:
        logger.warning(f"akshare交易日历获取失败: {e}")
        return set()


def merge_and_write(conn, dates: set):
    """合并并写入 trade_calendar 表"""
    cursor = conn.cursor()

    records = []
    for d in sorted(dates):
        records.append((
            d,
            1,  # is_open
            d.isoweekday(),  # 1=Mon, 7=Sun
            d.strftime('%Y-%m'),
        ))

    # 批量插入
    sql = """
        INSERT INTO trade_calendar (trade_date, is_open, week_day, yr_month)
        VALUES (%s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE is_open=VALUES(is_open)
    """
    cursor.executemany(sql, records)
    conn.commit()

    logger.info(f"写入 {len(records)} 条交易日历记录")


def main():
    conn = get_raw_connection()

    # 1. 从 stock_daily 提取
    dates_from_db = build_from_stock_daily(conn)

    # 2. 从 akshare 补充
    dates_from_ak = build_from_akshare()

    # 3. 合并
    all_dates = dates_from_db | dates_from_ak
    logger.info(f"合并后共 {len(all_dates)} 个交易日")

    # 4. 扩充：确保到2027年
    max_date = max(all_dates) if all_dates else date.today()
    end_date = date(2027, 12, 31)

    # 对已有范围外的日期进行预估（周一至周五，排除简单周末）
    current = max_date + timedelta(days=1)
    while current <= end_date:
        if current.weekday() < 5:  # Mon-Fri
            all_dates.add(current)
        current += timedelta(days=1)

    logger.info(f"扩展后共 {len(all_dates)} 个日期（含预估）")

    # 5. 写入
    merge_and_write(conn, all_dates)

    conn.close()
    logger.info("交易日历构建完成")


if __name__ == '__main__':
    main()
