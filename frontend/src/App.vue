<script setup>
import { ref, computed, onMounted, onUnmounted, provide } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()
const menus = router.getRoutes().filter(r => r.meta?.title)

const clock = ref('')
let clockTimer = null

// 自动刷新: 用一个递增的 key 通知子页面重新拉取
const refreshTick = ref(0)
provide('refreshTick', refreshTick)
const autoRefresh = ref(false)
const interval = ref(10)
let refreshTimer = null

function manualRefresh() {
  refreshTick.value++
}

function setupAutoRefresh() {
  if (refreshTimer) clearInterval(refreshTimer)
  if (autoRefresh.value) {
    refreshTimer = setInterval(() => refreshTick.value++, interval.value * 1000)
  }
}

const currentTitle = computed(() => route.meta?.title || '总览')
const currentSubtitle = computed(() => route.meta?.subtitle || '实时观察账户、策略与风险状态')

onMounted(() => {
  const tick = () => {
    const d = new Date()
    clock.value = d.toLocaleString('zh-CN', { hour12: false })
  }
  tick()
  clockTimer = setInterval(tick, 1000)
})

onUnmounted(() => {
  clearInterval(clockTimer)
  if (refreshTimer) clearInterval(refreshTimer)
})
</script>

<template>
  <el-container class="app-shell">
    <el-aside width="252px" class="sidebar">
      <div class="brand">
        <div class="brand-mark">Q</div>
        <div>
          <div class="brand-title">Quant System</div>
          <div class="brand-subtitle">交易研究工作台</div>
        </div>
      </div>

      <el-menu
        class="side-menu"
        :default-active="route.path"
        router
        background-color="transparent"
        text-color="#96a0af"
        active-text-color="#f5f7fa"
      >
        <el-menu-item v-for="m in menus" :key="m.path" :index="m.path">
          <el-icon><component :is="m.meta.icon" /></el-icon>
          <span>{{ m.meta.title }}</span>
        </el-menu-item>
      </el-menu>

      <div class="sidebar-footer">
        <div class="status-dot"></div>
        <div>
          <div class="status-title">Paper Trading</div>
          <div class="status-subtitle">本地数据源</div>
        </div>
      </div>
    </el-aside>

    <el-container class="workspace">
      <el-header class="top-bar">
        <div class="title-block">
          <div class="eyebrow">Quant Terminal</div>
          <div class="title">{{ currentTitle }}</div>
          <div class="subtitle">{{ currentSubtitle }}</div>
        </div>

        <div class="controls">
          <div class="auto-refresh">
            <el-switch v-model="autoRefresh" @change="setupAutoRefresh" />
            <span class="ctl-label">自动刷新</span>
          </div>
          <el-select
            v-model="interval"
            size="small"
            class="interval-select"
            :disabled="!autoRefresh"
            @change="setupAutoRefresh"
          >
            <el-option :value="5" label="5 秒" />
            <el-option :value="10" label="10 秒" />
            <el-option :value="30" label="30 秒" />
            <el-option :value="60" label="60 秒" />
          </el-select>
          <el-button size="small" type="primary" class="refresh-btn" @click="manualRefresh">
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
          <div class="clock">
            <el-icon><Clock /></el-icon>
            {{ clock }}
          </div>
        </div>
      </el-header>

      <el-main class="content">
        <router-view :key="route.path" />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.app-shell {
  height: 100vh;
  min-height: 100vh;
  overflow: hidden;
  background: var(--bg);
}

.sidebar {
  flex: 0 0 252px;
  display: flex;
  flex-direction: column;
  background: var(--sidebar);
  border-right: 1px solid var(--border);
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 84px;
  padding: 18px 20px;
  border-bottom: 1px solid var(--border);
}

.brand-mark {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border: 1px solid rgba(105, 214, 185, 0.42);
  border-radius: 8px;
  color: var(--accent);
  background: rgba(105, 214, 185, 0.1);
  font-weight: 800;
}

.brand-title {
  color: var(--text);
  font-size: 16px;
  font-weight: 760;
  line-height: 1.2;
}

.brand-subtitle {
  margin-top: 4px;
  color: var(--text-muted);
  font-size: 12px;
}

.side-menu {
  flex: 1;
  padding: 12px;
  border-right: none;
}

.side-menu :deep(.el-menu-item) {
  height: 42px;
  margin: 4px 0;
  border-radius: 8px;
  color: var(--text-muted);
}

.side-menu :deep(.el-menu-item:hover) {
  background: rgba(255, 255, 255, 0.04);
  color: var(--text);
}

.side-menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(105, 214, 185, 0.18), rgba(245, 181, 94, 0.08));
  box-shadow: inset 3px 0 0 var(--accent);
}

.sidebar-footer {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 12px;
  padding: 14px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.025);
}

.status-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--up);
  box-shadow: 0 0 0 4px rgba(66, 211, 146, 0.12);
}

.status-title {
  color: var(--text);
  font-size: 13px;
  font-weight: 650;
}

.status-subtitle {
  margin-top: 2px;
  color: var(--text-muted);
  font-size: 12px;
}

.workspace {
  flex: 1 1 auto;
  height: 100vh;
  min-height: 0;
  width: calc(100vw - 252px);
  min-width: 0;
  overflow: hidden;
}

.top-bar {
  flex: 0 0 auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: auto;
  min-height: 84px;
  max-width: 100%;
  padding: 14px 24px;
  background: rgba(23, 27, 33, 0.84);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--border);
}

.title-block {
  min-width: 220px;
}

.eyebrow {
  color: var(--accent-2);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
}

.top-bar .title {
  margin-top: 3px;
  color: var(--text);
  font-size: 22px;
  font-weight: 760;
  line-height: 1.2;
}

.subtitle {
  margin-top: 4px;
  color: var(--text-muted);
  font-size: 13px;
}

.controls {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}

.auto-refresh,
.clock {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.03);
}

.ctl-label,
.clock {
  color: var(--text-muted);
  font-size: 13px;
}

.interval-select {
  width: 92px;
}

.refresh-btn {
  min-width: 76px;
}

.content {
  flex: 1 1 auto;
  height: 0;
  min-height: 0;
  min-width: 0;
  max-width: 100%;
  overflow-x: hidden;
  overflow-y: scroll;
  padding: 22px 24px 28px;
  background:
    linear-gradient(180deg, rgba(105, 214, 185, 0.04), transparent 260px),
    var(--bg);
}

@media (max-width: 980px) {
  .app-shell {
    display: block;
  }

  .sidebar {
    flex: none;
    width: 100% !important;
    min-height: auto;
  }

  .brand {
    min-height: 70px;
  }

  .side-menu {
    display: flex;
    overflow-x: auto;
    padding: 8px 12px 12px;
  }

  .side-menu :deep(.el-menu) {
    display: flex;
  }

  .side-menu :deep(.el-menu-item) {
    flex: 0 0 auto;
    padding: 0 14px;
  }

  .sidebar-footer {
    display: none;
  }

  .top-bar {
    align-items: flex-start;
    flex-direction: column;
    gap: 14px;
  }

  .controls {
    justify-content: flex-start;
  }

  .content {
    height: auto;
    max-width: 100%;
    overflow: visible;
    padding: 16px;
  }
}
</style>
