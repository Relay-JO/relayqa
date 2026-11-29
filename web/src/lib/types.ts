/**
 * The shapes of the server's responses, as names over `apiSchema.ts`.
 *
 * `apiSchema.ts` is generated from the server's own description (`npm run types`), so each alias here has the shape
 * each module's api/app/<module>/shapes.py gives it, the closed lists among them (a role, a kind, a colour, a refusal's code).
 */
import type { components } from './apiSchema'

/** The server's shapes, by their class name in each module's api/app/<module>/shapes.py. */
type Schemas = components['schemas']

/** A colour the server gives a lookup value, from its catalog's list; lib/tone.ts maps it to the interface's tone. */
export type ServerTone = NonNullable<Schemas['LookupOut']['tone']>
/** A refusal's code, from the server's catalog of rejections; the client adds its own three (`apiClient.ts`). */
export type ErrorCode = Schemas['Refusal']['code']

/** The person signed in: their profile, and whether they are the admin. */
export type Me = Schemas['MeOut']
/** What the first run asks for (create the admin, or nothing), and whether sign-up is open. */
export type FirstRun = Schemas['FirstRunOut']
/** One line of the security log: what happened, to whom, who did it, and from which address. */
export type SecurityEvent = Schemas['SecurityEventOut']
/** A page of the security log, newest first, and how many events the log holds (the pager's total). */
export type SecurityLog = Schemas['SecurityLogOut']

/** A member of the open project, with their roles in it; `key` is the person's stable name in the tool's answers. */
export type Person = Schemas['PersonOut']
/** What a person is: a human, or an agent with an owner. */
export type PersonKind = Person['kind']
/** An agent as its owner sees it: its name, the state of its agent token, and the projects it is a member of. */
export type Agent = Schemas['AgentOut']
/** An agent token just issued: the one answer that carries the token itself. */
export type AgentTokenIssued = Schemas['AgentTokenIssued']
/** One value of a lookup table, with its name in each language and the fields only some tables fill. */
export type Lookup = Schemas['LookupOut']
/** Every lookup table the UI reads, by table name. */
export type Lookups = Schemas['Lookups']
/** One step of a node's path, for a breadcrumb. */
export type Crumb = Schemas['Crumb']
/** When something was done, and by whom (a person's name). */
export type Stamp = Schemas['Stamp']
/**
 * A node's or a round's result counters.
 *
 * `partial` counts a "fail" or "note" scenario with some steps still lacking a result.
 */
export type Counts = Schemas['Counts']

/** A project in the projects list. */
export type Project = Schemas['ProjectOut']
/** What the project settings page reads: the environments, the product languages, and whether the person may change them. */
export type ProjectSettings = Schemas['ProjectSettings']
/** An environment of the project, as its settings page lists it. */
export type Environment = Schemas['EnvironmentOut']
/** A name for a new environment, or the new name of one. */
export type EnvironmentIn = Schemas['EnvironmentIn']
/** Where an environment goes: before another, or at the end. */
export type EnvironmentMove = Schemas['EnvironmentMove']
/** A product language of the project, as its settings page lists it. */
export type ProductLanguage = Schemas['ProductLanguageOut']
/** A name for a new product language, or the new name of one. */
export type ProductLanguageIn = Schemas['ProductLanguageIn']
/** Where a product language goes: before another, or at the end. */
export type ProductLanguageMove = Schemas['ProductLanguageMove']

/** A release of the project, as its releases page lists it. */
export type Release = Schemas['ReleaseOut']
/** What the releases page reads: the releases, and whether the person may change them. */
export type Releases = Schemas['Releases']
/** A release's page: its verdict, each environment's latest round in it, and the open tickets its rounds found. */
export type ReleasePage = Schemas['ReleasePage']
/** A readiness verdict: ready, or not ready with its reason, and who gave it when. */
export type Verdict = Schemas['VerdictOut']
/** The verdict an owner gives a release. */
export type VerdictIn = Schemas['VerdictIn']
/** A release's name and target date, to create one or to correct an open one. */
export type ReleaseIn = Schemas['ReleaseIn']

