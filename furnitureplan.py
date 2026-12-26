"""v195 (the user: «now that the walls, doors and windows are solved, shall we go to the furniture and objects?» — both ways: Deepy
proposes, the user puts it right in Photoshop). The furniture of a storey marked on the plan's Photoshop file:

- a layer per piece, named with what it is («Llit», «Sofà», «Taula»…), the piece drawn on it (outlined or painted); or
- a layer «Mobles» with a rectangle for each piece and, inside each, its name written with the text tool (a text layer is named with
  its text).

Each piece is measured on the plan (where, how big, which way it is turned); its back goes to the nearest wall (a bed's head, a sofa's
back); its height is the usual one for what it is. The scale and the place are those of the storey's walls already built."""
from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

import cv2
import numpy as np

FURNITURE_LAYER_WORDS = ("mobl", "muebl", "furniture", "mobiliari")

# what a name means (Catalan, Spanish, English), most particular first: the shape the plugin builds, its usual height, whether it
# stands with its back to a wall
WORDS: list[tuple[str, str, float, bool]] = [
    (r"tauleta de nit|mesita|mesa de noche|nightstand|bedside", "nightstand", 0.55, True),
    (r"tauleta|mesa (de )?centro|coffee|taula baixa|mesa baja", "table", 0.42, False),
    (r"llit|cama|bed\b|lliteres|litera", "bed", 0.55, True),
    (r"sof[aà]|sofa|couch|chaise", "sofa", 0.85, True),
    (r"butaca|sill[oó]n|armchair", "armchair", 0.85, True),
    (r"gandula|tumbona|hamaca|lounger|sun ?bed", "lounger", 0.4, False),
    (r"tamboret|taburete|stool", "stool", 0.65, False),
    (r"banc\b|banco|bench", "bench", 0.45, True),
    (r"cadira|silla|chair", "chair", 0.9, False),
    # v206: an office: screens on the desks, filing cabinets, glass partitions, beams and lights under the ceiling (before «lamp»…)
    (r"ordinador|ordenador|pantalla|monitor|computer|\bpc\b|imac", "monitor", 0.45, False),
    (r"arxivador|archivador|filing|file cabinet", "cabinet", 1.3, True),
    (r"mampara|paret de vidre|pared de vidrio|glass wall|glass partition|vidriera", "glass_wall", 2.6, False),
    (r"\bbiga|\bviga|beam|truss|gelosia|celosia", "beam", 0.5, False),
    (r"llums? penjants?|l[aà]mpad(a|es) penjants?|colgante|pendant|suspensi", "pendant", 0.9, False),
    (r"escriptori|escritorio|desk", "desk", 0.75, True),
    # v201 (the user: «the kitchen sink and the hob should go on their own»): set in a counter, they sit on its top
    (r"pica de cuina|aiguera|fregadero|kitchen sink", "kitchen_sink", 0.3, False),
    (r"fogons|fogo\b|focs|vitro|placa|plaques|inducci|hob|cooktop|fogones|fuegos", "hob", 0.02, False),
    (r"moble (de la )?tele|moble tv|mueble (de la )?(tv|tele)|tv unit|tv stand", "cabinet", 0.5, True),
    (r"illa|isla|island", "counter", 0.9, False),
    (r"taulell|encimera|counter|cuina|cocina|kitchen|forn|horno", "counter", 0.9, True),
    (r"taula|mesa|table|menjador|comedor", "table", 0.75, False),
    (r"armari|armario|wardrobe|closet|vestidor", "wardrobe", 2.1, True),
    (r"prestatg|estanter|librer|shelf|bookcase", "shelf", 1.8, True),
    (r"calaixera|c[oó]moda|aparador|bufet|moble|mueble|cabinet|sideboard|consola", "cabinet", 0.85, True),
    (r"nevera|frigor|fridge|refrigerat", "fridge", 1.85, True),
    (r"v[aà]ter|wc|inodor|toilet|water", "toilet", 0.75, True),
    (r"lavabo|pica|fregadero|sink|lavamans", "sink", 0.85, True),
    (r"banyera|ba[nñ]era|bathtub|bath\b", "bathtub", 0.55, True),
    (r"dutxa|ducha|shower", "shower", 2.0, True),
    (r"tele|tv|televis", "tv", 0.6, True),
    (r"l[aà]mpada|lampara|lamp|llum", "lamp", 1.6, False),
    (r"planta|plant|test\b|maceta|arbust", "plant", 1.0, False),
    (r"catifa|alfombra|rug|carpet", "rug", 0.02, False),
    (r"puf|pouf", "pouf", 0.4, False),
    (r"quadre|cuadro|picture|painting", "picture", 0.8, True),
    (r"cotxe|coche|car\b", "car", 1.45, False),
]


