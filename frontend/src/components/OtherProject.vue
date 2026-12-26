<template>
  <a class="other" href="https://mlens.fr">
    <span class="line"><span class="name">mlens</span><span aria-hidden="true">→</span></span>
    <span class="pitch">My other project: ten models judge your movie review.</span>
    <span class="votes" aria-hidden="true"><i v-for="n in 10" :key="n" :class="{ no: n === 8 }" /></span>
  </a>
</template>

<style scoped>
/* A small glimpse of mlens, in its own colours and face. */
.other { display: flex; flex-direction: column; gap: 5px; margin-top: 30px; padding: 9px 12px 10px; background: #f7f5f0; color: #141312; text-decoration: none; border-radius: 4px; }
.line { display: flex; justify-content: space-between; align-items: baseline; }
.name { font: 800 16px/1.2 'Libre Franklin', var(--sans); letter-spacing: -.03em; }
.pitch { font-size: 12px; line-height: 1.4; color: #5c574e; }
.votes { display: grid; grid-template-columns: repeat(10, 1fr); gap: 2px; }
.votes i { height: 4px; background: #4f9a62; }
.votes i.no { background: #c4503a; }
.other:hover .name { text-decoration: underline; text-underline-offset: 3px; }
</style>
