/**
 * Every route of the UI, drawn from the table of pages (`lib/pages.ts`).
 *
 * A page is a row of `PAGES` plus its element in `ELEMENTS`: the type check refuses a row with no element, and an
 * element with no row. A page outside every project is a route of its own. Every page that needs a session, but the
 * bare ones, is drawn inside one frame (`AppShell`), kept from page to page; a page inside a project is a child of the
 * project's route inside it, which waits for the project's frame (`Layout`). A `both` page is both. A redirect
 * row draws a move to its page.
 */
import type { ReactElement } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import { NoSuchPage } from './NotThere'
import { inShell, PAGES, patternsOf, redirectOf, type PageId } from '../lib/pages'
import { AcceptInvitationPage } from '../modules/projects/pages/AcceptInvitationPage'
import { AccountPage } from '../modules/identity/pages/AccountPage'
import { AdminAccountsPage } from '../modules/admin/pages/AdminAccountsPage'
import { AdminProjectsPage } from '../modules/admin/pages/AdminProjectsPage'
import { AdminSettingsPage } from '../modules/admin/pages/AdminSettingsPage'
import { CheckPage } from '../modules/checks/pages/CheckPage'
import { ConfirmEmailPage } from '../modules/identity/pages/ConfirmEmailPage'
import { DraftReviewPage } from '../modules/checks/pages/DraftReviewPage'
import { EmailOffPage } from '../modules/identity/pages/EmailOffPage'
import { FirstRunPage } from '../modules/identity/pages/FirstRunPage'
import { ForgotPasswordPage } from '../modules/identity/pages/ForgotPasswordPage'
import { HomePage } from '../modules/views/pages/HomePage'
import { InvitationsPage } from '../modules/projects/pages/InvitationsPage'
import { TicketPage } from '../modules/tickets/pages/TicketPage'
import { TasksPage } from '../modules/views/pages/TasksPage'
import { TicketsClosedPage } from '../modules/tickets/pages/TicketsClosedPage'
import { TicketsPage } from '../modules/tickets/pages/TicketsPage'
import { MembersPage } from '../modules/projects/pages/MembersPage'
import { NodePage } from '../modules/checks/pages/NodePage'
import { LibraryPage } from '../modules/checks/pages/LibraryPage'
import { ProjectSettingsPage } from '../modules/projects/pages/ProjectSettingsPage'
import { ProjectsPage } from '../modules/views/pages/ProjectsPage'
import { ReleasesPage } from '../modules/releases/pages/ReleasesPage'
import { ResetPasswordPage } from '../modules/identity/pages/ResetPasswordPage'
import { RoundComparePage } from '../modules/rounds/pages/RoundComparePage'
import { RoundSectionsInViewPage, RoundSectionsPage } from '../modules/rounds/pages/RoundSectionsPage'
import { RoundPage } from '../modules/rounds/pages/RoundPage'
import { ReportFlowPage } from '../modules/reports/pages/ReportFlowPage'
import { ReportQualityPage } from '../modules/reports/pages/ReportQualityPage'
import { ReportHotSpotsPage } from '../modules/reports/pages/ReportHotSpotsPage'
import { ReportMyPerformancePage } from '../modules/reports/pages/ReportMyPerformancePage'
import { ReportStabilityPage } from '../modules/reports/pages/ReportStabilityPage'
import { ReportTeamPage } from '../modules/reports/pages/ReportTeamPage'
import { RoundReportPage } from '../modules/reports/pages/RoundReportPage'
import { SecurityLogPage } from '../modules/identity/pages/SecurityLogPage'
import { SignInPage } from '../modules/identity/pages/SignInPage'
import { SignUpPage } from '../modules/identity/pages/SignUpPage'
import { AppShell, Layout } from './Layout'
import { CheckEditRedirect, CheckNewRedirect } from './LibraryRedirects'
import { NodesRedirect } from './NodesRedirect'
import { ReleaseRedirect, RoundsRedirect } from './ReleaseRedirects'
import { ReportsRedirect } from './ReportsRedirect'
import { WorkRedirect } from './WorkRedirect'

