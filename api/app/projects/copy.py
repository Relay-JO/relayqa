"""Projects' wording: its refusal codes, its commands' names, the give back's reasons and the invitation mail's words.

The only file of projects that holds Arabic. Each row lives with the module that owns the decision it words (a refusal
is projects' when projects' rule refuses). The composition root hands them to the assembled tables; this file imports
nothing, so it can be read before they are sealed.
"""

# Code -> (HTTP status, English text, Arabic text): two templates filled from params.
ERROR_CATALOG: dict[str, tuple[int, str, str]] = {
    "PROJECT_NOT_FOUND": (404, "Project \"{slug}\" does not exist",
                               "المشروع «{slug}» غير موجود"),
    "PROJECT_EXISTS": (409, "A project with the ID \"{slug}\" already exists",
                            "يوجد مشروع بالمعرّف «{slug}» مسبقاً"),
    "PROJECT_REPO_URL_INVALID": (422, "The repo link starts with https:// and has no spaces",
                                      "رابط المستودع يبدأ بـ https:// وبلا مسافات"),
    "PROJECT_SLUG_INVALID": (422, "Project ID: lowercase English letters, digits and hyphens, {shortest} to {longest} characters",
                                  "معرّف المشروع: أحرف إنجليزية صغيرة وأرقام وشرطة، من {shortest} إلى {longest} حرفاً"),
    "ADMIN_CANNOT_NAME_SELF": (409, "You cannot name yourself: the admin does not enter a project by naming",
                                    "لا تسمّي نفسك: مدير الأداة لا يدخل مشروعاً بالتسمية"),
    "PROJECT_HAS_ACTIVE_OWNER": (409, "This project has an active owner: the admin names one only for a project "
                                      "with none",
                                      "لهذا المشروع مالك نشط: مدير الأداة يسمّي مالكاً لمشروع بلا مالك نشط فقط"),
    "AGENT_HAS_NO_STATE": (403, "An agent is available or away when its owner is: set its owner instead",
                                "الوكيل متاح أو غير متاح حين يكون صاحبه كذلك: غيّر حالة صاحبه بدلاً منه"),
    "INVITATION_LIMIT_REACHED": (429, "{limit} emails with no account were tried in the last hour. Try again in "
                                      "{minutes} minutes",
                                      "جُرّبت {limit} رسائل بريد بلا حساب في الساعة الأخيرة. حاول مرة أخرى بعد "
                                      "{minutes} دقيقة"),
    "INVITATION_EMAIL_LIMIT_REACHED": (429, "{limit} invitations were sent by email in the last hour. Try again in "
                                            "{minutes} minutes, or send a link to copy",
                                            "أُرسلت {limit} دعوة بالبريد في الساعة الأخيرة. حاول مرة أخرى بعد "
                                            "{minutes} دقيقة، أو أرسل رابطاً تنسخه"),
    "INVITATION_INVALID": (410, "This invitation was used, cancelled, or has expired",
                                "هذه الدعوة استُعملت أو أُلغيت أو انتهت مدتها"),
    "INVITATION_NOT_FOUND": (404, "Invitation {invitation_id} does not exist",
                                  "الدعوة {invitation_id} غير موجودة"),
    "INVITATION_PENDING": (409, "This person already has an invitation to this project that waits for an answer",
                                "لهذا الشخص دعوة إلى هذا المشروع تنتظر الجواب"),
    "MEMBER_EXISTS": (409, "This person is already a member of the project",
                           "هذا الشخص عضو في المشروع مسبقاً"),
    "MEMBER_NOT_FOUND": (404, "Person {person_id} is not a member of this project",
                              "الشخص {person_id} ليس عضواً في هذا المشروع"),
    "ROLES_REQUIRED": (422, "Choose at least one role",
                            "اختر دوراً واحداً على الأقل"),
    "ROLE_UNKNOWN": (422, "Unknown role \"{role}\"",
                          "الدور «{role}» غير معروف"),
    "OWNER_ROLE_BY_GRANT": (422, "The owner role is given by an owner grant, which the member accepts: it is not set "
                                 "with the roles",
                                 "دور المالك يُمنح بمنح الملكية التي يقبلها العضو: لا يُحدَّد مع الأدوار"),
    "OWNER_CHANGES_OWN_ROLES": (403, "An owner's roles are changed by that owner alone",
                                     "أدوار المالك لا يغيّرها غيره"),
    "LAST_OWNER": (409, "The project keeps at least one owner: grant the owner role to another member first",
                        "يبقى للمشروع مالك واحد على الأقل: امنح دور المالك لعضو آخر أولاً"),
    "MEMBER_ALREADY_OWNER": (409, "This member is already an owner",
                                  "هذا العضو مالك مسبقاً"),
    "OWNER_GRANT_INVALID": (410, "This owner grant was answered, cancelled or has lapsed, or its granter is no "
                                 "longer an owner",
                                 "منح الملكية هذا أُجيب أو أُلغي أو انقضت مدته، أو لم يعد من منحه مالكاً"),
    "OWNER_GRANT_NOT_FOUND": (404, "Owner grant {grant_id} does not exist",
                                   "منح الملكية {grant_id} غير موجود"),
    "OWNER_GRANT_PENDING": (409, "An owner grant to this member already waits for an answer",
                                 "منح ملكية لهذا العضو ينتظر الجواب مسبقاً"),
    "AGENT_ROLE_ABOVE_OWNER": (403, "An agent holds only roles its owner holds in this project: {roles}",
                                    "الوكيل لا يحمل إلا أدواراً يحملها صاحبه في هذا المشروع: {roles}"),
    "AGENT_CANNOT_BE_OWNER": (403, "An agent never holds the owner role: it holds the tester and developer roles alone",
                                   "الوكيل لا يحمل دور المالك أبداً: يحمل دور الفاحص ودور المطوّر وحدهما"),
    "ENVIRONMENT_NOT_FOUND": (404, "Environment {environment_id} does not exist",
                                   "البيئة {environment_id} غير موجودة"),
    "ENVIRONMENT_NAME_REQUIRED": (422, "An environment needs a name",
                                       "البيئة تحتاج اسماً"),
    "ENVIRONMENT_NAME_TAKEN": (409, "The project already has the environment \"{name}\"",
                                    "في المشروع بيئة باسم \"{name}\""),
    "PRODUCT_LANGUAGE_NOT_FOUND": (404, "Product language {product_language_id} does not exist",
                                        "لغة المنتج {product_language_id} غير موجودة"),
    "PRODUCT_LANGUAGE_NAME_REQUIRED": (422, "A product language needs a name",
                                            "لغة المنتج تحتاج اسماً"),
    "PRODUCT_LANGUAGE_NAME_TAKEN": (409, "The project already has the product language \"{name}\"",
                                         "في المشروع لغة باسم \"{name}\""),
    "PRODUCT_LANGUAGE_IN_USE": (409, "Checks or results use this product language: disable it instead",
                                     "تستعمل هذه اللغة فحوصٌ أو نتائج: عطّلها بدل حذفها"),
    "HELD_BY_ANOTHER": (409, "This is in {name}'s queue while they are available",
                             "هذا في طابور {name} ما دام متاحاً"),
    "ENVIRONMENT_IN_USE": (409, "A round used this environment: stop it instead",
                                "استُعملت هذه البيئة في جولة: أوقفها بدل حذفها"),
}

