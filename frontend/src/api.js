export async function fetchSearchResults(query, page, signal) {
  const params = new URLSearchParams({ q: query, page })
  const response = await fetch(`/api/search?${params}`, { signal })
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    throw new Error(data?.error || 'Could not reach the search server.')
  }
  return data
}
