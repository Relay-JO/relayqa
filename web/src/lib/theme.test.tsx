// theme.test.tsx: the theme's menu sets data-theme on <html> and the choice survives a reload; with no saved choice
// the theme follows the device, which never gives cream.
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ThemeSwitch } from '../components/ThemeSwitch'
import { LanguageProvider } from '../i18n/language'
import { initTheme } from './theme'

/** Make the device report a light or a dark preference. */
function stubDevice(light: boolean) {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: light && query.includes('light'), addEventListener: () => {} }))
}

/**
 * Start the theme as a page load does.
 *
 * `initTheme()` reads the saved choice and the device afresh, so calling it again is a reload. Re-importing the modules
 * would do the same at the cost of loading the UI library again, which under a full parallel run pushed this file past
 * the 5 s timeout.
 */
function reload() {
  initTheme()
}

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
  delete document.documentElement.dataset.theme
})

describe('theme', () => {
  it('a pick in the menu sets data-theme and closes the menu, and the choice survives a reload', async () => {
    stubDevice(false)
    const user = userEvent.setup()
    reload()
    const view = render(<LanguageProvider><ThemeSwitch /></LanguageProvider>)
    expect(document.documentElement.dataset.theme).toBe('dark')
    await user.click(screen.getByRole('button', { name: 'Theme: Dark' }))
    await user.click(screen.getByRole('menuitemradio', { name: 'Light' }))
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(screen.queryByRole('menu')).toBeNull()
    expect(screen.getByRole('button', { name: 'Theme: Light' })).toBeTruthy()  // the button shows the theme in force
    view.unmount()

    reload()
    render(<LanguageProvider><ThemeSwitch /></LanguageProvider>)
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(screen.getByRole('button', { name: 'Theme: Light' })).toBeTruthy()
  })

  it('the menu offers dark, cream and light in that order, and cream survives a reload', async () => {
    stubDevice(false)
    const user = userEvent.setup()
    reload()
    const view = render(<LanguageProvider><ThemeSwitch /></LanguageProvider>)
    await user.click(screen.getByRole('button', { name: 'Theme: Dark' }))
    const choices = screen.getAllByRole('menuitemradio')
    expect(choices.map((choice) => choice.textContent)).toEqual(['Dark', 'Cream', 'Light'])
    expect(screen.getByRole('menuitemradio', { name: 'Dark' }).getAttribute('aria-checked')).toBe('true')
    await user.click(screen.getByRole('menuitemradio', { name: 'Cream' }))
    expect(document.documentElement.dataset.theme).toBe('cream')
    view.unmount()

    reload()
    expect(document.documentElement.dataset.theme).toBe('cream')
  })

  it('with no saved choice, follows the device', async () => {
    stubDevice(true)
    reload()
    expect(document.documentElement.dataset.theme).toBe('light')
    stubDevice(false)
    reload()
    expect(document.documentElement.dataset.theme).toBe('dark')
  })

  it('the device never gives cream', async () => {
    for (const light of [true, false]) {
      stubDevice(light)
      reload()
      expect(document.documentElement.dataset.theme).not.toBe('cream')
    }
  })

  it('a saved choice wins over the device', async () => {
    localStorage.setItem('relayqa.theme', 'dark')
    stubDevice(true)
    reload()
    expect(document.documentElement.dataset.theme).toBe('dark')
  })
})