/** A project of the person signed in: their roles in it, and how many tickets wait for one of those roles. */
export type MyProject = Schemas['MyProject']
/** A project's pulse on "My projects": the person's round in view there and how far it came, and its open tickets. */
export type ProjectPulse = Schemas['ProjectPulse']
/** The projects of the person signed in, and the slug of the one they opened last. */
export type MyProjects = Schemas['MyProjects']
/** Everything whose ball is the person's, project by project: what "My tasks" shows. */
export type MyTasks = Schemas['MyTasks']
/** The page "Home": the person's projects with their pulse and what waits in each, and their tasks. */
export type Home = Schemas['Home']
/** A ticket stuck for the person: their own or their agent's stall, or a deferral whose return point came (design-system.md § 9.1). */
export type StuckRow = Schemas['StuckRow']
/** One project's part of "My tasks": its three lists, and whether the person is away there. */
export type TaskProject = Schemas['TaskProject']
/** A row of the checks tab: a round's section, a check returned as unclear, or the checks blocked by a note. */
export type TaskCheck = TaskProject['checks'][number]
/** A waiting batch of the person's agent, one line of the Drafts tab. */
export type TaskDrafts = TaskProject['drafts'][number]
/** A row of the tickets tab. */
export type TaskTicket = Schemas['TaskTicket']
/** A row of the retests tab. */
export type TaskRetest = Schemas['TaskRetest']
/** How a row came to the person (a code and, where it names someone, their name): the UI holds the words. */
export type TaskHow = Schemas['TaskHow']
/** Why a row is the person's: its queue, awaiting their assignment, or for every owner. */
export type TaskWhy = TaskTicket['why']
/** A row of any kind in "My tasks": a section, an unclear check, checks blocked by a note, a ticket or a retest. */
export type TaskRow = TaskCheck | TaskTicket | TaskRetest
/** The lane of "My tasks" a row stands in: the act it asks of the person (the server decides it). */
export type TaskLane = TaskTicket['lane']
/** A check of a section's row as a small tile of the map: its code, its counted result and whether it is partial. */
/** The first partial check of a section's row: what is left of it. */
export type TaskPartial = Schemas['TaskPartial']
/** A role a membership holds, from the server's catalog. */
export type Role = Schemas['PersonOut']['roles'][number]
/** A project command by its row in the server's permissions table, as the frame lists what a person may run. */
export type ProjectCommand = Schemas['Bootstrap']['allowed_commands'][number]

/**
 * A round with its counters.
 *
 * `partial_codes` (the running round only) lists its partial checks, shown before it is closed.
 */
export type Round = Schemas['RoundOut']

/** A page of rounds, newest first: the rounds, how many the list holds in all, and where the page began. */
export type RoundsPage = Schemas['RoundsPage']

/** A round as the bar's rounds' menu lists it: its number, environment, build, release, status and counts. */
export type RoundMenuRow = Schemas['RoundMenuRow']

/** A node in the sidebar tree, with its counters in the current round. */
export type TreeNode = Schemas['TreeNode']

/** The frame as the pages read it: its shell and its counts, two reads kept as one object. */
export type Bootstrap = Schemas['Bootstrap'] & Schemas['FrameCounts']

/** The three kinds of ticket, from the server's catalog. Fixed once created. */
export type TicketKind = Schemas['TicketRow']['kind']

/** A ticket in short, where another page lists it; an empty `step_no` means a field check or an older ticket. */
export type TicketBrief = Schemas['TicketBrief']