# v197 (the user: «and bicycles, etc.: it has to know any object, by layers; two bicycles, one layer with two bicycles»): any other
# thing is a block with its name, the size drawn and a likely height
OTHER_HEIGHTS: list[tuple[str, float]] = [
    (r"bicicleta|bici\b|bicycle|bike", 1.05), (r"moto|scooter|motorbike", 1.15), (r"patinet|patinete", 1.1),
    (r"barbacoa|barbacoa|bbq|grill", 1.0), (r"rentadora|lavadora|washing|assecadora|secadora|dryer|rentaplats|lavavajillas|dishwasher", 0.85),
    (r"forn|horno|oven|microones|microondas", 0.9), (r"piano", 1.3), (r"para-?sol|sombrilla|parasol|umbrella", 2.3),
    (r"gronxador|columpio|swing", 2.0), (r"tobogan|slide", 1.6), (r"cotxet|carrito|pram|stroller", 1.05),
    (r"llar de foc|chimenea|fireplace", 1.1), (r"estufa|calefactor|stove|heater|radiador|radiator", 0.7),
    (r"caixa|caja|box|baul|bagul|trunk", 0.5), (r"maleta|suitcase", 0.7), (r"cistella|cesta|basket|paperera|papelera|bin|cubell|cubo", 0.45),
    (r"test|maceta|jardinera|planter", 0.6), (r"arbre|arbol|tree", 3.0), (r"font|fuente|fountain", 1.2), (r"jacuzzi|hidromassatge", 0.9),
    (r"escala|ladder", 2.0), (r"mirall|espejo|mirror", 1.6), (r"penjador|perchero|coat", 1.75), (r"sabater|zapatero", 1.0),
    (r"bateria|drums|guitarra|guitar", 1.0), (r"ordinador|ordenador|computer|pantalla|monitor", 0.45), (r"altaveu|altavoz|speaker", 1.0),
    (r"aire condicionat|aire acondicionado|air conditioner", 0.6), (r"caseta|casita|doghouse|kennel", 0.8), (r"gos|perro|dog|gat|gato|cat", 0.5),
]
DEFAULT_HEIGHT = 0.8


# v200 (the user: «each layer has to have a different colour: the toilets one, the chairs another…»): a colour for each kind, the same
# in every file; things the plugin does not know take one of the rest, not used yet in that file
KIND_COLOURS = {
    "bed": (231, 76, 140), "sofa": (142, 68, 173), "armchair": (190, 90, 220), "chair": (243, 156, 18), "stool": (211, 84, 0),
    "bench": (176, 122, 60), "table": (139, 87, 42), "desk": (128, 128, 0), "nightstand": (250, 128, 114), "wardrobe": (30, 110, 60),
    "cabinet": (205, 170, 120), "shelf": (95, 75, 140), "counter": (84, 110, 122), "fridge": (93, 173, 226), "toilet": (0, 188, 212),
    "sink": (22, 160, 133), "bathtub": (41, 98, 255), "shower": (120, 144, 200), "tv": (40, 40, 40), "lamp": (255, 214, 0),
    "plant": (46, 204, 64), "rug": (240, 200, 80), "pouf": (255, 99, 71), "lounger": (0, 150, 136), "picture": (160, 160, 160),
    "car": (200, 30, 30), "hob": (183, 28, 28), "kitchen_sink": (120, 144, 156),
    "monitor": (20, 20, 120), "glass_wall": (0, 170, 255), "beam": (90, 90, 90), "pendant": (255, 170, 0),  # v206
}
SPARE_COLOURS = [(230, 25, 75), (60, 180, 75), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 240, 240), (240, 50, 230), (210, 245, 60),
                 (250, 190, 212), (0, 128, 128), (220, 190, 255), (170, 110, 40), (128, 0, 0), (170, 255, 195), (0, 0, 128)]


