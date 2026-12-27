"""Vue 3D du diorama, calculée sans bibliothèque : partagée entre le logiciel et le téléphone.

Projection orthographique ; les faces sont renvoyées de la plus lointaine à la plus proche.
Les volumes sont déduits des vues de dessus : ce qui est dessiné par-dessus est plus haut.
"""
import math

import hitch
import shapes

TYRE = "#222622"
DOOR = "#4a3b2c"
TREAD = "#4a4f4a"  # crampons : seulement sur la vue de dessus
GLAZING = "#8fbccd"
BUILDING_HEIGHTS = {"hangar": 10, "stabulation": 8, "etable": 8, "maison": 9, "atelier": 7,
                    "batiment": 8, "silo": 18}
WALLS = {"hangar": "#aab1b6", "stabulation": "#b8956a", "etable": "#e3d3b8", "maison": "#efe2c4",
         "atelier": "#c9d3da", "batiment": "#d8cbb6", "silo": "#b9c2c7"}
CROP_HEIGHTS = {"mais": 3.5, "tournesol": 3.0, "vigne": 2.5}


def _outline(shape):
    """Contour d'une forme de vue de dessus, sous forme de polygone."""
    if shape[0] == "rect":
        _, x, y, w, h, _ = shape
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    if shape[0] == "ellipse":
        _, x, y, w, h, _ = shape
        return [(x + w / 2 * (1 + math.cos(i * math.pi / 6)), y + h / 2 * (1 + math.sin(i * math.pi / 6)))
                for i in range(12)]
    if shape[0] == "polygon":
        return list(shape[1])
    _, x1, y1, x2, y2, _, thickness = shape
    length = math.hypot(x2 - x1, y2 - y1) or 1
    dx, dy = -(y2 - y1) / length * thickness / 2, (x2 - x1) / length * thickness / 2
    return [(x1 + dx, y1 + dy), (x2 + dx, y2 + dy), (x2 - dx, y2 - dy), (x1 - dx, y1 - dy)]


def _color(shape):
    return shape[5] if shape[0] == "line" else shape[-1]


