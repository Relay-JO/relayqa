"""The server's words in both languages, read from the catalogs alone: the header's order, every text, message, bell
word and label, the plural forms, and a line worded as the bell words it.

The server speaks the request's language (Accept-Language, default English) in two places only: rejection messages, and
the few texts it writes into project data (a close reason in the timeline, "step N" in a scenario ticket's title).
Lookup labels travel in both languages and the UI picks one. code and params never change with the language, so a
caller that reads the code is unaffected.
"""
import re
from datetime import datetime, timezone

import pytest

from app.infrastructure import catalog
from app.tickets.transitions import TICKET_ACTIONS
from app.infrastructure.errors import ERROR_CATALOG, LABELLED_PARAMS
from app.infrastructure.i18n import BELL, LABELS, MESSAGE_TEXTS, TEXTS, parse_lang, plural_form
from app.infrastructure.shapes import NotificationFacts, NotificationOut
from app.infrastructure.message_body import line_words

ARABIC = re.compile("[؀-ۿ]")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
# The plural forms of a bell key: English has two, Arabic six (`i18n.plural_form`).
ENGLISH_FORMS = ("one", "other")
ARABIC_FORMS = ("zero", "one", "two", "few", "many", "other")


def _bell_keys() -> list[str]:
    """Return every key a kind of `bell.json` names, a picked kind's every key included."""
    found = []
    for entry in BELL["kinds"].values():
        found += [entry] if isinstance(entry, str) else list(entry["keys"].values())
    return found


def _is_plural(english_key: str) -> bool:
    """Return whether the English key is a form of a key that has plural forms."""
    base, _, form = english_key.rpartition(".")
    return form in ENGLISH_FORMS and f"{base}.one" in BELL["words"]["en"]


def _same_placeholders(english_key: str, arabic_key: str) -> None:
    """Assert the English words and the Arabic words of the two keys are in their languages and name the same placeholders.

    The count `n` is left out: the plural form carries it.
    """
    english, arabic = BELL["words"]["en"][english_key], BELL["words"]["ar"][arabic_key]
    assert english.strip() and not ARABIC.search(english), (english_key, "English text missing or not English")
    assert ARABIC.search(arabic), (arabic_key, "Arabic text missing")
    assert set(PLACEHOLDER.findall(english)) - {"n"} == set(PLACEHOLDER.findall(arabic)) - {"n"}, arabic_key


# The bell's keys that have plural forms, and the ones that have none.
_PLURAL_KEYS = sorted({key for key in _bell_keys() if f"{key}.one" in BELL["words"]["en"]})
_PLAIN_KEYS = sorted(set(_bell_keys()) - set(_PLURAL_KEYS))
# The (English key, Arabic key) pairs the bell's words are compared in: a plural English form against each Arabic form.
_PLURAL_PAIRS = [(key, f"{key.rpartition('.')[0]}.{form}") for key in BELL["words"]["en"] if _is_plural(key)
                 for form in ARABIC_FORMS]
_PLAIN_PAIRS = [(key, key) for key in BELL["words"]["en"] if not _is_plural(key)]
# Every (table, code, names) of the labels, and every (code, name, table) a rejection's label parameter names.
_LABEL_VALUES = [(table, code, names) for table, values in LABELS.items() for code, names in values.items()]
_LABELLED = [(code, name, table) for code, params in LABELLED_PARAMS.items() for name, table in params.items()]


def _pair_ids(pairs: list[tuple[str, str]]) -> list[str]:
    """Return a readable id for each (English key, Arabic key) pair."""
    return [f"{english}-{arabic}" for english, arabic in pairs]


def test_the_language_header_is_read_in_order_and_falls_back_to_english():
    assert parse_lang(None) == parse_lang("") == parse_lang("fr-FR,de;q=0.8") == "en"
    assert parse_lang("ar-JO,ar;q=0.9,en;q=0.8") == "ar"
    assert parse_lang("fr,en-GB;q=0.9,ar;q=0.8") == "en"


@pytest.mark.parametrize(("status", "english", "arabic"), list(ERROR_CATALOG.values()), ids=list(ERROR_CATALOG))
def test_every_rejection_has_both_texts_with_the_same_placeholders(status, english, arabic):
    # coverage guard: a new rejection written in one language only fails here
    assert 400 <= status < 600
    assert english.strip() and not ARABIC.search(english), "English text missing or not English"
    assert ARABIC.search(arabic), "Arabic text missing"
    assert set(PLACEHOLDER.findall(english)) == set(PLACEHOLDER.findall(arabic))


@pytest.mark.parametrize("texts", list(TEXTS.values()), ids=list(TEXTS))
def test_every_text_has_both_languages(texts):
    assert set(texts) == {"en", "ar"}
    assert not ARABIC.search(texts["en"])
    assert ARABIC.search(texts["ar"])


def test_the_message_texts_are_read():
    assert len(MESSAGE_TEXTS) >= 9, "the guard read too few words"


@pytest.mark.parametrize("texts", list(MESSAGE_TEXTS.values()), ids=list(MESSAGE_TEXTS))
def test_every_message_text_has_both_languages_with_the_same_placeholders(texts):
    # coverage guard: a message's words written in one language only fail here
    assert set(texts) == {"en", "ar"}
    assert texts["en"].strip() and not ARABIC.search(texts["en"]), "English text missing or not English"
    assert ARABIC.search(texts["ar"]), "Arabic text missing"
    assert set(PLACEHOLDER.findall(texts["en"])) == set(PLACEHOLDER.findall(texts["ar"]))