/** Who holds how many checks of a section, a branch or a round: a person, or the pool (no person). */
export type SectionHolder = Schemas['SectionHolder']
/** A check a dialog lists, with the branch it sits in. */
export type CheckAt = Schemas['CheckAt']
/** A section or a branch of a running round: its checks, what is left and who holds them. */
export type SectionRow = Schemas['SectionRow']
/** The page "Round N's parts": the round, its starter, who holds how much of it, and its sections and branches. */
export type RoundSections = Schemas['RoundSections']

/** A check in a node's table, with its result in the current round. */
export type CheckRow = Schemas['CheckRow']

/** A ticket in the tickets list. */
export type TicketRow = Schemas['TicketRow']

/** A node's prerequisite and whether it is ticked in the current round. */
export type Prerequisite = Schemas['PrerequisiteOut']
/** The prerequisites one place gives a node: the node's own, or an ancestor's it inherits. */
export type PrerequisiteGroup = Schemas['PrerequisiteGroup']
/** A branch or sub-branch below a node, as the node page's branches' table draws its row. */
export type PlaceRow = Schemas['PlaceRow']

/** Everything the node page shows. */
export type NodeDetail = Schemas['NodeDetail']
/** What a section's or branch's page is opened with: the check it came back from and the scope. */
export type NodeQuery = NonNullable<Paths['/api/p/{slug}/nodes/{node_id}']['get']['parameters']['query']>
/** A window of one place's checks on a section's or branch's page, read by the act that shows them. */
export type PlaceChecks = Schemas['PlaceChecks']
/** Closed tickets counted by kind, priority and severity, without loading their rows. */
export type ClosedCount = Schemas['ClosedCount']
/** One page of a place's closed tickets and its continuation cursor. */
export type PlaceClosedTickets = Schemas['PlaceClosedTickets']
/** Which of a place's checks a read returns: the place, the chip, the scope, the window, and the check whose page it is. */
export type PlaceChecksQuery = NonNullable<Paths['/api/p/{slug}/nodes/{node_id}/checks']['get']['parameters']['query']>
/** The kind, optional filters and cursor for a place's closed tickets. */
export type PlaceClosedQuery = NonNullable<Paths['/api/p/{slug}/nodes/{node_id}/tickets/closed']['get']['parameters']['query']>

/** One numbered step of a scenario, with its expected outcome. */
export type Step = Schemas['StepOut']
/** A check's text as it stood at one version. */
export type CheckVersion = Schemas['CheckVersionOut']
/** A file attached to a result or a timeline event; today always an image. */
export type Attachment = Schemas['AttachmentOut']
/** A step's result inside a result. */
export type StepResult = Schemas['StepResultOut']
/** A check's result in one round. */
export type Result = Schemas['ResultOut']

/**
 * Where "save and next" goes: in the same branch, or in another branch under the same parent (`same_node` is false).
 */
export type NextTarget = Schemas['NextTarget']
/** Everything the check page shows. */
export type CheckDetail = Schemas['CheckDetail']
/** A check's kind: one value, or a scenario of numbered steps. */
export type CheckKind = CheckDetail['check_kind']
/** The product languages a check is checked in: none in particular, all of the round's, or some it names. */
export type CheckLanguagesCode = CheckDetail['languages']

/** The answer to saving a result: the result, what it did to the tickets, and where to go next. */
export type ResultSaved = Schemas['ResultSaved']

/** A check found by the tree search. */
export type SearchHit = Schemas['SearchHit']

/** What the bar's search found: checks and tickets. */
export type SearchHits = Schemas['SearchHits']

/** One event of a ticket's timeline. */
export type TimelineEvent = Schemas['TimelineEventOut']

/** The type of an event on a ticket's timeline, from the server's catalog of them (`transitions.TICKET_EVENT_TYPES`). */
export type TicketEventType = TimelineEvent['event_type']

/** The name of an action on a ticket, from the server's catalog of them (`catalog.ACTIONS`). */
export type TicketActionName = TicketAction['action']

/** Everything the ticket page shows; `allowed_actions` lists the actions the person asking may take now. */
export type TicketDetail = Schemas['TicketDetail']

