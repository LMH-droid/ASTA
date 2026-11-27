import os
"""
批量回填最终收盘价 (akshare 腾讯历史接口)
按顺序处理: 8/13(盘中→盘后) + 缺失日 + 500只不完整日
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import time
from datetime import datetime

DATES = [
    '2026-08-13',  # 盘中数据→最终收盘
    '2026-08-10',  # 缺失
    '2026-08-04',  # 缺失
    '2026-07-27',  # 缺失
    '2026-07-24',  # 缺失
    '2026-08-03',  # 500只不完整
    '2026-07-31',  # 500只不完整
    '2026-07-30',  # 500只不完整
    '2026-07-29',  # 500只不完整
    '2026-07-28',  # 500只不完整
]

def log(msg):
    print(f'[{datetime.now().strftime("%H:%M:%S")}] {msg}', flush=True)

def main():
    log(f'=== 批量回填 {len(DATES)} 个交易日 ===')
    from scripts.fast_backfill import main as backfill_one

    for i, d in enumerate(DATES):
        log(f'--- ({i+1}/{len(DATES)}) 回填 {d} ---')
        t0 = time.time()
        try:
            backfill_one(d)
            log(f'    {d} 完成, 耗时 {(time.time()-t0)/60:.1f}min')
        except Exception as e:
            log(f'    {d} 失败: {e}')
    log('=== 批量回填全部结束 ===')

if __name__ == '__main__':
    main()
