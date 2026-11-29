// Icon.test.tsx: an icon is a character of the icon font, so it never reaches a screen reader; an icon that alone says
// something gives it as words.
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Icon } from './Icon'

/** The icon elements drawn. */
const glyphs = (container: HTMLElement) => [...container.querySelectorAll('i')]

describe('an icon', () => {
  it('draws its name and the classes added, hidden from a screen reader', () => {
    const { container } = render(<Icon name="ti-lock" className="muted accent" />)
    expect(glyphs(container).map((i) => [i.className, i.getAttribute('aria-hidden')])).toEqual([['ti ti-lock muted accent', 'true']])
  })

  it('takes no class when none is added', () => {
    const { container } = render(<Icon name="ti-x" />)
    expect(glyphs(container).map((i) => i.className)).toEqual(['ti ti-x'])
  })

  it('that alone says something gives it as words for a screen reader, beside the icon and still hidden', () => {
    const { container } = render(<Icon name="ti-lock" label="Blocked by a note" />)
    expect([...container.children].map((x) => [x.tagName, x.className, x.getAttribute('aria-hidden'), x.textContent])).toEqual([
      ['I', 'ti ti-lock', 'true', ''],
      ['SPAN', 'sr-only', null, 'Blocked by a note'],
    ])
  })
})