/** A lane of the board as the open ticket's strip draws it: a status and its tickets. */
export type Lane = Schemas['Lane']

/** A ticket of a lane: its code, its title, and whether it is in the person's My tasks. */
export type LaneTicket = Schemas['LaneTicket']

/** Open and urgent tickets of one kind. */
export type KindCount = Schemas['KindCount']
/** The tickets page's answer: the rows and the tab and status counters. */
export type TicketList = Schemas['TicketList']
/** The library in one read: the tree, the place chosen and its checks, the coverage and the check chosen. */
export type Library = Schemas['Library']
/** A line of the library's tree: a section, a branch or a sub-branch, with its checks' and prerequisites' counts. */
export type LibraryNode = Schemas['LibraryNode']
/** A place of the library with its words, counts and prerequisites, own and inherited: the prerequisites' panel. */
export type PlacePanel = Schemas['PlacePanel']
/** A check of the place chosen, as a line of the checks' column. */
export type LibraryCheck = Schemas['LibraryCheck']
/** A line's mark in the checks' column: a question waits, edited, never checked, or disabled. */
export type LibraryMark = LibraryCheck['marks'][number]
/** A check type's code, from the catalog the server holds. */
export type CheckTypeCode = LibraryCheck['check_type']
/** The tickets' board in one read: its cards, the counts and the monitor. */
export type Board = Schemas['Board']
/** A ticket as a card of the board. */
export type BoardCard = Schemas['BoardCard']
/** A page of the closed tickets, newest first. */
export type ClosedTickets = Schemas['ClosedTickets']

/** A row of the round's recent activity: a result or a timeline event. */
export type ActivityRow = Schemas['ActivityRow']

/** A ticket's code and a number about it (days idle, times reopened). */
export type CodeCount = Schemas['CodeCount']
/** The tickets monitor for one ticket kind. */
export type KindMonitor = Schemas['KindMonitor']

/** Everything the round's page shows: the round, its counts, its map, what needs attention and its recent activity. */
export type RoundPage = Schemas['RoundPage']
/** A section of the round's map, with its rows. */
export type MapSection = Schemas['MapSection']
/** A row of the round's map: a branch, a sub-branch, or a section's own checks, with its tiles. */
export type MapBranch = Schemas['MapBranch']
/** A check of the round's map: what its tile draws, and its title. */
export type MapTile = Schemas['MapTile']
/** A window of a place's tiles in the round in view, read when its card opens or its page moves. */
export type TilePage = Schemas['TilePage']
/** What the round's page is opened with: the card open on arrival, the check it opens at, and the scope. */
export type RoundQuery = NonNullable<Paths['/api/p/{slug}/round']['get']['parameters']['query']>
/** Which of a place's tiles a read returns: the scope, the window, and the check whose page it is. */
export type TilesQuery = NonNullable<Paths['/api/p/{slug}/nodes/{node_id}/tiles']['get']['parameters']['query']>
/** What the open check's read takes: the scope its strip's line is read in (the tiles' read takes the round's too). */
export type CheckQuery = NonNullable<Paths['/api/p/{slug}/checks/{code}']['get']['parameters']['query']>
/** What a tile's hover card shows beside the tile, read when the card opens. */
export type TileCardFacts = Schemas['TileCardFacts']
/** A ticket a check opened, as the hover card lists it. */
export type TileTicket = Schemas['TileTicket']
/** A place's prerequisites as the map marks them: how many are ticked in the round, of how many. */
export type PrerequisiteMark = Schemas['PrerequisiteMark']
/** A line of "Needs attention". */
export type AttentionRow = Schemas['AttentionRow']

