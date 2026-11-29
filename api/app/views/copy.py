"""The read side's refusal codes, command names and text in both languages.

The composition root hands these rows to the assembled tables before sealing them.
"""

ERROR_CATALOG: dict[str, tuple[int, str, str]] = {
    "RELEASES_CARD_INVALID": (422, "The card chosen is \"{card}\": it is \"rel:\" or \"rnd:\" and a number",
                                   "البطاقة المختارة «{card}»: تكون «rel:» أو «rnd:» ثم رقماً"),
}

COMMAND_NAMES: dict[str, dict[str, str]] = {
    "my_tasks": {"en": "read your work", "ar": "عرض أعمالك"},
    "my_sign_ins": {"en": "read my sign-ins", "ar": "عرض عمليات دخولي"},
    "my_projects": {"en": "read my projects", "ar": "عرض مشاريعي"},
    "my_notifications": {"en": "read my notifications", "ar": "عرض تنبيهاتي"},
    "lookups": {"en": "read the lookups", "ar": "عرض القوائم المرجعية"},
    "home": {"en": "read Home", "ar": "عرض الرئيسية"},
    "agent_tasks": {"en": "ask what waits for it", "ar": "سؤال الوكيل عمّا ينتظره"},
    "tile_page": {"en": "read a page of tiles", "ar": "عرض صفحة من المربعات"},
    "tile_card": {"en": "read a tile's card", "ar": "عرض بطاقة المربع"},
    "search": {"en": "search", "ar": "البحث"},
    "round_page": {"en": "read the round's page", "ar": "عرض صفحة الجولة"},
    "release_rounds": {"en": "read a release's rounds", "ar": "عرض جولات الإصدار"},
    "release_page": {"en": "read a release", "ar": "عرض الإصدار"},
    "release_list": {"en": "read the releases", "ar": "عرض الإصدارات"},
    "project_settings": {"en": "read the project's settings", "ar": "عرض إعدادات المشروع"},
    "project_security_log": {"en": "read the project's security log", "ar": "عرض سجل أمان المشروع"},
    "place_closed_tickets": {"en": "read a section's or branch's closed tickets", "ar": "عرض التذاكر المغلقة في باب أو فرع"},
    "place_checks": {"en": "read a place's checks on a section or branch", "ar": "عرض فحوصات مكان في باب أو فرع"},
    "node_page": {"en": "read a section or branch", "ar": "عرض باب أو فرع"},
    "member_list": {"en": "list the members", "ar": "عرض الأعضاء"},
    "library": {"en": "read the library", "ar": "عرض المكتبة"},
    "draft_review": {"en": "review drafts", "ar": "مراجعة مسودات"},
    "counts": {"en": "read a project's counts", "ar": "قراءة أرقام المشروع"},
    "compare": {"en": "compare two rounds", "ar": "مقارنة جولتين"},
    "check_read": {"en": "read a check as an agent", "ar": "قراءة الفحص بوصفك وكيلًا"},
    "check_page": {"en": "read a check", "ar": "عرض الفحص"},
    "check_history": {"en": "read a check's history", "ar": "عرض سجل الفحص"},
    "bootstrap": {"en": "open a project", "ar": "فتح المشروع"},
    "project_list": {"en": "list the projects", "ar": "عرض المشاريع"},
}

TEXTS: dict[str, dict[str, str]] = {
    # The agent's one line at the start of its session, in the language of whoever reads.
    "AGENT_TASKS_NONE": {"en": "Nothing waits for you.", "ar": "لا شيء ينتظرك."},
    "AGENT_TASKS_NO_PROJECT": {"en": "You are a member of no project. Ask your owner to add you on the project's members "
                                     "page.",
                               "ar": "لست عضواً في أي مشروع. اطلب من صاحبك أن يضيفك من صفحة أعضاء المشروع."},
    "AGENT_TASKS_LINE": {"en": "{project}: {checks}, {tickets}, {retests}",
                         "ar": "{project}: {checks}، {tickets}، {retests}"},
}
