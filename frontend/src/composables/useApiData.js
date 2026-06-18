import { ref, inject, watch, onMounted } from 'vue'

// 统一的"加载 + 自动刷新"样板:
//   const { data, loading } = useApiData(api.positions, [])
// fetcher: 返回 Promise 的取数函数; initial: 初始值
export function useApiData(fetcher, initial = null) {
  const data = ref(initial)
  const loading = ref(true)
  const refreshTick = inject('refreshTick', ref(0))

  async function load() {
    loading.value = true
    try {
      data.value = await fetcher()
    } finally {
      loading.value = false
    }
  }

  onMounted(load)
  watch(refreshTick, load)

  return { data, loading, reload: load }
}
