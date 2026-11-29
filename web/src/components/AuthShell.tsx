/**
 * The frame of the pages outside the tool's frame (docs/design-system.md § 4.1): sign-in and the first run.
 *
 * One card in the middle of the page, with the logo, and the dark/light and language buttons in the corner.
 */
import type { ReactNode } from 'react'

import { LanguageSwitch } from '../i18n/language'
import { ThemeSwitch } from './ThemeSwitch'
import { AppToaster } from './AppToaster'
import { Wordmark } from './Wordmark'

/**
 * The card in the middle of the page.
 *
 * @param wide - a wider card, for a form with more fields (the first run).
 */
export function AuthShell({ children, wide }: { children: ReactNode; wide?: boolean }) {
  return (
    <div className="auth">
      <div className="auth-tools"><ThemeSwitch /><LanguageSwitch /></div>
      <main className={`card auth-card ${wide ? 'wide' : ''}`}>
        <Wordmark className="auth-logo" as="div" />
        {children}
      </main>
      <AppToaster />
    </div>
  )
}

/** A message that stands in a form: a refusal (danger), a lock (warning), an invitation (accent) or a plain note (neutral). */
export function Callout({ tone, children }: { tone: 'danger' | 'warning' | 'accent' | 'neutral'; children: ReactNode }) {
  return <div className={`callout t-${tone}`} role={tone === 'accent' || tone === 'neutral' ? undefined : 'alert'}>{children}</div>
}
