<template>
  <article ref="root" class="entry">
    <p class="muted small">{{ entry.ticker || 'All companies' }}</p>
    <h2 v-if="latest">{{ entry.question }}</h2>
    <h2 v-else>
      <button class="title" :aria-expanded="expanded" @click="expanded = !expanded">{{ expanded ? '▾' : '▸' }} {{ entry.question }}</button>
    </h2>

    <template v-if="latest || expanded">
      <p v-if="entry.pending" class="muted" role="status">Searching the filings…</p>
      <p v-else-if="entry.error" class="error">{{ entry.error }}</p>

      <div v-else class="columns">
        <div>
          <div class="answer" v-html="html" @click="onCitation" />
          <button class="link copy" @click="copy">{{ copied ? 'Copied' : 'Copy answer' }}</button>
        </div>

        <aside v-if="total" aria-label="Excerpts">
          <button class="link mobile-toggle" :aria-expanded="mobileOpen" @click="mobileOpen = !mobileOpen">{{ mobileOpen ? 'Hide excerpts' : 'Show excerpts' }}</button>
          <div :class="['sources', mobileOpen && 'mobile-open']">
            <ol>
              <li v-for="(s, i) in entry.sources" v-show="showAll || cited.has(i + 1)" :id="`${prefix}-${i + 1}`" :key="i" :class="{ active: active === i + 1 }">
                <p class="source-head">{{ i + 1 }}. {{ s.ticker }} 10-K, {{ s.date }}</p>
                <p :class="['excerpt', !open.has(i + 1) && 'clamped']">{{ s.text }}</p>
                <button v-if="s.text?.length > 90" class="link" @click="toggle(i + 1)">{{ open.has(i + 1) ? 'show less' : 'show more' }}</button>
              </li>
            </ol>
            <button v-if="total > cited.size" class="link others" @click="showAll = !showAll">{{ othersLabel }}</button>
          </div>
        </aside>
      </div>
    </template>
  </article>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { renderAnswer, citedSources } from '../markdown.js'

const props = defineProps({ entry: { type: Object, required: true }, latest: Boolean })

const prefix = `source-${props.entry.id}`
const total = computed(() => props.entry.sources?.length ?? 0)
const cited = computed(() => citedSources(props.entry.answer ?? '', total.value))
const html = computed(() => renderAnswer(props.entry.answer ?? '', total.value, prefix))
const othersLabel = computed(() => {
  const n = total.value - cited.value.size
  if (showAll.value) return 'hide uncited excerpts'
  return cited.value.size ? `show ${n} other excerpt${n > 1 ? 's' : ''}` : `show ${n} excerpt${n > 1 ? 's' : ''}`
})

const root = ref(null)
const expanded = ref(false)
const showAll = ref(false)
const mobileOpen = ref(false)
const open = reactive(new Set())
const active = ref(null)
const copied = ref(false)

// Bring a new question, then its answer, into view. Saved history is left alone.
const reveal = () => nextTick(() => root.value?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
onMounted(() => { if (props.entry.pending) reveal() })
watch(() => props.entry.pending, pending => { if (!pending) reveal() })
// An older question folds away when a new one is asked.
watch(() => props.latest, () => { expanded.value = false })

function toggle(n) {
  if (!open.delete(n)) open.add(n)
}

async function onCitation(event) {
  const link = event.target.closest('a[data-source]')
  if (!link) return
  event.preventDefault()
  const n = Number(link.dataset.source)
  active.value = n
  open.add(n)
  mobileOpen.value = true
  await nextTick()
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
.entry { border-top: 1px solid var(--rule); margin-top: 20px; padding-top: 20px; scroll-margin-top: 12px; }
.title { background: none; border: none; padding: 0; cursor: pointer; text-align: left; }
.columns { display: grid; grid-template-columns: minmax(0, 1fr) 280px; gap: 36px; align-items: start; }
.answer { overflow-wrap: break-word; overflow-x: auto; }
.answer :deep(p), .answer :deep(ul), .answer :deep(ol), .answer :deep(table) { margin-bottom: 14px; }
.answer :deep(ul), .answer :deep(ol) { padding-left: 22px; }
.answer :deep(sup a) { color: var(--accent); font-weight: 600; text-decoration: none; padding: 0 1px; }
.copy { margin-top: 4px; }
aside { border-left: 1px solid var(--rule); font-size: 14px; line-height: 1.5; color: var(--soft); }
aside ol { list-style: none; }
aside li { padding: 0 0 4px 12px; margin-bottom: 10px; border-left: 3px solid transparent; margin-left: -2px; }
aside li.active { border-left-color: var(--accent); color: var(--ink); }
.source-head { font-weight: 600; }
.excerpt { font-style: italic; overflow-wrap: anywhere; }
.excerpt:not(.clamped) { white-space: pre-line; }
.clamped { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.others { margin-left: 13px; }
.mobile-toggle { display: none; }
@media (max-width: 760px) {
  .columns { grid-template-columns: minmax(0, 1fr); gap: 16px; }
  aside { border-left: none; }
  .mobile-toggle { display: inline; }
  .sources { display: none; margin-top: 10px; border-left: 1px solid var(--rule); }
  .sources.mobile-open { display: block; }
}
</style>
