// @vitest-environment node
// noArabicInCode.test.ts: the guard of ticket i18n-02 — no Arabic character in any source file under web/src outside
// the Arabic catalogs (the shared ar.ts and each module's `modules/<module>/i18n/ar.ts`), test files and test
// fixtures. An Arabic UI text belongs in an ar.ts behind a key, so a literal written straight into a page fails here.
// Server data shown on a page (lookup labels, check texts) arrives from the API and never lives in a source file, so
// it does not trip this. A module's `en.ts` is not exempt.

const ARABIC = /[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]/

// every .ts / .tsx file under src, as raw text, keyed by its path
const sources = import.meta.glob('/src/**/*.{ts,tsx}', { query: '?raw', import: 'default', eager: true }) as Record<string, string>

const EXEMPT = (path: string) => path === '/src/i18n/ar.ts' || /^\/src\/modules\/[a-z]+\/i18n\/ar\.ts$/.test(path) || /\.test\.tsx?$/.test(path) || path.startsWith('/src/test/')

describe('no Arabic in code', () => {
  const checked = Object.keys(sources).filter((path) => !EXEMPT(path))

  it('reads the source files (a glob that matched nothing would pass for the wrong reason)', () => {
    expect(checked).toContain('/src/modules/checks/pages/CheckPage.tsx')
    expect(checked.length).toBeGreaterThan(25)
  })

  it('finds no Arabic character outside the ar.ts catalogs, tests and fixtures', () => {
    const leaks = checked.flatMap((path) =>
      sources[path].split('\n').flatMap((line, i) => (ARABIC.test(line) ? [`${path}:${i + 1}  ${line.trim()}`] : [])))
    expect(leaks).toEqual([])
  })
})
