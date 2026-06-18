<script setup>
import { computed } from 'vue'
import { api } from '../api'
import { useApiData } from '../composables/useApiData'
import MetricCard from '../components/MetricCard.vue'

const { data: signals, loading } = useApiData(api.signals, [])

const buys = computed(() => signals.value.filter(s => s.signal === 'BUY').length)
const sells = computed(() => signals.value.filter(s => s.signal === 'SELL').length)
</script>

<template>
  <div v-loading="loading" class="page-stack">
    <el-empty v-if="!loading && !signals.length" description="暂无信号，请先运行: python main.py signals" />
    <template v-else>
      <div class="metric-grid cols-3">
        <MetricCard label="信号总数" :value="signals.length" />
        <MetricCard label="买入信号" :value="buys" sub="BUY" subClass="up" />
        <MetricCard label="卖出信号" :value="sells" sub="SELL" subClass="down" />
      </div>

      <section>
        <div class="section-title">最新策略信号</div>
        <el-table :data="signals" stripe>
          <el-table-column prop="trade_date" label="日期" width="120" />
          <el-table-column prop="code" label="代码" width="110" />
          <el-table-column label="信号" width="100">
            <template #default="{ row }">
              <el-tag :type="row.signal === 'BUY' ? 'success' : 'danger'" effect="dark">{{ row.signal }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="strategy" label="策略" min-width="140" />
          <el-table-column label="评分" width="110">
            <template #default="{ row }">{{ row.score?.toFixed(4) }}</template>
          </el-table-column>
          <el-table-column prop="reason" label="理由" min-width="260" show-overflow-tooltip />
        </el-table>
      </section>
    </template>
  </div>
</template>
