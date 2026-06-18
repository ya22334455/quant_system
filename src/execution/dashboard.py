"""
Web Dashboard for Quant Trading System
深色专业交易终端风格的实时监控面板 (Streamlit)
"""
import streamlit as st
import pandas as pd
import sqlite3
import plotly.graph_objects as go
from datetime import datetime
from pathlib import Path

# 配置页面
st.set_page_config(
    page_title="量化交易终端",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ===== 深色主题 CSS =====
st.markdown("""
<style>
    #MainMenu {visibility: hidden;}
    header [data-testid="stToolbar"] {visibility: hidden;}
    footer {visibility: hidden;}

    .stApp { background-color: #0e1117; }

    .top-bar {
        display: flex; justify-content: space-between; align-items: center;
        padding: 14px 22px; margin-bottom: 18px;
        background: linear-gradient(90deg, #161a25 0%, #1a1f2e 100%);
        border: 1px solid #232838; border-radius: 12px;
    }
    .top-bar .title { font-size: 22px; font-weight: 700; color: #e6edf3; }
    .top-bar .title span { color: #00d4ff; }
    .top-bar .clock { font-size: 13px; color: #8b95a7; }

    .metric-card {
        background: #161a25; border: 1px solid #232838;
        border-radius: 12px; padding: 18px 20px; height: 100%;
    }
    .metric-card .label { font-size: 13px; color: #8b95a7; margin-bottom: 6px; }
    .metric-card .value { font-size: 28px; font-weight: 700; color: #e6edf3; }
    .metric-card .sub { font-size: 13px; margin-top: 4px; }
    .up { color: #00e08f; }
    .down { color: #ff5470; }
    .flat { color: #8b95a7; }

    .section-title {
        font-size: 16px; font-weight: 600; color: #e6edf3;
        margin: 8px 0 12px 0; padding-left: 10px;
        border-left: 3px solid #00d4ff;
    }

    .placeholder {
        background: #14171f; border: 1px dashed #2c3346;
        border-radius: 14px; padding: 60px 20px; text-align: center;
    }
    .placeholder .icon { font-size: 46px; }
    .placeholder .ph-title { font-size: 20px; font-weight: 700; color: #c9d4e3; margin-top: 10px; }
    .placeholder .ph-sub { font-size: 14px; color: #6b7686; margin-top: 6px; }
    .badge {
        display: inline-block; margin-top: 16px; padding: 5px 14px;
        font-size: 12px; color: #0e1117; font-weight: 700;
        background: #00d4ff; border-radius: 20px;
    }

    section[data-testid="stSidebar"] { background-color: #0b0e14; }
</style>
""", unsafe_allow_html=True)

CHART_LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#c9d4e3"),
    margin=dict(l=10, r=10, t=40, b=10),
)


# ===== 数据库 =====
@st.cache_resource
def get_db_connection():
    """获取数据库连接 (单连接复用, 允许跨线程)"""
    db_path = Path(__file__).parent.parent.parent / "data" / "quant_system.db"
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    return conn


def load_snapshot():
    conn = get_db_connection()
    df = pd.read_sql_query("""
        SELECT date, cash, positions_value, total_value, total_pnl, total_pnl_pct, num_positions
        FROM paper_trading_snapshot ORDER BY date DESC LIMIT 100
    """, conn)
    if df.empty:
        return None
    df['date'] = pd.to_datetime(df['date'])
    return df.sort_values('date')


def load_trades():
    conn = get_db_connection()
    return pd.read_sql_query("""
        SELECT date, code, signal, quantity, price, amount, commission, execution_status, notes
        FROM paper_trading_log ORDER BY date DESC LIMIT 50
    """, conn)


def load_today_signals():
    conn = get_db_connection()
    today = datetime.now().strftime('%Y-%m-%d')
    df = pd.read_sql_query("""
        SELECT code, signal, reason, score, strategy
        FROM signal_daily WHERE trade_date = ? ORDER BY score DESC
    """, conn, params=(today,))
    if df.empty:
        df = pd.read_sql_query("""
            SELECT code, signal, reason, score, strategy FROM signal_daily
            WHERE trade_date = (SELECT MAX(trade_date) FROM signal_daily)
            ORDER BY score DESC
        """, conn)
    return df


