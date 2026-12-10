# -*- coding: utf-8 -*-
"""Centre de configuration : navigation latérale + pages, barre d'actions commune
(profil, annuler/rétablir, avant/après, réinitialiser la section)."""
from ..core.compat import QAction, Qt, QtCore, QtGui, QtWidgets
from ..core import config as C
from ..core import log
from . import widgets as W
from .pages_appearance import BrandingPage, OverviewPage, ThemesPage, TypographyPage
from .pages_layout import InterfacePage, ShortcutsPage, ToolbarsPage, WorkspacesPage
from .pages_system import CommandCenterPage, JournalPage, ProfilesPage, StartupPage
from ..core.i18n import tr

NAV = [
    # (clé, libellé, icône, classe, groupe)
    ("overview", tr("Vue d'ensemble"), "home", OverviewPage, tr("Général")),
    ("themes", tr("Thèmes"), "palette", ThemesPage, tr("Apparence")),
    ("typography", tr("Typographie et affichage"), "type", TypographyPage, tr("Apparence")),
    ("branding", tr("Icônes et identité"), "brand", BrandingPage, tr("Apparence")),
    ("interface", tr("Concepteur d'interface"), "layout", InterfacePage, tr("Organisation")),
    ("workspaces", tr("Espaces de travail"), "workspace", WorkspacesPage, tr("Organisation")),
    ("toolbars", tr("Barres d'outils"), "toolbar", ToolbarsPage, tr("Organisation")),
    ("shortcuts", tr("Raccourcis clavier"), "keyboard", ShortcutsPage, tr("Organisation")),
    ("command_center", tr("Centre de commandes"), "search", CommandCenterPage, tr("Productivité")),
    ("startup", tr("Démarrage"), "rocket", StartupPage, tr("Productivité")),
    ("profiles", tr("Profils"), "user", ProfilesPage, tr("Système")),
    ("journal", tr("Journal et diagnostic"), "log", JournalPage, tr("Système")),
]


