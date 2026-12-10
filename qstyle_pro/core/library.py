# -*- coding: utf-8 -*-
"""Bibliothèques (thèmes, espaces de travail) et gestionnaire de profils.

Sans Qt : testable hors QGIS.
"""
import base64
import copy
import os

from . import config as C
from . import sharecode as SC
from ..engine import themes as TH
from ..engine import workspaces as WS
from ..core.i18n import tr

BUNDLE_FORMAT = "qstyle_pro.profile"
THEME_FORMAT = "qstyle_pro.theme"
WS_FORMAT = "qstyle_pro.workspace"
# fichiers exportés quand le plugin s'appelait encore « Experience Pro »
LEGACY = "qgis_experience_pro"
THEME_FORMATS = (THEME_FORMAT, LEGACY + ".theme")
WS_FORMATS = (WS_FORMAT, LEGACY + ".workspace")
BUNDLE_FORMATS = (BUNDLE_FORMAT, LEGACY + ".profile")
PROFILE_EXT = (".qsprofile", ".xpprofile", ".json")
MAX_ICON_BYTES = 2 * 1024 * 1024


class ThemeLibrary:
    def __init__(self, storage):
        self.st = storage

    def ids(self):
        user = [i for i in self.st.list_ids("themes") if i not in TH.BUILTIN_THEMES]
        return list(TH.BUILTIN_ORDER) + user

    def get(self, ident):
        if ident in TH.BUILTIN_THEMES:
            return copy.deepcopy(TH.BUILTIN_THEMES[ident])
        try:
            theme, _ = TH.validate_theme(self.st.load("themes", ident))
            return theme
        except (OSError, ValueError):
            return None

    def is_builtin(self, ident):
        return ident in TH.BUILTIN_THEMES

    def save(self, theme, ident=None):
        theme, warnings = TH.validate_theme(theme)
        if ident is None or ident in TH.BUILTIN_THEMES:
            ident = self.st.unique_id("themes", theme["name"])
        self.st.save("themes", ident, theme)
        return ident, warnings

    def delete(self, ident):
        if ident in TH.BUILTIN_THEMES:
            raise ValueError(tr("Un thème intégré ne peut pas être supprimé."))
        return self.st.delete("themes", ident)

    def export(self, ident, path):
        theme = self.get(ident)
        if theme is None:
            raise ValueError(tr("Thème introuvable : %s") % ident)
        if theme.get("native"):
            raise ValueError(tr("Le thème « QGIS d'origine » n'a rien à exporter."))
        out = {"format": THEME_FORMAT, "version": 1, "theme": TH.duplicate_theme(theme, theme["name"])}
        out["theme"]["tokens"] = TH.complete_tokens(theme.get("tokens"), theme.get("dark"))
        C.write_json_atomic(path, out)

    def import_file(self, path):
        data = C.read_json(path)
        theme = data.get("theme") if isinstance(data, dict) and data.get("format") in THEME_FORMATS else data
        return self.save(theme)

    def share_code(self, ident):
        theme = self.get(ident)
        if theme is None or theme.get("native"):
            raise ValueError(tr("Rien à partager pour ce thème."))
        out = TH.duplicate_theme(theme, theme["name"])
        out["tokens"] = TH.complete_tokens(theme.get("tokens"), theme.get("dark"))
        return SC.encode("theme", out)

    def import_code(self, text):
        _, theme = SC.decode(text, "theme")
        return self.save(theme)


class WorkspaceLibrary:
    def __init__(self, storage):
        self.st = storage

    def ids(self):
        user = [i for i in self.st.list_ids("workspaces") if i not in WS.BUILTIN_WORKSPACES]
        return list(WS.BUILTIN_WS_ORDER) + user

    def get(self, ident):
        if ident in WS.BUILTIN_WORKSPACES:
            base = copy.deepcopy(WS.BUILTIN_WORKSPACES[ident])
            # un espace intégré peut être surchargé par l'utilisateur
            if ident in self.st.list_ids("workspaces"):
                try:
                    over = WS.validate_workspace(self.st.load("workspaces", ident))
                    over["builtin"] = True
                    over["modified"] = True
                    return over
                except (OSError, ValueError):
                    pass
            return base
        try:
            return WS.validate_workspace(self.st.load("workspaces", ident))
        except (OSError, ValueError):
            return None

    def save(self, ws, ident=None):
        clean = WS.validate_workspace(ws)
        if ident is None:
            ident = self.st.unique_id("workspaces", clean["name"])
        self.st.save("workspaces", ident, clean)
        return ident

    def reset_builtin(self, ident):
        """Supprime la surcharge d'un espace intégré (il revient à sa définition d'usine)."""
        if ident in WS.BUILTIN_WORKSPACES:
            return self.st.delete("workspaces", ident)
        return False

    def delete(self, ident):
        if ident in WS.BUILTIN_WORKSPACES:
            return self.reset_builtin(ident)
        return self.st.delete("workspaces", ident)

    def export(self, ident, path):
        ws = self.get(ident)
        if ws is None:
            raise ValueError(tr("Espace introuvable : %s") % ident)
        C.write_json_atomic(path, {"format": WS_FORMAT, "version": 1, "workspace": ws})

    def import_file(self, path):
        data = C.read_json(path)
        ws = data.get("workspace") if isinstance(data, dict) and data.get("format") in WS_FORMATS else data
        return self.save(ws)

    def share_code(self, ident):
        ws = self.get(ident)
        if ws is None:
            raise ValueError(tr("Espace introuvable : %s") % ident)
        ws = dict(ws)
        ws.pop("modified", None)
        return SC.encode("workspace", ws)

    def import_code(self, text):
        _, ws = SC.decode(text, "workspace")
        return self.save(ws)


