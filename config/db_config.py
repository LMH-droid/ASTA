"""
数据库连接配置

优先从环境变量读取，避免把真实凭据写进仓库。
本地开发可在项目根目录建 .env 文件（已被 .gitignore 排除），或直接设置系统环境变量。
"""
import os

DB_CONFIG = {
    "host": os.getenv("ASTA_DB_HOST", "localhost"),
    "port": int(os.getenv("ASTA_DB_PORT", "3306")),
    "user": os.getenv("ASTA_DB_USER", "root"),
    "password": os.getenv("ASTA_DB_PASSWORD", ""),
    "charset": os.getenv("ASTA_DB_CHARSET", "utf8mb4"),
    "database": os.getenv("ASTA_DB_NAME", "stock_data"),
}

# SQLAlchemy 连接字符串
DATABASE_URL = (
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    f"?charset={DB_CONFIG['charset']}"
)

# 备选数据库
QUANT_BASE_URL = (
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/quant_base"
    f"?charset={DB_CONFIG['charset']}"
)
