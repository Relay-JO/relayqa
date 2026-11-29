/**
 * The current UI language, English or Arabic.
 *
 * The choice persists per browser, sets `<html lang>` and `<html dir>`, and is read by the API client so the server
 * answers rejections in the same language.
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import gbFlag from 'flag-icons/flags/4x3/gb.svg'
import saFlag from 'flag-icons/flags/4x3/sa.svg'
import { I18nProvider } from 'react-aria-components'

import { Icon } from '../components/Icon'
import { PRODUCT_NAME } from '../components/Wordmark'
import { readSaved, save } from '../lib/storage'
import type { Me } from '../lib/types'
import { useDismiss } from '../lib/useDismiss'
import { ar } from './ar'
import { en, type MessageKey, type PluralKey } from './en'

/** A language the UI speaks, as the server lists the account's languages. */
export type Lang = Me['lang']
const STORAGE_KEY = 'lang'
const CATALOGS: Record<Lang, Record<MessageKey, string>> = { en, ar }
/** Every language the UI speaks: the keys of the catalogs, which the type forces to name each language of the description. */
export const LANGS = Object.keys(CATALOGS) as Lang[]
const DIRECTION: Record<Lang, 'ltr' | 'rtl'> = { en: 'ltr', ar: 'rtl' }
/** Image files, not emoji: Windows draws emoji flags as two letters ("GB"); the sign-in's language menu and the bar's language button (design-system.md § 8) show them. */
export const FLAGS: Record<Lang, string> = { en: gbFlag, ar: saFlag }

/** Return the saved language, or English for a first visit. */
export function storedLang(): Lang {
  const saved = readSaved(STORAGE_KEY)
  return saved === 'ar' || saved === 'en' ? saved : 'en'
}

/** Return one message in one language, with its placeholders filled. */
export function translate(lang: Lang, key: MessageKey, params?: Record<string, string | number>): string {
  const text = CATALOGS[lang][key]
  return params ? text.replace(/\{(\w+)\}/g, (_, name: string) => String(params[name] ?? `{${name}}`)) : text
}

/** Each language's plural rule: English has `one` and `other`; Arabic adds `zero`, `two`, `few` and `many`. */
const PLURAL_RULES: Record<Lang, Intl.PluralRules> = { en: new Intl.PluralRules('en'), ar: new Intl.PluralRules('ar') }

/**
 * Return a message whose wording follows a count: `{key}.{form}`, the form chosen by the language's plural rule.
 *
 * `{n}` is filled with the count.
 */
export function translateCount(lang: Lang, key: PluralKey, n: number, params?: Record<string, string | number>): string {
  return translate(lang, `${key}.${PLURAL_RULES[lang].select(n)}` as MessageKey, { n, ...params })
}

/** The values that fill a message's placeholders. */
export type Params = Record<string, string | number>

/** What `useLanguage()` returns: the language, its setter, `t()` and `tn()`. */
interface LanguageValue {
  lang: Lang
  setLang: (lang: Lang) => void
  t: (key: MessageKey, params?: Params) => string
  tn: (key: PluralKey, n: number, params?: Params) => string
}

const Ctx = createContext<LanguageValue | null>(null)

/** Hold the language for the whole app and apply it to `<html>`. */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(storedLang)
  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = DIRECTION[lang]
    document.title = PRODUCT_NAME
  }, [lang])
  const setLang = useCallback((next: Lang) => {
    save(STORAGE_KEY, next)
    setLangState(next)
  }, [])
  const t = useCallback((key: MessageKey, params?: Params) => translate(lang, key, params), [lang])
  const tn = useCallback((key: PluralKey, n: number, params?: Params) => translateCount(lang, key, n, params), [lang])
  // React Aria's widgets (dropdowns) take their direction and their own words from the same language
  return <Ctx.Provider value={{ lang, setLang, t, tn }}><I18nProvider locale={lang}>{children}</I18nProvider></Ctx.Provider>
}

/** Return the current language, its setter and `t()`. */
export function useLanguage(): LanguageValue {
  const value = useContext(Ctx)
  if (!value) throw new Error('useLanguage outside LanguageProvider')
  return value
}

/**
 * A flag button showing the current language; it opens a menu of every language, each with its flag and its own name,
 * and a green check beside the one in force.
 *
 * The sign-in's corner and the top bar, before the bell (design-system.md § 8), show it.
 */
export function LanguageSwitch() {
  const { lang, setLang, t } = useLanguage()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  return (
    <div className="lang-switch" ref={box}>
      <button type="button" className="lang-current" aria-haspopup="menu" aria-expanded={open}
        aria-label={`${t('lang.switch')}: ${translate(lang, 'lang.name')}`} onClick={() => setOpen(!open)}>
        <img src={FLAGS[lang]} alt="" />
      </button>
      {open && (
        <div className="lang-menu" role="menu" aria-label={t('lang.switch')}>
          {LANGS.map((code) => (
            <button key={code} type="button" role="menuitemradio" aria-checked={lang === code} lang={code}
              className={lang === code ? 'on' : ''} onClick={() => { setLang(code); setOpen(false) }}>
              <img src={FLAGS[code]} alt="" />{translate(code, 'lang.name')}
              {lang === code && <Icon name="ti-check" className="lang-check" />}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
