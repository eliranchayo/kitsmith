import bricklayer as bl


def build():
    m = bl.LegoBuild()
    m.add(bl.plate(4, 4, bl.Color.GREEN), (0, 0, 0), name="base")
    m.add(bl.brick(2, 2, 1, bl.Color.RED), (0, 0, bl.PLATE), name="red")
    m.add(bl.brick(2, 2, 1, bl.Color.BLUE), (1, 1, bl.PLATE), name="blue")
    return m
