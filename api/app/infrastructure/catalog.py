"""The allowed values of the lookup tables, with their Arabic and English names.

This is their only source, and each migration seeds a frozen copy of the lookup tables. A new value is one line here plus
a migration that inserts it, with no change to any other table. The ticket lifecycle table is not here: it is tickets'
(`tickets/transitions.py`).
"""
import json
from pathlib import Path

# The check types: (code, name, English name, order). Their names are exactly what list 1's checks were written with.
CHECK_TYPES = [
    ("display", "عرض", "Display", 1),
    ("required", "إلزامي", "Required", 2),
    ("input", "إدخال", "Input", 3),
    ("boundary", "حدود", "Boundary", 4),
    ("calculation", "حساب", "Calculation", 5),
    ("behavior", "سلوك", "Behavior", 6),
    ("effect", "أثر", "Effect", 7),
    ("protection", "حماية", "Protection", 8),
    ("permission", "صلاحية", "Permission", 9),
    ("language", "لغة", "Language", 10),
    ("exploratory", "استكشاف", "Exploratory", 11),
    ("scenario", "سيناريو", "Scenario", 12),
]

# The colours a lookup value may carry; the UI maps each to its tone (`web/src/lib/tone.ts`). Every colour in the tables
# below is one of these.
TONES = ("green", "red", "amber", "blue", "olive", "grey")

# A check's results: (code, name, English name, colour, order). "Not checked" is not a value: it is the absence of a
# result.
RESULT_VALUES = [
    ("pass", "نجح", "Pass", "green", 1),
    ("fail", "فشل", "Fail", "red", 2),
    ("note", "ملاحظة", "Note", "amber", 3),
    ("na", "لا ينطبق", "N/A", "grey", 4),
    ("unclear", "غير واضح", "Unclear", "blue", 5),
    # Blocked: the whole check could not be checked, and why. Never a step's result.
    ("blocked", "محجوب", "Blocked", "olive", 6),
]

# The severity levels: (code, name, English name, colour, order).
SEVERITIES = [
    ("blocker", "يوقف العمل", "Blocker", "red", 1),
    ("major", "مهم", "Major", "amber", 2),
    ("minor", "شكلي", "Minor", "grey", 3),
]

# The results that take a severity, and the severities a note takes (a note is
# never "blocker"; a pass, "not applicable", "unclear" and "blocked" name none).
SEVERITY_RESULTS = ("fail", "note")
NOTE_SEVERITIES = ("major", "minor")

# How bad each result is. A scenario's overall result is never better than its worst step. "Not applicable" is outside
# the rank: it does not count.
RESULT_RANK = {"pass": 0, "note": 1, "unclear": 2, "fail": 3}

# Which counting row is a check's outcome in a round when its product languages differ: the first found here. A
# failure anywhere is the check's; "pass" and "not applicable" come last, and need every language.
OUTCOME_ORDER = ("fail", "blocked", "unclear", "note", "pass", "na")

# The ticket kinds: (code, name, English name, code prefix, colour, order). The kind is fixed after creation, and each
# kind has its own numbering by its prefix (BUG-001 · ENH-001 · FEA-001).
TICKET_KINDS = [
    ("bug", "خلل", "Bug", "BUG", "red", 1),
    ("enhancement", "تحسين", "Enhancement", "ENH", "blue", 2),
    ("feature", "ميزة", "Feature", "FEA", "olive", 3),
]

# The ticket priorities: (code, name, English name, colour, order). They say "when we work on it", not "how bad the harm
# is" (that is severity). A ticket is born with the one its severity gives (`tickets/transitions.py`, `PRIORITY_AT_OPENING`); the owner alone
# changes it.
PRIORITIES = [
    ("urgent", "عاجل", "Urgent", "red", 1),
    ("soon", "قريب", "Soon", "amber", 2),
    ("later", "لاحقاً", "Later", "grey", 3),
]

# The reasons for the change of a check's text: (code, name, English name, order). A fixed list, so rewrites can be
# counted by why; "other" needs the note that says why.
CHANGE_REASONS = [
    ("unclear", "غير واضح للمختبِر", "Unclear to the tester", 1),
    ("wrong_steps", "خطوات خاطئة", "Wrong steps", 2),
    ("screen_changed", "الشاشة تغيّرت", "The screen changed", 3),
    ("wording", "تصحيح صياغة", "Wording fix", 4),
    ("wrong_type", "تصحيح نوع الفحص", "Wrong check type", 5),
    ("other", "أخرى", "Other", 6),
]

