<template>
  <header class="masthead">
    <span class="brand">FSight</span>
    <span class="tagline">Annual reports, read and cited</span>
    <span v-if="stats.filings" class="stats">
      <span><b>{{ stats.filings }}</b> filings</span>
      <span v-if="passages"><b>{{ passages.toLocaleString('en-US') }}</b> passages</span>
      <span><b>{{ stats.years }}</b></span>
    </span>
    <a class="aside-link" href="https://mlens.fr">mlens →</a>
    <button class="mode" @click="toggleTheme">{{ theme === 'dark' ? 'Light mode' : 'Dark mode' }}</button>
  </header>

  <main>
    <nav class="rail" aria-label="Company">
      <h3 class="kicker">Coverage</h3>
      <div class="companies">
        <button v-for="c in choices" :key="c.value" :class="['co', ticker === c.value && 'on']" :aria-pressed="ticker === c.value" @click="ticker = c.value">
          {{ c.label }} <span>{{ c.tag }}</span>
        </button>
      </div>
      <p v-if="yearRange" class="muted small">Filings from {{ yearRange }}</p>

      <div v-if="history.length" class="notes">
        <h3 class="kicker">Your notes</h3>
        <ul>
          <li v-for="entry in newestFirst" :key="entry.id">
            <button :class="{ current: current?.id === entry.id }" :title="entry.question" @click="selected = entry.id">{{ entry.question }}</button>
          </li>
        </ul>
        <p class="muted small">Kept in this browser. <button class="link" :disabled="loading" @click="history = []">clear</button></p>
      </div>

      <OtherProject />
    </nav>

    <section class="desk">
      <SearchForm :loading="loading" :ticker="ticker" @search="handleSearch" />
      <AnswerEntry v-if="current" :entry="current" :dates="dates" @cite="n => sourceList.show(n)" />
      <p v-else class="intro">Ask about the 10-K annual filings of Apple, Microsoft, Alphabet, Amazon and Meta. Each answer comes with the excerpts it was written from.</p>

      <p class="warning">Experimental. Answers and figures are AI-generated and can be wrong or incomplete. Do not use them for financial, legal or investment decisions; check the original SEC filings.</p>
      <details class="about">
        <summary>About this project</summary>
        <p>FSight is a retrieval-augmented generation pipeline over SEC EDGAR 10-K filings. Annual reports include prior-year comparisons, so information from earlier periods may also be found.</p>
        <p>Voyage AI voyage-4-large and rerank-3, OpenAI gpt-6-luna, Qdrant, FastAPI, Vue 3, k3s and GitHub Actions. <a href="https://github.com/gabsh/FSight" target="_blank" rel="noopener">Source on GitHub</a>.</p>
      </details>
    </section>

    <SourceList ref="sourceList" :entry="current" />
  </main>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import SearchForm from './components/SearchForm.vue'
import AnswerEntry from './components/AnswerEntry.vue'
import SourceList from './components/SourceList.vue'
import OtherProject from './components/OtherProject.vue'
import { theme, toggleTheme } from './theme.js'
import { search, getDates } from './api.js'
import { COMPANIES, ALL_COMPANIES, NAMES, HISTORY_KEY, HISTORY_LIMIT } from './constants.js'

function loadHistory() {
  try {
    const saved = JSON.parse(localStorage.getItem(HISTORY_KEY))
    return Array.isArray(saved) ? saved.filter(e => e?.answer) : []
  } catch {
    return []
  }
}

const history = ref(loadHistory())
const loading = ref(false)
const dates = ref({})
const passages = ref(0)
const ticker = ref('AAPL')
const selected = ref(null)
const sourceList = ref(null)

const newestFirst = computed(() => [...history.value].reverse())
const current = computed(() => history.value.find(e => e.id === selected.value) ?? newestFirst.value[0] ?? null)

const choices = [
  ...COMPANIES.map(c => ({ value: c, label: NAMES[c], tag: c })),
  { value: ALL_COMPANIES, label: 'All companies', tag: COMPANIES.length },
]
const range = years => {
  if (!years?.length) return ''
  const first = Math.min(...years)
  const last = Math.max(...years)
  return first === last ? `${first}` : `${first}–${last}`
}
const yearRange = computed(() => range(dates.value[ticker.value]))
const stats = computed(() => {
  const years = Object.values(dates.value).flat()
  return { filings: years.length, years: range(years) }
})

