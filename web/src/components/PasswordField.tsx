/**
 * The one password field of the tool (docs/design-system.md § 5.1), used by every form.
 *
 * An eye at its end shows the password while it is held and hides it on release. Before the eye, two small tags: CAPS
 * while Caps Lock is on, AR once an Arabic letter was typed. The browser tells Caps Lock on a key press and never tells
 * the keyboard's language, so the first tag follows the key and the second the value. Where a password is created,
 * `NewPasswordFields` adds the rule under the field and a second field that confirms it.
 */
import { useId, useState, type KeyboardEvent, type ReactNode } from 'react'

import { useLanguage } from '../i18n/language'
import { Hint } from './Hint'
import { Icon } from './Icon'

const ARABIC_LETTER = /[\u0600-\u06FF]/

/** What a password field takes: its label, its value, and what stands under it. */
interface PasswordFieldProps {
  label: string
  value: string
  onChange: (value: string) => void
  /** A rejection that belongs to this field, shown under it. */
  error?: string | null
  hint?: ReactNode
  placeholder?: string
  disabled?: boolean
  /** What the browser's password manager is told: a password that exists, or one being created. */
  autoComplete?: 'current-password' | 'new-password'
}

/** A password field with the eye and the CAPS and AR tags. */
export function PasswordField({ label, value, onChange, error, hint, placeholder, disabled, autoComplete = 'current-password' }: PasswordFieldProps) {
  const { t } = useLanguage()
  const id = useId()
  const [shown, setShown] = useState(false)
  const [caps, setCaps] = useState(false)
  /** Follow Caps Lock, which the browser tells only on a key press. */
  const readCaps = (e: KeyboardEvent<HTMLInputElement>) => setCaps(e.getModifierState('CapsLock'))
  const arabic = ARABIC_LETTER.test(value)
  return (
    <>
      <label className="field-label" htmlFor={id}>{label}</label>
      <div className={`password-box ${caps || arabic ? 'tagged' : ''}`}>
        <input id={id} className={`field ${error ? 'bad' : ''}`} type={shown ? 'text' : 'password'} value={value}
          placeholder={placeholder} disabled={disabled} autoComplete={autoComplete} aria-invalid={error ? true : undefined}
          onChange={(e) => onChange(e.target.value)} onKeyDown={readCaps} onKeyUp={readCaps} />
        <span className="password-tags">
          {caps && <Hint text={t('password.caps')}><span className="password-tag">CAPS</span></Hint>}
          {arabic && <Hint text={t('password.arabic')}><span className="password-tag">AR</span></Hint>}
        </span>
        <Hint text={t('password.hold')}>
          <button type="button" className={`password-eye ${shown ? 'on' : ''}`} aria-label={t('password.hold')} aria-pressed={shown}
            onPointerDown={() => setShown(true)} onPointerUp={() => setShown(false)} onPointerLeave={() => setShown(false)}
            onKeyDown={(e) => (e.key === ' ' || e.key === 'Enter') && setShown(true)} onKeyUp={() => setShown(false)}
            onBlur={() => setShown(false)}>
            <Icon name="ti-eye" />
          </button>
        </Hint>
      </div>
      {error && <FieldError>{error}</FieldError>}
      {hint && <div className="hint-line">{hint}</div>}
    </>
  )
}

/** A rejection beside the field it belongs to. */
export function FieldError({ children }: { children: ReactNode }) {
  return <div className="field-error" role="alert"><Icon name="ti-alert-circle" /><span>{children}</span></div>
}

/**
 * The two fields of a password that is created: the password with its rule under it, and its confirmation.
 *
 * The match is checked here, in the browser; the server takes one password. The form asks `passwordsMatch` before it
 * sends, and passes `checked` once it tried, so the mismatch shows beside the second field.
 */
export function NewPasswordFields({ label, value, onChange, confirm, onConfirm, error, checked }: {
  label: string
  value: string
  onChange: (value: string) => void
  confirm: string
  onConfirm: (value: string) => void
  error?: string | null
  /** True once the form tried to send: from then on a mismatch is shown. */
  checked: boolean
}) {
  const { t } = useLanguage()
  return (
    <>
      <PasswordField label={label} value={value} onChange={onChange} error={error} autoComplete="new-password"
        hint={error ? undefined : t('password.rule')} />
      <PasswordField label={t('password.confirm')} value={confirm} onChange={onConfirm} autoComplete="new-password"
        error={checked && !passwordsMatch(value, confirm) ? t('password.mismatch') : null} />
    </>
  )
}

/** Return whether a created password and its confirmation are the same. */
export function passwordsMatch(password: string, confirm: string): boolean {
  return password === confirm
}
