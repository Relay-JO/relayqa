/**
 * The admin's tool settings: the sign-up card, then
 * the Email part (design-system.md § 9.5).
 */
import { AdminFrame } from '../../../components/AdminFrame'
import { EmailPart } from '../components/EmailPart'
import { RefusalNote } from '../../../components/RefusalNote'
import { useLanguage } from '../../../i18n/language'
import { setOpenSignUp } from '../../../lib/apiClient'
import { notify } from '../../../lib/notify'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'

/** The admin's settings page, in the admin's frame. */
export function AdminSettingsPage() {
  return <AdminFrame page="adminSettings"><Settings /></AdminFrame>
}

/** The settings and their switches. */
function Settings() {
  const { t } = useLanguage()
  const { data, error, setData } = useLoad('GET /api/admin/settings', {})
  const { execute, refusal } = useCommand()
  const open = !!data?.open_sign_up

  /** Open or close sign-up, and say which. */
  async function toggle() {
    await execute(() => setOpenSignUp(!open), (saved) => {
      setData(saved)
      notify.success(t(saved.open_sign_up ? 'adminSettings.opened' : 'adminSettings.closed'))
    })
  }

  return (
    <section className="admin-settings">
      <div className="page-head"><div className="grow"><h1>{t('adminSettings.title')}</h1></div></div>
      <RefusalNote box message={error ?? refusal?.message} />
      {data && (
        <div className="card setting">
          <div className="grow">
            <div className="row wrap">
              <b>{t('adminSettings.openSignUp')}</b>
              <span className={`badge plain ${open ? 't-warning' : 't-neutral'}`}>{t(open ? 'adminSettings.on' : 'adminSettings.off')}</span>
            </div>
            <div className="hint-line">{t(open ? 'adminSettings.onNote' : 'adminSettings.offNote')}</div>
          </div>
          <button type="button" role="switch" aria-checked={open} aria-label={t('adminSettings.openSignUp')}
            className={`switch ${open ? 'on' : ''}`} onClick={() => void toggle()}></button>
        </div>
      )}
      {data && <EmailPart settings={data} onSaved={setData} />}
    </section>
  )
}
