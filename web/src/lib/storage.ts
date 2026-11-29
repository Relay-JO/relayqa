/**
 * The one section to the browser's storage: the language, the theme, the last screen of each project and whether the side
 * menu's tickets branch is open.
 *
 * A browser that blocks site data throws on every access; the tool then simply forgets the choice, never breaks. No
 * other file touches localStorage (storage.test.ts).
 */

/** What every key this tool keeps in the browser starts with; the one place the product's name is written for it. */
const PREFIX = 'relayqa.'

/** Return the value saved under the name, or null when there is none or storage is blocked. */
export function readSaved(name: string): string | null {
  try {
    return typeof localStorage === 'undefined' ? null : localStorage.getItem(PREFIX + name)
  } catch {
    return null
  }
}

/**
 * Keep a value.
 *
 * When storage is blocked the value lasts only as long as the page.
 */
export function save(name: string, value: string) {
  try {
    localStorage.setItem(PREFIX + name, value)
  } catch {
    // storage blocked: nothing is kept
  }
}