/** What a round found: its counts, what failed and was blocked, the tickets it opened, what changed, who recorded. */
export type RoundReport = Schemas['RoundReport']
/** What a report's filters offer: the releases and the environments. */
export type ReportChoices = Schemas['ReportChoices']
/** The project and its quality: closed rounds side by side, the last one's regressions, what was found after release. */
export type QualityReport = Schemas['QualityReport']
/** One closed round in the project and its quality. */
export type QualityRound = Schemas['QualityRound']
/** The tickets' flow: 8 weeks of opened and closed, came back after a fix, where the time goes, and the oldest open. */
export type FlowReport = Schemas['FlowReport']
/** The checks' stability: the checks whose results do not settle, the checks whose text changed most, and those no round took. */
export type StabilityReport = Schemas['StabilityReport']
/** Hot spots: every active section with its five measures, the hottest first. */
export type HotSpotsReport = Schemas['HotSpotsReport']
/** The team: each member's card, every agent after its owner. */
export type TeamReport = Schemas['TeamReport']
/** A member's own card, their agents', and their fixes each month. */
export type MyPerformance = Schemas['MyPerformance']
/** One member's numbers in the period. */
export type TeamCard = Schemas['TeamCard']
/** What a read of the checks' stability asks: the filters, the pattern picked and the page of checks. */
export type StabilityQuery = NonNullable<Paths['/api/p/{slug}/reports/stability']['get']['parameters']['query']>
/** A check in a round report: its latest result in one product language, who recorded it, and its tickets. */
export type ReportRow = Schemas['ReportRow']

/** Two rounds compared, check by check. */
export type CompareResult = Schemas['CompareOut']

/** A member of the project with their roles; an agent is named with its owner. */
export type Member = Schemas['MemberOut']
/** The members of a project, and the owner grants that wait for an answer. */
export type Members = Schemas['Members']
/** An owner grant that waits for the member's answer. */
export type OwnerGrant = Schemas['OwnerGrantOut']
/** An invitation as the project's owners see it. */
export type Invitation = Schemas['InvitationOut']
/** A link just made: the invitation, and its token, shown in that answer alone. */
export type InvitationLink = Schemas['InvitationLinkOut']
/** What an invitation link shows before it is used. */
export type InvitationPage = Schemas['InvitationPage']
/** An invitation into the account of the person signed in. */
export type MyInvitation = Schemas['MyInvitation']
/** The project a person just joined. */
export type Joined = Schemas['Joined']
/** One line of the bell. */
export type Notification = Schemas['NotificationOut']
/** The bell: the newest lines of the person signed in, and how many are unread. */
export type Notifications = Schemas['Notifications']

/** An account as the admin's accounts page lists it. */
export type AdminAccount = Schemas['AdminAccountOut']
/** One project an account belongs to, as the suspension dialogs show it: names and roles. */
export type AccountMembership = Schemas['AccountMembership']
/** The projects an account belongs to, and the agents that stop with it. */
export type AccountMemberships = Schemas['AccountMemberships']
/** A reset link just given: its token, shown in that answer alone. */
export type ResetLink = Schemas['ResetLinkOut']
/** What a reset link shows before it is used. */
export type ResetLinkPage = Schemas['ResetLinkPage']
/** A sign-up link as the admin sees it: who made it, when, and whether it still works. */
export type SignUpLink = Schemas['SignUpLinkOut']
/** A sign-up link just made: the link, and its token, shown in that answer alone. */
export type SignUpLinkMade = Schemas['SignUpLinkMade']
/** What a sign-up link shows before it is used. */
export type SignUpLinkPage = Schemas['SignUpLinkPage']
/** A project as the admin sees it: its name, owners, member count and size. */
export type ProjectOverview = Schemas['ProjectOverview']
/** A member the admin may name as the owner of a project with none. */
export type OwnerCandidate = Schemas['OwnerCandidate']
/** The tool's own settings. */
export type ToolSettings = Schemas['ToolSettings']

// ── what the UI sends ──

/** The paths of the wire, for the one shape below that is a query and not a body. */
type Paths = import('./apiSchema').paths

