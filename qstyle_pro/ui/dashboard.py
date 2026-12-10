# -*- coding: utf-8 -*-
"""Tableau de bord de démarrage : bienvenue, projets récents, espaces, favoris."""
import os

from ..core.compat import Qt, QtCore, QtGui, QtWidgets
from ..core import log
from ..core.i18n import tr
from . import widgets as W


def recent_projects(n=8):
    """Projets récents tels que QGIS les mémorise (lecture seule)."""
    out = []
    try:
        from qgis.core import QgsSettings
        s = QgsSettings()
        s.beginGroup("UI/recentProjects")
        groups = sorted(s.childGroups(), key=lambda g: int(g) if g.isdigit() else 999)
        for g in groups:
            path = s.value(g + "/path", "")
            title = s.value(g + "/title", "") or os.path.basename(path)
            if path:
                out.append((title, path))
        s.endGroup()
    except (ImportError, RuntimeError, TypeError, ValueError) as exc:
        log.get("dashboard").warning("Projets récents illisibles : %s", exc)
    return out[:n]


class Dashboard(QtWidgets.QDialog):
    def __init__(self, plugin, parent=None):
        super().__init__(parent)
        self.plugin = plugin
        self.ctl = plugin.ctl
        self.setObjectName("xp_dashboard")
        self.setWindowTitle(tr("QStyle Pro – Démarrage"))
        self.resize(900, 600)
        st = self.ctl.doc["startup"]
        br = self.ctl.doc["branding"]
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 16)
        head = QtWidgets.QHBoxLayout()
        logo = QtWidgets.QLabel()
        pm = QtGui.QPixmap(br.get("logo_path") or "")
        if pm.isNull():
            pm = W.icon("logo").pixmap(56, 56)
        else:
            pm = pm.scaledToHeight(56, Qt.TransformationMode.SmoothTransformation)
        logo.setPixmap(pm)
        head.addWidget(logo)
        col = QtWidgets.QVBoxLayout()
        t = W.title(tr(self.ctl.doc["profile"]["name"]))
        col.addWidget(t)
        msg = QtWidgets.QLabel(tr(st.get("welcome", "")))
        msg.setWordWrap(True)
        col.addWidget(msg)
        head.addLayout(col, 1)
        lay.addLayout(head)
        lay.addWidget(W.hline())
        grid = QtWidgets.QHBoxLayout()
        if st.get("show_recent", True):
            grid.addWidget(self._recent(st.get("recent_count", 8)), 3)
        right = QtWidgets.QVBoxLayout()
        if st.get("show_workspaces", True):
            right.addWidget(self._workspaces())
        if st.get("show_favorites", True):
            right.addWidget(self._favorites())
        right.addStretch(1)
        grid.addLayout(right, 2)
        lay.addLayout(grid, 1)
        foot = QtWidgets.QHBoxLayout()
        self.again = QtWidgets.QCheckBox(tr("Afficher au démarrage"))
        self.again.setChecked(st.get("show_dashboard", True))
        self.again.toggled.connect(lambda v: self.ctl.update(
            lambda d: d["startup"].__setitem__("show_dashboard", v), ("startup",)))
        foot.addWidget(self.again)
        foot.addStretch(1)
        foot.addWidget(W.button(tr("Centre de commandes"), lambda: (self.close(), plugin.show_palette())))
        foot.addWidget(W.button(tr("Configurer…"), lambda: (self.close(), plugin.open_studio())))
        foot.addWidget(W.button(tr("Commencer"), self.close, primary=True))
        lay.addLayout(foot)

    def _box(self, title):
        box = QtWidgets.QGroupBox(title)
        QtWidgets.QVBoxLayout(box)
        return box

    def _recent(self, n):
        box = self._box(tr("Projets récents"))
        lw = QtWidgets.QListWidget()
        for title, path in recent_projects(n):
            it = QtWidgets.QListWidgetItem(W.icon("project"), "%s\n%s" % (title, path))
            it.setData(Qt.ItemDataRole.UserRole, path)
            it.setToolTip(path)
            if not os.path.exists(path) and "://" not in path:
                it.setText(it.text() + tr("  (introuvable)"))
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            lw.addItem(it)
        if lw.count() == 0:
            lw.addItem(tr("Aucun projet récent."))
        lw.itemActivated.connect(self._open_project)
        box.layout().addWidget(lw)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(W.button(tr("Nouveau projet"), lambda: self._qgis("mActionNewProject")))
        row.addWidget(W.button(tr("Ouvrir…"), lambda: self._qgis("mActionOpenProject")))
        row.addStretch(1)
        box.layout().addLayout(row)
        return box

    def _workspaces(self):
        box = self._box(tr("Espaces de travail"))
        g = QtWidgets.QGridLayout()
        active = self.ctl.doc["workspace"].get("active")
        for i, wid in enumerate(self.ctl.workspaces.ids()[:12]):
            ws = self.ctl.workspaces.get(wid)
            if not ws:
                continue
            b = QtWidgets.QToolButton()
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setIcon(W.icon("ws_" + ws.get("icon", "star")))
            b.setText(ws["name"])
            b.setToolTip(ws.get("description", ""))
            b.setCheckable(True)
            b.setChecked(wid == active)
            b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda _=False, w=wid: (self.ctl.set_workspace(w), self.close()))
            g.addWidget(b, i // 2, i % 2)
        box.layout().addLayout(g)
        return box

    def _favorites(self):
        box = self._box(tr("Outils favoris"))
        flow = QtWidgets.QGridLayout()
        ids = list(self.ctl.doc["command_center"].get("favorites", []))
        ws = self.ctl.active_workspace()
        if ws:
            ids += [i for i in ws.get("favorites", []) if i not in ids]
        ids += [i for i in self.ctl.usage.frequent(6) if i not in ids]
        n = 0
        for ident in ids:
            cmd = self.ctl.registry.get(ident)
            if not cmd:
                continue
            b = QtWidgets.QToolButton()
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setIcon(cmd.icon())
            b.setText(cmd.text)
            b.setToolTip(cmd.path)
            b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda _=False, i=ident: (self.close(), QtCore.QTimer.singleShot(
                0, lambda: self.ctl.run_command(i))))
            flow.addWidget(b, n // 2, n % 2)
            n += 1
            if n >= 10:
                break
        if n == 0:
            flow.addWidget(W.muted(tr("Ajoutez des favoris dans le centre de commandes (Ctrl+D).")), 0, 0)
        box.layout().addLayout(flow)
        return box

    def _open_project(self, it):
        path = it.data(Qt.ItemDataRole.UserRole)
        if path:
            self.close()
            QtCore.QTimer.singleShot(0, lambda: self.ctl.iface.addProject(path))

    def _qgis(self, ident):
        self.close()
        QtCore.QTimer.singleShot(0, lambda: self.ctl.run_command(ident))