class StudioDialog(QtWidgets.QDialog):
    def __init__(self, plugin, parent=None):
        super().__init__(parent)
        self.plugin = plugin
        self.ctl = plugin.ctl
        self.setObjectName("xp_studio")
        self.setWindowTitle(tr("QStyle Pro – Centre de configuration"))
        self.setWindowIcon(W.icon("logo"))
        self.resize(1180, 780)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._header())
        split = QtWidgets.QHBoxLayout()
        split.setContentsMargins(0, 0, 0, 0)
        split.setSpacing(0)
        self.nav = QtWidgets.QTreeWidget()
        self.nav.setHeaderHidden(True)
        self.nav.setFixedWidth(250)
        self.nav.setIndentation(10)
        self.nav.setIconSize(QtCore.QSize(18, 18))
        self.nav.setRootIsDecorated(False)
        self.stack = QtWidgets.QStackedWidget()
        self.pages, self.items = {}, {}
        groups = {}
        for key, label, ic, cls, group in NAV:
            if group not in groups:
                g = QtWidgets.QTreeWidgetItem([group.upper()])
                g.setFlags(Qt.ItemFlag.ItemIsEnabled)
                f = g.font(0)
                f.setBold(True)
                f.setPointSizeF(max(7.0, f.pointSizeF() - 1))
                g.setFont(0, f)
                self.nav.addTopLevelItem(g)
                g.setExpanded(True)
                groups[group] = g
            it = QtWidgets.QTreeWidgetItem([label])
            it.setIcon(0, W.icon(ic))
            it.setData(0, Qt.ItemDataRole.UserRole, key)
            groups[group].addChild(it)
            self.items[key] = it
            try:
                page = cls(self)
            except Exception as exc:  # une page cassée ne doit pas bloquer les autres
                log.get("ui").exception("Page %s", key)
                page = W.Page(self, label, tr("Cette page n'a pas pu être chargée : %s") % exc)
            self.pages[key] = page
            self.stack.addWidget(page)
        self.nav.expandAll()
        self.nav.currentItemChanged.connect(self._nav_changed)
        split.addWidget(self.nav)
        split.addWidget(self.stack, 1)
        root.addLayout(split, 1)
        root.addWidget(self._footer())
        self.ctl.changed.connect(self._on_changed)
        self.ctl.error.connect(self._on_error)
        self.goto("overview")
        self._update_undo()

    # ---------------------------------------------------------------- en-tête
    def _header(self):
        bar = QtWidgets.QFrame()
        bar.setObjectName("xp_studio_header")
        lay = QtWidgets.QHBoxLayout(bar)
        lay.setContentsMargins(14, 8, 14, 8)
        logo = QtWidgets.QLabel()
        logo.setPixmap(W.icon("logo").pixmap(28, 28))
        lay.addWidget(logo)
        t = QtWidgets.QLabel("<b>QStyle Pro</b>")
        f = t.font()
        f.setPointSize(f.pointSize() + 3)
        t.setFont(f)
        lay.addWidget(t)
        lay.addSpacing(20)
        lay.addWidget(QtWidgets.QLabel(tr("Profil")))
        self.profile_combo = QtWidgets.QComboBox()
        self.profile_combo.setMinimumWidth(200)
        self.profile_combo.activated.connect(self._profile_chosen)
        lay.addWidget(self.profile_combo)
        lay.addWidget(QtWidgets.QLabel(tr("Espace")))
        self.ws_combo = QtWidgets.QComboBox()
        self.ws_combo.setMinimumWidth(220)
        self.ws_combo.activated.connect(self._ws_chosen)
        lay.addWidget(self.ws_combo)
        lay.addStretch(1)
        self.undo_btn = W.button(tr("Annuler||undo"), self._undo, icon_name="undo", tip=tr("Annuler la dernière modification (Ctrl+Z)"))
        self.redo_btn = W.button(tr("Rétablir"), self._redo, icon_name="redo", tip=tr("Rétablir (Ctrl+Y)"))
        self.compare_btn = W.button(tr("Avant / après"), tip=tr("Maintenir pour voir QGIS d'origine"))
        self.compare_btn.setCheckable(True)
        self.compare_btn.toggled.connect(self._compare)
        for b in (self.undo_btn, self.redo_btn, self.compare_btn):
            lay.addWidget(b)
        for seq, slot in (("Ctrl+Z", self._undo), ("Ctrl+Y", self._redo), ("Ctrl+Shift+Z", self._redo)):
            a = QAction(self)
            a.setShortcut(QtGui.QKeySequence(seq))
            a.triggered.connect(slot)
            self.addAction(a)
        self._fill_combos()
        return bar

    def _footer(self):
        bar = QtWidgets.QFrame()
        lay = QtWidgets.QHBoxLayout(bar)
        lay.setContentsMargins(14, 6, 14, 8)
        self.status = QtWidgets.QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status, 1)
        self.reset_btn = W.button(tr("Réinitialiser cette section"), self._reset_section)
        lay.addWidget(self.reset_btn)
        self.autosave = QtWidgets.QCheckBox(tr("Sauvegarde automatique"))
        self.autosave.setChecked(self.ctl.doc["options"].get("autosave", True))
        self.autosave.toggled.connect(
            lambda v: self.ctl.update(lambda d: d["options"].__setitem__("autosave", v), ("options",)))
        lay.addWidget(self.autosave)
        lay.addWidget(W.button(tr("Enregistrer"), self._save, icon_name="save"))
        lay.addWidget(W.button(tr("Fermer"), self.close, primary=True))
        return bar

    def _fill_combos(self):
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        active = self.ctl.profiles.active_id()
        for ident in self.ctl.profiles.ids():
            name = self.ctl.doc["profile"]["name"] if ident == active else ident
            try:
                name = C.read_json(self.ctl.storage.path("profiles", ident + ".json"))["profile"]["name"]
            except (OSError, ValueError, KeyError, TypeError) as exc:
                log.get("ui").debug("Nom du profil %s illisible : %s", ident, exc)
            self.profile_combo.addItem(name, ident)
        self.profile_combo.setCurrentIndex(max(0, self.profile_combo.findData(active)))
        self.profile_combo.blockSignals(False)
        self.ws_combo.blockSignals(True)
        self.ws_combo.clear()
        self.ws_combo.addItem(tr("(aucun espace)"), "")
        for ident in self.ctl.workspaces.ids():
            ws = self.ctl.workspaces.get(ident)
            if ws:
                self.ws_combo.addItem(W.icon("ws_" + ws.get("icon", "star")), ws["name"], ident)
        self.ws_combo.setCurrentIndex(max(0, self.ws_combo.findData(self.ctl.doc["workspace"].get("active", ""))))
        self.ws_combo.blockSignals(False)

    # ---------------------------------------------------------------- navigation
    def goto(self, key):
        it = self.items.get(key)
        if it is not None:
            self.nav.setCurrentItem(it)

    def _nav_changed(self, cur, _prev):
        key = cur.data(0, Qt.ItemDataRole.UserRole) if cur else None
        if not key:
            return
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        try:
            page.refresh()
        except Exception:
            log.get("ui").exception("Rafraîchissement %s", key)
        sec = getattr(page, "section", None)
        self.reset_btn.setEnabled(bool(sec))
        self.reset_btn.setToolTip(tr("Remet la section « %s » aux valeurs par défaut") % sec if sec else "")

    def refresh_all(self):
        self._fill_combos()
        cur = self.stack.currentWidget()
        if cur is not None:
            cur.refresh()
        self._update_undo()

    # ---------------------------------------------------------------- actions
    def _on_changed(self, sections):
        self._update_undo()
        self._fill_combos()
        rep = self.ctl.last_report
        self.status.setText(" ; ".join(rep) if rep else tr("Modifications appliquées."))

    def _on_error(self, msg):
        self.status.setText(msg)

    def _update_undo(self):
        self.undo_btn.setEnabled(bool(self.ctl.undo_stack))
        self.redo_btn.setEnabled(bool(self.ctl.redo_stack))

    def _undo(self):
        if self.ctl.undo():
            self.refresh_all()

    def _redo(self):
        if self.ctl.redo():
            self.refresh_all()

    def _compare(self, on):
        self.ctl.compare(on)
        self.compare_btn.setText(tr("Retour à ma configuration") if on else tr("Avant / après"))
        self.status.setText(tr("Affichage de QGIS d'origine (rien n'est perdu).") if on else "")

    def _reset_section(self):
        page = self.stack.currentWidget()
        sec = getattr(page, "section", None)
        if not sec:
            return
        if self.ctl.doc["options"].get("confirm_reset", True) and not W.confirm(
                self, tr("Réinitialiser"), tr("Remettre la section « %s » aux valeurs par défaut ? "
                "(« Annuler » permet de revenir en arrière)") % sec):
            return
        self.ctl.reset_section(sec)
        if sec == "workspace":
            self.ctl.apply_all(("layout", "toolbars", "shortcuts"))
        self.refresh_all()

    def _save(self):
        self.ctl.save_now()
        self.status.setText(tr("Profil enregistré."))

    def _profile_chosen(self, _i):
        ident = self.profile_combo.currentData()
        if ident and ident != self.ctl.profiles.active_id():
            self.ctl.switch_profile(ident)
            self.refresh_all()

    def _ws_chosen(self, _i):
        self.ctl.set_workspace(self.ws_combo.currentData())
        self.refresh_all()

    def closeEvent(self, ev):
        if self.compare_btn.isChecked():
            self.compare_btn.setChecked(False)
        self.ctl.save_now()
        try:
            self.ctl.changed.disconnect(self._on_changed)
            self.ctl.error.disconnect(self._on_error)
        except (TypeError, RuntimeError):
            pass
        super().closeEvent(ev)
