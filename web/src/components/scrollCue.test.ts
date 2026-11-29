// @vitest-environment node
/** The cue under a list that scrolls inside counts the lines still below what shows. */
import { expect, it } from 'vitest'

import { below, belowBoxes } from './ScrollCue'

const lines = Array<number>(30).fill(48)

it('counts the lines below a list of 30 at its top', () => {
  expect(below(lines, 0, 480)).toBe(20)
})

it('counts none at the end of the list', () => {
  expect(below(lines, 960, 480)).toBe(0)
})

it('counts what is left after a page down', () => {
  expect(below(lines, 432, 480)).toBe(11)
})

// a mutation that adds each box's height as `below` does counts the second and third boxes of a row as further down
it('belowBoxes counts each box of a grid by its own middle', () => {
  const grid = [0, 64, 128].flatMap((top) => [0, 1, 2].map(() => ({ top, height: 58 })))
  expect(belowBoxes(grid, 0, 130)).toBe(3)
  expect(belowBoxes(grid, 0, 200)).toBe(0)
})