/** The mail server and the tool's address the admin saves; a null password keeps the saved one. */
export type MailServerIn = Schemas['MailServerIn']
/** A new node of the tree. */
export type NodeCreate = Schemas['NodeCreate']
/** A change to a node: only the fields sent change. */
export type NodeUpdate = Schemas['NodeUpdate']
/** A prerequisite of a node, new or changed. */
export type PrerequisiteIn = Schemas['PrerequisiteIn']
/** A new check, with its first version. */
export type CheckCreate = Schemas['CheckCreate']
/** The waiting drafts one act answers. */
export type DraftIds = Schemas['DraftIds']
/** A waiting draft's whole text. */
export type DraftOut = Schemas['DraftOut']
/** A place's check as the review lists it. */
export type DraftPlaceCheck = Schemas['DraftPlaceCheck']
/** The review page's whole content. */
export type DraftReview = Schemas['DraftReview']
/** A running round concerning a batch's place. */
export type DraftRound = Schemas['DraftRound']
/** A change to a check: a new version, with its reason when the text changes. */
export type CheckUpdate = Schemas['CheckUpdate']
/** A check's result in the running round. */
export type ResultIn = Schemas['ResultIn']
/** A request to start rounds: one for each environment given, or one with none. */
export type RoundCreate = Schemas['RoundCreate']
/** What a round checks: the whole tree, sections and branches, or a hand-picked list of checks. */
export type RoundScopeIn = Schemas['RoundScopeIn']
/** The release a running round is corrected to, or none. */
export type RoundReleaseIn = Schemas['RoundReleaseIn']
/** A running round's release, name and build, as the form that corrects them sends them. */
export type RoundUpdate = Schemas['RoundUpdate']
/** A request to add a product language to a running round. */
export type RoundLanguageIn = Schemas['RoundLanguageIn']
/** A place of a running round: a section or branch, one check, picked checks, or none for the whole round. */
export type PartIn = Schemas['PartIn']
/** A place of a running round, and the tester it is assigned to. */
export type PartAssign = Schemas['PartAssign']
/** A place of one's queue given back to the round's pool, and why. */
export type PartGiveBack = Schemas['PartGiveBack']
/** A request to open a ticket by hand. */
export type TicketCreate = Schemas['TicketCreate']
/** An action on a ticket, with the fields its lifecycle row carries. */
export type TicketAction = Schemas['TicketAction']
/** The filters of the tickets list. */
export type TicketsQuery = NonNullable<Paths['/api/p/{slug}/tickets']['get']['parameters']['query']>
/** A new project. */
export type ProjectCreate = Schemas['ProjectCreate']
/** A change to a project: its repo link. */
export type ProjectUpdate = Schemas['ProjectUpdate']
/** A request to turn on or off the rule that the person who fixed does not judge. */
export type FixerDoesNotJudge = Schemas['FixerDoesNotJudge']
/** What the first run sends: the setup code and the admin's name, email and password. */
export type FirstRunIn = Schemas['FirstRunIn']
/** A sign-in. */
export type SignIn = Schemas['SignIn']
/** The person's own name and UI language. */
export type ProfileUpdate = Schemas['ProfileUpdate']
/** The person's own new email, with their password. */
export type EmailChange = Schemas['EmailChange']
/** The person's own new password, with the current one. */
export type PasswordChange = Schemas['PasswordChange']
/** An agent's name. */
export type AgentName = Schemas['AgentName']
/** The body that turns an agent's draft setting on or off. */
export type AgentDrafts = Schemas['AgentDrafts']
/** The account a person creates from an invitation link. */
export type InvitationAccountIn = Schemas['InvitationAccountIn']
/** The account a person creates while sign-up is open or from a sign-up link. */
export type SignUpIn = Schemas['SignUpIn']
/** Who the admin names as a project's owner: a member by their id, or a person by their email. */
export type NameOwnerIn = Schemas['NameOwnerIn']
