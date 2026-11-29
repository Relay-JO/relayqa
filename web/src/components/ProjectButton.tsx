/**
 * The project button of the bar (docs/design-system.md § 8): the project's mark, its name and the person's roles in
 * it as letter circles, on one line.
 *
 * A red dot on the mark says something waits for the person in another project; while the person is away here, a
 * warning badge follows the name. It opens the project's half of the "where" menu (design-system.md § 8). Everything it shows is the
 * frame's (`boot.my_projects`), so it sends no read of its own.
 */
import { useCallback, useRef, useState } from 'react'

import { useLanguage } from '../i18n/language'
import { useProject } from '../lib/ProjectContext'
import { useDismiss } from '../lib/useDismiss'
import { Hint } from './Hint'
import { Icon } from './Icon'
import { RoleCircles } from './Roles'
import { WhereMenu } from './WhereMenu'

/**
 * The project button and the menu it opens. While the project's values fade from one project to another (`faded`), it
 * opens nothing.
 */
export function ProjectButton({ faded = false }: { faded?: boolean }) {
  const { boot, slug } = useProject()
  const { t } = useLanguage()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  const name = boot.project.name
  const waitsElsewhere = boot.my_projects.some((p) => p.slug !== slug && p.waiting > 0)
  return (
    <div className="shell-where-box" ref={box} inert={faded}>
      <Hint text={name}>
        <button type="button" className={`shell-where ${boot.away ? 'away' : ''}`} aria-haspopup="menu" aria-expanded={open}
          aria-label={`${t('nav.project')}: ${name}`} onClick={() => setOpen(!open)}>
          <span className="shell-mark">
            <span aria-hidden>{[...name][0]}</span>
            {waitsElsewhere && <span className="shell-mark-dot" role="img" aria-label={t('nav.waitsElsewhere')} />}
          </span>
          <span className="one"><b className="name">{name}</b><RoleCircles roles={boot.my_roles} /></span>
          {boot.away && <span className="badge t-warning">{t('state.away')}</span>}
          <Icon name="ti-selector" />
        </button>
      </Hint>
      {open && <WhereMenu half="project" onClose={close} />}
    </div>
  )
}
