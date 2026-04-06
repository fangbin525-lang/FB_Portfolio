@echo off
chcp 65001 > nul
echo ==============================================
echo 🚀 AI 日报生成器（自动复制到 output 文件夹）
echo ==============================================

:: 进入项目根目录
cd /d "%~dp0"

:: 自动创建 output 文件夹（没有就新建）
if not exist "output" mkdir output
if not exist "data\summaries" mkdir data\summaries

:: 运行核心程序
echo 📝 正在生成日报，请稍候...
python -m src.main

:: ==============================================
:: 关键：自动把生成的日报复制到 output 文件夹
:: ==============================================
echo 📂 正在将日报复制到 output 文件夹...
copy "data\summaries\*.md" "output\" >nul
copy "docs\_posts\*.md" "output\" >nul 2>nul

echo.
echo ==============================================
echo ✅ 运行完成！
echo 📁 所有日报已保存到：output 文件夹
echo ==============================================
pause