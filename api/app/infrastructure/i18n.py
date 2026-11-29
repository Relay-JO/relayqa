"""The server's two languages.

Which language a request asks for, each value's name in each language, and the few server texts written into project
data. English is the reference and the default. Project data (check texts, notes, titles) is never translated.
"""
import json
from collections.abc import Mapping
from pathlib import Path

from app.infrastructure import catalog
from app.infrastructure.assembly import Assembled, Derived

LANGS = ("en", "ar")
DEFAULT_LANG = "en"

# The name of each ticket action in each language: the shares of the modules that own a lifecycle. They show in rejection
# texts only. Tickets' share is `tickets/copy.py`.
ACTION_NAMES = Assembled("ACTION_NAMES", {})

# The name of each command that is not a ticket action, in each language: a verb phrase in English ("edit a branch"),
# and in Arabic the noun that names it. They show in refusals only, so a person reads what they were not allowed to do
# and not the code of the command. The ticket actions keep the names of `ACTION_NAMES`. The rows here are
# infrastructure's own jobs' and the give back's; a module's package adds its own.
COMMAND_NAMES = Assembled("COMMAND_NAMES", {
    "give_back_on_leaving": {"en": "give back a leaving member's queue", "ar": "إرجاع طابور عضو يغادر"},
    "delete_expired_repeat_keys": {"en": "delete expired repeat keys", "ar": "حذف مفاتيح التكرار المنتهية"},
    "delete_expired_events": {"en": "delete the expired security log events", "ar": "حذف أحداث سجل الأمان المنتهية"},
})

# Each code's name in each language, for each lookup table: {table: {code: {"en": …, "ar": …}}}.
#
# Built from catalog.py, so no second copy drifts from it, and from the assembled action and command names, so on its first read.
LABELS: Mapping[str, dict[str, dict[str, str]]] = Derived(lambda: {
    table: {row[0]: {"ar": row[1], "en": row[2]} for row in rows}
    for table, rows in (
        ("check_types", catalog.CHECK_TYPES),
        ("result_values", catalog.RESULT_VALUES),
        ("severities", catalog.SEVERITIES),
        ("ticket_kinds", catalog.TICKET_KINDS),
        ("priorities", catalog.PRIORITIES),
        ("close_reasons", catalog.CLOSE_REASONS),
        ("change_reasons", catalog.CHANGE_REASONS),
        ("ticket_statuses", catalog.TICKET_STATUSES),
        ("security_events", catalog.SECURITY_EVENT_TYPES),
        ("roles", catalog.ROLES),
        ("relations", catalog.RELATIONS),
    )
} | {
    # The names of ticket actions. They have no table and show only in rejection texts.
    "actions": dict(ACTION_NAMES),
    # The names of commands, for the refusals of the permissions table. A name in both tables is the command's: it beats
    # the action's (`ready_for_retest` is both).
    "commands": {**ACTION_NAMES, **COMMAND_NAMES},
})

# The server's own texts. Infrastructure holds none of its own; each module's package adds its own (an agent's name is
# identity's).
TEXTS = Assembled("TEXTS", {})

# The letters that tell apart the agents of one name one owner retired on one day, after the first.
RETIRED_LETTERS = {"en": "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ar": "أبتثجحخدذرزسشصضطظعغفقكلمنهوي"}

# The list separator in rejection texts, per language.
LIST_SEPARATORS = {"en": ", ", "ar": "، "}

# How many of a thing, worded by the count's plural form as the UI words it (`count.*` in web/src/i18n), so the
# agent's line reads as the page does. The UI's catalogs are the source;
# `guards/test_architecture.py::test_the_servers_counts_are_worded_as_the_uis` holds this copy equal to them.
COUNTS: dict[str, dict[str, dict[str, str]]] = {
    "checks": {"en": {"one": "1 check", "other": "{n} checks"},
               "ar": {"zero": "{n} فحص", "one": "فحص واحد", "two": "فحصان", "few": "{n} فحوصات",
                      "many": "{n} فحصاً", "other": "{n} فحص"}},
    "tickets": {"en": {"one": "1 ticket", "other": "{n} tickets"},
                "ar": {"zero": "{n} تذكرة", "one": "تذكرة واحدة", "two": "تذكرتان", "few": "{n} تذاكر",
                       "many": "{n} تذكرةً", "other": "{n} تذكرة"}},
    "retests": {"en": {"one": "1 retest", "other": "{n} retests"},
                "ar": {"zero": "{n} إعادة فحص", "one": "إعادة فحص واحدة", "two": "إعادتا فحص",
                       "few": "{n} إعادات فحص", "many": "{n} إعادة فحص", "other": "{n} إعادة فحص"}},
}

