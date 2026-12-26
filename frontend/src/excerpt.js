// Turns an excerpt into paragraphs and tables. Table rows separate their cells with "|".
export function blocks(text) {
  const out = []
  for (const line of (text ?? '').split('\n')) {
    if (!line.trim()) continue
    const last = out[out.length - 1]
    if (line.includes(' | ')) {
      const cells = line.split(' | ').map(c => c.trim())
      if (last?.rows) last.rows.push(cells)
      else out.push({ rows: [cells] })
    } else out.push({ text: line })
  }
  for (const block of out.filter(b => b.rows)) {
    const width = Math.max(...block.rows.map(r => r.length))
    block.rows = block.rows.map((cells) => {
      const missing = Array(width - cells.length).fill('')
      // A header row of years has no label cell: it lines up on the right.
      return /^(19|20)\d\d\b|^Change$/.test(cells[0]) ? [...missing, ...cells] : [...cells, ...missing]
    })
  }
  return out
}

const escape = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

// Splits a string so that the quoted figures can be marked.
export function marked(text, quotes) {
  if (!quotes.length) return [{ text }]
  const pattern = new RegExp(`(?<![\\d.,])(${quotes.map(escape).join('|')})(?!\\d|[.,]\\d)`)
  return text.split(pattern).map((part, i) => ({ text: part, mark: i % 2 === 1 })).filter(p => p.text)
}
