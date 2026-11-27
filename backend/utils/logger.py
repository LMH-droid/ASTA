"""
日志配置
"""
import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler


def setup_logger(
    name: str = "asta",
    log_dir: str = None,
    level: int = logging.INFO
) -> logging.Logger:
    """创建带控制台+文件输出的logger"""

    if log_dir is None:
        log_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'logs')

    os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(level)

    # 避免重复添加handler
    if logger.handlers:
        return logger

    # 格式化器
    fmt = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # 控制台
    console = logging.StreamHandler()
    console.setLevel(level)
    console.setFormatter(fmt)
    logger.addHandler(console)

    # 文件（按日期命名，每个文件最大10MB，保留30天）
    log_file = os.path.join(log_dir, f"asta_{datetime.now().strftime('%Y%m%d')}.log")
    file_handler = RotatingFileHandler(
        log_file, maxBytes=10*1024*1024, backupCount=30, encoding='utf-8'
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    return logger


# 全局logger
logger = setup_logger()
