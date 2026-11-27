@echo off
REM ============================================================
REM ASTA 盘前数据检查 - 建议每个交易日 09:10 触发
REM 仅快速刷新指数/板块行情，不跑全量因子
REM ============================================================

cd /d "%~dp0.."

if not exist logs mkdir logs

set LOGFILE=logs\morning_check.log
echo [%date% %time%] Morning pre-market check >> %LOGFILE%

python -c "from backend.data.fetchers.sina_fetcher import SinaFetcher; f = SinaFetcher(); idx = f.fetch_index(['sh.000001','sz.399001','sz.399006','sh.000688']); print('Indices fetched:', len(idx))" >> %LOGFILE% 2>&1

echo [%date% %time%] Morning check done >> %LOGFILE%
