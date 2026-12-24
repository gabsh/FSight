import { marked } from 'marked'
import DOMPurify from 'dompurify'

const CITATION = /\[(\d+(?:\s*,\s*\d+)*)\]/g

// Numbers of the excerpts the answer actually cites.
export function citedSources(answer, count) {
  const numbers = [...answer.matchAll(CITATION)].flatMap(m => m[1].split(',').map(Number))
  return new Set(numbers.filter(n => n >= 1 && n <= count))
}

// Turns "[2]" into a link to the second excerpt. Numbers that match no excerpt stay as text.
function linkCitations(text, count, prefix) {
  return text.replace(CITATION, (match, list) => {
    const numbers = list.split(',').map(Number)
    if (!numbers.every(n => n >= 1 && n <= count)) return match
    return numbers.map(n => `<sup><a href="#${prefix}-${n}" data-source="${n}">${n}</a></sup>`).join(' ')
  })
}

// The answer comes from a language model, so it is sanitised before being injected.
export function renderAnswer(answer, sourceCount, prefix) {
  const html = marked.parse(linkCitations(answer, sourceCount, prefix), { breaks: true })
  return DOMPurify.sanitize(html, { FORBID_TAGS: ['img', 'style', 'form', 'input'] })
}
