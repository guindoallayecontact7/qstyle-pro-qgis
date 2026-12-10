# -*- coding: utf-8 -*-
"""Pages Organisation : concepteur d'interface, espaces de travail,
barres d'outils et raccourcis."""
import copy
import csv
import json

from ..core.compat import Qt, QtCore, QtGui, QtWidgets, exec_dialog, key_sequence_text
from ..core import config as C
from ..engine import workspaces as WSD
from ..engine.actions import clean_text
from ..engine.shortcut_engine import portable
from . import widgets as W
from ..core.i18n import tr

UR = Qt.ItemDataRole.UserRole


# ============================================================ schéma de fenêtre
class LayoutSchema(QtWidgets.QWidget):
    """Plan schématique de la fenêtre QGIS : où sont les panneaux visibles."""

    def __init__(self, layout_engine, parent=None):
        super().__init__(parent)
        self.le = layout_engine
        self.setMinimumHeight(190)

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        r = self.rect().adjusted(4, 4, -4, -4)
        fg = pal.color(QtGui.QPalette.ColorRole.WindowText)
        acc = pal.color(QtGui.QPalette.ColorRole.Highlight)
        base = pal.color(QtGui.QPalette.ColorRole.Base)
        p.setPen(QtGui.QPen(fg, 1))
        p.setBrush(base)
        p.drawRoundedRect(QtCore.QRectF(r), 6, 6)
        win = self.le.win
        A = Qt.DockWidgetArea
        areas = {A.LeftDockWidgetArea: [], A.RightDockWidgetArea: [], A.BottomDockWidgetArea: [],
                 A.TopDockWidgetArea: []}
        for d in self.le.docks():
            if d.isVisible() and not d.isFloating():
                areas.setdefault(win.dockWidgetArea(d), []).append(clean_text(d.windowTitle()))
        tbs = [t for t in self.le.toolbars(include_own=True) if t.isVisible()]
        top_h = 14 + 10 * min(3, max(1, len(tbs) // 6 + 1))
        p.fillRect(QtCore.QRectF(r.x() + 1, r.y() + 1, r.width() - 2, top_h), acc.lighter(170))
        p.drawText(QtCore.QRectF(r.x() + 8, r.y() + 2, r.width(), top_h), Qt.AlignmentFlag.AlignVCenter,
                   tr("Menus et %d barres d'outils visibles") % len(tbs))
        y0 = r.y() + top_h + 4
        h = r.height() - top_h - 8
        side_w = r.width() * 0.24
        bottom_h = h * 0.25 if areas[A.BottomDockWidgetArea] else 0

        def box(x, y, w, hh, names, label):
            p.setBrush(acc.lighter(185))
            p.drawRoundedRect(QtCore.QRectF(x, y, w, hh), 4, 4)
            text = label + ("\n" + "\n".join(names[:6]) if names else "")
            if len(names) > 6:
                text += "\n+ %d" % (len(names) - 6)
            p.drawText(QtCore.QRectF(x + 5, y + 3, w - 10, hh - 6),
                       Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, text)

        x = r.x() + 4
        if areas[A.LeftDockWidgetArea]:
            box(x, y0, side_w, h - bottom_h, areas[A.LeftDockWidgetArea], tr("Gauche"))
            x += side_w + 4
        right_w = side_w if areas[A.RightDockWidgetArea] else 0
        cw = r.right() - 4 - x - (right_w + 4 if right_w else 0)
        p.setBrush(base.darker(105))
        p.drawRoundedRect(QtCore.QRectF(x, y0, cw, h - bottom_h), 4, 4)
        p.drawText(QtCore.QRectF(x, y0, cw, h - bottom_h), Qt.AlignmentFlag.AlignCenter, tr("Carte"))
        if right_w:
            box(r.right() - 4 - right_w, y0, right_w, h - bottom_h, areas[A.RightDockWidgetArea], tr("Droite"))
        if bottom_h:
            box(r.x() + 4, y0 + h - bottom_h + 4, r.width() - 8, bottom_h - 4,
                areas[A.BottomDockWidgetArea], tr("Bas"))
        p.end()


# ============================================================ Concepteur
class InterfacePage(W.Page):
    section = "interface"

    def __init__(self, studio):
        super().__init__(studio, tr("Concepteur d'interface"),
                         tr("Cochez ce qui doit rester visible. Les éléments décochés sont masqués à chaque "
                         "démarrage. Le schéma montre la disposition actuelle ; QGIS se met à jour en direct."))
        self.schema = LayoutSchema(self.ctl.layout)
        self.body.addWidget(self.schema)
        grid = QtWidgets.QHBoxLayout()
        self.lists = {}
        for key, label in (("menus", tr("Menus")), ("docks", tr("Panneaux")), ("toolbars", tr("Barres d'outils"))):
            box = QtWidgets.QGroupBox(label)
            bl = QtWidgets.QVBoxLayout(box)
            lw = QtWidgets.QListWidget()
            lw.setMinimumHeight(220)
            lw.itemChanged.connect(lambda it, k=key: self._toggled(k, it))
            bl.addWidget(lw)
            self.lists[key] = lw
            grid.addWidget(box)
        self.body.addLayout(grid)
        opts = QtWidgets.QHBoxLayout()
        self.lock = QtWidgets.QCheckBox(tr("Verrouiller les barres d'outils (non déplaçables)"))
        self.lock.toggled.connect(lambda v: self._set("lock_toolbars", v))
        self.status = QtWidgets.QCheckBox(tr("Barre d'état visible"))
        self.status.toggled.connect(lambda v: self._set("statusbar_visible", v))
        opts.addWidget(self.lock)
        opts.addWidget(self.status)
        opts.addStretch(1)
        self.body.addLayout(opts)

        menu_box = QtWidgets.QGroupBox(tr("Menu personnel dans la barre de menus"))
        ml = QtWidgets.QGridLayout(menu_box)
        self.menu_on = QtWidgets.QCheckBox(tr("Activer"))
        self.menu_title = QtWidgets.QLineEdit()
        self.menu_on.toggled.connect(lambda v: self._set_menu("enabled", v))
        self.menu_title.editingFinished.connect(lambda: self._set_menu("title", self.menu_title.text().strip() or tr("Mes outils")))
        ml.addWidget(self.menu_on, 0, 0)
        ml.addWidget(QtWidgets.QLabel(tr("Titre")), 0, 1)
        ml.addWidget(self.menu_title, 0, 2)
        self.menu_items = QtWidgets.QListWidget()
        ml.addWidget(self.menu_items, 1, 0, 1, 2)
        self.picker = W.CommandPicker(self.ctl.registry)
        self.picker.activated.connect(lambda i: self._menu_add([i]))
        ml.addWidget(self.picker, 1, 2)
        br = QtWidgets.QHBoxLayout()
        br.addWidget(W.button(tr("← Ajouter"), lambda: self._menu_add(self.picker.selected_ids())))
        br.addWidget(W.button(tr("Séparateur"), lambda: self._menu_add(["|"])))
        br.addWidget(W.button(tr("Monter"), lambda: self._menu_move(-1)))
        br.addWidget(W.button(tr("Descendre"), lambda: self._menu_move(1)))
        br.addWidget(W.button(tr("Retirer"), self._menu_remove))
        br.addStretch(1)
        ml.addLayout(br, 2, 0, 1, 3)
        self.body.addWidget(menu_box)
        self.finish()
        self.refresh()

    def refresh(self):
        conf = self.ctl.doc["interface"]
        inv = self.ctl.layout.inventory()
        hidden = {"menus": set(conf.get("hidden_menus", [])), "docks": set(conf.get("hidden_docks", [])),
                  "toolbars": set(conf.get("hidden_toolbars", []))}
        for key, lw in self.lists.items():
            lw.blockSignals(True)
            lw.clear()
            for name, label, visible in sorted(inv[key], key=lambda x: x[1].lower()):
                it = QtWidgets.QListWidgetItem(label or name)
                it.setData(UR, name)
                it.setToolTip(name)
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                vis = visible if key != "menus" else name not in hidden["menus"]
                if name in hidden[key]:
                    vis = False
                it.setCheckState(Qt.CheckState.Checked if vis else Qt.CheckState.Unchecked)
                lw.addItem(it)
            lw.blockSignals(False)
        for w, v in ((self.lock, conf.get("lock_toolbars")), (self.status, conf.get("statusbar_visible", True))):
            w.blockSignals(True)
            w.setChecked(bool(v))
            w.blockSignals(False)
        cm = conf.get("custom_menu", {})
        self.menu_on.blockSignals(True)
        self.menu_on.setChecked(bool(cm.get("enabled")))
        self.menu_on.blockSignals(False)
        self.menu_title.setText(cm.get("title", tr("Mes outils")))
        self.menu_items.clear()
        for ident in cm.get("items", []):
            it = QtWidgets.QListWidgetItem(W.item_label(self.ctl.registry, ident))
            it.setData(UR, ident)
            self.menu_items.addItem(it)
        self.schema.update()

    def _toggled(self, key, it):
        name = it.data(UR)
        visible = it.checkState() == Qt.CheckState.Checked
        field = {"menus": "hidden_menus", "docks": "hidden_docks", "toolbars": "hidden_toolbars"}[key]

        def mut(d):
            lst = d["interface"][field]
            if visible and name in lst:
                lst.remove(name)
            elif not visible and name not in lst:
                lst.append(name)
        self.ctl.update(mut, ("interface",))
        if visible and key != "menus":   # réafficher tout de suite
            for w in (self.ctl.layout.docks() if key == "docks" else self.ctl.layout.toolbars()):
                if w.objectName() == name:
                    if key == "docks":
                        self.ctl.layout.dock_ready(w)
                    w.setVisible(True)
        self.schema.update()

    def _set(self, key, value):
        self.ctl.update(lambda d: d["interface"].__setitem__(key, value), ("interface",))
        self.schema.update()

    def _set_menu(self, key, value):
        self.ctl.update(lambda d: d["interface"]["custom_menu"].__setitem__(key, value), ("interface",))

    def _menu_items(self):
        return list(self.ctl.doc["interface"]["custom_menu"].get("items", []))

    def _menu_save(self, items):
        self._set_menu("items", items)
        self.refresh()

    def _menu_add(self, ids):
        items = self._menu_items()
        row = self.menu_items.currentRow()
        pos = row + 1 if row >= 0 else len(items)
        items[pos:pos] = ids
        self._menu_save(items)

    def _menu_move(self, step):
        items = self._menu_items()
        i = self.menu_items.currentRow()
        j = i + step
        if 0 <= i < len(items) and 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            self._menu_save(items)
            self.menu_items.setCurrentRow(j)

    def _menu_remove(self):
        items = self._menu_items()
        i = self.menu_items.currentRow()
        if 0 <= i < len(items):
            items.pop(i)
            self._menu_save(items)


# ============================================================ Espaces de travail
class WorkspacesPage(W.Page):
    section = "workspace"

    def __init__(self, studio):
        super().__init__(studio, tr("Espaces de travail"),
                         tr("Un espace regroupe panneaux, barres d'outils, thème, raccourcis et barres "
                         "personnelles pour un métier. Double-cliquez pour l'activer."))
        self.list = QtWidgets.QListWidget()
        self.list.setMinimumHeight(260)
        self.list.setIconSize(QtCore.QSize(24, 24))
        self.list.itemDoubleClicked.connect(lambda it: self._activate())
        self.list.currentItemChanged.connect(self._show_details)
        self.body.addWidget(self.list)
        self.details = W.muted("")
        self.body.addWidget(self.details)
        self.apply_theme = QtWidgets.QCheckBox(tr("Appliquer le thème de l'espace lors de son activation"))
        self.apply_theme.toggled.connect(
            lambda v: self.ctl.update(lambda d: d["workspace"].__setitem__("apply_theme", v), ("profile",)))
        self.body.addWidget(self.apply_theme)
        r1 = QtWidgets.QHBoxLayout()
        r1.addWidget(W.button(tr("Activer"), self._activate, primary=True))
        r1.addWidget(W.button(tr("Aucun espace"), lambda: (self.ctl.set_workspace(""), self.refresh())))
        r1.addWidget(W.button(tr("Modifier…"), self._edit))
        r1.addWidget(W.button(tr("Dupliquer"), self._duplicate))
        r1.addWidget(W.button(tr("Supprimer / réinitialiser"), self._delete))
        r1.addStretch(1)
        self.body.addLayout(r1)
        r2 = QtWidgets.QHBoxLayout()
        r2.addWidget(W.button(tr("Nouvel espace depuis la disposition actuelle…"), self._from_current))
        r2.addWidget(W.button(tr("Mettre à jour avec la disposition actuelle"), self._update_current))
        r2.addStretch(1)
        r2.addWidget(W.button(tr("Importer…"), self._import))
        r2.addWidget(W.button(tr("Exporter…"), self._export))
        self.body.addLayout(r2)
        r3 = QtWidgets.QHBoxLayout()
        r3.addWidget(W.button(tr("Copier le code de partage"), self._share, icon_name="share"))
        r3.addWidget(W.button(tr("Coller un code…"), self._paste_code))
        r3.addStretch(1)
        self.body.addLayout(r3)
        self.finish()
        self.refresh()

    def refresh(self):
        active = self.ctl.doc["workspace"].get("active")
        cur = self._current()
        self.list.blockSignals(True)
        self.list.clear()
        for ident in self.ctl.workspaces.ids():
            ws = self.ctl.workspaces.get(ident)
            if not ws:
                continue
            tag = tr("  ● actif") if ident == active else ""
            mod = tr("  (modifié)") if ws.get("modified") else ""
            perso = "" if ws.get("builtin") else "  ✎"
            it = QtWidgets.QListWidgetItem(W.icon("ws_" + ws.get("icon", "star")),
                                           ws["name"] + perso + mod + tag)
            it.setData(UR, ident)
            it.setToolTip(ws.get("description", ""))
            self.list.addItem(it)
            if ident == (cur or active):
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self.apply_theme.blockSignals(True)
        self.apply_theme.setChecked(self.ctl.doc["workspace"].get("apply_theme", True))
        self.apply_theme.blockSignals(False)
        self._show_details()

    def _current(self):
        it = self.list.currentItem()
        return it.data(UR) if it else None

    def _show_details(self, *_):
        ident = self._current()
        ws = self.ctl.workspaces.get(ident) if ident else None
        if not ws:
            self.details.setText("")
            return
        th = self.ctl.themes.get(ws.get("theme")) if ws.get("theme") else None
        self.details.setText(
            tr("%s\nThème : %s · Panneaux affichés : %d · Barres : %d · Barres perso : %d · Raccourcis : %d%s")
            % (ws.get("description", ""), th["name"] if th else tr("inchangé"), len(ws.get("panels_show", [])),
               len(ws.get("toolbars_show", [])), len(ws.get("custom_toolbars", [])),
               len(ws.get("shortcuts", {})), tr(" · disposition exacte enregistrée") if ws.get("window_state") else ""))

    def _activate(self):
        ident = self._current()
        if ident:
            self.ctl.set_workspace(ident)
            self.refresh()

    def _from_current(self):
        name = W.ask_text(self, tr("Nouvel espace"), tr("Nom de l'espace de travail"))
        if not name:
            return
        ws = WSD.new_workspace(name)
        ws.update(self.ctl.layout.capture_rules())
        ws["hide_others"] = False
        ws["window_state"] = self.ctl.layout.capture_state()
        ws["theme"] = self.ctl.effective_theme_id()
        ident = self.ctl.workspaces.save(ws)
        self.ctl.update(lambda d: d["workspace"].__setitem__("active", ident), ("profile",))
        self.refresh()

    def _update_current(self):
        ident = self._current()
        ws = self.ctl.workspaces.get(ident) if ident else None
        if not ws:
            return
        if not W.confirm(self, tr("Mettre à jour"), tr("Remplacer la disposition de « %s » par la disposition actuelle ?") % ws["name"]):
            return
        ws.update(self.ctl.layout.capture_rules())
        ws["hide_others"] = False
        ws["window_state"] = self.ctl.layout.capture_state()
        ws.pop("modified", None)
        self.ctl.workspaces.save(ws, ident=ident)
        self.refresh()

    def _duplicate(self):
        ident = self._current()
        ws = self.ctl.workspaces.get(ident) if ident else None
        if ws:
            name = W.ask_text(self, tr("Dupliquer"), tr("Nom de la copie"), ws["name"] + tr(" (copie)"))
            if name:
                self.ctl.workspaces.save(WSD.new_workspace(name, ws))
                self.refresh()

    def _delete(self):
        ident = self._current()
        if not ident:
            return
        builtin = ident in WSD.BUILTIN_WORKSPACES
        q = (tr("Revenir à la définition d'origine de cet espace intégré ?") if builtin
             else tr("Supprimer cet espace ? Une copie reste dans les sauvegardes."))
        if not W.confirm(self, tr("Espace de travail"), q):
            return
        self.ctl.workspaces.delete(ident)
        if not builtin and ident == self.ctl.doc["workspace"].get("active"):
            self.ctl.set_workspace("")
        elif ident == self.ctl.doc["workspace"].get("active"):
            self.ctl.apply_all(("layout", "toolbars", "shortcuts"))
        self.refresh()

    def _edit(self):
        ident = self._current()
        ws = self.ctl.workspaces.get(ident) if ident else None
        if not ws:
            return
        dlg = WorkspaceEditor(self, ws)
        if exec_dialog(dlg):
            new = dlg.result_workspace()
            self.ctl.workspaces.save(new, ident=ident)
            if ident == self.ctl.doc["workspace"].get("active"):
                self.ctl.set_workspace(ident)
                self.ctl.apply_all(("layout", "toolbars", "shortcuts"))
            self.refresh()

    def _import(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, tr("Importer un espace"), "", tr("Espace (*.qsworkspace *.xpworkspace *.json)"))
        if path:
            try:
                self.ctl.workspaces.import_file(path)
            except Exception as exc:
                QtWidgets.QMessageBox.warning(self, "Import impossible", str(exc))
            self.refresh()

    def _share(self):
        ident = self._current()
        if not ident:
            return
        try:
            code = self.ctl.workspaces.share_code(ident)
        except ValueError as exc:
            QtWidgets.QMessageBox.information(self, tr("Partager"), str(exc))
            return
        W.show_code(self, tr("Code de partage de l'espace"), code)

    def _paste_code(self):
        text = W.ask_code(self, tr("Importer un espace depuis un code"))
        if not text:
            return
        try:
            self.ctl.workspaces.import_code(text)
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, "Code non reconnu", str(exc))
            return
        self.refresh()

    def _export(self):
        ident = self._current()
        if ident:
            path, _ = QtWidgets.QFileDialog.getSaveFileName(self, tr("Exporter l'espace"), ident + ".qsworkspace",
                                                            tr("Espace (*.qsworkspace *.json)"))
            if path:
                self.ctl.workspaces.export(ident, path)


class WorkspaceEditor(QtWidgets.QDialog):
    """Édition d'un espace : coche = afficher, vide = masquer, partiel = inchangé."""

    def __init__(self, page, ws):
        super().__init__(page)
        self.setWindowTitle(tr("Espace de travail – ") + ws["name"])
        self.resize(760, 620)
        self.ctl = page.ctl
        self.ws = copy.deepcopy(ws)
        lay = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.name = QtWidgets.QLineEdit(ws["name"])
        self.desc = QtWidgets.QLineEdit(ws.get("description", ""))
        self.theme = QtWidgets.QComboBox()
        self.theme.addItem(tr("(ne pas changer de thème)"), "")
        for tid in self.ctl.themes.ids():
            th = self.ctl.themes.get(tid)
            if th:
                self.theme.addItem(th["name"], tid)
        self.theme.setCurrentIndex(max(0, self.theme.findData(ws.get("theme", ""))))
        self.hide_others = QtWidgets.QCheckBox(tr("Masquer les barres QGIS non cochées"))
        self.hide_others.setChecked(bool(ws.get("hide_others")))
        self.keep_state = QtWidgets.QCheckBox(tr("Utiliser la disposition exacte enregistrée (prioritaire sur les listes)"))
        self.keep_state.setChecked(bool(ws.get("window_state")))
        self.keep_state.setEnabled(bool(ws.get("window_state")))
        form.addRow(tr("Nom"), self.name)
        form.addRow(tr("Description"), self.desc)
        form.addRow(tr("Thème"), self.theme)
        form.addRow("", self.hide_others)
        form.addRow("", self.keep_state)
        lay.addLayout(form)
        lay.addWidget(W.muted(tr("Cochée = affichée, décochée = masquée, grisée = laissée telle quelle. "
                              "Les barres des extensions installées apparaissent aussi.")))
        row = QtWidgets.QHBoxLayout()
        inv = self.ctl.layout.inventory()
        self.docks = self._tri_list(inv["docks"], ws.get("panels_show", []), ws.get("panels_hide", []))
        self.tbs = self._tri_list(inv["toolbars"], ws.get("toolbars_show", []), ws.get("toolbars_hide", []))
        for label, lw in ((tr("Panneaux"), self.docks), (tr("Barres d'outils et extensions"), self.tbs)):
            box = QtWidgets.QGroupBox(label)
            QtWidgets.QVBoxLayout(box).addWidget(lw)
            row.addWidget(box)
        lay.addLayout(row, 1)
        fav = QtWidgets.QGroupBox(tr("Commandes favorites de l'espace (écran d'accueil)"))
        fl = QtWidgets.QHBoxLayout(fav)
        self.favs = QtWidgets.QListWidget()
        for ident in ws.get("favorites", []):
            it = QtWidgets.QListWidgetItem(W.item_label(self.ctl.registry, ident))
            it.setData(UR, ident)
            self.favs.addItem(it)
        self.picker = W.CommandPicker(self.ctl.registry)
        self.picker.activated.connect(self._add_fav)
        col = QtWidgets.QVBoxLayout()
        col.addWidget(W.button(tr("← Ajouter"), lambda: [self._add_fav(i) for i in self.picker.selected_ids()]))
        col.addWidget(W.button(tr("Retirer"), lambda: self.favs.takeItem(self.favs.currentRow())))
        col.addStretch(1)
        fl.addWidget(self.favs)
        fl.addLayout(col)
        fl.addWidget(self.picker)
        lay.addWidget(fav, 1)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                        | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _tri_list(self, items, show, hide):
        lw = QtWidgets.QListWidget()
        known = set()
        for name, label, _vis in sorted(items, key=lambda x: x[1].lower()):
            known.add(name)
            self._tri_item(lw, name, label, show, hide)
        for name in list(show) + list(hide):     # éléments absents de cette installation
            if name not in known:
                known.add(name)
                self._tri_item(lw, name, name + tr("  (absent ici)"), show, hide)
        return lw

    def _tri_item(self, lw, name, label, show, hide):
        it = QtWidgets.QListWidgetItem(label)
        it.setData(UR, name)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsUserTristate)
        st = Qt.CheckState.Checked if name in show else (
            Qt.CheckState.Unchecked if name in hide else Qt.CheckState.PartiallyChecked)
        it.setCheckState(st)
        lw.addItem(it)

    def _add_fav(self, ident):
        it = QtWidgets.QListWidgetItem(W.item_label(self.ctl.registry, ident))
        it.setData(UR, ident)
        self.favs.addItem(it)

    def _collect(self, lw):
        show, hide = [], []
        for i in range(lw.count()):
            it = lw.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                show.append(it.data(UR))
            elif it.checkState() == Qt.CheckState.Unchecked:
                hide.append(it.data(UR))
        return show, hide

    def result_workspace(self):
        ws = self.ws
        ws["name"] = self.name.text().strip() or ws["name"]
        ws["description"] = self.desc.text().strip()
        ws["theme"] = self.theme.currentData()
        ws["hide_others"] = self.hide_others.isChecked()
        ws["panels_show"], ws["panels_hide"] = self._collect(self.docks)
        ws["toolbars_show"], ws["toolbars_hide"] = self._collect(self.tbs)
        ws["favorites"] = [self.favs.item(i).data(UR) for i in range(self.favs.count())]
        if not self.keep_state.isChecked():
            ws["window_state"] = ""
        ws.pop("modified", None)
        return ws


