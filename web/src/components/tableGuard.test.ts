// @vitest-environment node
// tableGuard.test.ts: no page writes a table itself — every table is DataTable, whose columns declare their kind, so
// a long text can never again squeeze its neighbours or stretch its row (the owner's review of 2026-10-08).

const sources = import.meta.glob(['/src/**/*.tsx', '!/src/**/*.test.tsx'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>

describe('tables', () => {
  it('reads the pages (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(sources)).toContain('/src/modules/checks/pages/NodePage.tsx')
  })

  it('are written by DataTable alone', () => {
    const raw = Object.entries(sources).flatMap(([path, text]) =>
      path === '/src/components/DataTable.tsx' ? [] :
        text.split('\n').flatMap((line, i) => (/<(table|thead|tbody|tr|td|th)[\s>]/.test(line) ? [`${path}:${i + 1}  ${line.trim()}`] : [])))
    expect(raw).toEqual([])
  })
})
