"""Identity's wording: its refusal codes with their two texts, its commands' names, its agent names and its mail texts.

The only file of identity that holds Arabic. Each row lives with the module that owns the decision it words (a refusal
is identity's when identity's rule refuses). The composition root hands them to the assembled tables; this file imports
nothing, so it can be read before they are sealed.
"""

# Code -> (HTTP status, English text, Arabic text): two templates filled from params.
ERROR_CATALOG: dict[str, tuple[int, str, str]] = {
    "FIRST_RUN_DONE": (409, "The first run is done: the admin already exists",
                            "انتهى أول تشغيل: مدير الأداة موجود مسبقاً"),
    "SETUP_CODE_INVALID": (403, "The setup code is wrong",
                                "رمز الإعداد غير صحيح"),
    "PASSWORD_TOO_SHORT": (422, "The password is shorter than {minimum} characters",
                                "كلمة المرور أقصر من {minimum} أحرف"),
    "PASSWORD_WRONG": (403, "The current password is wrong",
                            "كلمة المرور الحالية غير صحيحة"),
    "EMAIL_CONFIRMATION_INVALID": (410, "This link no longer works: it was used, cancelled, or it expired after "
                                        "{hours} hours. Change your email again from My account",
                                        "هذا الرابط لم يعد صالحاً: استُعمل أو أُلغي أو انتهى بعد {hours} ساعة. غيّر "
                                        "بريدك مرة أخرى من «حسابي»"),
    "NOTIFY_EVERY_UNKNOWN": (422, "Pick every 15 minutes, 30 minutes, an hour, 6 hours or 12 hours, or off",
                                  "اختر كل 15 دقيقة أو 30 دقيقة أو ساعة أو 6 ساعات أو 12 ساعة، أو الإيقاف"),
    "EMAIL_OFF_LINK_INVALID": (404, "This link turns off no account's notification emails",
                                    "هذا الرابط لا يوقف رسائل تنبيهات أي حساب"),
    "EMAIL_TAKEN": (409, "Another account has this email",
                         "هذا البريد لحساب آخر"),
    "PERSON_NAME_REQUIRED": (422, "Write the name",
                                  "اكتب الاسم"),
    "TIME_ZONE_UNKNOWN": (422, "No time zone is named {time_zone}", "لا منطقة زمنية باسم {time_zone}"),
    "STALL_DAYS_OUT_OF_RANGE": (422, "Write a number from {minimum} to {maximum}",
                                     "اكتب رقماً من {minimum} إلى {maximum}"),
    "SIGN_IN_FAILED": (401, "The email or the password is wrong",
                            "البريد أو كلمة المرور غير صحيحة"),
    "SIGN_IN_LOCKED": (429, "This account is locked for {lock_minutes} minutes after {failures} failed sign-ins. "
                            "Try again in {minutes} minutes",
                            "الحساب مقفل {lock_minutes} دقيقة بعد {failures} محاولات دخول فاشلة. "
                            "حاول مرة أخرى بعد {minutes} دقيقة"),
    "SIGN_IN_ADDRESS_PAUSED": (429, "Too many failed sign-ins from this address. Try again in a minute",
                                    "محاولات دخول فاشلة كثيرة من هذا العنوان. حاول مرة أخرى بعد دقيقة"),
    "AGENT_NOT_FOUND": (404, "Agent {agent_id} does not exist",
                             "الوكيل {agent_id} غير موجود"),
    "AGENT_NOT_YOURS": (403, "Only the agent's owner may do this",
                             "هذا لصاحب الوكيل وحده"),
    "AGENT_CANNOT_CREATE_AGENT": (403, "An agent never creates an agent: only a human does",
                                       "الوكيل لا ينشئ وكيلاً: الإنسان وحده ينشئه"),
    "AGENT_NAME_TAKEN": (409, "You already have an agent named \"{name}\"",
                              "لديك وكيل بالاسم \"{name}\""),
    "AGENT_RETIRED": (409, "{name} is retired: a retired agent takes no act",
                           "{name} متقاعد: الوكيل المتقاعد لا يُعمل عليه شيء"),
    "TOKEN_INVALID": (401, "The agent token is not valid",
                           "رمز الوكيل غير صالح"),
    "ACCOUNT_SUSPENDED": (403, "This account is suspended. Ask the admin",
                               "هذا الحساب موقوف. راجع مدير الأداة"),
    "ACCOUNT_NOT_FOUND": (404, "Person {person_id} has no account",
                               "الشخص {person_id} لا حساب له"),
    "ACCOUNT_ALREADY_SUSPENDED": (409, "This account is already suspended",
                                       "هذا الحساب موقوف مسبقاً"),
    "ACCOUNT_IS_ACTIVE": (409, "This account is active: only a suspended account takes this",
                               "هذا الحساب نشط: هذا للحساب الموقوف وحده"),
    "RESET_LINK_INVALID": (410, "This link no longer works: it was used, or it expired after {hours} hours. Ask the "
                                "admin for a new one",
                                "هذا الرابط لم يعد صالحاً: استُعمل أو انتهى بعد {hours} ساعة. اطلب رابطاً جديداً من "
                                "مدير الأداة"),
    "SIGN_UP_CLOSED": (403, "Sign-up is closed: ask a project owner for an invitation link, or the admin for a "
                            "sign-up link",
                            "التسجيل مغلق: اطلب رابط دعوة من مالك مشروع، أو رابط تسجيل من مدير الأداة"),
    "TOOL_ADDRESS_INVALID": (422, "The tool's address starts with https:// or http://",
                                  "عنوان الأداة يبدأ بـ https:// أو http://"),
    "MAIL_HOST_REQUIRED": (422, "Write the mail server's host", "اكتب عنوان خادم البريد"),
    "MAIL_SERVER_NOT_SET": (409, "Save the mail server first", "احفظ إعدادات خادم البريد أولاً"),
    "SIGN_UP_LINK_INVALID": (410, "This sign-up link was used, cancelled, or has expired. Ask the admin for a new one",
                                  "رابط التسجيل هذا استُعمل أو أُلغي أو انتهت مدته. اطلب رابطاً جديداً من مدير الأداة"),
    "SIGN_UP_LINK_NOT_FOUND": (404, "Sign-up link {sign_up_link_id} does not exist",
                                    "رابط التسجيل {sign_up_link_id} غير موجود"),
    "NO_SUCH_ACCOUNT": (404, "No account has the email {email}: send the person an invitation link instead",
                             "لا حساب بالبريد {email}: أرسل للشخص رابط دعوة بدلاً من ذلك"),
}

