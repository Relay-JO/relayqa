// @vitest-environment node
// addresses.test.ts: the guard of the Modifiability clause on the UI's side. An address is
// built by `pathOf` from the table of pages (lib/pages.ts) and by nothing else: a page written as a string is a copy that
// goes stale when the page moves.
import { PAGES } from '../lib/pages'

const sources = import.meta.glob(['/src/{components,modules,lib}/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}', '!/src/lib/pages.ts',
  '!/src/lib/apiSchema.ts'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>

/** The outside address of each page that has one, with its `:name` parts cut off: `/sign-up/:token` gives `/sign-up`. */
const OUTSIDE = Object.values(PAGES)
  .filter((row) => row.where !== 'project' && row.path !== '')
  .map((row) => `/${row.path.split('/:')[0]}`)

/** What a hand-built address looks like: the pattern, and why it is refused. */
const FORBIDDEN: [RegExp, string][] = [
  [/(?<!api)\/p\/\$\{/, 'a project address built with a template'],
  [/location\.origin\}\//, 'a link built from the origin and a path'],
  [/\bto="\/"/, 'a link to "My projects" written as "/"'],
  [/navigate\(\s*'\/'/, 'a move to "My projects" written as "/"'],
  [/\{[^}]*\bslug\b[^}]*\}\s*=\s*useParams\(/, 'the slug read from the address by hand: use `useSlug`'],
  ...OUTSIDE.map((path): [RegExp, string] => [new RegExp(`['"\`]${path}(?:['"\`?/])`), `the address ${path}`]),
]

describe('no address is built by hand', () => {
  it('reads the code (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(sources)).toContain('/src/components/Layout.tsx')
    expect(Object.keys(sources).length).toBeGreaterThan(60)
    expect(OUTSIDE).toContain('/sign-in')
  })

  it('finds none in a component, a page or a lib file', () => {
    const found = Object.entries(sources).flatMap(([file, text]) =>
      text.split('\n').flatMap((line, i) => {
        // a comment is not an address: cut `/* … */`, `{/* … */}` and a trailing `// …` before the line is read
        const code = line.replace(/\/\*.*?\*\//g, '').replace(/\s\/\/.*$/, '')
        if (/^\s*(\*|\/\/)/.test(code)) return []
        return FORBIDDEN.filter(([pattern]) => pattern.test(code)).map(([, why]) => `${file}:${i + 1}  ${why}`)
      }))
    expect(found).toEqual([])
  })

  it('is the only router: no file but AppRoutes draws a `Route`', () => {
    const found = Object.entries(sources).filter(([file, text]) => file !== '/src/components/AppRoutes.tsx' && /<Route[\s>]/.test(text))
    expect(Object.keys(sources)).toContain('/src/components/AppRoutes.tsx')
    expect(found.map(([file]) => file)).toEqual([])
  })
})