def test_the_bell_file_names_its_kinds():
    assert len(BELL["kinds"]) > 25, "the guard read too few kinds"


def test_the_bell_kinds_are_the_catalogs_and_the_named_ones_are_kinds():
    # A kind the catalog adds with no words fails here.
    assert set(BELL["kinds"]) == set(catalog.NOTIFICATION_KINDS)
    named = {*BELL["sentences"], *BELL["glued"], BELL["ends_on_project"]}
    assert named <= set(catalog.NOTIFICATION_KINDS), named - set(catalog.NOTIFICATION_KINDS)


@pytest.mark.parametrize("key", _PLURAL_KEYS)
def test_a_bell_key_with_plural_forms_has_every_form_in_both_languages(key):
    # A key named and not written in both languages fails here.
    assert {f"{key}.{form}" for form in ENGLISH_FORMS} <= set(BELL["words"]["en"])
    assert {f"{key}.{form}" for form in ARABIC_FORMS} <= set(BELL["words"]["ar"])


@pytest.mark.parametrize("key", _PLAIN_KEYS)
def test_a_bell_key_with_no_plural_forms_is_in_both_languages(key):
    assert key in BELL["words"]["en"] and key in BELL["words"]["ar"]


def test_the_bell_words_are_read():
    assert len(BELL["words"]["en"]) > 30, "the guard read too few words"


@pytest.mark.parametrize(("english_key", "arabic_key"), _PLURAL_PAIRS, ids=_pair_ids(_PLURAL_PAIRS))
def test_a_bell_sentence_with_plural_forms_has_the_same_placeholders_in_both_languages(english_key, arabic_key):
    # coverage guard: a bell sentence written in one language only, or with another placeholder, fails here
    _same_placeholders(english_key, arabic_key)


@pytest.mark.parametrize(("english_key", "arabic_key"), _PLAIN_PAIRS, ids=_pair_ids(_PLAIN_PAIRS))
def test_a_bell_sentence_with_no_plural_form_has_the_same_placeholders_in_both_languages(english_key, arabic_key):
    _same_placeholders(english_key, arabic_key)


def _line(kind: str, done_by_name: str = "Sami", **facts) -> NotificationOut:
    """Return a line of a kind by this person, with its facts, as the bell answers it."""
    return NotificationOut(id=1, kind=kind, project_slug="alpha", project_name="Alpha", done_by_name=done_by_name,
                           subject_id=None, done_by_kind="human", needs_answer=False, roles=[], transfer=False,
                           facts=NotificationFacts(**facts), created_at=datetime(2026, 11, 7, tzinfo=timezone.utc),
                           read_at=None)


# Mutation: move `ticket_ready` out of `glued` in bell.json; the last line reads "Hala Mansour : BUG-118" and fails.
def test_a_line_is_worded_as_the_bell_words_it():
    assert line_words(_line("ticket_assigned", what="retest", code="BUG-7"), "en") == \
        "Sami assigned you the retest of BUG-7"
    assert line_words(_line("taken_while_away", code="BUG-7"), "en") == \
        "Sami took BUG-7 from your queue while you were away"
    assert line_words(_line("taken_while_away", checks=2, place="Login", round=3), "en") == \
        "Sami took 2 checks of “Login” from your queue while you were away · round 3"
    assert line_words(_line("work_returned", why="left", checks=3, tickets=1), "en") == \
        "Sami left the project: 3 checks and 1 ticket came back to the pools"
    assert line_words(_line("set_away"), "en") == "Sami set you away in Alpha"
    assert line_words(_line("ticket_ready", done_by_name="Hala Mansour", code="BUG-118"), "en") == \
        "Hala Mansour: BUG-118 ready for retest"


@pytest.mark.parametrize(("code", "name", "table"), _LABELLED, ids=[f"{code}.{name}" for code, name, _ in _LABELLED])
def test_every_labelled_param_names_a_known_table(code, name, table):
    assert code in ERROR_CATALOG
    assert table in LABELS, (code, table)
    assert "{" + name + "}" in ERROR_CATALOG[code][1], (code, name)


def test_the_ticket_actions_are_the_actions_the_labels_name():
    assert set(TICKET_ACTIONS) == set(LABELS["actions"])


@pytest.mark.parametrize("names", [names for _, _, names in _LABEL_VALUES],
                         ids=[f"{table}.{code}" for table, code, _ in _LABEL_VALUES])
def test_every_value_of_a_label_table_has_both_names(names):
    assert names["en"].strip() and not ARABIC.search(names["en"])
    assert ARABIC.search(names["ar"])


@pytest.mark.parametrize(("n", "en", "ar"), [
    (0, "other", "zero"), (1, "one", "one"), (2, "other", "two"), (3, "other", "few"), (10, "other", "few"),
    (11, "other", "many"), (95, "other", "many"), (99, "other", "many"), (100, "other", "other"),
    (102, "other", "other"), (103, "other", "few"), (111, "other", "many")])
def test_a_count_takes_the_plural_form_the_ui_gives_it(n, en, ar):
    assert (plural_form("en", n), plural_form("ar", n)) == (en, ar)