def load_risk_events():
    conn = get_db_connection()
    return pd.read_sql_query("""
        SELECT date, code, planned_signal, actual_quantity, execution_status, notes
        FROM execution_log WHERE execution_status != 'EXECUTED'
        ORDER BY date DESC LIMIT 30
    """, conn)


def get_current_positions():
    conn = get_db_connection()
    return pd.read_sql_query("""
        SELECT code,
               SUM(CASE WHEN signal='BUY' THEN quantity ELSE -quantity END) as qty,
               AVG(price) as avg_price
        FROM paper_trading_log GROUP BY code HAVING qty > 0
    """, conn)


def latest_price(code, ref_date):
    conn = get_db_connection()
    row = conn.execute(
        "SELECT close FROM etf_daily WHERE code = ? AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1",
        (code, ref_date)
    ).fetchone()
    return row[0] if row else None


INDEX_NAMES = {"000300": "沪深300", "000905": "中证500",
               "000852": "中证1000", "399006": "创业板指"}


def load_market_overview():
    conn = get_db_connection()
    df = pd.read_sql_query("""
        SELECT i.code, i.name, i.close, i.pct_chg, i.trade_date
        FROM index_daily i
        INNER JOIN (SELECT code, MAX(trade_date) md FROM index_daily GROUP BY code) m
        ON i.code = m.code AND i.trade_date = m.md
        ORDER BY i.code
    """, conn)
    if not df.empty:
        df['name'] = df['name'].fillna(df['code'].map(INDEX_NAMES)).fillna(df['code'])
    return df


def card(label, value, sub="", sub_class="flat"):
    return f"""
    <div class="metric-card">
        <div class="label">{label}</div>
        <div class="value">{value}</div>
        <div class="sub {sub_class}">{sub}</div>
    </div>
    """


def placeholder(icon, title, sub):
    st.markdown(f"""
    <div class="placeholder">
        <div class="icon">{icon}</div>
        <div class="ph-title">{title}</div>
        <div class="ph-sub">{sub}</div>
        <div class="badge">暂未开放 · 敬请期待</div>
    </div>
    """, unsafe_allow_html=True)


# ===== 侧边栏导航 =====
st.sidebar.markdown(
    '<div style="font-size:18px;font-weight:700;color:#00d4ff;'
    'padding:6px 0 14px 0;border-bottom:1px solid #232838;margin-bottom:12px;">'
    '📊 量化交易终端</div>',
    unsafe_allow_html=True
)

PAGES = {
    "📈 总览": "overview",
    "💼 持仓管理": "positions",
    "📋 交易记录": "trades",
    "🎯 策略信号": "signals",
    "⚠️ 风控监控": "risk",
    "🌐 市场行情": "market",
    "🔬 因子分析": "factors",
    "📉 回测报告": "backtest",
    "🏦 实盘接入": "live",
}
page = st.sidebar.radio("导航", list(PAGES.keys()), label_visibility="collapsed")
current = PAGES[page]

st.sidebar.divider()
auto_refresh = st.sidebar.checkbox("启用自动刷新", value=False)
refresh_interval = st.sidebar.slider("刷新间隔(秒)", 5, 60, 10, disabled=not auto_refresh)
if st.sidebar.button("🔄 立即刷新", use_container_width=True):
    st.rerun()
if auto_refresh:
    st.sidebar.success(f"自动刷新已开启 (每 {refresh_interval} 秒)")
    st.markdown(f'<meta http-equiv="refresh" content="{refresh_interval}">', unsafe_allow_html=True)

# ===== 顶部状态条 =====
now = datetime.now()
st.markdown(f"""
<div class="top-bar">
    <div class="title">{page.split(' ', 1)[-1]} <span>· Quant Terminal</span></div>
    <div class="clock">🕐 {now.strftime('%Y-%m-%d %H:%M:%S')}</div>
</div>
""", unsafe_allow_html=True)


