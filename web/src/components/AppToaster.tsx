/**
 * The single toaster.
 *
 * At the bottom on the end side of the line (left in Arabic), three at most, each gone after about 4.5 seconds. Its
 * direction follows the language and its theme the theme's switch. Its look is drawn from the tokens in toasts.css.
 */
import { Toaster } from 'sonner'

import { useLanguage } from '../i18n/language'
import { useTheme } from '../lib/theme'
import { Icon } from './Icon'

const ICONS = {
  success: <Icon name="ti-circle-check" />,
  error: <Icon name="ti-alert-circle" />,
  warning: <Icon name="ti-alert-triangle" />,
  info: <Icon name="ti-info-circle" />,
}

/** The toaster. */
export function AppToaster() {
  const { lang } = useLanguage()
  const theme = useTheme()
  const rtl = lang === 'ar'
  // Sonner knows dark and light; the cream is drawn light
  return (
    <Toaster dir={rtl ? 'rtl' : 'ltr'} theme={theme === 'dark' ? 'dark' : 'light'} position={rtl ? 'bottom-left' : 'bottom-right'}
      visibleToasts={3} duration={4500} icons={ICONS} />
  )
}
