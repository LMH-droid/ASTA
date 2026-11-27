@echo off
REM ============================================================
REM ASTA 每日自动流水线 - 由 Windows 任务计划程序调用
REM 建议运行时间: 每个交易日 15:30（收盘后数据落库）
REM ============================================================

cd /d "%~dp0.."

REM 若使用虚拟环境，取消下面一行注释并改成你的 venv 路径
REM call .venv\Scripts\activate.bat

if not exist logs mkdir logs

set LOGFILE=logs\scheduler.log
echo [%date% %time%] Scheduler triggered >> %LOGFILE%

python scripts\daily_pipeline.py >> %LOGFILE% 2>&1

echo [%date% %time%] Pipeline exit code: %ERRORLEVEL% >> %LOGFILE%
