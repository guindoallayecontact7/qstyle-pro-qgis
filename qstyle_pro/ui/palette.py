# -*- coding: utf-8 -*-
"""Centre de commandes rapide : recherche globale et lancement au clavier."""
from ..core.compat import Qt, QtCore, QtGui, QtWidgets
from . import widgets as W
from ..core.i18n import tr

UR = Qt.ItemDataRole.UserRole


class CommandPalette(QtWidgets.QDialog):
    def __init__(self, plugin, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.plugin = plugin
        self.ctl = plugin.ctl
        self.setObjectName("xp_palette")
        self.setMinimumSize(640, 440)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        self.edit = QtWidgets.QLineEdit()
        self.edit.setPlaceholderText(tr("Tapez une commande, un outil, un traitement, un espace ou un thème…  "
                                     "(Entrée : lancer, Ctrl+D : favori)"))
        f = self.edit.font()
        f.setPointSize(f.pointSize() + 2)
        self.edit.setFont(f)
        self.edit.textChanged.connect(self.fill)
        self.edit.installEventFilter(self)
        lay.addWidget(self.edit)
        self.list = QtWidgets.QListWidget()
        self.list.setIconSize(QtCore.QSize(20, 20))
        self.list.itemActivated.connect(self._run)
        lay.addWidget(self.list, 1)
        self.hint = W.muted("")
        lay.addWidget(self.hint)

    def popup(self):
        win = self.ctl.iface.mainWindow()
        if not self.ctl.registry.commands:
            self.ctl.registry.refresh()
        g = win.geometry()
        w = min(760, int(g.width() * 0.6))
        self.resize(w, 460)
        self.move(g.x() + (g.width() - w) // 2, g.y() + 90)
        self.edit.clear()
        self.fill()
        self.show()
        self.raise_()
        self.activateWindow()
        self.edit.setFocus()

    # ---------------------------------------------------------------- contenu
    def _add(self, kind, ident, text, sub, icon=None, enabled=True):
        it = QtWidgets.QListWidgetItem(icon or QtGui.QIcon(), "%s    —  %s" % (text, sub) if sub else text)
        it.setData(UR, (kind, ident))
        if not enabled:
            it.setForeground(self.palette().color(QtGui.QPalette.ColorGroup.Disabled,
                                                  QtGui.QPalette.ColorRole.Text))
        self.list.addItem(it)

    def _header(self, text):
        it = QtWidgets.QListWidgetItem(text.upper())
        it.setFlags(Qt.ItemFlag.NoItemFlags)
        f = it.font()
        f.setBold(True)
        it.setFont(f)
        self.list.addItem(it)

    def _cmd(self, cmd, prefix=""):
        sc = cmd.shortcut()
        sub = cmd.path + ("   [%s]" % sc if sc else "")
        self._add("cmd", cmd.id, prefix + cmd.text, sub, cmd.icon(), cmd.enabled())

    def fill(self, *_):
        self.list.clear()
        q = self.edit.text().strip()
        reg = self.ctl.registry
        favs = self.ctl.doc["command_center"].get("favorites", [])
        if not q:
            if favs:
                self._header(tr("Favoris"))
                for i in favs:
                    c = reg.get(i)
                    if c:
                        self._cmd(c, "★ ")
            recent = [i for i in self.ctl.usage.recent if i not in favs][:8]
            if recent:
                self._header(tr("Récentes"))
                for i in recent:
                    c = reg.get(i)
                    if c:
                        self._cmd(c)
            freq = [i for i in self.ctl.usage.frequent(8) if i not in favs and i not in recent]
            if freq:
                self._header(tr("Fréquentes"))
                for i in freq:
                    c = reg.get(i)
                    if c:
                        self._cmd(c)
            self._header(tr("Espaces de travail"))
            for wid in self.ctl.workspaces.ids()[:12]:
                ws = self.ctl.workspaces.get(wid)
                if ws:
                    self._add("ws", wid, tr("Espace : ") + ws["name"], ws.get("description", ""),
                              W.icon("ws_" + ws.get("icon", "star")))
        else:
            from ..engine.actions import normalize
            nq = normalize(q)
            for wid in self.ctl.workspaces.ids():
                ws = self.ctl.workspaces.get(wid)
                if ws and nq in normalize(tr("espace ") + ws["name"]):
                    self._add("ws", wid, tr("Espace : ") + ws["name"], ws.get("description", ""),
                              W.icon("ws_" + ws.get("icon", "star")))
            for tid in self.ctl.themes.ids():
                th = self.ctl.themes.get(tid)
                if th and nq in normalize(tr("theme ") + th["name"]):
                    self._add("theme", tid, tr("Thème : ") + th["name"], th.get("description", ""), W.icon("palette"))
            if nq in normalize(tr("configuration qstyle pro reglages")):
                self._add("studio", "", tr("Ouvrir le centre de configuration"), "QStyle Pro", W.icon("logo"))
            for c in reg.search(q, limit=80):
                self._cmd(c, "★ " if c.id in favs else "")
        for i in range(self.list.count()):
            if self.list.item(i).flags() & Qt.ItemFlag.ItemIsEnabled:
                self.list.setCurrentRow(i)
                break
        self.hint.setText(tr("%d commandes indexées · ↑↓ pour choisir · Échap pour fermer") % len(reg.commands))

    # ---------------------------------------------------------------- clavier
    def eventFilter(self, obj, ev):
        if obj is self.edit and ev.type() == QtCore.QEvent.Type.KeyPress:
            k = ev.key()
            if k in (Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                self._step(1 if k in (Qt.Key.Key_Down, Qt.Key.Key_PageDown) else -1)
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._run(self.list.currentItem())
                return True
            if k == Qt.Key.Key_Escape:
                self.close()
                return True
            if k == Qt.Key.Key_D and ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self._toggle_fav()
                return True
        return super().eventFilter(obj, ev)

    def _step(self, d):
        n = self.list.count()
        i = self.list.currentRow()
        for _ in range(n):
            i = (i + d) % max(1, n)
            if self.list.item(i).flags() & Qt.ItemFlag.ItemIsEnabled:
                self.list.setCurrentRow(i)
                return

    def _toggle_fav(self):
        it = self.list.currentItem()
        if not it or not it.data(UR) or it.data(UR)[0] != "cmd":
            return
        ident = it.data(UR)[1]

        def mut(d):
            favs = d["command_center"]["favorites"]
            favs.remove(ident) if ident in favs else favs.append(ident)
        self.ctl.update(mut, ("command_center",))
        row = self.list.currentRow()
        self.fill()
        self.list.setCurrentRow(min(row, self.list.count() - 1))

    def _run(self, it):
        if not it or not it.data(UR):
            return
        kind, ident = it.data(UR)
        self.close()
        # laisser la palette se fermer avant de lancer (dialogues modaux)
        QtCore.QTimer.singleShot(0, lambda: self._launch(kind, ident))

    def _launch(self, kind, ident):
        if kind == "cmd":
            if not self.ctl.run_command(ident):
                self.ctl.iface.messageBar().pushInfo("QStyle Pro", tr("Commande indisponible pour l'instant."))
        elif kind == "ws":
            self.ctl.set_workspace(ident)
        elif kind == "theme":
            self.ctl.set_theme(ident)
        elif kind == "studio":
            self.plugin.open_studio()
