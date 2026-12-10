# -*- coding: utf-8 -*-
"""Barres d'outils personnalisées.

Définition d'une barre (JSON) :
{
  "id": "mes_outils", "name": "Mes outils", "visible": true, "area": "top",
  "icon_size": 0, "style": "icon" | "text" | "icon_text",
  "items": [
     "mActionOpenTable",                         # commande telle quelle
     "|",                                        # séparateur
     {"action": "mActionIdentify", "icon": "C:/…/info.svg", "label": "Identifier"},
     {"group": "Sélection", "icon": "", "items": ["mActionSelect", "mActionDeselectAll"]}
  ]
}
Une commande avec icône ou libellé personnalisés passe par une action
« miroir » : l'action d'origine de QGIS n'est jamais modifiée.
"""
import os

from ..core.compat import QAction, Qt, QtCore, QtGui, QtWidgets, is_alive
from ..core import log
from .actions import OWN_PREFIX
from ..core.i18n import tr

L = log.get("toolbars")


def load_icon(path):
    if path and os.path.exists(path):
        ic = QtGui.QIcon(path)
        if not ic.isNull():
            return ic
    return None


class MirrorAction(QAction):
    """Action qui déclenche une action QGIS et recopie son état (activé, coché)."""

    def __init__(self, source, icon=None, label=None, parent=None):
        super().__init__(parent)
        self.source = source
        self.setObjectName(OWN_PREFIX + "mirror_" + (source.objectName() or "action"))
        self.setIcon(icon or source.icon())
        self.setText(label or source.text())
        self.setToolTip(label or source.toolTip())
        self.setCheckable(source.isCheckable())
        self._sync()
        source.changed.connect(self._sync)
        self.triggered.connect(self._fire)

    def _sync(self):
        if not is_alive(self.source):
            self.setEnabled(False)
            return
        self.setEnabled(self.source.isEnabled())
        if self.isCheckable():
            self.blockSignals(True)
            self.setChecked(self.source.isChecked())
            self.blockSignals(False)

    def _fire(self, *_):
        if is_alive(self.source) and self.source.isEnabled():
            self.source.trigger()
        self._sync()

    def detach(self):
        try:
            self.source.changed.disconnect(self._sync)
        except (TypeError, RuntimeError):
            pass


class ToolbarEngine:
    def __init__(self, iface, registry):
        self.iface = iface
        self.win = iface.mainWindow()
        self.registry = registry
        self.bars = {}         # id -> QToolBar
        self.mirrors = []

    def apply(self, definitions):
        """Remplace toutes nos barres par celles décrites. Retourne les commandes introuvables."""
        self.clear()
        missing = []
        for d in definitions or []:
            try:
                missing += self._build(d)
            except Exception as exc:
                L.exception("Barre %r non créée : %s", d.get("name"), exc)
        return missing

    def _build(self, d):
        ident = d.get("id") or "barre"
        tb = QtWidgets.QToolBar(d.get("name") or ident, self.win)
        tb.setObjectName(OWN_PREFIX + "tb_" + ident)
        style = {"text": Qt.ToolButtonStyle.ToolButtonTextOnly,
                 "icon_text": Qt.ToolButtonStyle.ToolButtonTextBesideIcon,
                 "icon_under": Qt.ToolButtonStyle.ToolButtonTextUnderIcon}.get(
                     d.get("style"), Qt.ToolButtonStyle.ToolButtonIconOnly)
        tb.setToolButtonStyle(style)
        if int(d.get("icon_size") or 0):
            s = int(d["icon_size"])
            tb.setIconSize(QtCore.QSize(s, s))
        missing = []
        for item in d.get("items", []):
            missing += self._add_item(tb, item)
        from .layout_engine import _area
        self.win.addToolBar(_area(d.get("area", "top")), tb)
        tb.setVisible(bool(d.get("visible", True)))
        self.bars[ident] = tb
        return missing

    def _resolve(self, item):
        if isinstance(item, str):
            return item, None, None
        return item.get("action"), load_icon(item.get("icon")), item.get("label")

    def _add_item(self, tb, item):
        if item == "|":
            tb.addSeparator()
            return []
        if isinstance(item, dict) and "group" in item:
            return self._add_group(tb, item)
        ident, icon, label = self._resolve(item)
        act = self.registry.action(ident) if ident else None
        if act is None:
            return [ident]
        if icon is not None or label:
            mir = MirrorAction(act, icon, label, tb)
            self.mirrors.append(mir)
            tb.addAction(mir)
        else:
            tb.addAction(act)
        return []

    def _add_group(self, tb, item):
        missing = []
        btn = QtWidgets.QToolButton(tb)
        btn.setObjectName(OWN_PREFIX + "group")
        btn.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        menu = QtWidgets.QMenu(item.get("group") or tr("Groupe"), btn)
        first = None
        for sub in item.get("items", []):
            if sub == "|":
                menu.addSeparator()
                continue
            ident, icon, label = self._resolve(sub)
            act = self.registry.action(ident) if ident else None
            if act is None:
                missing.append(ident)
                continue
            if icon is not None or label:
                act = MirrorAction(act, icon, label, menu)
                self.mirrors.append(act)
            menu.addAction(act)
            first = first or act
        btn.setMenu(menu)
        if first is not None:
            btn.setDefaultAction(first)
            # le bouton garde l'icône du groupe si on en a donné une
            gicon = load_icon(item.get("icon"))
            if gicon is not None:
                btn.setIcon(gicon)
            menu.triggered.connect(lambda a, b=btn, g=gicon: (b.setDefaultAction(a), g and b.setIcon(g)))
        btn.setToolTip(item.get("group") or "")
        tb.addWidget(btn)
        return missing

    def clear(self):
        for m in self.mirrors:
            m.detach()
        self.mirrors = []
        for tb in self.bars.values():
            if is_alive(tb):
                self.win.removeToolBar(tb)
                tb.deleteLater()
        self.bars = {}
