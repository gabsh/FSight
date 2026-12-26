<template>
  <form @submit.prevent="submit">
    <div class="ask">
      <textarea id="question" v-model="question" rows="1" maxlength="2000" aria-label="Your question" :disabled="loading" :placeholder="placeholder" @keydown.enter.exact.prevent="submit" />
      <button :disabled="loading || !question.trim()">{{ loading ? 'Searching…' : 'Ask' }}</button>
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
import { ALL_COMPANIES, NAMES, TICKER_EXAMPLES } from '../constants.js'

const props = defineProps({ loading: Boolean, ticker: { type: String, required: true } })
const emit = defineEmits(['search'])

const question = ref('')
const placeholder = computed(() => props.ticker === ALL_COMPANIES ? 'Ask about the five companies…' : `Ask about ${NAMES[props.ticker]}…`)

function submit() {
  const q = question.value.trim()
  if (!q || props.loading) return
  emit('search', { question: q, ticker: props.ticker === ALL_COMPANIES ? null : props.ticker })
  question.value = ''
}
</script>

<style scoped>
.ask { display: flex; border: 1.5px solid var(--ink); background: var(--field); border-radius: 4px; }
textarea { flex: 1; min-width: 0; border: none; background: none; resize: none; padding: 13px 16px; font-size: 16px; field-sizing: content; max-height: 160px; }
.ask button { border: 0; background: var(--ink); color: var(--paper); padding: 0 26px; font-weight: 600; font-size: 14px; cursor: pointer; }
.ask button:disabled { opacity: .55; cursor: default; }
.suggestions { list-style: none; display: flex; flex-wrap: wrap; gap: 4px 20px; margin: 10px 0 30px; }
.suggestions .link { text-align: left; }
</style>
