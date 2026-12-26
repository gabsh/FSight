export async function getDates() {
  const res = await fetch('/dates')
  if (!res.ok) return { dates: {}, passages: 0 }
  return { dates: await res.json(), passages: Number(res.headers.get('X-Passages')) || 0 }
}

export async function search(question, ticker) {
  const res = await fetch('/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, ticker: ticker || null }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(typeof err.detail === 'string' ? err.detail : `HTTP ${res.status}`)
  }
  return res.json()
}
