// @vitest-environment node
// stale.test.ts: the guard of the Modifiability clause on the UI's side. After a write, what goes stale is read again by
// the client from one table (lib/stale.ts); a screen that reloads a read itself, or marks a write stale itself, works
// around the table.
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

import { STALE } from '../lib/stale'

const SRC = join(process.cwd(), 'src')

/** Return every product file under a folder of `src`, with its text. */
function screens(folder: string): [string, string][] {
  return readdirSync(join(SRC, folder), { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile() && /\.tsx?$/.test(entry.name) && !/\.test\.tsx?$/.test(entry.name))
    .map((entry) => {
      const path = join(entry.parentPath, entry.name)
      return [path.slice(SRC.length + 1).replaceAll('\\', '/'), readFileSync(path, 'utf-8')]
    })
}

describe('a screen reloads nothing by itself', () => {
  const files = [...screens('modules').filter(([file]) => /^modules\/[a-z]+\/(pages|components)\//.test(file)), ...screens('components')]

  it('reads the screens (an empty read would pass for the wrong reason)', () => {
    expect(files.length).toBeGreaterThan(40)
  })

  it('calls no reload and no refresh, and marks nothing stale', () => {
    const found = files.flatMap(([file, text]) =>
      [...text.matchAll(/\b(reload|refresh|markStale)\s*\(/g)].map((m) => `${file}: ${m[1]}(`))
    expect(found).toEqual([])
  })
})

describe('a row of the table', () => {
  // Mutation: add NODE to the row of `POST …/nodes`, after ...TREE_PAGES; this goes red with that write's name.
  it('names each read once', () => {
    const rows = Object.entries(STALE)
    expect(rows.length).toBeGreaterThan(90)
    expect(rows.filter(([, reads]) => new Set(reads).size !== reads.length).map(([write]) => write)).toEqual([])
  })
})

describe('Home shows My tasks and My projects', () => {
  // Mutation: drop MY_HOME from the row of `PUT …/state`; this goes red with that write's name.
  it('a write that makes My tasks or My projects stale makes Home stale', () => {
    const rows = Object.entries(STALE).filter(([, reads]) => reads.includes('GET /api/me/tasks') || reads.includes('GET /api/me/projects'))
    expect(rows.length).toBeGreaterThan(10)
    expect(rows.filter(([, reads]) => !reads.includes('GET /api/me/home')).map(([write]) => write)).toEqual([])
  })
})

describe('a member set away by another', () => {
  // audit A10. Mutation: drop COUNTS from the row of `POST …/members/{person_id}/away`; this goes red.
  it("makes stale what one's own state does, but the frame, which carries only one's own state", () => {
    const own = STALE['PUT /api/p/{slug}/state'].filter((read) => read !== 'GET /api/p/{slug}/bootstrap')
    expect([...STALE['POST /api/p/{slug}/members/{person_id}/away']].sort()).toEqual([...own].sort())
  })
})