# The name of each command in each language: a verb phrase in English, and in Arabic the noun that names it. They show
# in refusals only, so a person reads what they were not allowed to do and not the code of the command.
COMMAND_NAMES: dict[str, dict[str, str]] = {
    "first_run_state": {"en": "read the first run's state", "ar": "قراءة حالة أول تشغيل"},
    "make_setup_code": {"en": "make the setup code", "ar": "إنشاء رمز الإعداد"},
    "sign_out": {"en": "sign out", "ar": "تسجيل الخروج"},
    "confirm_email": {"en": "confirm a new email", "ar": "تأكيد بريد جديد"},
    "turn_notifications_email": {"en": "turn notification emails off or on", "ar": "إيقاف رسائل التنبيهات أو تشغيلها"},
    "change_password": {"en": "change the password", "ar": "تغيير كلمة المرور"},
    "delete_ended_sessions": {"en": "delete the ended and expired sessions", "ar": "حذف الجلسات المنتهية"},
    "delete_old_failures": {"en": "delete the failed messages kept 7 days", "ar": "حذف الرسائل الفاشلة بعد 7 أيام"},
    "message_health": {"en": "count the waiting and failed messages", "ar": "عدّ الرسائل المنتظرة والفاشلة"},
    "ask_reset_link": {"en": "ask for a reset link", "ar": "طلب رابط استعادة"},
    "read_reset_link": {"en": "read a reset link", "ar": "عرض رابط استعادة"},
    "read_sign_up_link": {"en": "read a sign-up link", "ar": "عرض رابط تسجيل"},
    "recover_admin": {"en": "recover the admin", "ar": "استعادة مدير الأداة"},
}

# How an agent is named in every answer, and a retired agent's own name, in the language of whoever reads.
TEXTS: dict[str, dict[str, str]] = {
    "AGENT_NAME": {"en": "{name} ({owner}'s agent)", "ar": "{name} (وكيل {owner})"},
    # A retired agent's own name: its name, a letter, and the day it retired as YYMMDD, then a letter when its owner
    # retired another of the name that day. Composed in the language of whoever reads.
    "AGENT_RETIRED_NAME": {"en": "{name}-R-{day}{seq}", "ar": "{name}-م-{day}{seq}"},
}

# The words of the messages identity sends, by key and language: the reset link's, the new email's confirmation and
# its notice to the old address, and the line that says why an account message is sent.
MESSAGE_TEXTS: dict[str, dict[str, str]] = {
    "account_why": {"en": "This email is about your account, so it is sent even when notification emails are off.",
                    "ar": "رسالة تخص حسابك، فتصلك دائماً حتى لو أوقفت رسائل التنبيهات."},
    "reset_subject": {"en": "A link to change your password", "ar": "رابط لتغيير كلمة مرورك"},
    "reset_title": {"en": "Change your password", "ar": "غيّر كلمة مرورك"},
    "reset_body": {"en": "You asked for a link to change the password of {email}. The link works once, for {hours} hours.",
                   "ar": "طلبتَ رابطاً لتغيير كلمة مرور حسابك {email}. يعمل الرابط مرة واحدة، {hours} ساعة."},
    "reset_after": {"en": "If you did not ask for it, ignore this message: your password stays as it is.",
                    "ar": "إن لم تطلبه فتجاهل الرسالة: تبقى كلمة مرورك كما هي."},
    "reset_button": {"en": "Choose a new password", "ar": "اختر كلمة مرور جديدة"},
    "confirm_subject": {"en": "Confirm your new address", "ar": "أكّد عنوانك الجديد"},
    "confirm_body": {"en": "You asked for your account's email to become {email}. It does not change until you confirm "
                           "it from this address, within 24 hours.",
                     "ar": "طلبتَ أن يصير بريد حسابك {email}. لا يتغيّر قبل أن تؤكده من هذا العنوان، خلال 24 ساعة."},
    "confirm_after": {"en": "After that you sign in with the new address and the same password.",
                      "ar": "تدخل بعد التأكيد بالعنوان الجديد وكلمة مرورك نفسها."},
    "confirm_button": {"en": "Confirm the address", "ar": "أكّد العنوان"},
    "changed_subject": {"en": "Your account's email changed", "ar": "تغيّر بريد حسابك"},
    "changed_body": {"en": "Your account's email became {email} today at {time}; the tool's messages no longer come to "
                           "this address.",
                     "ar": "صار بريد حسابك {email} اليوم في {time}، ولن تصل رسائل الأداة إلى هذا العنوان بعد الآن."},
    "changed_after": {"en": "If you did not change it, tell the tool's admin now.",
                      "ar": "إن لم تغيّره أنت، أخبر مدير الأداة الآن."},
}
