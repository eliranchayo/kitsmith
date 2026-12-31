# Changelog

## 0.1.1 (2026-12-31)

- Kitsmith tells you when a new release is out: one line after a command, and your agent mentions it once in the
  chat. It asks GitHub at most once a day and sends nothing about you. Turn it off with `KITSMITH_NO_UPDATE_CHECK=1`.
- Empty steps (an extra `add_step` in a scene) no longer turn into empty pages and empty kit-page steps.
- Mosaics without dither snap every pixel to a brick colour before each stud takes the majority, so thin outlines
  stay their own colour instead of blending into one the picture doesn't have.
- Two new examples: the Kitsmith logo as a standing brick sign and as an 80 x 48 mosaic.
- The example kit pages are online at https://eliranchayo.github.io/kitsmith/, rebuilt on every push.

## 0.1.0 (2026-12-31)

The first release.

- **Design with your agent.** An MCP server and `AGENTS.md` for Claude Code, Cursor, VS Code (Copilot) and Codex; a
  skill zip for Claude apps. `kitsmith new` sets up a workspace.
- **Check gate.** Real parts only: no collisions, nothing floating, every step buildable in order, models up to
  32 x 32 studs.
- **Stock and carts.** Live Brick Owl stock in your country, invisible colour swaps, fewest or cheapest stores, one
  cart per store, and a check that every part is in a cart.
- **Manual.** Cover, sorting sheets by store and by bag, bag labels, minifig pages, step pages of up to 6 new parts
  with a pointer on each. A4 to print and landscape to read on screen.
- **Kit page.** `out/kit.html`: the model in 3D step by step, one cart button per store, a parts checklist, a picture
  to share. Works offline.
- **Mosaics.** `kitsmith mosaic`: pixel art and logos on 16 x 16 plates, piece and colours picked from stock, a chart
  for every 4 rows.
- **After checkout.** `kitsmith order-check` and `kitsmith missing` rebuild the manual from what you bought.
