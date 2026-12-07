"""Notes whose permalink starts with the Cloud personal workspace (`personal/<project>/…`).

The Cloud personal workspace wrote such permalinks, and a local host keeps them as stored.
Routing strips the project prefix a caller wrote and a host without a workspace adds none,
so the short form never equalled the stored row. These run the real ASGI stack through the
shared `client` fixture.
"""

from typing import Any

import pytest
from fastmcp.exceptions import ToolError

from basic_memory.mcp.tools import bm_delete, bm_edit, bm_move, bm_read, bm_search, bm_write
from basic_memory.workspace_context import workspace_permalink_context


async def write_old_note(project: str, permalink: str, file_path: str) -> dict[str, Any]:
    """A note whose frontmatter keeps the permalink the Cloud workspace gave it."""
    result = await bm_write(
        identifier=file_path,
        content=f"---\npermalink: {permalink}\n---\n# Bug fix\n\nThe fix in tax costs",
        project=project,
        output_format="json",
    )
    assert isinstance(result, dict)
    assert result["permalink"] == permalink
    return result


async def read_json(identifier: str, project: str) -> dict[str, Any]:
    result = await bm_read(identifier, project=project, output_format="json")
    assert isinstance(result, dict)
    return result


@pytest.mark.asyncio
@pytest.mark.parametrize("tail", ["tasks/bug-fix", "tasks/bug-fix-tax-costs.py"])
async def test_read_by_short_and_qualified_permalink(client, test_project, tail):
    project = test_project.name
    permalink = f"personal/{test_project.permalink}/{tail}"
    await write_old_note(project, permalink, "projekte/aufgaben/Bug fix.md")

    for identifier in (
        permalink,
        tail,
        f"{test_project.permalink}/{tail}",
        f"memory://{permalink}",
        f"memory://{tail}",
    ):
        payload = await read_json(identifier, project)
        assert payload["permalink"] == permalink, identifier
        assert payload["content"].rstrip().endswith("The fix in tax costs"), identifier


@pytest.mark.asyncio
async def test_search_one_note_by_its_short_permalink(client, test_project):
    project = test_project.name
    permalink = f"personal/{test_project.permalink}/tasks/bug-fix"
    await write_old_note(project, permalink, "projekte/aufgaben/Bug fix.md")

    row = await bm_search(
        query="tax", identifier="tasks/bug-fix", project=project, output_format="json"
    )
    assert isinstance(row, dict)
    assert row["file_path"].endswith("projekte/aufgaben/Bug fix.md")
    assert row["match_count"] >= 1


@pytest.mark.asyncio
async def test_edit_move_and_delete_name_the_note_by_its_short_permalink(client, test_project):
    project = test_project.name
    permalink = f"personal/{test_project.permalink}/tasks/bug-fix"
    await write_old_note(project, permalink, "projekte/aufgaben/Bug fix.md")

    edited = await bm_edit(
        identifier="tasks/bug-fix",
        command="append",
        content="Appended by short permalink",
        project=project,
        output_format="json",
    )
    assert isinstance(edited, dict)
    assert edited["file_path"] == "projekte/aufgaben/Bug fix.md"

    moved = await bm_move(
        identifier="tasks/bug-fix",
        destination="elsewhere/Other name.md",
        project=project,
        output_format="json",
    )
    assert isinstance(moved, dict)
    assert moved["file_path"].endswith("elsewhere/Other name.md")
    after_move = await read_json("elsewhere/Other name.md", project)
    assert "Appended by short permalink" in after_move["content"]

    deleted = await bm_delete(
        identifier=after_move["permalink"], project=project, output_format="json"
    )
    assert isinstance(deleted, dict)
    assert deleted["file_path"].endswith("elsewhere/Other name.md")
    with pytest.raises(ToolError, match="^NOT_FOUND"):
        await bm_read("elsewhere/Other name.md", project=project)


@pytest.mark.asyncio
async def test_delete_names_the_old_workspace_note_by_its_short_permalink(client, test_project):
    project = test_project.name
    permalink = f"personal/{test_project.permalink}/tasks/bug-fix"
    await write_old_note(project, permalink, "projekte/aufgaben/Bug fix.md")

    deleted = await bm_delete(identifier="tasks/bug-fix", project=project, output_format="json")
    assert isinstance(deleted, dict)
    assert deleted["file_path"].endswith("projekte/aufgaben/Bug fix.md")


@pytest.mark.asyncio
async def test_a_qualified_identifier_with_a_project_id_keeps_the_file_path_note(
    client, test_project
):
    """With the project given as UUID the prefix reaches the resolver unstripped: the note
    whose file is `tasks/x.md` still wins over another note's old workspace permalink."""
    project = test_project.external_id
    prefix = test_project.permalink
    await bm_write(
        identifier="tasks/x.md",
        content="---\npermalink: custom-x\n---\n# A\n\nfile note",
        project=project,
        output_format="json",
    )
    await write_old_note(project, f"personal/{prefix}/tasks/x", "archive/b.md")

    for identifier in ("tasks/x", f"{prefix}/tasks/x"):
        payload = await read_json(identifier, project)
        assert payload["file_path"] == "tasks/x.md", identifier


@pytest.mark.asyncio
async def test_writing_a_short_path_does_not_overwrite_the_old_workspace_note(client, test_project):
    """`bm_write` picks the owner of a path from other candidates; the old form stays out."""
    project = test_project.name
    permalink = f"personal/{test_project.permalink}/tasks/bug-fix"
    await write_old_note(project, permalink, "projekte/aufgaben/Bug fix.md")

    created = await bm_write(
        identifier="tasks/bug-fix.md",
        content="# Other\n\nA different note",
        project=project,
        output_format="json",
    )
    assert isinstance(created, dict)
    assert created["file_path"] == "tasks/bug-fix.md"
    original = await read_json(permalink, project)
    assert original["content"].rstrip().endswith("The fix in tax costs")


@pytest.mark.asyncio
async def test_a_workspace_route_does_not_reach_the_old_workspace_note(client, test_project):
    project = test_project.name
    permalink = f"personal/{test_project.permalink}/tasks/bug-fix"
    await write_old_note(project, permalink, "projekte/aufgaben/Bug fix.md")

    with workspace_permalink_context("team-paul", "organization"):
        with pytest.raises(ToolError, match="^NOT_FOUND"):
            await bm_read("tasks/bug-fix", project=project)
