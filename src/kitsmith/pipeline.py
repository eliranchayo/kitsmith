"""kitsmith build: gate -> visibility -> BOM -> stock -> invisible swaps -> questions -> stores -> carts -> manual."""

from __future__ import annotations

import datetime
import json
import pickle
from dataclasses import dataclass, field
from pathlib import Path

from .bom import BomLine, bom, read_bom_csv, write_bom_csv
from .brickowl.client import BrickOwlClient
from .carts import CartCheck, check_carts, write_carts
from .companion import write_kit_page
from .gate import check, write_model
from .ldraw_lib import find_ldraw_library
from .manual import ManualResult, build_manual
from .notices import Notice, write_notices
from .order import InventoryClient, OrderItem, compare
from .render import DEFAULT_VIEWS, Renderer
from .scene import Scene
from .stock import stock
from .stores import Lot, StorePlan, pick_stores
from .swaps import SwapQuestion, abroad_new_question, auto_swaps, condition_notices, condition_question, visible_swaps

OK, GATE_FAILED, NEEDS_ANSWER, CART_MISMATCH, STILL_MISSING = 0, 1, 3, 4, 5


@dataclass
class BuildResult:
    code: int
    log: list[str] = field(default_factory=list)
    notices: list[Notice] = field(default_factory=list)
    questions: list[SwapQuestion] = field(default_factory=list)
    plan: StorePlan | None = None
    cart_check: CartCheck | None = None
    manual: ManualResult | None = None


