// Tabs.test.tsx: the one tab row moves by the arrow keys in reading order, keeps one tab in the Tab order, and names
// its panel by the chosen tab.
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { save } from '../lib/storage'
import { Tabs } from './Tabs'

/** The row's three tabs. */
const KEYS = ['one', 'two', 'three'] as const
type Key = typeof KEYS[number]

/** A row that keeps its own pick, with a button after its panel. */
function Row() {
  const [chosen, pick] = useState<Key>('one')
  return (
    <>
      <Tabs label="Numbers" chosen={chosen} onPick={pick} items={KEYS.map((id) => ({ id, content: id }))}>
        <p>panel of {chosen}</p>
      </Tabs>
      <button type="button">after</button>
    </>
  )
}

/** Draw the row in the language given, and return the keyboard. */
function draw(lang: 'en' | 'ar') {
  save('lang', lang)
  render(<LanguageProvider><Row /></LanguageProvider>)
  return userEvent.setup()
}

const tab = (name: string) => screen.getByRole('tab', { name })
/** The names of the chosen tabs and of the tabs in the Tab order, and the name of the one with the focus. */
const state = () => {
  const all = screen.getAllByRole('tab')
  return {
    chosen: all.filter((t) => t.getAttribute('aria-selected') === 'true').map((t) => t.textContent),
    stops: all.filter((t) => t.tabIndex === 0).map((t) => t.textContent),
    focused: document.activeElement?.textContent,
  }
}
/** The state of a row where one tab is chosen, focused and the only stop. */
const on = (name: Key) => ({ chosen: [name], stops: [name], focused: name })

afterEach(() => localStorage.clear())

describe('a tab row', () => {
  it('moves the pick by the arrows in reading order, round the ends, and to the ends by Home and End', async () => {
    const user = draw('en')
    await user.tab()
    expect(state()).toEqual(on('one'))
    for (const [key, chosen] of [['ArrowRight', 'two'], ['ArrowLeft', 'one'], ['ArrowLeft', 'three'], ['Home', 'one'], ['End', 'three']] as const) {
      await user.keyboard(`{${key}}`)
      expect(state(), key).toEqual(on(chosen))
      expect(screen.getByText(`panel of ${chosen}`)).toBeTruthy()
    }
  })

  it('reverses the arrows in Arabic', async () => {
    const user = draw('ar')
    await user.tab()
    await user.keyboard('{ArrowLeft}')
    expect(state()).toEqual(on('two'))
    await user.keyboard('{ArrowRight}')
    expect(state()).toEqual(on('one'))
  })

  it('is one stop: Tab leaves the row for its panel, then what follows', async () => {
    const user = draw('en')
    await user.tab()
    await user.tab()
    expect(document.activeElement).toBe(screen.getByRole('tabpanel'))
    await user.tab()
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'after' }))
  })

  it('names the panel by the chosen tab, and points that tab to it', async () => {
    const user = draw('en')
    expect(screen.getByRole('tablist', { name: 'Numbers' })).toBeTruthy()
    for (const name of ['one', 'two'] as const) {
      await user.click(tab(name))
      const panel = screen.getByRole('tabpanel', { name })
      expect(panel.getAttribute('aria-labelledby')).toBe(tab(name).id)
      expect(tab(name).getAttribute('aria-controls')).toBe(panel.id)
    }
  })

  it('marks the chosen tab `on`, and no other', async () => {
    const user = draw('en')
    await user.click(tab('two'))
    expect(screen.getAllByRole('tab').map((t) => t.classList.contains('on'))).toEqual([false, true, false])
  })
})

/** A row of links, as the invitation's two ways are drawn. */
function Links({ picked }: { picked: string[] }) {
  const [chosen, pick] = useState('first')
  return (
    <Tabs label="Ways" chosen={chosen} onPick={(next) => { picked.push(next); pick(next) }}
      items={[{ id: 'first', href: '#first', content: 'first' }, { id: 'second', href: '#second', content: 'second' }]}>
      <p>panel of {chosen}</p>
    </Tabs>
  )
}

describe('a row of links', () => {
  /** Draw the row of links, and return the keyboard with the picks it made. */
  function drawLinks() {
    const picked: string[] = []
    render(<LanguageProvider><Links picked={picked} /></LanguageProvider>)
    return { user: userEvent.setup(), picked }
  }

  it('keeps each address on its tab and picks by a click, leaving the address of the page', async () => {
    const { user, picked } = drawLinks()
    expect(screen.getAllByRole('tab').map((t) => t.getAttribute('href'))).toEqual(['#first', '#second'])
    await user.click(tab('second'))
    expect(screen.getByRole('tabpanel', { name: 'second' }).textContent).toBe('panel of second')
    expect(new Set(picked)).toEqual(new Set(['second']))
    expect(window.location.hash).toBe('')
    await user.click(tab('first'))
    expect(screen.getByRole('tabpanel', { name: 'first' })).toBeTruthy()
    expect(window.location.hash).toBe('')
  })

  it('picks by the arrows and by Space, leaving the address of the page', async () => {
    const { user } = drawLinks()
    await user.tab()
    await user.keyboard('{ArrowRight}')
    expect(state()).toEqual({ chosen: ['second'], stops: ['second'], focused: 'second' })
    await user.keyboard('{Home}')
    await user.keyboard(' ')
    expect(state()).toEqual({ chosen: ['first'], stops: ['first'], focused: 'first' })
    expect(window.location.hash).toBe('')
  })
})
