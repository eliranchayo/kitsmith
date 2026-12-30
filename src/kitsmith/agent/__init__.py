"""Agent files: AGENTS.md for any agent, the same text as a Claude skill, and a new workspace to start in."""

from __future__ import annotations

import json
import re
import shutil
import sys
import zipfile
from importlib.resources import files
from pathlib import Path

SKILL_DESCRIPTION = (
    "Design a LEGO® kit from an idea or a reference picture (a film scene, an everyday moment, a portrait), "
    "then check live Brick Owl stock, make carts per store and print a building manual. Use when the user wants "
    "to make, design or buy a brick model, vignette or MOC with Kitsmith."
)

STARTER_SCENE = '''"""{name}: start here. build() returns the model; Kitsmith checks, renders and prices it."""

import bricklayer as bl


def build() -> bl.LegoBuild:
    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0), name="base")
    m.add_step()
    m.add(bl.brick(2, 2, 1, bl.Color.RED), (3, 3, bl.PLATE), name="first_brick")
    return m
'''

STARTER_KIT = '''name = "{name}"
country = "{country}"      # ship to; stores in this country are used first
mode = "fewest"         # fewest | cheapest | fastest
bags = [0]              # one bag; ask the user before splitting into bags
size_labels = false     # part sizes ("2 x 4") in the steps, only if the user asks
abroad = false          # also use stores in other countries (only after the user says yes)
pinned_stores = []
excluded_stores = []
'''


def instructions() -> str:
    return files("kitsmith.agent").joinpath("AGENTS.md").read_text(encoding="utf-8")


def mcp_command() -> dict:
    """How an MCP client starts this Kitsmith: the installed `kitsmith` command, else this Python."""
    exe = shutil.which("kitsmith")
    if exe:
        return {"command": exe, "args": ["mcp"]}
    return {"command": sys.executable, "args": ["-m", "kitsmith", "mcp"]}


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "my-kit"


HEADER = "# Kitsmith: instructions for the agent"  # first line of every AGENTS.md Kitsmith writes


def refresh_instructions(folder: Path) -> bool:
    """Replace `folder/AGENTS.md` with this version's text when an older Kitsmith wrote it, so an update needs no
    step from the user. A file the user wrote (any other first line) is never touched. True when it was rewritten."""
    path = Path(folder) / "AGENTS.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    if not text.startswith(HEADER) or text == instructions():
        return False
    path.write_text(instructions(), encoding="utf-8", newline="\n")
    return True


def new_workspace(folder: Path, name: str = "My kit", country: str = "IL") -> list[tuple[Path, bool]]:
    """Write the agent files and a first scene. Existing files are left alone, except an AGENTS.md from an older
    Kitsmith, which is refreshed. Returns (path, written)."""
    folder.mkdir(parents=True, exist_ok=True)
    refresh_instructions(folder)
    servers = {"mcpServers": {"kitsmith": mcp_command()}}
    scene = folder / _slug(name)
    todo = {
        folder / "AGENTS.md": instructions(),
        folder / "CLAUDE.md": "@AGENTS.md\n",
        folder / ".mcp.json": json.dumps(servers, indent=2) + "\n",
        folder / ".cursor" / "mcp.json": json.dumps(servers, indent=2) + "\n",
        folder / ".vscode" / "mcp.json": json.dumps({"servers": {"kitsmith": {"type": "stdio", **mcp_command()}}},
                                                    indent=2) + "\n",
        scene / "scene.py": STARTER_SCENE.format(name=name),
        scene / "kit.toml": STARTER_KIT.format(name=name.replace('"', "'"), country=country.upper()),
    }
    done = []
    for path, text in todo.items():
        if path.exists():
            done.append((path, False))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        done.append((path, True))
    return done


def write_skill(out_dir: Path) -> Path:
    """kitsmith-skill.zip with kitsmith/SKILL.md (for Claude apps that take uploaded skills)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    body = f"---\nname: kitsmith\ndescription: {SKILL_DESCRIPTION}\n---\n\n{instructions()}"
    folder = out_dir / "kitsmith"
    folder.mkdir(exist_ok=True)
    (folder / "SKILL.md").write_text(body, encoding="utf-8", newline="\n")
    z = out_dir / "kitsmith-skill.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.write(folder / "SKILL.md", "kitsmith/SKILL.md")
    return z
