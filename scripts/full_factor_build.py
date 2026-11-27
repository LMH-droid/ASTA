"""
全量因子计算脚本

首次使用时运行，计算所有历史因子。
可能需要较长时间（取决于股票数量）。
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database.connection import get_raw_connection
from backend.factor.factor_calculator import full_build
from backend.utils.logger import setup_logger

logger = setup_logger('full_factor_build')

if __name__ == '__main__':
    conn = get_raw_connection()
    try:
        logger.info("开始全量因子计算...")
        full_build(conn)
        logger.info("全量因子计算完成！")
    except Exception as e:
        logger.error(f"全量计算失败: {e}", exc_info=True)
    finally:
        conn.close()
