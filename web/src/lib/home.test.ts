// @vitest-environment node
// home.test.ts: what the page "Home" decides over its answer: the search's match and the count of the urgent ones.
import { tasks } from '../test/fixtures'
import { matches, urgentCount } from './home'
import { tasksOf } from './myTasks'

describe("Home's lists", () => {
  it('matches whatever the case, and an empty search matches all', () => {
    expect(matches('Shop', 'sHO')).toBe(true)
    expect(matches('Shop', 'demo')).toBe(false)
    expect(matches('Shop', '  ')).toBe(true)
  })

  it('counts the urgent tasks', () => {
    expect(urgentCount(tasksOf(tasks))).toBe(1)
    expect(urgentCount([])).toBe(0)
  })
})
