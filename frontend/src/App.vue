<template>
  <div class="page">
    <header class="masthead">
      <span class="brand">FSight</span>
      <a class="aside-link" href="https://mlens.fr">See also mlens, reading movie reviews</a>
    </header>

    <p class="lede">Ask about the 10-K annual filings of Apple, Microsoft, Google, Amazon and Meta. Each answer comes with the excerpts it was written from.</p>
    <p class="warning small">Experimental. Answers are AI-generated and can be wrong or incomplete. Do not use them for financial, legal or investment decisions; check the original SEC filings.</p>

    <SearchForm :loading="loading" :dates="dates" @search="handleSearch" />

    <div v-if="history.length" class="row history-bar">
      <span class="muted small">{{ history.length === 1 ? '1 question' : `${history.length} questions` }}, newest first, kept in this browser</span>
      <button class="link" :disabled="loading" @click="history = []">clear</button>
    </div>
    <AnswerEntry v-for="(entry, i) in newestFirst" :key="entry.id" :entry="entry" :latest="i === 0" />

    <details class="about">
      <summary>About this project</summary>
      <p>FSight is a retrieval-augmented generation pipeline over SEC EDGAR 10-K filings. Annual reports include prior-year comparisons, so information from earlier periods may also be found.</p>
      <p>OpenAI text-embedding-3-small, Voyage AI rerank-3, OpenAI gpt-6-luna, Qdrant, FastAPI, Vue 3, k3s and GitHub Actions. <a href="https://github.com/gabsh/FSight" target="_blank" rel="noopener">Source on GitHub</a>.</p>
    </details>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import SearchForm from './components/SearchForm.vue'
import AnswerEntry from './components/AnswerEntry.vue'
import { search, getDates } from './api.js'
import { HISTORY_KEY, HISTORY_LIMIT } from './constants.js'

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
const newestFirst = computed(() => [...history.value].reverse())

// Only answered questions are saved.
watch(history, entries => {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(entries.filter(e => e.answer).slice(-HISTORY_LIMIT)))
  } catch {
    // storage full or disabled: the page still works without history
  }
}, { deep: true })

onMounted(async () => { dates.value = await getDates().catch(() => ({})) })

async function handleSearch({ question, ticker }) {
  loading.value = true
  const id = Date.now()
  history.value.push({ id, question, ticker, pending: true })
  const entry = history.value[history.value.length - 1]
  try {
    const { answer, sources } = await search(question, ticker)
    Object.assign(entry, { answer, sources, pending: false })
  } catch (e) {
    Object.assign(entry, { error: e.message, pending: false })
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.warning { border-left: 3px solid var(--accent); padding-left: 12px; margin: -12px 0 28px; max-width: 75ch; }
.history-bar { margin-top: 40px; }
</style>
