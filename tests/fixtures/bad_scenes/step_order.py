import bricklayer as bl


def build():
    """The roof comes in step 2, but the post it rests on only in step 3."""
    m = bl.LegoBuild()
    m.add(bl.plate(4, 4, bl.Color.GREEN), (0, 0, 0), name="base")
    m.add_step()
    m.add(bl.plate(2, 2, bl.Color.BLUE), (0, 0, bl.PLATE + 1), name="roof")
    m.add_step()
    m.add(bl.brick(1, 1, 1, bl.Color.WHITE), (0, 0, bl.PLATE), name="post")
    return m