def _box(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _cylinder(x1, x2, cy, cz, radius, color):
    """Roue ou balle ronde : cylindre couché, d'axe parallèle à la largeur."""
    ring = [(cy + radius * math.cos(i * math.pi / 8), cz + radius * math.sin(i * math.pi / 8)) for i in range(16)]
    faces = []
    for i, ((ya, za), (yb, zb)) in enumerate(zip(ring, ring[1:] + ring[:1])):
        light = 0.85 + 0.35 * math.sin((i + 0.5) * math.pi / 8)  # plus clair sur le dessus
        faces.append(([(x1, ya, za), (x2, ya, za), (x2, yb, zb), (x1, yb, zb)], shade(color, light), None))
    faces.append(([(x1, y, z) for y, z in ring], color, (-1, 0)))
    faces.append(([(x2, y, z) for y, z in ring], color, (1, 0)))
    return faces


def _wheel(box, rim, width, unit):
    """Roue ronde à partir du rectangle vu de dessus, avec sa jante sur le flanc extérieur."""
    x1, y1, x2, y2 = box
    radius = min(y2 - y1, unit * 2.6) / 2
    cy = (y1 + y2) / 2
    faces = _cylinder(x1, x2, cy, radius, radius, TYRE)
    if rim:
        left = (x1 + x2) / 2 < width / 2
        x, side = (x1 - 0.05, -1) if left else (x2 + 0.05, 1)
        faces.append(([(x, cy + radius * 0.55 * math.cos(i * math.pi / 6),
                        radius + radius * 0.55 * math.sin(i * math.pi / 6)) for i in range(12)], rim, (side, 0), 0.3))
    return faces


def _beam(x1, x2, y1, z1, y2, z2, thickness, color):
    """Poutre inclinée de (y1, z1) à (y2, z2), y1 étant à l'avant."""
    low, high = z1, z1 + thickness
    far_low, far_high = z2, z2 + thickness
    return [([(x1, y1, high), (x2, y1, high), (x2, y2, far_high), (x1, y2, far_high)], color, None),
            ([(x1, y1, low), (x1, y1, high), (x1, y2, far_high), (x1, y2, far_low)], shade(color, 0.75), (-1, 0)),
            ([(x2, y1, low), (x2, y1, high), (x2, y2, far_high), (x2, y2, far_low)], shade(color, 0.75), (1, 0)),
            ([(x1, y1, low), (x2, y1, low), (x2, y1, high), (x1, y1, high)], shade(color, 0.85), (0, -1))]


def _telehandler_boom(w, h, unit, carrying):
    """Flèche relevée du chariot télescopique ; son godet n'est là que sans outil attelé."""
    faces = _beam(0.58 * w, 0.75 * w, 0.14 * h, unit * 2.6, 0.93 * h, unit * 1.6, unit * 0.55, "#d8201f")
    if not carrying:
        faces += _prism([(0.1 * w, 0), (0.9 * w, 0), (0.83 * w, 0.16 * h), (0.17 * w, 0.16 * h)],
                        unit * 2.3, unit * 3.4, "#1c1e1f")
    return faces


def _machine(drawing, w, h, tractor=False):
    """Faces d'une machine ou d'un outil : (points 3D, couleur, normale au sol)."""
    unit = max(1.2, min(w, h) * 0.3)
    stacked = []  # (boîte, haut) des carrosseries déjà posées
    wheels, faces = [], []
    for shape in drawing:
        points, color = _outline(shape), _color(shape)
        box = _box(points)
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        if color == TYRE and shape[0] == "rect":
            wheels.append([box, None])
            continue
        if color == TREAD:
            continue
        hub = next((wheel for wheel in wheels
                    if shape[0] == "rect" and shape[3] < (wheel[0][2] - wheel[0][0]) * 0.5
                    and wheel[0][0] - 0.01 <= cx <= wheel[0][2] + 0.01 and wheel[0][1] <= cy <= wheel[0][3]), None)
        if hub is not None:
            hub[1] = color
            continue
        under = max((top for (x1, y1, x2, y2), top in stacked if x1 <= cx <= x2 and y1 <= cy <= y2), default=None)
        if shape[0] == "line":
            level = under if under is not None else unit
            faces += _prism(points, max(level - 0.3, 0), level + 0.3, color)
            continue
        bottom = unit * 0.4 if under is None else under
        top = bottom + unit * (1.0 if under is None else 0.55)
        if (tractor and under is None and shape[0] == "rect" and cy > h * 0.55
                and 0.38 * w < shape[3] < 0.75 * w and shape[4] > 0.25 * h):
            # Cabine vitrée : un socle, les vitres, puis le toit.
            top = bottom + unit * 2.3
            faces += _prism(points, bottom, bottom + unit * 0.7, color)[:-1]
            faces += _prism(points, bottom + unit * 0.7, top - unit * 0.3, GLAZING)[:-1]
            faces += _prism(points, top - unit * 0.3, top, color)
        else:
            faces += _prism(points, bottom, top, color)
        stacked.append((box, top))
    for box, rim in wheels:
        faces += _wheel(box, rim, w, unit)
    return faces


def _decor(style, w, h):
    """Décor en volume : (faces, formes à plat)."""
    drawing = shapes.drawing(style, w, h)
    if style in shapes.GROUND_STYLES:
        return [], drawing
    if style == "cloture":
        faces = []
        for shape in drawing:
            if shape[0] == "rect":
                faces += _prism(_outline(shape), 0, 2.6, shape[-1])
        for z in (1.1, 2.0):
            faces += _prism([(0, h * 0.4), (w, h * 0.4), (w, h * 0.6), (0, h * 0.6)], z, z + 0.3, "#9a7648")
        return faces, []
    if style == "haie":
        faces = []
        step = w / max(1, int(w / 4))
        for i in range(max(1, int(w / 4))):
            box = [(i * step, h * 0.1), ((i + 1) * step, h * 0.1), ((i + 1) * step, h * 0.9), (i * step, h * 0.9)]
            faces += _prism(box, 0, 3.0 + (i % 2) * 0.6, "#3f7a35")
        return faces, []
    if style == "arbre":
        def ring(ratio):
            return [(w / 2 + w / 2 * ratio * math.cos(i * math.pi / 6), h / 2 + h / 2 * ratio * math.sin(i * math.pi / 6))
                    for i in range(12)]
        size = min(w, h)
        faces = _prism(ring(0.18), 0, size * 0.55, "#6e4a2a")
        for ratio, low, high, color in ((0.75, 0.5, 0.75, "#356e2f"), (1.0, 0.75, 1.15, "#3f7f35"),
                                        (0.65, 1.15, 1.4, "#4f9141")):
            faces += _prism(ring(ratio), size * low, size * high, color)
        return faces, []
    if style == "balle-ronde":
        radius = min(h / 2, w / 2)
        return _cylinder(0, w, h / 2, radius, radius, "#d9b95c"), []
    if style == "balle-carree":
        return _prism([(0, 0), (w, 0), (w, h), (0, h)], 0, h * 0.9, "#dcc066"), []
    if style in ("vache", "mouton"):
        body, head = ("#f2f0ea", "#2b2b2b") if style == "vache" else ("#eae6da", "#3b342e")
        leg = h * 0.18
        faces = []
        for x, y in ((0.12, 0.3), (0.68, 0.3), (0.12, 0.8), (0.68, 0.8)):
            faces += _prism([(x * w, y * h), ((x + 0.2) * w, y * h), ((x + 0.2) * w, (y + 0.1) * h),
                             (x * w, (y + 0.1) * h)], 0, leg, head)
        faces += _prism([(0.08 * w, 0.24 * h), (0.92 * w, 0.24 * h), (0.92 * w, h), (0.08 * w, h)],
                        leg, leg + h * 0.3, body)
        faces += _prism([(0.28 * w, 0), (0.72 * w, 0), (0.72 * w, 0.26 * h), (0.28 * w, 0.26 * h)],
                        leg + h * 0.2, leg + h * 0.45, head)
        return faces, []
    return _prism([(0, 0), (w, 0), (w, h), (0, h)], 0, 2, "#8fa3b0"), []


def _building(style, w, h):
    """Faces (points 3D) d'un bâtiment : murs puis toit."""
    height = BUILDING_HEIGHTS.get(style, 8)
    wall = WALLS.get(style, "#d8cbb6")
    if style == "silo":
        disc = [(w / 2 * (1 + math.cos(i * math.pi / 8)), h / 2 * (1 + math.sin(i * math.pi / 8))) for i in range(16)]
        cap = [(w / 2 + (x - w / 2) * 0.6, h / 2 + (y - h / 2) * 0.6) for x, y in disc]
        return _prism(disc, 0, height, wall) + _prism(cap, height, height + 2, "#9aa5ab")
    base = [(0, 0), (w, 0), (w, h), (0, h)]
    faces = _prism(base, 0, height, wall)[:-1]  # sans le dessus
    roof = next((_color(s) for s in shapes.drawing(style, w, h)), "#a9886a")
    if style == "stabulation":
        roof = "#8a6a48"
    rise = min(w, h) * 0.22
    top = height + rise
    if w >= h:
        a, b = (0, h / 2, top), (w, h / 2, top)
        faces += [([(0, 0, height), (w, 0, height), b, a], roof, (0, -0.5)),
                  ([(w, h, height), (0, h, height), a, b], roof, (0, 0.5)),
                  ([(0, h, height), (0, 0, height), a], wall, (-1, 0)),
                  ([(w, 0, height), (w, h, height), b], wall, (1, 0))]
    else:
        a, b = (w / 2, 0, top), (w / 2, h, top)
        faces += [([(0, h, height), (0, 0, height), a, b], roof, (-0.5, 0)),
                  ([(w, 0, height), (w, h, height), b, a], roof, (0.5, 0)),
                  ([(0, 0, height), (w, 0, height), a], wall, (0, -1)),
                  ([(w, h, height), (0, h, height), b], wall, (0, 1))]
    # porte sur la façade avant
    faces.append(([(w * 0.38, h, 0), (w * 0.62, h, 0), (w * 0.62, h, height * 0.6), (w * 0.38, h, height * 0.6)],
                  DOOR, (0, 1)))
    return faces


def _prism(points, bottom, top, color, sides=True):
    """Faces d'un prisme : (points 3D, couleur, normale au sol ou None pour le dessus)."""
    area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]))
    if area < 0:
        points = points[::-1]
    faces = []
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        length = math.hypot(x2 - x1, y2 - y1)
        if sides and length:
            faces.append(([(x1, y1, bottom), (x2, y2, bottom), (x2, y2, top), (x1, y1, top)], color,
                          ((y2 - y1) / length, -(x2 - x1) / length)))
    faces.append(([(x, y, top) for x, y in points], color, None))
    return faces


