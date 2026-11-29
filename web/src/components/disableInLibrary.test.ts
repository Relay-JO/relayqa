// @vitest-environment node
// disableInLibrary.test.ts: a section, a branch or a check is disabled and enabled in the library alone (owner,
// 2026-10-31, 08f). The act takes it out of every running round and of the rounds to come; offered on a page reached
// from a round, it read as "disable it in this round". Mutation: give PlaceMenu or CheckMenu its "Disable" item back
// with `api.setNodeActive` or `api.setCheckActive` on its page; this test names the file.

const sources = import.meta.glob(['/src/**/*.tsx', '!/src/**/*.test.tsx'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>

describe('disabling a place or a check', () => {
  it('reads the pages (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(sources)).toContain('/src/modules/checks/pages/LibraryPage.tsx')
  })

  it('is the library\'s alone', () => {
    const callers = Object.entries(sources)
      .filter(([, text]) => /\bapi\.(setNodeActive|setCheckActive)\(/.test(text))
      .map(([path]) => path)
    expect(callers).toEqual(['/src/modules/checks/pages/LibraryPage.tsx'])
  })
})