# The close reasons: (code, name, English name, colour, order, the kinds that accept it). A fixed list instead of free
# text, so we can count "how many were really fixed". "Deferred" is not here: it is a status, not a close reason, since
# a deferred ticket is not finished.
CLOSE_REASONS = [
    ("fixed", "أُصلح", "Fixed", "green", 1, "bug"),
    ("done", "تم", "Done", "green", 1, "enhancement,feature"),
    ("by_design", "سلوك مقصود", "By design", "grey", 2, "bug"),
    ("cannot_reproduce", "لا يتكرر", "Cannot reproduce", "grey", 3, "bug"),
    ("duplicate", "مكررة", "Duplicate", "grey", 4, "bug,enhancement,feature"),
    ("wont_do", "لن يُنفَّذ", "Won't do", "grey", 5, "enhancement,feature"),
    ("wrong_kind", "نوع خاطئ", "Wrong kind", "grey", 6, "bug,enhancement,feature"),
]

# The ticket statuses: (code, name, English name, colour, open?, order). Whose turn it is is a person's, read by
# `tickets/ball.py`.
TICKET_STATUSES = [
    ("new", "جديدة", "New", "grey", True, 1),
    ("needs_info", "بحاجة لمعلومة منك", "Needs your info", "blue", True, 2),
    ("in_progress", "قيد العمل", "In progress", "amber", True, 3),
    ("awaiting_retest", "بانتظار إعادة فحصك", "Awaiting your retest", "olive", True, 4),
    ("closed", "مغلقة", "Closed", "green", False, 5),
    ("reopened", "أُعيد فتحها", "Reopened", "red", True, 6),
    ("deferred", "مؤجَّلة", "Deferred", "grey", False, 7),
]

# The roles a membership may hold: (code, name, English name). A set, not a ladder: the owner role does not include
# the tester's or the developer's acts. The people themselves are data, never listed here.
ROLES = [
    ("owner", "مالك", "Owner"),
    ("tester", "فاحص", "Tester"),
    ("developer", "مطوّر", "Developer"),
]
ROLE_CODES = tuple(code for code, _, _ in ROLES)
# The owner role, which an invitation never carries and an agent never holds: it is granted by an
# owner grant, on acceptance.
OWNER_ROLE = "owner"
# The tester role, which holds a retest and a question for the ball.
TESTER_ROLE = "tester"
# The developer role, which holds a ticket's fix.
DEVELOPER_ROLE = "developer"
# The roles an agent may hold: the tester's and the developer's alone.
AGENT_ROLE_CODES = tuple(code for code in ROLE_CODES if code != OWNER_ROLE)

# The relations a person may have to the thing a command acts on: (code, name, English name). A row of the
# permissions table may admit a relation beside its roles ("an owner, or the round's starter"); the engine proves it
# (`rounds/parts.py` and `tickets/ball.py`), and a refusal names it.
RELATIONS = [
    ("round_starter", "بادئ الجولة", "the round's starter"),
    ("their_pool_owner", "صاحب مجمّع له عنصر في طابوره", "the owner of a pool with work in their queue"),
    ("ticket_pool_owner", "صاحب مجمّع التذكرة", "the owner of the ticket's pool"),
]

