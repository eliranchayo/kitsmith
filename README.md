<div align="center">

<h1><img src="docs/brand/logo.png" alt="Kitsmith" width="240"></h1>

**From an idea to a LEGO® kit you can actually buy and build.**

Describe a scene or share a photo with your AI agent. Kitsmith turns it into a checked brick model built from parts real stores have in stock, writes the carts, and prints a building manual.

[![CI](https://github.com/eliranchayo/kitsmith/actions/workflows/ci.yml/badge.svg)](https://github.com/eliranchayo/kitsmith/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![Windows | macOS | Linux](https://img.shields.io/badge/runs%20on-Windows%20%7C%20macOS%20%7C%20Linux-555)
![MCP](https://img.shields.io/badge/agents-MCP%20%2B%20AGENTS.md-8A2BE2)
[![MIT licence](https://img.shields.io/badge/licence-MIT-2ea44f)](LICENSE)

[Kickstart](#-kickstart-paste-this-into-your-agent) · [Good at](#what-kitsmith-is-good-at-and-what-it-isnt) · [How it works](#how-it-works) · [Kit page](#your-kit-page) · [Example](#from-idea-to-manual-an-example) · [User guide](docs/GUIDE.md)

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
- 🖥️ **A kit page.** One file you open in any browser, no internet needed: turn the model in 3D step by step, one cart button per store, a parts checklist for sorting, light and dark mode.
- 📖 **A real manual.** Cover, sorting sheets by store and by bag, bag labels, a page for each new bag, minifig pages, and step pages with a pointer on every new part (small steps share a page). A4 to print, landscape to read on screen.
- 📦 **Checks what arrived.** After checkout, Kitsmith compares your order with the plan and rebuilds the manual from what you actually bought.

## What Kitsmith is good at (and what it isn't)

Kitsmith builds with real bricks at a small scale, so it does best with bold, simple shapes.

**Good at**

- Logos, symbols and short words, standing on a plate
- Small scenes: a reading corner, a bus stop, a desk, a shop front
- Chunky objects: a bench, a mug, a little house, a car
- A gift built around one thing people will recognise: a colour, a badge, a shape
- Flat mosaics from pixel art, logos and bold graphics: 1 x 1 tiles on 16 x 16 plates, with a colour chart per plate

**Not for**

- Faces and portraits. A close-up photo of your family won't become a recognisable likeness: a face needs far more detail than a small kit has. Put people in as minifigures instead.
- Photo-real detail, smooth curves, or large models with hundreds of pieces
- Photo mosaics that look like the photo. A mosaic of a photo comes out as a rough, poster-like picture, not a likeness.

The model examples below run from 7 to 49 pieces, which is where Kitsmith is tested most; the mosaic example has 1,028.

## How it works

<img src="docs/images/how-it-works.png" alt="Five steps: 1 Idea, 2 Model, 3 Parts, 4 Manual, 5 Build" width="100%">

You and your agent own the creative part: what to make and how it looks. Kitsmith's code owns everything that has to be right: parts, collisions, step order, stock, carts and the manual.

When a part can't be bought, you get the options in this order: another colour that's in stock, a redesign of that spot, stores in other countries, or a "buy elsewhere" list. Kitsmith never picks a visible change for you.

## Your kit page

Every build writes `out/kit.html`: one file with everything inside, so it opens from your disk in any browser and works offline. It's the first thing to open after a build.

<img src="docs/images/reading-corner-kit-build.png" alt="The kit page: the reading corner at step 6 in 3D, the parts to add in a callout, the step controls" width="100%">

| Buy the parts | Sort your parts | Dark mode | On a phone |
|---|---|---|---|
| <img src="docs/images/reading-corner-kit-buy.png" alt="Buy tab: one cart button per store and the order total"> | <img src="docs/images/reading-corner-kit-parts.png" alt="Parts tab: a card per part with a tick box"> | <img src="docs/images/reading-corner-kit-dark.png" alt="The kit page in dark mode"> | <img src="docs/images/reading-corner-kit-phone.png" alt="The kit page on a phone" width="160"> |

- **Build:** step through the model in 3D. Earlier bricks fade, new ones drop in with an arrow on them, and you can zoom in on just the new parts. Arrow keys work too.
- **Buy the parts:** one button per store puts that store's parts in your Brick Owl cart. The page remembers which stores you've done.
- **Parts list:** tick each part as you sort it. Your step and your ticks are saved in the browser.
- **The finished step** turns the model and lets you save a picture to share:

<img src="docs/images/reading-corner-kit-picture.png" alt="The saved picture: the finished reading corner with a footer that says Built with love using Kitsmith" width="420">

`out/showcase/kit.html` is the same page without carts, to share or put on a website.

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
<td><img src="docs/images/reading-corner-page-steps-last.png" alt="The last steps of the manual"><br><sub>Cover, sorting sheets, bag labels and pages, minifig, steps</sub></td>
</tr>
</table>

<details>
<summary><b>More pages from the manual</b></summary>
<br>

| Cover | Two small steps | Open a new bag | Minifigure | Final page |
|---|---|---|---|---|
| <img src="docs/images/reading-corner-page-cover.png" alt="Cover"> | <img src="docs/images/reading-corner-page-steps-first.png" alt="Steps 1 and 2 on one page"> | <img src="docs/images/reading-corner-page-bag.png" alt="Open bag 1"> | <img src="docs/images/reading-corner-page-minifig.png" alt="Minifigure page"> | <img src="docs/images/reading-corner-page-final.png" alt="Final page"> |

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

### A mosaic

Give Kitsmith a picture and it lays it out in 1 x 1 tiles on 16 x 16 plates, one tile a pixel, in tile colours that
stores stock. The manual has a colour chart for each plate instead of steps.

```
kitsmith mosaic sunset.png my-sunset --width 32
kitsmith build my-sunset
```

| [Sunset mosaic](examples/sunset-mosaic/) | One plate's chart |
|---|---|
| <img src="docs/images/sunset-mosaic.png" alt="A 32 x 32 sunset mosaic in tiles" width="360"> | <img src="docs/images/sunset-mosaic-chart.png" alt="The colour chart for plate 1 of 4" width="300"> |
| 32 x 32 studs, 4 plates, 10 colours | Each square has its tile's colour and number |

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
- [three.js](https://threejs.org) (MIT): renders and the kit page
- [Plus Jakarta Sans](https://github.com/tokotype/PlusJakartaSans) and [Fredoka](https://github.com/hafontia/Fredoka-One) (SIL Open Font License): the kit page, the manual and the logo

---

<sub>LEGO® is a trademark of the LEGO Group, which does not sponsor, authorize, or endorse this project.</sub>
