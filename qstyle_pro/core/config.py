# -*- coding: utf-8 -*-
"""Configuration versionnée (JSON) du plugin.

Ce module n'importe pas Qt : il se teste avec un Python ordinaire.

Un profil = un document JSON complet (thème, typographie, espace de travail,
barres d'outils, raccourcis, identité, démarrage, centre de commandes).
Chaque document porte un numéro de schéma ; `migrate()` le met à niveau.
"""
import copy
import datetime as _dt
import json
import os
import re
import tempfile
from ..core.i18n import tr

SCHEMA_VERSION = 2
APP_ID = "qstyle_pro"

DEFAULT_PROFILE = {
    "schema": SCHEMA_VERSION,
    "profile": {
        "id": "default",
        "name": tr("Profil principal"),
        "description": "",
        "author": "",
        "created": "",
        "modified": "",
    },
    "theme": {
        # identifiant d'un thème intégré ou d'un thème de la bibliothèque
        "active": "pro_light",   # « auto » = suit le mode clair/sombre du système
        "auto_light": "pro_light",   # thème clair préféré (mode auto et bascule)
        "auto_dark": "pro_dark",     # thème sombre préféré
        # surcharges ponctuelles de jetons (« accent »: "#…") au-dessus du thème
        "overrides": {},
        "tint_icons": False,
    },
    "typography": {
        "family": "",          # vide = police du système
        "size_pt": 0,          # 0 = taille du système
        "density": "standard",  # compact | standard | confortable
        "icon_size": 0,        # 0 = taille QGIS ; sinon 16, 20, 24, 32…
        "radius": 4,           # rayon des angles (px)
        "contrast": 0,         # -2 … +2 : ajustement de contraste du thème
        "letter_spacing": 0,   # en % (QSS ne le gère pas : appliqué sur QFont)
    },
    "workspace": {
        "active": "",          # vide = aucun espace appliqué
        "apply_theme": True,   # un espace peut imposer son thème
    },
    "interface": {
        "hidden_menus": [],
        "hidden_docks": [],
        "hidden_toolbars": [],
        "lock_toolbars": False,
        "statusbar_visible": True,
        "custom_menu": {"enabled": False, "title": tr("Mes outils"), "items": []},
    },
    "toolbars": {
        # [{id, name, items: [action_id | "|" | {action, icon, label} | {group, icon, items}],
        #   visible, area, icon_size, style}]
        "custom": [],
    },
    "shortcuts": {},           # action_id -> séquence (texte portable)
    "branding": {
        "title_prefix": "",
        "logo_path": "",
        "show_badge": True,
        "badge_text": "",
        "status_text": "",
        "app_icon_from_logo": False,
        "palettes": [],        # [{name, colors: ["#…", …]}]
    },
    "startup": {
        "welcome_done": False,  # assistant de premier lancement déjà passé
        "show_dashboard": True,
        "welcome": tr("Bienvenue dans votre espace de travail."),
        "show_recent": True,
        "show_workspaces": True,
        "show_favorites": True,
        "recent_count": 8,
    },
    "command_center": {
        "hotkey": "Ctrl+Shift+P",
        "favorites": [],
        "max_recent": 20,
    },
    "options": {
        "autosave": True,
        "confirm_reset": True,
        "team_folder": "",     # dossier partagé où l'équipe dépose ses profils
    },
}

_ID_RE = re.compile(r"[^a-z0-9_]+")


def now_iso():
    return _dt.datetime.now().replace(microsecond=0).isoformat()


def slugify(text, fallback="element"):
    s = (text or "").strip().lower()
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for ch in a:
            s = s.replace(ch, b)
    s = _ID_RE.sub("_", s).strip("_")
    return s or fallback


def deep_merge(base, extra):
    """Copie de `base` complétée/écrasée par `extra` (dictionnaires imbriqués)."""
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


# ------------------------------------------------------------- migrations
def _m1_to_2(doc):
    """v1 : `typography.size` en px et `theme.name` ; v2 : `size_pt` et `theme.active`."""
    th = doc.get("theme", {})
    if "name" in th and "active" not in th:
        th["active"] = th.pop("name")
    ty = doc.get("typography", {})
    if "size" in ty and "size_pt" not in ty:
        px = ty.pop("size") or 0
        ty["size_pt"] = int(round(px * 0.75)) if px else 0
    return doc


MIGRATIONS = {1: _m1_to_2}


class ConfigError(Exception):
    pass


def migrate(doc):
    """Met un document au schéma courant. Retourne (doc, liste des étapes)."""
    if not isinstance(doc, dict):
        raise ConfigError(tr("Le fichier ne contient pas un objet JSON."))
    doc = copy.deepcopy(doc)
    v = int(doc.get("schema", 1) or 1)
    if v > SCHEMA_VERSION:
        raise ConfigError(
            tr("Configuration créée par une version plus récente du plugin (schéma %d > %d).")
            % (v, SCHEMA_VERSION))
    steps = []
    while v < SCHEMA_VERSION:
        fn = MIGRATIONS.get(v)
        if fn is None:
            raise ConfigError(tr("Aucune migration depuis le schéma %d.") % v)
        doc = fn(doc)
        steps.append("%d→%d" % (v, v + 1))
        v += 1
    doc["schema"] = SCHEMA_VERSION
    return doc, steps


