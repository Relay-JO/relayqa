/** How the hot spots map fills the height it has (docs/design-system.md § 9.4): a pure sum of what the drawing measured. */

/** The gap between boxes in px. */
export const GAP = 6
/** The lowest row a box takes, in px. */
export const ROW_MIN = 54
/** The tallest row a box takes, in px. */
export const ROW_MAX = 140
/** The narrowest box, in px. */
export const BOX_MIN_WIDTH = 104
/** The height of the line under the list ("N sections below"), in px. */
export const CUE = 34

/** The map's sizes for one window. */
export interface MapSize { columns: number; row: number; height: number; scrolls: boolean; rows: number }

/** Return the height `rows` rows of `row` px take. */
function tall(rows: number, row: number): number {
  return rows * row + (rows - 1) * GAP
}

/** Return the sizes for `count` boxes in a list `width` wide with `room` px of height. A box stays wider than it is tall. */
export function fitBoxes(count: number, width: number, room: number): MapSize {
  const maxColumns = Math.max(1, Math.min(count, Math.floor((width + GAP) / (BOX_MIN_WIDTH + GAP))))
  const minColumns = Math.min(maxColumns, count <= 8 ? 3 : 4)
  const cap = (c: number) => Math.max(ROW_MIN, Math.min(ROW_MAX, ((width - (c - 1) * GAP) / c) * 0.8))
  let columns = minColumns
  for (let c = maxColumns; c >= minColumns; c--) {
    if (tall(Math.ceil(count / c), cap(c)) >= room) { columns = c; break }
  }
  const needed = Math.ceil(count / columns)
  const scrolls = tall(needed, ROW_MIN) > room + CUE
  const rows = scrolls ? Math.max(3, Math.floor((room + GAP) / (ROW_MIN + GAP))) : needed
  const space = scrolls ? room : room + CUE
  const row = Math.floor(Math.min(cap(columns), Math.max(ROW_MIN, (space - (rows - 1) * GAP) / rows)))
  return { columns, row, height: tall(Math.min(rows, needed), row), scrolls, rows }
}
