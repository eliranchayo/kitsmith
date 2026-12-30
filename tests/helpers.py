from kitsmith.bom import BomLine
from kitsmith.brickowl.client import Offer
from kitsmith.brickowl.fake import FakeBrickOwl

_real = FakeBrickOwl([])


_lots = iter(range(1000, 10**9))


def offer(line: BomLine, store: str, qty: int, price: float, country: str = "IL", condition: str = "new") -> Offer:
    design = line.bo_design or _real.design_for(line.ldraw_id)
    colour = _real.colour_for(line.ldraw_color)
    assert design and colour, line
    slug = store.lower().replace(" ", "")
    return Offer(boid=f"{design}-{colour}", design=design, color_id=colour, store_id=store.lower(), store_name=store,
                 country=country, price=price, qty=qty, condition=condition, currency="ILS",
                 lot_id=str(next(_lots)), store_url=f"https://{slug}.brickowl.com")


def logo(minifig: bool = False):
    """A logo-shaped scene: a base plate, one 30-brick step (two layers of 15, plus a minifig if asked), then a
    2-brick step."""
    import bricklayer as bl

    m = bl.LegoBuild()
    m.add(bl.plate(16, 16, bl.Color.GREEN), (0, 0, 0))
    m.add_step()
    for z in (bl.PLATE, bl.PLATE + 1):
        for x in range(5):
            for y in range(3):
                m.add(bl.brick(1, 1, 1, bl.Color.RED), (x, y, z))
    if minifig:
        m.add(bl.minifig(torso_color=bl.Color.RED), (8, 8, bl.PLATE), name="fig")
    m.add_step()
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (10, 10, bl.PLATE))
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (12, 10, bl.PLATE))
    return m

