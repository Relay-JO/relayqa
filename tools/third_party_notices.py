"""The server's third-party notices: every installed distribution with its license's name and text.

The image's `app` stage runs this after `pip install`, so the list is what the image holds and never drifts. The
installer's own distributions are left out: they are not the server's. Run: `python tools/third_party_notices.py >
notices.txt`.
"""
import re
import sys
from importlib import metadata

# The installer's own distributions: the image holds them, the server does not use them.
INSTALLER = {"pip", "setuptools", "wheel"}

# A file that carries a license or a notice, by the names packages use for it.
LICENSE_FILE = re.compile(r"^(licen[sc]e|copying|notice)", re.IGNORECASE)

DIVIDER = "\n" + "=" * 78 + "\n"


def license_name(dist: metadata.Distribution) -> str:
    """Return the license a distribution names, from its expression, its field or its classifiers."""
    meta = dist.metadata
    named = meta.get("License-Expression") or meta.get("License") or ""
    if named and "\n" not in named and len(named) < 100:
        return named
    classifiers = [c.rsplit("::", 1)[-1].strip() for c in meta.get_all("Classifier", []) if c.startswith("License ::")]
    return ", ".join(classifiers) or "not named in the package"


def license_texts(dist: metadata.Distribution) -> list[str]:
    """Return the text of each license file a distribution ships, in the order its record lists them."""
    texts = []
    for file in dist.files or []:
        if LICENSE_FILE.match(file.name):
            texts.append(dist.locate_file(file).read_text(encoding="utf-8", errors="replace").strip())
    return texts


def notice(dist: metadata.Distribution) -> str:
    """Return one distribution's notice: its name, version, license's name, and the full text of each license file."""
    texts = license_texts(dist) or ["no license file in the package"]
    head = f"{dist.metadata['Name']} {dist.version}\nLicense: {license_name(dist)}"
    return head + "\n\n" + "\n\n".join(texts)


def notices() -> str:
    """Return the notices of every installed distribution but the installer's, sorted by name and divided by a line."""
    dists = {d.metadata["Name"].lower(): d for d in metadata.distributions()}
    chosen = [dists[name] for name in sorted(dists) if name not in INSTALLER]
    return DIVIDER.join(notice(d) for d in chosen) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(notices())