# The security log's event types: (code, name, English name). The one list: `record` refuses a type that is not here, and
# the log shows each type by its name. The types after "email_changed" are recorded by the identity tickets that follow
# (05, 06, 08, 09); they are listed now so a later ticket adds a call of `record` and no line here.
SECURITY_EVENT_TYPES = [
    ("sign_in", "تسجيل دخول", "Signed in"),
    ("sign_in_failed", "محاولة دخول فاشلة", "Failed sign-in"),
    ("sign_in_locked", "محاولة دخول على حساب مقفل", "Sign-in on a locked account"),
    ("sign_out", "تسجيل خروج", "Signed out"),
    ("password_changed", "تغيير كلمة المرور", "Password changed"),
    ("email_changed", "تغيير البريد", "Email changed"),
    ("email_change_asked", "طلب تغيير البريد", "Email change asked"),
    ("email_change_cancelled", "إلغاء تغيير البريد", "Email change cancelled"),
    ("token_issued", "إصدار رمز وكيل", "Agent token issued"),
    ("token_revoked", "إلغاء رمز وكيل", "Agent token revoked"),
    ("token_refused", "رفض رمز وكيل", "Agent token refused"),
    ("agent_retired", "تقاعد وكيل", "Agent retired"),
    ("member_added", "إضافة عضو", "Member added"),
    ("member_removed", "إزالة عضو", "Member removed"),
    ("roles_changed", "تغيير الأدوار", "Roles changed"),
    ("owner_granted", "منح الملكية", "Owner grant offered"),
    ("owner_accepted", "قبول منح الملكية", "Owner grant accepted"),
    ("owner_declined", "رفض منح الملكية", "Owner grant declined"),
    ("owner_grant_cancelled", "إلغاء منح الملكية", "Owner grant cancelled"),
    ("invitation_no_account", "دعوة لبريد بلا حساب", "Invitation to an email with no account"),
    ("invitation_emailed", "دعوة أُرسلت بالبريد", "Invitation sent by email"),
    ("account_suspended", "إيقاف حساب", "Account suspended"),
    ("account_reactivated", "إعادة تفعيل حساب", "Account reactivated"),
    ("removed_from_all_projects", "إزالة من كل المشاريع", "Removed from all projects"),
    ("reset_link_asked", "طلب رابط استعادة", "Reset link asked"),
    ("reset_link_given", "تسليم رابط استعادة", "Reset link given"),
    ("owner_named", "تعيين مالك", "Owner named"),
    ("admin_recovered", "استعادة مدير الأداة", "Admin recovered"),
    ("member_left", "مغادرة عضو", "Member left"),
    ("owner_transferred", "نقل الملكية", "Ownership transferred"),
    ("sign_up_link_made", "إنشاء رابط تسجيل", "Sign-up link made"),
    ("sign_up_link_cancelled", "إلغاء رابط تسجيل", "Sign-up link cancelled"),
    ("sign_up_link_used", "حساب من رابط تسجيل", "Account made from a sign-up link"),
    ("attachments_removed", "حذف مرفقات متروكة", "Abandoned attachments removed"),
    ("mail_server_saved", "حفظ خادم البريد", "Mail server saved"),
    ("email_turned_on", "تشغيل البريد", "Email turned on"),
    ("email_turned_off", "إيقاف البريد", "Email turned off"),
]
# The pools' lines: each carries its facts as JSON in `detail` (`rounds/parts.py`, `tickets/work_lines.py` and `projects/memberships.py`),
# and the bell's read answers them typed (`shapes.NotificationFacts`).
POOL_LINE_KINDS = ("parts_assigned", "checks_joined", "ticket_assigned", "parts_given_back", "ticket_given_back", "taken_while_away",
                   "set_away", "ticket_in_your_pool", "ticket_back", "work_returned", "ticket_paused",
                   "ticket_resumed", "drafts_written", "retests_to_assign")
# The tickets' lines: a comment, a reply to the person's question, a ticket ready for
# retest, a close; to the ticket's opener, holder and followers, never to who acted (`ticket_lines`). "mentioned" tells
# a member a comment mentioned, "asked_you" each one a question asks: its holder and the members it mentions.
TICKET_LINE_KINDS = ("ticket_comment", "ticket_reply", "ticket_ready", "ticket_closed", "mentioned", "asked_you")
# The kinds whose `subject_id` is a ticket: the tickets' lines, and the pools' lines about one ticket (enhancement-fixes-r2
# 09); the bell reads its title and urgency, and a line opens it.
TICKET_SUBJECT_KINDS = TICKET_LINE_KINDS + ("ticket_assigned", "ticket_given_back", "ticket_paused", "ticket_resumed",
                                            "ticket_in_your_pool", "ticket_back")
# The notification kinds: what a line tells a person. "invitation" and "owner_grant" ask an answer.
# The admin's acts reach a project's owners as "account_suspended" (the membership stays), "account_suspended_removed" and
# "account_removed" (a suspended account removed later); "reset_link_asked" reaches the admin.
NOTIFICATION_KINDS = ("invitation", "invitation_accepted", "invitation_declined", "owner_grant",
                      "owner_grant_accepted", "owner_grant_declined", "roles_changed", "account_suspended",
                      "account_suspended_removed", "account_removed", "reset_link_asked") + POOL_LINE_KINDS + TICKET_LINE_KINDS + (
    # the tool's own line: an agent's taken ticket with no act of its own for a day, to its owner alone
    "agent_stalled",)
