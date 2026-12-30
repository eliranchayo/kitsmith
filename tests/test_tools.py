import bricklayer as bl
import pytest

from kitsmith.errors import KitsmithError
from kitsmith.tools import is_printed, missing_parts, part_search


@pytest.mark.parametrize("pid", ["3039p16", "3039pt2", "3039pc1", "3039d01", "3626bpr01", "3001pb05"])
def test_printed_ids_left_out(pid):
    try:
        spec = bl.PartSpec(pid)
    except Exception:
        pytest.skip(f"{pid} not in this BrickLayer catalog")
    assert is_printed(spec)


@pytest.mark.parametrize("pid", ["3001", "3039", "3062b", "15068", "3040b", "973"])
def test_plain_ids_kept(pid):
    assert not is_printed(bl.PartSpec(pid))


def test_search_fills_limit_with_plain_parts():
    hits = part_search("brick 1 x 2", limit=4)
    assert len(hits) == 4 and hits[0]["ldraw_id"] == "3004"
    assert part_search("slope 2 x 2", printed=True, limit=20) != part_search("slope 2 x 2", limit=20)


def test_missing_specs_add_up(bench_dir):
    from kitsmith.scene import load_scene

    scene = load_scene(bench_dir)
    assert missing_parts(scene, ["3005:70:2", "3005:70:1", "3062b:46:1"]) == {("3005", 70): 3, ("3062b", 46): 1}
    assert missing_parts(scene, ["3005:Light Bluish Gray:1", "3005:light-bluish-gray:1"]) == {("3005", 71): 2}
    with pytest.raises(KitsmithError, match="ID:COLOUR:QTY"):
        missing_parts(scene, ["3005-70"])
    with pytest.raises(KitsmithError, match="Unknown colour"):
        missing_parts(scene, ["3005:Plaid:1"])


def test_new_workspace_is_ready_and_keeps_files(tmp_path):
    import json

    from kitsmith.agent import instructions, new_workspace
    from kitsmith.gate import check
    from kitsmith.scene import load_scene

    ws = tmp_path / "ws"
    done = dict(new_workspace(ws, name="Sofa Night", country="de"))
    assert all(done.values())
    assert (ws / "AGENTS.md").read_text(encoding="utf-8") == instructions()
    assert (ws / "CLAUDE.md").read_text(encoding="utf-8").strip() == "@AGENTS.md"
    assert json.loads((ws / ".mcp.json").read_text())["mcpServers"]["kitsmith"]["args"][-1] == "mcp"
    scene = load_scene(ws / "sofa-night")
    assert scene.kit.country == "DE" and not scene.kit.abroad and check(scene.model).ok
    (ws / "AGENTS.md").write_text("mine", encoding="utf-8")
    again = dict(new_workspace(ws, name="Sofa Night"))
    assert again[ws / "AGENTS.md"] is False and (ws / "AGENTS.md").read_text() == "mine"


def test_skill_zip_has_frontmatter(tmp_path):
    import zipfile

    from kitsmith.agent import write_skill

    with zipfile.ZipFile(write_skill(tmp_path)) as z:
        text = z.read("kitsmith/SKILL.md").decode("utf-8")
    assert text.startswith("---\nname: kitsmith\ndescription: ") and "## 4. Build the kit" in text


REJECTED = "Brick Owl rejected the key. Run: kitsmith setup"


@pytest.mark.parametrize(("verdict", "code", "says"), [("ok", 0, "accepted"), (REJECTED, 2, "rejected")])
def test_setup_saves_and_checks_key(tmp_path, monkeypatch, capsys, verdict, code, says):
    from kitsmith import cli

    monkeypatch.setenv("KITSMITH_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.delenv("KITSMITH_BRICKOWL_KEY", raising=False)
    monkeypatch.setattr("kitsmith.ldraw_lib.ensure_ldraw_library", lambda: tmp_path / "ldraw")
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0})())
    monkeypatch.setattr(cli, "_verify_key", lambda: verdict)
    keyfile = tmp_path / "k.txt"
    keyfile.write_text("very-secret-key\n")
    assert cli.main(["setup", "--key-file", str(keyfile)]) == code
    out = capsys.readouterr().out
    assert says in out and "very-secret-key" not in out
    from kitsmith.config import load_config

    key = load_config().brickowl_key
    assert key is not None and key.reveal() == "very-secret-key"


def test_old_kitsmith_instructions_are_refreshed(tmp_path):
    """After an update, a workspace's AGENTS.md written by an older Kitsmith is replaced; the user does nothing."""
    from kitsmith.agent import instructions, new_workspace, refresh_instructions

    ws = tmp_path / "ws"
    new_workspace(ws, name="X")
    old = "# Kitsmith: instructions for the agent\n\nolder text\n"
    (ws / "AGENTS.md").write_text(old, encoding="utf-8")
    assert refresh_instructions(ws) is True
    assert (ws / "AGENTS.md").read_text(encoding="utf-8") == instructions()
    assert refresh_instructions(ws) is False  # already current


def test_users_own_agents_file_is_never_touched(tmp_path):
    from kitsmith.agent import refresh_instructions

    (tmp_path / "AGENTS.md").write_text("# My own rules\n", encoding="utf-8")
    assert refresh_instructions(tmp_path) is False
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# My own rules\n"
    assert refresh_instructions(tmp_path / "nothing-here") is False


def test_new_refreshes_old_kitsmith_instructions(tmp_path):
    from kitsmith.agent import instructions, new_workspace

    ws = tmp_path / "ws"
    new_workspace(ws, name="X")
    (ws / "AGENTS.md").write_text("# Kitsmith: instructions for the agent\n\nolder\n", encoding="utf-8")
    new_workspace(ws, name="X")
    assert (ws / "AGENTS.md").read_text(encoding="utf-8") == instructions()
