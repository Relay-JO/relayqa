# The plugin (plugin/) for Claude Code and Codex installs on any developer's machine for any project, so nothing in it
# may name a machine's path (a drive or a home folder), and no connection file may hold a token. Each client reads its own folder
# (`.claude-plugin/`, `.codex-plugin/`); the skills serve both. The plugin's wording (its language, its
# trigger phrases) is held by the review, not by a test.
import json
import re
from pathlib import Path

from app.infrastructure.catalog import AGENT_TOKEN_START, TOOL_VERSION

ROOT = Path(__file__).resolve().parents[3]
PLUGIN = ROOT / "plugin"
MACHINE_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|/(?:Users|home)/[^/\s]+/")


def test_nothing_in_the_plugin_names_a_machines_path():
    files = [p for p in PLUGIN.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    assert {CLAUDE_MANIFEST, CODEX_MANIFEST, *CONNECTIONS} <= set(files), "the guard read both clients' files"
    hits = [f"{p.relative_to(ROOT)}:{n}: {line.strip()[:80]}"
            for p in files
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if MACHINE_PATH.search(line)]
    assert not hits, hits


def test_the_marketplace_points_at_the_plugin_and_its_manifest():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    entry = market["plugins"][0]
    manifest = json.loads((ROOT / entry["source"] / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == entry["name"] == "relayqa-mcp"


CLAUDE_MANIFEST = PLUGIN / ".claude-plugin" / "plugin.json"
CODEX_MANIFEST = PLUGIN / ".codex-plugin" / "plugin.json"
CONNECTIONS = (PLUGIN / ".mcp.json", PLUGIN / ".codex-plugin" / "mcp.json")


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_codex_manifest_names_the_plugin_as_claudes_does_and_both_carry_the_tool_version():
    # each client reads only its own manifest, so the tool version (`product.json`) is copied into both and held here
    claude, codex = _json(CLAUDE_MANIFEST), _json(CODEX_MANIFEST)
    assert codex["name"] == claude["name"]
    assert (claude["version"], codex["version"]) == (TOOL_VERSION, TOOL_VERSION)
    assert (PLUGIN / codex["skills"]).is_dir() and (PLUGIN / codex["mcpServers"]).resolve() == CONNECTIONS[1]


def test_both_connections_name_one_server_at_the_same_default_address():
    # Claude Code expands `${VAR:-default}`; Codex keeps it as text, so its file names the default alone
    claude, codex = (_json(p)["mcpServers"] for p in CONNECTIONS)
    assert list(claude) == list(codex) == ["qa-tools"], "the guard read two files with one server each"
    default = re.fullmatch(r"\$\{RELAYQA_URL:-([^}]+)\}/mcp", claude["qa-tools"]["url"]).group(1)
    assert codex["qa-tools"]["url"] == f"{default}/mcp"
    assert codex["qa-tools"]["type"] == "streamable-http"
    # one variable holds the token for both clients
    assert claude["qa-tools"]["headers"]["Authorization"] == "Bearer ${RELAYQA_TOKEN}"
    assert codex["qa-tools"]["bearer_token_env_var"] == "RELAYQA_TOKEN"


TOKEN_IN_FILE = re.compile(re.escape(AGENT_TOKEN_START) + r"|Bearer (?!\$\{)")


def test_no_connection_file_holds_a_token():
    texts = [p.read_text(encoding="utf-8") for p in CONNECTIONS]
    assert not [p.name for p, text in zip(CONNECTIONS, texts) if TOKEN_IN_FILE.search(text)]
    # the positive twin: the scan sees a token written in place of the variable
    assert "Bearer ${RELAYQA_TOKEN}" in texts[0] and TOKEN_IN_FILE.search(f'"Bearer {AGENT_TOKEN_START}abc"')


SKILLS = PLUGIN / "skills"
HTTP = re.compile(r"\bcurl\b|/api/|https?://|\b(GET|POST|PATCH|DELETE) /")
STATUS = re.compile(r"\b[45]\d\d\b")


def test_no_skill_reaches_the_tool_but_through_its_tools():
    # the acceptance: no HTTP path and no rule of the tool in the skills, checked by their text
    from app.infrastructure.errors import ERROR_CATALOG

    files = list(SKILLS.rglob("*.md"))
    assert len(files) >= 3 and {p.parent.name for p in files} >= {"qa-checks", "qa-fix"}, "the guard read too few files"
    codes = re.compile(r"\b(" + "|".join(map(re.escape, ERROR_CATALOG)) + r")\b")
    hits = [f"{p.relative_to(ROOT)}:{n}: {line.strip()[:80]}" for p in files
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if HTTP.search(line) or STATUS.search(line) or codes.search(line)]
    assert not hits, hits
    assert not (PLUGIN / "hooks").exists()
    # the reader must see what it forbids
    assert HTTP.search("curl -s x") and HTTP.search("POST /checks") and STATUS.search("answers 403")


def test_each_skill_finds_the_code_by_the_projects_link_and_never_searches():
    # The agent learns where the code is from the project's link, and asks when there is none; a skill that lost
    # the sentence would let an agent search the disk, or work on another product's repo, as it once did
    for skill in ("qa-checks", "qa-fix"):
        text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
        assert "`repo_url`" in text and "never search the disk" in text and ".relayqa.json" in text, skill


def test_each_skill_explains_a_refused_call_once_and_names_the_way_out():
    # Once, auto mode gave no verdict for 10 minutes; the agent retried 13 calls and proposed to wait, and
    # never said that Claude Code, not the tool, refused them, or that Shift+Tab lets the owner go on at once.
    # Codex refuses a call by its approval, and the way out is Codex's
    for skill in ("qa-checks", "qa-fix"):
        text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
        assert "never reached the tool" in text and "once more at most" in text and "Shift+Tab" in text, skill
        assert "In Codex" in text and "config.toml" in text, skill


def test_qa_fix_stops_when_no_list_gives_it_a_ticket():
    # Once, with `my_tasks` and `ticket_pool` empty, Codex read BUG-001 by itself and asked its opener a
    # question on a ticket no one had given it
    text = " ".join((SKILLS / "qa-fix" / "SKILL.md").read_text(encoding="utf-8").split())
    assert "When neither lists a ticket, tell your owner that nothing waits, and stop:" in text
    assert "never take up a ticket by its code, by a search or from a file" in text


def test_each_skill_is_named_after_its_folder():
    # a skill named apart from its folder does not load
    skills = sorted((PLUGIN / "skills").iterdir())
    assert [s.name for s in skills] == ["qa-checks", "qa-fix"]
    for skill in skills:
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        assert re.search(rf"^name: {skill.name}$", text, re.MULTILINE)


def test_the_readme_names_no_machines_path():
    for readme in (ROOT / "README.md", ROOT / "README.ar.md"):
        text = readme.read_text(encoding="utf-8")
        assert not [line for line in text.splitlines() if MACHINE_PATH.search(line)], readme.name

