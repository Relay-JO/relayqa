// projectSettings.test.tsx: the project settings page, as design-system.md § 9.5 draws it. Every
// member reads the environments and the product languages; only an owner sees the buttons that change them. A project
// that was just created opens on this page, with a callout that invites the first environments.
import { act, cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { toast } from 'sonner'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { markStale } from '../lib/stale'
import type { Bootstrap, Environment, ProductLanguage, ProjectSettings } from '../lib/types'
import { boot, refusal, type StubRoutes } from './fixtures'
import { openAt } from './openAt'
import { ProjectSettingsPage } from '../modules/projects/pages/ProjectSettingsPage'
import { ProjectsPage } from '../modules/views/pages/ProjectsPage'

const NO_PROJECTS = { projects: [], last_project: null, invitations: [] }

/** An environment of the settings read. */
const environment = (id: number, name: string, over: Partial<Environment> = {}): Environment => ({ id, name, is_active: true, round_count: 0, ...over })

/** A product language of the settings read: used by no check, and checked in none. */
const language = (id: number, name: string, over: Partial<ProductLanguage> = {}): ProductLanguage => ({
  id, name, is_active: true, in_use: false, check_count: 0, ...over,
})

/** What an owner reads: two environments, no product language. */
const OWNER: ProjectSettings = {
  environments: [environment(1, 'Windows 10'), environment(2, 'Windows 11')], product_languages: [],
}

/** Show where the router is, so a test reads the address a page led to. */
function Where() {
  const { pathname, search } = useLocation()
  return <div data-testid="where">{pathname}{search}</div>
}

/** Open the settings page at an address, with the stand-in answering the routes given on top of the owner's read. */
function renderSettings(settings: ProjectSettings, routes: StubRoutes = {}, at = '/p/demo/settings', frame: Bootstrap = boot) {
  const framed: Bootstrap = { ...frame, project: { ...frame.project, check_count: 24 } }
  return openAt(at, { projectSettings: <ProjectSettingsPage />, round: <div>the project page</div> }, {
    'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed,
    'GET /api/p/{slug}/settings': settings, ...routes,
  }, <Where />)
}

const where = () => screen.getByTestId('where').textContent

/** Return the row of the table that holds this name. */
const rowOf = (name: string) => screen.getByText(name).closest('tr') as HTMLElement
const buttons = (row: HTMLElement) => within(row).queryAllByRole('button').map((b) => b.textContent)

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  toast.dismiss()
})

