<div align="center">

<h1><img src="docs/brand/logo.png" alt="Kitsmith" width="320"></h1>

**From an idea to a LEGO® kit you can actually buy and build.**

Describe a scene or share a picture with your AI agent. Kitsmith turns it into a checked brick model made of parts that stores have in stock, fills the carts and writes the building manual.

[![CI](https://github.com/eliranchayo/kitsmith/actions/workflows/ci.yml/badge.svg)](https://github.com/eliranchayo/kitsmith/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![Windows | macOS | Linux](https://img.shields.io/badge/runs%20on-Windows%20%7C%20macOS%20%7C%20Linux-555)
[![MIT licence](https://img.shields.io/badge/licence-MIT-2ea44f)](LICENSE)

[Get started](#get-started) · [What you get](#what-you-get) · [Example](#an-example-from-idea-to-manual) · [Kit page](#your-kit-page) · [Mosaics](#mosaics) · [Good at](#good-at-and-not-for) · [Agents](#works-with-your-agent) · [Guide](docs/GUIDE.md) · [FAQ](#faq)

<img src="docs/images/kit-page.gif" alt="The kit page: the reading corner built step by step in 3D, then the Buy and Parts tabs" width="100%">

</div>

## Get started

**With your agent.** Open Claude Code, Cursor, Codex or Copilot in an empty folder and paste:

```text
Set up Kitsmith for me by following https://github.com/eliranchayo/kitsmith/blob/main/docs/AGENT-SETUP.md,
then help me design my first LEGO kit.
```

Your agent installs it, asks for your country and starts the interview.

**By hand.** You need [uv](https://docs.astral.sh/uv/) (it brings its own Python):

```
uv tool install --python 3.12 git+https://github.com/eliranchayo/kitsmith
kitsmith setup                       # parts library, headless browser, Brick Owl key
kitsmith new my-kits --country DE    # agent files, MCP config, a first scene
```

Then open `my-kits` in your agent and say what you'd like to build.

Either way you need a free [Brick Owl](https://www.brickowl.com) account. You save its key yourself, in a file on your computer, never in the chat.

## What you get

<img src="docs/images/hero.png" alt="A reading-corner model next to its manual: cover, sorting sheet by store, and a step page with a pointer" width="100%">

- 🧱 **A model that holds together.** Real parts only, checked by code: no collisions, nothing floating, every step buildable in order. The AI never makes up a part, a colour or a placement.
- 🛒 **Parts that are in stock.** Live Brick Owl stock in your country. A brick you can't see changes colour on its own; anything you'd see is your call.
- ✅ **Carts that add up.** One wanted list per store, totalled against the parts list before you get it.
- 🖥️ **A kit page.** One file that opens in any browser, offline: the model in 3D step by step, a cart button per store, a parts checklist.
- 📖 **A manual.** Cover, sorting sheets, bag labels, minifig pages and step pages with a pointer on each new part. A4 to print, landscape to read on screen.
- 📦 **An order check.** After checkout Kitsmith compares your order with the plan and rebuilds the manual from what you bought.

## An example: from idea to manual

The [reading corner](examples/reading-corner/), start to finish. Its stock comes from made-up stores, so it runs offline.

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
<td><img src="docs/images/reading-corner-right34.png" alt="Render of the reading corner from the right"><br><sub>Checked model, 8 x 8 studs, 12 steps, 3 bags</sub></td>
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

Run it yourself:

```
kitsmith build examples/reading-corner --offline-fixtures examples/reading-corner/offline-stock.json
```

### More examples

Every example has its kit page online: turn the model in 3D and step through the build. [See them all](https://eliranchayo.github.io/kitsmith/).

| [Kitsmith logo](examples/kitsmith-logo/) | [Kitsmith logo mosaic](examples/kitsmith-logo-mosaic/) | [Reading corner](examples/reading-corner/) |
|---|---|---|
| <img src="docs/images/kitsmith-logo-front34.png" alt="The Kitsmith anvil as a standing brick sign" width="260"> | <img src="docs/images/kitsmith-logo-mosaic.png" alt="The Kitsmith logo as a tile mosaic" width="260"> | <img src="docs/images/reading-corner-front34.png" alt="Reading corner" width="260"> |
| 342 pieces, 60 steps | 80 x 48 studs, 15 plates, 3,855 pieces | 49 pieces, 12 steps, 3 bags, a seated minifig |
| [Open the kit page](https://eliranchayo.github.io/kitsmith/kitsmith-logo/kit.html) | [Open the kit page](https://eliranchayo.github.io/kitsmith/kitsmith-logo-mosaic/kit.html) | [Open the kit page](https://eliranchayo.github.io/kitsmith/reading-corner/kit.html) |

| [Bus stop](examples/bus-stop/) | [Park bench](examples/bench/) | [Sunset mosaic](examples/sunset-mosaic/) |
|---|---|---|
| <img src="docs/images/bus-stop-front34.png" alt="Bus stop" width="260"> | <img src="docs/images/bench-front34.png" alt="Park bench" width="260"> | <img src="docs/images/sunset-mosaic.png" alt="A 32 x 32 sunset mosaic" width="260"> |
| 18 pieces, 7 steps, 2 bags, a minifig | 7 pieces, 3 steps | 32 x 32 studs, 4 plates, 1,028 pieces |
| [Open the kit page](https://eliranchayo.github.io/kitsmith/bus-stop/kit.html) | [Open the kit page](https://eliranchayo.github.io/kitsmith/bench/kit.html) | [Open the kit page](https://eliranchayo.github.io/kitsmith/sunset-mosaic/kit.html) |

## Your kit page

Every build writes `out/kit.html`, one file with everything inside. Open it first after a build.

<img src="docs/images/reading-corner-kit-build.png" alt="The kit page: the reading corner at step 6 in 3D, the parts to add in a callout, the step controls" width="100%">

| Buy the parts | Sort your parts |
|---|---|
| <img src="docs/images/reading-corner-kit-buy.png" alt="Buy tab: one cart button per store and the order total"> | <img src="docs/images/reading-corner-kit-parts.png" alt="Parts tab: a card per part with a tick box"> |

- **Build:** step through the model in 3D. New parts drop in with an arrow on them; arrow keys work too.
- **Buy the parts:** one button per store puts its parts in your Brick Owl cart.
- **Parts list:** tick each part as you sort it. Your step and ticks stay saved in the browser.
- **The last step** turns the model and saves a picture to share:

<img src="docs/images/reading-corner-kit-picture.png" alt="The saved picture: the finished reading corner with a footer that says Built with love using Kitsmith" width="420">

`out/showcase/kit.html` is the same page without the carts, to share or put on a website.

## Mosaics

Give Kitsmith a picture and it lays it out on 16 x 16 plates, one 1 x 1 piece a pixel. It checks stock first: it picks the piece (square tile, round tile, round plate or plate) and the colours the stores in your country have, and swaps a colour they're short of for the nearest one they have. The manual has a colour chart for every 4 rows.

```
kitsmith mosaic sunset.png my-sunset --width 32
kitsmith build my-sunset
```

| [Sunset mosaic](examples/sunset-mosaic/) | A chart page |
|---|---|
| <img src="docs/images/sunset-mosaic.png" alt="A 32 x 32 sunset mosaic in tiles" width="360"> | <img src="docs/images/sunset-mosaic-chart.png" alt="The colour chart for 4 rows of plate 1" width="300"> |
| 32 x 32 studs, 4 plates, 10 colours | The rows to lay now are numbered; earlier rows are faded |

## Good at, and not for

Kitsmith builds small, with real bricks, so bold and simple shapes work best.

**Good at**

- Logos, symbols and short words, standing on a plate
- Small scenes: a reading corner, a bus stop, a desk, a shop front
- Chunky objects: a bench, a mug, a little house, a car
- A gift built around one thing people will recognise: a colour, a badge, a shape
- Flat mosaics of pixel art, logos and bold graphics

**Not for**

- Faces and portraits. A small kit can't hold a likeness. Put people in as minifigures instead.
- Photo-real detail, smooth curves, or models of hundreds of pieces. Models fit in 32 x 32 studs; mosaics go up to 96 studs wide.
- Photo mosaics that look like the photo. A photo comes out as a rough, poster-like picture.

## How it works

<img src="docs/images/how-it-works.png" alt="Five steps: 1 Idea, 2 Model, 3 Parts, 4 Manual, 5 Build" width="100%">

You and your agent decide what to make and how it looks. Kitsmith's code handles everything that has to be right: parts, collisions, step order, stock, carts and the manual.

When a part can't be bought you get the options in this order: another colour that's in stock, a redesign of that spot, stores in other countries, or a "buy elsewhere" list. Kitsmith never picks a visible change for you.

## Works with your agent

| Agent | How it connects |
|---|---|
| Claude Code | `.mcp.json` and `CLAUDE.md`, written by `kitsmith new` |
| Cursor | `.cursor/mcp.json` and `AGENTS.md` |
| VS Code (Copilot agent mode) | `.vscode/mcp.json` and `AGENTS.md` |
| Codex and others | the MCP server `kitsmith mcp`, plus `AGENTS.md` |
| Claude apps | `kitsmith skill`, then upload the skill zip |

No MCP? Every tool is also a command: `kitsmith check`, `render`, `build`, `order-check` and so on.

## FAQ

**What does it cost?** Kitsmith is free and open source (MIT). Brick Owl accounts are free. You pay the stores for the parts and the shipping, and the Buy tab shows the total before you check out.

**Does it work in my country?** Yes. Set your country code (`--country US`, `DE`, `IL`...) and Kitsmith uses stores that ship to you, starting with stores in your country.

**Are these real LEGO parts?** Yes. Every part is a real LEGO part, bought from Brick Owl sellers, new or used, whichever you choose.

**Does my AI agent see my Brick Owl key?** No. The key stays in a config file on your computer and never passes through the chat.

**Is it safe to open a kit someone sent me?** Only if you trust them. A kit's `scene.py` is a Python script, and opening the kit runs it, like any script you download.

**Can I use BrickLink instead?** Not yet. Kitsmith finds stock and fills carts on Brick Owl only.

**How do I hear about updates?** Kitsmith checks GitHub for a new release once a day and tells you after a command; your agent mentions it too. `KITSMITH_NO_UPDATE_CHECK=1` turns it off.

**Is this made by the LEGO Group?** No. See the note at the bottom.

## Documentation

- [User guide](docs/GUIDE.md): install, the Brick Owl key, every phase, notices, troubleshooting
- [Agent instructions](src/kitsmith/agent/AGENTS.md): what your agent follows
- API reference: `kitsmith api` (or `python -m kitsmith`)
- [Contributing](CONTRIBUTING.md): set up, run the checks, send a pull request

## Built with

- [BrickLayer](https://github.com/AvaLovelace1/brickwright) (`bricklayer-sdk`, MIT): parts, connections and the check engine
- [Brick Owl](https://www.brickowl.com) API: stock and orders
- [LDraw parts library](https://library.ldraw.org) (CC BY 4.0): part shapes
- [three.js](https://threejs.org) (MIT): renders and the kit page
- [Plus Jakarta Sans](https://github.com/tokotype/PlusJakartaSans) (SIL Open Font License): the kit page and the manual

---

<sub>LEGO® is a trademark of the LEGO Group, which does not sponsor, authorize, or endorse this project.</sub>
