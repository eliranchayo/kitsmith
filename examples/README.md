# Examples

Each folder is a scene you can build offline, with made-up stores in `offline-stock.json`:

```
kitsmith build examples/<folder> --offline-fixtures examples/<folder>/offline-stock.json
```

| Folder | What it is |
|---|---|
| [kitsmith-logo](kitsmith-logo/) | The Kitsmith anvil as a standing brick sign, traced from `logo.png`: 342 pieces, 60 steps |
| [kitsmith-logo-mosaic](kitsmith-logo-mosaic/) | The logo with its name as an 80 x 48 tile mosaic: 15 plates, 4 colours |
| [bench](bench/) | A park bench: 7 pieces, 3 steps |
| [bus-stop](bus-stop/) | A bus stop with a minifig: 18 pieces, 7 steps, 2 bags |
| [reading-corner](reading-corner/) | A reading corner with a seated minifig: 49 pieces, 12 steps, 3 bags |
| [sunset-mosaic](sunset-mosaic/) | A 32 x 32 pixel-art mosaic: 4 plates, 10 colours |

Their kit pages are online at https://eliranchayo.github.io/kitsmith/. The build writes `out/kit.html` (open it first), the manual PDFs and the carts into each folder's `out/`.
