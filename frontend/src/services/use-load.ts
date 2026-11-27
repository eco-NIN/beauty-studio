import { ref, shallowRef } from 'vue'

export function useLoad<T>(initial: T) {
  const data = shallowRef<T>(initial)
  const loading = ref(true)
  const error = ref('')
  let version = 0

  async function load(fetchData: () => Promise<T>) {
    const current = ++version
    loading.value = true
    error.value = ''
    try {
      const result = await fetchData()
      if (current === version) data.value = result
    } catch (cause) {
      if (current === version) {
        error.value = cause instanceof Error ? cause.message : '暂时无法加载，请重试。'
      }
    } finally {
      if (current === version) loading.value = false
    }
  }

  return { data, loading, error, load }
}
