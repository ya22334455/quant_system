<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  option: { type: Object, required: true },
  height: { type: String, default: '320px' },
})

const el = ref(null)
let chart = null

function render() {
  if (!chart && el.value) chart = echarts.init(el.value, 'dark')
  if (chart) chart.setOption(props.option, true)
}

function resize() { chart && chart.resize() }

onMounted(() => {
  render()
  window.addEventListener('resize', resize)
})
onUnmounted(() => {
  window.removeEventListener('resize', resize)
  chart && chart.dispose()
})
watch(() => props.option, render, { deep: true })
</script>

<template>
  <div class="chart-box">
    <div ref="el" :style="{ height, width: '100%' }"></div>
  </div>
</template>
