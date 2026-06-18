import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/overview' },
  {
    path: '/overview',
    name: 'overview',
    component: () => import('../views/Overview.vue'),
    meta: { title: '总览', subtitle: '账户资产、收益曲线与核心风险概览', icon: 'TrendCharts' },
  },
  {
    path: '/positions',
    name: 'positions',
    component: () => import('../views/Positions.vue'),
    meta: { title: '持仓管理', subtitle: '查看当前仓位、浮动盈亏与配置分布', icon: 'Wallet' },
  },
  {
    path: '/trades',
    name: 'trades',
    component: () => import('../views/Trades.vue'),
    meta: { title: '交易记录', subtitle: '追踪最近成交流水、方向与执行状态', icon: 'Document' },
  },
  {
    path: '/signals',
    name: 'signals',
    component: () => import('../views/Signals.vue'),
    meta: { title: '策略信号', subtitle: '按评分查看最新买卖信号与触发原因', icon: 'Aim' },
  },
  {
    path: '/risk',
    name: 'risk',
    component: () => import('../views/Risk.vue'),
    meta: { title: '风控监控', subtitle: '监控止损、止盈、熔断与执行异常', icon: 'Warning' },
  },
  {
    path: '/market',
    name: 'market',
    component: () => import('../views/Market.vue'),
    meta: { title: '市场行情', subtitle: '快速查看主要指数最新收盘表现', icon: 'DataLine' },
  },
  {
    path: '/factors',
    name: 'factors',
    component: () => import('../views/Factors.vue'),
    meta: { title: '因子分析', subtitle: '横向比较技术因子、IC 与热力图', icon: 'MagicStick' },
  },
  {
    path: '/backtest',
    name: 'backtest',
    component: () => import('../views/Backtest.vue'),
    meta: { title: '回测报告', subtitle: '展示净值、回撤、胜率与组合表现', icon: 'Histogram' },
  },
  {
    path: '/live',
    name: 'live',
    component: () => import('../views/Live.vue'),
    meta: { title: '实盘接入', subtitle: '连接券商接口并观察实盘执行链路', icon: 'OfficeBuilding' },
  },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
