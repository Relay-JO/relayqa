"""The admin panel's refusal codes, command names and the words of its test message in both languages.

The composition root hands these rows to the assembled tables before sealing them.
"""

ERROR_CATALOG: dict[str, tuple[int, str, str]] = {
    "ADMIN_CANNOT_SUSPEND_SELF": (409, "The admin cannot suspend their own account",
                                       "مدير الأداة لا يوقف حسابه"),
}

COMMAND_NAMES: dict[str, dict[str, str]] = {
    "send_test_message": {"en": "send a test message", "ar": "إرسال رسالة تجربة"},
    "tool_settings": {"en": "read the tool's settings", "ar": "عرض إعدادات الأداة"},
    "suspend_account": {"en": "suspend an account", "ar": "إيقاف حساب"},
    "sign_up_links": {"en": "read the sign-up links", "ar": "عرض روابط التسجيل"},
    "set_open_sign_up": {"en": "open or close sign-up", "ar": "فتح التسجيل أو إغلاقه"},
    "set_email_on": {"en": "turn email on or off", "ar": "تشغيل البريد أو إيقافه"},
    "save_mail_server": {"en": "save the mail server", "ar": "حفظ خادم البريد"},
    "remove_from_all_projects": {"en": "remove a suspended account from all projects",
                                 "ar": "إزالة حساب موقوف من كل المشاريع"},
    "reactivate_account": {"en": "reactivate an account", "ar": "إعادة تفعيل حساب"},
    "projects_overview": {"en": "read the projects overview", "ar": "عرض نظرة المشاريع"},
    "owner_candidates": {"en": "list the members an owner is named from", "ar": "عرض الأعضاء الذين يُسمّى منهم مالك"},
    "name_owner": {"en": "name an owner", "ar": "تسمية مالك"},
    "memberships_of": {"en": "read an account's projects", "ar": "عرض مشاريع حساب"},
    "make_sign_up_link": {"en": "make a sign-up link", "ar": "إنشاء رابط تسجيل"},
    "give_reset_link": {"en": "give a reset link", "ar": "تسليم رابط استعادة"},
    "cancel_sign_up_link": {"en": "cancel a sign-up link", "ar": "إلغاء رابط تسجيل"},
    "admin_security_log": {"en": "read the whole security log", "ar": "عرض سجل الأمان كاملاً"},
    "admin_accounts": {"en": "list the accounts", "ar": "عرض الحسابات"},
    "remove_abandoned_attachments": {"en": "remove the abandoned attachments", "ar": "حذف المرفقات المتروكة"},
    "abandoned_attachments": {"en": "list the abandoned attachments", "ar": "عرض المرفقات المتروكة"},
}

MESSAGE_TEXTS: dict[str, dict[str, str]] = {
    "test_subject": {"en": "A test message from {tool}", "ar": "رسالة تجربة من {tool}"},
    "test_title": {"en": "The test message arrived", "ar": "وصلت رسالة التجربة"},
    "test_body": {"en": "Email in the tool works: sent through {host}:{port} with {security}, from {sender}.",
                  "ar": "البريد في الأداة يعمل: أرسلتها {host}:{port} ({security})، من {sender}."},
    "test_after": {"en": "Nothing to do.", "ar": "لا تحتاج إلى أي فعل."},
    "test_reader": {"en": "The tool's admin", "ar": "مدير الأداة"},
    "security_none": {"en": "no encryption", "ar": "بلا تشفير"},
}
