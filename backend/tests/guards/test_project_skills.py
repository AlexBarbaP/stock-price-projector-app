"""Project skills and role agents exist, have frontmatter, set no Fable model (spec 00e)."""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SKILLS = ["spec", "plan", "build", "milestone", "status"]
AGENTS = ["explorer", "implementer", "reviewer", "doc-writer", "milestone-reviewer"]
MODELS = {"opus", "sonnet", "haiku"}


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text()
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, f"{path} has no frontmatter"
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


@pytest.mark.parametrize("name", SKILLS)
def test_skill_has_frontmatter(name: str) -> None:
    fields = frontmatter(REPO / ".claude" / "skills" / name / "SKILL.md")
    assert fields["name"] == name
    assert fields["description"]


@pytest.mark.parametrize("name", AGENTS)
def test_agent_has_frontmatter_and_known_model(name: str) -> None:
    fields = frontmatter(REPO / ".claude" / "agents" / f"{name}.md")
    assert fields["name"] == name
    assert fields["description"]
    assert fields["tools"]
    assert fields["model"] in MODELS


def test_reviewers_cannot_edit() -> None:
    for name in ("reviewer", "milestone-reviewer"):
        tools = frontmatter(REPO / ".claude" / "agents" / f"{name}.md")["tools"]
        assert not {"Write", "Edit"} & {t.strip() for t in tools.split(",")}


def test_no_fable_model_is_set() -> None:
    files = [
        *(REPO / ".claude" / "skills").rglob("*.md"),
        *(REPO / ".claude" / "agents").glob("*.md"),
        *(REPO / "docs" / "agents").glob("*.md"),
    ]
    for path in files:
        for line in path.read_text().splitlines():
            assert not re.search(r"model\s*[:=].*fable", line, re.IGNORECASE), f"{path}: {line}"
