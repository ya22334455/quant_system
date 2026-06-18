import axios from 'axios'

const http = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

export const api = {
  accountSummary: () => http.get('/account/summary').then(r => r.data),
  accountSnapshot: () => http.get('/account/snapshot').then(r => r.data),
  positions: () => http.get('/positions').then(r => r.data),
  trades: (limit = 50) => http.get('/trades', { params: { limit } }).then(r => r.data),
  signals: () => http.get('/signals').then(r => r.data),
  riskEvents: () => http.get('/risk/events').then(r => r.data),
  marketIndices: () => http.get('/market/indices').then(r => r.data),
}
