<script setup>
defineProps({
  label: String,
  value: [String, Number],
  sub: { type: String, default: '' },
  subClass: { type: String, default: 'flat' },
})
</script>

<template>
  <div class="metric-card" :class="subClass">
    <div class="label">{{ label }}</div>
    <div class="value">{{ value }}</div>
    <div v-if="sub" class="sub" :class="subClass">{{ sub }}</div>
  </div>
</template>