def normalize(doc):
    """Migration + valeurs par défaut + contrôle des types principaux."""
    doc, steps = migrate(doc)
    out = deep_merge(DEFAULT_PROFILE, doc)
    # types attendus : on remplace ce qui est manifestement corrompu
    for key, typ in (("theme", dict), ("typography", dict), ("workspace", dict), ("interface", dict),
                     ("toolbars", dict), ("shortcuts", dict), ("branding", dict),
                     ("startup", dict), ("command_center", dict), ("options", dict)):
        if not isinstance(out.get(key), typ):
            out[key] = copy.deepcopy(DEFAULT_PROFILE[key])
            steps.append("réinitialisé:%s" % key)
    if not isinstance(out["toolbars"].get("custom"), list):
        out["toolbars"]["custom"] = []
    if not isinstance(out["command_center"].get("favorites"), list):
        out["command_center"]["favorites"] = []
    ty = out["typography"]
    ty["size_pt"] = _clamp_int(ty.get("size_pt"), 0, 24)
    ty["icon_size"] = _clamp_int(ty.get("icon_size"), 0, 64)
    ty["radius"] = _clamp_int(ty.get("radius"), 0, 12)
    ty["contrast"] = _clamp_int(ty.get("contrast"), -2, 2)
    if ty.get("density") not in ("compact", "standard", "confortable"):
        ty["density"] = "standard"
    th = out["theme"]
    for k in ("active", "auto_light", "auto_dark"):
        if not isinstance(th.get(k), str):
            th[k] = DEFAULT_PROFILE["theme"][k]
    if not isinstance(th.get("overrides"), dict):
        th["overrides"] = {}
    return out, steps


def _clamp_int(v, lo, hi):
    try:
        v = int(v)
    except (TypeError, ValueError):
        return lo if lo > 0 else 0
    return max(lo, min(hi, v))


# ------------------------------------------------------------- fichiers
def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json_atomic(path, data):
    """Écrit via un fichier temporaire puis remplace : jamais de fichier à moitié écrit."""
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=False)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def stamp():
    return _dt.datetime.now().strftime("%Y%m%d_%H%M%S")


class Storage:
    """Arborescence des données utilisateur (hors dossier du plugin).

    <racine>/
        state.json            profil actif
        profiles/<id>.json    un document par profil
        themes/<id>.json      thèmes personnels
        workspaces/<id>.json  espaces de travail personnels
        icons/                icônes importées
        backups/              sauvegardes horodatées
        usage.json            historique local du centre de commandes
    """

    def __init__(self, root):
        self.root = root
        for sub in ("profiles", "themes", "workspaces", "icons", "backups"):
            os.makedirs(os.path.join(root, sub), exist_ok=True)

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    # -- état global
    def state(self):
        try:
            st = read_json(self.path("state.json"))
            return st if isinstance(st, dict) else {}
        except (OSError, ValueError):
            return {}

    def set_state(self, **kw):
        st = self.state()
        st.update(kw)
        write_json_atomic(self.path("state.json"), st)

    # -- documents génériques d'une collection (profiles/themes/workspaces)
    def list_ids(self, kind):
        d = self.path(kind)
        try:
            return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json") and not f.startswith("."))
        except OSError:
            return []

    def load(self, kind, ident):
        return read_json(self.path(kind, ident + ".json"))

    def save(self, kind, ident, data):
        write_json_atomic(self.path(kind, ident + ".json"), data)

    def delete(self, kind, ident):
        """Retire un élément personnel ; une copie part d'abord dans backups/."""
        src = self.path(kind, ident + ".json")
        if not os.path.exists(src):
            return False
        self.backup_file(src, "%s_%s_supprime" % (kind, ident))
        os.remove(src)
        return True

    def unique_id(self, kind, base):
        base = slugify(base)
        ids = set(self.list_ids(kind))
        ident, n = base, 2
        while ident in ids:
            ident = "%s_%d" % (base, n)
            n += 1
        return ident

    # -- sauvegardes
    def backup_file(self, src, label):
        dst = self.path("backups", "%s_%s.json" % (label, stamp()))
        n = 2
        while os.path.exists(dst):
            dst = self.path("backups", "%s_%s_%d.json" % (label, stamp(), n))
            n += 1
        with open(src, "rb") as a, open(dst, "wb") as b:
            b.write(a.read())
        return dst

    def list_backups(self):
        d = self.path("backups")
        try:
            files = [f for f in os.listdir(d) if f.endswith(".json")]
        except OSError:
            return []
        return sorted(files, reverse=True)

    def prune_backups(self, prefix, keep=20):
        """Garde les `keep` sauvegardes automatiques les plus récentes d'un préfixe."""
        files = sorted((f for f in self.list_backups() if f.startswith(prefix)), reverse=True)
        for f in files[keep:]:
            try:
                os.remove(self.path("backups", f))
            except OSError:
                pass
