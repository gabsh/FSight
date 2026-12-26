<template>
  <article class="entry">
    <h2>{{ entry.question }}</h2>
    <p class="meta">
      {{ entry.ticker || 'All companies' }}
      <template v-if="total"> · {{ total }} passages read, {{ cited.size }} cited</template>
    </p>

    <p v-if="entry.pending" class="muted" role="status">Searching the filings…</p>
    <p v-else-if="entry.error" class="error">{{ entry.error }}</p>
    <template v-else>
      <ul v-if="entry.figures?.length" class="key">
        <li v-for="(f, i) in entry.figures" :key="i">
          <button :title="`Show excerpt ${f.source}`" @click="$emit('cite', f.source)">
            <b :class="{ up: f.value.startsWith('+') }">{{ f.value }}</b>
            <span>{{ f.label }}</span>
          </button>
        </li>
      </ul>

      <div class="answer" v-html="html" @click="onCitation" />
      <button class="link" @click="copy">{{ copied ? 'Copied' : 'Copy answer' }}</button>

      <template v-if="timeline.length > 1">
        <h3 class="kicker">Where the answer comes from</h3>
        <div class="timeline" role="img" :aria-label="`Cited filings: ${citedYears.join(', ')}`">
          <i v-for="y in timeline" :key="y" tabindex="0" :class="{ cited: citedYears.includes(y) }" :data-year="citedYears.includes(y) ? `${y} · cited` : y" />
        </div>
        <div class="axis"><span>{{ timeline[0] }}</span><span>{{ timeline[timeline.length - 1] }}</span></div>
      </template>
    </template>
  </article>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { renderAnswer, citedSources } from '../markdown.js'

const props = defineProps({ entry: { type: Object, required: true }, dates: { type: Object, default: () => ({}) } })
const emit = defineEmits(['cite'])

const total = computed(() => props.entry.sources?.length ?? 0)
const cited = computed(() => citedSources(props.entry.answer ?? '', total.value))
const html = computed(() => renderAnswer(props.entry.answer ?? '', total.value, `source-${props.entry.id}`))
const citedYears = computed(() => [...new Set([...cited.value].map(n => Number(props.entry.sources[n - 1].date.slice(0, 4))))].sort())

// Every filing year of the companies concerned, so cited years stand out among them.
const timeline = computed(() => {
  if (!citedYears.value.length) return []
  const tickers = props.entry.ticker ? [props.entry.ticker] : Object.keys(props.dates)
  const years = [...tickers.flatMap(t => props.dates[t] ?? []), ...citedYears.value]
  const first = Math.min(...years)
  return Array.from({ length: Math.max(...years) - first + 1 }, (_, i) => first + i)
})

const copied = ref(false)
watch(() => props.entry.id, () => { copied.value = false })

function onCitation(event) {
  const link = event.target.closest('a[data-source]')
  if (!link) return
  event.preventDefault()
  emit('cite', Number(link.dataset.source))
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
h2 { font: 500 30px/1.22 var(--serif); margin-bottom: 6px; overflow-wrap: break-word; }
.meta { font: 400 12px var(--mono); color: var(--soft); margin-bottom: 22px; }
.key { list-style: none; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); border-top: 2px solid var(--ink); border-bottom: 1px solid var(--line); margin-bottom: 22px; }
.key li + li { border-left: 1px solid var(--line); }
.key li + li button { padding-left: 18px; }
.key button { display: block; width: 100%; height: 100%; text-align: left; background: none; border: none; cursor: pointer; padding: 14px 8px 16px 0; }
.key button:hover { background: var(--tint); }
.key b { display: block; font: 500 28px/1.25 var(--mono); letter-spacing: -.02em; overflow-wrap: anywhere; }
.key b.up { color: var(--accent); }
.key span { font-size: 12px; color: var(--soft); }
.answer { font: 400 19px/1.6 var(--serif); overflow-wrap: break-word; overflow-x: auto; margin-bottom: 6px; }
.answer :deep(p), .answer :deep(ul), .answer :deep(ol), .answer :deep(table) { margin-bottom: 14px; }
.answer :deep(ul), .answer :deep(ol) { padding-left: 22px; }
.answer :deep(sup a) { font: 500 11px var(--mono); color: var(--accent); text-decoration: none; padding: 0 2px; }
.timeline { display: flex; gap: 4px; height: 44px; margin-top: 8px; }
/* Each year is hoverable over the full height; the bar is drawn at the bottom. */
.timeline i { flex: 1; position: relative; outline-offset: 0; }
.timeline i::before { content: ''; position: absolute; inset: auto 0 0; height: 14px; background: var(--rule); }
.timeline i.cited::before { height: 44px; background: var(--accent); }
.timeline i:hover::before, .timeline i:focus::before { filter: brightness(1.35); }
.timeline i::after { content: attr(data-year); position: absolute; bottom: calc(100% + 6px); left: 50%; transform: translateX(-50%); white-space: nowrap; font: 500 12px var(--mono); font-style: normal; background: var(--ink); color: var(--paper); padding: 3px 8px; border-radius: 3px; opacity: 0; pointer-events: none; z-index: 2; }
.timeline i:first-child::after { left: 0; transform: none; }
.timeline i:last-child::after { left: auto; right: 0; transform: none; }
.timeline i:hover::after, .timeline i:focus::after { opacity: 1; }
.axis { display: flex; justify-content: space-between; font: 400 11px var(--mono); color: var(--soft); margin-top: 6px; }
@media (max-width: 640px) {
  h2 { font-size: 23px; }
  .key { grid-auto-flow: row; }
  .key li + li { border-left: none; border-top: 1px solid var(--line); }
  .key li + li button { padding-left: 0; }
  .answer { font-size: 18px; }
}
</style>
