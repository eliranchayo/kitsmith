<div align="center">

# Kitsmith

**From an idea to a LEGO® kit you can actually buy and build.**

Describe a scene or share a photo with your AI agent. Kitsmith turns it into a checked brick model built from parts real stores have in stock, writes the carts, and prints a building manual.

[![CI](https://github.com/eliranchayo/kitsmith/actions/workflows/ci.yml/badge.svg)](https://github.com/eliranchayo/kitsmith/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![Windows | macOS | Linux](https://img.shields.io/badge/runs%20on-Windows%20%7C%20macOS%20%7C%20Linux-555)
![MCP](https://img.shields.io/badge/agents-MCP%20%2B%20AGENTS.md-8A2BE2)
[![MIT licence](https://img.shields.io/badge/licence-MIT-2ea44f)](LICENSE)

[Kickstart](#-kickstart-paste-this-into-your-agent) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Example](#from-idea-to-manual-an-example) · [User guide](docs/GUIDE.md)

<img src="docs/images/hero.png" alt="A reading-corner model next to its manual: cover, sorting sheet by store, and a step page with a pointer" width="100%">

</div>

## 🚀 Kickstart: paste this into your agent

Open Claude Code, Cursor, Codex or Copilot in an empty folder and paste:

```text
Set up Kitsmith for me by following https://github.com/eliranchayo/kitsmith/blob/main/docs/AGENT-SETUP.md,
then help me design my first LEGO kit.
```

Your agent installs it, asks your country, and starts the interview. You'll need a free [Brick Owl](https://www.brickowl.com) account; you save the key yourself, never in the chat. Prefer doing it by hand? See [Quick start](#quick-start).

## Why Kitsmith

Designing your own build is the fun part. Then comes the rest: which parts is it made of, which store has them in that colour, does the cart add up, and how does anyone build it without instructions? Kitsmith does all of that, and it never lets the AI make up a part, a colour or a placement.

- 🧱 **Real parts only.** Every model is built with [BrickLayer](https://github.com/AvaLovelace1/brickwright) and goes through a check gate: no collisions, nothing floating, every step buildable in order.
- 🛒 **Designed around stock.** Live [Brick Owl](https://www.brickowl.com) stock in your country. Hidden bricks change colour on their own; anything you'd see is asked first.
- ✅ **Carts that add up.** One wanted list per store, read back from disk and totalled against the parts list before you get them.
- 📖 **A real manual.** Cover, sorting sheets by store and by bag, bag labels, minifig pages, and step pages with a pointer on every new part. A4 to print, landscape to read on screen.
- 📦 **Checks what arrived.** After checkout, Kitsmith compares your order with the plan and rebuilds the manual from what you actually bought.

## How it works

<img src="docs/images/how-it-works.png" alt="Five steps: 1 Idea, 2 Model, 3 Parts, 4 Manual, 5 Build" width="100%">

You and your agent own the creative part: what to make and how it looks. Kitsmith's code owns everything that has to be right: parts, collisions, step order, stock, carts and the manual.

When a part can't be bought, you get the options in this order: another colour that's in stock, a redesign of that spot, stores in other countries, or a "buy elsewhere" list. Kitsmith never picks a visible change for you.

## From idea to manual: an example

The [reading corner](examples/reading-corner/) example, start to finish. Stock comes from made-up example stores, so it runs offline.

<table>
<tr>
<th width="25%">1. The idea</th>
<th width="25%">2. The model</th>
<th width="25%">3. The parts</th>
<th width="25%">4. The manual</th>
</tr>
<tr valign="top">
<td>

> *"A cosy reading corner on a quiet evening: someone in a blue armchair, a floor lamp, a bookshelf, a plant and a cup of tea."*

Your agent asks a few questions (size, the one thing that must be recognisable, your country) and writes the scene.

</td>
<td><img src="docs/images/reading-corner-right34.png" alt="Render of the reading corner from the right"><br><sub>Checked model, 8 x 8 studs, 8 steps, 3 bags</sub></td>
<td><img src="docs/images/reading-corner-page-sorting-top.png" alt="Sorting sheet by store"><br><sub>49 pieces from 2 stores, every one in a cart file</sub></td>
<td><img src="docs/images/reading-corner-page-step-8.png" alt="Step 8 of the manual"><br><sub>14 pages: cover, sorting, bag labels, minifig, steps</sub></td>
</tr>
</table>

<details>
<summary><b>More pages from the manual</b></summary>
<br>

| Cover | Minifigure | Bag labels | Final page |
|---|---|---|---|
| <img src="docs/images/reading-corner-page-cover.png" alt="Cover"> | <img src="docs/images/reading-corner-page-minifig.png" alt="Minifigure page"> | <img src="docs/images/reading-corner-page-labels.png" alt="Bag labels"> | <img src="docs/images/reading-corner-page-final.png" alt="Final page"> |

</details>

**5. The build:** a photo of the first kit ordered and built with Kitsmith goes here.

Run it yourself:

```
kitsmith build examples/reading-corner --offline-fixtures examples/reading-corner/offline-stock.json
```

### More examples

| [Park bench](examples/bench/) | [Bus stop](examples/bus-stop/) | [Reading corner](examples/reading-corner/) |
|---|---|---|
| <img src="docs/images/bench-front34.png" alt="Park bench" width="260"> | <img src="docs/images/bus-stop-front34.png" alt="Bus stop" width="260"> | <img src="docs/images/reading-corner-front34.png" alt="Reading corner" width="260"> |
| 7 pieces, 3 steps | 18 pieces, 6 steps, 2 bags, a minifig | 49 pieces, 8 steps, 3 bags, a seated minifig |

## Quick start

You need [uv](https://docs.astral.sh/uv/) (it brings its own Python) and a free [Brick Owl](https://www.brickowl.com) account.

```
uv tool install --python 3.12 git+https://github.com/eliranchayo/kitsmith
kitsmith setup                       # parts library, headless browser, Brick Owl key
kitsmith new my-kits --country DE    # agent files, MCP config, a first scene
```

Open `my-kits` in your agent and tell it what you'd like to build. The [user guide](docs/GUIDE.md) walks through every step.

## Works with your agent

| Agent | How it connects |
|---|---|
| Claude Code | `.mcp.json` and `CLAUDE.md`, written by `kitsmith new` |
| Cursor | `.cursor/mcp.json` and `AGENTS.md` |
| VS Code (Copilot agent mode) | `.vscode/mcp.json` and `AGENTS.md` |
| Codex and others | the MCP server `kitsmith mcp`, plus `AGENTS.md` |
| Claude apps | `kitsmith skill`, then upload the skill zip |

No MCP? Every tool is also a command (`kitsmith check`, `render`, `build`, `order-check`...). Your Brick Owl key stays in a config file on your computer and never passes through the chat.

## Documentation

- [User guide](docs/GUIDE.md): install, Brick Owl key, every phase, notices, troubleshooting
- [Agent instructions](src/kitsmith/agent/AGENTS.md): what your agent follows
- API reference: `kitsmith api` (or `python -m kitsmith`)

## Develop

```
uv sync
uv run kitsmith setup --no-key
sh scripts/check.sh                  # ruff, pyright, pytest
```

## Built with

- [BrickLayer](https://github.com/AvaLovelace1/brickwright) (MIT): parts, connections and the check engine
- [Brick Owl](https://www.brickowl.com) API: stock and orders
- [LDraw parts library](https://library.ldraw.org) (CC BY 4.0): part shapes
- [three.js](https://threejs.org) (MIT): renders

---

<sub>LEGO® is a trademark of the LEGO Group, which does not sponsor, authorize, or endorse this project.</sub>
