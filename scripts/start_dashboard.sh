#!/bin/bash
# 启动Web监控面板脚本 (Linux/Mac)

echo "==============================================="
echo "  量化交易系统 - Web监控面板"
echo "==============================================="
echo ""

# 检查Python
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到Python3"
    echo "请先安装Python: https://www.python.org"
    exit 1
fi

# 检查依赖
echo "[1/3] 检查依赖..."
python3 -c "import streamlit; import plotly" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "[2/3] 安装依赖..."
    pip3 install streamlit plotly -q
    if [ $? -ne 0 ]; then
        echo "错误: 安装失败"
        exit 1
    fi
fi

echo "[3/3] 启动面板..."
echo ""
echo "面板地址: http://localhost:8501"
echo ""
echo "提示:"
echo "  - 首次访问可能需要等待几秒"
echo "  - 按 Ctrl+C 关闭面板"
echo ""

cd "$(dirname "$0")/.."
streamlit run src/execution/dashboard.py