describe('the environments', () => {
  it('an owner adds, renames, disables and deletes an environment', async () => {
    const user = userEvent.setup()
    const opened = renderSettings(OWNER, {
      'POST /api/p/{slug}/environments': environment(3, 'Chrome'),
      'PATCH /api/p/{slug}/environments/{environment_id}': environment(1, 'Windows 10 Pro'),
      'POST /api/p/{slug}/environments/{environment_id}/{state}': environment(1, 'Windows 10', { is_active: false }),
      'DELETE /api/p/{slug}/environments/{environment_id}': undefined,
    })
    await screen.findByText('Windows 10')
    expect(buttons(rowOf('Windows 10'))).toEqual(['Rename', 'Disable', 'Delete'])

    await user.click(screen.getByRole('button', { name: 'Environment' }))
    await user.type(screen.getByLabelText('Environment name'), 'Chrome')
    await user.click(screen.getByRole('button', { name: 'Add' }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/environments'))
    expect(opened.sent('POST /api/p/{slug}/environments', '/api/p/demo/environments')[0].body).toEqual({ name: 'Chrome' })

    await user.click(within(rowOf('Windows 10')).getByRole('button', { name: 'Rename' }))
    const field = screen.getByLabelText('New name for Windows 10')
    await user.clear(field)
    await user.type(field, 'Windows 10 Pro')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.calls()).toContain('PATCH /api/p/demo/environments/1'))
    expect(opened.sent('PATCH /api/p/{slug}/environments/{environment_id}', '/api/p/demo/environments/1')[0].body).toEqual({ name: 'Windows 10 Pro' })

    await user.click(within(rowOf('Windows 10')).getByRole('button', { name: 'Disable' }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/environments/1/deactivate'))

    // a delete asks first: nothing is sent until it is confirmed
    await user.click(within(rowOf('Windows 11')).getByRole('button', { name: 'Delete' }))
    const dialog = await screen.findByRole('dialog', { name: 'Delete Windows 11?' })
    expect(opened.calls()).not.toContain('DELETE /api/p/demo/environments/2')
    await user.click(within(dialog).getByRole('button', { name: 'Delete' }))
    await waitFor(() => expect(opened.calls()).toContain('DELETE /api/p/demo/environments/2'))
    // every write read the settings again (stale.ts)
    expect(opened.calls().filter((call) => call === 'GET /api/p/demo/settings').length).toBeGreaterThan(4)
  })

  // the round in view, with its environment's name, lives in the frame's counts
  it("a renamed environment's new name shows in the bar's round tab", async () => {
    const user = userEvent.setup()
    let name = 'Windows 10'
    renderSettings(OWNER, {
      'GET /api/p/{slug}/counts': () => ({ ...boot, round_in_view: { ...boot.round_in_view!, environment: { id: 1, name } } }),
      'PATCH /api/p/{slug}/environments/{environment_id}': () => {
        name = 'Windows 10 Pro'
        return environment(1, name)
      },
    })
    const tab = () => document.querySelector('.shell-rtab .env')?.textContent
    await screen.findByText('Windows 11')
    expect(tab()).toBe(' · Windows 10')
    await user.click(within(rowOf('Windows 10')).getByRole('button', { name: 'Rename' }))
    const field = screen.getByLabelText('New name for Windows 10')
    await user.clear(field)
    await user.type(field, 'Windows 10 Pro')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(tab()).toBe(' · Windows 10 Pro'))
  })

  it('an environment a round used offers stop, not delete', async () => {
    renderSettings({ ...OWNER, environments: [environment(1, 'Windows 10', { round_count: 3 }), environment(2, 'Windows 11')] })
    await screen.findByText('Windows 10')
    expect(buttons(rowOf('Windows 10'))).toEqual(['Rename', 'Disable'])
    expect(buttons(rowOf('Windows 11'))).toEqual(['Rename', 'Disable', 'Delete'])
  })

  it('enables a disabled environment', async () => {
    const user = userEvent.setup()
    const opened = renderSettings(
      { ...OWNER, environments: [environment(1, 'Windows 7', { is_active: false })] },
      { 'POST /api/p/{slug}/environments/{environment_id}/{state}': environment(1, 'Windows 7') },
    )
    await screen.findByText('Windows 7')
    expect(within(rowOf('Windows 7')).getByText('Disabled')).toBeTruthy()
    await user.click(within(rowOf('Windows 7')).getByRole('button', { name: 'Enable' }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/environments/1/activate'))
  })

  it('shows the empty state when the project has no environment', async () => {
    renderSettings({ ...OWNER, environments: [] })
    expect(await screen.findByText(/No environments yet/)).toBeTruthy()
    expect(screen.getAllByRole('button', { name: 'Environment' })).toHaveLength(1)
  })

  it('a tester reads the environments and sees no button', async () => {
    const user = userEvent.setup()
    renderSettings({ environments: OWNER.environments, product_languages: [language(1, 'العربية', { check_count: 24 })] }, {}, undefined, { ...boot, allowed_commands: [] })
    await screen.findByText('Windows 10')
    // the page's own buttons: the bar above it has its own
    expect(within(screen.getByRole('main')).queryAllByRole('button')).toEqual([])
    expect(screen.getByText(/Only the project's owners change/)).toBeTruthy()
    expect(screen.queryByLabelText('Drag to change the order')).toBeNull()
    await user.click(screen.getByRole('tab', { name: /Product languages/ }))
    expect(screen.getByText('24 checks · all')).toBeTruthy()
  })

  it("a refused name shows the server's message", async () => {
    const user = userEvent.setup()
    renderSettings(OWNER, {
      'POST /api/p/{slug}/environments': refusal(409, 'ENVIRONMENT_NAME_TAKEN', 'The project already has an environment of this name: Windows 11.'),
    })
    await screen.findByText('Windows 10')
    await user.click(screen.getByRole('button', { name: 'Environment' }))
    await user.type(screen.getByLabelText('Environment name'), 'windows 11')
    await user.click(screen.getByRole('button', { name: 'Add' }))
    expect(await screen.findByText('The project already has an environment of this name: Windows 11.')).toBeTruthy()
    // the field stays open with what was typed, to be corrected
    expect((screen.getByLabelText('Environment name') as HTMLInputElement).value).toBe('windows 11')
  })

  it('an environment dragged before another is sent as a move', async () => {
    const opened = renderSettings(
      { ...OWNER, environments: [environment(1, 'Windows 10'), environment(2, 'Windows 11'), environment(3, 'Chrome')] },
      { 'POST /api/p/{slug}/environments/{environment_id}/move': [] },
    )
    await screen.findByText('Windows 10')
    const grip = (name: string) => within(rowOf(name)).getByLabelText('Drag to change the order')
    // the last onto the first: before it
    fireEvent.dragStart(grip('Chrome'))
    fireEvent.drop(rowOf('Windows 10'))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/environments/3/move'))
    expect(opened.sent('POST /api/p/{slug}/environments/{environment_id}/move', '/api/p/demo/environments/3/move')[0].body).toEqual({ before_id: 1 })
    // the first onto the last: at the end
    fireEvent.dragStart(grip('Windows 10'))
    fireEvent.drop(rowOf('Chrome'))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/environments/1/move'))
    expect(opened.sent('POST /api/p/{slug}/environments/{environment_id}/move', '/api/p/demo/environments/1/move')[0].body).toEqual({ before_id: null })
    // dropped on itself, nothing moves
    const before = opened.calls().length
    fireEvent.dragStart(grip('Windows 11'))
    fireEvent.drop(rowOf('Windows 11'))
    expect(opened.calls().length).toBe(before)
  })
})

describe('the product languages', () => {
  const LANGUAGES: ProjectSettings = {
    ...OWNER, product_languages: [language(1, 'العربية', { check_count: 24, in_use: true }), language(2, 'English', { check_count: 21 })],
  }

  // the project's number of checks is the frame's shell's, so a check added reloads the shell too
  it('a check added keeps "all" on the language every check is checked in', async () => {
    const user = userEvent.setup()
    let checks = 24
    // the counts carry no project: its number of checks comes with the shell alone
    const { my_projects, round_in_view, round_menu, tree, open_ticket_count, open_by_kind } = boot
    renderSettings(OWNER, {
      'GET /api/p/{slug}/settings': () => ({ ...OWNER, product_languages: [language(1, 'العربية', { check_count: checks })] }),
      'GET /api/p/{slug}/bootstrap': () => ({ ...boot, project: { ...boot.project, check_count: checks } }),
      'GET /api/p/{slug}/counts': { my_projects, round_in_view, round_menu, tree, open_ticket_count, open_by_kind },
    }, '/p/demo')
    await screen.findByText('the project page')
    // the library adds a check, and every check is checked in Arabic; then the person opens the settings from the bar
    checks = 25
    await act(() => markStale('POST /api/p/{slug}/checks'))
    await user.click(screen.getByRole('button', { name: /^Project: / }))
    await user.click(screen.getByRole('menuitem', { name: 'Project settings' }))
    await user.click(await screen.findByRole('tab', { name: /Product languages/ }))
    expect(await within(rowOf('العربية')).findByText('25 checks · all')).toBeTruthy()
  })

  it('an owner adds, renames, reorders, disables and deletes a product language', async () => {
    const user = userEvent.setup()
    const opened = renderSettings(LANGUAGES, {
      'POST /api/p/{slug}/product-languages': language(3, 'Français'),
      'PATCH /api/p/{slug}/product-languages/{product_language_id}': language(2, 'English (US)'),
      'POST /api/p/{slug}/product-languages/{product_language_id}/move': [],
      'POST /api/p/{slug}/product-languages/{product_language_id}/{state}': language(2, 'English', { is_active: false }),
      'DELETE /api/p/{slug}/product-languages/{product_language_id}': undefined,
    }, '/p/demo/settings?tab=languages')
    await screen.findByText('English')
    // the count says "all" only for a language every active check is checked in
    expect(within(rowOf('العربية')).getByText('24 checks · all')).toBeTruthy()
    expect(within(rowOf('English')).getByText('21 checks')).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Language' }))
    await user.type(screen.getByLabelText('Product language name'), 'Français')
    await user.click(screen.getByRole('button', { name: 'Add' }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/product-languages'))
    expect(opened.sent('POST /api/p/{slug}/product-languages', '/api/p/demo/product-languages')[0].body).toEqual({ name: 'Français' })

    await user.click(within(rowOf('English')).getByRole('button', { name: 'Rename' }))
    const field = screen.getByLabelText('New name for English')
    await user.clear(field)
    await user.type(field, 'English (US)')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.calls()).toContain('PATCH /api/p/demo/product-languages/2'))
    expect(opened.sent('PATCH /api/p/{slug}/product-languages/{product_language_id}', '/api/p/demo/product-languages/2')[0].body).toEqual({ name: 'English (US)' })

    fireEvent.dragStart(within(rowOf('English')).getByLabelText('Drag to change the order'))
    fireEvent.drop(rowOf('العربية'))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/product-languages/2/move'))
    expect(opened.sent('POST /api/p/{slug}/product-languages/{product_language_id}/move', '/api/p/demo/product-languages/2/move')[0].body).toEqual({ before_id: 1 })

    await user.click(within(rowOf('English')).getByRole('button', { name: 'Disable' }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/product-languages/2/deactivate'))

    await user.click(within(rowOf('English')).getByRole('button', { name: 'Delete' }))
    const dialog = await screen.findByRole('dialog', { name: 'Delete English?' })
    await user.click(within(dialog).getByRole('button', { name: 'Delete' }))
    await waitFor(() => expect(opened.calls()).toContain('DELETE /api/p/demo/product-languages/2'))
  })

  it('a language in use offers disable, not delete', async () => {
    renderSettings(LANGUAGES, {}, '/p/demo/settings?tab=languages')
    await screen.findByText('English')
    expect(buttons(rowOf('العربية'))).toEqual(['Rename', 'Disable'])
    expect(buttons(rowOf('English'))).toEqual(['Rename', 'Disable', 'Delete'])
  })

  it('shows the empty state with an add button when there is no language', async () => {
    renderSettings(OWNER, {}, '/p/demo/settings?tab=languages')
    expect(await screen.findByText(/No languages yet/)).toBeTruthy()
    expect(screen.getAllByRole('button', { name: 'Language' })).toHaveLength(1)
  })
})

describe('the code repo', () => {
  /** The frame of an owner, who may change the project, of a project with this repo. */
  const owner = (repo: string | null): Bootstrap => ({
    ...boot, allowed_commands: [...boot.allowed_commands, 'update_project'], project: { ...boot.project, repo_url: repo },
  })

  it('an owner sets the repo link', async () => {
    const user = userEvent.setup()
    const saved = vi.spyOn(toast, 'success')
    const opened = renderSettings(OWNER, { 'PATCH /api/p/{slug}': undefined }, '/p/demo/settings?tab=repo', owner(null))
    await user.type(await screen.findByRole('textbox', { name: 'Code repo' }), 'https://github.com/example/shop')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.calls()).toContain('PATCH /api/p/demo'))
    expect(opened.sent('PATCH /api/p/{slug}', '/api/p/demo')[0].body).toEqual({ repo_url: 'https://github.com/example/shop' })
    await waitFor(() => expect(saved).toHaveBeenCalledWith('Repo link saved', { description: undefined }))
  })

  it('an owner clears it', async () => {
    const user = userEvent.setup()
    const opened = renderSettings(OWNER, { 'PATCH /api/p/{slug}': undefined }, '/p/demo/settings?tab=repo', owner('https://github.com/example/shop'))
    await user.clear(await screen.findByRole('textbox', { name: 'Code repo' }))
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.calls()).toContain('PATCH /api/p/demo'))
    expect(opened.sent('PATCH /api/p/{slug}', '/api/p/demo')[0].body).toEqual({ repo_url: null })
  })

  it('a tester reads the link', async () => {
    renderSettings(OWNER, {}, '/p/demo/settings?tab=repo', { ...boot, allowed_commands: [], project: { ...boot.project, repo_url: 'https://github.com/example/shop' } })
    const link = await screen.findByRole('link', { name: 'https://github.com/example/shop' })
    expect(link.getAttribute('href')).toBe('https://github.com/example/shop')
    expect(screen.queryByRole('textbox', { name: 'Code repo' })).toBeNull()
  })
})

describe('who judges a fix', () => {
  /** The frame of an owner, who may turn the setting on. */
  const owner: Bootstrap = { ...boot, allowed_commands: [...boot.allowed_commands, 'set_fixer_does_not_judge'] }
  const theSwitch = async () => await screen.findByRole('switch', { name: 'The person who fixed does not judge' }) as HTMLButtonElement

  it('an owner turns it on', async () => {
    const user = userEvent.setup()
    const opened = renderSettings(OWNER, { 'PATCH /api/p/{slug}/fixer-does-not-judge': { retests_moved: 0 } }, '/p/demo/settings?tab=retest', owner)
    await user.click(await theSwitch())
    await waitFor(() => expect(opened.calls()).toContain('PATCH /api/p/demo/fixer-does-not-judge'))
    expect(opened.sent('PATCH /api/p/{slug}/fixer-does-not-judge', '/api/p/demo/fixer-does-not-judge')[0].body).toEqual({ on: true })
  })

  it("a member's switch is disabled, and an owner's is not", async () => {
    renderSettings(OWNER, {}, '/p/demo/settings?tab=retest', { ...boot, allowed_commands: [] })
    expect((await theSwitch()).disabled).toBe(true)
    cleanup()
    renderSettings(OWNER, {}, '/p/demo/settings?tab=retest', owner)
    expect((await theSwitch()).disabled).toBe(false)
  })

  it('a project of one person has no such tab, and its address opens the first tab', async () => {
    renderSettings(OWNER, {}, '/p/demo/settings?tab=retest', { ...owner, two_people: false })
    expect(await screen.findByRole('tab', { name: /Environments/ })).toBeTruthy()
    expect(screen.queryByRole('tab', { name: 'Retest' })).toBeNull()
    expect(screen.getByRole('tab', { name: /Environments/ }).getAttribute('aria-selected')).toBe('true')
    expect(screen.getByRole('tab', { name: /Environments/ }).classList.contains('on')).toBe(true)
    expect(screen.queryByRole('switch')).toBeNull()
  })

  it("a new project's walk still ends on the repo, with To the project", async () => {
    renderSettings(OWNER, {}, '/p/demo/settings?created=1&tab=repo', { ...owner, allowed_commands: [...owner.allowed_commands, 'add_environment'] })
    expect(await screen.findByRole('button', { name: 'To the project' })).toBeTruthy()
  })
})

describe('a project just created', () => {
  it('creating a project opens its settings page with the welcome callout', async () => {
    const user = userEvent.setup()
    const opened = openAt('/projects?new=1', { projects: <ProjectsPage />, projectSettings: <ProjectSettingsPage />, round: <div>the project page</div> }, {
      'GET /api/me/projects': NO_PROJECTS, 'GET /api/projects': [],
      'POST /api/projects': { slug: 'portal', name: 'Portal', description: null, repo_url: null, fixer_does_not_judge: false, check_count: 0, open_ticket_count: 0 },
      'GET /api/p/{slug}/settings': { environments: [], product_languages: [] },
    }, <Where />)
    const dialog = await screen.findByRole('dialog', { name: 'New project' })
    await user.type(within(dialog).getByLabelText('Project name'), 'Portal')
    await user.type(within(dialog).getByLabelText('Its code in the address'), 'portal')
    await user.click(within(dialog).getByRole('button', { name: 'Create' }))
    await waitFor(() => expect(where()).toBe('/p/portal/settings?created=1'))
    expect(opened.calls()).toContain('POST /api/projects')
    expect(await screen.findByText(/The project is created/)).toBeTruthy()
    expect(screen.getByText(/and its languages if it has more than one/)).toBeTruthy()
    // the first tab's add field is open, and the page walks the tabs: "Next" to the languages, then to the repo
    expect(await screen.findByLabelText('Environment name')).toBeTruthy()
    expect(screen.getByText('Step 1 of 3')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'To the project' })).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Next: Product languages' }))
    expect(await screen.findByLabelText('Product language name')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Next: Code repo' }))
    expect(await screen.findByRole('button', { name: 'To the project' })).toBeTruthy()
    expect(screen.getByText('Step 3 of 3')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Skip' }))
    expect(await screen.findByText('the project page')).toBeTruthy()
    expect(where()).toBe('/p/demo')
  })

  it('shows no welcome without the created mark, and "To the project" leads to the first page', async () => {
    const user = userEvent.setup()
    renderSettings(OWNER, {}, '/p/demo/settings?created=1&tab=repo')
    await screen.findByRole('button', { name: 'To the project' })
    expect(screen.getByText(/The project is created/)).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'To the project' }))
    expect(await screen.findByText('the project page')).toBeTruthy()
  })

  it('has no welcome and no closing buttons on an ordinary visit', async () => {
    renderSettings(OWNER)
    await screen.findByText('Windows 10')
    expect(screen.queryByText(/The project is created/)).toBeNull()
    expect(screen.queryByRole('button', { name: 'Skip' })).toBeNull()
    expect(screen.queryByLabelText('Environment name')).toBeNull()
  })
})

describe('the tabs', () => {
  it('opens on Environments, and a tab opens its list and keeps it in the address', async () => {
    const user = userEvent.setup()
    renderSettings(OWNER)
    await screen.findByText('Windows 10')
    expect(screen.getAllByRole('tab').map((tab) => tab.textContent)).toEqual(['Environments2', 'Product languages0', 'Code repo', 'Retest'])
    await user.click(screen.getByRole('tab', { name: /Product languages/ }))
    expect(where()).toBe('/p/demo/settings?tab=languages')
    expect(screen.queryByText('Windows 10')).toBeNull()
    expect(screen.getByText(/No languages yet/)).toBeTruthy()
  })

  it("says in the frame's head what the list holds", async () => {
    renderSettings({ ...OWNER, environments: [environment(1, 'Windows 10'), environment(2, 'Windows 11', { is_active: false })] })
    await screen.findByText('Windows 10')
    expect(screen.getByRole('region', { name: 'Environments' }).querySelector('.list-frame-head')!.textContent)
      .toBe('Environments2 environments · 1 disabledEnvironment')
    expect(screen.queryAllByRole('columnheader')).toEqual([])
  })
})
