"""Example scene: a park bench and a street lamp on an 8x8 green plate (original, 7 parts, 3 steps)."""

import bricklayer as bl


def build() -> bl.LegoBuild:
    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0), name="base")
    m.add_step()
    m.add(bl.brick(1, 1, 1, bl.Color.REDDISH_BROWN), (1, 2, bl.PLATE), name="leg_left")
    m.add(bl.brick(1, 1, 1, bl.Color.REDDISH_BROWN), (4, 2, bl.PLATE), name="leg_right")
    m.add(bl.plate(4, 1, bl.Color.REDDISH_BROWN), (1, 2, bl.PLATE + 1), name="seat")
    m.add_step()
    post = m.add(bl.Element("3062b", bl.Color.BLACK), (6, 5, bl.PLATE), name="post_low")
    post = m.stack(bl.Element("3062b", bl.Color.BLACK), on=post, name="post_high")
    m.stack(bl.Element("3062b", bl.Color.TRANS_CLEAR), on=post, name="lamp_head")
    return m
