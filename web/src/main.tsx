/**
 * The entry point: the bundled fonts (the tool never calls a font service), the theme, and the router.
 *
 * Every page, its address and where it stands is a row of `lib/pages.ts`, and `components/AppRoutes.tsx` draws them.
 * The session wraps them all.
 */
import '@fontsource/inter/latin-400.css'
import '@fontsource/inter/latin-500.css'
import '@fontsource/inter/latin-600.css'
import '@fontsource/inter/latin-700.css'
import '@fontsource/ibm-plex-sans-arabic/arabic-400.css'
import '@fontsource/ibm-plex-sans-arabic/arabic-500.css'
import '@fontsource/ibm-plex-sans-arabic/arabic-600.css'
import '@fontsource/ibm-plex-sans-arabic/arabic-700.css'
import '@fontsource/jetbrains-mono/latin-400.css'
import '@fontsource/jetbrains-mono/latin-500.css'
import '@tabler/icons-webfont/dist/tabler-icons.min.css'
import './styles/index.css'

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'

import { AppRoutes } from './components/AppRoutes'
import { LanguageProvider } from './i18n/language'
import { SessionProvider } from './lib/SessionContext'
import { initTheme } from './lib/theme'

initTheme()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <LanguageProvider>
    <BrowserRouter>
    <SessionProvider>
      <AppRoutes />
    </SessionProvider>
    </BrowserRouter>
    </LanguageProvider>
  </StrictMode>,
)
