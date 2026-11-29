"""Tickets’ refusal codes, command names and text in both languages.

The composition root hands these rows to the assembled tables before sealing them.
"""

ERROR_CATALOG: dict[str, tuple[int, str, str]] = {
    "TICKET_ASSIGNEE_REQUIRED": (422, "Name the developer it is assigned to", "حدّد المطوّر الذي تُسنَد إليه"),
    "ASSIGNEE_NOT_A_DEVELOPER": (403, "A ticket is assigned to a member with the developer role",
                                      "تُسنَد التذكرة لعضو له دور مطوّر"),
    "TICKET_NOT_YOURS": (403, "Only the ticket's holder gives it back", "لا يُرجع التذكرة إلا من يحملها"),
    "MENTION_IS_AN_AGENT": (403, "An agent is never mentioned: mention its owner", "لا يُشار إلى وكيل: أشِر إلى مالكه"),
    "TICKET_ALREADY_YOURS": (409, "This ticket is already in your queue", "هذه التذكرة في طابورك أصلاً"),
    "TICKET_ALREADY_STARTED": (409, "This ticket is in progress already", "هذه التذكرة قيد العمل أصلاً"),
    "VERDICT_BY_THE_FIXER": (403, "The person who fixed this ticket does not judge it. An owner assigns another tester",
                             "من أصلح هذه التذكرة لا يحكم عليها. يسند المالك فاحصًا آخر"),
    "ASSIGNEE_IS_THE_FIXER": (403, "This person marked the ticket ready, so they cannot judge it. Assign another tester",
                              "هذا الشخص وضع التذكرة «جاهز» فلا يحكم عليها. أسندها لفاحص آخر"),
    "FIXER_SETTING_NEEDS_TWO_PEOPLE": (409, "This setting needs at least two people in the project",
                                       "يحتاج هذا الإعداد إلى شخصين على الأقل في المشروع"),
    "RESULT_BLOCKED_TICKET_CLOSED": (422, "{code} is no longer open",
                                     "{code} لم تعد مفتوحة"),
    "TICKET_NOT_FOUND": (404, "{code} does not exist",
                             "{code} غير موجودة"),
    "TICKET_ACTION_NOT_ALLOWED": (409, "Cannot \"{action}\" in status \"{status}\"",
                                      "لا يمكن «{action}» في حالة «{status}»"),
    "TICKET_ACTION_KIND": (409, "\"{action}\" does not apply to kind \"{kind}\"",
                               "«{action}» لا يناسب {kind}"),
    "TICKET_ACTION_UNKNOWN": (422, "Unknown action \"{action}\"",
                                  "الفعل «{action}» غير معروف"),
    "TICKET_BODY_REQUIRED": (422, "Write a text for this action",
                                 "اكتب نصّاً لهذا الفعل"),
    "TICKET_SEVERITY_REQUIRED": (422, "Choose the severity", "اختر الخطورة"),
    "RETURN_POINT_TWO": (422, "Name a release or a date, not both", "سمِّ إصداراً أو تاريخاً، لا الاثنين"),
    "RETURN_RELEASE_NOT_OPEN": (422, "That release is not open", "هذا الإصدار ليس مفتوحاً"),
    "RETURN_DATE_PAST": (422, "Pick a day after today", "اختر يوماً بعد اليوم"),
    "TICKET_STEPS_TO_REPRODUCE_REQUIRED": (422, "A bug needs its steps to reproduce",
                                               "الخلل يحتاج خطوات إعادة الإنتاج"),
    "TICKET_STEPS_TO_REPRODUCE_BUG_ONLY": (422, "Steps to reproduce are a bug's; kind \"{kind}\" has none",
                                               "خطوات إعادة الإنتاج للخلل وحده؛ النوع «{kind}» لا يحملها"),
    "TICKET_FOUND_IN_RELEASE_BUG_ONLY": (422, "\"Found in release\" is a bug's; kind \"{kind}\" has none",
                                         "«وُجد في إصدار» للخلل وحده؛ النوع «{kind}» لا يحمله"),
    "TICKET_COMMIT_REQUIRED": (422, "\"Ready for retest\" needs the commit that holds the fix",
                                   "«جاهز لإعادة الفحص» يحتاج الـcommit الذي يحمل الإصلاح"),
    "TICKET_REACHED_REQUIRED": (422, "Say where you reached", "اكتب أين وصلت"),
    "AGENT_AT_WORK": (409, "{name} is working on this ticket: pause it first",
                      "{name} يعمل على هذه التذكرة: أوقِفها مؤقتاً أولاً"),
    "HOLDER_AT_WORK": (409, "You are working on this ticket: pause it with its reason first",
                       "أنت تعمل على هذه التذكرة: أوقِفها مؤقتاً مع سببها أولاً"),
    "AGENT_TEXT_REQUIRED": (422, "Write what you understood and your plan when you start, and what you did when you mark it ready",
                            "اكتب عند البدء ما فهمته وخطتك، وعند الجاهزية ما فعلته"),
    "AGENT_NOT_STARTED": (409, "Start the ticket first, with what you understood and your plan",
                          "ابدأ التذكرة أولاً، بما فهمته وخطتك"),
    "TICKET_UNREAD_EVENTS": (409, "Read the ticket first: {n} new since your last read",
                             "اقرأ التذكرة أولاً: {n} جديد منذ آخر قراءة لك"),
    "TICKET_ALREADY_PAUSED": (409, "The ticket is paused already", "التذكرة في إيقاف مؤقت أصلاً"),
    "TICKET_NOT_PAUSED": (409, "The ticket is not paused", "التذكرة ليست في إيقاف مؤقت"),
    "TICKET_BUILD_REQUIRED": (422, "Name the build you checked it on", "اذكر البناء الذي فحصتها عليه"),
    "CLOSE_REASON_REQUIRED": (422, "Choose a close reason",
                                   "اختر سبب الإغلاق"),
    "CLOSE_REASON_UNKNOWN": (422, "Unknown close reason \"{reason}\"",
                                  "سبب الإغلاق «{reason}» غير معروف"),
    "CLOSE_REASON_KIND": (422, "\"{reason}\" does not apply to kind \"{kind}\"",
                               "«{reason}» لا يناسب {kind}"),
    "DUPLICATE_OF_REQUIRED": (422, "\"Duplicate\" needs the original ticket's number",
                                   "«مكررة» تحتاج رقم التذكرة الأصلية"),
    "DUPLICATE_OF_SELF": (422, "A ticket cannot be a duplicate of itself",
                               "التذكرة لا تكون مكررة عن نفسها"),
    "TICKET_NODE_WITH_CHECK": (422, "The section comes from check {check_code}; do not set it as well",
                                  "الباب يُؤخذ من الفحص {check_code}؛ لا تحدّده معه"),
}