# What the bell and a notifications message need to word a line, from the UI's file: its words in both languages, each
# kind's key, the sentences, the glued kinds, the kind that ends on its project. One source: the image copies
# the file to the same path beside the server (`Dockerfile`).
BELL: dict = json.loads((Path(__file__).resolve().parents[3] / "web" / "src" / "i18n" / "bell.json")
                        .read_text(encoding="utf-8"))

# The words of a message (design-system § 9.5), by key and language: the shared ones, those of the modules not yet in a
# package of their own, and the shares of the modules that are (identity's mail texts are its own).
MESSAGE_TEXTS = Assembled("MESSAGE_TEXTS", {
    "link_fallback": {"en": "If the button does not work, copy this link into your browser:",
                      "ar": "إن لم يعمل الزر، انسخ هذا الرابط إلى المتصفح:"},
    "sent_from": {"en": "Sent from {address}", "ar": "أُرسلت من {address}"},
    "notifications_title": {"en": "New notifications", "ar": "تنبيهات جديدة"},
    "notifications_period": {"en": "Received between {start} and {end}", "ar": "وصلتك بين {start} و{end}"},
    "day_today": {"en": "today", "ar": "اليوم"},
    "day_yesterday": {"en": "yesterday", "ar": "أمس"},
    "waits_for_you": {"en": "Waits for you", "ar": "ينتظرك"},
    "for_your_information": {"en": "For your information", "ar": "للعلم"},
    "waits_for_reply": {"en": "Waits for your reply", "ar": "ينتظر ردك"},
    "open_the_tool": {"en": "Open the tool", "ar": "افتح الأداة"},
    "more_in_the_tool": {"en": "And {n} more in the tool", "ar": "و{n} غيرها في الأداة"},
    "notifications_why": {"en": "You receive this email because notification emails are on.",
                          "ar": "تصلك هذه الرسالة لأن إرسال التنبيهات إلى بريدك مفعّل."},
    "turn_them_off": {"en": "Turn them off", "ar": "أوقِف هذه الرسائل"},
})

# A message's counted words, by the count's plural form: the subject of a notifications message.
MESSAGE_COUNTS: dict[str, dict[str, dict[str, str]]] = {
    "new_notifications": {"en": {"one": "1 new notification", "other": "{n} new notifications"},
                          "ar": {"zero": "{n} تنبيه جديد", "one": "تنبيه جديد واحد", "two": "تنبيهان جديدان",
                                 "few": "{n} تنبيهات جديدة", "many": "{n} تنبيهاً جديداً", "other": "{n} تنبيه جديد"}},
}


def parse_lang(header: str | None) -> str:
    """Return the language an Accept-Language header asks for, "en" or "ar".

    The first supported language in the header's order wins; with no header or no match, English.
    """
    for part in (header or "").split(","):
        primary = part.split(";")[0].strip().split("-")[0].lower()
        if primary in LANGS:
            return primary
    return DEFAULT_LANG


def label(table: str, code: str, lang: str) -> str:
    """Return a lookup code's name in a language, or the code itself if it is unknown."""
    entry = LABELS.get(table, {}).get(code)
    return entry[lang] if entry else code


def text(key: str, lang: str, **params) -> str:
    """Return a server text in a language, with its template filled from the params."""
    return TEXTS[key][lang].format(**params)


def message_text(key: str, lang: str, **params) -> str:
    """Return a message's words in a language, its template filled from the params."""
    return MESSAGE_TEXTS[key][lang].format(**params)


def plural_form(lang: str, n: int) -> str:
    """Return the plural form a count takes in a language, as `Intl.PluralRules` names it for the UI.

    English has "one" and "other". Arabic adds "zero", "two", "few" (the last two digits 3 to 10) and "many" (11 to
    99); 100, 101 and 102 are "other".
    """
    if lang == "en":
        return "one" if n == 1 else "other"
    if n <= 2:
        return ("zero", "one", "two")[n]
    last_two = n % 100
    if 3 <= last_two <= 10:
        return "few"
    return "many" if last_two >= 11 else "other"


def count_text(name: str, lang: str, n: int) -> str:
    """Return how many of a thing there are, in a language, worded by the count's plural form."""
    return COUNTS[name][lang][plural_form(lang, n)].format(n=n)


def message_count(name: str, lang: str, n: int) -> str:
    """Return a message's counted words, in a language, worded by the count's plural form."""
    return MESSAGE_COUNTS[name][lang][plural_form(lang, n)].format(n=n)


def bell_word(key: str, lang: str, n: int | None = None, **params) -> str:
    """Return a bell sentence in a language, a plural key's form picked by `n`; a param its words do not name is ignored."""
    words = BELL["words"][lang]
    found = words[f"{key}.{plural_form(lang, n)}"] if n is not None else words[key]
    return found.format_map({"n": n, **params})