# The kinds whose `detail` is roles, as role codes joined by commas: the roles offered, accepted, declined, held after a
# change, or held when the admin acted on the account.
ROLE_LINE_KINDS = ("invitation", "invitation_accepted", "invitation_declined", "roles_changed", "account_suspended",
                   "account_suspended_removed", "account_removed")
# What a notification and the security log carry in `detail` when an owner grant is a transfer.
TRANSFER_DETAIL = "transfer"
# What a ticket's assignment is of, as the line "ticket_assigned" tells it (`work_lines`).
ASSIGNED_WHATS = ("fix", "question", "retest")
# Why work came back, as the lines "ticket_back" (a verdict or a reopening) and "work_returned" (a member left or lost
# a role) tell it (`work_lines`).
CAME_BACK_WHYS = ("not_fixed", "not_done", "reopened", "left", "lost_role")
# An invitation lives this long; a sign-up link lives as long.
INVITATION_DAYS = 7
# A reset request waits this long for the admin, and a reset link works this long.
RESET_HOURS = 24
# The product's name, in the two parts the UI draws in two tones, what a new agent token starts with, and the tool
# version: the UI's file, which the image copies to the same path beside the server (`Dockerfile`). The name in a
# message's head, the From line, the API's title and the CLI's help; the version in the health check and the API's
# description.
_NAME = json.loads((Path(__file__).resolve().parents[3] / "web" / "src" / "lib" / "product.json")
                   .read_text(encoding="utf-8"))
TOOL_NAME_FIRST, TOOL_NAME_SECOND = _NAME["first"], _NAME["second"]
TOOL_NAME = TOOL_NAME_FIRST + TOOL_NAME_SECOND
AGENT_TOKEN_START = _NAME["tokenStart"]
TOOL_VERSION = _NAME["version"]
MAIL_DEFAULT_PORT = 587
# The most rows a notifications message lists; the rest is one line, "And 12 more in the tool".
LINES_A_MESSAGE = 50
# The most lines of one notifications message read at a try, newest first; the rest are counted, never read.
LINES_READ = 200
# The most notifications messages one run writes: as many as a run sends (MESSAGES_A_SCAN); the next run writes the rest.
NOTIFICATION_MESSAGES_A_SCAN = 50
# The lines that wait for the reader's act whatever the ticket's state; a question that waits for their reply does
# too (`NotificationOut.important`).
ACT_LINE_KINDS = ("mentioned", "ticket_assigned", "ticket_back")
# A message is tried this many times.
MESSAGE_TRIES = 3
MESSAGE_SCAN_SECONDS = 60
# The events of a failed sign-in: the limit of failed sign-ins by address counts them, and the model's partial index
# holds them alone. The baseline's SQL writes the two strings out.
SIGN_IN_FAILURE_TYPES = ("sign_in_failed", "sign_in_locked")
# What "My sign-ins" shows: the events of one person's own sign-in attempts.
SIGN_IN_EVENT_TYPES = ("sign_in", *SIGN_IN_FAILURE_TYPES)
# The security log keeps a row this many days, then the retention deletes it.
SECURITY_LOG_DAYS = 90

CHECK_KINDS = ("field", "scenario")
# The timeline events that mean "reopened": by hand, or by a negative retest verdict.
REOPEN_EVENTS = ("reopen", "not_fixed", "not_done")
# An open ticket with no event for this many days has "no activity". MONITOR_WINDOW_DAYS is the "last 30 days" window.
STALE_DAYS = 7
# An agent's taken ticket with no act of its own for a day is stalled: its session runs or has ended, so no one
# sets this.
AGENT_STALL_DAYS = 1
# How often the server looks for an agent's new stall to tell its owner: a line comes at most this late.
STALL_SCAN_SECONDS = 15 * 60
# The most tiles one read of a place returns: a page of the map is 8 rows of the columns its pane holds.
TILES_PAGE_MAX = 200
# The tiles the round's page carries of the card open on arrival: any page of up to TILES_PAGE_MAX that holds the
# check it opens at lies inside it.
OPEN_WINDOW = 400
# The checks a section's or branch's page carries of the place open on arrival: about four
# pages of its widest grid, as one read of a place's window (not OPEN_WINDOW).
PLACE_OPEN_WINDOW = 104
# The tiles of its branch an open check's strip holds at a time.
STRIP_WINDOW = 100
MONITOR_WINDOW_DAYS = 30
OPEN_STATUSES = tuple(code for code, _, _, _, is_open, _ in TICKET_STATUSES if is_open)
