<script setup>
import { api } from '../api'
import { useApiData } from '../composables/useApiData'
import MetricCard from '../components/MetricCard.vue'
import Placeholder from '../components/Placeholder.vue'

const { data: events, loading } = useApiData(api.riskEvents, [])

const cnt = status => events.value.filter(e => e.execution_status === status).length
</script>

<template>
  <div v-loading="loading" class="page-stack">
    <template v-if="!loading && !events.length">
      <el-alert
        title="无风控事件，系统运行正常"
        type="success"
        effect="dark"
        :closable="false"
        show-icon
      />
      <Placeholder
        icon="Lock"
        title="风控事件流"
        sub="止损、止盈、熔断触发和执行异常记录将在此实时展示。"
        badge="运行正常"
      />
    </template>

    <template v-else>
      <div class="metric-grid">
        <MetricCard label="总事件" :value="events.length" />
        <MetricCard label="部分成交" :value="cnt('PARTIAL')" />
        <MetricCard label="已取消" :value="cnt('CANCELLED')" subClass="down" />
        <MetricCard label="待处理" :value="cnt('PENDING')" />
      </div>

      <section>
        <div class="section-title">风控 / 执行异常事件</div>
        <el-table :data="events" stripe>
          <el-table-column prop="date" label="日期" width="120" />
          <el-table-column prop="code" label="代码" width="110" />
          <el-table-column prop="planned_signal" label="计划信号" width="120" />
          <el-table-column prop="actual_quantity" label="实际数量" width="130" />
          <el-table-column prop="execution_status" label="状态" width="130" />
          <el-table-column prop="notes" label="备注" min-width="220" show-overflow-tooltip />
        </el-table>
      </section>
    </template>
  </div>
</template>
