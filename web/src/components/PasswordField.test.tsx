// PasswordField.test.tsx: the one password field (design-system.md § 5.1) — the eye shows the password only while it is
// held, the CAPS tag follows the key (getModifierState), the AR tag follows an Arabic letter in the value, and a
// password that is created shows its rule and its mismatch.
import { fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { NewPasswordFields, PasswordField } from './PasswordField'

function Field({ start = '' }: { start?: string }) {
  const [value, setValue] = useState(start)
  return <LanguageProvider><PasswordField label="Password" value={value} onChange={setValue} /></LanguageProvider>
}

function TwoFields({ checked }: { checked: boolean }) {
  const [value, setValue] = useState('')
  const [confirm, setConfirm] = useState('')
  return (
    <LanguageProvider>
      <NewPasswordFields label="Password" value={value} onChange={setValue} confirm={confirm} onConfirm={setConfirm} checked={checked} />
    </LanguageProvider>
  )
}

const input = (label = 'Password') => screen.getByLabelText(label) as HTMLInputElement
const press = (capsLock: boolean) => {
  const event = new KeyboardEvent('keyup', { key: 'a', bubbles: true })
  Object.defineProperty(event, 'getModifierState', { value: (key: string) => key === 'CapsLock' && capsLock })
  fireEvent(input(), event)
}

describe('the password field', () => {
  it('shows the password only while the eye is held', () => {
    render(<Field start="secret words" />)
    const eye = screen.getByRole('button', { name: 'Hold to see the password' })
    expect(input().type).toBe('password')
    fireEvent.pointerDown(eye)
    expect(input().type).toBe('text')
    fireEvent.pointerUp(eye)
    expect(input().type).toBe('password')
    // a pointer that leaves the eye while held releases it too
    fireEvent.pointerDown(eye)
    fireEvent.pointerLeave(eye)
    expect(input().type).toBe('password')
  })

  it('shows the CAPS tag while Caps Lock is on, as the key press tells it', () => {
    render(<Field />)
    expect(screen.queryByText('CAPS')).toBeNull()
    press(true)
    expect(screen.getByText('CAPS')).toBeTruthy()
    press(false)
    expect(screen.queryByText('CAPS')).toBeNull()
  })

  it('shows the AR tag once an Arabic letter is in the value, and drops it with the letter', () => {
    render(<Field />)
    fireEvent.change(input(), { target: { value: 'abc123' } })
    expect(screen.queryByText('AR')).toBeNull()
    fireEvent.change(input(), { target: { value: 'abcض' } })
    expect(screen.getByText('AR')).toBeTruthy()
    fireEvent.change(input(), { target: { value: 'abc' } })
    expect(screen.queryByText('AR')).toBeNull()
  })
})

describe('a password that is created', () => {
  it('has its rule under the first field and a second field that confirms it', () => {
    render(<TwoFields checked={false} />)
    expect(screen.getByText(/At least 8 characters/)).toBeTruthy()
    expect(input('Confirm the password').type).toBe('password')
    expect(screen.getAllByRole('button', { name: 'Hold to see the password' })).toHaveLength(2)  // an eye on each
  })

  it('shows the mismatch beside the second field once the form tried, and not before', () => {
    const first = render(<TwoFields checked={false} />)
    fireEvent.change(input(), { target: { value: 'one password' } })
    fireEvent.change(input('Confirm the password'), { target: { value: 'another one' } })
    expect(screen.queryByText('The two passwords do not match')).toBeNull()
    first.unmount()
    render(<TwoFields checked />)
    fireEvent.change(input(), { target: { value: 'one password' } })
    fireEvent.change(input('Confirm the password'), { target: { value: 'another one' } })
    expect(screen.getByRole('alert').textContent).toBe('The two passwords do not match')
    fireEvent.change(input('Confirm the password'), { target: { value: 'one password' } })
    expect(screen.queryByRole('alert')).toBeNull()
  })
})
