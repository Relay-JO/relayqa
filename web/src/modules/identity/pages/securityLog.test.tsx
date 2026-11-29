// securityLog.test.tsx: the security log page: one page, and what it shows depends on who opens
// it. An owner reads their project's events in the language of the UI, and a refusal from the server shows as it is.
// The admin reads every project at once and narrows to one, inside a project or with no project at all. A person who is
// not the admin never asks for the whole log.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../../i18n/language'
import { SessionProvider } from '../../../lib/SessionContext'
import type { SecurityEvent, SecurityLog } from '../../../lib/types'
import { admin, byUrl, member, refusal, stubFetch, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { TestRoutes } from '../../../test/testRoutes'
import { SecurityLogPage } from './SecurityLogPage'

const event = (id: number, slug: string | null, over: Partial<SecurityEvent> = {}): SecurityEvent => ({
  id, at: '2026-10-10T09:00:00+00:00', event_type: 'member_added', name_ar: 'إضافة عضو', name_en: 'Member added',
  done_by: 1, done_by_name: 'ليث', subject_id: null, subject_name: null, project_slug: slug, ip: '203.0.113.7', detail: null, ...over,
})
/** The projects the admin's first page of the log names, which its filter lists: the admin is a member of few, or none. */
const projects = [{ slug: 'alpha', name: 'Alpha' }, { slug: 'beta', name: 'Beta' }]

/** Open the page as the frame of project "demo" routes it, with the server's answers. */
const renderInProject = (routes: StubRoutes) => openAt('/p/demo/security-log', { projectSecurityLog: <SecurityLogPage /> }, routes)

/** Render the page with no project open, as `/security-log` is routed. */
function renderBare() {
  return render(
    <LanguageProvider><MemoryRouter initialEntries={['/security-log']}>
      <SessionProvider>
        <TestRoutes pages={{ olderSecurityLog: <SecurityLogPage />, home: <div>home</div> }} />
      </SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
}

/** The calls the page made, as "method path". */
const calls = (fetch: ReturnType<typeof stubFetch>) => fetch.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${url}`)

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('an owner reads the project security log', () => {
  it("lists the project's events with who did them and from where", async () => {
    const opened = renderInProject({
      'GET /api/p/{slug}/security-log': { total: 1, projects: [], events: [event(4, 'demo', { subject_id: 2, subject_name: 'المطوّر', detail: 'developer,tester' })] } })
    expect(await screen.findByText('Member added')).toBeTruthy()
    const row = screen.getAllByRole('row')[0].textContent!
    expect(row).toContain('ليث')
    expect(row).toContain('203.0.113.7')
    // the roles are told by name in the reader's language, not as the server stores them
    expect(row).toContain('Developer, Tester')
    expect(screen.queryAllByRole('columnheader')).toHaveLength(0)  // the list has no head row
    expect(opened.calls()).not.toContain('GET /api/admin/security-log')  // an owner never asks for the whole log
  })

  it("shows the server's refusal to a person who is not an owner", async () => {
    renderInProject({
      'GET /api/p/{slug}/security-log': refusal(403, 'PERMISSION_DENIED', "To read the project's security log you need one of these roles in this project: Owner") })
    expect((await screen.findByText("To read the project's security log you need one of these roles in this project: Owner")).className).toContain('error-box')
    expect(screen.queryByRole('table')).toBeNull()
  })

  it("points to the person's own sign-ins, which this page never shows", async () => {
    renderInProject({ 'GET /api/p/{slug}/security-log': { events: [], total: 0, projects: [] } })
    expect(await screen.findByText('Nothing recorded yet.')).toBeTruthy()
    const link = screen.getByRole('link', { name: 'My account › My sign-ins' })
    expect(link.getAttribute('href')).toBe('/p/demo/account/security')
    expect(link.className).toContain('text-link')  // coloured and underlined, so it reads as something to press
  })
})

describe('the admin reads the whole security log', () => {
  const whole = { events: [event(2, 'beta'), event(1, 'alpha'), event(3, null, { event_type: 'sign_in', name_en: 'Signed in' })], total: 3, projects }
  const routes = () => ({
    'GET /api/me': admin,
    'GET /api/admin/security-log': byUrl<SecurityLog>({
      '/api/admin/security-log?offset=0&limit=10': whole,
      '/api/admin/security-log?project=alpha&offset=0&limit=10': { events: [event(1, 'alpha')], total: 1, projects },
    }),
  })

  it('shows every project at once, outside any project, and narrows to the one chosen', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch(routes())
    renderBare()
    expect((await screen.findAllByText('beta')).length).toBeGreaterThan(0)  // the project's column, its slug
    expect(await screen.findAllByText('Member added')).toHaveLength(2)
    expect(screen.getByText('Signed in')).toBeTruthy()  // the tool's own events are in it too
    await user.click(screen.getByRole('button', { name: /All projects/ }))
    await user.click(await screen.findByRole('option', { name: 'Alpha' }))
    await waitFor(() => expect(screen.getAllByText('Member added')).toHaveLength(1))
    expect(calls(fetch)).toContain('GET /api/admin/security-log?project=alpha&offset=0&limit=10')
    expect(calls(fetch)).not.toContain('GET /api/p/demo/security-log')  // the admin has one log, not the project's
  })

  it('opens with no project at all, under the bare bar: no project button, Home, My tasks and My projects alone', async () => {
    stubFetch(routes())
    renderBare()
    expect(await screen.findAllByText('Member added')).toHaveLength(2)
    expect(screen.queryByRole('button', { name: /^Project:/ })).toBeNull()
    const bar = screen.getByRole('banner')
    expect(within(bar).getAllByRole('link').map((link) => link.textContent)).toEqual(['Home', 'My tasks', 'My projects'])
  })

  it("opens inside the project the admin opened last, under that project's bar", async () => {
    // the session names the project the admin opened last
    openAt('/security-log', { olderSecurityLog: <SecurityLogPage />, adminSecurityLog: <SecurityLogPage tool /> },
      { ...routes(), 'GET /api/me': { ...admin, last_project: 'demo' } })
    expect(await screen.findAllByText('Member added')).toHaveLength(2)
    expect(screen.getByRole('button', { name: 'Project: تجربة' })).toBeTruthy()
  })

  it("is reached from the admin's shield when no project is open, by the entry of the admin's pages", async () => {
    const user = userEvent.setup()
    stubFetch(routes())
    renderBare()
    await user.click(await screen.findByRole('button', { name: 'Admin panel' }))
    expect(screen.getAllByRole('menuitem').map((entry) => entry.textContent)).toEqual(
      ['Accounts', 'Projects', 'Tool settings', 'Security log'])
    expect(screen.getByRole('menuitem', { name: 'Security log' }).getAttribute('href')).toBe('/admin/security-log')
  })

  it("shows the server's refusal to a person who is not the admin", async () => {
    stubFetch({ ...routes(), 'GET /api/me': admin, 'GET /api/admin/security-log': refusal(403, 'ADMIN_ONLY', "Only the tool's admin may do this") })
    renderBare()
    expect(await screen.findByText("Only the tool's admin may do this")).toBeTruthy()
  })
})

describe('a person who is not the admin, with no project open', () => {
  it('is sent to Home, and never asks for the whole log', async () => {
    const fetch = stubFetch({ 'GET /api/me': member })
    renderBare()
    expect(await screen.findByText('home')).toBeTruthy()
    expect(calls(fetch).filter((call) => call.includes('security-log'))).toEqual([])
  })
})
