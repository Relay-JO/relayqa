/**
 * The language an open check is checked in (docs/design-system.md § 9.3): one button, "Checking in English" with
 * that language's result; a click lists every language the check takes, each with its result, and switches from there.
 *
 * The page draws one in its body and one in the pinned bar; both switch the same form.
 */
import { useCallback, useRef, useState, type ReactNode } from 'react'

import { useLanguage } from '../../../i18n/language'
import type { CheckDetail } from '../../../lib/types'
import { useDismiss } from '../../../lib/useDismiss'
import { Badge } from '../../../components/Badge'
import { Icon } from '../../../components/Icon'

/** Stands where the message puts the language's name: the message is cut here, and the name goes between the halves. */
const NAME = '\u0000'

/** Return the message with the language's name drawn in its place: the words before it quiet, the name bold. */
function around(message: string, name: string): ReactNode {
  const [before, after] = message.split(NAME)
  return <><span className="muted">{before}</span><b><bdi>{name}</bdi></b>{after}</>
}

/**
 * Draw the button and its list.
 *
 * @param where - the page's body or the pinned bar: the bar's button is a little lower.
 */
export function LanguageButton({ languages, pickedId, onPick, where }: {
  languages: CheckDetail['product_languages']
  pickedId: number | null
  onPick: (id: number) => void
  where: 'page' | 'pin'
}) {
  const { t } = useLanguage()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  const current = languages.find((l) => l.product_language.id === pickedId) ?? languages[0]
  const done = languages.filter((l) => l.result).length
  const result = (l: typeof current) => <Badge kind="results" code={l.result?.result} empty={t('check.language.notChecked')} />
  return (
    <span className={`check-lang ${where}`} ref={box}>
      <button type="button" className="btn check-lang-btn" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name="ti-language" />{around(t('check.checkingIn', { language: NAME }), current.product_language.name)}
        {result(current)}<Icon name="ti-chevron-down" />
      </button>
      {open && (
        <div className="check-lang-menu" role="menu" aria-label={t('check.language.label')}>
          <h3>{t('check.language.label')}</h3>
          {languages.map((l) => {
            const on = l.product_language.id === current.product_language.id
            return (
              <button key={l.product_language.id} type="button" role="menuitemradio" aria-checked={on} className={on ? 'on' : ''}
                onClick={() => { close(); onPick(l.product_language.id) }}>
                <bdi className="grow">{l.product_language.name}</bdi>{result(l)}
                {on ? <Icon name="ti-check" /> : <span className="ck" />}
              </button>
            )
          })}
          <div className="foot-note">{t('check.languagesFoot', { done, total: languages.length })}</div>
        </div>
      )}
    </span>
  )
}
