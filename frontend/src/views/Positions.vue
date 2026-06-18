<script setup>
import { computed } from 'vue'
import { api } from '../api'
import { useApiData } from '../composables/useApiData'
import { money, pct, pnlClass } from '../utils/format'
import EChart from '../components/EChart.vue'

const { data: positions, loading } = useApiData(api.positions, [])

const pnlCls = row => pnlClass(row.pnl)

const donutOption = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
  legend: { bottom: 0, textStyle: { color: '#96a0af' } },
  color: ['#69d6b9', '#f5b55e', '#7da7f9', '#c189f7', '#ff8f70', '#8bd17c'],
  series: [{
    type: 'pie',
    radius: ['48%', '72%'],
    center: ['50%', '44%'],
    data: positions.value.map(p => ({ name: p.code, value: +(p.qty * p.avg_price).toFixed(0) })),
    label: { color: '#c8d0d9' },
    itemStyle: { borderColor: '#191e25', borderWidth: 2 },
  }],
}))
</script>

<template>
  <div v-loading="loading" class="page-stack">
    <el-empty v-if="!loading && !positions.length" description="当前无持仓" />
    <div v-else class="content-grid">
      <section>
        <div class="section-title">当前持仓明细</div>
        <el-table :data="positions" stripe>
          <el-table-column prop="code" label="代码" width="110" />
          <el-table-column label="数量" width="120"><template #default="{ row }">{{ row.qty.toFixed(2) }}</template></el-table-column>
          <el-table-column label="成本价" width="120"><template #default="{ row }">{{ money(row.avg_price, 3) }}</template></el-table-column>
          <el-table-column label="现价" width="120"><template #default="{ row }">{{ money(row.cur_price, 3) }}</template></el-table-column>
          <el-table-column label="市值" min-width="130"><template #default="{ row }">{{ money(row.market_value) }}</template></el-table-column>
          <el-table-column label="盈亏" min-width="130">
            <template #default="{ row }"><span :class="pnlCls(row)">{{ money(row.pnl) }}</span></template>
          </el-table-column>
          <el-table-column label="盈亏%" width="110">
            <template #default="{ row }"><span :class="pnlCls(row)">{{ pct(row.pnl_pct) }}</span></template>
          </el-table-column>
        </el-table>
      </section>

      <section>
        <div class="section-title">持仓分布</div>
        <EChart :option="donutOption" height="340px" />
      </section>
    </div>
  </div>
</template>