def build(scene: Scene, client: BrickOwlClient, *, country: str | None = None, mode: str | None = None,
          accept_buy_elsewhere: bool = False, abroad: bool | None = None, say=print) -> BuildResult:
    """The whole build: gate, hidden-part check, BOM, stock, invisible swaps, questions (exit 3), stores, carts,
    cart check, renders, manual. Writes everything under scene.out. `say` gets each log line."""
    res = BuildResult(OK)

    def log(msg: str) -> None:
        res.log.append(msg)
        say(msg)

    kit, out = scene.kit, scene.out
    country = (country or kit.country).upper()
    mode = mode or kit.mode
    abroad = kit.abroad if abroad is None else abroad
    report = check(scene.model)
    log(report.text())
    if not report.ok:
        res.code = GATE_FAILED
        return res
    lib = find_ldraw_library()
    model = scene.model
    ldr = write_model(model, out, report)

    with Renderer(lib) as r:
        r.load(ldr)
        vis = r.visible_pixels(DEFAULT_VIEWS)
    hidden = {i for i, n in vis.items() if n == 0}
    log(f"Hidden parts (not seen from any of {len(DEFAULT_VIEWS)} views): {len(hidden)}")

    lines, bom_notices = bom(model)
    res.notices += bom_notices
    st = stock(lines, client, country, excluded=kit.excluded_stores, abroad=abroad, condition=kit.condition)
    where = f"{country} + abroad" if abroad else country
    log(f"Stock ({where}): {len(st.available)} lines in stock, {len(st.short)} short, {len(st.unmapped)} unmapped")

    if st.short:
        model, swap_notices = auto_swaps(model, st, client, hidden)
        if swap_notices:
            res.notices += swap_notices
            log(f"Automatic invisible swaps: {len(swap_notices)} (listed in notices.md)")
            report = check(model)
            if not report.ok:  # auto_swaps re-checks each swap; this is a last guard
                log(report.text())
                res.code = GATE_FAILED
                return res
            ldr = write_model(model, out, report)
            lines, bom_notices = bom(model)
            res.notices = bom_notices + swap_notices
            st = stock(lines, client, country, excluded=kit.excluded_stores, abroad=abroad, condition=kit.condition)

    res.questions = visible_swaps(st, client)
    res.notices += condition_notices(st)
    if st.used_saving:  # one question for the whole build, never part by part
        res.questions.append(condition_question(st))
    if st.new_abroad:
        res.questions.append(abroad_new_question(st))
    (out / "questions.md").unlink(missing_ok=True)  # never leave the questions of an earlier run
    write_notices(res.notices, out / "notices.md", "Notices: automatic swaps and risks")
    write_bom_csv(lines, out / "bom.csv")
    if res.questions and not accept_buy_elsewhere:
        body = "\n".join(f"- {q.question}" for q in res.questions)
        (out / "questions.md").write_text(f"# Questions before the carts\n\n{body}\n", encoding="utf-8")
        log(f"{len(res.questions)} visible change(s) need an answer: see {out / 'questions.md'}")
        log("Answer them by changing scene.py or kit.toml, or run again with --accept-buy-elsewhere.")
        res.code = NEEDS_ANSWER
        return res

    plan = pick_stores(lines, st, mode=mode, home=country, shipping=kit.shipping, pinned=kit.pinned_stores)
    res.plan = plan
    res.notices += plan.notices
    files = write_carts(plan, client, out / "carts")
    res.cart_check = check_carts(lines, files)
    log(plan.summary())
    log(res.cart_check.text())
    if files.page:
        log(f"Carts: open {files.page}, log in to Brick Owl, press one button per store")
    used = sum(lot.qty for lot in plan.lots if lot.offer.condition == "used")
    if used:
        log(f"Used parts in the carts: {used} (new: {sum(lot.qty for lot in plan.lots) - used})")
    if plan.buy_elsewhere:
        log(f"!! {sum(q for _, q in plan.buy_elsewhere)} part(s) are NOT in any Brick Owl cart: "
            f"buy them from {files.buy_elsewhere}")
    if not res.cart_check.match:
        res.code = CART_MISMATCH
        return res

    (out / "model.pkl").write_bytes(pickle.dumps(model))  # as designed, exact (names, steps)
    save_plan(plan, out / "plan.json")
    with Renderer(lib) as r:
        r.load(ldr)
        r.render_views(DEFAULT_VIEWS, out / "renders")
    res.manual = build_manual(model, kit, lines, plan, out / "manual", lib)  # type: ignore[arg-type]
    log(f"Manual: {res.manual.print_pdf} ({res.manual.pages} pages) and {res.manual.reading_pdf}")
    downloads = {"Manual to print (A4)": res.manual.print_pdf, "Manual to read on screen": res.manual.reading_pdf,
                 "Parts list (CSV)": out / "bom.csv"}
    page = write_kit_page(out / "kit.html", name=kit.name, manual=res.manual, lib=lib, carts=files,  # type: ignore[arg-type]
                          notices=res.notices, downloads=downloads, plan=plan)
    write_kit_page(out / "showcase" / "kit.html", name=kit.name, manual=res.manual, lib=lib, carts=None,  # type: ignore[arg-type]
                   notices=[], downloads=downloads, showcase=True)
    log(f"Kit page: open {page} (the model to turn, the steps, one cart button per store)")
    write_notices(res.notices, out / "notices.md", "Notices: automatic swaps and risks")
    (out / "summary.md").write_text("# Build summary\n\n```\n" + "\n".join(res.log) + "\n```\n", encoding="utf-8")
    return res


def save_plan(plan: StorePlan, path: Path) -> Path:
    lots = [{"ldraw_id": lot.line.ldraw_id, "ldraw_color": lot.line.ldraw_color, "design": lot.offer.design,
             "color_id": lot.offer.color_id, "store_id": lot.store_id, "store_name": lot.offer.store_name,
             "country": lot.offer.country, "qty": lot.qty, "price": lot.offer.price, "currency": lot.offer.currency}
            for lot in plan.lots]
    data = {"mode": plan.mode, "currency": plan.currency, "lots": lots,
            "buy_elsewhere": [{"ldraw_id": x.ldraw_id, "ldraw_color": x.ldraw_color, "qty": q}
                              for x, q in plan.buy_elsewhere]}
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path


