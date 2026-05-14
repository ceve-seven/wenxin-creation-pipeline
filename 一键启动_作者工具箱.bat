@echo off
chcp 65001 >nul
title 文心创世 · 作者工具箱
cd /d "%~dp0"
echo.
echo  正在启动文心创世作者工具箱...
echo  请稍候...
echo.
python "启动入口\作者工具箱.py"
if %errorlevel% neq 0 (
    echo.
    echo  ⚠️ 启动失败，请确保已安装 Python 3.8+
    echo.
    pause
)
