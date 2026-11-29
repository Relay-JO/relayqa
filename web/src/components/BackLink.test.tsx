// BackLink.test.tsx: the way back names the place it returns to in the language in force, so a language chosen on the page
// changes the name at once; a place whose name is data (a code) keeps the one it was given.
import { act, cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { LanguageProvider, useLanguage } from '../i18n/language'
import type { Origin } from '../lib/wayBack'
import { BackLink } from './BackLink'

/** A button that chooses Arabic, drawn beside the link. */
function ChooseArabic() {
  const { setLang } = useLanguage()
  return <button onClick={() => setLang('ar')}>arabic</button>
}

/** Draw the link for an origin. */
function renderLink(back: Origin) {
  render(<LanguageProvider><MemoryRouter><BackLink back={back} goBack={() => undefined} /><ChooseArabic /></MemoryRouter></LanguageProvider>)
}

afterEach(cleanup)

describe('the way back after a language change', () => {
  it('a place named by words is worded again in the new language', () => {
    renderLink({ to: '/p/demo/releases', label: 'Releases', icon: 'ti-package', scroll: 0, words: { key: 'nav.releases' } })
    expect(screen.getByRole('button', { name: 'Back to Releases' })).toBeTruthy()
    act(() => screen.getByRole('button', { name: 'arabic' }).click())
    expect(screen.queryByRole('button', { name: 'Back to Releases' })).toBeNull()
    expect(screen.getByText('الإصدارات')).toBeTruthy()
  })

  it('a place named by data keeps its label', () => {
    renderLink({ to: '/p/demo/checks/SAL-001', label: 'SAL-001', icon: 'ti-checkbox', scroll: 0 })
    act(() => screen.getByRole('button', { name: 'arabic' }).click())
    expect(screen.getByText('SAL-001')).toBeTruthy()
  })
})
