from kitsmith.bom import BomLine
from kitsmith.brickowl.client import Offer
from kitsmith.brickowl.fake import FakeBrickOwl

_real = FakeBrickOwl([])


def offer(line: BomLine, store: str, qty: int, price: float, country: str = "IL") -> Offer:
    design = line.bo_design or _real.design_for(line.ldraw_id)
    colour = _real.colour_for(line.ldraw_color)
    assert design and colour, line
    return Offer(boid=f"{design}-{colour}", design=design, color_id=colour, store_id=store.lower(), store_name=store,
                 country=country, price=price, qty=qty, condition="new", currency="ILS")
