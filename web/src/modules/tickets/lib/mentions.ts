/**
 * A mention in a ticket's conversation: the "@" list's query, its choices, the "@Name"
 * it puts in the text, the ids the request carries, and the "@Name" the timeline marks.
 */

/** A member the "@" list offers. */
export interface Mentionable { id: number; name: string; away: boolean }

/** The most choices the list shows. */
const MAX_CHOICES = 8

/** Return where the "@" of the mention being typed stands, or -1: an "@" at the start or after a space, then no space. */
function mentionStart(text: string, caret: number): number {
  const at = text.lastIndexOf('@', caret - 1)
  if (at < 0 || (at > 0 && !/\s/.test(text[at - 1]))) return -1
  return /\s/.test(text.slice(at + 1, caret)) ? -1 : at
}

/** Return what follows the "@" the caret stands after, or null when the caret is not in a mention being typed. */
export function mentionQuery(text: string, caret: number): string | null {
  const at = mentionStart(text, caret)
  return at < 0 ? null : text.slice(at + 1, caret)
}

/** Return the members the list shows for a query: names containing it, the available first, at most 8. */
export function mentionChoices(people: Mentionable[], query: string): Mentionable[] {
  const q = query.toLowerCase()
  const found = people.filter((p) => p.name.toLowerCase().includes(q))
  return [...found.filter((p) => !p.away), ...found.filter((p) => p.away)].slice(0, MAX_CHOICES)
}

/** Put "@Name " in place of the "@query" before the caret; return the new text and the caret after it. */
export function insertMention(text: string, caret: number, name: string): { text: string; caret: number } {
  const at = mentionStart(text, caret)
  const start = at < 0 ? caret : at
  const put = `@${name} `
  return { text: text.slice(0, start) + put + text.slice(caret), caret: start + put.length }
}

/** Return the ids whose "@Name" is still in the text, in the order chosen. */
export function mentionIds(text: string, chosen: Mentionable[]): number[] {
  const ids = chosen.filter((p) => text.includes(`@${p.name}`)).map((p) => p.id)
  return [...new Set(ids)]
}

/** Split a text into its plain parts and its "@Name" parts, the longest name first where two begin alike. */
export function splitMentions(text: string, names: string[]): { text: string; mention: boolean }[] {
  const longest = [...names].sort((a, b) => b.length - a.length)
  const parts: { text: string; mention: boolean }[] = []
  let plain = ''
  for (let i = 0; i < text.length;) {
    const name = text[i] === '@' ? longest.find((n) => n && text.startsWith(n, i + 1)) : undefined
    if (name === undefined) {
      plain += text[i]
      i += 1
      continue
    }
    if (plain) parts.push({ text: plain, mention: false })
    plain = ''
    parts.push({ text: `@${name}`, mention: true })
    i += name.length + 1
  }
  if (plain) parts.push({ text: plain, mention: false })
  return parts
}
