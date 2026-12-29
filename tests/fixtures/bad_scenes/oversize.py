import bricklayer as bl


def build():
    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0), name="left")
    m.add(bl.plate(8, 8, bl.Color.GREEN), (26, 0, 0), name="right")
    return m
