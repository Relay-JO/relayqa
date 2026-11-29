# RelayQA

A self-hosted test-management tool for any product, any environment and any team size. A coding agent works in it as a
teammate: a human or an agent writes the check, the human checks it by eye or asks the agent to, the agent investigates
and fixes, and the tool makes sure nothing is lost between them.

**How to read an entry:** the English term is the name in code and in the English UI; the Arabic term is the name in the
Arabic UI. **In code** gives the class (and, where it differs from the plain plural, the table). _Avoid_ lists words that must
not name the concept, in code, UI copy or docs.

## People and roles

**Person** · الشخص · in code: `Person` (table `people`), its kind in `Person.kind`
Anyone who talks to the tool under their own identity, human or agent. The person who did an event or an act is
`done_by` in code (a column, a wire field with `_name`, `_kind` and `_key`, a parameter).
_Avoid_: actor (an account is how a human signs in, not the person) · الفاعل
A person is a **User** · **مستخدم** or an **Agent** · **وكيل**: the kind (`Person.kind`, `human` in code).

**Agent** · الوكيل · in code: a `Person` whose `kind` is `agent`, named in every answer by `people.display_name` (`api/app/identity/people.py`)
A person of the "agent" kind (any coding agent that speaks MCP, such as Claude Code), with an owner. **The agent is its
owner's assistant:** it works as a tester or as a developer, as its owner chooses among their own roles in that
project, and never holds the owner role; it takes no decision of the owner role's and none on people or security. What
it takes enters its owner's queue, and it is available or away when its owner is. What it does is its owner's act, on
its owner's responsibility, and shows as the agent's with its owner's name. An agent is called and worked with in a
session; a script or a CI job is not an agent.
_Avoid_: bot, tool, AI · البوت، الأداة، الذكاء الاصطناعي

**Agent owner** · صاحب الوكيل · in code: `Person.owner_id`
The human who created the agent's identity. Answers for everything the agent does, can revoke its identity, and can
retire it.
_Avoid_: owner (Owner is a project role) · المالك

**Retired agent** · الوكيل المتقاعد · in code: `Person.retired_at`, its mark `people.own_name`
An agent its owner retired for good: its token is revoked, its memberships end, and it leaves "My agents". It is never
deleted, since the security log names it; its acts keep its name with a mark, the day it retired: "Claude-R-261023",
«Claude-م-261023», with a letter after the day for a second of that name the same day. Its
name is free for a new agent of the same owner. The act is "Retire" · «تقاعد», in every place it is named.
_Avoid_: deleted agent, archived agent · الوكيل المحذوف، إحالة إلى التقاعد

**Account** · الحساب · in code: `Account`, its sessions `AccountSession` (table `sessions`)
How a human signs in: an email, a password, and the sessions opened with them. The email is unique; the person's name
is not. Only the person changes their own email and name. An agent has no account; it has a token.
The admin suspends an account and never deletes it: its person stays named in every timeline, and its agents stop with
it until it is reactivated. Only the admin suspends; an owner removes a member from their
project and never suspends an account.
_Avoid_: login