def colour_for(name: str, used: set[tuple[int, int, int]]) -> tuple[int, int, int]:
    """A kind's colour: its own if the plugin knows it, else the first spare one not in used (which it is added to)."""
    shape = kind_of(name)[0]
    if shape in KIND_COLOURS and KIND_COLOURS[shape] not in used:  # two layers of one kind («Taules», «Tauletes»): each its own
        colour = KIND_COLOURS[shape]
    else:
        free = [spare for spare in SPARE_COLOURS if spare not in used] or SPARE_COLOURS
        # the spare one farthest from those already used: no two layers alike (a green table by green plants)
        colour = max(free, key=lambda spare: min((sum((a - b) ** 2 for a, b in zip(spare, other)) for other in used), default=0))
    used.add(colour)
    return colour


def plural(name: str) -> str:
    """v199: a kind's layer name: «llit» → «Llits», «cadira» → «Cadires», «butaca» → «Butaques», «tauleta de nit» → «Tauletes de nit»."""
    words = str(name or "").strip().split(" ", 1)
    first = words[0]
    low = first.casefold()
    if low.endswith(("s", "x")):
        many = first
    elif low.endswith("ca"):
        many = first[:-2] + "ques"
    elif low.endswith("ga"):
        many = first[:-2] + "gues"
    elif low.endswith("a"):
        many = first[:-1] + "es"
    else:
        many = first + "s"
    rest = words[1:]
    if rest and " " not in rest[0] and re.fullmatch(r"\w+(ant|ent|al|ar)", rest[0].casefold()):  # v207: «llum penjant» → «Llums penjants»
        rest = [rest[0] + "s"]
    out = " ".join([many] + rest)
    return out[:1].upper() + out[1:]


def kind_of(name: str) -> tuple[str | None, float, bool]:
    """What any piece is: a known furniture shape (its height, back to a wall) or None for a plain block with a likely height."""
    meant = meaning(name)
    if meant:
        return meant
    words = re.sub(r"\s*\d+$", "", plain(name))
    for form in (words, singular(words)):
        for pattern, height in OTHER_HEIGHTS:
            if re.search(pattern, form):
                return None, height, False
    return None, DEFAULT_HEIGHT, False


LONG_BACK = {"sofa", "bench", "desk", "counter", "cabinet", "wardrobe", "shelf", "tv", "picture", "nightstand"}
SHORT_BACK = {"bed", "toilet"}


def plain(text: str) -> str:
    return unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().casefold().strip()


def singular(words: str) -> str:
    """v196 (the user: a layer for each kind: «Llits», «Armaris», «Tauletes de nit»…): each word in the singular, as far as Catalan,
    Spanish and English plurals go (cadires → cadira, butaques → butaca, llits → llit, sofàs → sofa, mesas → mesa, beds → bed)."""
    out = []
    for word in words.split():
        if len(word) > 4 and word.endswith("ques"):
            word = word[:-4] + "ca"
        elif len(word) > 4 and word.endswith("gues"):
            word = word[:-4] + "ga"
        elif len(word) > 4 and word.endswith("es") and not word.endswith(("ies", "ces")):
            word = word[:-2] + "a" if not word.endswith(("ches", "shes", "sses")) else word[:-2]
        elif len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "ia"
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        out.append(word)
    return " ".join(out)


def meaning(name: str) -> tuple[str, float, bool] | None:
    """The shape, usual height and «back to a wall» of a piece's name (in the singular or the plural), or None when it says no piece."""
    words = re.sub(r"\s*\d+$", "", plain(name))
    forms = (words, singular(words))
    for pattern, shape, height, backed in WORDS:  # the most particular first, in either form (v201: «Piques de cuina» is no counter)
        if any(re.search(plain(pattern), form) for form in forms):
            return shape, height, backed
    return None


def is_furniture_layer(name: str) -> bool:
    """The layer of rectangles with names written in them: called «Mobles» (or «Muebles», «Furniture»), not «Moble tele»."""
    return re.fullmatch(r"(mobles|muebles|furniture|mobiliari|mobiliario|mobles \d+|muebles \d+)", plain(name)) is not None


