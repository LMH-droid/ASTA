@echo off
REM ============================================================
REM ASTA 每日自动更新脚本
REM 用途: 由 Windows 任务计划程序在每个交易日 16:00 触发
REM 运行前请确保：已激活 Python 虚拟环境，依赖已安装，
REM               config/db_config.py 中的 MySQL 连接可用
REM ============================================================

REM 切换到脚本所在目录的上级（项目根目录）
cd /d "%~dp0.."

REM 若使用虚拟环境，取消下面一行注释并改成你的 venv 路径
REM call .venv\Scripts\activate.bat

if not exist logs mkdir logs

python scripts\daily_pipeline.py >> logs\daily_update.log 2>&1
echo [%date% %time%] Daily pipeline exit code: %ERRORLEVEL% >> logs\scheduler.log
