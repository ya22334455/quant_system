#!/usr/bin/env python3
"""
量化交易系统 - 统一入口
Quant Trading System - Unified Entry Point

用法 / Usage:
    python main.py <command>

可用命令 / Available commands:
    init        初始化数据库并下载历史数据
    update      增量更新最新数据 (每日收盘后运行)
    validate    验证数据质量
    factors     计算技术因子
    signals     生成交易信号
    candidates  生成候选清单
    backtest    运行基础回测
    backtest-risk  运行带风控的回测
    execute     执行日度交易 (模拟盘)
    dashboard   启动Streamlit Web面板 (旧版, :8501)
    api         启动FastAPI后端 (Vue前端的数据接口, :8000)
    web         启动Vue前端开发服务器 (:5173)
    all         完整流程 (update -> factors -> signals -> execute)

示例 / Examples:
    python main.py init
    python main.py signals
    python main.py api      # 终端1: 启动后端
    python main.py web      # 终端2: 启动Vue前端
"""
import sys
import subprocess
from pathlib import Path

# Windows终端中文输出兼容 (避免GBK乱码)
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


# 命令注册表: command -> (module_path, callable_name, description)
COMMANDS = {
    "init":          ("src.init",                   "main", "初始化数据库并下载历史数据"),
    "update":        ("src.update",                 "main", "增量更新最新数据"),
    "validate":      ("src.validate",               "main", "验证数据质量"),
    "factors":       ("src.calculate_factors",      "calculate_and_save_factors", "计算技术因子"),
    "signals":       ("src.generate_signals",       "main", "生成交易信号"),
    "candidates":    ("src.generate_candidates",    "main", "生成候选清单"),
    "backtest":      ("src.run_backtest",           "main", "运行基础回测"),
    "backtest-risk": ("src.run_backtest_with_risk", "main", "运行带风控的回测"),
    "execute":       ("src.execute_daily_trading",  "main", "执行日度交易 (模拟盘)"),
}

# 组合流程: 完整的每日工作流
PIPELINE_ALL = ["update", "factors", "signals", "execute"]


def print_help():
    """打印帮助信息"""
    print(__doc__)
    print("命令列表 / Command list:")
    print("-" * 60)
    for cmd, (_, _, desc) in COMMANDS.items():
        print(f"  {cmd:<16} {desc}")
    print(f"  {'dashboard':<16} 启动Streamlit Web面板 (旧版)")
    print(f"  {'api':<16} 启动FastAPI后端 (:8000)")
    print(f"  {'web':<16} 启动Vue前端开发服务器 (:5173)")
    print(f"  {'all':<16} 完整流程 ({' -> '.join(PIPELINE_ALL)})")
    print("-" * 60)


def run_command(command: str) -> bool:
    """运行单个命令, 返回是否成功"""
    if command not in COMMANDS:
        print(f"[ERR] 未知命令: {command}")
        return False

    module_path, func_name, desc = COMMANDS[command]
    print("=" * 70)
    print(f"运行: {command} - {desc}")
    print("=" * 70)

    try:
        module = __import__(module_path, fromlist=[func_name])
        func = getattr(module, func_name)
        func()
        return True
    except Exception as e:
        print(f"[ERR] 命令 '{command}' 执行失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def run_dashboard():
    """启动Streamlit Web面板"""
    dashboard_path = PROJECT_ROOT / "src" / "execution" / "dashboard.py"
    print("=" * 70)
    print("启动Web监控面板...")
    print("访问地址: http://localhost:8501")
    print("按 Ctrl+C 关闭")
    print("=" * 70)
    try:
        subprocess.run(
            [sys.executable, "-m", "streamlit", "run", str(dashboard_path)],
            cwd=str(PROJECT_ROOT)
        )
    except FileNotFoundError:
        print("[ERR] 未安装streamlit, 请运行: pip install streamlit plotly")
    except KeyboardInterrupt:
        print("\n面板已关闭")


def run_api():
    """启动FastAPI后端 (Vue前端的数据接口)"""
    print("=" * 70)
    print("启动FastAPI后端...")
    print("API地址:  http://localhost:8000")
    print("接口文档: http://localhost:8000/docs")
    print("按 Ctrl+C 关闭")
    print("=" * 70)
    try:
        subprocess.run(
            [sys.executable, "-m", "uvicorn", "api.main:app",
             "--reload", "--port", "8000"],
            cwd=str(PROJECT_ROOT)
        )
    except FileNotFoundError:
        print("[ERR] 未安装fastapi/uvicorn, 请运行: pip install -r requirements-api.txt")
    except KeyboardInterrupt:
        print("\n后端已关闭")


def run_web():
    """启动Vue前端开发服务器"""
    frontend_dir = PROJECT_ROOT / "frontend"
    print("=" * 70)
    print("启动Vue前端开发服务器...")
    print("访问地址: http://localhost:5173")
    print("提示: 请确保已在另一个终端运行 'python main.py api' 启动后端")
    print("按 Ctrl+C 关闭")
    print("=" * 70)
    if not (frontend_dir / "node_modules").exists():
        print("[WARN] 未检测到 node_modules, 正在安装前端依赖...")
        subprocess.run(["npm", "install"], cwd=str(frontend_dir), shell=True)
    try:
        subprocess.run(["npm", "run", "dev"], cwd=str(frontend_dir), shell=True)
    except FileNotFoundError:
        print("[ERR] 未找到 npm, 请先安装 Node.js")
    except KeyboardInterrupt:
        print("\n前端已关闭")


def run_pipeline(commands: list) -> None:
    """按顺序运行多个命令, 任一失败则停止"""
    print("=" * 70)
    print(f"运行完整流程: {' -> '.join(commands)}")
    print("=" * 70)
    for cmd in commands:
        if not run_command(cmd):
            print(f"\n[ERR] 流程在 '{cmd}' 处中断")
            return
    print("\n[OK] 完整流程执行成功")


def main():
    if len(sys.argv) < 2:
        print_help()
        sys.exit(0)

    command = sys.argv[1].lower()

    if command in ("-h", "--help", "help"):
        print_help()
    elif command == "dashboard":
        run_dashboard()
    elif command == "api":
        run_api()
    elif command == "web":
        run_web()
    elif command == "all":
        run_pipeline(PIPELINE_ALL)
    elif command in COMMANDS:
        success = run_command(command)
        sys.exit(0 if success else 1)
    else:
        print(f"[ERR] 未知命令: {command}\n")
        print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
