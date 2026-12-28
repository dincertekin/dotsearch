async function get(path, params, signal) {
  const response = await fetch(`${path}?${new URLSearchParams(params)}`, { signal })
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    throw new Error(data?.error || 'Could not reach the search server.')
  }
  return data
}

export const fetchSearchResults = (query, page, signal) => get('/api/search', { q: query, page }, signal)

export const fetchSuggestions = async (query, signal) =>
  (await get('/api/suggest', { q: query }, signal)).suggestions