# Params that carry a value code shown by its name in the request's language: {rejection code: {param: table in
# i18n.LABELS}}.
LABELLED_PARAMS: dict[str, dict[str, str]] = {
    "AGENT_ROLE_ABOVE_OWNER": {"roles": "roles"},
}

# The name of each command in each language: a verb phrase in English, and in Arabic the noun that names it. They show
# in refusals only, so a person reads what they were not allowed to do and not the code of the command.
COMMAND_NAMES: dict[str, dict[str, str]] = {
    "remember_last_project": {"en": "remember the last project", "ar": "حفظ آخر مشروع"},
    "my_agents": {"en": "list my agents", "ar": "عرض وكلائي"},
    "create_agent": {"en": "create an agent", "ar": "إنشاء وكيل"},
    "rename_agent": {"en": "rename an agent", "ar": "تغيير اسم وكيل"},
    "set_agent_drafts": {"en": "set an agent's draft setting", "ar": "تغيير إعداد المسودات لوكيل"},
    "create_token": {"en": "create an agent token", "ar": "إنشاء رمز وكيل"},
    "revoke_token": {"en": "revoke an agent token", "ar": "إلغاء رمز وكيل"},
    "retire_agent": {"en": "retire an agent", "ar": "تقاعد وكيل"},
    "read_invitation": {"en": "read an invitation link", "ar": "عرض رابط دعوة"},
    "accept_invitation": {"en": "accept an invitation", "ar": "قبول دعوة"},
    "decline_invitation": {"en": "decline an invitation", "ar": "رفض دعوة"},
    "my_invitations": {"en": "read my invitations", "ar": "عرض دعواتي"},
    "accept_owner_grant": {"en": "accept an owner grant", "ar": "قبول منح الملكية"},
    "decline_owner_grant": {"en": "decline an owner grant", "ar": "رفض منح الملكية"},
    "invite": {"en": "invite a person", "ar": "دعوة شخص"},
    "invite_by_link": {"en": "make an invitation link", "ar": "إنشاء رابط دعوة"},
    "cancel_invitation": {"en": "cancel an invitation", "ar": "إلغاء دعوة"},
    "pending_invitations": {"en": "list the invitations that wait", "ar": "عرض الدعوات المنتظرة"},
    "grant_owner": {"en": "offer the owner role", "ar": "منح دور المالك"},
    "cancel_owner_grant": {"en": "cancel an owner grant", "ar": "إلغاء منح الملكية"},
    "add_my_agent": {"en": "add my agent to the project", "ar": "إضافة وكيلي إلى المشروع"},
    "remove_my_agent": {"en": "remove an agent from the project", "ar": "إزالة وكيل من المشروع"},
    "set_my_state": {"en": "set your state", "ar": "تغيير حالتك"},
    "update_project": {"en": "change the project's settings", "ar": "تعديل إعدادات المشروع"},
    "delete_environment": {"en": "delete an environment", "ar": "حذف البيئة"},
    "attachment_file": {"en": "read an attachment", "ar": "عرض المرفق"},
    "upload": {"en": "attach a file", "ar": "إرفاق ملف"},
}

