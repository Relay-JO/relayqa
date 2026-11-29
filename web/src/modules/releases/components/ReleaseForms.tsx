/**
 * The forms of a release, drawn in the card where the words stand (docs/design-system.md § 9.1): the release's
 * name and target date (new, or corrected), the readiness verdict, and the confirmation of "released".
 *
 * Each sends its write and leaves through `onDone`; a refusal shows in the form. Esc and "Cancel" leave it (the card's
 * address drops `form`), and Enter in a field saves.
 */
import { useId, useState, type FormEvent } from 'react'

import { useLanguage } from '../../../i18n/language'
import { isolated } from '../../../lib/format'
import { useProject } from '../../../lib/ProjectContext'
import type { Release, ReleasePage } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { Icon } from '../../../components/Icon'
import { RefusalNote } from '../../../components/RefusalNote'
import { SegmentedSwitch } from '../../../components/SegmentedSwitch'

/**
 * The form of a release's name and target date: a new release, or the correction of an open one.
 *
 * @param release - the open release corrected; absent for a new one.
 * @param name - the name a new release starts with (a hotfix's suggestion).
 * @param onDone - called with the release the server saved.
 * @param onCancel - called when the form is left unsaved.
 *
 * Its "Save" stands at the head's end, where the release card's "Edit" stood (design-system.md § 5.3).
 */
export function ReleaseForm({ release, name: suggested, onDone, onCancel }: {
  release?: Release
  name?: string | null
  onDone: (release: Release) => void
  onCancel: () => void
}) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { execute, sending, refusal } = useCommand()
  const [name, setName] = useState(release?.name ?? suggested ?? '')
  const [target, setTarget] = useState(release?.target_date ?? '')
  const id = useId()

  /** Send the name and the date typed; an empty date is none. */
  function submit(e: FormEvent) {
    e.preventDefault()
    const body = { name: name.trim(), target_date: target || null }
    void execute(() => (release ? api.updateRelease(release.id, body) : api.createRelease(body)), onDone)
  }

  return (
    <form className="releases-new" onSubmit={submit}>
      <div className="lc-rh">
        <Icon name="ti-package" />
        <h2>{release ? t('releases.editTitle', { name: release.name }) : t('releases.new')}</h2>
        <span className="grow" />
        <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
        <button type="submit" className="btn sm primary" disabled={sending || !name.trim()}><Icon name="ti-device-floppy" />{t('common.save')}</button>
      </div>
      <div className="releases-fields">
        <div className="lb-f">
          <label className="field-label req" htmlFor={`${id}-name`}>{t('releases.name')}</label>
          <input id={`${id}-name`} className={`field ${refusal ? 'bad' : ''}`} autoFocus value={name} placeholder="2.6" maxLength={40} autoComplete="off"
            onChange={(e) => setName(e.target.value)} />
          <RefusalNote message={refusal?.message} />
        </div>
        <div className="lb-f">
          <label className="field-label" htmlFor={`${id}-target`}>{t('releases.targetDate')}</label>
          <input id={`${id}-target`} className="field ltr" type="date" value={target} onChange={(e) => setTarget(e.target.value)} />
          <span className="hint-line">{t('releases.noTargetHint')}</span>
        </div>
      </div>
    </form>
  )
}

/**
 * The readiness verdict's form: ready, or not ready with the reason, which "not ready" requires.
 *
 * @param page - the release's page, which holds the verdict now.
 */
export function VerdictForm({ page, onDone, onCancel }: { page: ReleasePage; onDone: () => void; onCancel: () => void }) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { execute, sending, refusal } = useCommand()
  const now = page.verdict
  const id = useId()
  const [verdict, setVerdict] = useState<'ready' | 'not_ready'>(now?.verdict ?? 'ready')
  const [reason, setReason] = useState(now?.reason ?? '')

  /** Send the verdict chosen; a "ready" carries no reason. */
  function submit(e: FormEvent) {
    e.preventDefault()
    void execute(() => api.giveVerdict(page.release.id, { verdict, reason: verdict === 'ready' ? null : reason.trim() }), onDone)
  }

  return (
    <form className="releases-form" onSubmit={submit}>
      <SegmentedSwitch label={t('releases.verdict')} value={verdict} onChange={setVerdict} options={[
        { value: 'ready', label: t('release.verdict.ready') },
        { value: 'not_ready', label: t('release.verdict.notReady') },
      ]} />
      {verdict === 'not_ready' && (
        <div className="lb-f">
          <label className="field-label req" htmlFor={`${id}-reason`}>{t('release.verdict.reason')}</label>
          <textarea id={`${id}-reason`} className={`field ${refusal ? 'bad' : ''}`} autoFocus rows={2} maxLength={2000} value={reason} onChange={(e) => setReason(e.target.value)} />
        </div>
      )}
      <RefusalNote message={refusal?.message} />
      <div className="releases-acts">
        <button type="submit" className="btn sm primary" disabled={sending || (verdict === 'not_ready' && !reason.trim())}>
          <Icon name="ti-device-floppy" />{t('common.save')}
        </button>
        <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
      </div>
    </form>
  )
}

/** The question before a release is marked released: no round opens in it afterwards, and the answer is "Yes, released". */
export function ReleasedConfirm({ release, onDone, onCancel }: { release: Release; onDone: () => void; onCancel: () => void }) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { execute, sending, refusal } = useCommand()
  return (
    <div className="releases-form releases-sure">
      <p className="small">{t('releases.releaseSure', { name: isolated(release.name) })}</p>
      <RefusalNote message={refusal?.message} />
      <div className="releases-acts">
        <button type="button" className="btn sm primary" disabled={sending} autoFocus onClick={() => void execute(() => api.markReleased(release.id), onDone)}>
          <Icon name="ti-package-export" />{t('releases.yesReleased')}
        </button>
        <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
      </div>
    </div>
  )
}
