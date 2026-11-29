// @vitest-environment node
// textDirection.test.ts: the guard of the design system's row "Left-to-right text in Arabic" (design-system.md § 5.3). A block follows
// the tool's language and aligns to its start, whatever language its text is written in. `dir="auto"` on a block turns
// the block to its first strong letter, so it stands on a `<bdi>` alone: that isolates the words and leaves the block.
const sources = import.meta.glob(['/src/{components,modules,lib}/**/*.tsx', '!/src/**/*.test.tsx'],
  { query: '?raw', import: 'default', eager: true }) as Record<string, string>

describe('a text follows the tool\'s language', () => {
  it('reads the code (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(sources)).toContain('/src/components/Layout.tsx')
    expect(Object.keys(sources).length).toBeGreaterThan(60)
    const bdis = Object.values(sources).reduce((sum, text) => sum + text.split('<bdi').length - 1, 0)
    expect(bdis).toBeGreaterThan(10)
  })

  it('puts dir="auto" on a bdi and on nothing else', () => {
    const found: string[] = []
    for (const [file, text] of Object.entries(sources)) {
      let index = text.indexOf('dir="auto"')
      while (index !== -1) {
        const tag = /^<([A-Za-z][\w.]*)/.exec(text.slice(text.lastIndexOf('<', index)))?.[1]
        if (tag !== 'bdi') found.push(`${file}:${text.slice(0, index).split('\n').length}  <${tag}>`)
        index = text.indexOf('dir="auto"', index + 1)
      }
    }
    expect(found).toEqual([])
  })
})
