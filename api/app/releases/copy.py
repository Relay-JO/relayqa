"""Releases' wording: its refusal codes with their two texts and the name of its command.

The only file of releases that holds Arabic. Each row lives with the module that owns the decision it words (a refusal
is releases' when releases' rule refuses). The composition root hands them to the assembled tables; this file imports
nothing, so it can be read before they are sealed.
"""

# Code -> (HTTP status, English text, Arabic text): two templates filled from params.
ERROR_CATALOG: dict[str, tuple[int, str, str]] = {
    "RELEASE_NOT_FOUND": (404, "Release {release_id} does not exist",
                              "الإصدار {release_id} غير موجود"),
    "RELEASE_NAME_REQUIRED": (422, "A release needs a name",
                                   "الإصدار يحتاج اسماً"),
    "RELEASE_NAME_TAKEN": (409, "The project already has the release \"{name}\"",
                                "في المشروع إصدار باسم \"{name}\""),
    "RELEASE_RELEASED": (409, "Release {name} is released and changes no more",
                              "الإصدار {name} صدر ولا يتغيّر بعد ذلك"),
    "VERDICT_REASON_REQUIRED": (422, "Say why the release is not ready",
                                     "اذكر لماذا الإصدار غير جاهز"),
    "RELEASE_ROUND_RUNNING": (409, "Round {number} of this release still runs",
                                   "الجولة {number} من هذا الإصدار ما زالت جارية"),
    "RELEASE_NOT_READY": (409, "The release's verdict is not \"ready\"",
                               "حكم الإصدار ليس \"جاهز\""),
}

# The name of each command in each language: it shows in refusals only, so a person reads what they were not allowed
# to do and not the code of the command.
COMMAND_NAMES: dict[str, dict[str, str]] = {
    "release_names": {"en": "read the releases' names", "ar": "عرض أسماء الإصدارات"},
}
