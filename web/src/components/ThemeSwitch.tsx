/**
 * The theme's button: the icon of the theme in force; it opens a menu of the three themes, each with its icon and its
 * name, and a green check beside the one in force. A pick closes the menu.
 */
import { useCallback, useRef, useState } from 'react'

import { useLanguage } from '../i18n/language'
import { THEMES, setTheme, useTheme, type Theme } from '../lib/theme'
import { useDismiss } from '../lib/useDismiss'
import { Icon } from './Icon'

/** Each theme's icon. */
const ICONS: Record<Theme, string> = { dark: 'ti-moon', cream: 'ti-coffee', light: 'ti-sun' }

/** The theme's button and its menu. */
export function ThemeSwitch() {
  const theme = useTheme()
  const { t } = useLanguage()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  return (
    <div className="theme-switch" ref={box}>
      <button type="button" className="icon-btn" aria-haspopup="menu" aria-expanded={open}
        aria-label={`${t('theme.switch')}: ${t(`theme.${theme}`)}`} onClick={() => setOpen(!open)}>
        <Icon name={ICONS[theme]} />
      </button>
      {open && (
        <div className="theme-menu" role="menu" aria-label={t('theme.switch')}>
          {THEMES.map((name) => (
            <button key={name} type="button" role="menuitemradio" aria-checked={theme === name}
              className={theme === name ? 'on' : ''} onClick={() => { setTheme(name); setOpen(false) }}>
              <Icon name={ICONS[name]} />{t(`theme.${name}`)}
              {theme === name && <Icon name="ti-check" className="lang-check" />}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
