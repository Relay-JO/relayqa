// @vitest-environment node
// timeZone.test.ts: the guard of E30 — every time the UI shows is in the reader's zone, which format.ts alone holds. A
// file that reads a zone of its own, or the browser's local day, shows a time the person's zone does not rule.
import { readdirSync, readFileSync } from 'node:fs'
import { join, relative, sep } from 'node:path'

/** Return every source file under the folder: no test, and no file of the tests' own folder. */
function sources(folder: string): string[] {
  return readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const path = join(folder, entry.name)
    if (entry.isDirectory()) return entry.name === 'test' ? [] : sources(path)
    return /\.tsx?$/.test(entry.name) && !/\.test\.tsx?$/.test(entry.name) ? [path] : []
  })
}

const LOCAL_TIME = /timeZone:|toLocaleTimeString|toLocaleDateString|toDateString\(\)|getFullYear\(\)|getHours\(\)/

describe('the reader\'s time zone', () => {
  it('no file but format.ts reads a time zone or the browser\'s local day', () => {
    const root = 'src'
    const read = sources(root).filter((path) => relative(root, path).split(sep).join('/') !== 'lib/format.ts')
    expect(read.length).toBeGreaterThan(100)
    expect(read.filter((path) => LOCAL_TIME.test(readFileSync(path, 'utf-8')))).toEqual([])
  })
})