// Only answered questions are saved.
watch(history, entries => {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(entries.filter(e => e.answer).slice(-HISTORY_LIMIT)))
  } catch {
    // storage full or disabled: the page still works without history
  }
}, { deep: true })

onMounted(async () => {
  const info = await getDates().catch(() => null)
  if (info) ({ dates: dates.value, passages: passages.value } = info)
})

async function handleSearch({ question, ticker }) {
  loading.value = true
  const id = Date.now()
  history.value.push({ id, question, ticker, pending: true })
  selected.value = id
  const entry = history.value[history.value.length - 1]
  try {
    const { answer, sources, figures } = await search(question, ticker)
    Object.assign(entry, { answer, sources, figures, pending: false })
  } catch (e) {
    Object.assign(entry, { error: e.message, pending: false })
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.masthead { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 32px; background: var(--deep); color: #eaf2ee; padding: 15px 32px; }
.brand { font-size: 22px; font-weight: 600; }
.tagline { color: #9fbdb0; font-size: 13px; }
.stats { display: flex; gap: 24px; margin-left: auto; font: 500 13px var(--mono); color: #9fbdb0; }
.stats b { color: #eaf2ee; font-weight: 500; }
.aside-link { font-size: 13px; color: #9fbdb0; margin-left: auto; }
.stats + .aside-link { margin-left: 0; }
.mode { background: none; border: 1px solid #2f5646; border-radius: 4px; color: #9fbdb0; font-size: 12px; padding: 3px 10px; cursor: pointer; }
main { display: grid; grid-template-columns: 220px minmax(0, 1fr) 420px; min-height: calc(100vh - 60px); }
.rail { border-right: 1px solid var(--rule); padding: 28px 20px; min-width: 0; }
.co { display: flex; justify-content: space-between; align-items: center; width: 100%; background: none; border: none; border-radius: 4px; padding: 9px 12px; font-weight: 500; text-align: left; cursor: pointer; }
.co span { font: 400 12px var(--mono); color: var(--soft); margin-left: 10px; }
.co:hover { background: var(--tint); }
.co.on { background: var(--chosen); color: #fff; }
.co.on span { color: #9fbdb0; }
.companies { margin-bottom: 8px; }
.notes ul { list-style: none; margin-bottom: 10px; }
.notes li button { display: block; width: 100%; background: none; border: none; padding: 4px 0; text-align: left; font-size: 13px; cursor: pointer; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; color: var(--soft); }
.notes li button:hover, .notes li button.current { color: var(--ink); }
.notes li button.current { font-weight: 600; }
.desk { padding: 30px 32px 40px; min-width: 0; }
.intro { font: 400 21px/1.55 var(--serif); max-width: 40ch; }
.warning { font-size: 12px; color: var(--soft); border-left: 3px solid var(--accent); padding-left: 10px; margin-top: 40px; max-width: 75ch; }
/* Wide screens: the page stays put and each column scrolls on its own. */
@media (min-width: 1141px) {
  .masthead { flex: none; }
  main { flex: 1; min-height: 0; grid-template-rows: minmax(0, 1fr); }
  .rail, .desk, main > :deep(aside) { overflow-y: auto; overscroll-behavior: contain; }
}
@media (max-width: 1140px) {
  main { grid-template-columns: 200px minmax(0, 1fr); }
  main > :deep(aside) { grid-column: 2; border-top: 1px solid var(--rule); }
  .stats { display: none; }
  .stats + .aside-link { margin-left: auto; }
}
@media (max-width: 720px) {
  main { display: flex; flex-direction: column; }
  .masthead { padding: 13px 16px; }
  .tagline { display: none; }
  .rail { display: contents; }
  .rail > .kicker, .rail > p { display: none; }
  .companies { display: flex; flex-wrap: wrap; gap: 6px; padding: 14px 16px 0; margin: 0; order: 0; }
  .co { width: auto; border: 1px solid var(--line); padding: 4px 10px; font-size: 13px; }
  .co span { display: none; }
  .desk { padding: 16px 16px 28px; order: 1; }
  main > :deep(aside) { order: 2; border-left: none; padding: 22px 16px; }
  .notes { order: 3; padding: 20px 16px 32px; border-top: 1px solid var(--rule); }
  .rail > :deep(.other) { order: 4; margin: 0 16px 28px; }
}
</style>

<style>
@media (min-width: 1141px) {
  #app { display: flex; flex-direction: column; height: 100vh; height: 100dvh; }
}
</style>
