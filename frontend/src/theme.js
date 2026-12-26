import { ref } from 'vue'

// Dark unless the visitor chose light. index.html applies the choice before the first paint.
export const theme = ref(document.documentElement.dataset.theme === 'light' ? 'light' : 'dark')

export function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark'
  document.documentElement.dataset.theme = theme.value
  try {
    localStorage.setItem('theme', theme.value)
  } catch {
    // storage disabled: the choice lasts until the page is closed
  }
}
