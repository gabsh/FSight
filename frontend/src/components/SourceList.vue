<template>
  <aside class="sources" aria-label="Sources">
    <h3 class="kicker">Sources</h3>
    <p v-if="!entry?.sources?.length" class="muted small">The excerpts behind an answer appear here.</p>
    <template v-else>
      <article v-for="s in visible" :id="`source-${entry.id}-${s.n}`" :key="`${entry.id}-${s.n}`" :class="['ex', active === s.n && 'active']">
        <h4>[{{ s.n }}] {{ s.ticker }} 10-K · {{ day(s.date) }}</h4>
        <p v-if="s.section" class="muted section">{{ s.section }}</p>
        <div v-peek="!open.has(s.n)" :class="['body', !open.has(s.n) && 'folded']">
          <template v-for="(b, i) in s.blocks" :key="i">
            <div v-if="b.rows" class="table-wrap">
              <table>
                <tr v-for="(row, r) in b.rows" :key="r" :class="{ hit: row.some(c => hasQuote(c, s.quotes)) }">
                  <td v-for="(cell, c) in row" :key="c"><template v-for="(p, j) in marked(cell, s.quotes)" :key="j"><mark v-if="p.mark">{{ p.text }}</mark><template v-else>{{ p.text }}</template></template></td>
                </tr>
              </table>
            </div>
            <p v-else><template v-for="(p, j) in marked(b.text, s.quotes)" :key="j"><mark v-if="p.mark">{{ p.text }}</mark><template v-else>{{ p.text }}</template></template></p>
          </template>
        </div>
        <button class="link" :aria-expanded="open.has(s.n)" @click="toggle(s.n)">{{ open.has(s.n) ? 'show less' : 'show more' }}</button>
      </article>
      <button v-if="cited.size && total > cited.size" class="link" @click="showAll = !showAll">{{ showAll ? 'hide uncited excerpts' : `show ${total - cited.size} other excerpt${total - cited.size > 1 ? 's' : ''}` }}</button>
    </template>
  </aside>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { citedSources } from '../markdown.js'
import { blocks, marked } from '../excerpt.js'

const props = defineProps({ entry: { type: Object, default: null } })

const open = reactive(new Set())
const showAll = ref(false)
const active = ref(null)

// A folded excerpt starts just above its first marked figure.
function peek(el, { value: folded }) {
  el.scrollTop = 0
  const mark = folded && el.querySelector('mark')
  if (mark) el.scrollTop = Math.max(0, mark.getBoundingClientRect().top - el.getBoundingClientRect().top - 34)
}
const vPeek = { mounted: peek, updated: peek }

const total = computed(() => props.entry?.sources?.length ?? 0)
const cited = computed(() => citedSources(props.entry?.answer ?? '', total.value))
// A percentage such as "13%" often sits on several lines: it is only marked when no amount is.
function quotesFor(n) {
  const quotes = (props.entry.figures ?? []).filter(f => f.source === n).map(f => f.quote)
  const amounts = quotes.filter(q => !q.includes('%'))
  return amounts.length ? amounts : quotes
}
const all = computed(() => (props.entry?.sources ?? []).map((s, i) => ({
  ...s,
  n: i + 1,
  blocks: blocks(s.text),
  quotes: quotesFor(i + 1),
})))
const visible = computed(() => all.value.filter(s => showAll.value || !cited.value.size || cited.value.has(s.n)))
const hasQuote = (cell, quotes) => marked(cell, quotes).some(p => p.mark)
const day = d => new Date(`${d}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })

function toggle(n) {
  if (!open.delete(n)) open.add(n)
}

watch(() => props.entry?.id, () => {
  open.clear()
  showAll.value = false
  active.value = null
})

async function show(n) {
  showAll.value = showAll.value || !cited.value.has(n)
  active.value = n
  open.add(n)
  await nextTick()
  document.getElementById(`source-${props.entry.id}-${n}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
}
defineExpose({ show })
</script>

<style scoped>
.sources { background: var(--field); border-left: 1px solid var(--rule); padding: 28px 18px; min-width: 0; }
.ex { border-top: 1px solid var(--rule); padding: 14px 0; }
.ex.active { box-shadow: -10px 0 0 var(--field), -13px 0 0 var(--accent); }
h4 { font: 500 12px var(--mono); }
.section { font-size: 12px; margin-bottom: 8px; }
.body { font: 400 14px/1.55 var(--serif); overflow-wrap: anywhere; margin-bottom: 4px; }
.body.folded { max-height: 112px; overflow: hidden; mask-image: linear-gradient(#000 65%, transparent); }
.body p { margin-bottom: 6px; }
.table-wrap { overflow-x: auto; margin-bottom: 8px; }
table { width: 100%; border-collapse: collapse; font: 400 11px/1.4 var(--mono); overflow-wrap: normal; }
td { padding: 3px 0 3px 6px; border-bottom: 1px dotted var(--line); text-align: right; vertical-align: top; }
td:first-child { text-align: left; padding-left: 0; }
tr.hit td { background: var(--hit); }
mark { background: var(--mark); color: var(--mark-ink); }
</style>
