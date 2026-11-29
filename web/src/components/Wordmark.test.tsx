// Wordmark.test.tsx: the product's name is drawn from one file, in two tones, in the bar and on the sign-in card.
import { cleanup, render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { AuthShell } from './AuthShell'
import { PRODUCT_NAME, Wordmark } from './Wordmark'

afterEach(cleanup)

describe('the wordmark', () => {
  it('reads RelayQA, the second part in its own span', () => {
    const { container } = render(<Wordmark className="shell-logo" />)
    const mark = container.querySelector('.shell-logo')
    expect(mark?.textContent).toBe('RelayQA')
    expect(mark?.querySelector('span')?.textContent).toBe('QA')
    expect(mark?.getAttribute('dir')).toBe('ltr')
    expect(PRODUCT_NAME).toBe('RelayQA')
  })

  it('is the sign-in card\'s logo', () => {
    const { container } = render(<LanguageProvider><MemoryRouter><AuthShell>x</AuthShell></MemoryRouter></LanguageProvider>)
    const mark = container.querySelector('.auth-logo')
    expect(mark?.textContent).toBe('RelayQA')
    expect(mark?.querySelector('span')?.textContent).toBe('QA')
    expect(mark?.tagName).toBe('DIV')  // a block: the card's margin under the logo needs it
  })
})
