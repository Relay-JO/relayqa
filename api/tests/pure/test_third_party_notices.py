"""The server's third-party notices: what one distribution's notice holds, and who is left out."""
import importlib.util
from email.message import Message
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("third_party_notices", ROOT / "tools" / "third_party_notices.py")
third_party_notices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(third_party_notices)


def _names(text: str) -> list[str]:
    """Return the distribution each notice of `text` is for, read from its first line."""
    return [part.split("\n", 1)[0].split(" ")[0].lower() for part in text.split(third_party_notices.DIVIDER)]


def test_a_distributions_notice_holds_its_name_version_license_and_text():
    notice = third_party_notices.notice(metadata.distribution("fastapi"))
    assert notice.startswith(f"fastapi {metadata.version('fastapi')}\nLicense: MIT\n")
    assert "Permission is hereby granted" in notice


def test_a_distribution_with_no_license_file_says_so(monkeypatch):
    monkeypatch.setattr(third_party_notices, "license_texts", lambda dist: [])
    assert third_party_notices.notice(metadata.distribution("fastapi")).endswith("no license file in the package")


def test_a_license_field_that_holds_a_whole_text_gives_way_to_the_classifiers():
    # Mutation: read the License field whatever it holds (`if named:` in `license_name`); this goes red.
    meta = Message()
    meta["License"] = "Permission is hereby granted,\nfree of charge"
    meta["Classifier"] = "License :: OSI Approved :: MIT License"
    stand_in = SimpleNamespace(metadata=meta)
    assert third_party_notices.license_name(stand_in) == "MIT License"


def test_the_server_holds_its_distributions_and_not_the_installer():
    # Mutation: drop the filter on INSTALLER in `notices`; `pip` is then named, and this goes red.
    names = _names(third_party_notices.notices())
    assert "sqlalchemy" in names
    assert "pip" not in names
    assert names == sorted(names)
