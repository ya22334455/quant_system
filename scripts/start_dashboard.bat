@echo off
REM 启动Web监控面板脚本 (Windows)

echo ===============================================
echo   量化交易系统 - Web监控面板
echo ===============================================
echo.

REM 检查Python
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python
    echo 请先安装Python: https://www.python.org
    pause
    exit /b 1
)

REM 检查依赖
echo [1/3] 检查依赖...
python -c "import streamlit; import plotly" >nul 2>&1
if errorlevel 1 (
    echo [2/3] 安装依赖...
    pip install streamlit plotly -q
    if errorlevel 1 (
        echo 错误: 安装失败
        pause
        exit /b 1
    )
)

echo [3/3] 启动面板...
echo.
echo 面板地址: http://localhost:8501
echo.
echo 提示:
echo   - 首次访问可能需要等待几秒
echo   - 按 Ctrl+C 关闭面板
echo.

cd /d "%~dp0.."
streamlit run src/execution/dashboard.py

pause