# The reasons of a give back the tool writes for a member who leaves or loses the role that held the work,
# written into project data in the language of whoever acted, once, and kept as written.
TEXTS: dict[str, dict[str, str]] = {
    "MEMBER_LEFT": {"en": "Left the project", "ar": "غادر المشروع"},
    "MEMBER_LOST_ROLE": {"en": "Lost the role", "ar": "فقد الدور"},
}

# The words of the invitation mail, by key and language: its subject, its head, what it asks and its button, for an
# address with an account and for one with none, and the line that says why it is sent.
MESSAGE_TEXTS: dict[str, dict[str, str]] = {
    "invite_subject": {"en": "{inviter} invites you to “{project}”", "ar": "{inviter} يدعوك إلى «{project}»"},
    "invite_title": {"en": "An invitation to a project", "ar": "دعوة إلى مشروع"},
    "invite_body_one": {"en": "{inviter} invites you to the project “{project}” as:",
                        "ar": "{inviter} يدعوك إلى مشروع «{project}» بدور:"},
    "invite_body_two": {"en": "{inviter} invites you to the project “{project}” as:",
                        "ar": "{inviter} يدعوك إلى مشروع «{project}» بدورَي:"},
    "invite_after_one": {"en": "Create your account from the link, and you join the project with this role. The link "
                               "works once, and expires in 7 days.",
                         "ar": "أنشئ حسابك من الرابط، فتدخل المشروع بهذا الدور. يعمل الرابط مرة واحدة، وينتهي بعد 7 أيام."},
    "invite_after_two": {"en": "Create your account from the link, and you join the project with these roles. The link "
                               "works once, and expires in 7 days.",
                         "ar": "أنشئ حسابك من الرابط، فتدخل المشروع بهذين الدورين. يعمل الرابط مرة واحدة، وينتهي بعد 7 "
                               "أيام."},
    "invite_button": {"en": "Create your account", "ar": "أنشئ حسابك"},
    "invite_account_after": {"en": "Accept it or decline it in the tool, in My invitations. It expires in 7 days.",
                             "ar": "اقبلها أو ارفضها في الأداة، من «دعواتي». تنتهي بعد 7 أيام."},
    "invite_account_button": {"en": "Open my invitations", "ar": "افتح دعواتي"},
    "invite_why": {"en": "You get this because {inviter} invited this address.",
                   "ar": "تصلك لأن {inviter} دعا هذا العنوان."},
}
