<template>
  <article class="entry">
    <p class="muted small">{{ entry.ticker || 'All companies' }}</p>
    <h2>{{ entry.question }}</h2>

    <p v-if="entry.pending" class="muted" role="status">Searching the filings…</p>
    <p v-else-if="entry.error" class="error">{{ entry.error }}</p>

    <div v-else class="columns">
      <div>
        <div class="answer" v-html="html" @click="onCitation" />
        <button class="link copy" @click="copy">{{ copied ? 'Copied' : 'Copy answer' }}</button>
      </div>

      <aside v-if="entry.sources?.length" aria-label="Excerpts">
        <ol>
          <li v-for="(s, i) in entry.sources" :id="`${prefix}-${i + 1}`" :key="i" :class="{ active: active === i + 1 }">
            <p class="source-head">{{ i + 1 }}. {{ s.ticker }} 10-K, {{ s.date }}</p>
            <p :class="['excerpt', !open.has(i + 1) && 'clamped']">{{ s.text }}</p>
            <button v-if="s.text?.length > 180" class="link" @click="toggle(i + 1)">{{ open.has(i + 1) ? 'show less' : 'show more' }}</button>
          </li>
        </ol>
      </aside>
    </div>
  </article>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { renderAnswer } from '../markdown.js'

const props = defineProps({ entry: { type: Object, required: true } })

const prefix = `source-${props.entry.id}`
const html = computed(() => renderAnswer(props.entry.answer ?? '', props.entry.sources?.length ?? 0, prefix))
const open = reactive(new Set())
const active = ref(null)
const copied = ref(false)

function toggle(n) {
  if (!open.delete(n)) open.add(n)
}

function onCitation(event) {
  const link = event.target.closest('a[data-source]')
  if (!link) return
  event.preventDefault()
  const n = Number(link.dataset.source)
  active.value = n
  open.add(n)
  document.getElementById(`${prefix}-${n}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
}

async function copy() {
  try {
    await navigator.clipboard.writeText(props.entry.answer)
    copied.value = true
    setTimeout(() => { copied.value = false }, 2000)
  } catch {
    // clipboard unavailable (plain http or permission denied)
  }
}
</script>

<style scoped>
.entry { border-top: 1px solid var(--rule); margin-top: 20px; padding-top: 20px; }
.columns { display: grid; grid-template-columns: minmax(0, 1fr) 280px; gap: 36px; align-items: start; }
.answer { overflow-wrap: break-word; overflow-x: auto; }
.answer :deep(p), .answer :deep(ul), .answer :deep(ol), .answer :deep(table) { margin-bottom: 14px; }
.answer :deep(ul), .answer :deep(ol) { padding-left: 22px; }
.answer :deep(sup a) { color: var(--accent); font-weight: 600; text-decoration: none; padding: 0 1px; }
.copy { margin-top: 4px; }
aside { border-left: 1px solid var(--rule); font-size: 14px; line-height: 1.5; color: var(--soft); }
aside ol { list-style: none; }
aside li { padding: 0 0 4px 12px; margin-bottom: 14px; border-left: 3px solid transparent; margin-left: -2px; }
aside li.active { border-left-color: var(--accent); color: var(--ink); }
.source-head { font-weight: 600; }
.excerpt { font-style: italic; white-space: pre-line; overflow-wrap: anywhere; }
.clamped { display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
@media (max-width: 760px) {
  .columns { grid-template-columns: minmax(0, 1fr); gap: 20px; }
}
</style>