# ============================================================ Barres d'outils
class DropList(QtWidgets.QListWidget):
    """Liste qui accepte les commandes glissées depuis le sélecteur et se réordonne."""
    dropped = QtCore.pyqtSignal(list, int)
    reordered = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)

    def dragEnterEvent(self, ev):
        ev.acceptProposedAction() if ev.source() is not None else ev.ignore()

    def dragMoveEvent(self, ev):
        ev.acceptProposedAction() if ev.source() is not None else ev.ignore()

    def dropEvent(self, ev):
        src = ev.source()
        if src is self:
            super().dropEvent(ev)
            self.reordered.emit()
            return
        if isinstance(src, QtWidgets.QListWidget):
            ids = [it.data(UR) for it in src.selectedItems()]
            pos = ev.position().toPoint() if hasattr(ev, "position") else ev.pos()
            target = self.itemAt(pos)
            row = self.row(target) if target else self.count()
            self.dropped.emit(ids, row)
            ev.acceptProposedAction()


class ToolbarsPage(W.Page):
    section = "toolbars"

    def __init__(self, studio):
        super().__init__(studio, tr("Barres d'outils personnalisées"),
                         tr("Créez vos barres avec les commandes de QGIS, des extensions et des traitements. "
                         "Glissez des commandes depuis la liste de droite, regroupez-les en menus, "
                         "donnez-leur vos propres icônes."))
        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel(tr("Portée")))
        self.scope = QtWidgets.QComboBox()
        self.scope.currentIndexChanged.connect(self._fill_bars)
        top.addWidget(self.scope, 1)
        self.body.addLayout(top)
        main = QtWidgets.QHBoxLayout()
        # colonne barres
        c1 = QtWidgets.QVBoxLayout()
        c1.addWidget(QtWidgets.QLabel(tr("Barres")))
        self.bars = QtWidgets.QListWidget()
        self.bars.setMaximumWidth(220)
        self.bars.currentRowChanged.connect(self._fill_items)
        c1.addWidget(self.bars, 1)
        for text, slot in ((tr("Nouvelle…"), self._new_bar), (tr("Renommer…"), self._rename_bar),
                           (tr("Dupliquer"), self._dup_bar), (tr("Supprimer"), self._del_bar)):
            c1.addWidget(W.button(text, slot))
        props = QtWidgets.QFormLayout()
        self.visible = QtWidgets.QCheckBox(tr("Visible"))
        self.area = QtWidgets.QComboBox()
        for k, lab in (("top", tr("En haut")), ("bottom", tr("En bas")), ("left", tr("À gauche")), ("right", tr("À droite"))):
            self.area.addItem(lab, k)
        self.style = QtWidgets.QComboBox()
        for k, lab in (("icon", tr("Icônes")), ("icon_text", tr("Icône + texte")), ("icon_under", tr("Texte sous l'icône")),
                       ("text", tr("Texte seul"))):
            self.style.addItem(lab, k)
        self.isize = QtWidgets.QComboBox()
        for v in (0, 16, 20, 24, 32, 40):
            self.isize.addItem(tr("taille QGIS") if not v else "%d px" % v, v)
        props.addRow(self.visible)
        props.addRow(tr("Position"), self.area)
        props.addRow(tr("Style"), self.style)
        props.addRow(tr("Icônes"), self.isize)
        c1.addLayout(props)
        self.visible.toggled.connect(lambda v: self._set_prop("visible", v))
        self.area.currentIndexChanged.connect(lambda _: self._set_prop("area", self.area.currentData()))
        self.style.currentIndexChanged.connect(lambda _: self._set_prop("style", self.style.currentData()))
        self.isize.currentIndexChanged.connect(lambda _: self._set_prop("icon_size", self.isize.currentData()))
        main.addLayout(c1)
        # colonne contenu
        c2 = QtWidgets.QVBoxLayout()
        c2.addWidget(QtWidgets.QLabel(tr("Contenu (glisser pour réordonner)")))
        self.items = DropList()
        self.items.setIconSize(QtCore.QSize(18, 18))
        self.items.dropped.connect(self._insert)
        self.items.reordered.connect(self._reordered)
        c2.addWidget(self.items, 1)
        g = QtWidgets.QGridLayout()
        for i, (text, slot) in enumerate((
                (tr("Séparateur"), lambda: self._insert(["|"], self._row_after())),
                (tr("Grouper la sélection…"), self._group), (tr("Dégrouper"), self._ungroup),
                (tr("Icône personnalisée…"), self._set_icon), (tr("Libellé…"), self._set_label),
                (tr("Icône d'origine"), self._reset_icon), (tr("Monter"), lambda: self._move(-1)),
                (tr("Descendre"), lambda: self._move(1)), (tr("Retirer"), self._remove))):
            g.addWidget(W.button(text, slot), i // 3, i % 3)
        c2.addLayout(g)
        main.addLayout(c2, 2)
        # colonne bibliothèque
        c3 = QtWidgets.QVBoxLayout()
        c3.addWidget(QtWidgets.QLabel(tr("Bibliothèque d'outils")))
        self.picker = W.CommandPicker(self.ctl.registry)
        self.picker.activated.connect(lambda i: self._insert([i], self._row_after()))
        c3.addWidget(self.picker, 1)
        c3.addWidget(W.button(tr("← Ajouter la sélection"), lambda: self._insert(self.picker.selected_ids(), self._row_after())))
        main.addLayout(c3, 2)
        self.body.addLayout(main, 1)
        self.missing = W.muted("")
        self.body.addWidget(self.missing)
        self.refresh()

    # -- portée : profil ou espace actif
    def refresh(self):
        self.scope.blockSignals(True)
        cur = self.scope.currentData()
        self.scope.clear()
        self.scope.addItem(tr("Profil (barres toujours présentes)"), "")
        wid = self.ctl.doc["workspace"].get("active")
        if wid:
            ws = self.ctl.workspaces.get(wid)
            if ws:
                self.scope.addItem(tr("Espace actif : ") + ws["name"], wid)
        self.scope.setCurrentIndex(max(0, self.scope.findData(cur)))
        self.scope.blockSignals(False)
        self._fill_bars()

    def _defs(self):
        wid = self.scope.currentData()
        if wid:
            ws = self.ctl.workspaces.get(wid) or {}
            return copy.deepcopy(ws.get("custom_toolbars", []))
        return copy.deepcopy(self.ctl.doc["toolbars"].get("custom", []))

    def _save_defs(self, defs):
        wid = self.scope.currentData()
        if wid:
            ws = self.ctl.workspaces.get(wid)
            ws["custom_toolbars"] = defs
            ws.pop("modified", None)
            self.ctl.workspaces.save(ws, ident=wid)
            self.ctl.apply_all(("toolbars",))
        else:
            self.ctl.update(lambda d: d["toolbars"].__setitem__("custom", defs), ("toolbars",))
        miss = []
        for d in defs:
            miss += [i for i in _flat_ids(d.get("items", [])) if self.ctl.registry.get(i) is None]
        self.missing.setText(tr("Commandes introuvables (extension désactivée ?) : ") + ", ".join(miss) if miss else "")

    def _fill_bars(self, *_):
        row = max(0, self.bars.currentRow())
        self.bars.blockSignals(True)
        self.bars.clear()
        for d in self._defs():
            self.bars.addItem(d.get("name") or d.get("id"))
        self.bars.blockSignals(False)
        if self.bars.count():
            self.bars.setCurrentRow(min(row, self.bars.count() - 1))
        self._fill_items()

    def _bar(self):
        i = self.bars.currentRow()
        defs = self._defs()
        return (defs, i) if 0 <= i < len(defs) else (defs, -1)

    def _fill_items(self, *_):
        defs, i = self._bar()
        self.items.clear()
        for w in (self.visible, self.area, self.style, self.isize):
            w.blockSignals(True)
        if i >= 0:
            d = defs[i]
            for item in d.get("items", []):
                self.items.addItem(self._make_item(item))
            self.visible.setChecked(d.get("visible", True))
            self.area.setCurrentIndex(max(0, self.area.findData(d.get("area", "top"))))
            self.style.setCurrentIndex(max(0, self.style.findData(d.get("style", "icon"))))
            self.isize.setCurrentIndex(max(0, self.isize.findData(d.get("icon_size", 0))))
        for w in (self.visible, self.area, self.style, self.isize):
            w.blockSignals(False)

    def _make_item(self, item):
        reg = self.ctl.registry
        if isinstance(item, dict) and "group" in item:
            it = QtWidgets.QListWidgetItem(tr("▾ %s  (%d commandes)") % (item["group"], len(item.get("items", []))))
            if item.get("icon"):
                it.setIcon(QtGui.QIcon(item["icon"]))
        else:
            ident = item if isinstance(item, str) else item.get("action")
            cmd = reg.commands.get(ident)
            label = item.get("label") if isinstance(item, dict) and item.get("label") else W.item_label(reg, ident)
            it = QtWidgets.QListWidgetItem(label)
            if isinstance(item, dict) and item.get("icon"):
                it.setIcon(QtGui.QIcon(item["icon"]))
            elif cmd:
                it.setIcon(cmd.icon())
        it.setData(UR, json.dumps(item))
        return it

    def _current_items(self):
        return [json.loads(self.items.item(i).data(UR)) for i in range(self.items.count())]

    def _store_items(self, items):
        defs, i = self._bar()
        if i < 0:
            return
        defs[i]["items"] = items
        self._save_defs(defs)
        self._fill_items()

    def _row_after(self):
        r = self.items.currentRow()
        return r + 1 if r >= 0 else self.items.count()

    def _insert(self, ids, row):
        defs, i = self._bar()
        if i < 0:
            self._new_bar()
            defs, i = self._bar()
            if i < 0:
                return
        items = self._current_items()
        items[row:row] = [x for x in ids if x]
        self._store_items(items)
        self.items.setCurrentRow(min(row + len(ids) - 1, self.items.count() - 1))

    def _reordered(self):
        self._store_items(self._current_items())

    def _selected_rows(self):
        return sorted(self.items.row(it) for it in self.items.selectedItems())

    def _group(self):
        rows = self._selected_rows()
        if not rows:
            return
        name = W.ask_text(self, tr("Groupe d'outils"), tr("Nom du groupe (bouton avec menu)"))
        if not name:
            return
        items = self._current_items()
        sub = [items[r] for r in rows if not (isinstance(items[r], dict) and "group" in items[r])]
        for r in reversed(rows):
            items.pop(r)
        items.insert(rows[0], {"group": name, "icon": "", "items": sub})
        self._store_items(items)

    def _ungroup(self):
        r = self.items.currentRow()
        items = self._current_items()
        if 0 <= r < len(items) and isinstance(items[r], dict) and "group" in items[r]:
            g = items.pop(r)
            items[r:r] = g.get("items", [])
            self._store_items(items)

    def _pick_icon(self):
        lib = self.ctl.branding.library()
        dlg = IconChooser(self, lib)
        if exec_dialog(dlg) and dlg.path:
            path = dlg.path
            if path not in lib:
                path = self.ctl.branding.import_icon(path)
            return path
        return None

    def _set_icon(self):
        r = self.items.currentRow()
        items = self._current_items()
        if not (0 <= r < len(items)) or items[r] == "|":
            return
        path = self._pick_icon()
        if not path:
            return
        it = items[r]
        if isinstance(it, str):
            it = {"action": it}
        it["icon"] = path
        items[r] = it
        self._store_items(items)

    def _set_label(self):
        r = self.items.currentRow()
        items = self._current_items()
        if not (0 <= r < len(items)) or items[r] == "|":
            return
        it = items[r]
        if isinstance(it, dict) and "group" in it:
            name = W.ask_text(self, tr("Groupe"), tr("Nom du groupe"), it["group"])
            if name:
                it["group"] = name
        else:
            it = {"action": it} if isinstance(it, str) else it
            label = W.ask_text(self, tr("Libellé"), tr("Libellé affiché (vide = libellé d'origine)"), it.get("label", ""))
            it["label"] = label or ""
        items[r] = it
        self._store_items(items)

    def _reset_icon(self):
        r = self.items.currentRow()
        items = self._current_items()
        if 0 <= r < len(items) and isinstance(items[r], dict):
            items[r].pop("icon", None)
            if "action" in items[r] and not items[r].get("label"):
                items[r] = items[r]["action"]
            self._store_items(items)

    def _move(self, step):
        r = self.items.currentRow()
        items = self._current_items()
        j = r + step
        if 0 <= r < len(items) and 0 <= j < len(items):
            items[r], items[j] = items[j], items[r]
            self._store_items(items)
            self.items.setCurrentRow(j)

    def _remove(self):
        rows = self._selected_rows()
        items = self._current_items()
        for r in reversed(rows):
            items.pop(r)
        self._store_items(items)

    def _set_prop(self, key, value):
        defs, i = self._bar()
        if i >= 0:
            defs[i][key] = value
            self._save_defs(defs)

    def _new_bar(self):
        name = W.ask_text(self, tr("Nouvelle barre"), tr("Nom de la barre d'outils"))
        if not name:
            return
        defs = self._defs()
        ids = {d.get("id") for d in defs}
        base = C.slugify(name, "barre")
        ident, n = base, 2
        while ident in ids:
            ident, n = "%s_%d" % (base, n), n + 1
        defs.append({"id": ident, "name": name, "visible": True, "area": "top", "style": "icon",
                     "icon_size": 0, "items": []})
        self._save_defs(defs)
        self._fill_bars()
        self.bars.setCurrentRow(len(defs) - 1)

    def _rename_bar(self):
        defs, i = self._bar()
        if i >= 0:
            name = W.ask_text(self, tr("Renommer"), tr("Nom de la barre"), defs[i]["name"])
            if name:
                defs[i]["name"] = name
                self._save_defs(defs)
                self._fill_bars()

    def _dup_bar(self):
        defs, i = self._bar()
        if i >= 0:
            d = copy.deepcopy(defs[i])
            d["name"] += tr(" (copie)")
            d["id"] += "_copie"
            defs.append(d)
            self._save_defs(defs)
            self._fill_bars()

    def _del_bar(self):
        defs, i = self._bar()
        if i >= 0 and W.confirm(self, tr("Supprimer"), tr("Supprimer la barre « %s » ?") % defs[i]["name"]):
            defs.pop(i)
            self._save_defs(defs)
            self._fill_bars()


def _flat_ids(items):
    for it in items:
        if it == "|":
            continue
        if isinstance(it, str):
            yield it
        elif "group" in it:
            for x in _flat_ids(it.get("items", [])):
                yield x
        elif it.get("action"):
            yield it["action"]


class IconChooser(QtWidgets.QDialog):
    def __init__(self, parent, library):
        super().__init__(parent)
        self.setWindowTitle(tr("Choisir une icône"))
        self.resize(520, 420)
        self.path = None
        lay = QtWidgets.QVBoxLayout(self)
        self.list = QtWidgets.QListWidget()
        self.list.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        self.list.setIconSize(QtCore.QSize(32, 32))
        self.list.setGridSize(QtCore.QSize(80, 66))
        self.list.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
        import os
        for p in library:
            it = QtWidgets.QListWidgetItem(QtGui.QIcon(p), os.path.basename(p))
            it.setData(UR, p)
            self.list.addItem(it)
        self.list.itemDoubleClicked.connect(lambda it: self._done(it.data(UR)))
        lay.addWidget(self.list, 1)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(W.button(tr("Depuis un fichier…"), self._file))
        row.addStretch(1)
        row.addWidget(W.button(tr("Choisir"), lambda: self.list.currentItem() and self._done(self.list.currentItem().data(UR)), primary=True))
        row.addWidget(W.button(tr("Annuler"), self.reject))
        lay.addLayout(row)

    def _file(self):
        p, _ = QtWidgets.QFileDialog.getOpenFileName(self, tr("Icône"), "", tr("Images (*.svg *.png *.jpg *.jpeg *.ico *.bmp *.gif *.webp)"))
        if p:
            self._done(p)

    def _done(self, p):
        self.path = p
        self.accept()


# ============================================================ Raccourcis
class ShortcutsPage(W.Page):
    section = "shortcuts"

    def __init__(self, studio):
        super().__init__(studio, tr("Raccourcis clavier"),
                         tr("Attribuez vos raccourcis aux commandes de QGIS et des extensions. Ils sont posés "
                         "par le plugin et disparaissent s'il est désactivé ; les réglages de QGIS ne changent pas."))
        top = QtWidgets.QHBoxLayout()
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText(tr("Filtrer les commandes…"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.fill)
        self.only_custom = QtWidgets.QCheckBox(tr("Seulement mes raccourcis"))
        self.only_custom.toggled.connect(self.fill)
        self.scope = QtWidgets.QComboBox()
        self.scope.currentIndexChanged.connect(self.fill)
        top.addWidget(self.search, 1)
        top.addWidget(self.only_custom)
        top.addWidget(QtWidgets.QLabel(tr("Portée")))
        top.addWidget(self.scope)
        self.body.addLayout(top)
        self.table = QtWidgets.QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([tr("Commande"), tr("Emplacement"), tr("Raccourci QGIS"), tr("Mon raccourci")])
        self.table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setMinimumHeight(360)
        self.table.currentCellChanged.connect(lambda *a: self._select())
        self.body.addWidget(self.table, 1)
        row = QtWidgets.QHBoxLayout()
        self.cmd_label = QtWidgets.QLabel(tr("Sélectionnez une commande"))
        self.editor = QtWidgets.QKeySequenceEdit()
        row.addWidget(self.cmd_label, 1)
        row.addWidget(self.editor)
        row.addWidget(W.button(tr("Attribuer"), self._assign, primary=True))
        row.addWidget(W.button(tr("Retirer mon raccourci"), self._clear))
        row.addWidget(W.button(tr("Désactiver le raccourci QGIS"), self._disable))
        self.body.addLayout(row)
        self.conflicts = W.muted("")
        self.body.addWidget(self.conflicts)
        row2 = QtWidgets.QHBoxLayout()
        row2.addWidget(W.button(tr("Exporter la liste (CSV)…"), self._export_csv))
        row2.addStretch(1)
        self.body.addLayout(row2)
        self.refresh()

    def refresh(self):
        cur = self.scope.currentData()
        self.scope.blockSignals(True)
        self.scope.clear()
        self.scope.addItem(tr("Profil"), "")
        wid = self.ctl.doc["workspace"].get("active")
        ws = self.ctl.workspaces.get(wid) if wid else None
        if ws:
            self.scope.addItem(tr("Espace : ") + ws["name"], wid)
        self.scope.setCurrentIndex(max(0, self.scope.findData(cur)))
        self.scope.blockSignals(False)
        self.fill()

    def _mapping(self):
        wid = self.scope.currentData()
        if wid:
            return dict((self.ctl.workspaces.get(wid) or {}).get("shortcuts", {}))
        return dict(self.ctl.doc.get("shortcuts", {}))

    def _save(self, mapping):
        wid = self.scope.currentData()
        if wid:
            ws = self.ctl.workspaces.get(wid)
            ws["shortcuts"] = mapping
            ws.pop("modified", None)
            self.ctl.workspaces.save(ws, ident=wid)
            self.ctl.apply_all(("shortcuts",))
        else:
            self.ctl.update(lambda d: d.__setitem__("shortcuts", mapping), ("shortcuts",))
        self.fill()

    def fill(self, *_):
        mapping = self._mapping()
        originals = {id(a): s for a, s in self.ctl.shortcuts.originals.values()}
        rows = []
        for cmd in self.ctl.registry.search(self.search.text(), limit=5000):
            if cmd.action is None:
                continue
            mine = mapping.get(cmd.id)
            if self.only_custom.isChecked() and cmd.id not in mapping:
                continue
            orig = originals.get(id(cmd.action))
            qgis = key_sequence_text(orig) if orig is not None else cmd.shortcut()
            rows.append((cmd, qgis, mine))
        self.table.setRowCount(len(rows))
        for r, (cmd, qgis, mine) in enumerate(rows):
            for c, text in enumerate((cmd.text, cmd.path, qgis, "" if mine is None else (mine or tr("(désactivé)")))):
                it = QtWidgets.QTableWidgetItem(text)
                if c == 0:
                    it.setIcon(cmd.icon())
                    it.setData(UR, cmd.id)
                self.table.setItem(r, c, it)
        conf = self.ctl.shortcuts.conflicts(self.ctl.doc.get("shortcuts", {}))
        if conf:
            lines = ["%s : %s" % (s, ", ".join(W.item_label(self.ctl.registry, i) for i in ids))
                     for s, ids in list(conf.items())[:8]]
            self.conflicts.setText(tr("Raccourcis en conflit (le plus récent l'emporte, résultat imprévisible) :\n")
                                   + "\n".join(lines))
        else:
            self.conflicts.setText(tr("Aucun conflit de raccourci."))

    def _current_id(self):
        r = self.table.currentRow()
        it = self.table.item(r, 0) if r >= 0 else None
        return it.data(UR) if it else None

    def _select(self):
        ident = self._current_id()
        cmd = self.ctl.registry.commands.get(ident) if ident else None
        self.cmd_label.setText("%s  —  %s" % (cmd.text, cmd.path) if cmd else tr("Sélectionnez une commande"))
        self.editor.setKeySequence(QtGui.QKeySequence(self._mapping().get(ident) or ""))

    def _assign(self):
        ident = self._current_id()
        if not ident:
            return
        seq = portable(key_sequence_text(self.editor.keySequence()))
        if not seq:
            return
        mapping = self._mapping()
        mapping[ident] = seq
        self._save(mapping)

    def _clear(self):
        ident = self._current_id()
        mapping = self._mapping()
        if ident in mapping:
            mapping.pop(ident)
            self._save(mapping)

    def _disable(self):
        ident = self._current_id()
        if ident:
            mapping = self._mapping()
            mapping[ident] = ""
            self._save(mapping)

    def _export_csv(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, tr("Exporter"), "raccourcis.csv", tr("CSV (*.csv)"))
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow([tr("Commande"), tr("Emplacement"), tr("Identifiant"), tr("Raccourci QGIS"), tr("Mon raccourci")])
            for r in range(self.table.rowCount()):
                w.writerow([self.table.item(r, 0).text(), self.table.item(r, 1).text(),
                            self.table.item(r, 0).data(UR), self.table.item(r, 2).text(),
                            self.table.item(r, 3).text()])