**Preferences** · التفضيلات · in code: the section `PreferencesSection` of "My account"; the fields `lang`, `stall_days`, `time_zone` and `time_zone_picked` of `Account`
A person's own settings of how the tool works for them: the UI language, the days after which a ticket in their own
hands is a **stall**, and their **time zone**. Set on "My account", apart from the name, with a "Save" of their own.
_Avoid_: settings (a project's settings) · الإعدادات

**Time zone** · المنطقة الزمنية · in code: `Account.time_zone` (an IANA name, "Asia/Amman"), `Account.time_zone_picked`
The zone every date and time the person reads is shown in, in the UI and in a message, and the zone of their "today"
for their own acts. "Automatic" by default (`time_zone_picked` false): the browser tells it at sign-in and at each start
of the app; a zone picked by hand stays until the person sets it back to automatic. An agent reads its owner's.
_Avoid_: timezone (one word), locale, region · التوقيت، المنطقة

**Agent token** · رمز الوكيل · in code: `AgentToken` (table `agent_tokens`), its engine `identity/agents.py`
The secret an agent talks to the tool with. Shown once when its owner issues it; its last 4 characters stay, so My
agents shows which token is active; an agent holds one at a time, and revoking it stops the agent at once.
_Avoid_: key, API key, password · المفتاح، كلمة المرور

**Security log** · سجل الأمان · in code: `SecurityEvent` (table `security_events`), written only by `infrastructure/security_log.py` `record`
What happened to accounts, tokens and memberships: every sign-in attempt, a request with a revoked or refused token, a
password change, a member added, removed or suspended, a role changed. Kept for a limited time. The admin reads all of
it, each person reads their own sign-ins, and a project's owners read what concerns the project.
A line of it is an **event**, with a type from `catalog.SECURITY_EVENT_TYPES`; the log is append-only, and the
database deletes a line only after 90 days.
_Avoid_: log, audit, sign-in log; never shortened to "the log", and in Arabic never «السجل» alone ·
السجل، سجل الدخول

**Invitation** · الدعوة · in code: `Invitation` (table `invitations`), its engine `app/projects/invitations.py`
An owner's request that brings a person into a project with the roles chosen for them, never the owner role. A person
with an account is invited into their account, by its email: the invitation shows in their notifications and in "My
invitations", and they accept or decline there. A person with no account is invited by a link the owner sends by
hand, and creates their account from it. Used once, expires, and may be cancelled before use. With
**email** on, an invitation by email goes to an address as a **message** of its own, whether the address has an
account or not, and the owners read the address it was sent to (`Invitation.sent_to`), never whether it has an account;
the copied link stays beside it.
_Avoid_: invite code · رمز الدعوة

**Notification** · التنبيه · in code: `Notification` (table `notifications`), written only by `infrastructure/bell.py` `notify`
A line that tells a person what another person did that concerns them: an invitation, an answer to their invitation,
an owner role granted, their roles changed, a member's account suspended, and for the admin a reset link asked for. It
shows in the bell of the top bar, across all the person's projects, and names its project. Not the ball: what waits for
a person's work is "My tasks". Nine kinds are the pools' lines, written only through `rounds/parts.py`,
`tickets/work_lines.py` and `projects/memberships.py`: a part or a ticket
assigned to the person, given back to them, taken from their queue while they were away, their being set away, a ticket
awaiting their assignment, a ticket back with them, and a member's work returned to the pools. Each carries its facts as
JSON in `detail`, and the UI words it; no line tells a person of their own act. The browser's notification is a copy of
a new line, shown while the tool's tab is hidden. Besides what another person did, a line tells
what the tool noticed for the person: their agent's **stall**, once, when it starts; the person's own stall has no line,
Home's "Stuck" tells them. The tickets' lines,
written only through `tickets/ticket_lines.py`, tell the opener, the holder and the **followers** of a ticket its
comments, a reply to their question, its ready for retest and its close, and tell a person mentioned their **mention**
or the question that asks them. A line about a ticket opens it, and is read when opened; the bell and Home's **What's
New** join a ticket's lines of one day and one kind into one line, and count lines as a person sees them. A line of a
project shows only while its reader is a member of it, except an invitation or an owner grant offered to them and its
answer; it is kept, and shows again if they join again.
With **email** on, a person's unread lines also come by email, at most once each interval they chose
(`Account.notify_every`), in a **message**; a line read in the tool first is not sent.
In a message and on every page the tool says "notifications", never "the bell": the bell is the team's word for its icon.
_Avoid_: alert, message (an email the tool sends, **Message**); in Arabic never «الإشعار» · الإشعار، الرسالة

**Project** · المشروع · in code: `Project`
One product under test, with its own tree of checks, its tickets and its members.

**Project settings** · إعدادات المشروع · in code: `ProjectSettings` (the read `GET /settings`), its environments and its product languages
What a project's owners set for the whole project: its environments and its product languages. Shown when the project is created, and changed
later by its owners alone. A change here changes no round: a round keeps what it started with.

**Membership** · العضوية · in code: `Membership` (table `memberships`), its roles `MembershipRole` (table `membership_roles`)
A person belonging to a project with one or more roles. Roles are granted per project. The person who creates a project
is its first member, with the three roles.

**Member** · العضو · in code: `MemberOut` (a person with a membership, as the project's members page lists them), the path `/members`
A person, human or agent, who belongs to a project through a Membership. An owner invites, changes and removes members; a member leaves by themself.
_Avoid_: participant · المشارك

**Role** · الدور · in code: `catalog.ROLES`, held per membership and read through `projects.memberships.roles_in`
What a person may do in a project. One person may hold several roles. The roles are a set, not a ladder: the owner
role does not include the tester's or the developer's acts, so the person who fixes is the person who judges the fix
only when an owner granted them both roles.
_Avoid_: access level, rank, ladder · المستوى، الرتبة

**Permission** · الصلاحية · in code: a row of `PERMISSIONS` in `api/app/infrastructure/permissions.py`
The answer to "who may run this command": one row for each command and each ticket action, saying which kind of person
may (a human or agent with no project, the admin, or a member of the project who holds one of the row's roles) and what
it says of an agent (for an agent: `IF_ROLE`, it may when it holds one of the row's roles, or `REFUSED`). A
permission is not part of a role: a role is a set the person holds, a permission is a line of the table that reads it.
_Avoid_: right, privilege, access · الحق، الامتياز

**Admin** · مدير الأداة · in code: the mark `Person.is_admin`
The human who keeps the tool itself running: its maintenance, its backups and its accounts. Stands outside every
project: as the admin they create none, invite no one into one, and see nothing inside one; a project of their own
they create as any account does, and own it as any owner. Not a role inside a project: as on GitHub, projects belong to their owners. Suspends accounts, and at that
moment or later may remove the suspended person from all projects. For a project with no active owner, names a new
owner among its members or from outside it, who becomes one on accepting; never themself. Never changes the owner of
a project whose owner's account is active, and removes no member whose account is active ([ADR
0006](docs/adr/0006-admin-keeps-the-tool-owner-keeps-the-project.md)).

**Admin panel** · لوحة الإدارة · in code: `AdminShield`, `AdminFrame`, the pages `admin*`
The admin's four pages (accounts, projects, the tool's settings, the security log) and the shield in the bar that opens
them; the menu's head and the shield's name carry it. The person's own mark stays "Tool admin".
_Avoid_: admin settings, general settings · إعدادات الإدارة

**Install** · التثبيت · in code: `install.sh`, `install.ps1`
Putting the tool on a machine: the tool's folder, its `.env` with new passwords, and the tool started. It happens
once per machine, before the first run.
_Avoid_: setup, deploy · الإعداد، النشر

**First run** · أول تشغيل · in code: `first_run_state`, the paths under `/api/first-run`
What the tool asks for while no account exists: create the admin. It happens once, and needs the setup code.
_Avoid_: setup, onboarding · الإعداد

**Setup code** · رمز الإعداد · in code: `SetupCode` (table `setup_codes`)
The one-time code the first run requires, so whoever reaches the address first cannot become the admin. The server
makes it on start while no account exists, prints it in its console and writes it to its data folder; only its hash
is stored. Deleted once the admin exists.
_Avoid_: password, token, invitation · كلمة المرور، الرمز، الدعوة

**Reset link** · رابط الاستعادة · in code: `ResetLink` (table `reset_links`), its engine `identity/resets.py`
The one-time link that sets a new password for an account. The admin gives it and sends it by hand, and never sees the
password; the server's own command gives one to the admin. Works for 24 hours and once; only its hash is stored, and
using it ends every session of the account. With **email** on, a reset request makes a link at
once and sends it to the account's address in a **message**; a newer link ends the older ones.
_Avoid_: recovery link, magic link, token · رابط الاسترجاع، الرمز

**Reset request** · طلب الاستعادة · in code: `ResetRequest` (table `reset_requests`)
A person's request for a reset link, made from the "Forgot password" page with no sign-in. It reaches the admin: their
notifications, the accounts page and the security log. One waits per account, and it lapses after 24 hours with no
answer; the page answers the same for every email. With **email** on, it reaches no admin: it is
answered at once by a reset link sent by email, closed as it is made, and kept for the security log and the limit of 3
an hour per account.
_Avoid_: recovery request, ticket · طلب الاسترجاع، التذكرة

**Open sign-up** · التسجيل المفتوح · in code: the setting `tool_settings.OPEN_SIGN_UP` (`app/identity/tool_settings.py`), a row of `Setting` (table `settings`)
The tool's setting that lets anyone who reaches its address create an account, with no project. Off by default: an
invitation link and a sign-up link are then the only doors for a new person. Only the admin turns it on.
_Avoid_: registration, public mode · التسجيل العام

**Sign-up link** · رابط التسجيل · in code: `SignUpLink` (table `sign_up_links`), its engine `identity/sign_up_links.py`
The admin's one-time link that lets one person with no account create one, with no project and no role: open sign-up
for one person. The person then creates a project of their own, and owns it, or waits for an invitation. Only the
admin makes it, on the accounts page, since a person with no project is the tool's concern; it is sent by hand, used once, expires after 7 days, and may be cancelled before
use. The links an admin made stop working when the admin mark moves to another account.
_Avoid_: tool invitation, account link · دعوة إلى الأداة، رابط الحساب

**Owner** · مالك · in code: role `owner`
A project role: decides priorities and product questions, invites people to the project and grants them roles. The
person who creates a project is its first owner. A project always keeps at least one owner: no owner's act leaves
it with none, and only the admin's removal of a suspended account can, until the admin names one. A member granted
the role becomes an owner on accepting it. An owner's roles are changed by that owner alone: no other
owner changes or removes them. Ownership is transferred by a grant that drops the granter's owner role at the moment
of acceptance. The name stays Owner in an organisation too: the person who opens a project runs it as their own. Wherever a rule says "the owner" (closing a round, answering for a pool whose owner is away, a
retest whose pool's owner is no tester, setting a person away, an "unclear" check), it means **every owner of the
project**: it shows in each owner's "My tasks", the first who acts settles it, and it then leaves the others'.
_Avoid_: manager, project manager, project holder · المدير، مدير المشروع، صاحب المشروع

**Owner grant** · منح الملكية · in code: `OwnerGrant` (table `owner_grants`), its engine `app/projects/owner_grants.py`
An owner's offer of the owner role to a member, who becomes an owner on accepting it. The member may decline, the
granter may cancel, and an offer not answered lapses after 3 days. It may carry the transfer: the granter's owner
role drops at the acceptance. The admin's naming of an owner for a project with none is an owner grant too, and
may reach a person from outside the project.
_Avoid_: invitation (an invitation never carries the owner role), promotion · الدعوة، الترقية

**Tester** · فاحص · in code: role `tester`
A project role: checks, records results, opens tickets, and gives the verdict after a retest.

**Developer** · مطوّر · in code: role `developer`
A project role: takes tickets, fixes them, and marks them ready with the commit. Never closes a ticket.

**Email** · البريد · in code: `MailServer` (table `mail_servers`, one row), its engine `identity/mail.py`
The tool's optional sending of messages, set by the admin on "Tool settings": the mail server, the **tool's address**,
and the "Email on" switch. With it off or never set, the tool sends nothing and its links are copied by hand.
_Avoid_: SMTP (the protocol, named only beside the server's field), mailer, notifications (a person's lines) · المراسلة

**Mail server** · خادم البريد · in code: the columns of `MailServer`: `host`, `port`, `security`, `user_name`, `password`, `sender`
The server that delivers the tool's messages: its host, its port, its encryption (STARTTLS, SSL or none), the user name
and password it signs in with, and the sender's address a message comes from. The password is never sent back to the
page after its save.
_Avoid_: SMTP settings, mail settings · إعدادات SMTP

**Tool's address** · عنوان الأداة · in code: `MailServer.tool_address`
The address the team reaches the tool at, such as `https://qa.example.com`: the base of every link in a message. The
tool does not know it by itself, so the admin enters it beside the mail server, filled in advance from the browser's
address.
_Avoid_: base URL, domain, host · الرابط الأساسي، النطاق

**Tool version** · نسخة الأداة · in code: the key `version` of `web/src/lib/product.json`; the server's `TOOL_VERSION` in `app/infrastructure/catalog.py`
RelayQA's own number, `X.Y.Z`, one per published image; how a maintainer chooses it is in CONTRIBUTING § Publish a tool
version. The health check shows it, and a tag `vX.Y.Z` equal to it publishes the image and GitHub's release page.
_Avoid_: release, build (the product under test's words), the product's version, app version · الإصدار، البناء

**Backup** · النسخة الاحتياطية · in code: `deploy/backup.sh`; the compose service `backup`
One file (`backups/relayqa-backup-<time>.tar`) of every project's database and attachments, with a manifest of each
project's counts of checks, tickets and timeline events. A restore replaces everything the tool holds with it, backs up
what was there first, and checks that the counts match. Not a project's export (one project, as a zip).
_Avoid_: dump, snapshot, archive (the file's pieces) · الأرشيف، اللقطة

**Tool update** · تحديث الأداة · in code: `update` in `deploy/relayqa.sh` and `deploy/relayqa.ps1`
Moving a healthy tool to another tool version, with a backup first; the database moves by the migrations when the new
server starts. When the new version does not start, the update goes back by itself: the previous files and version, and
a restore of that backup.
_Avoid_: upgrade, patch · الترقية

**Message** · الرسالة · in code: `Message` (table `messages`), written only by `identity/messages.py` `queue`
An email the tool sends: the account's messages (an invitation, a reset link, a new address's confirmation, the old
address's notice, the admin's test) and a person's notifications. Written in the reader's language, in the same
transaction as the act that makes it; a job sends the queue every minute and tries each 3 times; a sent one is deleted,
and one that failed 3 times is kept 7 days with its reason for "Tool settings", or until a save changes how messages are sent.
In the copy a person reads, a message may be "an email" ("You receive this email because…").
_Avoid_: mail, notification (a line in the tool) · التنبيه

**Email confirmation** · تأكيد البريد · in code: `EmailConfirmation` (table `email_confirmations`), its engine `identity/_email_confirmations.py`
A person's new email waiting for its link to be followed: with **email** on, a changed email takes effect only then,
within 24 hours, and the old address is told. The person cancels it on "My account".
_Avoid_: verification, pending email · التحقق

**Turn-off link** · رابط الإيقاف · in code: `Account.email_off_token`, the page `emailOff`
The link at the foot of every notifications message: one click, no sign-in, turns the person's notifications email off,
on a page that offers "Turn on again".
_Avoid_: unsubscribe · إلغاء الاشتراك

## Talking to the tool

**Command** · الأمر · in code: a function of a package's `commands.py`, or of `api/app/workflows/`
A change a person asks the tool to make in a project: start a fix, record a result, close a round. Answers with what
changed, not with a page.
_Avoid_: action (a ticket's action is one kind of command), request, operation · الإجراء، الطلب، العملية

**Entry** · المدخل · in code: each module's `routes.py` (REST), and `api/app/mcp_entry.py` with each module's `tools.py` (MCP)
A way a person reaches the tool: the UI, or an agent through MCP. Every entry runs the same commands and reads, under
the same rules.
_Avoid_: door (the MCP door is one entry, the agent's), channel · الباب، القناة

**MCP door** · باب MCP · in code: `api/app/mcp_entry.py`, mounted at `/mcp`; each module's tools are in its own `tools.py`, and what they share is `api/app/mcp_tools.py`
The agent's only entry: an MCP server inside the tool's server, over HTTP, that an agent reaches with its agent
token. Its tools call the same commands as REST; it decides nothing of its own
([ADR 0002](docs/adr/0002-mcp-is-the-agents-only-door.md)). The word "door" names this entry alone; the tree's top
level is a **Section**.
_Avoid_: the API, the MCP API, the plugin's server · الواجهة البرمجية

**Proven person** · الشخص المُثبَت · in code: `ProvenPerson` (`api/app/identity/proven.py`), as a route's dependency `deps.Proven`
Who a request is, as its entry proved it: the person, the session that proved them when they are a human, the address
the request came from, and its language. Only an entry's proof makes one, from a session's cookie for a human and from
an agent token for an agent. Every command that needs to know who asks takes it, and no command takes a cookie or a
token itself.
_Avoid_: identity (an agent's identity is its person, which its owner creates and revokes), caller · الهوية، المتصل

**Request limit** · حد الطلبات · in code: `api/app/infrastructure/request_limit.py`, the refusal `REQUEST_LIMIT_REACHED`
How many requests an agent, or an address that proves no one, may send in a minute; past it the tool answers when to
try again. A person's signed-in requests are never counted. "Request" here is an HTTP request, not a **Command**.
_Avoid_: rate limit, throttle · تحديد المعدل

**Body limit** · حد حجم الطلب · in code: `api/app/body_limit.py`, `config.MAX_BODY_BYTES`, the refusal `REQUEST_TOO_LARGE`
The most one request may send: one attachment and its form's own headers. A request past it is refused before anything
reads it, signed in or not. The **Request limit** counts requests; this one measures a single request.
_Avoid_: upload limit, max body size · حد الرفع

**Repeat key** · مفتاح التكرار · in code: `RepeatKey` (table `repeat_keys`), the header `Repeat-Key`, the tools' field `repeat_key`
What a write that makes something carries so that sending it again does not make it twice: the same key sent again by
the same person gets the first answer; a new key is a new write, even with the same content. The UI makes one per
call and keeps it only for a call that got no answer; the agent makes one per call and sends it again with a call it
got no answer to. Kept 24 hours at least.
_Avoid_: request key, idempotency key, request id · مفتاح الطلب، معرّف الطلب

**Project write lock** · قفل الكتابة في المشروع · in code: `api/app/projects/write_lock.py` (`hold_write_lock`, `hold_and_read`, the key `WRITE_LOCK`)
What every write to a project's state waits for, so two saves at one moment keep one order: a lock of the database,
held to the end of the write. A write takes it before any row it locks, and reads again what it read before the wait.
Writes of every project share a gate first; ending all of a person's memberships holds the gate alone, before any
project's lock. No person sees it.
_Avoid_: lock alone (the queue's lock on a check or a ticket), languages-taken lock, project transaction lock · القفل وحده

**Lookups** · القوائم المرجعية · in code: the tables of `api/app/infrastructure/catalog.py`, `GET /api/lookups`, `Lookups`, `useLookups`
The closed lists the server holds, with each value's Arabic name, English name and colour: check types, results,
severities, ticket kinds, priorities, ticket statuses, close reasons and change reasons. Every project shares them, so
they are read with no project, and the UI never writes a copy of them.
_Avoid_: dictionaries, options · القواميس، الخيارات

**Docs** · التوثيق · in code: the site built from `docs/`, its address `docs` in `web/src/lib/product.json`, the menu's `person.docs`
The public site that teaches the tool: the guide and the reference. The person's menu opens it in a new tab, beside
"Source code".
_Avoid_: help, the guide alone (one part of the site) · المساعدة، الدليل

## Checks

**Tree** · الشجرة · in code: `Node` rows linked by `parent_id`
A project's checks arranged in places: **a section and two levels under it**, a section, its branches, and their
sub-branches; the server refuses a fourth level (`MAX_DEPTH` in `app/checks/tree.py`). The depth is bounded so that
every view of the tree, the map's rows, the strip, the path and the library's tree, has a floor.

**Library** · المكتبة · in code: `Library` (the read `app/views/library.py`; `LibraryNode`, `LibraryCheck`), the page `LibraryPage`
Where a project's checks are written and read outside any round: its tree, each place's checks and prerequisites, and
the coverage of the check types. Every role writes there.
_Avoid_: checks page, catalogue · صفحة الفحوصات

**Check type family** · عائلة نوع الفحص · in code: `TypeFamily` and the `family` of `CHECK_TYPE_LOOK` (`web/src/modules/checks/lib/checkTypes.ts`)
One of four groups of the check types, each with its colour: screen (display, required, input, boundary, language),
logic (calculation, behaviour, effect), guard (protection, permission), journey (scenario, exploratory). The colour
speeds the eye; the type's name always stands beside it.

**Node** · in code only: `Node` in `app/checks/models.py`, its tree in `app/checks/tree.py`
One place in the tree: a section or a branch. The UI never says node; it says section or branch.
_Avoid_ (in the UI): node, screen; section for any level under the top · العقدة، الشاشة، القسم

**Section** · الباب · in code: a `Node` with no parent; in names, `section` (`MapSection`, `RoundSections`)
A place at the top of the tree. Owns the code prefix of every check under it (USR-013). Within a project, each prefix
belongs to one section regardless of letter case. "Section" is TestRail's word, the most used tool's; it names the
top level alone, so a branch is never a section. The Arabic is «الباب».
_Avoid_: door (an English reader may take it for IBM DOORS), module · القسم

**Branch** · الفرع · in code: a `Node` with a parent
A place under a section or under another branch. Checks hang under a section or a branch, never on the project itself:
a check's code comes from its section's prefix.
_Avoid_: screen, section, node · الشاشة، القسم

**Sub-branch** · الفرع الفرعي · in code: a `Node` whose parent is a branch (its depth is 2)
A branch under a branch: the tree's last level. Nothing hangs under it but checks.

**Check** · الفحص · in code: `Check` in `app/checks/models.py`, its engine `app/checks/checks.py`
One thing verified by eye, with a text and a type (display, required, calculation…). Either a **field check** with one
step, or a **scenario** with numbered steps. A check's code is unique within its project regardless of letter case,
so `USR-001` and `usr-001` identify the same check.
_Avoid_: case, test case, test · الحالة، الاختبار، البند

**Step** · الخطوة · in code: `Step`
One numbered action in a scenario, with the expected outcome. Has its own result and its own note.

**Joined step** · خطوة مضمومة · in code: `Ticket.joined_steps`, `StepResultIn.with_step`
A bad step of a scenario that the tester put in the ticket of an earlier bad step of the same save, because both have
one cause. It takes that ticket's kind and severity; the ticket holds both steps and is judged by both in one verdict.
_Avoid_: merged step, linked ticket · خطوة مدموجة، تذكرة مرتبطة

**Check version** · نسخة الفحص · in code: `CheckVersion` in `app/checks/models.py`
A check's text as it stood at one moment. Every edit to the text creates a new version, and every result is tied to the
version that was checked.

**Reason for the change** · سبب التغيير · in code: `ChangeReason`, the columns `check_versions.change_reason` and
`change_note`
Why a check's text changed, required with every new version after the first: one of a fixed list (unclear to the
tester, wrong steps, the screen changed, wording fix, other) and a note, which "other" requires. Human and agent alike.
_Avoid_: edit reason (an edit also covers the related ticket and deactivation, which carry no reason) · سبب التعديل

**Check log** · سجل الفحص · in code: `CheckEvent` (table `check_events`), its engine `app/checks/check_log.py`
A dated line of a change to a check other than its text: deactivated, activated, its languages changed; who made it and
when. A closed round's checks are the rules over this log as it stood at its close, so a later change touches no closed
round and the close writes nothing. A change to the text is a new check
version, not a line here: a version marks the check's results as on an older text.
_Avoid_: check history, check change, check version (for these changes) · تاريخ الفحص، تغيير الفحص

**Draft check** · المسودة · in code: `DraftCheck` (table `draft_checks`), its engine `app/checks/drafts.py`
A check written by an agent whose owner turned on the agent's draft setting, which only the agent's owner accepts or
rejects. Enters no round. Without the draft setting every check enters the tree directly, whoever wrote it, and
"unclear" is its safety net. A draft is no check: it lives in its own table, has no code until it is
accepted, and is seen by its agent and the agent's owner alone; accepting it creates the check, whose first version
is the agent's; rejecting it deletes it whole. In the UI "draft",
«مسودة»; the act is "Accept" «اقبل» and "Reject" «ارفض».
_Avoid_: proposal, suggestion, pending check · اقتراح، فحص معلّق

**Draft setting** · إعداد المسودات · in code: `Person.drafts_on`
The agent's switch, its owner's alone, off by default: while on, the checks the agent writes are drafts, in every
project it works in. On "My agents" a column of the agent's row reads "Drafts" «مسودات» or "Direct" «مباشرة». Turning it off leaves the waiting drafts waiting.

**Batch** · الدفعة · in code: `DraftBatch` (table `draft_batches`)
The drafts one agent's write made under one section or branch: one line of the Drafts tab
of "My tasks", one notification line to the agent's owner, one review page.
_Avoid_: group, set · مجموعة

**Prerequisite** · مُتطلَّب سابق · in code: `Prerequisite` in `app/checks/models.py`, per round `RoundPrerequisite`
Something to prepare before checking a node: what, where, and why. Ticked off once per round: in code a **tick**
(`ticked`, `tick_prerequisite`), never "check", which names the Check. Every level has its own:
the project, a section, a branch, a sub-branch. A place **inherits** the prerequisites of every place above it, so a
section's reach its branches and every check in them, and the project's reach every section. Written in the library; ticked
in the round, once, where it was written.
_Avoid_: preparation item, "before you start" item · بند التحضير

**Result** · النتيجة · in code: `Result`, per step `StepResult`; the allowed values in `ResultValue`
What the tester recorded on a check or a step: pass, fail, note, not applicable, unclear, and on the whole check
blocked. "Not checked" is not a result but its absence. A new result on the same check in the same round is added
beside the earlier ones, never over them, and the latest counts; an earlier one stays tied to the check version it was
recorded on. A check with product languages takes one result per language it takes in a round;
its result there is the worst of them, and it is "partial" while a language is left, whatever its result so far. "Partial" is a mark beside a result, never a result: a
scenario at "fail" whose steps are all recorded up to its first failed step is not partial, since the tester records
the first failure and no step after it; a "note" does not stop a scenario.
_Avoid_: run · التشغيل

**Blocked** · محجوب · in code: the result value `blocked`, and `Result.blocked_by_ticket_id` for the ticket it waits for
A result that says the check could not be checked, because something else stops it. Given to the whole check, never to
one step; the steps recorded before it stay. Carries its reason: a text, or an open ticket. Not counted as checked. When
its ticket closes, the block lifts, and the check counts as not checked again in its running round. Not "the check has an open ticket": a check that failed and opened a ticket stays "fail".
_Avoid_: blocker (Blocker is a severity), on hold, suspended · معلّق، موقوف

**Unclear** · غير واضح · in code: result value `unclear`
A result that holds the check's text to account, not the program: the tester did not understand what was asked, so the
text goes back to whoever rewrites it: the project's owners, the round's starter, and the check's writer while a member.

**Attachment** · مرفق · in code: `Attachment`
A file attached to a result or to a ticket's timeline event. Today only images (screenshots); the term stays when other
file types join.
_Avoid_: image, photo (they name one kind of attachment) · الصورة

**Abandoned attachment** · مرفق متروك · in code: `Abandoned` (`app/infrastructure/attachments.py`), removed by `remove_abandoned_attachments` of `app/admin/commands.py`
An attachment that no result and no timeline event links 7 days after its upload. The server removes it, row and file,
once a day, and writes the ids in the project's security log.
_Avoid_: orphan · اليتيم

**Round** · الجولة · in code: `Round`, its scope in `RoundScopeNode` and `RoundScopeCheck`
Checking a chosen scope of checks (the whole tree, one section or branch or more, or a hand-picked list) on one build, in
one environment of the project, under one release or none, in the product languages it started with (Round's
languages). It starts in its pool, whoever starts it: no check of it is in anyone's queue until it is taken or
assigned; its starter owns that pool, assigns its parts, and closes it, as an owner may. It may carry a name; with
none, it is named by its release, environment and scope. Several rounds may run at once, but not two on the same
environment and build whose scopes overlap: the tool sends the person into the running one. A check added under a
chosen section or branch joins the running round; a hand-picked list stays as it was.
_Avoid_: cycle, run, test run · الدورة، التشغيل

**Round in view** · الجولة المعروضة · in code: `RoundView` (table `round_views`), picked by `rounds.round_for`
The round one person works in, in one project: the top bar, the tree, the node page, the check page and the board show
it, and a result they record goes into it. They enter a round and keep it until they leave it or enter another; with
none entered, it is the one running round when exactly one runs, and none otherwise. Each person has their own.
_Avoid_: current round, active round (a running round is any round not closed) · الجولة الحالية، الجولة النشطة

**Build** · البناء · in code: the column `rounds.build`, and a retest verdict's `timeline_events.build`
What a round checks: the version or the commit of the product, such as 2.4.1.
_Avoid_: version (a check version is a check's text), release (a release groups rounds) · النسخة، الإصدار

**Release** · الإصدار · in code: `Release` (table `releases`), its engine `app/releases/releases.py`
What a set of rounds checks the product for, such as 2.4, with a target date or none. An owner creates it, and a round
belongs to one release or none. It is marked released only when all its rounds are closed and its latest readiness
verdict is "ready"; no round opens in a released release, so a hotfix goes in a new one.
_Avoid_: milestone, version, phase · المرحلة، النسخة

**Environment** · البيئة · in code: `Environment` (table `environments`), its engine `app/projects/environments.py`
Where a round checks: whatever the product runs on, such as "Chrome", "Windows 11" or "Android 14". Chosen from the
project's settings, one per round; starting rounds may pick several, and makes one round for each. Required only when
the project has environments. One a round used is disabled, never deleted; one no round used is deleted.
_Avoid_: configuration, platform, setup · الإعداد، المنصة

**Product language** · لغة المنتج · in code: `ProductLanguage` (table `product_languages`), a check's choice `checks.languages` (`none`, `all`, `some`) and its list `CheckLanguage` (table `check_languages`)
A language the product works in, such as "العربية" or "English", from the project's settings. A check says which of
them it is checked in: no specific language, the default, so it takes one result in a round whatever the language; all
of them, so every language of the round joins it; or some, a fixed list. A round takes the project's active languages
when it starts, as it takes its environment, and a language added to the project joins the rounds that start after
it; one joins a running round only when it is added to that round. Inside a round each language a check takes has its
own result. No round starts per language. A ticket keeps the language it was found in. One a result was recorded in,
or a round has, is disabled, never deleted.
_Avoid_: "language" alone (the tool's own UI language, `accounts.lang`), locale · اللغة وحدها

**Round's languages** · لغات الجولة · in code: `RoundLanguage` (table `round_languages`), `RoundOut.product_languages`; the languages each check takes, `counted.takes_in_round`
The product languages a round is checked in: the project's active ones when it started, and any added to it while it
runs. The project's settings change no round. A check that takes none of them is shown in the round, outside its
count. The languages each check takes are worked out by the rule while the round runs, from the check's choice and
the round's languages; a closed round is read by its check log at its close, whose line each of its state rows keeps a
copy of (`CheckState.languages`).
_Avoid_: round locale · لغة الجولة (one)

**No specific language** · بلا لغة محددة · in code: `checks.languages = 'none'`
A check's choice of languages that says its result does not depend on the language: one result in a round, with no
language. The default for a new check.
_Avoid_: language-independent, any language · أي لغة

**Round progress** · تقدّم الجولة · in code: `rounds/progress`, the column `rounds.checks_total`, the balances
`RoundProgress` (table `round_progress`)
How far a round has come: its total of checks, how many were checked, and each result. A running round counts only
active checks in its scope, under active sections and branches, that take one of its product languages; a closed round keeps the total it closed with, and what was checked in it stays counted. "Unclear" and "blocked" are not counted as checked. A check with a product language still to record is
partial and counted as checked, whatever its result so far. Kept as balances, as a ledger keeps
them: each change moves the totals by the difference it makes, and a closed round's places keep the counts they closed
with.
_Avoid_: stats, counters, completion · الإحصاءات، العدّادات

**Check's state in a round** · حالة الفحص في الجولة · in code: `CheckState` (table `check_states`), `rounds/state.py`
What the tool keeps of a check in a round: whether the round counts it, its result there, whether it is partial,
whether it needs nothing more. Kept as it changes, from the results' history, which stays the truth; a closed
round keeps the state it closed with, and its checks' choice of languages then.
_Avoid_: status (a ticket's), cache · حالة التذكرة

**Round map** · خريطة الجولة · in code: `RoundMap` (`web/src/components/RoundMap.tsx`); its check is a **tile** (`Tile` in `app/rounds/progress.py`, `web/src/components/Tile.tsx`)
The round in view drawn as its sections, each section's places as rows on the tree's lines, each row folded to a bar of
its results; a row opened draws its checks as tiles, 4 rows of them at a time, each in its result's colour with its
number, read when it opens. It is the round's page, and the strip over an open check. It draws only the sections and
branches the round holds: a round on 2 sections of 9 draws 2.
Over an open check the strip is one line of the open check's branch, narrowed by the project's switch, with the
branches before and after it at its ends; its search finds any check of the project.
_Avoid_: grid, heatmap · الشبكة

**Attention** · يحتاج انتباهاً · in code: the copy key `round.page.attention`; no class or table
The round's own problems on its page, whoever holds them: its blocked and unclear checks and its urgent bugs. What is
one person's alone is in their My tasks. Not Home's part: a person's stuck work is **Stuck**.

**Round report** · تقرير الجولة · in code: `reports/reports`, `RoundReport`
What a round found: what was checked, what failed and what was blocked, the tickets opened from it, what was fixed,
the regressions, and who recorded each result. A row about a result names the check by the text of the version that
result was recorded on, so a later edit in the library does not change an old report.

**Readiness verdict** · حكم الجاهزية · in code: `ReadinessVerdict`, `app/releases/releases.py`
What an owner decides on a release: ready, or not ready with its reason. Given on the release's page, which shows each
environment's latest round and the release's open tickets. A round opened in the release afterwards drops it. A release's verdict, not a ticket's. An open release's page also shows, apart, the open tickets found in
the rounds of the released releases, so a known blocker is in view when the owner judges.

**Retest** · إعادة الفحص · in code: the verdict rows of the lifecycle
Checking a ticket after its fix: a bug ticket by the step that failed alone, when it has one, and in the environment
it was found in; a ticket with no check by its own text, in any environment. Explicit only: the person whose queue
holds it judges it, from the retest queue or the ticket's page, and the verdict carries the build it was judged on. A
round's result judges no ticket: the tool cannot tell whether the round's build holds the fix's commit.

**The person who fixed does not judge** · من أصلح لا يحكم · in code: `projects.fixer_does_not_judge`, `tickets.ready_by_id`, `ball.barred_from_judging`
A setting of one project, off by default, which its owner turns on once the project has two human members.
While on, the person or agent who last marked a ticket ready gives it no retest verdict, does not close it as fixed or
done, and holds no retest of it; it goes to the project's owners, who assign another tester. An owner judges their
agent's fix, and an agent does not judge its owner's. With one person left the setting is kept and has no effect.

## The loop

**Ticket** · التذكرة · in code: `Ticket` (table `tickets`); its kind in `TicketKind`, its status in
`TicketStatus`
What its opener writes and sends to the developers, and what the developer answers on: one thing
([ADR 0007](docs/adr/0007-one-ticket-what-is-opened-is-what-is-answered.md)). Of one of three kinds: a bug ticket, an
enhancement ticket, a feature ticket («تذكرة خلل»، «تذكرة تحسين»، «تذكرة ميزة»). Born from a check, with what the check
and the result that produced it carry (the step, the round, so its build and environment, and the product language), or
written directly by a person, with no check behind it. Every step of a scenario that failed or got a note opens a
ticket, unless the tester joins it to the ticket of an earlier bad step of the same save with the same cause
(a **Joined step**). Judged on its own and closed on its own; tickets with one cause share their commit. Two relations
tie tickets: "arose from" (`parent_ticket_id`) and "duplicate of" (`duplicate_of_id`). The tickets of one check found in
rounds of the same environment and the same release ("no release" counts as one) show together. Its **section** is its
check's, or one chosen by hand, or none: a bug, an enhancement or a feature opened by hand may belong to no section;
it then shows on the board until the board is filtered by a section, on no section's page, and in no section's open
bugs on the round's map. Lives in the tool
alone, with no file in the repo.
_Avoid_: item, issue, tracking item, task, work plan · البند، المشكلة، المتابعة، المهمة

**Ticket kind** · نوع التذكرة · in code: `TicketKind`
What sort of work a ticket asks for, fixed when it opens; each kind has its own numbering by its code prefix. In the
Arabic UI the kinds' tabs read «خلل»، «تحسينات»، «ميزات».

| Kind | Arabic | Prefix | Defined |
|---|---|---|---|
| **Bug** | خلل | `BUG` | It works otherwise than written or expected. |
| **Enhancement** | تحسين | `ENH` | It works as written, but something that exists should be different or better; a changed requirement is one. |
| **Feature** | ميزة | `FEA` | It does not exist yet. Written directly, never from a check. |

_Avoid_: change (for the enhancement) · تعديل، أخطاء

**Steps to reproduce** · خطوات إعادة الإنتاج · in code: `Ticket.steps_to_reproduce`
How a bug is made to show again: required on every bug ticket, and on no other kind. A bug ticket from a check has them
written when it opens: in a scenario, its steps from the first to the one that failed, each with its expected outcome,
then the failed step's note; in a field check, its one step. A bug ticket written directly is not saved without them, since a bug no one knows how to reproduce cannot be retested.

**Opener** · فاتح التذكرة · in code: `Ticket.created_by`
The person who opened the ticket, from a check or directly; an agent's tickets are its owner's. Owns the ticket while
it waits in their ticket pool, answers the developer's questions about it, and retests it if they hold the tester role.

**Severity** · الخطورة · in code: `Severity`
How much harm a ticket causes: blocking, major, cosmetic. Set by whoever opens the ticket, on every kind, since an enhancement that stops the work harms as much as a bug.
_Avoid_: الشدة

**Priority** · الأولوية · in code: `Priority`
When we work on the ticket: urgent, soon, later. Born from the severity when the ticket opens (blocking: urgent;
major: soon; cosmetic: later), then the owner's: an owner changes it at any moment, and a later change of the severity
does not move it. Every ticket has one. Not the same as severity, and the kind never enters it.

**Assignee** · المُسنَد إليه · in code: `Ticket.assignee_id`
The one human who works on a ticket (an agent's work is its owner's, so the owner holds what an agent takes): the developer who took it from its pool, or whom the pool's owner
or an owner assigned it to. Gives it back with a written reason, whoever put it in their queue, and it returns to its
pool.

**Ready for retest** · جاهز لإعادة الفحص · in code: status `awaiting_retest`
The assignee's explicit statement that the fix is available to check, with the commit that carries it. The commit is
required, and is the developer's whole answer; anything else they say is a comment.

**Loop** · الحلقة
The whole path from check to ticket to fix to retest to verdict.

**Ball** · الكرة · in code: `projects.team.Ball`, worked out by `ball.ticket_ball` alone
Who has the next move on an open ticket, or on a check of a running round: one person, or the project's owners, the
first of whom acts. Read from the pools' rule: what no one holds is its pool's owner's, and what a person holds is
theirs. Every open ticket has exactly one ball holder at any moment.

**Lifecycle** · دورة حياة التذكرة · in code: the table `TRANSITIONS` in `api/app/tickets/transitions.py`, the one road in `api/app/tickets/lifecycle.py`
The one table of how a ticket's status changes (who, from where, to where, for which kinds) and the one road every
change takes, which writes the timeline event. Opening a ticket, every action, the owner's reply and the retest
verdicts are rows of it.

**Timeline** · الخط الزمني · in code: `TimelineEvent`
A ticket's history, event by event: who did what, and when. Never edited, never deleted.

**Mention** · الإشارة · in code: the `mention_ids` of a comment or a question (`_members_mentioned` in `app/tickets/lifecycle.py`), the line kind `mentioned`, the refusal `MENTION_IS_AN_AGENT`
A project's human member named in a ticket's comment or question by typing `@` and choosing them from the list of
members that `@` opens; no button of its own. The one mentioned gets one line in the bell and becomes a **follower**. In
a comment it is a call alone: the ticket's status and its ball do not change. In a question, the question goes to the
opener and to every one mentioned, and the first of them who replies returns the ticket to its status before the
question. An agent is never mentioned: its direction comes from its owner alone.
_Avoid_: tag, ping · الوسم، التاغ

**Follower** · المتابِع · in code: `TicketFollower` (table `ticket_followers`)
A person who commented on a ticket, was mentioned on it, or followed it by its bell: the bell tells them its later
comments, replies and acts until it is closed. The ticket's bell follows and unfollows it. The opener and the holder
are told without following.
_Avoid_: watcher, subscriber · المراقب، المشترك

## Pools and queues

**Pool** · المجمّع · in code: no table of its own; what no one holds (`Ticket.assignee_id` empty; for a check, no holder by `holders.held` of `app/rounds/holders.py`), the scope `pool` of `TicketScope`
Work that waits with no one holding it, and the one person who answers for it. Two kinds:
- **The round's pool** · مجمّع الفحوص: a round's checks; its owner is the round's starter.
- **A ticket pool** · مجمّع التذاكر: the tickets one person opened, from their checks or directly; an agent's go to its
  owner's.

The pool's owner or an owner assigns from it, and anyone entitled to the work takes from it into their queue. A pool
whose owner is away, or has left the project, is the project's owners'. In general the Arabic UI says «مجمّع العمل».
_Avoid_: backlog, inbox · الحوض، الوعاء

**Queue** · الطابور · in code: no table of its own; a ticket's `assignee_id` and `answer_assignee_id` and a round's parts (`RoundPart`)
What one person holds: the checks and the tickets taken or assigned from a pool. Locked to its person while they are
available: no one else records a result on its checks, or starts, readies, pauses, resumes or gives back its tickets;
while a ticket is in progress, no one else assigns, closes or defers it either; while an agent works on a ticket in progress, its owner, who is the
holder too, does not ready, give back, assign, close or defer it either until they pause it; the holder of a ticket in progress does not
assign it until they pause it, since every other act that ends their work carries a reason;
an agent whose owner holds a ticket in progress takes it over by starting it, with its plan, and readies only a ticket
whose newest start is its own; a comment, a question, the severity, the priority and the product verdict stay with their roles. When something is done on it, it returns to the
owner of the pool it came from, and waits for their answer.

**Part** · جزء الجولة · in code: `RoundPart`, read by `holders.held` (`app/rounds/holders.py`)
A section or branch of a running round's scope, or one check of it, in one tester's queue: assigned by the round's
starter or an owner, or taken. A check added under a section or branch later joins the part that holds it. A round
starts with no part.
_Avoid_: a module's share (Share)

**Round's starter** · بادئ الجولة · in code: `Round.started_by`
The person who started a round: the owner of its pool, who assigns its parts, and who closes it, as an owner may.

**Assign** · إسناد · button «أسْنِد» · in code for a round: `parts.assign_part`; for a ticket: the lifecycle row `assign`
Put a thing of a pool in one person's queue: a part or a check of a round to a tester (the round's starter or an
owner), a ticket to a developer (its pool's owner or an owner). On a ticket, its status says what is assigned: the fix
while it is new, in progress or reopened; the retest while it awaits one; the question while it needs info.
_Avoid_: hand, hand over · سلّم، تسليم

**Take** · أخذ · button «خُذه» · in code for a round: `parts.take_part`; for a ticket: the lifecycle row `take`
Put a thing in one's own queue: a part or a check no one holds, or an away person's, for a tester; a ticket, for a
developer. Starting a ticket no one holds takes it. A result is recorded on a check in one's
own queue alone: a check of the pool, or an away person's, is taken first, by its "Take it" on the check's page or on
its place's.

**Give back** · إرجاع · button «أرجِع» · in code for a round: `parts.give_back_part`; for a ticket: the lifecycle row `give_back`
Return a thing from one's queue to the pool it came from, with a written reason, whoever put it there.
_Avoid_: إعادة, which names the retest and the status "reopened"

**Available** · متاح · **Away** · غير متاح · in code: `Membership.away_since`, `projects.availability.set_state`
A person's state in one project; a person may be away in one project and available in another. Available: their queue
is locked to them. Away: their whole queue opens at once, and what is in it shows again in the pool it came from, for
anyone entitled to take; what no one took returns locked to them when they are available again. Away opens the lock
alone: a ticket keeps its status. A person sets their own; the project's owners, or the owner of any pool with an item
in their queue, set a person who left with no warning.
_Avoid_: on work, busy · مشغول، غائب

**Triage queue** · طابور الفرز · in code: no table of its own; the scope `pool` of `GET /tickets` (`TicketFilters.scope`), counted in `ScopeCounts`
The developers' view of every ticket pool of a project: the tickets whose fix no one holds, or whose holder is away. Any
developer takes from it. Not a page of its own: it is the tickets page with its scope "Pool" chosen.

**Mine** · تخصني · in code: the scope `mine` (`TicketScope`, `ScopeCounts.mine`), a board card's `mine`
A scope of a list: what is the person's. In a round, the checks in their queue. On the tickets' board, an open ticket
is Mine while it waits for them (it is in their My tasks); **a closed or deferred ticket is Mine when they opened it,
marked its fix ready for retest, gave its retest verdict, or closed or deferred it**; a comment alone does not make it
theirs. Their agent's acts are theirs, and
an agent's owner's are the agent's. Pool holds no closed ticket. The count beside Mine counts the open ones.

**Retest queue** · طابور إعادة الفحص · in code: no table of its own; the `retests` rows of `MyTasks` (`TaskRetest`)
The tickets ready for retest that wait for one tester: those of their own ticket pool, and those assigned to them. Each
tester has their own: the `retests` rows of their "My tasks", in the lane `verdict` when assigned to them and in the lane
`assign` while they wait in their ticket pool.

**Home** · الرئيسية · in code: `Home`, `HomePage`, read at `GET /me/home`
The page a person lands on after signing in, and the logo's: a short report of what
happens around the person. A greeting and the day's line, then what waits for their answer (an invitation, **Stuck**),
then **What's New**, with a line of the five projects the person opened last. It holds no state of its own. Not "the home page" of the tool's address (`root`, which only moves
to it) and not the admin's landing, the admin's projects page (`homeOf`). It holds no lanes: **My projects** is a page of its own.

**What's New** · المستجدّات · in code: `WhatsNew` (`web/src/modules/views/components/WhatsNew.tsx`), its words `home.whatsNew`
Home's part: the bell's own lines (**Notification**) on one timeline, under Today, Yesterday and Earlier this week, each
day folding to two counts, how many unread and how many important. A ticket's lines of one day and one kind join into
one line ("4 comments on BUG-043"), never listed; a status change and a line that waits for the person's act are never
joined. Filters: **Important** (a line that waits for the person's act: a question to them, a mention, an assignment, a
ticket back with them) and one per project that has lines. A line is read when it is opened, on Home and in the bell
alike.
_Avoid_: feed, activity, "what happened around you" · النشاط، ما جرى حولك

**My projects** · مشاريعي · in code: `ProjectsPage` (`web/src/modules/views/pages/ProjectsPage.tsx`), its lines `ProjectLine`
The person's projects as the lines of one list, each with its pulse (the round in view and how far it came, the open
and urgent tickets, what waits for the person there) and the state's switch; an invitation that waits is the first
line. A page of its own and a tab of the person's row of the bar.

**Last project** · آخر مشروع · in code: `last_project` (`MeOut`, `MyProjects`), kept by `PUT /api/me/last-project` (`remember_last_project`)
The project a person opened last, which their next sign-in lands on: Home inside it. Its own write keeps it, sent when a
project's frame opens on another project; the frame's read keeps nothing. A project they are no member of is not kept;
an agent has none.

**Stuck** · متوقف · in code: `StuckRow` (one stuck ticket), Home's part `Stuck`
Home's first part: the person's own **stalls**, their agents' stalls, and for a project's owners the deferrals whose
**return point** came. Seen by the person alone; never another person's stall.
_Avoid_: needs attention (the round's own problems) · يحتاج انتباهاً

**Stall** · توقّف · in code: `stalls.agent_stalls` (an agent's, the one rule Home and the bell read), the bell's line `agent_stalled`
Work in a person's own hands, or their agent's, with no act for its days: one day for an agent, whose session runs or has
ended; the person's own number for themselves, 1 to 30, 7 by default, set in their account. A colleague's
pace is not the tool's to judge: no one sees another person's stall. A silence begins at the
newest act on the ticket, or when the ticket came back reopened, whichever is later, for an agent and for a person alike.
_Avoid_: idle, inactive, stale (a ticket's "no activity", seen by everyone) · خامل

**Pause** · إيقاف مؤقت · button «أوقِف مؤقتاً», and «استأنِف» to resume · in code: `Ticket.paused_at`, the lifecycle rows `pause` and `resume`
A mark the holder of a ticket in progress sets with a reason and where they reached, and clears when they resume. The
status stays "in progress" and the lock stays; the mark only tells. Ready, give back, a question or a new holder
clear it. A paused ticket still stalls, and its Stuck card says why.
_Avoid_: on hold, suspended, a "paused" status · متوقف (Stuck), توقّف (Stall), موقوف، معلّق

**My tasks** · مهامي · in code: `MyTasks`, read by `views/my_tasks.py` at `GET /me/tasks`; each row says why it is the person's (`TaskWhy`) and how it came (`TaskHow`)
Everything whose ball is with one person now, of every kind and in all their projects: the checks and tickets in their
queue, what waits in their pools, their retests, the "unclear" checks returned to them, and for an owner what waits on
the owners. A page for a human, and a line at the start of a session for an agent (the MCP tool `my_tasks`: its owner's tasks in the projects the agent is a member of, the tickets in priority order). It shows every project's work wherever it is opened. The page is a work list in three
tabs, **In progress**, **Next** and **To assign**, one line a task; the server gives each row its **lane**, the act it
asks (answer, fix, verdict, check, assign), and the page draws it as the act expected on the line. «مهامي» is the more
usual plural and reads as work that waits; «أعمالي» reads as work done. A row on it is the act one check, ticket or
release asks of the person; the ticket itself is still never called a task (Ticket's _Avoid_).
_Avoid_: My work, inbox, notifications · صندوق الوارد، الإشعارات، عملي، عندي، أعمالي، مهماتي

**In progress** · جارٍ · in code: `TaskTab` `"in_progress"` (`web/src/lib/myTasks.ts` `tabOf`)
My tasks' first tab, open on arrival: what the person started and has not finished, a ticket in progress in their hands
or a section of their queue where they have a result and checks are left, the last they worked on first (its **last
act**). Not "Stuck": Stuck is what they started and left for days (Home).
_Avoid_: current, active, ongoing · الحالي، النشط، قيد التنفيذ

**Next** · التالي · in code: `TaskTab` `"next"`
My tasks' second tab: the work that waits for the person and that they have not started, by the tool's order (what
others wait on, the priority, the oldest).
_Avoid_: waiting, queue (the queue is the pools' own term) · المنتظر، الطابور

**To assign** · للإسناد · in code: `TaskTab` `"to_assign"`
My tasks' third tab: what waits on the person's decision as an owner, the rows of the lane `assign`, one line a project
that opens its tasks as branches, each assigned in place.
_Avoid_: decisions, pool (the pool holds them; the tab is the owner's act on it) · القرارات، المجمّع

**Last act** · آخر عمل · in code: `last_act_at` (`TaskSection`, `TaskTicket`); a balance's `last_act_at`,
`last_act_check_id` and `done_by_last_act_at` (`RoundProgress`)
When the person last acted on a task themself: a section's newest result of theirs on the checks they hold there, a
ticket's newest timeline event of theirs, its opening aside. A balance keeps its holder's and its part's `done_by`'s;
a row of To assign has none. It orders In progress; not `since`, which is when the task came to them.
_Avoid_: last update, last activity, modified · آخر تحديث، آخر نشاط

**Lane** · العمود · in code: `Lane`, `LaneTicket` (the open ticket's strip), `TaskLane` (My tasks)
On My tasks, the act a row asks, named by the server for each row and drawn as the act expected on its line ("Reply",
"Fix", "Verdict", "Check"); the lane `assign` is the tab To assign. On the tickets' board, a lane is a column of cards
that share a status.

## Verdicts

**Verdict** · الحكم
A decision that ends a stage of a ticket's life. Two kinds: the retest verdict (the tester's) and the product verdict
(the owner's). The readiness verdict is a release's, not a ticket's.

**Retest verdict** · حكم إعادة الفحص · in code: the lifecycle rows `fixed`, `not_fixed`, `done` and `not_done`
(the permission `retest_verdict`), and the close reasons `fixed` and `done`
The tester's evaluation after a retest, never whether it took place: a ticket not retested yet says so by its status,
"awaiting retest". Its values follow the ticket's kind, each with one name in every layer:

| Value | Arabic | Kinds | What it does |
|---|---|---|---|
| **Fixed** | أُصلح | bug | the fix worked; closes the ticket |
| **Not fixed** | لم يُصلح | bug | sends the ticket back to the developer who fixed it |
| **Done** | تم | enhancement, feature | what was asked is there; closes the ticket |
| **Not done** | لم يتم | enhancement, feature | sends the ticket back to the developer who did it |

_Avoid_: verified, passed, failed (a check's results), reopened (what "not fixed" does, not its name) · سليم، نجح،
فشل، أُعيد فتحه

**Return point** · موعد العودة · in code: `Ticket.return_release_id` or `Ticket.return_date`, never both
What a deferral names as when it comes back: a release of the project, or a date. When the release is released or the
date comes, the deferred ticket shows in the project's owners' **Stuck**, to reopen or close; a deferral may name none.
_Avoid_: due date, snooze · تاريخ الاستحقاق

**Product verdict** · حكم المنتج · in code: `CloseReason`, and the status `deferred`
What an owner decides when the ticket needs no fix: intended behaviour, duplicate, won't fix, or deferred.

## Reports

**Reports** · التقارير · in code: `reports/commands`, the routes `/reports/…`, the bar's tab `reports`
The project's five read-only reports, one page each under one tab of the bar: **the project and its quality**, **the
tickets' flow**, **the checks' stability**, **hot spots** and **the team**. Every member reads them. They read what the
tool already records, and nobody logs effort. A **round report** is one round's,
and stays on its own page. The release's card carries a sixth, its coverage.
_Avoid_: dashboard, analytics · لوحة القيادة

**The project and its quality** · المشروع والجودة · in code: `report_quality`
A closed round after a closed round: the results, the tickets it opened, its regressions, and what was found after a
release. A running round is left out; its numbers still move.

**Tickets' flow** · تدفّق التذاكر · in code: `report_flow`
The open tickets by status, how many opened and closed a week, how long a ticket closed "fixed" or "done" stayed open
(median and P90), each status's share of a ticket's time, how often a fix came back, and the oldest open tickets.
A ticket of any kind.

**Found in release** · وُجد في إصدار · in code: `tickets.found_in_release_id`, `found.found_release`
The release a bug opened by hand says it was found in: optional, picked when it opens, never changed after. With it, the ticket is found in that release as one a round's result opened is: it shows on the
release's page and is carried with its open tickets. No ticket gates a readiness verdict.
_Avoid_: affected version, seen in · الإصدار المتأثر

**Found after release** · وُجد بعد الإصدار · in code: `found_after_release`
A bug that reached people: **exact** when it names its release (**found in release**) and opened after that release's
`released_at`; **approximate**, tagged «تقريبي», when it names none, nothing recorded opened it, and it opened after a
release was released, which is then the newest released before it.
_Avoid_: escape, escaped defect, leak · تسرّب

**Found outside the rounds** · خارج الجولات · in code: a bug with an empty `Ticket.opened_by_result_id`; the hot spots' `outside` (`HotSection`)
A bug opened by hand, with no result that opened it: where checks are missing. Found in a release or not.

**Checks' stability** · ثبات الفحوص · in code: `report_stability`, `reports/report_stability`
The checks whose results do not settle, read per check and environment over that environment's **last 5 closed rounds**. The gravest first; each check takes its gravest pattern alone, with a strip of its last results per
environment. With it, the checks' **upkeep** and the checks **no round took**.

**Stability pattern** · نمط الثبات · in code: `StabilityPattern`; stored: `check_patterns`, `CheckPattern`
One of seven, gravest first. Each check's is kept for each window the reports' filters make, written when a round
closes and when a ticket closes "fixed" or leaves that close, since working them out on each read took over a second
for 5,000 unstable checks. "Recorded" is a cell that holds a result; "fail" is the result fail alone.

| Code | Name | Arabic | The rule |
|---|---|---|---|
| `fix_did_not_hold` | A fix that did not hold | إصلاح لم يصمد | the newest recorded is fail, and a ticket of the check, found in this environment or in none, closed "fixed" inside the 5 rounds and before the round of that fail |
| `broke_after_stable` | Broke after being stable | انكسر بعد استقرار | the newest recorded is fail, and the 3 recorded before it are pass |
| `chronic_failure` | Chronic failure | فشل مزمن | the 3 newest recorded are fail |
| `swing` | Swing | تذبذب | pass and fail changed places at least 2 times among the recorded |
| `differs_by_environment` | Differs between environments | يختلف بين البيئات | in one release, one environment's newest is pass and another's is fail |
| `conflict_in_round` | A conflict inside a round | تعارض داخل جولة | in one round and language, two testers recorded pass and fail, and no ticket of the check closed "fixed" between them |
| `unclear_again` | Unclear again | غير واضح مجددًا | "unclear" in 2 of the 5 rounds or more |

**Upkeep** · صيانة الفحوص · in code: `upkeep`
The checks whose text changed most, with the reason recorded most often.

**No round took it** · لم تأخذها جولة · in code: `untaken`
An active check written more than 120 days ago, with no result in any round in the last 120 days.

**Hot spots** · النقاط الساخنة · in code: `report_hot_spots`
The sections by what went wrong in them. Each section's **tickets** (bugs), **failures** (results in the rounds of the
period), **swings** (its checks with any **stability pattern**) and **found outside the rounds**. A ticket of a branch
counts for its section; one in no section counts for none.

**Heat** · الحرارة · in code: `heat`
A section's four measures added up: the one number the hot spots map opens with. A bug found outside the rounds is in
its tickets too, so it weighs twice, and heat equals the sum of the four buttons a reader sees.

**Team report** · تقرير الفريق · in code: `report_team`
Each member's numbers, an agent on its own card under its owner. A project's owners read everyone. Every other member
reads **My performance**: their own and their agents', never a colleague's.
_Avoid_: leaderboard, productivity · الترتيب، الإنتاجية

**My performance** · أدائي · in code: `report_my_performance`
The team report for one person: their numbers, their agents', and the fixes each month.

**Agent's trust** · ثقة الوكيل · in code: `first_time_right_percent` (`TeamCard`)
Of an agent's fixes judged in the period, the share a retest passed at its first verdict. On the agent's card, beside
its fixes that came back "not fixed" and its checks that came back "unclear".

**Report file** · ملف التقرير · in code: `report_file`, the route `/reports/{report}/file`
One report downloaded as an Excel file, with the filters picked: a sheet "Summary" with what was picked and the
report's single numbers, then a sheet for each of its tables. Numbers alone, no chart. Made by the server from the same
read the page shows, so its numbers are the page's.
_Avoid_: export (a project's export is the whole project, to move it to another server) · التصدير

## The code's structure

The server's parts, for a contributor; the UI never names them
([ADR 0008](docs/adr/0008-the-server-is-a-modular-monolith-cut-by-business-decision.md)).

**Module** · الوحدة · in code: a package of `api/app` (`app/identity/`, `app/projects/`, `app/releases/`, `app/checks/`, `app/rounds/`, `app/tickets/`, `app/reports/`, `app/views/`, `app/admin/`, `app/transfer/`); its UI files sit in `web/src/modules/<module>/{pages,components,lib,i18n}/`
A package of `api/app` that owns one business decision and the tables that record it, if any (the read side owns
none). It imports only lower layers, and its `_` names stay inside it. Most modules carry a glossary term's name (projects, releases, checks, rounds,
tickets, reports); four do not, each named for what it owns: **identity**, who a person is and how they sign in (the package's name, never a **Proven person**);
**views**, the pages' reads; **admin**, the admin's pages and the abandoned attachments' sweep; **transfer**, a
project's export and import (never an **Owner grant**'s transfer).
_Avoid_: naming a section (Section); a Python file · القسم

**Infrastructure** · البنية التحتية · in code: the package `app/infrastructure/`
The lowest layer: the mechanisms every module uses, with no business decision, such as the database session, the bell's
writer, the security log's writer, the permissions, the signal, and the assembled tables (`assembly.py`, sealed by `app/composition.py`).
_Avoid_: platform (Environment) · المنصة

**Composition root** · جذر التركيب · in code: `app/composition.py`
The one place that hands every module's shares to their assembled tables, seals them, and lists the signal's handlers.
The server, the CLI and the tests import it before any other file of `app`.

**Assembled table** · الجدول المُجمَّع · in code: `Assembled` in `app/infrastructure/assembly.py`
A shared table (the permissions, the command names and texts, the refusal codes and their labelled parameters) built
from infrastructure's own rows and each
module's share, and read only once the composition root sealed it. A key written twice stops the server at its start.

**Share** · الشريحة · in code: `app/<module>/permissions.py` and `copy.py`; `web/src/modules/<module>/i18n/`
The rows one module hands to an assembled table; in the UI, the copy one module adds to the catalog.
_Avoid_: part (a round's Part) · الجزء

**Workflow** · سير العمل · in code: `api/app/workflows/`, one file an act (`members.py`, `record_result.py`…), with its `routes.py`, `tools.py`, `permissions.py` and `copy.py`
A command that needs several modules to agree, or whose answer reads a higher module. It sits above every module and
calls them downward, in one transaction. It coordinates and holds no rule: each refusal and each decision stays with
its owner.
_Avoid_: flow (Tickets' flow) · التدفّق

**Signal** · التبليغ · in code: the dispatcher in `app/infrastructure/signals.py`; `ChecksChanged` in
`app/checks/checks.py`
An in-process call a lower module publishes so a higher one reacts in the same transaction. Its handlers are listed in
one place, the last part of `app/composition.py`.
_Avoid_: event (Timeline, Check log, the security log's event) · الحدث

**Large project** · المشروع الكبير · in code: `api/tests/performance/large_project.py` builds it; `KEPT` (`api/tests/performance/kept.py`), the template `relayqa_kept_large` on `test-db`; "the kept project" in the code's comments
A test project at the size the tool is built for, kept on `test-db` between runs: level 2 of the performance measure, the
budget, measures each read and act on it. Its size and its targets are in `.claude/rules/testing.md` § 9.