def _split(filled: np.ndarray) -> list[np.ndarray]:
    """v202 (the user's L-shaped sofa came out one deep block): a piece that is not a rectangle (an L, a U), in its rectangles, each a
    piece of the same kind (a corner sofa: two lengths of sofa)."""
    contours, _ = cv2.findContours(filled.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return [filled]
    contour = max(contours, key=cv2.contourArea)
    (_, _), (w, h), _ = cv2.minAreaRect(contour)
    if w * h <= 0 or cv2.contourArea(contour) / (w * h) >= 0.8:
        return [filled]
    try:
        from . import drawnwalls
    except ImportError:
        import drawnwalls
    boxes = drawnwalls.wall_boxes(filled.astype(np.uint8) * 255)
    total = float(filled.sum())
    parts = []
    for x0, z0, x1, z1 in boxes:
        part = np.zeros_like(filled)
        part[int(round(z0)):int(round(z1)), int(round(x0)):int(round(x1))] = 1
        part &= filled
        if part.sum() >= 0.12 * total:
            parts.append(part)
    return parts if len(parts) > 1 else [filled]


def _pieces(mask: np.ndarray) -> list[np.ndarray]:
    """Each piece drawn on a layer, outlined or painted, filled (an L or a U in its rectangles)."""
    line = (mask > 0).astype(np.uint8)
    line = cv2.morphologyEx(line, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(line, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for contour in contours:
        if cv2.contourArea(contour) < 60:
            continue
        filled = np.zeros_like(line)
        cv2.drawContours(filled, [contour], -1, 1, cv2.FILLED)
        parts = _split(filled)
        for part in parts:  # the parts of one piece know each other (they face the same way)
            out.append(part if len(parts) == 1 else _Part(part, id(filled)))
    return out


class _Part(np.ndarray):
    """A piece's part (of an L or a U): a mask that remembers which piece it belongs to."""
    def __new__(cls, mask: np.ndarray, group: int):
        made = np.asarray(mask).view(cls)
        made.group = group
        return made

    def __array_finalize__(self, other):
        self.group = getattr(other, "group", None)


def read_layers(layers: list[dict], skip: set[int]) -> list[dict[str, Any]]:
    """The pieces marked on a plan's layers: {"name", "mask"}. Layers in skip (the plan, the walls, the doors…) are not looked at."""
    pieces: list[dict[str, Any]] = []
    labels: list[tuple[str, tuple[float, float]]] = []
    boards = [layer for layer in layers if id(layer) not in skip and is_furniture_layer(layer["name"])]
    board_ids = {id(layer) for layer in boards}
    for layer in boards:
        for mask in _pieces(layer["rgba"][..., 3] > 60):
            pieces.append({"name": "", "mask": np.asarray(mask), "group": getattr(mask, "group", None)})
    for layer in layers:  # v197: any visible layer is a kind of thing (known furniture or not)
        if id(layer) in skip or id(layer) in board_ids or not layer.get("visible", True):
            continue
        alpha = layer["rgba"][..., 3] > 60
        if not alpha.any():
            continue
        ys, xs = np.nonzero(alpha)
        centre = (float(xs.mean()), float(ys.mean()))
        inside = next((piece for piece in pieces if not piece["name"] and piece["mask"][int(centre[1]), int(centre[0])]
                       and alpha.sum() < 0.4 * piece["mask"].sum()), None)
        if inside is not None:  # a name written in a rectangle of «Mobles» (small: a rug under a table is no name)
            inside["name"] = layer["name"]
            labels.append((layer["name"], centre))
            continue
        drawn = _pieces(alpha)  # a layer of its own: each thing drawn on it is one piece of that kind (all the beds on «Llits»)
        for number, mask in enumerate(drawn, 1):
            pieces.append({"name": layer["name"] if len(drawn) == 1 else f"{layer['name']} {number}", "mask": np.asarray(mask),
                           "group": getattr(mask, "group", None)})
    return [piece for piece in pieces if piece["mask"].sum() > 60]


def placed(piece: dict[str, Any], walls: np.ndarray | None) -> dict[str, Any]:
    """Where a piece stands on the plan, in pixels: centre, width across its front, depth, and which way its front faces (an angle
    on the plan, 0 = towards the plan's bottom), its back towards the nearest wall when it stands against one."""
    contours, _ = cv2.findContours(piece["mask"].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    (cx, cy), (w, h), angle = cv2.minAreaRect(max(contours, key=cv2.contourArea))
    # the rectangle's axes: u along its first side, v along the second
    a = math.radians(angle)
    u = np.array([math.cos(a), math.sin(a)])
    v = np.array([-math.sin(a), math.cos(a)])
    # nearly upright: made upright
    turn = (angle % 90)
    if min(turn, 90 - turn) < 8:
        if abs(math.sin(a)) > abs(math.cos(a)):  # its first side runs up and down: w is the height on the plan
            w, h = h, w
        u, v = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    meant = kind_of(piece["name"])
    sides = [(v, h / 2, w), (-v, h / 2, w), (u, w / 2, h), (-u, w / 2, h)]  # (outward direction, distance to that side, its length)
    # which sides it can have its back on: a sofa, a wardrobe, a counter on a long one; a bed (its head) and a toilet on a short one
    longest = max(w, h)
    if meant[0] in LONG_BACK:
        allowed = [index for index, side in enumerate(sides) if side[2] >= longest - 0.5]
    elif meant[0] in SHORT_BACK:
        allowed = [index for index, side in enumerate(sides) if side[2] <= min(w, h) + 0.5]
    else:
        allowed = list(range(4))
    back = None
    if walls is not None and walls.any() and meant[2]:
        free = cv2.distanceTransform((walls == 0).astype(np.uint8), cv2.DIST_L2, 3)
        reach = []
        for index, (direction, half, _length) in enumerate(sides):
            if index not in allowed:
                reach.append(1e9)
                continue
            x, y = cx + direction[0] * (half + 2), cy + direction[1] * (half + 2)
            xi, yi = int(round(x)), int(round(y))
            reach.append(float(free[yi, xi]) if 0 <= yi < free.shape[0] and 0 <= xi < free.shape[1] else 1e9)
        back = int(np.argmin(reach))
    if back is None:  # no wall to lean on: the front faces down the plan along the shorter side
        back = 0 if w >= h else 2
        if back not in allowed:
            back = allowed[0]
    direction, half, length = sides[back]
    front = -direction
    depth = 2 * half
    return {"centre": (float(cx), float(cy)), "width": float(length), "depth": float(depth),
            "front": (float(front[0]), float(front[1])), "shape": meant[0], "height": meant[1]}


def placements(pieces: list[dict[str, Any]], walls: np.ndarray | None) -> list[dict[str, Any]]:
    """Each piece placed on the plan (pixels), with its name and its four corners (to draw it). The parts of one piece (an L-shaped
    sofa) all face as its biggest part does."""
    places = [placed(piece, walls) for piece in pieces]
    groups: dict[int, list[int]] = {}
    for index, piece in enumerate(pieces):
        if piece.get("group") is not None:
            groups.setdefault(piece["group"], []).append(index)
    for members in groups.values():
        lead = max(members, key=lambda index: places[index]["width"] * places[index]["depth"])
        fx, fy = places[lead]["front"]
        for index in members:
            if index == lead:
                continue
            px, py = places[index]["front"]
            if abs(px * fx + py * fy) < 0.5:  # a quarter round from the lead: its width and depth change places
                places[index]["width"], places[index]["depth"] = places[index]["depth"], places[index]["width"]
            places[index]["front"] = (fx, fy)
        # v202: an L-shaped sofa is a sofa with a chaise longue: its smaller parts are the chaise (a long seat, no back); a corner
        # sofa («racó», «rinconera», «corner» in the name) keeps a back on each
        lead_name = plain(pieces[lead]["name"])
        if places[lead]["shape"] == "sofa" and not re.search(r"raco|rincon|esquin|corner", lead_name):
            for index in members:
                if index != lead:
                    places[index]["part"] = "chaise"
    out = []
    for piece, where in zip(pieces, places):
        cx, cy = where["centre"]
        fx, fz = where["front"]
        sx, sz = fz, -fx  # across the front
        half_w, half_d = where["width"] / 2, where["depth"] / 2
        corners = [(cx + sx * a * half_w + fx * b * half_d, cy + sz * a * half_w + fz * b * half_d) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        out.append({**where, "name": piece["name"] or "Moble", "corners": [[round(x, 1), round(y, 1)] for x, y in corners]})
    return out


LIKELY = {"chair": (0.4, 0.65), "stool": (0.3, 0.5)}  # v202: metres, least and most, across and deep
ON_TOP = {"hob", "kitchen_sink", "tv", "lamp", "picture", "monitor"}
CEILING = {"beam", "pendant"}  # v206: their top against the ceiling
UNDER = {"counter", "cabinet", "table", "desk", "nightstand", "shelf"}
TV_UNIT = r"moble (de la )?tele|moble tv|mueble (de la )?(tv|tele)|tv unit|tv stand"


def stacked(made: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """v201: a hob, a kitchen sink, a TV (…) whose middle stands on a counter, a cabinet, a table: set on its top. And a TV unit with no
    TV on it gets one, on its top."""
    def footprint(item):
        x, z = item["position"][0], item["position"][2]
        w, d = item["size"]["w"], item["size"]["d"]
        if abs(abs(item["rotation"][1]) % 180 - 90) < 1:
            w, d = d, w
        return x - w / 2, x + w / 2, z - d / 2, z + d / 2

    bases = [item for item in made if item.get("shape") in UNDER]
    for item in made:
        if item.get("shape") not in ON_TOP:
            continue
        x, z = item["position"][0], item["position"][2]
        under = [base for base in bases if base is not item and footprint(base)[0] <= x <= footprint(base)[1] and footprint(base)[2] <= z <= footprint(base)[3]]
        if under:
            item["position"][1] = round(max(float(base["size"]["h"]) for base in under), 3)
    for unit in [item for item in made if re.search(TV_UNIT, plain(item["name"]))]:
        x0, x1, z0, z1 = footprint(unit)
        if any(other.get("shape") == "tv" and x0 <= other["position"][0] <= x1 and z0 <= other["position"][2] <= z1 for other in made):
            continue
        width = round(min(1.6, max(0.6, max(unit["size"]["w"], 0.5) * 0.75)), 3)
        made.append({"type": "box", "shape": "tv", "name": "Tele", "rotation": list(unit["rotation"]), "style": {"mount": "stand"},
                     "position": [unit["position"][0], round(float(unit["size"]["h"]), 3), unit["position"][2]],
                     "size": {"w": width, "h": round(width * 0.62, 3), "d": 0.2}})
    return made


def furniture_objects(placed_pieces: list[dict[str, Any]], scale: float, centre: tuple[float, float], ceiling: float = 2.6) -> list[dict[str, Any]]:
    """The scene's objects for the placed pieces (metres, the walls' centre at 0, bottom-centred); turned so that each one's front
    (+Z of its own) faces as on the plan."""
    ox, oz = centre
    made = []
    for where in placed_pieces:
        shape, height, _backed = kind_of(where["name"])
        fx, fz = where["front"]
        turn = round(math.degrees(math.atan2(fx, fz)), 1)
        name = str(where["name"] or "Moble")
        width, depth = where["width"] * scale, where["depth"] * scale
        if shape in LIKELY:  # v202: a chair marked by its seat alone, or round a chair drawn askew, kept a chair's size
            low, high = LIKELY[shape]
            width, depth = min(high, max(low, width)), min(high, max(low, depth))
        style = {"part": "chaise", "arms": "no"} if where.get("part") == "chaise" and shape == "sofa" else None
        if style:
            name = "Chaise longue"
        made.append({"type": "box", **({"shape": shape} if shape else {}), **({"style": style} if style else {}), "name": name[:1].upper() + name[1:], "rotation": [0, turn, 0],
                     "position": [round((where["centre"][0] - ox) * scale, 3), 0.0, round((where["centre"][1] - oz) * scale, 3)],
                     "size": {"w": round(max(0.1, width), 3), "h": height, "d": round(max(0.05, depth), 3)}})
        if shape in CEILING:  # v206: hung from the ceiling
            made[-1]["position"][1] = round(max(0.0, ceiling - height), 3)
        if shape == "glass_wall":  # v206: floor to ceiling, as thin as a steel frame
            made[-1]["size"]["h"] = round(ceiling, 3)
            if made[-1]["size"]["d"] > made[-1]["size"]["w"]:
                made[-1]["size"]["d"], made[-1]["size"]["w"] = made[-1]["size"]["w"], made[-1]["size"]["d"]
                made[-1]["rotation"][1] = round((turn + 90 + 180) % 360 - 180, 1)
            made[-1]["size"]["d"] = 0.06
        if shape in ("hob", "kitchen_sink"):  # a dark glass hob, a steel sink
            made[-1]["color"] = "#1d1f22" if shape == "hob" else "#b9bec4"
    return stacked(made)
