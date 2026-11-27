"""
股票代码格式转换工具

统一格式: sh.600001 / sz.000001 / bj.bj920002
"""
import re


def normalize_code(code: str) -> str:
    """
    将各种格式的股票代码统一为 sh.600001 格式

    Examples:
        '600001'       -> 'sh.600001'
        '000001'       -> 'sz.000001'
        'sh.600001'    -> 'sh.600001'
        '600001.SH'    -> 'sh.600001'
        '000547.SZ'    -> 'sz.000547'
    """
    code = code.strip().lower()

    # 已经是标准格式 sh.600001
    if re.match(r'^(sh|sz|bj)\.[0-9]{6}$', code):
        return code

    # 600001.SH 格式
    m = re.match(r'^([0-9]{6})\.(sh|sz|bj)$', code)
    if m:
        return f"{m.group(2)}.{m.group(1)}"

    # 纯6位代码
    if re.match(r'^[0-9]{6}$', code):
        prefix = get_market_prefix(code)
        return f"{prefix}.{code}"

    raise ValueError(f"无法识别股票代码格式: {code}")


def get_market_prefix(code: str) -> str:
    """
    根据纯数字代码判断所属市场

    上海: 600, 601, 603, 605, 688
    深圳: 000, 001, 002, 003, 300, 301
    北交所: 8, 4
    """
    code = code.strip().replace('.sh', '').replace('.sz', '').replace('.bj', '')

    if code.startswith(('6',)):
        return 'sh'
    elif code.startswith(('0', '3')):
        return 'sz'
    elif code.startswith(('8', '4')):
        return 'bj'
    else:
        raise ValueError(f"无法判断市场: {code}")


def to_pure_code(code: str) -> str:
    """提取纯6位数字代码"""
    code = code.strip().lower()
    m = re.search(r'([0-9]{6})', code)
    if m:
        return m.group(1)
    raise ValueError(f"无法提取代码: {code}")


def is_shanghai(code: str) -> bool:
    """判断是否为上海股票"""
    return normalize_code(code).startswith('sh.')


def is_shenzhen(code: str) -> bool:
    """判断是否为深圳股票"""
    return normalize_code(code).startswith('sz.')


# 测试
if __name__ == '__main__':
    tests = ['600001', '000001', 'sh.600001', '600001.SH', '000547.SZ', 'sz.002769']
    for t in tests:
        print(f"{t:15s} -> {normalize_code(t)}")
