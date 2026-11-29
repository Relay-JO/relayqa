// @vitest-environment node
// wireTypes.test.ts: the guard of the Analysability clause on the UI's side. A closed list the server holds reaches the
// UI through the description as an enum; a union of string literals in web/src whose every value is in one enum, or an
// array of string literals that is one whole enum, is that list written by hand a second time.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

/** Return every enum of strings in a part of the description, as the set of its values. */
function enumsOf(node: unknown, found: Set<string>[] = []): Set<string>[] {
  if (Array.isArray(node)) node.forEach((child) => enumsOf(child, found))
  else if (node && typeof node === 'object') {
    const values = (node as { enum?: unknown }).enum
    if (Array.isArray(values) && values.every((v) => typeof v === 'string')) found.push(new Set(values as string[]))
    Object.values(node).forEach((child) => enumsOf(child, found))
  }
  return found
}

const description = JSON.parse(readFileSync(join(process.cwd(), 'openapi.json'), 'utf-8'))
const enums = enumsOf(description)
const sources = import.meta.glob(['/src/**/*.{ts,tsx}', '!/src/lib/apiSchema.ts', '!/src/**/*.test.{ts,tsx}'],
  { query: '?raw', import: 'default', eager: true }) as Record<string, string>
/** A type written as a union of string literals alone, on one line: `type Name = 'a' | 'b'`. */
const UNION = /type\s+(\w+)\s*=\s*('[^']*'(?:\s*\|\s*'[^']*')+)/g
/** An array of string literals alone, bound to a name: `const NAME = ['a', 'b']`. */
const ARRAY = /(?:const|let)\s+(\w+)\s*(?::[^=\n]+)?=\s*\[\s*('[^']*'(?:\s*,\s*'[^']*')+)\s*,?\s*\]/g
/** The head of a table keyed by plain `string`, its literal in the declaration: `const NAME: Record<string, …> = {`. */
const STRING_TABLE = /(?:const|let)\s+(\w+)\s*:\s*Record<string,[^\n]*?>\s*=\s*\{/g

/** Return the keys of the object literal that starts at `from`, just after its `{`: its own, not a nested value's. */
function ownKeys(text: string, from: number): string[] {
  let depth = 0
  let flat = ''
  for (const c of text.slice(from)) {
    if ('{(['.includes(c)) depth += 1
    else if ('})]'.includes(c)) depth -= 1
    if (depth < 0) break
    if (depth === 0 && !'})]'.includes(c)) flat += c
  }
  return [...flat.matchAll(/(?:^|,)\s*(\w+)\s*:/g)].map((m) => m[1])
}

/** Return each table keyed by `string` in these sources, with the keys its literal names. */
function stringTables(files: Record<string, string>): { file: string; name: string; keys: string[] }[] {
  return Object.entries(files).flatMap(([file, text]) =>
    [...text.matchAll(STRING_TABLE)].map((m) => ({ file, name: m[1], keys: ownKeys(text, m.index + m[0].length) })))
}

describe('the closed lists of the server', () => {
  const unions = Object.entries(sources).flatMap(([file, text]) =>
    [...text.matchAll(UNION)].map(([, name, body]) => ({ file, name, values: [...body.matchAll(/'([^']*)'/g)].map((m) => m[1]) })))

  const arrays = Object.entries(sources).flatMap(([file, text]) =>
    [...text.matchAll(ARRAY)].map(([, name, body]) => ({ file, name, values: [...body.matchAll(/'([^']*)'/g)].map((m) => m[1]) })))

  it('reads the description and the code (an empty read would pass for the wrong reason)', () => {
    expect(enums.length).toBeGreaterThan(15)
    expect(unions.length).toBeGreaterThan(5)
    expect(arrays.length).toBeGreaterThan(3)
  })

  it('are never written by hand in web/src: each is a type over the description', () => {
    const copies = unions.filter(({ values }) => enums.some((e) => values.every((v) => e.has(v))))
    expect(copies.map(({ file, name }) => `${file}: ${name}`)).toEqual([])
  })

  // A subset is a choice the UI makes (the statuses of a stepper, the refusals a field shows); a whole enum is the list.
  it('are never an array written by hand in web/src: each whole list is derived from a typed record', () => {
    const copies = arrays.filter(({ values }) => enums.some((e) => e.size === new Set(values).size && values.every((v) => e.has(v))))
    expect(copies.map(({ file, name }) => `${file}: ${name}`)).toEqual([])
  })

  it('finds a table keyed by string and its keys (an empty read would pass for the wrong reason)', () => {
    expect(stringTables({
      flat: "const ICONS: Record<string, string> = { pass: 'a',\n  fail: 'b' }",
      nested: "const LINES: Record<string, Line> = {\n  pass: { text: 'a' },\n  fail: (d) => ['b', { code: d.code }],\n}",
    })).toEqual([{ file: 'flat', name: 'ICONS', keys: ['pass', 'fail'] }, { file: 'nested', name: 'LINES', keys: ['pass', 'fail'] }])
  })

  // A table over a server list is keyed by that list's type, so a value the server adds fails the type check until
  // the table has its row. Mutation: key `CHANGE_TEXT` in Layout.tsx by `string` again; this
  // test fails, naming it.
  it('are never the keys of a table keyed by string in web/src: each such table is keyed by the list', () => {
    const copies = stringTables(sources).filter(({ keys }) => keys.length > 1 && enums.some((e) => keys.every((k) => e.has(k))))
    expect(copies.map(({ file, name }) => `${file}: ${name}`)).toEqual([])
  })
})
