<template>
  <form @submit.prevent="submit">
    <div class="row companies" role="group" aria-label="Company">
      <button v-for="c in choices" :key="c.value" type="button" :class="['btn', ticker === c.value && 'active']" :aria-pressed="ticker === c.value" @click="ticker = c.value">{{ c.label }}</button>
    </div>
    <p v-if="yearRange" class="muted small">Filings from {{ yearRange }}</p>

    <label class="label" for="question">Your question</label>
    <textarea id="question" v-model="question" rows="2" :disabled="loading" placeholder="Type your question and press Enter" @keydown.enter.exact.prevent="submit" />

    <div class="row">
      <button class="btn primary" :disabled="loading || !question.trim()">{{ loading ? 'Searching…' : 'Ask' }}</button>
    </div>

    <ul class="suggestions">
      <li v-for="example in TICKER_EXAMPLES[ticker]" :key="example">
        <button type="button" class="link" :disabled="loading" @click="question = example">{{ example }}</button>
      </li>
    </ul>
  </form>
</template>

<script setup>
import { ref, computed } from 'vue'
import { COMPANIES, ALL_COMPANIES, TICKER_EXAMPLES } from '../constants.js'

const props = defineProps({ loading: Boolean, dates: { type: Object, default: () => ({}) } })
const emit = defineEmits(['search'])

const choices = [{ value: ALL_COMPANIES, label: 'All companies' }, ...COMPANIES.map(c => ({ value: c, label: c }))]
const ticker = ref('AAPL')
const question = ref('')
const yearRange = computed(() => {
  const years = props.dates[ticker.value]
  if (!years?.length) return ''
  const first = Math.min(...years)
  const last = Math.max(...years)
  return first === last ? `${first}` : `${first} to ${last}`
})

function submit() {
  const q = question.value.trim()
  if (!q || props.loading) return
  emit('search', { question: q, ticker: ticker.value === ALL_COMPANIES ? null : ticker.value })
  question.value = ''
}
</script>

<style scoped>
.companies { margin-bottom: 8px; }
.label { margin-top: 14px; }
textarea { margin-bottom: 10px; }
.suggestions { list-style: none; margin-top: 12px; }
.suggestions .link { text-align: left; }
</style>
