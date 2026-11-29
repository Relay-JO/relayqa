# The install scripts (`install.sh`, `install.ps1`) are each downloaded alone by one line, and the host scripts
# (`deploy/relayqa.sh`, `deploy/relayqa.ps1`) each run alone in the tool's folder, so each writes the repo's address
# itself. This guard holds each equal to `sourceCode` in `web/src/lib/product.json`, the one source: a fork that changes
# the source changes every script, or this test names the one it missed.
import json
import re

from app.infrastructure.config import REPO_ROOT

# Where each script writes the address, and the pattern that reads it.
ADDRESS_IN = {
    "install.sh": re.compile(r'^\s*source_code="([^"]+)"', re.MULTILINE),
    "install.ps1": re.compile(r"^\s*\$sourceCode = '([^']+)'", re.MULTILINE),
    "deploy/relayqa.sh": re.compile(r'^\s*source_code="([^"]+)"', re.MULTILINE),
    "deploy/relayqa.ps1": re.compile(r"^\s*\$sourceCode = '([^']+)'", re.MULTILINE),
}


def test_each_script_that_runs_alone_names_the_repo_product_json_names():
    source_code = json.loads((REPO_ROOT / "web" / "src" / "lib" / "product.json").read_text(encoding="utf-8"))["sourceCode"]
    for name, pattern in ADDRESS_IN.items():
        found = pattern.search((REPO_ROOT / name).read_text(encoding="utf-8"))
        assert found, f"{name} does not write the repo's address where this guard reads it"
        assert found.group(1) == source_code, f"{name} names {found.group(1)}, but product.json's sourceCode is {source_code}"
