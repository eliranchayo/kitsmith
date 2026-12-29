"""Example scene: a bus stop with a shelter, a bench, a sign and someone waiting (original, 2 bags)."""

import bricklayer as bl


def build() -> bl.LegoBuild:
    m = bl.LegoBuild()
    # bag 1: pavement and bench
    m.add(bl.plate(8, 8, bl.Color.LIGHT_BLUISH_GRAY), (0, 0, 0), name="pavement")
    m.add_step()
    m.add(bl.tile(2, 2, bl.Color.DARK_BLUISH_GRAY), (0, 0, bl.PLATE), name="kerb_left")
    m.add(bl.tile(2, 2, bl.Color.DARK_BLUISH_GRAY), (6, 0, bl.PLATE), name="kerb_right")
    m.add_step()
    m.add(bl.brick(1, 1, 1, bl.Color.BLACK), (2, 5, bl.PLATE), name="bench_leg_left")
    m.add(bl.brick(1, 1, 1, bl.Color.BLACK), (5, 5, bl.PLATE), name="bench_leg_right")
    m.add(bl.plate(4, 1, bl.Color.REDDISH_BROWN), (2, 5, bl.PLATE + 1), name="bench_seat")
    # bag 2: shelter, sign, waiting passenger
    m.add_step()
    for x in (0, 7):
        post = m.add(bl.brick(1, 1, 1, bl.Color.WHITE), (x, 7, bl.PLATE), name=f"post_{x}_1")
        for k in range(2, 5):
            post = m.stack(bl.brick(1, 1, 1, bl.Color.WHITE), on=post, name=f"post_{x}_{k}")
    m.add_step()
    m.add(bl.plate(8, 2, bl.Color.BLUE), (0, 6, bl.PLATE + 4), name="roof")
    m.add_step()
    m.add(bl.minifig(torso_color=bl.Color.RED, leg_color=bl.Color.BLUE), (3, 2, bl.PLATE), name="passenger")
    return m
