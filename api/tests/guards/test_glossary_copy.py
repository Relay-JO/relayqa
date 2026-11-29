"""The server's copy uses the glossary's terms (CONTEXT.md), as web/src/i18n/glossaryCopy.test.ts does for the UI's.

The server's copy is every text it sends to a reader: the rejection texts, the lookup labels and the texts it writes into
project data. The English texts never say case, issue, tracking, item, door or "my work"; the Arabic texts never use a term the glossary
replaced (OLD_ARABIC_TERMS: the old words for item, node, check, severity, My tasks and Away, and the long form of
retire). Numbers in the server's Arabic copy and
in the Arabic docs (`*.ar.md` and the site's pages under `docs/ar/`) are written in Western digits, never Arabic-Indic ones. Each list
of exceptions is closed: a new entry is added here, with a reason, never by widening a pattern.
"""
import re
import subprocess
from pathlib import Path

from app.infrastructure.errors import ERROR_CATALOG
from app.infrastructure.i18n import COUNTS, LABELS, TEXTS

OLD_ENGLISH_TERMS = re.compile(r"\b(case|cases|issue|issues|tracking|item|items|my work|door|doors)\b", re.IGNORECASE)
OLD_ARABIC_TERMS = ("متابعة", "عقدة", "بند فحص", "بند الفحص", "الشدة", "بند", "بنود", "أعمالي", "غائب", "إلى التقاعد", "مهماتي")
ARABIC_INDIC_DIGITS = re.compile("[٠-٪۰-۹]")
ROOT = Path(__file__).resolve().parents[3]

# where -> why the text keeps an old term
ENGLISH_EXCEPTIONS: dict[str, str] = {
    "ERROR_CATALOG.AGENT_USES_MCP": "the MCP door, the agent's entry; R14 keeps its name.",
}
ARABIC_EXCEPTIONS: dict[str, str] = {}


def _texts(lang: str) -> dict[str, str]:
    """Return every server text in one language, keyed by where it lives."""
    texts = {f"ERROR_CATALOG.{code}": entry[1 if lang == "en" else 2] for code, entry in ERROR_CATALOG.items()}
    texts |= {f"LABELS.{table}.{code}": names[lang] for table, rows in LABELS.items() for code, names in rows.items()}
    texts |= {f"TEXTS.{key}": names[lang] for key, names in TEXTS.items()}
    texts |= {f"COUNTS.{name}.{form}": words for name, langs in COUNTS.items() for form, words in langs[lang].items()}
    return texts


def test_reads_the_server_copy():
    # an empty read would pass for the wrong reason
    assert len(_texts("en")) > 100
    assert "ERROR_CATALOG.CHECK_NOT_FOUND" in _texts("ar")


def test_keeps_case_issue_tracking_item_and_door_out_of_the_english_texts():
    hits = [(where, text) for where, text in _texts("en").items()
            if OLD_ENGLISH_TERMS.search(text) and where not in ENGLISH_EXCEPTIONS]
    assert not hits


def test_keeps_the_replaced_arabic_terms_out_of_the_arabic_texts():
    hits = [(where, text) for where, text in _texts("ar").items()
            if any(term in text for term in OLD_ARABIC_TERMS) and where not in ARABIC_EXCEPTIONS]
    assert not hits


def test_has_no_exception_that_no_longer_applies():
    english, arabic = _texts("en"), _texts("ar")
    assert [w for w in ENGLISH_EXCEPTIONS if not OLD_ENGLISH_TERMS.search(english.get(w, ""))] == []
    assert [w for w in ARABIC_EXCEPTIONS if not any(t in arabic.get(w, "") for t in OLD_ARABIC_TERMS)] == []


def test_writes_numbers_in_western_digits_in_the_arabic_copy_and_docs():
    docs = subprocess.run(["git", "ls-files", "*.ar.md", "docs/ar/*.md"], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout.split()
    assert {"README.ar.md", "docs/ar/guide/tutorial.md"} <= set(docs)  # an empty listing would pass for the wrong reason
    hits = [where for where, text in _texts("ar").items() if ARABIC_INDIC_DIGITS.search(text)]
    hits += [doc for doc in docs if ARABIC_INDIC_DIGITS.search((ROOT / doc).read_text(encoding="utf-8"))]
    assert not hits
