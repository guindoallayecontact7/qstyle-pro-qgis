# -*- coding: utf-8 -*-
"""Contrôleur : un profil en mémoire, appliqué à l'interface par les moteurs.

Règles :
- chaque section est appliquée séparément ; une erreur dans l'une est journalisée
  et n'empêche pas les autres ;
- toute modification passe par `update()` : historique (annuler/rétablir) et
  sauvegarde automatique différée ;
- rien ne touche aux projets, couches, données ou styles cartographiques.
"""
import copy
import traceback

from .compat import QtCore
from . import config as C
from . import log
from .i18n import tr
from .library import ProfileManager
from .usage import Usage
from ..engine import themes as TH
from ..engine.actions import ActionRegistry
from ..engine.branding import BrandingEngine
from ..engine.layout_engine import LayoutEngine
from ..engine.os_theme import system_is_dark
from ..engine.shortcut_engine import ShortcutEngine
from ..engine.theme_engine import ThemeEngine
from ..engine.toolbar_engine import ToolbarEngine

L = log.get("controller")
AUTO = "auto"
SECTIONS = ("theme", "layout", "toolbars", "shortcuts", "branding")
# section du document -> sections d'application concernées
DOC_TO_APPLY = {
    "theme": ("theme", "branding"), "typography": ("theme",), "workspace": ("layout", "toolbars", "shortcuts"),
    "interface": ("layout",), "toolbars": ("toolbars",), "shortcuts": ("shortcuts",),
    "branding": ("branding",), "startup": (), "command_center": (), "options": (), "profile": (),
}


