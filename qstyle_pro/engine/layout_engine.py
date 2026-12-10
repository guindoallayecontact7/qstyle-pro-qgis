# -*- coding: utf-8 -*-
"""Disposition de la fenêtre : panneaux, barres d'outils, menus, barre d'état.

Tout ce qui est modifié est mémorisé au premier changement et remis en place
par `restore()` (déchargement du plugin ou retour à QGIS d'origine).
"""
import base64

from ..core.compat import Qt, QtCore, QtWidgets, is_alive
from ..core import log
from .actions import OWN_PREFIX, clean_text
from ..core.i18n import tr

L = log.get("layout")


def _area(name):
    A = Qt.ToolBarArea
    return {"top": A.TopToolBarArea, "bottom": A.BottomToolBarArea,
            "left": A.LeftToolBarArea, "right": A.RightToolBarArea}.get(name, A.TopToolBarArea)


class LayoutEngine:
    def __init__(self, iface):
        self.iface = iface
        self.win = iface.mainWindow()
        self.orig_state = None          # QByteArray de saveState au premier changement
        self.orig_vis = {}              # ("dock"|"tb"|"menu", name) -> visible
        self.orig_movable = {}
        self.orig_bars = None           # (menubar visible, statusbar visible)
        self.custom_menu = None

    # -------------------------------------------------------------- inventaire
    def docks(self):
        """Panneaux de premier niveau de la fenêtre principale."""
        out = []
        for d in self.win.findChildren(QtWidgets.QDockWidget):
            name = d.objectName()
            if not name or name.startswith(OWN_PREFIX) or d.parent() is not self.win:
                continue
            out.append(d)
        return out

    def toolbars(self, include_own=False):
        out = []
        for t in self.win.findChildren(QtWidgets.QToolBar):
            name = t.objectName()
            if not name or t.parent() is not self.win:
                continue
            if name.startswith(OWN_PREFIX) and not include_own:
                continue
            out.append(t)
        return out

    def menus(self):
        return [a for a in self.win.menuBar().actions() if a.menu() is not None
                and not (a.menu().objectName() or "").startswith(OWN_PREFIX)]

    def inventory(self):
        return {
            "docks": [(d.objectName(), clean_text(d.windowTitle()), d.isVisible()) for d in self.docks()],
            "toolbars": [(t.objectName(), clean_text(t.windowTitle()) or t.objectName(), t.isVisible())
                         for t in self.toolbars()],
            "menus": [(m.menu().objectName() or clean_text(m.text()), clean_text(m.text()), m.isVisible())
                      for m in self.menus()],
        }

    # -------------------------------------------------------------- mémoire
    def _remember(self):
        if self.orig_state is None:
            self.orig_state = self.win.saveState()
            self.orig_bars = (self.win.menuBar().isVisible() if self.win.isVisible() else True,
                              self.win.statusBar().isVisible() if self.win.isVisible() else True)

    def _set_visible(self, kind, widget, name, visible):
        key = (kind, name)
        if key not in self.orig_vis:
            self.orig_vis[key] = widget.isVisible()
        if kind == "dock" and visible:
            self.dock_ready(widget)
        widget.setVisible(bool(visible))

    def dock_ready(self, dock):
        """Certains panneaux de QGIS (validation de géométrie…) ne sont rattachés à
        aucune zone tant que QGIS ne les a pas montrés : affichés tels quels, ils se
        posent sur la carte. On les rattache à droite avant de les afficher."""
        A = Qt.DockWidgetArea
        if not dock.isFloating() and self.win.dockWidgetArea(dock) == A.NoDockWidgetArea:
            self.win.addDockWidget(A.RightDockWidgetArea, dock)

    # -------------------------------------------------------------- espaces
    def apply_workspace(self, ws):
        """Applique un espace : disposition exacte si capturée, sinon règles show/hide."""
        self._remember()
        state = ws.get("window_state") or ""
        if state:
            try:
                ok = self.win.restoreState(QtCore.QByteArray(base64.b64decode(state)))
                if ok:
                    return []
            except Exception as exc:
                L.warning("Disposition enregistrée illisible, règles utilisées : %s", exc)
        missing = []
        docks = {d.objectName(): d for d in self.docks()}
        for name in ws.get("panels_hide", []):
            if name in docks:
                self._set_visible("dock", docks[name], name, False)
        for name in ws.get("panels_show", []):
            d = docks.get(name)
            if d is None:
                missing.append(name)
                continue
            self._set_visible("dock", d, name, True)
        tbs = {t.objectName(): t for t in self.toolbars()}
        show = set(ws.get("toolbars_show", []))
        hide = set(ws.get("toolbars_hide", []))
        if ws.get("hide_others"):
            from .workspaces import NATIVE_TOOLBARS
            hide |= {n for n in NATIVE_TOOLBARS if n not in show}
        for name in hide:
            if name in tbs:
                self._set_visible("tb", tbs[name], name, False)
        for name in show:
            if name in tbs:
                self._set_visible("tb", tbs[name], name, True)
        return missing

    def capture_state(self):
        """Disposition actuelle en base64 (pour enregistrer un espace « tel quel »)."""
        return base64.b64encode(bytes(self.win.saveState())).decode("ascii")

    def capture_rules(self):
        """Panneaux et barres visibles actuellement (forme lisible d'un espace)."""
        return {
            "panels_show": [d.objectName() for d in self.docks() if d.isVisible()],
            "panels_hide": [d.objectName() for d in self.docks() if not d.isVisible()],
            "toolbars_show": [t.objectName() for t in self.toolbars() if t.isVisible()],
            "toolbars_hide": [t.objectName() for t in self.toolbars() if not t.isVisible()],
        }

    # -------------------------------------------------------------- concepteur
    def apply_interface(self, conf, registry=None):
        """Réglages du concepteur d'interface (profil) : éléments masqués, menus,
        barres verrouillées, menu personnel."""
        self._remember()
        conf = conf or {}
        hidden_menus = set(conf.get("hidden_menus", []))
        for m in self.menus():
            name = m.menu().objectName() or clean_text(m.text())
            if name in hidden_menus or (("menu", name) in self.orig_vis):
                self._set_visible("menu", m, name, name not in hidden_menus)
        docks = {d.objectName(): d for d in self.docks()}
        for name in conf.get("hidden_docks", []):
            if name in docks:
                self._set_visible("dock", docks[name], name, False)
        tbs = {t.objectName(): t for t in self.toolbars()}
        for name in conf.get("hidden_toolbars", []):
            if name in tbs:
                self._set_visible("tb", tbs[name], name, False)
        lock = bool(conf.get("lock_toolbars"))
        for t in self.toolbars(include_own=True):
            n = t.objectName()
            if n not in self.orig_movable:
                self.orig_movable[n] = t.isMovable()
            t.setMovable(self.orig_movable[n] if not lock else False)
        if self.win.isVisible():
            self.win.statusBar().setVisible(conf.get("statusbar_visible", True))
        self._custom_menu(conf.get("custom_menu") or {}, registry)

    def _custom_menu(self, conf, registry):
        mb = self.win.menuBar()
        if self.custom_menu is not None and is_alive(self.custom_menu):
            mb.removeAction(self.custom_menu.menuAction())
            self.custom_menu.deleteLater()
        self.custom_menu = None
        items = conf.get("items") or []
        if not conf.get("enabled") or not items or registry is None:
            return
        menu = QtWidgets.QMenu(conf.get("title") or tr("Mes outils"), self.win)
        menu.setObjectName(OWN_PREFIX + "custom_menu")
        for ident in items:
            if ident == "|":
                menu.addSeparator()
                continue
            act = registry.action(ident)
            if act is not None:
                menu.addAction(act)
        try:
            before = self.iface.helpMenu().menuAction()
            mb.insertMenu(before, menu)
        except Exception:
            mb.addMenu(menu)
        self.custom_menu = menu

    # -------------------------------------------------------------- retour
    def restore(self):
        try:
            if self.custom_menu is not None and is_alive(self.custom_menu):
                self.win.menuBar().removeAction(self.custom_menu.menuAction())
                self.custom_menu.deleteLater()
            self.custom_menu = None
            for t in self.toolbars(include_own=True):
                n = t.objectName()
                if n in self.orig_movable:
                    t.setMovable(self.orig_movable[n])
            menus = {(m.menu().objectName() or clean_text(m.text())): m for m in self.menus()}
            for (kind, name), vis in self.orig_vis.items():
                if kind == "menu" and name in menus:
                    menus[name].setVisible(vis)
            if self.orig_state is not None:
                self.win.restoreState(self.orig_state)
            if self.orig_bars is not None:
                self.win.statusBar().setVisible(self.orig_bars[1])
        except RuntimeError as exc:
            L.debug("Restauration de la disposition partielle : %s", exc)
        self.orig_vis.clear()
        self.orig_movable.clear()
        self.orig_state = None
        self.orig_bars = None

    def reset_to_original(self):
        """Retour à la disposition d'avant le premier changement, sans oublier l'origine."""
        state = self.orig_state
        self.restore()
        if state is not None:
            self.orig_state = None
