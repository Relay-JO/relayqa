// @vitest-environment node
/** The hot spots map fills the height it has with whole rows (docs/design-system.md § 9.4). */
import { expect, it } from 'vitest'

import { CUE, fitBoxes, GAP, ROW_MIN } from './hotMap'

/** The list's width beside the panel on a Full HD screen: the page's 1200px less the card's padding and the panel. */
const WIDTH = 878

/** Return a box's width for the columns. */
const boxWidth = (width: number, columns: number) => (width - (columns - 1) * GAP) / columns

it('fills the room with 24 sections and scrolls nothing', () => {
  const size = fitBoxes(24, WIDTH, 500)
  expect(size.scrolls).toBe(false)
  expect(size.height).toBeGreaterThanOrEqual(500)
  expect(size.height).toBeLessThanOrEqual(500 + CUE)
})

// a mutation that drops the .8 of the cap lets a box on a narrow list grow nearly square
it('keeps a box wider than it is tall', () => {
  for (const [count, width, room] of [[6, 400, 900], [24, WIDTH, 500], [24, WIDTH, 900], [60, WIDTH, 300]]) {
    const size = fitBoxes(count, width, room)
    expect(size.row).toBeLessThanOrEqual(boxWidth(width, size.columns) * 0.8)
  }
})

it('drops columns on a tall screen with few sections', () => {
  expect(fitBoxes(24, WIDTH, 900).columns).toBeLessThan(fitBoxes(24, WIDTH, 500).columns)
})

it('holds whole rows and scrolls with 60 on a short screen', () => {
  const size = fitBoxes(60, WIDTH, 300)
  expect(size.scrolls).toBe(true)
  expect(size.height).toBe(size.rows * size.row + (size.rows - 1) * GAP)
  expect(size.height).toBeLessThanOrEqual(300)
})

it('never goes under the lowest row', () => {
  const size = fitBoxes(60, WIDTH, 100)
  expect(size.row).toBeGreaterThanOrEqual(ROW_MIN)
  expect(size.rows).toBeGreaterThanOrEqual(3)
})