LABELLED_PARAMS: dict[str, dict[str, str]] = {
    "TICKET_ACTION_NOT_ALLOWED": {"action": "actions", "status": "ticket_statuses"},
    "TICKET_ACTION_KIND": {"action": "actions", "kind": "ticket_kinds"},
    "TICKET_STEPS_TO_REPRODUCE_BUG_ONLY": {"kind": "ticket_kinds"},
    "TICKET_FOUND_IN_RELEASE_BUG_ONLY": {"kind": "ticket_kinds"},
    "CLOSE_REASON_KIND": {"reason": "close_reasons", "kind": "ticket_kinds"},
}

# The name of each ticket action in each language, one for each wire row of `transitions.TRANSITIONS`. They show in rejection
# texts only.
ACTION_NAMES: dict[str, dict[str, str]] = {
    "comment": {"en": "comment", "ar": "تعليق"},
    "request_info": {"en": "request info", "ar": "طلب معلومة"},
    "start_fix": {"en": "start work", "ar": "بدء العمل"},
    "ready_for_retest": {"en": "ready for retest", "ar": "جاهز لإعادة الفحص"},
    "pause": {"en": "pause", "ar": "أوقِف مؤقتاً"},
    "resume": {"en": "resume", "ar": "استأنِف"},
    "close": {"en": "close", "ar": "الإغلاق"},
    "reopen": {"en": "reopen", "ar": "إعادة الفتح"},
    "defer": {"en": "defer", "ar": "التأجيل"},
    "set_severity": {"en": "set severity", "ar": "تحديد الخطورة"},
    "set_priority": {"en": "set priority", "ar": "تحديد الأولوية"},
    "assign": {"en": "assign a ticket", "ar": "إسناد تذكرة"},
    "take": {"en": "take a ticket", "ar": "أخذ تذكرة"},
    "give_back": {"en": "give back a ticket", "ar": "إرجاع تذكرة"},
    "fixed": {"en": "fixed", "ar": "أُصلح"},
    "not_fixed": {"en": "not fixed", "ar": "لم يُصلح"},
    "done": {"en": "done", "ar": "تم"},
    "not_done": {"en": "not done", "ar": "لم يتم"},
}