class Controller(QtCore.QObject):
    changed = QtCore.pyqtSignal(object)          # sections du document modifiées
    profile_switched = QtCore.pyqtSignal(str)
    error = QtCore.pyqtSignal(str)

    def __init__(self, iface, storage):
        super().__init__()
        self.iface = iface
        self.storage = storage
        self.profiles = ProfileManager(storage)
        self.themes = self.profiles.themes
        self.workspaces = self.profiles.workspaces
        self.usage = Usage(storage)
        self.registry = ActionRegistry(iface)
        self.theme_engine = ThemeEngine(iface, storage.path("icons"))
        self.layout = LayoutEngine(iface)
        self.toolbars = ToolbarEngine(iface, self.registry)
        self.shortcuts = ShortcutEngine(self.registry)
        self.branding = BrandingEngine(iface, storage.path("icons"))
        self.system_dark = system_is_dark
        self.doc = None
        self.undo_stack, self.redo_stack = [], []
        self.applied = False
        self.comparing = False
        self.safe_mode = False
        self.last_report = []
        self._save_timer = QtCore.QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(800)
        self._save_timer.timeout.connect(self.save_now)

    # ------------------------------------------------------------ démarrage
    def load_active(self):
        ident = self.profiles.active_id()
        self.doc, steps = self.profiles.load(ident)
        for s in steps:
            L.info("Profil %s : %s", ident, s)
        return self.doc

    def begin_boot(self):
        """Début du démarrage. Retourne False si le démarrage précédent s'est
        interrompu pendant l'application (mode sans échec : rien n'est appliqué).
        Le drapeau reste posé jusqu'à la fin de `start()`."""
        if self.storage.state().get("applying"):
            self.safe_mode = True
            L.warning("Démarrage précédent interrompu pendant l'application : mode sans échec.")
            return False
        self.storage.set_state(applying=True)
        return True

    def start(self):
        """Fin du démarrage (QGIS prêt) : application complète, puis drapeau levé."""
        if self.doc is None:
            self.load_active()
        try:
            self.registry.refresh(with_processing=False)
            if not self.safe_mode:
                self.apply_all()
        finally:
            self.storage.set_state(applying=False)
        return not self.safe_mode

    # ------------------------------------------------------------ calculs
    def effective_theme_id(self, doc=None):
        doc = doc or self.doc
        th = doc["theme"]
        active = th.get("active") or "qgis_native"
        if active == AUTO:
            dark = bool(self.system_dark())
            ident = th.get("auto_dark") if dark else th.get("auto_light")
            if not self.themes.get(ident or ""):
                ident = "pro_dark" if dark else "pro_light"
            return ident
        return active

    def is_auto(self):
        return self.doc["theme"].get("active") == AUTO

    def effective_is_dark(self):
        th = self.themes.get(self.effective_theme_id())
        return bool(th and th.get("dark"))

    def resolve_tokens(self, doc=None):
        doc = doc or self.doc
        theme = self.themes.get(self.effective_theme_id(doc)) or TH.BUILTIN_THEMES["pro_light"]
        return TH.resolve_theme(theme, doc["theme"].get("overrides"),
                                doc["typography"].get("contrast", 0))

    def active_workspace(self, doc=None):
        doc = doc or self.doc
        wid = doc["workspace"].get("active")
        return self.workspaces.get(wid) if wid else None

    # ------------------------------------------------------------ application
    def apply_all(self, sections=SECTIONS):
        report = []
        doc = self.doc
        ws = self.active_workspace()
        tokens = None
        for sec in SECTIONS:
            if sec not in sections and not (sec == "branding" and "theme" in sections):
                continue
            try:
                if sec == "theme":
                    tokens = self.resolve_tokens()
                    self.theme_engine.apply(tokens, doc["typography"])
                elif sec == "layout":
                    self.layout.restore()
                    if ws:
                        miss = self.layout.apply_workspace(ws)
                        if miss:
                            report.append(tr("Panneaux absents dans cette installation : ") + ", ".join(miss))
                    self.layout.apply_interface(doc.get("interface"), self.registry)
                elif sec == "toolbars":
                    defs = list(doc["toolbars"].get("custom", []))
                    if ws:
                        defs += ws.get("custom_toolbars", [])
                    miss = self.toolbars.apply(defs)
                    if miss:
                        report.append(tr("Commandes introuvables dans les barres : ") + ", ".join(sorted(set(miss))))
                elif sec == "shortcuts":
                    mapping = dict(doc.get("shortcuts", {}))
                    if ws:
                        mapping.update(ws.get("shortcuts", {}))
                    self.shortcuts.apply(mapping)
                elif sec == "branding":
                    if tokens is None:
                        tokens = self.theme_engine.current_tokens
                    self.branding.apply(doc.get("branding"), tokens)
            except Exception as exc:
                msg = tr("Échec de l'application « %s » : %s") % (sec, exc)
                L.error("%s\n%s", msg, traceback.format_exc())
                report.append(msg)
                self._fallback(sec)
                self.error.emit(msg)
        self.applied = True
        self.last_report = report
        return report

    def _fallback(self, sec):
        """Une section en erreur revient à l'état d'origine de QGIS."""
        try:
            {"theme": self.theme_engine.restore, "layout": self.layout.restore,
             "toolbars": self.toolbars.clear, "shortcuts": self.shortcuts.restore,
             "branding": self.branding.restore}[sec]()
        except Exception:
            L.exception("Retour arrière impossible pour %s", sec)

    def restore_all(self):
        """Remet QGIS exactement comme avant le plugin (déchargement, comparaison)."""
        for fn in (self.toolbars.clear, self.shortcuts.restore, self.branding.restore,
                   self.layout.restore, self.theme_engine.restore):
            try:
                fn()
            except Exception:
                L.exception("Restauration")
        self.applied = False

    # ------------------------------------------------------------ modifications
    def update(self, mutate, doc_sections, record=True):
        """`mutate(doc)` modifie une copie du document ; on applique ce qui change."""
        new = copy.deepcopy(self.doc)
        mutate(new)
        new, _ = C.normalize(new)
        new["profile"]["id"] = self.doc["profile"]["id"]
        if new == self.doc:
            return []
        if record:
            self.undo_stack.append(copy.deepcopy(self.doc))
            del self.undo_stack[:-50]
            self.redo_stack.clear()
        self.doc = new
        return self._after_change(doc_sections)

    def _after_change(self, doc_sections):
        apply = set()
        for s in doc_sections:
            apply |= set(DOC_TO_APPLY.get(s, SECTIONS))
        report = self.apply_all(tuple(apply)) if apply and not self.comparing else []
        if self.doc["options"].get("autosave", True):
            self._save_timer.start()
        self.changed.emit(tuple(doc_sections))
        return report

    def undo(self):
        if not self.undo_stack:
            return False
        self.redo_stack.append(copy.deepcopy(self.doc))
        self.doc = self.undo_stack.pop()
        self._after_change(DOC_TO_APPLY.keys())
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        self.undo_stack.append(copy.deepcopy(self.doc))
        self.doc = self.redo_stack.pop()
        self._after_change(DOC_TO_APPLY.keys())
        return True

    def reset_section(self, section):
        default = copy.deepcopy(C.DEFAULT_PROFILE.get(section))
        if default is None:
            return []
        return self.update(lambda d: d.__setitem__(section, default), (section,))

    def save_now(self):
        self._save_timer.stop()
        if self.doc is not None:
            try:
                self.profiles.save(self.doc)
            except OSError as exc:
                self.error.emit(tr("Sauvegarde impossible : %s") % exc)

    # ------------------------------------------------------------ raccourcis métier
    def set_theme(self, ident):
        th = self.themes.get(ident) if ident != AUTO else None

        def mut(d):
            d["theme"].update(active=ident, overrides={})
            # mémorise le thème clair / sombre préféré (mode auto, bascule)
            if th and not th.get("native"):
                d["theme"]["auto_dark" if th.get("dark") else "auto_light"] = ident
        return self.update(mut, ("theme",))

    def toggle_dark(self):
        """Bascule clair <-> sombre avec les thèmes préférés de l'utilisateur."""
        th = self.doc["theme"]
        target = th.get("auto_light") if self.effective_is_dark() else th.get("auto_dark")
        if not self.themes.get(target or ""):
            target = "pro_light" if self.effective_is_dark() else "pro_dark"
        return self.set_theme(target)

    def system_changed(self):
        """Le mode clair/sombre du système a changé : réapplique le thème en mode auto."""
        if self.doc is not None and self.is_auto() and not self.comparing and self.applied:
            self.apply_all(("theme",))
            self.changed.emit(("theme",))

    def set_workspace(self, ident):
        ws = self.workspaces.get(ident) if ident else None

        def mut(d):
            d["workspace"]["active"] = ident or ""
            if ws and ws.get("theme") and d["workspace"].get("apply_theme", True):
                d["theme"]["active"] = ws["theme"]
                d["theme"]["overrides"] = {}
        return self.update(mut, ("workspace", "theme"))

    def switch_profile(self, ident):
        self.save_now()
        self.profiles.set_active(ident)
        self.restore_all()
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.load_active()
        report = self.apply_all()
        self.profile_switched.emit(ident)
        self.changed.emit(tuple(DOC_TO_APPLY.keys()))
        return report

    def compare(self, show_original):
        """Avant/après : affiche QGIS d'origine sans perdre la configuration."""
        if show_original and not self.comparing:
            self.restore_all()
            self.comparing = True
        elif not show_original and self.comparing:
            self.comparing = False
            self.apply_all()

    def run_command(self, ident):
        cmd = self.registry.get(ident)
        if cmd is None:
            return False
        ok = cmd.run(self.iface)
        if ok:
            self.usage.record(ident)
        return ok
