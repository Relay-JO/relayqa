// @vitest-environment node
// catalogShares.test.ts: the catalogs are assembled from the shared keys and each module's share
// (`modules/<module>/i18n/`), and a spread overwrites a repeated key in silence. So a key written in two of them is
// red here, naming the key and both files, and so is a share the assembly forgot to spread.
import bell from './bell.json'
import { ar } from './ar'
import { en } from './en'

const FILES = import.meta.glob(['/src/modules/*/i18n/{en,ar}.ts', '/src/i18n/{en,ar}.ts'],
  { query: '?raw', import: 'default', eager: true }) as Record<string, string>
/** A key written as an object key at the start of a line: `  'drafts.title': …`. */
const KEY = /^\s*'([^']+)':/gm

/** Return the keys a catalog file writes, in order. */
const keysOf = (text: string) => [...text.matchAll(KEY)].map((match) => match[1])

/** Return each key of a language's files with the files that write it: the bell's words count as a file. */
function writers(language: 'en' | 'ar'): Map<string, string[]> {
  const found = new Map<string, string[]>()
  const add = (key: string, file: string) => found.set(key, [...(found.get(key) ?? []), file])
  for (const [file, text] of Object.entries(FILES)) if (file.endsWith(`/${language}.ts`)) keysOf(text).forEach((key) => add(key, file))
  Object.keys(bell.words[language]).forEach((key) => add(key, '/src/i18n/bell.json'))
  return found
}

describe.each(['en', 'ar'] as const)('the %s catalog is assembled from its shares', (language) => {
  const written = writers(language)

  it('reads the shares (a glob that matched nothing would pass for the wrong reason)', () => {
    expect(written.get('drafts.title')).toEqual([`/src/modules/checks/i18n/${language}.ts`])
    expect(written.size).toBeGreaterThan(1000)
  })

  it('finds no key written in two files', () => {
    const twice = [...written].filter(([, files]) => files.length > 1).map(([key, files]) => `${key}: ${files.join(' and ')}`)
    expect(twice).toEqual([])
  })

  it('holds exactly the keys its files write, so a share left out of the spread is red', () => {
    const catalog = language === 'en' ? en : ar
    expect(Object.keys(catalog).sort()).toEqual([...written.keys()].sort())
  })
})
