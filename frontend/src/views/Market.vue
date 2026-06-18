<script setup>
import { computed } from 'vue'
import { api } from '../api'
import { useApiData } from '../composables/useApiData'
import { num, pnlClass, arrow as arrowOf } from '../utils/format'
import MetricCard from '../components/MetricCard.vue'

const { data: indices, loading } = useApiData(api.marketIndices, [])

const chg = r => (r.pct_chg || 0) * 100
const cls = r => pnlClass(chg(r))
const arrow = r => arrowOf(chg(r))
const dataDate = computed(() => indices.value[0]?.trade_date || '')
</script>

<template>
  <div v-loading="loading" class="page-stack">
    <el-empty
      v-if="!loading && !indices.length"
      description="暂无行情数据，请先运行: python main.py update"
    />
    <template v-else>
      <div class="toolbar">
        <div>
          <div class="section-title">主要指数</div>
          <p class="data-note">最新收盘表现，数据日期: {{ dataDate || '-' }}</p>
        </div>
      </div>

      <div class="metric-grid cols-dynamic">
        <MetricCard
          v-for="r in indices"
          :key="r.code"
          :label="r.name"
          :value="num(r.close, 2)"
          :sub="`${arrow(r)} ${chg(r).toFixed(2)}%`"
          :subClass="cls(r)"
        />
      </div>
    </template>
  </div>
</template>
