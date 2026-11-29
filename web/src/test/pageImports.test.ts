// @vitest-environment node
// pageImports.test.ts: the guard that keeps pages apart and modules apart. What two pages share lives in a component or a
// lib file; a page that imports another is bound to it, and the list pages would each have to import `NodePage` for
// its table. What two modules share lives in a shared folder (`components/`, `lib/`): a file of `modules/<a>/` that
// imports a file of `modules/<b>/` binds the two modules, and a shared file that imports a module binds the shell to it.
import { posix } from 'node:path'

const sources = import.meta.glob(['/src/{modules,components,lib}/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}',
  '!/src/components/AppRoutes.tsx'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>
/** An import of a page: a sibling in a `pages/` folder (every file there is a page), or a file of one from elsewhere. */
const PAGE_IMPORT = /from\s+['"](\.\/[A-Za-z]*Page|(?:\.\.\/)+(?:[a-z]+\/)*pages\/[A-Za-z]*)['"]/

describe('a page imports no page', () => {
  it('reads the code (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(sources)).toContain('/src/modules/tickets/pages/TicketPage.tsx')
    expect(Object.keys(sources).length).toBeGreaterThan(100)
  })

  it('finds no import of a page in a page, a component or a lib file', () => {
    const found = Object.entries(sources).flatMap(([file, text]) =>
      text.split('\n').flatMap((line, i) => (PAGE_IMPORT.test(line) ? [`${file}:${i + 1}  ${line.trim()}`] : [])))
    expect(found).toEqual([])
  })
})

/**
 * The three shared files that import modules, each a registry of what the modules hold: the router draws each module's
 * pages, and the two catalogs assemble each module's copy (`modules/<module>/i18n/`) into the one `en` and `ar`.
 */
const REGISTRIES = ['/src/components/AppRoutes.tsx', '/src/i18n/en.ts', '/src/i18n/ar.ts']
const CODE = import.meta.glob(['/src/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}', '!/src/test/**'],
  { query: '?raw', import: 'default', eager: true }) as Record<string, string>
const SPECIFIER = /(?:from|import)\s*\(?\s*['"](\.{1,2}\/[^'"]+)['"]/g
const MODULE_OF = /^\/src\/modules\/([a-z]+)\//

/** Name the module a file belongs to, or "shared" for a file outside `modules/`. */
const moduleOf = (file: string) => MODULE_OF.exec(file)?.[1] ?? 'shared'

/** Return what each file of the code imports, as the path of the imported file without its extension. */
function importsOf(text: string, file: string): string[] {
  return [...text.matchAll(SPECIFIER)].map((match) => posix.join(posix.dirname(file), match[1]))
}

describe('a module imports no other module', () => {
  it('reads the code (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(CODE)).toContain('/src/modules/tickets/pages/TicketPage.tsx')
    expect(Object.keys(CODE)).toEqual(expect.arrayContaining(REGISTRIES))
    expect(Object.keys(CODE).length).toBeGreaterThan(100)
  })

  it('finds no file of a module that imports a file of another, or a shared file that imports a module', () => {
    const found = Object.entries(CODE).flatMap(([file, text]) =>
      importsOf(text, file).flatMap((target) => {
        const own = moduleOf(file)
        const other = moduleOf(`${target}/`)
        const bound = other !== 'shared' && other !== own && !REGISTRIES.includes(file)
        return bound ? [`${file} (${own}) imports ${target} (${other})`] : []
      }))
    expect(found).toEqual([])
  })
})
