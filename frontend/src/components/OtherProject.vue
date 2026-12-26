<template>
  <a class="other" href="https://mlens.fr">
    <span class="from">My other project</span>
    <span class="name">mlens</span>
    <span class="pitch">Ten models read your movie review, vote, and show which words decided.</span>
    <span class="votes" aria-hidden="true"><i v-for="n in 10" :key="n" :class="{ no: n === 8 }" /></span>
    <span class="go">Try it →</span>
  </a>
</template>

<style scoped>
/* Wears mlens's own colours and faces, as a glimpse of the other site. */
.other { display: flex; flex-direction: column; gap: 8px; margin-top: 30px; padding: 16px; background: #f7f5f0; color: #141312; text-decoration: none; border-radius: 6px; }
.from { font-size: 12px; color: #6a655c; }
.name { font: 800 24px/1 'Libre Franklin', var(--sans); letter-spacing: -.03em; border-bottom: 3px solid #141312; padding-bottom: 6px; }
.pitch { font: italic 400 14px/1.45 'Libre Caslon Text', var(--serif); }
.votes { display: grid; grid-template-columns: repeat(5, 1fr); gap: 3px; }
.votes i { height: 9px; background: #4f9a62; }
.votes i.no { background: #c4503a; }
.go { font-weight: 600; font-size: 14px; text-decoration: underline; text-underline-offset: 3px; }
</style>
