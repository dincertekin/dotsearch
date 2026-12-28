import { onUnmounted, ref } from 'vue'
import { fetchSuggestions } from './api'

const DELAY = 120 // ms to wait for the next key

export function useSuggestions() {
  const suggestions = ref([])
  let timer = null
  let request = null

  function cancel() {
    clearTimeout(timer)
    request?.abort()
  }

  function close() {
    cancel()
    suggestions.value = []
  }

  function load(query) {
    cancel()
    if (!query.trim()) return close()
    timer = setTimeout(async () => {
      const current = (request = new AbortController())
      try {
        const found = await fetchSuggestions(query, current.signal)
        if (!current.signal.aborted) suggestions.value = found
      } catch {
        // Searching works without suggestions
        if (!current.signal.aborted) suggestions.value = []
      }
    }, DELAY)
  }

  onUnmounted(cancel)
  return { suggestions, load, close }
}
