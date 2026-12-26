"""Vue 3D du diorama, calculée sans bibliothèque : partagée entre le logiciel et le téléphone.

Projection orthographique ; les faces sont renvoyées de la plus lointaine à la plus proche.
Les volumes sont déduits des vues de dessus : ce qui est dessiné par-dessus est plus haut.
"""
import math

import hitch
import shapes

TYRE = "#222622"
DOOR = "#4a3b2c"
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


def _machine(drawing, w, h, tractor=False):
    """Prismes (contour, bas, haut, couleur) d'une machine ou d'un outil."""
    unit = max(1.2, min(w, h) * 0.3)
    solids, stacked = [], []  # stacked : (boîte, haut) des carrosseries déjà posées
    for shape in drawing:
        points, color = _outline(shape), _color(shape)
        box = _box(points)
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        under = max((top for (x1, y1, x2, y2), top in stacked if x1 <= cx <= x2 and y1 <= cy <= y2), default=None)
        if color == TYRE and shape[0] == "rect":
            solids.append((points, 0, min(shape[4], unit * 2.2), color))
        elif shape[0] == "line":
            level = under if under is not None else unit
            solids.append((points, max(level - 0.3, 0), level + 0.3, color))
        else:
            bottom = unit * 0.4 if under is None else under
            top = bottom + unit * (1.0 if under is None else 0.55)
            if (tractor and under is None and shape[0] == "rect" and cy > h * 0.55
                    and 0.38 * w < shape[3] < 0.75 * w and shape[4] > 0.25 * h):
                top = bottom + unit * 2.2  # la cabine dépasse le capot
            solids.append((points, bottom, top, color))
            stacked.append((box, top))
    return solids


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

    for item in items:
        x, y, w, h = item["x"], item["y"], item["width"], item["height"]
        angle = math.radians(item.get("rotation") or 0)
        cos_a, sin_a = math.cos(angle), math.sin(angle)

        def place(px, py):
            px, py = px - w / 2, py - h / 2
            return x + w / 2 + px * cos_a - py * sin_a, y + h / 2 + px * sin_a + py * cos_a

        kind = item["kind"]
        style = shapes.style_of(kind, item["detail"])
        flat, faces = [], []
        if kind == "Parcelle":
            raised = CROP_HEIGHTS.get(style)
            for index, shape in enumerate(shapes.drawing(style, w, h)):
                if raised and index:
                    faces += _prism(_outline(shape), 0, raised, _color(shape))
                else:
                    flat.append((_outline(shape), _color(shape)))
        elif kind == "Bâtiment":
            faces = _building(style, w, h)
        else:
            tractor = hitch.can_pull(kind, item["detail"]) and "manitou" not in style and style != "telescopique"
            for points, bottom, top, color in _machine(shapes.drawing(style, w, h), w, h, tractor):
                faces += _prism(points, bottom, top, color)
        for points, color in flat:
            ground.append(([project(*place(px, py), 0) for px, py in points], color))
        visible = []
        for points, color, normal in faces:
            placed = [(*place(px, py), z) for px, py, z in points]
            light = 1.0
            if normal is not None:
                nx = normal[0] * cos_a - normal[1] * sin_a
                ny = normal[0] * sin_a + normal[1] * cos_a
                facing = nx * sin_az + ny * cos_az
                if facing <= 1e-6 and len({p[2] for p in placed}) <= 2 and abs(math.hypot(*normal) - 1) < 1e-6:
                    continue  # paroi tournée de l'autre côté
                light = 0.62 + 0.25 * max(0.0, facing) + 0.08 * (nx * cos_az - ny * sin_az)
            # de bas en haut, puis du fond vers l'avant
            heights = [p[2] for p in placed]
            near = sum(turn(p[0], p[1])[1] for p in placed) / len(placed)
            key = near * cos_el + sum(heights) / len(heights) * sin_el
            if color == DOOR:
                key += max(w, h)  # la porte se peint après son mur
            visible.append((key, [project(*p) for p in placed], shade(color, light)))
        if visible:
            visible.sort(key=lambda face: face[0])
            centre = turn(x + w / 2, y + h / 2)[1]
            volumes.append((centre, [(points, color) for _, points, color in visible]))
    volumes.sort(key=lambda entry: entry[0])
    return ground + [face for _, faces in volumes for face in faces]


def bounds(faces):
    return _box([point for points, _ in faces for point in points])
