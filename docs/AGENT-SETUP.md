# Kitsmith setup, for agents

You were asked to set up Kitsmith and help the user design a LEGO® kit. Do these in order.

1. If `uv` is not installed, install it.
   - Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Install Kitsmith: `uv tool install --python 3.12 git+https://github.com/eliranchayo/kitsmith`.
   Keep `--python 3.12`: one dependency (python-fcl) has no build for newer Python versions yet.
   If `kitsmith` is not found afterwards, run `uv tool update-shell`, or call it by its full path in the folder
   that `uv tool dir --bin` prints.
3. Run `kitsmith setup --no-key`. It downloads the parts library and a headless browser (a few minutes).
4. Ask the user which country the parts ship to (a two-letter code), then run
   `kitsmith new kitsmith-kits --country <code>`.
5. Read `kitsmith-kits/AGENTS.md` and follow it from now on. Use the Kitsmith MCP tools if you have them
   (they appear after the agent restarts in that folder); otherwise run the `kitsmith` commands it lists.
6. Ask the user to run `kitsmith setup` in their own terminal to save their Brick Owl key (a free account at
   brickowl.com, key at brickowl.com/user/api_keys). Never ask for the key in the chat. Designing can start
   before the key is saved; it is only needed for live stock.
7. Start the interview from `AGENTS.md`: ask what they want to build.

## Updating Kitsmith

When the user asks to update Kitsmith (they don't need to know how):

1. Run `uv tool install --python 3.12 --reinstall git+https://github.com/eliranchayo/kitsmith`.
2. Tell the user to close this chat and open a new one in the same folder, so the new version starts. It brings
   the folder's `AGENTS.md` up to date by itself.
3. In the new chat, rebuild the kit they were working on (`build_kit`), so the carts and manual come from the
   new version, and show them what changed.

## If something fails

- `CERTIFICATE_VERIFY_FAILED` or `self-signed certificate in certificate chain`: the network inspects HTTPS
  (company proxy, VPN, antivirus). Kitsmith checks certificates against the computer's own trust store, so
  first update it: `uv tool install --python 3.12 --reinstall git+https://github.com/eliranchayo/kitsmith`,
  then run setup again. If `uv` itself fails this way, add `--native-tls` to the uv command. Never turn
  certificate checks off. If it still fails, ask the user to try another network (a phone hotspot).
- A build error mentioning `python-fcl` or `fcl`: Kitsmith was installed on a Python newer than 3.12.
  Reinstall with the command above.

Full user guide: `docs/GUIDE.md`.
