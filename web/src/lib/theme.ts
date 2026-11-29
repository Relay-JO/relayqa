/**
 * Dark, cream or light.
 *
 * With no saved choice the theme follows the device (`prefers-color-scheme`) and changes with it; a choice made with
 * the switch is saved per browser, like the language. The theme is `data-theme` on `<html>`, which tokens.css reads. A
 * small store rather than a provider, so the frame, the switch and the toasts read it anywhere. The device picks dark or light; cream is only ever
 * chosen.
 */
import { useSyncExternalStore } from 'react'

import { readSaved, save } from './storage'

/** A colour theme. */
export type Theme = 'dark' | 'cream' | 'light'
/** The themes, in the menu's order. */
export const THEMES: Theme[] = ['dark', 'cream', 'light']
const STORAGE_KEY = 'theme'
const LIGHT_QUERY = '(prefers-color-scheme: light)'

/** Return the saved choice, or null when the person never chose. */
function savedTheme(): Theme | null {
  const saved = readSaved(STORAGE_KEY)
  return THEMES.includes(saved as Theme) ? (saved as Theme) : null
}

/** Return the device's theme: dark when the browser cannot tell. */
function deviceTheme(): Theme {
  return typeof window !== 'undefined' && window.matchMedia?.(LIGHT_QUERY).matches ? 'light' : 'dark'
}

/** Return the theme in force now: the saved choice, else the device's. */
export function currentTheme(): Theme {
  return savedTheme() ?? deviceTheme()
}

const listeners = new Set<() => void>()
let theme: Theme = 'dark'

/** Put the theme on `<html>` and tell every reader. */
function apply(next: Theme) {
  theme = next
  document.documentElement.dataset.theme = next
  listeners.forEach((l) => l())
}

/**
 * Read the theme and apply it.
 *
 * Called once before the first render, so the page never flashes the other theme; it also follows the device while
 * nothing is saved.
 */
export function initTheme() {
  apply(currentTheme())
  window.matchMedia?.(LIGHT_QUERY).addEventListener?.('change', () => {
    if (!savedTheme()) apply(deviceTheme())
  })
}

/** Save the person's choice and apply it. */
export function setTheme(next: Theme) {
  save(STORAGE_KEY, next)
  apply(next)
}

/** Return the theme, re-rendering when it changes. */
export function useTheme(): Theme {
  return useSyncExternalStore(
    (l) => { listeners.add(l); return () => listeners.delete(l) },
    () => theme,
  )
}