COMMAND_NAMES: dict[str, dict[str, str]] = {
    "tell_agent_stalls": {"en": "tell the owners of their agents' stalls", "ar": "إبلاغ المالكين بتوقّف وكلائهم"},
    "set_fixer_does_not_judge": {"en": "change who judges a fix", "ar": "تغيير من يحكم على الإصلاح"},
    "ticket_page": {"en": "read a ticket", "ar": "عرض التذكرة"},
    "follow_ticket": {"en": "follow a ticket", "ar": "متابعته للتذكرة"},
    "unfollow_ticket": {"en": "unfollow a ticket", "ar": "إلغاء متابعته للتذكرة"},
    "ticket_read": {"en": "read a ticket as its agent", "ar": "قراءة التذكرة بوصفك وكيلها"},
    "ticket_list": {"en": "list the tickets", "ar": "عرض التذاكر"},
    "board": {"en": "read the tickets' board", "ar": "عرض لوحة التذاكر"},
    "closed_tickets": {"en": "list the closed tickets", "ar": "عرض التذاكر المغلقة"},
    "create_ticket": {"en": "open a ticket", "ar": "فتح تذكرة"},
    "act_on_ticket": {"en": "act on a ticket", "ar": "تنفيذ فعل على تذكرة"},
    "ready_for_retest": {"en": "declare a ticket ready for retest", "ar": "إعلان أن التذكرة جاهزة لإعادة الفحص"},
    "retest_verdict": {"en": "give a retest verdict", "ar": "إعطاء حكم إعادة الفحص"},
}

# The server's own texts of tickets. "TICKET_TITLE_STEP", "TICKET_TITLE_STEPS", "TICKET_SEEN_AT_STEP", the "STEP_LIST_…"
# joiners and the "TICKET_REPRODUCE_…" texts are written into project data in the language of whoever acted, once, and
# kept as written.
TEXTS: dict[str, dict[str, str]] = {
    "TICKET_TITLE_STEP": {"en": "step {step_no}", "ar": "الخطوة {step_no}"},
    "TICKET_TITLE_STEPS": {"en": "steps {steps}", "ar": "الخطوات {steps}"},
    "TICKET_SEEN_AT_STEP": {"en": "Step {step_no}: {note}", "ar": "الخطوة {step_no}: {note}"},
    # How a list of step numbers is joined: "3, 5 and 7"; Arabic joins each with its "and".
    "STEP_LIST_JOIN": {"en": ", ", "ar": " و"},
    "STEP_LIST_LAST": {"en": " and ", "ar": " و"},
    # A pause writes where the holder reached into its event, in the language of whoever paused.
    "pause_reached": {"en": "Where it reached: {text}", "ar": "أين وصل: {text}"},
    # A bug from a check writes its steps to reproduce once, in the language of whoever acted.
    "TICKET_REPRODUCE_EXPECTED": {"en": "Expected: {expected}", "ar": "المتوقع: {expected}"},
    "TICKET_REPRODUCE_SEEN": {"en": "Seen: {seen}", "ar": "ما ظهر: {seen}"},
}
