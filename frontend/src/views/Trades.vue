<script setup>
import { ref, computed } from 'vue'
import { api } from '../api'
import { useApiData } from '../composables/useApiData'
import { money } from '../utils/format'
import MetricCard from '../components/MetricCard.vue'

const { data: trades, loading } = useApiData(() => api.trades(50), [])
const filter = ref('全部')

const buys = computed(() => trades.value.filter(t => t.signal === 'BUY').length)
const sells = computed(() => trades.value.filter(t => t.signal === 'SELL').length)
const totalComm = computed(() => trades.value.reduce((s, t) => s + (t.commission || 0), 0))
const filtered = computed(() =>
  filter.value === '全部' ? trades.value : trades.value.filter(t => t.signal === filter.value))
</script>

<template>
  <div v-loading="loading" class="page-stack">
    <el-empty v-if="!loading && !trades.length" description="暂无交易记录" />
    <template v-else>
      <div class="metric-grid">
        <MetricCard label="总交易数" :value="trades.length" />
        <MetricCard label="买入" :value="buys" sub="笔" subClass="up" />
        <MetricCard label="卖出" :value="sells" sub="笔" subClass="down" />
        <MetricCard label="累计佣金" :value="money(totalComm, 2)" />
      </div>

      <section>
        <div class="toolbar">
          <div>
            <div class="section-title">成交流水</div>
            <p class="data-note">最近 50 笔交易记录</p>
          </div>
          <el-radio-group v-model="filter">
            <el-radio-button label="全部" />
            <el-radio-button label="BUY" />
            <el-radio-button label="SELL" />
          </el-radio-group>
        </div>

        <el-table :data="filtered" stripe>
          <el-table-column prop="date" label="日期" width="120" />
          <el-table-column prop="code" label="代码" width="110" />
          <el-table-column label="方向" width="90">
            <template #default="{ row }">
              <el-tag :type="row.signal === 'BUY' ? 'success' : 'danger'" effect="dark">{{ row.signal }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="110"><template #default="{ row }">{{ row.quantity.toFixed(2) }}</template></el-table-column>
          <el-table-column label="价格" width="110"><template #default="{ row }">{{ money(row.price, 3) }}</template></el-table-column>
          <el-table-column label="金额" min-width="130"><template #default="{ row }">{{ money(row.amount) }}</template></el-table-column>
          <el-table-column label="佣金" width="110"><template #default="{ row }">{{ money(row.commission) }}</template></el-table-column>
          <el-table-column prop="execution_status" label="状态" width="130" />
          <el-table-column prop="notes" label="备注" min-width="180" show-overflow-tooltip />
        </el-table>
      </section>
    </template>
  </div>
</template>
