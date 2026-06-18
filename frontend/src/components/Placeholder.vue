<script setup>
defineProps({
  icon: { type: String, default: 'DataAnalysis' },
  title: String,
  sub: String,
  badge: { type: String, default: '待接入' },
})
</script>

<template>
  <div class="placeholder">
    <div>
      <div class="icon">
        <el-icon><component :is="icon" /></el-icon>
      </div>
      <div class="ph-title">{{ title }}</div>
      <div class="ph-sub">{{ sub }}</div>
      <div class="badge">{{ badge }}</div>
    </div>
  </div>
</template>
