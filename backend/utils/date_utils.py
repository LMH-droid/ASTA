"""
日期工具
"""
from datetime import date, datetime, timedelta
from typing import List


def is_weekend(d: date) -> bool:
    """判断是否为周末"""
    return d.weekday() >= 5  # 5=周六, 6=周日


def get_date_range(start: date, end: date) -> List[date]:
    """生成日期范围列表"""
    days = (end - start).days
    return [start + timedelta(days=i) for i in range(days + 1)]


def trading_days_between(start: date, end: date, calendar: set) -> List[date]:
    """获取日期范围内的交易日"""
    all_dates = get_date_range(start, end)
    return [d for d in all_dates if d in calendar and not is_weekend(d)]


def nearest_trading_day(d: date, calendar: set, direction: str = 'backward') -> date:
    """
    找到最近的交易日
    direction: 'backward' (向前找) 或 'forward' (向后找)
    """
    delta = -1 if direction == 'backward' else 1
    for i in range(30):  # 最多查找30天
        check = d + timedelta(days=delta * i)
        if check in calendar:
            return check
    raise ValueError(f"30天内未找到交易日: {d}")


def today() -> date:
    """获取今天的日期"""
    return date.today()


def format_date(d: date) -> str:
    """格式化为 YYYY-MM-DD"""
    return d.strftime('%Y-%m-%d')
