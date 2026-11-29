// @vitest-environment node
// routes.test.ts: the guard that keeps the tests on the table of pages. A test that wrote its own `<Route path="…">` would
// name an address by hand, and a page that moves would leave it drawing the old one.
const tests = import.meta.glob('/src/**/*.test.{ts,tsx}', { query: '?raw', import: 'default', eager: true }) as Record<string, string>
/** What a hand-written route looks like. It is built from two pieces so that this file does not contain it. */
const ROUTE = new RegExp('<' + 'Route[\\s>]')

describe('the tests read the table of pages', () => {
  it('reads the tests (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(tests)).toContain('/src/test/tickets.test.tsx')
    expect(Object.keys(tests).length).toBeGreaterThan(15)
  })

  it('writes no route by hand: a test names its pages to `TestRoutes`', () => {
    expect(Object.entries(tests).filter(([, text]) => ROUTE.test(text)).map(([file]) => file)).toEqual([])
  })

  it("draws no page inside the project's frame by hand: a page test opens it with `openAt`", () => {
    // the frame's providers and reads are written once, in src/test/openAt.tsx. Mutation: give one
    // moved file back its helper with `TestRoutes shell={<Layout />}`; this fails naming that file.
    const shell = new RegExp('shell=\\{<' + 'Layout')  // built from two pieces so that this file does not contain it
    expect(Object.entries(tests).filter(([, text]) => shell.test(text)).map(([file]) => file)).toEqual([])
  })
})
