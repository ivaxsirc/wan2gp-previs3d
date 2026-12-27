"""v283: the names the user writes for SAM 3 (Magic Mask), which understands English only, in English: the usual things of a set from
a small Catalan and Spanish dictionary (at once, and always the same word), anything else through Deepy."""
from __future__ import annotations

import re
import unicodedata

WORDS = {
    # Catalan
    "cadira": "chair", "cadires": "chair", "taula": "table", "taules": "table", "tauleta": "side table", "tauleta de nit": "nightstand",
    "sofa": "sofa", "butaca": "armchair", "tamboret": "stool", "banc": "bench", "llit": "bed", "llits": "bed", "armari": "wardrobe",
    "calaixera": "chest of drawers", "prestatgeria": "bookshelf", "prestatge": "shelf", "escriptori": "desk", "moble": "furniture",
    "lampada": "lamp", "llum": "lamp", "lampadari": "chandelier", "catifa": "rug", "cortina": "curtain", "cortines": "curtain",
    "quadre": "painting", "mirall": "mirror", "gerro": "vase", "coixi": "cushion", "manta": "blanket", "televisor": "television",
    "tele": "television", "ordinador": "computer", "nevera": "fridge", "frigorific": "fridge", "forn": "oven", "cuina": "stove",
    "fogons": "stove", "pica": "sink", "aiguera": "sink", "rentadora": "washing machine", "rentaplats": "dishwasher", "vater": "toilet",
    "inodor": "toilet", "dutxa": "shower", "banyera": "bathtub", "finestra": "window", "finestres": "window", "porta": "door",
    "portes": "door", "porta de garatge": "garage door", "escala": "stairs", "escales": "stairs", "barana": "railing", "paret": "wall",
    "mur": "wall", "terra": "floor", "sostre": "ceiling", "teulada": "roof", "columna": "column", "casa": "house", "edifici": "building",
    "planta": "plant", "plantes": "plant", "test": "plant pot", "arbre": "tree", "arbres": "tree", "arbust": "bush", "arbustos": "bush",
    "gespa": "lawn", "flors": "flowers", "piscina": "swimming pool", "gandula": "sun lounger", "gandules": "sun lounger",
    "hamaca": "hammock", "para-sol": "parasol", "parasol": "parasol", "barbacoa": "barbecue", "tanca": "fence", "reixa": "fence",
    "cotxe": "car", "cotxes": "car", "moto": "motorcycle", "bicicleta": "bicycle", "bici": "bicycle", "furgoneta": "van",
    "camio": "truck", "fanal": "street lamp", "semafor": "traffic light", "tovallola": "towel", "persona": "person",
    "persones": "person", "home": "man", "dona": "woman", "nen": "child", "nena": "child", "gos": "dog", "gat": "cat",
    "persiana": "window blind", "porticons": "shutters", "tendal": "awning", "jardinera": "planter", "lamina": "poster",
    "porxo": "porch", "balco": "balcony", "terrassa": "terrace", "xemeneia": "fireplace", "radiador": "radiator", "endoll": "socket",
    # Spanish
    "silla": "chair", "sillas": "chair", "mesa": "table", "mesita de noche": "nightstand", "sillon": "armchair", "taburete": "stool",
    "cama": "bed", "camas": "bed", "armario": "wardrobe", "comoda": "chest of drawers", "estanteria": "bookshelf", "lampara": "lamp",
    "alfombra": "rug", "cuadro": "painting", "espejo": "mirror", "jarron": "vase", "cojin": "cushion", "persiana ": "window blind",
    "horno": "oven", "fregadero": "sink", "lavadora": "washing machine", "lavavajillas": "dishwasher", "ducha": "shower",
    "banera": "bathtub", "ventana": "window", "ventanas": "window", "puerta": "door", "puertas": "door", "escalera": "stairs",
    "pared": "wall", "suelo": "floor", "techo": "ceiling", "tejado": "roof", "edificio": "building", "arbol": "tree",
    "arboles": "tree", "cesped": "lawn", "flores": "flowers", "tumbona": "sun lounger", "sombrilla": "parasol", "valla": "fence",
    "coche": "car", "coches": "car", "toalla": "towel", "hombre": "man", "mujer": "woman", "nino": "child", "nina": "child",
    "perro": "dog", "gato": "cat", "chimenea": "fireplace",
}


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text.replace("·", "").replace("l.l", "ll")).strip(" .")


def from_dictionary(word: str) -> str | None:
    """The English of a usual thing of a set written in Catalan or Spanish ("cadira", "la taula", "Làmpades"), or None."""
    plain = _plain(word)
    plain = re.sub(r"^(el |la |els |les |l'|un |una |uns |unes |los |las |lo )", "", plain)
    if plain in WORDS:
        return WORDS[plain]
    for ending, back in (("es", "a"), ("es", ""), ("s", ""), ("ns", "")):  # a plural not in the list: làmpades, cadires, coixins
        if plain.endswith(ending) and plain[: -len(ending)] + back in WORDS:
            return WORDS[plain[: -len(ending)] + back]
    return None


def split_words(text: str, limit: int = 12) -> list[str]:
    return [word.strip() for word in re.split(r"[,;\n]+", str(text or "")) if word.strip()][:limit]