# ===== 页面: 总览 =====
def page_overview():
    snap = load_snapshot()
    if snap is None:
        st.warning("⚠️ 暂无账户数据，请先运行: python main.py execute")
        return

    latest = snap.iloc[-1]
    pnl = latest['total_pnl'] or 0
    pnl_pct = latest['total_pnl_pct'] or 0
    pcls = "up" if pnl > 0 else "down" if pnl < 0 else "flat"
    arrow = "▲" if pnl > 0 else "▼" if pnl < 0 else "—"

    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(card("账户总值", f"¥{latest['total_value']:,.0f}",
                     f"{arrow} {pnl_pct:.2%}", pcls), unsafe_allow_html=True)
    c2.markdown(card("现金余额", f"¥{latest['cash']:,.0f}",
                     f"{latest['cash']/latest['total_value']*100:.1f}% 仓位空闲" if latest['total_value'] else ""),
                unsafe_allow_html=True)
    c3.markdown(card("持仓价值", f"¥{latest['positions_value']:,.0f}",
                     f"{latest['positions_value']/latest['total_value']*100:.1f}% 已配置" if latest['total_value'] else ""),
                unsafe_allow_html=True)
    c4.markdown(card("累计盈亏", f"¥{pnl:,.0f}",
                     f"{arrow} {int(latest['num_positions'])} 个持仓", pcls), unsafe_allow_html=True)

    st.markdown('<div class="section-title">账户净值曲线</div>', unsafe_allow_html=True)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=snap['date'], y=snap['total_value'], name='总资产',
        line=dict(color='#00d4ff', width=2.5), fill='tozeroy',
        fillcolor='rgba(0,212,255,0.08)',
        hovertemplate='<b>%{x|%Y-%m-%d}</b><br>¥%{y:,.0f}<extra></extra>'
    ))
    fig.update_layout(height=360, hovermode='x unified', **CHART_LAYOUT)
    st.plotly_chart(fig, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="section-title">累计盈亏</div>', unsafe_allow_html=True)
        f = go.Figure()
        f.add_trace(go.Scatter(x=snap['date'], y=snap['total_pnl'], name='盈亏',
                               line=dict(color='#00e08f', width=2), fill='tozeroy',
                               fillcolor='rgba(0,224,143,0.08)'))
        f.update_layout(height=300, **CHART_LAYOUT)
        st.plotly_chart(f, use_container_width=True)
    with col2:
        st.markdown('<div class="section-title">收益率变化</div>', unsafe_allow_html=True)
        f = go.Figure()
        f.add_trace(go.Scatter(x=snap['date'], y=snap['total_pnl_pct'] * 100, name='收益率',
                               line=dict(color='#ffb020', width=2), fill='tozeroy',
                               fillcolor='rgba(255,176,32,0.08)'))
        f.update_layout(height=300, yaxis_title="%", **CHART_LAYOUT)
        st.plotly_chart(f, use_container_width=True)


# ===== 页面: 持仓管理 =====
def page_positions():
    positions = get_current_positions()
    if positions.empty:
        st.info("📭 当前无持仓")
        return
    today = datetime.now().strftime('%Y-%m-%d')
    rows = []
    for _, r in positions.iterrows():
        cp = latest_price(r['code'], today) or r['avg_price']
        mv = r['qty'] * cp
        cost = r['qty'] * r['avg_price']
        pnl = mv - cost
        rows.append({
            '代码': r['code'], '数量': f"{r['qty']:.0f}",
            '成本价': f"¥{r['avg_price']:.3f}", '现价': f"¥{cp:.3f}",
            '市值': f"¥{mv:,.0f}", '盈亏': f"¥{pnl:,.0f}",
            '盈亏%': f"{(pnl/cost if cost else 0):.2%}",
            '': '📈' if pnl > 0 else '📉' if pnl < 0 else '➡️'
        })
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown('<div class="section-title">当前持仓明细</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    with c2:
        st.markdown('<div class="section-title">持仓分布</div>', unsafe_allow_html=True)
        f = go.Figure(data=[go.Pie(
            labels=positions['code'].tolist(),
            values=(positions['qty'] * positions['avg_price']).tolist(),
            hole=0.55, marker=dict(line=dict(color='#0e1117', width=2))
        )])
        f.update_layout(height=320, **CHART_LAYOUT)
        st.plotly_chart(f, use_container_width=True)


# ===== 页面: 交易记录 =====
def page_trades():
    trades = load_trades()
    if trades.empty:
        st.info("📭 暂无交易记录")
        return
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(card("总交易数", f"{len(trades)}"), unsafe_allow_html=True)
    c2.markdown(card("买入", f"{len(trades[trades['signal']=='BUY'])}", "笔", "up"), unsafe_allow_html=True)
    c3.markdown(card("卖出", f"{len(trades[trades['signal']=='SELL'])}", "笔", "down"), unsafe_allow_html=True)
    c4.markdown(card("累计佣金", f"¥{trades['commission'].sum():.2f}"), unsafe_allow_html=True)
    st.markdown('<div class="section-title">成交流水</div>', unsafe_allow_html=True)
    sig = st.selectbox("信号类型", ["全部", "BUY", "SELL"])
    df = trades if sig == "全部" else trades[trades['signal'] == sig]
    st.dataframe(df, use_container_width=True, hide_index=True)


# ===== 页面: 策略信号 =====
def page_signals():
    sigs = load_today_signals()
    if sigs.empty:
        st.info("📭 暂无信号，请先运行: python main.py signals")
        return
    c1, c2, c3 = st.columns(3)
    c1.markdown(card("信号总数", f"{len(sigs)}"), unsafe_allow_html=True)
    c2.markdown(card("买入信号", f"{len(sigs[sigs['signal']=='BUY'])}", "BUY", "up"), unsafe_allow_html=True)
    c3.markdown(card("卖出信号", f"{len(sigs[sigs['signal']=='SELL'])}", "SELL", "down"), unsafe_allow_html=True)
    st.markdown('<div class="section-title">最新策略信号 (按评分排序)</div>', unsafe_allow_html=True)
    st.dataframe(sigs, use_container_width=True, hide_index=True)


# ===== 页面: 风控监控 =====
def page_risk():
    try:
        events = load_risk_events()
    except Exception:
        events = pd.DataFrame()
    if events.empty:
        st.success("✅ 无风控事件，系统运行正常")
        placeholder("🛡️", "风控事件流", "止损/止盈/熔断触发记录将在此实时展示")
        return
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(card("总事件", f"{len(events)}"), unsafe_allow_html=True)
    c2.markdown(card("部分成交", f"{len(events[events['execution_status']=='PARTIAL'])}"), unsafe_allow_html=True)
    c3.markdown(card("已取消", f"{len(events[events['execution_status']=='CANCELLED'])}", "", "down"), unsafe_allow_html=True)
    c4.markdown(card("待处理", f"{len(events[events['execution_status']=='PENDING'])}", "", "flat"), unsafe_allow_html=True)
    st.dataframe(events, use_container_width=True, hide_index=True)


# ===== 页面: 市场行情 =====
def page_market():
    mkt = load_market_overview()
    if mkt.empty:
        st.info("📭 暂无行情数据，请先运行: python main.py update")
        return
    st.markdown('<div class="section-title">主要指数 (最新收盘)</div>', unsafe_allow_html=True)
    cols = st.columns(len(mkt))
    for col, (_, r) in zip(cols, mkt.iterrows()):
        chg = (r['pct_chg'] or 0) * 100
        cls = "up" if chg > 0 else "down" if chg < 0 else "flat"
        arrow = "▲" if chg > 0 else "▼" if chg < 0 else "—"
        col.markdown(card(r['name'], f"{r['close']:,.2f}", f"{arrow} {chg:.2f}%", cls),
                     unsafe_allow_html=True)
    st.caption(f"数据日期: {mkt['trade_date'].iloc[0]}")


# ===== 路由 =====
if current == "overview":
    page_overview()
elif current == "positions":
    page_positions()
elif current == "trades":
    page_trades()
elif current == "signals":
    page_signals()
elif current == "risk":
    page_risk()
elif current == "market":
    page_market()
elif current == "factors":
    placeholder("🔬", "因子分析", "20+ 技术因子的横向对比、IC分析与热力图正在开发中")
elif current == "backtest":
    placeholder("📉", "回测报告", "可视化回测净值、回撤、夏普等指标面板正在开发中")
elif current == "live":
    placeholder("🏦", "实盘接入", "QMT / Ptrade / 聚宽 券商实盘接口对接正在开发中")

st.divider()
st.caption(f"量化交易终端 · 最后更新 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