class ProfileManager:
    """Profils = documents de configuration complets, un fichier par profil."""

    def __init__(self, storage):
        self.st = storage
        self.themes = ThemeLibrary(storage)
        self.workspaces = WorkspaceLibrary(storage)
        if not self.st.list_ids("profiles"):
            self.create(tr("Profil principal"), ident="default")

    # -- liste / lecture
    def ids(self):
        return self.st.list_ids("profiles")

    def active_id(self):
        ident = self.st.state().get("active_profile")
        return ident if ident in self.ids() else (self.ids() or ["default"])[0]

    def set_active(self, ident):
        if ident not in self.ids():
            raise ValueError(tr("Profil inconnu : %s") % ident)
        self.st.set_state(active_profile=ident)

    def load(self, ident):
        """Charge, migre et complète un profil. Un fichier illisible est mis de côté."""
        path = self.st.path("profiles", ident + ".json")
        try:
            raw = C.read_json(path)
        except (OSError, ValueError) as exc:
            if os.path.exists(path):
                self.st.backup_file(path, "profil_illisible_%s" % ident)
            doc = copy.deepcopy(C.DEFAULT_PROFILE)
            doc["profile"].update(id=ident, name=ident, created=C.now_iso())
            return doc, [tr("Profil illisible (%s) : valeurs par défaut utilisées, copie dans backups/.") % exc]
        doc, steps = C.normalize(raw)
        doc["profile"]["id"] = ident
        if any(s for s in steps if "→" in s):
            self.st.backup_file(path, "profil_avant_migration_%s" % ident)
            self.save(doc)
        return doc, steps

    def save(self, doc):
        ident = doc["profile"]["id"]
        doc = copy.deepcopy(doc)
        doc["schema"] = C.SCHEMA_VERSION
        doc["profile"]["modified"] = C.now_iso()
        self.st.save("profiles", ident, doc)
        return ident

    # -- création / copie / suppression
    def create(self, name, ident=None, base=None):
        ident = ident or self.st.unique_id("profiles", name)
        doc = copy.deepcopy(base) if base else copy.deepcopy(C.DEFAULT_PROFILE)
        doc["profile"].update(id=ident, name=name, created=C.now_iso())
        self.save(doc)
        return ident

    def duplicate(self, ident, new_name):
        doc, _ = self.load(ident)
        return self.create(new_name, base=doc)

    def rename(self, ident, new_name):
        doc, _ = self.load(ident)
        doc["profile"]["name"] = new_name
        self.save(doc)

    def delete(self, ident):
        if len(self.ids()) <= 1:
            raise ValueError(tr("Impossible de supprimer le dernier profil."))
        if ident == self.active_id():
            raise ValueError(tr("Activez d'abord un autre profil."))
        return self.st.delete("profiles", ident)

    # -- sauvegarde / restauration
    def backup(self, ident, label="manuel"):
        path = self.st.path("profiles", ident + ".json")
        dst = self.st.backup_file(path, "profil_%s_%s" % (ident, label))
        if label == "auto":
            self.st.prune_backups("profil_%s_auto" % ident, keep=15)
        return dst

    def backups_of(self, ident):
        pre = "profil_%s_" % ident
        return [f for f in self.st.list_backups() if f.startswith(pre)]

    def restore_backup(self, ident, filename):
        """Remplace le profil par une sauvegarde (l'état courant est sauvegardé avant)."""
        self.backup(ident, "avant_restauration")
        raw = C.read_json(self.st.path("backups", filename))
        doc, steps = C.normalize(raw)
        doc["profile"]["id"] = ident
        self.save(doc)
        return doc, steps

    # -- partage
    def export_bundle(self, ident, path, include_icons=True):
        doc, _ = self.load(ident)
        bundle = {"format": BUNDLE_FORMAT, "version": 1, "exported": C.now_iso(),
                  "profile": doc, "themes": {}, "workspaces": {}, "icons": {}}
        th = doc["theme"].get("active")
        if th and not self.themes.is_builtin(th):
            t = self.themes.get(th)
            if t:
                bundle["themes"][th] = t
        for wid in self.workspaces.ids():
            if wid in self.st.list_ids("workspaces"):
                ws = self.workspaces.get(wid)
                if ws:
                    bundle["workspaces"][wid] = ws
                    if ws.get("theme") and not self.themes.is_builtin(ws["theme"]):
                        t = self.themes.get(ws["theme"])
                        if t:
                            bundle["themes"][ws["theme"]] = t
        if include_icons:
            for p in sorted(icon_paths(doc, bundle["workspaces"].values())):
                try:
                    if os.path.getsize(p) <= MAX_ICON_BYTES:
                        with open(p, "rb") as fh:
                            bundle["icons"][os.path.basename(p)] = base64.b64encode(fh.read()).decode("ascii")
                except OSError:
                    pass
        C.write_json_atomic(path, bundle)
        return bundle

    def import_bundle(self, path, name=None):
        data = C.read_json(path)
        if not isinstance(data, dict):
            raise C.ConfigError(tr("Fichier de profil invalide."))
        if data.get("format") in BUNDLE_FORMATS:
            doc = data.get("profile") or {}
            themes = data.get("themes") or {}
            wss = data.get("workspaces") or {}
            icons = data.get("icons") or {}
        else:  # simple document de profil
            doc, themes, wss, icons = data, {}, {}, {}
        doc, steps = C.normalize(doc)
        report = list(steps)
        # icônes : écrites dans la bibliothèque, chemins réécrits
        mapping = {}
        icon_dir = self.st.path("icons")
        for fname, b64 in icons.items():
            safe = os.path.basename(fname)
            if not safe or os.path.splitext(safe)[1].lower() not in (".svg", ".png", ".jpg", ".jpeg", ".ico", ".bmp", ".gif", ".webp"):
                report.append(tr("Icône ignorée : %s") % fname)
                continue
            dst = os.path.join(icon_dir, safe)
            if not os.path.exists(dst):
                with open(dst, "wb") as fh:
                    fh.write(base64.b64decode(b64))
            mapping[safe] = dst
        rewrite_icon_paths(doc, mapping)
        theme_ids = {}
        for tid, theme in themes.items():
            new_id, warn = self.themes.save(theme)
            theme_ids[tid] = new_id
            report += warn
        if doc["theme"].get("active") in theme_ids:
            doc["theme"]["active"] = theme_ids[doc["theme"]["active"]]
        for wid, ws in wss.items():
            if ws.get("theme") in theme_ids:
                ws["theme"] = theme_ids[ws["theme"]]
            rewrite_icon_paths_ws(ws, mapping)
            if wid in WS.BUILTIN_WORKSPACES:
                self.workspaces.save(ws, ident=wid)
            else:
                self.workspaces.save(ws)
        label = name or doc["profile"].get("name") or tr("Profil importé")
        ident = self.create(label, base=doc)
        report.append(tr("Profil importé : %s") % label)
        return ident, report

    def shared_bundles(self, folder):
        """Profils .qsprofile proposés dans un dossier d'équipe (réseau, cloud…)."""
        try:
            return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                          if f.lower().endswith(PROFILE_EXT))
        except OSError:
            return []


