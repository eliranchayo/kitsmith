"""three.js LDrawLoader in headless Chromium (Playwright). Files are served through request routing, no port."""

from __future__ import annotations

import base64
import json
import mimetypes
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from ..errors import KitsmithError
from .pack import pack_ldr

ORIGIN = "http://kitsmith.local"


@dataclass(frozen=True)
class View:
    name: str
    azimuth: float
    elevation: float


DEFAULT_VIEWS = [View("front34", -35, 30), View("right34", 55, 30), View("front", 0, 8), View("top", 0, 88)]
MOSAIC_VIEW = View("mosaic", 0, 62)  # a flat mosaic, from the front and well above, so it reads upright


@dataclass
class RenderResult:
    view: str
    png: Path
    points: dict[int, tuple[float, float]]  # placement index (.ldr type-1 line order) -> pixel
    new_parts: list[int] = field(default_factory=list)  # step renders: the parts added in that step
    boxes: dict[int, tuple[float, float, float, float]] = field(default_factory=dict)  # pixel box per part
    covered: list[int] = field(default_factory=list)  # new parts with no visible pixel in this step's view


def _is_clear(png: Path) -> bool:
    """True when the picture was drawn without a backdrop (its corner is see-through)."""
    from PIL import Image

    with Image.open(png) as im:
        return "A" in im.getbands() and im.getpixel((0, 0))[3] == 0  # type: ignore[index]


class Renderer:
    """with Renderer(lib) as r: r.load(ldr); r.render_views(...). One browser for many renders."""

    def __init__(self, ldraw_lib: Path | None, size: tuple[int, int] = (1100, 880), transparent: bool = False):
        """`transparent`: pictures without the grey backdrop (alpha PNGs), for the manual and the kit page."""
        if ldraw_lib is None:
            raise KitsmithError("The LDraw parts library is missing. Run: kitsmith setup")
        self.lib = Path(ldraw_lib)
        self.size = size
        self.transparent = transparent
        self._packed = ""
        self._steps: list[int] = []
        self._pw = self._browser = self._page = None

    # -- browser lifecycle -------------------------------------------------------------------------------------
    def __enter__(self) -> Renderer:
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        try:
            self._browser = self._pw.chromium.launch(
                headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        except Exception as e:
            self._pw.stop()
            raise KitsmithError(f"Could not start headless Chromium ({e}). Run: playwright install chromium") from e
        self._page = self._browser.new_page()
        self._page.route(f"{ORIGIN}/**", self._serve)
        self._page.goto(f"{ORIGIN}/viewer.html")
        self._page.wait_for_function("window.kitsmithReady === true", timeout=60_000)
        self._page.evaluate(f"kitsmith.setSize({self.size[0]}, {self.size[1]})")
        if self.transparent:
            self._page.evaluate("kitsmith.setClear(true)")
        return self

    def __exit__(self, *exc) -> None:
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()

    def _serve(self, route) -> None:
        path = route.request.url[len(ORIGIN) + 1:].split("?")[0]
        if path == "model.mpd":
            return route.fulfill(status=200, content_type="text/plain", body=self._packed)
        if path == "LDConfig.ldr":
            return route.fulfill(status=200, content_type="text/plain", path=str(self.lib / "LDConfig.ldr"))
        f = resources.files("kitsmith.render").joinpath(path)
        if not f.is_file():
            return route.fulfill(status=404, body="")
        ctype = "text/javascript" if path.endswith(".js") else (mimetypes.guess_type(path)[0] or "text/plain")
        return route.fulfill(status=200, content_type=ctype, body=f.read_bytes())

    # -- API ---------------------------------------------------------------------------------------------------
    def _eval(self, js: str):
        if self._page is None:
            raise KitsmithError("Renderer used outside `with Renderer(...) as r:`")
        return self._page.evaluate(js)

    def load(self, ldr: Path, steps: list[int] | None = None) -> int:
        """Load a model; returns the number of parts (placements). `steps`: the build step of each placement, from
        the model itself (three.js renumbers the steps after an empty one); None = what the loader reads."""
        self._packed, missing = pack_ldr(Path(ldr), self.lib)
        if missing:
            raise KitsmithError(f"LDraw library lacks: {', '.join(missing)}")
        info = self._eval("kitsmith.load('model.mpd')")
        if steps is not None:
            if len(steps) != int(info["parts"]):
                raise KitsmithError(f"{len(steps)} steps given for {info['parts']} parts")
            self._eval(f"kitsmith.setSteps({json.dumps([int(s) for s in steps])})")
            info["steps"] = list(steps)
        self._steps = list(info["steps"])
        return int(info["parts"])

    @property
    def steps(self) -> list[int]:
        """Build step of each placement, in .ldr order."""
        return list(self._steps)

    def _shot(self, view: View, out: Path, step: int | None, fit: bool = False) -> RenderResult:
        arg = "null" if step is None else str(step)
        r = self._eval(f"kitsmith.render({view.azimuth}, {view.elevation}, {arg}, {str(fit).lower()})")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(base64.b64decode(r["png"].split(",", 1)[1]))
        pts = {int(k): (float(v[0]), float(v[1])) for k, v in r["points"].items()}
        boxes = {int(k): tuple(float(x) for x in v) for k, v in r["boxes"].items()}
        return RenderResult(view.name, out, pts, boxes=boxes)  # type: ignore[arg-type]

    def render_views(self, views: list[View], out_dir: Path) -> list[RenderResult]:
        return [self._shot(v, Path(out_dir) / f"{v.name}.png", None) for v in views]

    def render_step(self, step: int, view: View, out: Path, fit: bool = False) -> RenderResult:
        """The model up to and including `step` (0-based); `new_parts` = the parts added in it. `fit`: frame only
        the parts built so far (zoomed in), instead of the whole model."""
        res = self._shot(view, Path(out), step, fit)
        res.new_parts = [i for i, s in enumerate(self._steps) if s == step]
        seen = self.visible_pixels([view], up_to_step=step)
        res.covered = [i for i in res.new_parts if seen.get(i, 0) == 0]
        return res

    def visible_pixels(self, views: list[View], up_to_step: int | None = None) -> dict[int, int]:
        """Most pixels each part covers in any of `views` (0 = hidden from every view)."""
        arg = [[v.azimuth, v.elevation] for v in views]
        step = "null" if up_to_step is None else str(up_to_step)
        counts = self._eval(f"kitsmith.visiblePixels({arg}, {step})")
        return {int(k): int(v) for k, v in counts.items()}

    def render_part(self, ldraw_id: str, ldraw_color: int, out: Path, size: int = 160) -> Path:
        """A small picture of one part, for parts panels and sorting sheets. Cached by file name."""
        out = Path(out)
        if out.exists() and (not self.transparent or _is_clear(out)):
            return out
        tmp = out.with_suffix(".ldr")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(f"1 {ldraw_color} 0 0 0 1 0 0 0 1 0 0 0 1 {ldraw_id}.dat\n", encoding="utf-8")
        w, h = self.size
        try:
            self._eval(f"kitsmith.setSize({size}, {size})")
            self.load(tmp)
            self._shot(View("part", -35, 30), out, None)
        finally:
            self._eval(f"kitsmith.setSize({w}, {h})")
            tmp.unlink(missing_ok=True)
        return out
