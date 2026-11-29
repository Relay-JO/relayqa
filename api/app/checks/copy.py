"""Checks' refusal codes and command names in both languages.

The composition root hands these rows to the assembled tables before sealing them.
"""

ERROR_CATALOG: dict[str, tuple[int, str, str]] = {
    "DRAFT_NOT_FOUND": (404, "This draft is not waiting for you.", "هذه المسودة لا تنتظرك."),
    "DRAFT_PLACE_OUT_OF_USE": (409, "This draft's place is disabled; edit it to move it, or reject it.",
                               "مكان هذه المسودة معطّل؛ عدّلها لتنقلها، أو ارفضها."),
    "NODE_NOT_FOUND": (404, "Section or branch {node_id} does not exist",
                            "الباب أو الفرع {node_id} غير موجود"),
    "NODE_PARENT_NOT_FOUND": (404, "Parent {parent_id} does not exist",
                                   "الأب {parent_id} غير موجود"),
    "NODE_PREFIX_REQUIRED": (422, "A top-level section needs a code prefix",
                                  "الباب الرئيسي يحتاج بادئة أرقام"),
    "NODE_PREFIX_ON_CHILD": (422, "A branch inherits its parent's prefix, so it takes none of its own",
                                  "الفرع يرث بادئة أبيه، فلا تُحدَّد له بادئة"),
    "NODE_PREFIX_INVALID": (422, "Code prefix: 2 to 6 uppercase English letters",
                                 "بادئة الأرقام: من 2 إلى 6 أحرف إنجليزية كبيرة"),
    "NODE_PREFIX_TAKEN": (409, "Prefix \"{prefix}\" is used by another section",
                               "البادئة «{prefix}» مستعملة لباب آخر"),
    "NODE_TOO_DEEP": (422, "A sub-branch is the last level: nothing goes under it but checks",
                           "الفرع الفرعي آخر مستوى: لا يوضع تحته إلا فحوص"),
    "NODE_TITLE_TAKEN": (409, "\"{title}\" already exists among its siblings",
                              "يوجد «{title}» بين إخوته مسبقاً"),
    "NODE_AFTER_NOT_SIBLING": (422, "The place chosen for ordering is not beside this one under the same parent",
                                    "المكان المختار للترتيب ليس بجوار هذا المكان تحت الأب نفسه"),
    "PRODUCT_LANGUAGE_INACTIVE": (422, "Product language \"{name}\" is disabled",
                                       "لغة المنتج \"{name}\" معطّلة"),
    "CHECK_LANGUAGES_EMPTY": (422, "Pick at least one product language, or all of them",
                                   "اختر لغة واحدة على الأقل، أو كل اللغات"),
    "PREREQUISITE_NOT_FOUND": (404, "Prerequisite {prerequisite_id} does not exist",
                                    "المُتطلَّب السابق {prerequisite_id} غير موجود"),
    "CHECK_NOT_FOUND": (404, "Check {code} does not exist",
                            "الفحص {code} غير موجود"),
    "CHECK_STEPS_REQUIRED": (422, "A check needs at least one step",
                                 "الفحص يحتاج خطوة واحدة على الأقل"),
    "CHECK_FIELD_ONE_STEP": (422, "A field check has one step; for several steps choose \"scenario\"",
                                 "فحص الحقل خطوة واحدة؛ للخطوات المتعددة اختر «سيناريو»"),
    "CHECK_TYPE_UNKNOWN": (422, "Unknown check type \"{check_type}\"",
                                     "نوع الفحص «{check_type}» غير معروف"),
    "CHECK_BATCH_REFUSED": (422, "Check {number} of the batch (\"{element}\") was refused: {reason}. Nothing was written: "
                                 "correct it and send the whole batch again",
                            "رُفض الفحص {number} من الدفعة («{element}»): {reason}. لم يُكتب شيء: صحّحه وأرسل الدفعة كلها "
                            "مرة أخرى"),
    "CHANGE_REASON_REQUIRED": (422, "The text changed: choose the reason for the change",
                                   "تغيّر النص: اختر سبب التغيير"),
    "CHANGE_REASON_UNKNOWN": (422, "Unknown reason for the change \"{change_reason}\"",
                                  "سبب التغيير «{change_reason}» غير معروف"),
    "CHECK_TEXT_UNCHANGED": (422, "The text did not change, so no new version was written: change the element or the steps",
                                 "النص لم يتغيّر، فلم تُكتب نسخة جديدة: غيّر العنصر أو الخطوات"),
    "CHANGE_REASON_NOTE_REQUIRED": (422, "\"Other\" needs a note that says why the text changed",
                                        "«أخرى» تحتاج ملاحظة تقول لماذا تغيّر النص"),
}

COMMAND_NAMES: dict[str, dict[str, str]] = {
    "reject_drafts": {"en": "reject drafts", "ar": "رفض مسودات"},
    "create_node": {"en": "create a section or branch", "ar": "إنشاء باب أو فرع"},
    "update_node": {"en": "edit a section or branch", "ar": "تعديل باب أو فرع"},
    "add_prerequisite": {"en": "add a prerequisite", "ar": "إضافة مُتطلَّب سابق"},
    "add_root_prerequisite": {"en": "add a prerequisite of the project's own", "ar": "إضافة مُتطلَّب سابق للمشروع"},
    "update_prerequisite": {"en": "edit a prerequisite", "ar": "تعديل المُتطلَّب السابق"},
    "set_prerequisite_active": {"en": "stop or restart a prerequisite", "ar": "إيقاف المُتطلَّب السابق أو إعادة تفعيله"},
}
