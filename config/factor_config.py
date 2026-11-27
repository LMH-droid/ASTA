"""
因子计算参数配置

说明：本文件的周期参数均为行业通用技术指标默认值（MA/MACD/RSI/KDJ/BOLL/ATR），
不包含任何策略调优结果。策略权重与阈值在 strategy_config.py 中，已做脱敏处理。
"""
# 均线周期（通用默认值）
MA_PERIODS = [5, 10, 20, 60]

# MACD（通用默认参数 12/26/9）
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9

# RSI（通用默认周期）
RSI_PERIODS = [6, 14, 24]

# KDJ（通用默认参数）
KDJ_N = 9
KDJ_K_WEIGHT = 2/3

# BOLL（通用默认参数 20/2）
BOLL_PERIOD = 20
BOLL_STD = 2

# ATR（通用默认周期）
ATR_PERIOD = 14

# 成交量均线
VOL_MA_PERIODS = [5, 20]

# 突破判定窗口
BREAK_PERIODS = [20, 60]

# 多日涨幅窗口
RETURN_PERIODS = [5, 10, 20]

# 增量计算窗口（覆盖最长的 MA60）
INCREMENTAL_WINDOW = 120

# 股票池前缀：仅沪市主板（600/601/603 等，6 开头）
STOCK_UNIVERSE_PREFIX = '6'
