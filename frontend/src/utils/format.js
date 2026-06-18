// 通用格式化函数，各视图共用。

export const money = (n, d = 0) =>
  n == null ? '-' : '¥' + Number(n).toLocaleString('zh-CN', { maximumFractionDigits: d })

export const num = (n, d = 2) =>
  n == null ? '-' : Number(n).toLocaleString('zh-CN', { minimumFractionDigits: d, maximumFractionDigits: d })

export const pct = (n, d = 2) => (Number(n || 0) * 100).toFixed(d) + '%'

export const pnlClass = v => (v > 0 ? 'up' : v < 0 ? 'down' : 'flat')

export const arrow = v => (v > 0 ? '▲' : v < 0 ? '▼' : '—')
