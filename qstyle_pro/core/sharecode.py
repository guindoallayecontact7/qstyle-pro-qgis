# -*- coding: utf-8 -*-
"""Codes de partage : un thème ou un espace de travail sous forme d'une ligne de
texte (« QSTYLE-THEME:… ») à coller dans un courriel, un forum ou une messagerie.

Format : préfixe + base64url(zlib(JSON compact)). Sans Qt, testable hors QGIS.
Le décodage borne la taille décompressée (pas de bombe zlib) et ne renvoie que
du JSON : aucun code n'est exécuté.
"""
import base64
import json
import re
import zlib

PREFIX = {"theme": "QSTYLE-THEME:", "workspace": "QSTYLE-WS:"}
MAX_CODE = 200_000          # caractères acceptés dans le code collé
MAX_JSON = 512 * 1024       # octets décompressés au plus

_DROP = ("builtin", "native")   # clés internes jamais exportées


class ShareCodeError(ValueError):
    pass


def encode(kind, obj):
    if kind not in PREFIX:
        raise ShareCodeError("unknown kind: %s" % kind)
    clean = {k: v for k, v in obj.items() if k not in _DROP}
    raw = json.dumps(clean, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    packed = base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode("ascii").rstrip("=")
    return PREFIX[kind] + packed


def detect(text):
    """Type du code contenu dans `text` (« theme », « workspace ») ou None."""
    t = (text or "").strip()
    for kind, p in PREFIX.items():
        if p in t:
            return kind
    return None


def decode(text, kind=None):
    """Retourne (type, dictionnaire). Lève ShareCodeError si le code est invalide."""
    t = (text or "").strip()
    if len(t) > MAX_CODE:
        raise ShareCodeError("code too long")
    found = detect(t)
    if found is None or (kind and found != kind):
        raise ShareCodeError("not a QStyle Pro %s code" % (kind or ""))
    payload = t[t.index(PREFIX[found]) + len(PREFIX[found]):]
    payload = re.split(r"\s", payload, 1)[0]          # s'arrête au premier blanc
    payload += "=" * (-len(payload) % 4)
    try:
        comp = base64.urlsafe_b64decode(payload.encode("ascii"))
        d = zlib.decompressobj()
        raw = d.decompress(comp, MAX_JSON)
        if d.unconsumed_tail:
            raise ShareCodeError("content too large")
        obj = json.loads(raw.decode("utf-8"))
    except ShareCodeError:
        raise
    except (ValueError, zlib.error, UnicodeError) as exc:
        raise ShareCodeError("damaged code: %s" % exc)
    if not isinstance(obj, dict):
        raise ShareCodeError("damaged code")
    for k in _DROP:
        obj.pop(k, None)
    return found, obj
