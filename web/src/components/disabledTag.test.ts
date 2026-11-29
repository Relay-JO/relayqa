// @vitest-environment node
// disabledTag.test.ts: the tag "Disabled" is amber on every page: grey, it sank into the page's
// background in all three themes, and a disabled place takes no result, which decides what the person does.
// Mutation: put `t-neutral` back on any one of them; this test names its line.

const sources = import.meta.glob(['/src/**/*.tsx', '!/src/**/*.test.tsx'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>

const tags = Object.entries(sources).flatMap(([path, text]) =>
  text.split('\n').flatMap((line, i) => (/badge/.test(line) && /'(common|round\.map)\.disabled'/.test(line) ? [`${path}:${i + 1}  ${line.trim()}`] : [])))

describe('the tag "Disabled"', () => {
  it('reads its pages (an empty read would pass for the wrong reason)', () => {
    expect(tags.length).toBeGreaterThanOrEqual(6)
  })

  it('is amber wherever it is drawn', () => {
    expect(tags.filter((line) => !line.includes('t-warning') || line.includes('t-neutral'))).toEqual([])
  })
})