def _items_icons(items):
    for it in items or []:
        if isinstance(it, dict):
            if it.get("icon"):
                yield it["icon"]
            for sub in _items_icons(it.get("items")):
                yield sub


def icon_paths(doc, workspaces=()):
    paths = set()
    logo = doc.get("branding", {}).get("logo_path")
    if logo and os.path.exists(logo):
        paths.add(logo)
    for tb in doc.get("toolbars", {}).get("custom", []):
        paths |= {p for p in _items_icons(tb.get("items")) if os.path.exists(p)}
    for ws in workspaces:
        for tb in ws.get("custom_toolbars", []):
            paths |= {p for p in _items_icons(tb.get("items")) if os.path.exists(p)}
    return paths


def _rewrite_items(items, mapping):
    for it in items or []:
        if isinstance(it, dict):
            if it.get("icon"):
                it["icon"] = mapping.get(os.path.basename(it["icon"]), it["icon"])
            _rewrite_items(it.get("items"), mapping)


def rewrite_icon_paths(doc, mapping):
    br = doc.get("branding", {})
    if br.get("logo_path"):
        br["logo_path"] = mapping.get(os.path.basename(br["logo_path"]), br["logo_path"])
    for tb in doc.get("toolbars", {}).get("custom", []):
        _rewrite_items(tb.get("items"), mapping)


def rewrite_icon_paths_ws(ws, mapping):
    for tb in ws.get("custom_toolbars", []):
        _rewrite_items(tb.get("items"), mapping)
