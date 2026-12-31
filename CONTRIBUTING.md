# Contributing

Thanks for helping. Bug reports, kit showcases and pull requests are all welcome.

## Set up

You need [uv](https://docs.astral.sh/uv/). It brings its own Python.

```
git clone https://github.com/eliranchayo/kitsmith
cd kitsmith
uv sync
uv run kitsmith setup --no-key     # parts library and headless browser, no Brick Owl key needed
```

## Run the checks

```
sh scripts/check.sh                # ruff, pyright, pytest
```

The tests use offline stock fixtures, so they need no key and no network. The full run takes a few minutes because
it renders models and manuals.

## Send a pull request

- One change per pull request, with a test that fails without it.
- Keep the line length at 120 (ruff checks it).
- If you change something people see (the kit page, the manual, a command), update the README and its images in the
  same pull request. The scripts in `scripts/` make the images.
- Never commit a Brick Owl key or a config file.

## Show your kit

Built something with Kitsmith? Open a "Kit showcase" issue with a photo. Good ones may go in the README.
