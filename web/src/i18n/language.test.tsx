// language.test.tsx: the language switch flips <html lang> and <html dir>, survives a reload, and the API client sends
// the language so the server can answer in it.
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'

import { listProjects } from '../lib/apiClient'
import { stubFetch } from '../test/fixtures'
import { LanguageProvider, LanguageSwitch, translate, translateCount } from './language'

afterEach(() => localStorage.clear())

describe('language', () => {
  it('starts in English left-to-right, and the switch flips to Arabic right-to-left and is remembered', async () => {
    const user = userEvent.setup()
    const first = render(<LanguageProvider><LanguageSwitch /></LanguageProvider>)
    expect([document.documentElement.lang, document.documentElement.dir]).toEqual(['en', 'ltr'])
    // closed: one flag button, no menu
    expect(screen.queryByRole('menu')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Language: English' }))
    expect(screen.getAllByRole('menuitemradio').map((b) => b.textContent)).toEqual(['English', 'العربية'])
    await user.click(screen.getByRole('menuitemradio', { name: 'العربية' }))
    expect([document.documentElement.lang, document.documentElement.dir]).toEqual(['ar', 'rtl'])
    expect(screen.queryByRole('menu')).toBeNull()  // choosing closes the menu
    first.unmount()
    render(<LanguageProvider><LanguageSwitch /></LanguageProvider>)  // a reload reads the saved choice
    expect(screen.getByRole('button', { name: 'اللغة: العربية' })).toBeTruthy()
  })

  it('titles the page RelayQA in both languages (a name is not translated)', async () => {
    const user = userEvent.setup()
    render(<LanguageProvider><LanguageSwitch /></LanguageProvider>)
    expect(document.title).toBe('RelayQA')
    await user.click(screen.getByRole('button', { name: 'Language: English' }))
    await user.click(screen.getByRole('menuitemradio', { name: 'العربية' }))
    expect(document.title).toBe('RelayQA')
  })

  it('puts a check beside the language in force, and only beside it, and moves it with the choice', async () => {
    const user = userEvent.setup()
    render(<LanguageProvider><LanguageSwitch /></LanguageProvider>)
    const checked = () => screen.getAllByRole('menuitemradio').filter((b) => b.querySelector('.lang-check')).map((b) => b.textContent)
    await user.click(screen.getByRole('button', { name: 'Language: English' }))
    expect(checked()).toEqual(['English'])
    await user.click(screen.getByRole('menuitemradio', { name: 'العربية' }))
    await user.click(screen.getByRole('button', { name: 'اللغة: العربية' }))
    expect(checked()).toEqual(['العربية'])
  })

  it('closes the menu on Escape', async () => {
    const user = userEvent.setup()
    render(<LanguageProvider><LanguageSwitch /></LanguageProvider>)
    await user.click(screen.getByRole('button', { name: 'Language: English' }))
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('menu')).toBeNull()
  })

  it('words a count by the plural forms of each language', () => {
    const counts = [0, 1, 2, 3, 11, 100]
    expect(counts.map((n) => translateCount('en', 'count.checks', n)))
      .toEqual(['0 checks', '1 check', '2 checks', '3 checks', '11 checks', '100 checks'])
    expect(counts.map((n) => translateCount('ar', 'count.checks', n)))
      .toEqual(['0 فحص', 'فحص واحد', 'فحصان', '3 فحوصات', '11 فحصاً', '100 فحص'])
  })

  it('names each language in itself', () => {
    expect([translate('en', 'lang.name'), translate('ar', 'lang.name')]).toEqual(['English', 'العربية'])
  })

  it('sends the language on every API call', async () => {
    localStorage.setItem('relayqa.lang', 'ar')
    const fetch = stubFetch({ 'GET /api/projects': [] })
    await listProjects()
    const init = fetch.mock.calls[0][1] as RequestInit
    expect((init.headers as Record<string, string>)['Accept-Language']).toBe('ar')
  })
})
