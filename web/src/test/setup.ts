// setup.ts: runs before every test file. Testing Library's `findBy` and `waitFor` give up after 1 s; under a full
// parallel run a page's first render, or the page a click leads to, can pass that on the owner's machine, so a test failed
// one at random. The timeout is there to catch a page that never draws, not a slow one.
import { cleanup, configure } from '@testing-library/react'
import { afterEach, expect } from 'vitest'

configure({ asyncUtilTimeout: 5000 })

/**
 * React's `act` warnings printed while the current test runs: a test that lets the page change outside `act` fails by
 * its name. A plain function, not a spy: `vi.restoreAllMocks()` in a test file would restore
 * a spy and silence it. It still prints every error.
 */
const actWarnings: string[] = []
const printError = console.error
console.error = (...args: unknown[]) => {
  if (String(args[0]).includes('not wrapped in act')) actWarnings.push(String(args[0]))
  printError(...args)
}

afterEach(() => {
  cleanup()
  expect(actWarnings.splice(0)).toEqual([])
})
