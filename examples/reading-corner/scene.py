"""Example scene: a reading corner on a quiet evening (original). An armchair, a floor lamp, a bookshelf,
a plant, a cup of tea on a side table, and someone sitting in the chair. 3 bags."""

import bricklayer as bl

C = bl.Color
P = bl.PLATE
R90 = bl.Rotation.DEG_90
WALL = C.SAND_GREEN
CHAIR = C.DARK_BLUE


def build() -> bl.LegoBuild:
    m = bl.LegoBuild()

    # bag 1: floor, rug, walls
    m.add(bl.plate(8, 8, C.MEDIUM_NOUGAT), (0, 0, 0), name="floor")
    m.add_step()
    m.add(bl.tile(4, 4, C.DARK_RED), (0, 0, P), name="rug")
    m.add_step()
    for z in range(5):
        if z % 2 == 0:  # staggered courses, like a real wall
            m.add(bl.brick(8, 1, 1, WALL), (0, 7, P + z), name=f"back_wall_{z}")
            m.add(bl.brick(4, 1, 1, WALL), (7, 3, P + z), rotation=R90, name=f"side_wall_a_{z}")
            m.add(bl.brick(3, 1, 1, WALL), (7, 0, P + z), rotation=R90, name=f"side_wall_b_{z}")
        else:
            m.add(bl.brick(6, 1, 1, WALL), (0, 7, P + z), name=f"back_wall_{z}")
            m.add(bl.brick(2, 1, 1, WALL), (7, 6, P + z), rotation=R90, name=f"corner_{z}")
            m.add(bl.brick(4, 1, 1, WALL), (7, 2, P + z), rotation=R90, name=f"side_wall_a_{z}")
            m.add(bl.brick(2, 1, 1, WALL), (7, 0, P + z), rotation=R90, name=f"side_wall_b_{z}")
            m.add(bl.brick(1, 1, 1, WALL), (6, 7, P + z), name=f"corner_fill_{z}")
    m.add_step()

    # bag 2: bookshelf, armchair, lamp
    shelf = C.WHITE
    m.add(bl.plate(3, 1, shelf), (6, 4, P), rotation=R90, name="shelf_bottom")
    for k, colour in enumerate((C.RED, C.DARK_AZURE, C.BRIGHT_LIGHT_ORANGE)):
        m.add(bl.brick(1, 1, 1, colour), (6, 4 + k, P + P), name=f"books_low_{k}")
    m.add(bl.plate(3, 1, shelf), (6, 4, P + P + 1), rotation=R90, name="shelf_middle")
    for k, colour in enumerate((C.DARK_GREEN, C.WHITE, C.DARK_RED)):
        m.add(bl.brick(1, 1, 1, colour), (6, 4 + k, P + P + 1 + P), name=f"books_high_{k}")
    m.add(bl.plate(3, 1, shelf), (6, 4, P + P + 1 + P + 1), rotation=R90, name="shelf_top")
    m.add_step()

    seat = m.add(bl.brick(4, 2, 1, CHAIR), (1, 4, P), name="chair_seat")
    for z in range(3):
        m.add(bl.brick(4, 1, 1, CHAIR), (1, 6, P + z), name=f"chair_back_{z}")
    for x in (1, 4):
        m.add(bl.plate(2, 1, CHAIR), (x, 4, P + 1), rotation=R90, name=f"chair_arm_{x}")
    m.add_step()

    post = m.add(bl.Element("3062b", C.BLACK), (0, 6, P), name="lamp_post_1")
    for k in range(2, 5):
        post = m.stack(bl.Element("3062b", C.BLACK), on=post, name=f"lamp_post_{k}")
    m.stack(bl.Element("3062b", C.TRANS_YELLOW), on=post, name="lamp_bulb")
    m.add_step()

    # bag 3: side table, tea, plant, the reader
    leg = m.add(bl.Element("3062b", C.WHITE), (0, 4, P), name="side_table_leg")
    table = m.stack(bl.Element("3062b", C.WHITE), on=leg, name="side_table")
    m.stack(bl.Element("3899", C.WHITE), on=table, name="tea")
    pot = m.add(bl.Element("3941", C.DARK_ORANGE), (4, 0, P), name="plant_pot")
    m.stack(bl.Element("4727", C.GREEN), on=pot, anchor=bl.Anchor.CENTER, target_anchor=bl.Anchor.CENTER, name="plant")
    m.add_step()
    reader = bl.minifig(torso_color=C.RED, leg_color=C.SAND_BLUE,  # red arms + yellow hands: sold assembled
                        pose=bl.MinifigPose(left_leg=90, right_leg=90))
    hips = next(c for c in reader.connectors
                if c.type.name == "antistud" and abs(c.position.z) < 0.05
                and abs(c.position.x + 0.5) < 0.01 and c.position.y > 0)
    stud = next(c for c in seat.connectors
                if c.type.name == "stud" and abs(c.position.x - 2.5) < 0.01 and abs(c.position.y - 5.5) < 0.01)
    m.connect(reader, hips, to=stud, name="reader")  # sitting: hips on the back row of the seat
    return m
