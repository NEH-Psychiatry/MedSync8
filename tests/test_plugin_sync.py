"""Guard against drift between canonical billing code and the plugin's vendored copies.

scripts/cocm_time_tracker.py is the single source of billing truth and
mcp/cocm_billing_server.py is the canonical MCP surface. The plugin vendors
both (required so the plugin is self-contained when installed outside this
repo). GitHub Copilot reads its own paths (.github/skills, .github/agents,
.vscode/mcp.json), so the skill, the billing-auditor agent and the MCP
registration are mirrored there too and held in sync here. If these tests
fail, re-copy:
    cp scripts/cocm_time_tracker.py plugins/medsync8-billing/server/
    sed 's|Path(__file__).resolve().parents\\[1\\] / "scripts"|Path(__file__).resolve().parent|' \\
        mcp/cocm_billing_server.py > plugins/medsync8-billing/server/cocm_billing_server.py
"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins" / "medsync8-billing" / "server"


def test_vendored_tracker_matches_canonical():
    canonical = REPO / "scripts" / "cocm_time_tracker.py"
    assert (PLUGIN / "cocm_time_tracker.py").read_bytes() == canonical.read_bytes(), (
        "Plugin's vendored tracker has drifted from scripts/cocm_time_tracker.py."
    )


def test_vendored_server_matches_canonical_modulo_import_path():
    canonical = (REPO / "mcp" / "cocm_billing_server.py").read_text()
    expected = canonical.replace(
        'Path(__file__).resolve().parents[1] / "scripts"',
        "Path(__file__).resolve().parent",
    )
    assert expected != canonical, "canonical server lost its scripts/ path line"
    assert (PLUGIN / "cocm_billing_server.py").read_text() == expected, (
        "Plugin's vendored MCP server has drifted from mcp/cocm_billing_server.py "
        "(only the tracker import path may differ)."
    )


# ---------------------------------------------------------------------------
# Copilot-side mirrors (.github/skills, .github/agents, .vscode/mcp.json)
# ---------------------------------------------------------------------------

def _split_frontmatter(text: str) -> tuple[list[str], str]:
    head, body = text.split("\n---\n", 1)
    return head.splitlines(), body


def test_copilot_skill_is_byte_identical_to_plugin_skill():
    canonical = REPO / "plugins" / "medsync8-billing" / "skills" / "cocm-billing" / "SKILL.md"
    mirror = REPO / ".github" / "skills" / "cocm-billing" / "SKILL.md"
    assert mirror.read_bytes() == canonical.read_bytes(), (
        "Copilot skill mirror has drifted from the plugin skill: cp the plugin SKILL.md over it."
    )


def test_copilot_agent_matches_claude_agent_modulo_tools_line():
    claude_fm, claude_body = _split_frontmatter((REPO / ".claude" / "agents" / "billing-auditor.md").read_text())
    copilot_fm, copilot_body = _split_frontmatter((REPO / ".github" / "agents" / "billing-auditor.agent.md").read_text())
    assert copilot_body == claude_body, "billing-auditor agent bodies differ between Claude and Copilot copies"
    assert [ln for ln in claude_fm if not ln.startswith("tools:")] == copilot_fm, (
        "agent frontmatter may differ only by the Claude-specific tools: line"
    )
    assert not any(ln.startswith("tools:") for ln in copilot_fm)


def test_vscode_mcp_registration_matches_claude_registration():
    import json
    claude = json.loads((REPO / ".mcp.json").read_text())["mcpServers"]["medsync8-billing"]
    vscode = json.loads((REPO / ".vscode" / "mcp.json").read_text())["servers"]["medsync8-billing"]
    assert vscode["type"] == "stdio"
    assert (vscode["command"], vscode["args"]) == (claude["command"], claude["args"])