def shade(color, factor):
    value = int(color[1:], 16)
    return "#" + "".join(f"{max(0, min(255, round((value >> shift & 255) * factor))):02x}" for shift in (16, 8, 0))


def scene(items, table, azimuth=30.0, elevation=40.0):
    """Liste de (points à l'écran, couleur), dans l'ordre où les peindre.

    Coordonnées en centimètres, centrées sur la table ; y vers le bas.
    """
    width, depth = table
    az, el = math.radians(azimuth), math.radians(min(max(elevation, 15), 90))
    cos_az, sin_az, sin_el, cos_el = math.cos(az), math.sin(az), math.sin(el), math.cos(el)

    def turn(x, y):
        x, y = x - width / 2, y - depth / 2
        return x * cos_az - y * sin_az, x * sin_az + y * cos_az

    def project(x, y, z):
        rx, ry = turn(x, y)
        return rx, ry * sin_el - z * cos_el

    ground, volumes = [], []
    table_top = [(0, 0), (width, 0), (width, depth), (0, depth)]
    for face in _prism(table_top, -3, 0, "#dcebd3"):
        points, color, normal = face
        if normal is None:
            ground.append(([project(*p) for p in points], color))
        elif normal[0] * sin_az + normal[1] * cos_az > 1e-6:
            ground.append(([project(*p) for p in points], "#8a6f50"))

    front = [i for i in items if i.get("hitch") and hitch.slot(i["kind"], i["detail"]) == hitch.FRONT]
    carriers = {i["hitch"] for i in front}
    booms = {i.get("uid") for i in items
             if i.get("uid") and hitch.style(i["kind"], i["detail"]) == "modele-manitou"}

    for item in items:
        x, y, w, h = item["x"], item["y"], item["width"], item["height"]
        angle = math.radians(item.get("rotation") or 0)
        cos_a, sin_a = math.cos(angle), math.sin(angle)

        def place(px, py):
            px, py = px - w / 2, py - h / 2
            return x + w / 2 + px * cos_a - py * sin_a, y + h / 2 + px * sin_a + py * cos_a

        kind = item["kind"]
        style = shapes.style_of(kind, item["detail"])
        flat, faces, lift = [], [], 0.0
        if kind == "Parcelle":
            raised = CROP_HEIGHTS.get(style)
            for index, shape in enumerate(shapes.drawing(style, w, h)):
                if raised and index:
                    faces += _prism(_outline(shape), 0, raised, _color(shape))
                else:
                    flat.append((_outline(shape), _color(shape)))
        elif kind == "Bâtiment":
            faces = _building(style, w, h)
        elif kind == "Décor":
            faces, drawing = _decor(style, w, h)
            flat = [(_outline(shape), _color(shape)) for shape in drawing]
        else:
            drawing = shapes.drawing(style, w, h)
            tractor = hitch.can_pull(kind, item["detail"]) and style.partition(":")[0] not in (
                "telescopique", "modele-manitou")
            if style == "modele-manitou":
                # Flèche et godet sont refaits en relief.
                drawing = [s for s in drawing if _box(_outline(s))[1] >= 0.29 * h
                           and not (_color(s) in ("#d8201f", "#ffffff") and _box(_outline(s))[0] > 0.55 * w)]
            faces = _machine(drawing, w, h, tractor)
            if style == "modele-manitou":
                faces += _telehandler_boom(w, h, max(1.2, min(w, h) * 0.3), item.get("uid") in carriers)
            if item.get("hitch") in booms and hitch.slot(kind, item["detail"]) == hitch.FRONT:
                lift = 5.5
        for points, color in flat:
            ground.append(([project(*place(px, py), 0) for px, py in points], color))
        visible = []
        for points, color, normal, *bias in faces:
            placed = [(*place(px, py), z + lift) for px, py, z in points]
            light = 1.0
            if normal is not None:
                nx = normal[0] * cos_a - normal[1] * sin_a
                ny = normal[0] * sin_a + normal[1] * cos_a
                facing = nx * sin_az + ny * cos_az
                if facing <= 1e-6 and abs(math.hypot(*normal) - 1) < 1e-6:
                    continue  # paroi tournée de l'autre côté
                light = 0.62 + 0.25 * max(0.0, facing) + 0.08 * (nx * cos_az - ny * sin_az)
            # de bas en haut, puis du fond vers l'avant
            heights = [p[2] for p in placed]
            near = sum(turn(p[0], p[1])[1] for p in placed) / len(placed)
            key = near * cos_el + sum(heights) / len(heights) * sin_el
            if color == DOOR:
                key += max(w, h)  # la porte se peint après son mur
            key += sum(bias)  # la jante se peint après son pneu
            visible.append((key, [project(*p) for p in placed], shade(color, light)))
        if visible:
            visible.sort(key=lambda face: face[0])
            centre = turn(x + w / 2, y + h / 2)[1]
            volumes.append((centre, [(points, color) for _, points, color in visible]))
    volumes.sort(key=lambda entry: entry[0])
    return ground + [face for _, faces in volumes for face in faces]


def bounds(faces):
    return _box([point for points, _ in faces for point in points])
