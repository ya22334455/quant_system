<script setup>
import { computed } from 'vue'
import { api } from '../api'
import { useApiData } from '../composables/useApiData'
import { money as fmt, pnlClass, arrow as arrowOf } from '../utils/format'
import MetricCard from '../components/MetricCard.vue'
import EChart from '../components/EChart.vue'

const { data: summary, loading: l1 } = useApiData(api.accountSummary, null)
const { data: snapshot, loading: l2 } = useApiData(api.accountSnapshot, [])
const loading = computed(() => l1.value || l2.value)

const pcls = computed(() => pnlClass(summary.value?.total_pnl || 0))
const arrow = computed(() => arrowOf(summary.value?.total_pnl || 0))

const dates = computed(() => snapshot.value.map(r => r.date))

const axisStyle = {
  axisLine: { lineStyle: { color: '#394351' } },
  axisTick: { lineStyle: { color: '#394351' } },
  axisLabel: { color: '#96a0af' },
}

const gridStyle = { left: 58, right: 18, top: 26, bottom: 32 }

const equityOption = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: { trigger: 'axis' },
  grid: gridStyle,
  xAxis: { type: 'category', data: dates.value, boundaryGap: false, ...axisStyle },
  yAxis: { type: 'value', scale: true, axisLabel: { color: '#96a0af', formatter: v => '¥' + v }, splitLine: { lineStyle: { color: '#2b323c' } } },
  series: [{
    name: '总资产', type: 'line', smooth: true,
    data: snapshot.value.map(r => r.total_value),
    lineStyle: { color: '#69d6b9', width: 2.5 },
    itemStyle: { color: '#69d6b9' },
    areaStyle: { color: 'rgba(105,214,185,0.13)' },
  }],
}))

const pnlOption = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: { trigger: 'axis' },
  grid: gridStyle,
  xAxis: { type: 'category', data: dates.value, boundaryGap: false, ...axisStyle },
  yAxis: { type: 'value', scale: true, axisLabel: { color: '#96a0af' }, splitLine: { lineStyle: { color: '#2b323c' } } },
  series: [{
    name: '盈亏', type: 'line', smooth: true,
    data: snapshot.value.map(r => r.total_pnl),
    lineStyle: { color: '#42d392', width: 2 },
    itemStyle: { color: '#42d392' },
    areaStyle: { color: 'rgba(66,211,146,0.12)' },
  }],
}))

const retOption = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: { trigger: 'axis', valueFormatter: v => Number(v).toFixed(2) + '%' },
  grid: gridStyle,
  xAxis: { type: 'category', data: dates.value, boundaryGap: false, ...axisStyle },
  yAxis: { type: 'value', scale: true, axisLabel: { color: '#96a0af', formatter: '{value}%' }, splitLine: { lineStyle: { color: '#2b323c' } } },
  series: [{
    name: '收益率', type: 'line', smooth: true,
    data: snapshot.value.map(r => (r.total_pnl_pct * 100).toFixed(3)),
    lineStyle: { color: '#f5b55e', width: 2 },
    itemStyle: { color: '#f5b55e' },
    areaStyle: { color: 'rgba(245,181,94,0.12)' },
  }],
}))
</script>

<template>
  <el-empty v-if="!loading && !summary" description="暂无账户数据，请先运行: python main.py execute" />
  <div v-else v-loading="loading" class="page-stack">
    <div class="metric-grid">
      <MetricCard
        label="账户总值"
        :value="fmt(summary?.total_value)"
        :sub="`${arrow} ${((summary?.total_pnl_pct || 0) * 100).toFixed(2)}%`"
        :subClass="pcls"
      />
      <MetricCard
        label="现金余额"
        :value="fmt(summary?.cash)"
        :sub="summary ? `${(summary.cash / summary.total_value * 100).toFixed(1)}% 仓位空闲` : ''"
      />
      <MetricCard
        label="持仓价值"
        :value="fmt(summary?.positions_value)"
        :sub="summary ? `${(summary.positions_value / summary.total_value * 100).toFixed(1)}% 已配置` : ''"
      />
      <MetricCard
        label="累计盈亏"
        :value="fmt(summary?.total_pnl)"
        :sub="`${arrow} ${summary?.num_positions || 0} 个持仓`"
        :subClass="pcls"
      />
    </div>

    <section>
      <div class="section-title">账户净值曲线</div>
      <EChart :option="equityOption" height="360px" />
    </section>

    <div class="split-grid">
      <section>
        <div class="section-title">累计盈亏</div>
        <EChart :option="pnlOption" height="300px" />
      </section>
      <section>
        <div class="section-title">收益率变化</div>
        <EChart :option="retOption" height="300px" />
      </section>
    </div>
  </div>
</template>