def _bought_plan(lines: list[BomLine], items: list[OrderItem], client: BrickOwlClient, cur: str) -> StorePlan:
    """The order, shaped as a store plan, so the sorting sheets list what each store actually sent."""
    from .brickowl.client import Offer
    from .order import line_key

    by_key = {line_key(x, client): x for x in lines}
    plan = StorePlan(mode="as bought", shipping=0.0, currency=cur)
    for i in items:
        x = by_key.get((i.design, i.colour))
        if x is None:
            continue
        store = i.store or "Your order"
        o = Offer(boid=f"{i.design}-{i.colour}", design=i.design, color_id=i.colour, store_id=store.lower(),
                  store_name=store, country="", price=0.0, qty=i.qty, condition="", currency=cur)
        plan.lots.append(Lot(x, o, i.qty))
    return plan


def order_check(scene: Scene, client: BrickOwlClient, items: list[OrderItem], label: str,
                also_missing: dict[tuple[str, int], int] | None = None, say=print) -> int:
    """Compare the placed order with the parts list, build the as-bought version, its manual and re-buy carts."""
    out = scene.out
    if not (out / "model.pkl").exists():
        say("Run `kitsmith build` first: there is no as-designed model to check the order against.")
        return GATE_FAILED
    model = pickle.loads((out / "model.pkl").read_bytes())  # our own file, written by build
    lines = read_bom_csv(out / "bom.csv")
    ab = out / "as-bought"
    ab.mkdir(parents=True, exist_ok=True)
    state = {"label": label, "items": [i.__dict__ for i in items],
             "also_missing": [[k[0], k[1], q] for k, q in (also_missing or {}).items()]}
    (ab / "state.json").write_text(json.dumps(state, indent=1), encoding="utf-8")

    chk = compare(lines, items, client, also_missing)
    say(chk.text())
    notices = []
    if chk.missing:
        # same swap rules as the design, but the "stock" is what the user already owns beyond the list
        from .stock import StockReport

        inv = InventoryClient(client, chk.extra)
        report = StockReport(ship_to=scene.kit.country, short=[x for x, _ in chk.missing])
        lib = find_ldraw_library()
        with Renderer(lib) as r:
            r.load(write_model(model, ab))
            vis = r.visible_pixels(DEFAULT_VIEWS)
        model, notices = auto_swaps(model, report, inv, {i for i, n in vis.items() if n == 0})
        for n in notices:
            say(f"As-bought swap: {n.what} ({n.why})")
        if notices:
            # the extra parts are already in `items`, so comparing the new parts list counts them as bought
            lines, _ = bom(model)
            chk = compare(lines, items, client, also_missing)
    write_model(model, ab)  # the as-bought model.ldr
    (ab / "model.pkl").write_bytes(pickle.dumps(model))
    write_notices(notices, ab / "notices.md", "As-bought swaps")
    write_bom_csv(lines, ab / "bom.csv")

    code = OK
    banner = f"Checked against {label} on {datetime.date.today():%d.%m.%y}."
    if chk.missing:
        code = STILL_MISSING
        rows = "\n".join(f"- {q} x {x.name} ({x.ldraw_id}, colour {x.ldraw_color})" for x, q in chk.missing)
        (ab / "missing.md").write_text(f"# Still missing after the order check\n\n{rows}\n\nRe-buy carts: "
                                       f"carts/ (or redesign those spots).\n", encoding="utf-8")
        short = [BomLine(x.ldraw_id, x.ldraw_color, x.name, q, x.bo_design, x.contains) for x, q in chk.missing]
        st = stock(short, client, scene.kit.country, excluded=scene.kit.excluded_stores,
                   abroad=scene.kit.abroad, condition=scene.kit.condition)
        plan = pick_stores(short, st, mode=scene.kit.mode, home=scene.kit.country, shipping=scene.kit.shipping)
        files = write_carts(plan, client, ab / "carts")
        say(plan.summary())
        say(check_carts(short, files).text())
        banner += f" {sum(q for _, q in chk.missing)} part(s) still missing: see missing.md."
        say(f"{sum(q for _, q in chk.missing)} part(s) still missing: {ab / 'missing.md'}")
    from .fx import home_currency

    bought = _bought_plan(lines, items, client, home_currency(scene.kit.country))
    m = build_manual(model, scene.kit, lines, bought, ab / "manual", find_ldraw_library(),  # type: ignore[arg-type]
                     banner=banner)
    say(f"As-bought manual: {m.print_pdf}")
    return code
