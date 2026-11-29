/**
 * The checks a take or give back dialog lists: one line for each branch, its codes joined by a dot, then the branch.
 */
import { Fragment } from 'react'

import { useLanguage } from '../i18n/language'
import type { CheckAt } from '../lib/types'

/**
 * Draw the checks as lines, grouped by the branch they sit in, in the order given.
 *
 * @param checks - the checks the dialog moves, each with its branch.
 */
export function CheckLines({ checks }: { checks: CheckAt[] }) {
  const { t } = useLanguage()
  const byBranch = new Map<string, string[]>()
  for (const c of checks) byBranch.set(c.branch, [...(byBranch.get(c.branch) ?? []), c.code])
  return (
    <>
      {[...byBranch].map(([branch, codes]) => (
        <div key={branch}>
          {codes.map((code, i) => <Fragment key={code}>{i > 0 && ' · '}<span className="code">{code}</span></Fragment>)}
          {' '}<span className="muted">· {t('parts.inBranch', { title: branch })}</span>
        </div>
      ))}
    </>
  )
}
