# Kitsmith user guide

Kitsmith turns an idea into a LEGO® kit you can buy and build. You talk to your AI agent (Claude Code, Cursor,
Codex, Copilot...). The agent designs the model with BrickLayer, and Kitsmith checks it, finds the parts in real
Brick Owl stores, writes one cart per store, and prints a building manual.

This guide covers everything from install to the box of parts on your table. If something goes wrong, jump to
[Troubleshooting](#troubleshooting).

- [1. What you need](#1-what-you-need)
- [2. Install](#2-install)
- [3. Brick Owl account and key](#3-brick-owl-account-and-key)
- [4. Renderer](#4-renderer)
- [5. Start a workspace and connect your agent](#5-start-a-workspace-and-connect-your-agent)
- [6. The phases, from idea to manual](#6-the-phases-from-idea-to-manual)
- [7. Settings in kit.toml](#7-settings-in-kittoml)
- [8. Notices and questions, explained](#8-notices-and-questions-explained)
- [9. After checkout: the order check](#9-after-checkout-the-order-check)
- [10. Commands](#10-commands)
- [Troubleshooting](#troubleshooting)

## 1. What you need

- Windows 10/11, macOS 13 or newer, or Linux.
- About 1 GB of free disk: the LDraw parts library (about 140 MB zipped, more unpacked) and a headless
  browser for renders and PDFs.
- An AI agent that can run tools: Claude Code, Cursor, Codex, VS Code with Copilot, or similar.
- A free Brick Owl account (section 3).
- Internet for setup and for live stock. Designing and rendering work offline once set up.

## 2. Install

Kitsmith installs with [uv](https://docs.astral.sh/uv/), which also brings the right Python. You don't need to
install Python yourself.

**Quickest:** paste this into your agent, and it does the steps below for you:

```text
Set up Kitsmith for me by following https://github.com/eliranchayo/kitsmith/blob/main/docs/AGENT-SETUP.md,
then help me design my first LEGO kit.
```

By hand:

1. Install uv (once):
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`

   Close and reopen the terminal afterwards.
2. Install Kitsmith:

   ```
   uv tool install --python 3.12 git+https://github.com/eliranchayo/kitsmith
   ```

3. Run setup:

   ```
   kitsmith setup
   ```

   Setup does three things, and it is safe to run again at any time:
   1. Downloads the LDraw parts library (the 3D shapes of every part) into your user data folder.
   2. Installs a headless Chromium (used to draw renders and the manual PDF; no window ever opens).
   3. Asks for your Brick Owl key (next section) and checks it with Brick Owl.

4. Check: `kitsmith status` lists what is set up. It never shows the key.

To update later, run the install command again with `--reinstall`:
`uv tool install --python 3.12 --reinstall git+https://github.com/eliranchayo/kitsmith`.

Kitsmith tells you when a new release is out: once a day it asks GitHub for the latest version (nothing about you
is sent) and prints one line after a command, and your agent mentions it in the chat. To turn it off, set the
environment variable `KITSMITH_NO_UPDATE_CHECK=1`.

## 3. Brick Owl account and key

Kitsmith reads live stock and, after you buy, your own orders. It never buys anything for you and never
places an order.

1. Make a free account at [brickowl.com](https://www.brickowl.com) (Sign up, top right) and confirm your email.
2. Signed in, open [brickowl.com/user/api_keys](https://www.brickowl.com/user/api_keys).
3. Create a key and copy it.
4. Run `kitsmith setup` and paste the key when asked. It stays hidden while you paste.

Where the key lives: in `config.toml` in your user config folder (on Windows
`%LOCALAPPDATA%\kitsmith\config.toml`, on macOS `~/Library/Application Support/kitsmith/config.toml`, on Linux
`~/.config/kitsmith/config.toml`), never in a project folder, so it can't end up in git. The MCP server reads it
from there, so you never paste it into a chat. Don't paste it into the chat either: your agent doesn't need it.

Other ways to give the key: `kitsmith setup --key-file PATH` (reads it from a file), or the environment variable
`KITSMITH_BRICKOWL_KEY` (useful on a build server).

## 4. Renderer

Renders appear in three places: the design-loop previews, the step pages of the manual, and the part pictures
on the sorting sheets. The manual's red pointer and the dashed outline around covered parts are drawn on top
of the render, so they don't depend on the renderer.

| Renderer | Status | Pros | Cons |
|---|---|---|---|
| three.js in headless Chromium | Default, the only one in this version | Nothing extra to install (the same browser makes the PDF), fast, works the same on every OS | Flatter look than a ray-traced render |
| LDView | Planned | Made for LDraw, light | Separate install on Mac and Linux |
| Blender | Not planned as a requirement | Best-looking renders | 400 MB install, slow |

`config.toml` has `renderer = "three"`. Leave it as is for now.

## 5. Start a workspace and connect your agent

```
kitsmith new my-kits --name "Sofa night" --country DE
```

This writes, without overwriting anything that is already there:

| File | For |
|---|---|
| `AGENTS.md` | The full workflow for your agent. Codex, Cursor, Copilot and others read it. |
| `CLAUDE.md` | One line, `@AGENTS.md`, so Claude Code reads the same text. |
| `.mcp.json` | Claude Code: the Kitsmith MCP server. Claude Code asks you once to allow it. |
| `.cursor/mcp.json` | Cursor: the same server. |
| `.vscode/mcp.json` | VS Code (Copilot agent mode): the same server. |
| `sofa-night/scene.py`, `kit.toml` | A first scene to start from. |

Open the folder in your agent and say what you want to build.

Other agents: add an MCP server with the command `kitsmith mcp` (stdio). For Codex, in
`~/.codex/config.toml`:

```toml
[mcp_servers.kitsmith]
command = "kitsmith"
args = ["mcp"]
```

No MCP? The agent can run the same commands in a terminal (section 10); `AGENTS.md` lists both.

Claude in the browser or desktop app (no terminal): `kitsmith skill` writes `dist/kitsmith-skill.zip`, which you
can upload as a skill. It carries the workflow; Kitsmith itself still has to run on your computer.

## 6. The phases, from idea to manual

### Interview

The agent asks one question at a time, with its own suggestion each time: what to make (a scene from a film or
series, an everyday moment, a person as a minifigure), a reference picture or description, the one thing that must be
recognisable, the size (up to 32 x 32 studs), and your country.

### First draft and design loop

The agent writes `scene.py` with BrickLayer and runs the check gate. Then it renders the model from up to four
angles (front three-quarter, right three-quarter, front, top) and shows you. You say what to change; it changes,
checks and renders again, until you like it. Every picture you see is the real, checked model.

The check gate refuses:

- **collision**: two parts in the same space,
- **floating**: a part that rests on or connects to nothing,
- **oversize**: bigger than 32 x 32 studs (a mosaic: 96 x 96),
- **step order**: a part that has nothing to rest on yet at its step (it needs a part from a later step).

A **disconnected** warning means groups of parts that are not attached to the rest. That is allowed, but the
group will come loose when the model is picked up, so it is worth a look.

While designing, the agent prefers common parts (`kitsmith parts` leaves out printed and stickered variants),
so fewer swaps are needed later.

### Build the kit

`build_kit` (or `kitsmith build <scene>`) runs these steps and writes everything into `<scene>/out/`:

1. **Check** again, and write `model.ldr`.
2. **Hidden parts**: which parts can't be seen from any angle. Those may change colour freely.
3. **Parts list** (`bom.csv`). Minifigs become the parts stores actually sell (assembled legs, for example).
4. **Stock**: live Brick Owl stock, stores in your country only unless you allow stores abroad.
5. **Invisible swaps**, made automatically, each one checked by the gate and listed in `notices.md`:
   a hidden part in another colour, or one part split into two smaller ones of the same colour.
6. **Questions** (`questions.md`): a part that can't be bought and has no invisible swap. Kitsmith stops here
   (exit code 3) and the agent asks you. See [When a part can't be bought](#when-a-part-cant-be-bought).
7. **Stores**: picks which stores to buy from (section 7, `mode`).
8. **Carts** in `out/carts/`: one `wanted-<store>.xml` per store, and `buy-elsewhere.csv` for anything no
   Brick Owl store has. Kitsmith reads the files back from disk and totals them against the parts list; the log
   says `Cart check: OK, every part is in a file`. If not, it stops (exit code 4) and hands nothing over.
9. **Manual** in `out/manual/`: `manual-print-A4.pdf` to print, `manual-reading.pdf` for a screen.

### When a part can't be bought

The question offers, in this order:

1. **Another colour** that stores in your country have.
2. **Redesign that spot** with parts that can be bought. The agent shows a new render first.
3. **Stores abroad**, when the question lists countries that have it. Say yes, and the agent sets
   `abroad = true`. Those stores ship separately, so shipping costs more.
4. **Buy it elsewhere**: the part goes into `buy-elsewhere.csv` (Kitsmith says so again in the log). Use this
   for a part you already own, too.

You can also add or leave out stores, or change country, at any point (section 7).

### Using the carts on Brick Owl

Open `out/kit.html` in your browser: the kit page. Turn the model, step through the build (the new parts of each
step are tinted orange, with their pictures below), and buy: log in to Brick Owl, then press one button per store;
each opens that store's cart in a new tab with the parts already in it. Check out at each store. The same buttons
are on `out/carts/carts.html`. `out/showcase/kit.html` is the page without carts, to share or put online.

New or used: Kitsmith buys new parts unless you say otherwise. If used ones would be cheaper, it asks once per
build and shows the difference; your answer goes into `kit.toml` as `condition = "new"` or `"used"`. Parts that
only come in the other condition are bought that way and listed in `notices.md`. When your country has only used ones
but stores abroad have new ones, it asks once whether to buy new from abroad (more expensive, ships separately).

**Fallback, if a store has no button or a button fails:** each `wanted-<store>.xml` is a wanted list in
BrickLink XML format, for one store.

1. On Brick Owl, open your wishlists and use the import option; pick BrickLink XML and load the file.
2. Open that store and add the wishlist's items to your cart. Check the quantities against the file.
3. Check out at each store.

Brick Owl's pages change from time to time. If the import option has moved, search Brick Owl's help for
"wishlist import".

### The manual

- **Cover** with the final render, and a banner that says whether the manual follows the plan or a checked
  order.
- **Sorting sheets by store**, so you can tick off each parcel as it arrives, and **by bag**, with numbered
  bag labels to cut out. The sorting sheets double as a count sheet (section 9).
- **Minifig pages** before the steps that use them.
- **Step pages**: the parts for the step, and a red pointer on each new part. A new part that is hidden behind
  others in that view gets a dashed outline instead. A page never has more than 6 new parts: a bigger step in the
  scene is split into small steps for you, lowest layer first, each one standing on what is already built.
  Each picture is framed on what is built so far. New parts that sit together share one pointer. Size labels
  ("2 x 4") next to each part are off unless you ask for them (`size_labels = true`).
- **Bags**: one bag unless you ask for more. With more than one bag the manual adds bag labels to cut out and
  marks each step with its bag.
- **Final page** with the finished model, the LDraw credit and the trademark line.

## 7. Settings in kit.toml

```toml
name = "Sofa night"
country = "DE"          # ship to; stores in this country are used first
mode = "fewest"         # fewest | cheapest | fastest
size_labels = false     # "2 x 4" next to each part picture in the steps
bags = [0, 4]           # scene step where each bag starts: bag 1 = steps 1-4, bag 2 = step 5 on
                        # (the scene's own steps; the manual may split them into more)
abroad = false          # also use stores in other countries
pinned_stores = []      # always prefer these stores when they have the whole line
excluded_stores = []    # never use these stores (name or id)
shipping = 25.0         # flat shipping estimate per store, in the store's currency
```

- `fewest`: the fewest stores that cover everything, then the cheapest among those.
- `cheapest`: the lowest parts total plus shipping estimates.
- `fastest`: stores in your own country first.

Prices are shown in your country's currency. Stores that price in another currency are converted with a fixed
rate table in Kitsmith (dated in the code), so treat totals as estimates. Brick Owl doesn't give shipping
costs, so `shipping` is a flat estimate per store; set it to what your usual stores charge.

## 8. Notices and questions, explained

`out/notices.md` lists everything Kitsmith did or wants you to know. Each notice says what, where and why.

| Notice | What it means | What to do |
|---|---|---|
| `N x <part>: <colour> -> <colour>` | Hidden parts changed colour because the original colour is short | Nothing; they can't be seen |
| `N x <part> split into 2 x <part> each` | A part split into two smaller ones in the same colour | Nothing; it looks the same |
| `<part> stays a loose part` | A minifig part that stores rarely sell loose (its arm + hand colours aren't sold assembled) | Pick colours from `kitsmith torsos` |
| `<store>: cart X below the store's minimum order` | That store has a minimum order you don't reach | Add parts, or leave the store out |
| `stores pricing in <currency>` skipped | No exchange rate for that currency | Tell the maintainers; the stores were left out |

`questions.md` has one line per part that can't be bought, with the options in the ladder order above. The
agent asks you each one; it never decides a visible change for you.

## 9. After checkout: the order check

When your orders are placed, give the agent the Brick Owl order numbers (one per store). It runs
`order_check` (or `kitsmith order-check <scene> --order-id 123 --order-id 456`):

1. The order is compared line by line with the parts list.
2. If parts are missing, Kitsmith first tries swaps from extra parts in your order, with the same rules
   (invisible ones automatically, visible ones asked).
3. It writes `out/as-bought/`: the as-bought model, `missing.md` and re-buy carts for anything still missing,
   and a new manual and sorting sheets made from what was bought. The cover says which order it was checked
   against.

No order numbers? `--order-file` takes a CSV of what you bought (`design,color_id,qty,store`, or
`ldraw_id,ldraw_color,qty,store`). Skip the check entirely and the manual says plainly that it follows the plan,
not a checked order.

**Short while sorting?** Use the sorting sheet as a count sheet. Anything short goes back in, with the ID and
colour as the sheet prints them:

```
kitsmith missing <scene> "3005:Light Bluish Gray:2" "3062b:Trans-Clear:1"
```

Kitsmith adds it to what was reported before, runs the order check again, and gives you re-buy carts.

## 10. Commands

| Command | What it does |
|---|---|
| `kitsmith setup` | Parts library, headless browser, Brick Owl key |
| `kitsmith status` | What is set up (never the key) |
| `kitsmith new <folder>` | A workspace with agent files and a first scene |
| `kitsmith mosaic <picture> <folder>` | A flat mosaic from a picture, colours and piece from stock (`--width 32`, `--colours 12`, `--dither` for photos, `--piece`, `--no-stock`) |
| `kitsmith parts <words>` | Search common parts (`--printed` to include printed ones) |
| `kitsmith torsos` | Minifig arm + hand colours that stores sell as one assembled torso |
| `kitsmith check <scene>` | The check gate |
| `kitsmith render <scene>` | Design-loop previews in `out/preview/` |
| `kitsmith build <scene>` | Stock, swaps, carts, manual (`--country`, `--mode`, `--abroad`, `--accept-buy-elsewhere`) |
| `kitsmith order-check <scene>` | Compare the placed order (`--order-id`, `--order-file`) |
| `kitsmith missing <scene> ID:COLOUR:QTY...` | Parts found short while sorting |
| `kitsmith mcp` | The MCP server (your agent starts it) |
| `kitsmith skill` | The Claude skill zip |
| `kitsmith api` / `python -m kitsmith` | The API reference |

Exit codes: 0 done, 1 the gate failed, 2 error, 3 questions for you, 4 carts don't match the parts list,
5 parts still missing after the order check.

## Troubleshooting

| You see | Do this |
|---|---|
| `No Brick Owl key yet. Run: kitsmith setup` | Run `kitsmith setup` in a terminal and paste the key |
| `Brick Owl rejected the key` | Copy the whole key again from brickowl.com/user/api_keys, run `kitsmith setup` |
| `Can't reach Brick Owl` | Check the connection. A company network or VPN may block it |
| `No LDraw parts library yet` | Run `kitsmith setup`. Behind a proxy, download `complete.zip` from library.ldraw.org, unpack it, and set `KITSMITH_LDRAW` to the `ldraw` folder |
| `Could not install headless Chromium` | Run `uvx playwright install chromium-headless-shell`; on Linux add `--with-deps` |
| `scene.py failed line N` | The scene code has a bug at that line; the agent fixes it |
| `Check: FAILED` | The listed parts collide, float, are out of step order, or the model is too big |
| `0 lines in stock` | Check `country` in kit.toml. Very rare parts may be in no store at home; see the questions |
| Exit 3 every run | Answer `questions.md`: change scene.py or kit.toml, or `--accept-buy-elsewhere` |
| `Cart check: MISMATCH` | A bug: nothing was handed over. Please report it with `out/summary.md` |
| `kitsmith: command not found` | Reopen the terminal after installing uv; or run `uv tool update-shell` |
| The agent doesn't see the tools | Restart the agent in the workspace folder and allow the `kitsmith` MCP server |

Files to share when reporting a problem: `out/summary.md`, `out/notices.md` and `out/questions.md`. They never
contain the key.

---

*LEGO® is a trademark of the LEGO Group, which does not sponsor, authorize, or endorse this project. Part
shapes from the LDraw parts library (CC BY 4.0).*