/** The names of the rows that are only a move to another page: they need no element. */
type Redirecting = { [K in PageId]: (typeof PAGES)[K] extends { redirect: string } ? K : never }[PageId]

/** What draws each page that is drawn: one entry per row that is not a redirect. */
const ELEMENTS: Record<Exclude<PageId, Redirecting>, ReactElement> = {
  home: <HomePage />,
  tasks: <TasksPage />,
  draftReview: <DraftReviewPage />,
  round: <RoundPage />,
  node: <NodePage />,
  library: <LibraryPage />,
  nodes: <NodesRedirect />,
  checkNew: <CheckNewRedirect />,
  check: <CheckPage />,
  checkEdit: <CheckEditRedirect />,
  rounds: <RoundsRedirect />,
  roundSections: <RoundSectionsPage />,
  roundSectionsInView: <RoundSectionsInViewPage />,
  roundCompare: <RoundComparePage />,
  roundReport: <RoundReportPage />,
  reports: <ReportsRedirect />,
  reportQuality: <ReportQualityPage />,
  reportFlow: <ReportFlowPage />,
  reportStability: <ReportStabilityPage />,
  reportHotSpots: <ReportHotSpotsPage />,
  reportTeam: <ReportTeamPage />,
  reportMyPerformance: <ReportMyPerformancePage />,
  tickets: <TicketsPage />,
  ticketsClosed: <TicketsClosedPage />,
  ticket: <TicketPage />,
  members: <MembersPage />,
  invitations: <InvitationsPage />,
  projectSecurityLog: <SecurityLogPage />,
  projectSettings: <ProjectSettingsPage />,
  releases: <ReleasesPage />,
  release: <ReleaseRedirect />,
  account: <AccountPage tab="profile" />,
  accountSecurity: <AccountPage tab="security" />,
  accountAgents: <AccountPage tab="agents" />,
  accountInvitations: <AccountPage tab="invitations" />,
  adminAccounts: <AdminAccountsPage />,
  adminProjects: <AdminProjectsPage />,
  adminSettings: <AdminSettingsPage />,
  adminSecurityLog: <SecurityLogPage tool />,
  projects: <ProjectsPage />,
  signIn: <SignInPage />,
  firstRun: <FirstRunPage />,
  signUp: <SignUpPage />,
  signUpByLink: <SignUpPage />,
  forgotPassword: <ForgotPasswordPage />,
  resetByLink: <ResetPasswordPage />,
  confirmEmail: <ConfirmEmailPage />,
  emailOff: <EmailOffPage />,
  olderSecurityLog: <SecurityLogPage />,
  inviteByLink: <AcceptInvitationPage />,
  workOld: <WorkRedirect />,
}

/** Return what draws a page: its element, or a move to its page when it is a redirect. */
function elementOf(id: PageId): ReactElement {
  const to = redirectOf(id)
  return to !== null ? <Navigate to={to} replace /> : ELEMENTS[id as Exclude<PageId, Redirecting>]
}

/**
 * The routes: the open and bare pages on their own, then the one frame (`AppShell`) around every other page outside a
 * project and around the project's route, whose pages are its children.
 */
export function AppRoutes() {
  const ids = Object.keys(PAGES) as PageId[]
  /** The routes outside every project, inside the frame or outside it. */
  const outside = (framed: boolean) => ids.flatMap((id) => {
    const { outside: path } = patternsOf(id)
    return path === null || inShell(id) !== framed ? [] : [<Route key={id} path={path} element={elementOf(id)} />]
  })
  return (
    <Routes>
      {outside(false)}
      <Route element={<AppShell />}>
        {outside(true)}
        <Route path="/p/:slug" element={<Layout />}>
          {ids.flatMap((id) => {
            const { project } = patternsOf(id)
            if (project === null) return []
            return [project === ''
              ? <Route key={id} index element={elementOf(id)} />
              : <Route key={id} path={project} element={elementOf(id)} />]
          })}
          <Route path="*" element={<NoSuchPage />} />
        </Route>
        <Route path="*" element={<NoSuchPage />} />
      </Route>
    </Routes>
  )
}
