import { onMounted, onUnmounted, ref } from 'vue'
import { fetchSearchResults } from './api'

/** Search state that follows the address bar: /?q=zebra&page=2 */
export function useSearch() {
  const query = ref('')
  const page = ref(1)
  const data = ref(null)
  const error = ref('')
  let request = null

  async function load() {
    const params = new URLSearchParams(location.search)
    query.value = params.get('q')?.trim() ?? ''
    page.value = Math.max(1, parseInt(params.get('page'), 10) || 1)
    document.title = query.value ? `${query.value} - dotsearch` : 'dotsearch'

    // Drop the previous search so a slow answer can't replace a newer one
    request?.abort()
    data.value = null
    error.value = ''
    if (!query.value) return

    const current = (request = new AbortController())
    try {
      const result = await fetchSearchResults(query.value, page.value, current.signal)
      if (current === request) data.value = result
    } catch (err) {
      if (!current.signal.aborted) error.value = err.message
    }
  }

  function go(newQuery, newPage = 1) {
    const params = new URLSearchParams()
    if (newQuery.trim()) params.set('q', newQuery.trim())
    if (newPage > 1) params.set('page', newPage)
    const search = params.toString()
    history.pushState(null, '', search ? `/?${search}` : '/')
    window.scrollTo(0, 0)
    load()
  }

  onMounted(() => {
    window.addEventListener('popstate', load)
    load()
  })
  onUnmounted(() => window.removeEventListener('popstate', load))

  return { query, page, data, error, go }
}
