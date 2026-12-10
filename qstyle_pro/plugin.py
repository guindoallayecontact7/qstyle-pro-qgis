# -*- coding: utf-8 -*-
"""Point d'entrée QGIS d'QStyle Pro."""
import os

from .core.compat import QAction, QtCore, QtGui, QtWidgets, is_alive
from .core import log
from .core.config import Storage
from .core.controller import Controller
from .ui import widgets as W
from .core.i18n import tr

GUARD = "qstyle_pro_active"


def data_root():
    """Dossier des données : <profil QGIS>/qstyle_pro (jamais dans le dossier du plugin,
    qui est remplacé à chaque mise à jour)."""
    try:
        from qgis.core import QgsApplication
        base = QgsApplication.qgisSettingsDirPath()
    except Exception:
        base = ""
    if not base:
        import tempfile
        base = tempfile.gettempdir()
    root = os.path.join(base, "qstyle_pro")
    legacy = os.path.join(base, "experience_pro")   # nom de la version 0.1.0 non publiée
    if not os.path.exists(root) and os.path.isdir(legacy):
        import shutil
        try:
            shutil.copytree(legacy, root)   # copie : l'ancien dossier reste intact
        except OSError:
            os.makedirs(root, exist_ok=True)
    return root


class QStylePro:
    def __init__(self, iface):
        self.iface = iface
        self.ctl = None
        self.menu = None
        self.toolbar = None
        self.actions = []
        self.studio = None
        self.palette = None
        self.dashboard = None
        self.palette_action = None
        self.welcome = None
        self._ready_done = False
        self.active = False
        self._os_dark = None
        self._os_timer = None

    # ------------------------------------------------------------------ cycle
    def initGui(self):
        app = QtWidgets.QApplication.instance()
        if app.property(GUARD):
            return
        root = data_root()
        log.setup(root)
        L = log.get()
        try:
            storage = Storage(root)
            self.ctl = Controller(self.iface, storage)
        except Exception as exc:
            L.exception("Initialisation impossible")
            self.iface.messageBar().pushCritical("QStyle Pro", tr("Initialisation impossible : %s") % exc)
            return
        app.setProperty(GUARD, True)
        self.active = True
        self._build_menu()
        win = self.iface.mainWindow()
        mid_session = win.isVisible()
        self.ctl.load_active()
        # le thème tout de suite (évite le flash), la disposition une fois QGIS prêt,
        # car QGIS restaure sa propre disposition après le chargement des extensions
        if self.ctl.begin_boot():
            try:
                self.ctl.theme_engine.apply(self.ctl.resolve_tokens(), self.ctl.doc["typography"])
            except Exception:
                L.exception("Thème au démarrage")
        if mid_session:
            QtCore.QTimer.singleShot(200, self.on_ready)
        else:
            self.iface.initializationCompleted.connect(self.on_ready)
        L.info("QStyle Pro chargé (données : %s)", root)

    def on_ready(self):
        if self._ready_done or not self.active:
            return
        self._ready_done = True
        started = self.ctl.start()
        if not started:
            self.iface.messageBar().pushWarning(
                "QStyle Pro",
                tr("Le démarrage précédent s'est interrompu pendant l'application de votre configuration : "
                "elle n'a pas été appliquée cette fois. Ouvrez le centre de configuration pour vérifier."))
        elif self.ctl.last_report:
            for line in self.ctl.last_report:
                log.get().info(line)
        self.update_hotkey()
        self._watch_system_theme()
        # les traitements s'indexent après coup (plus lent)
        QtCore.QTimer.singleShot(1500, lambda: self.ctl and self.ctl.registry.refresh(with_processing=True))
        if started and not self.ctl.doc["startup"].get("welcome_done", False):
            QtCore.QTimer.singleShot(400, self.show_welcome)
        elif started and self.ctl.doc["startup"].get("show_dashboard", True):
            QtCore.QTimer.singleShot(400, self.show_dashboard)

    # ------------------------------------------------------------------ mode auto
    def _watch_system_theme(self):
        from .engine import os_theme
        self._os_dark = os_theme.system_is_dark()
        os_theme.connect_change(self._system_theme_tick)
        # Qt 5 n'a pas de signal : on relit le réglage toutes les 20 s (lecture seule)
        self._os_timer = QtCore.QTimer(self.iface.mainWindow())
        self._os_timer.setInterval(20000)
        self._os_timer.timeout.connect(self._system_theme_tick)
        self._os_timer.start()

    def _system_theme_tick(self):
        if not self.active or self.ctl is None:
            return
        dark = self.ctl.system_dark()
        if dark != self._os_dark:
            self._os_dark = dark
            self.ctl.system_changed()

    def unload(self):
        if not self.active:
            return
        try:
            self.iface.initializationCompleted.disconnect(self.on_ready)
        except (TypeError, RuntimeError):
            pass
        if self._os_timer is not None:
            self._os_timer.stop()
            self._os_timer.deleteLater()
            self._os_timer = None
        for dlg in (self.studio, self.palette, self.dashboard, self.welcome):
            if dlg is not None and is_alive(dlg):
                dlg.close()
                dlg.deleteLater()
        self.studio = self.palette = self.dashboard = self.welcome = None
        if self.ctl is not None:
            self.ctl.save_now()
            self.ctl.restore_all()
        win = self.iface.mainWindow()
        for a in self.actions:
            try:
                win.removeAction(a)
                self.iface.removePluginMenu("&QStyle Pro", a)
            except (RuntimeError, TypeError):
                pass
        if self.toolbar is not None and is_alive(self.toolbar):
            win.removeToolBar(self.toolbar)
            self.toolbar.deleteLater()
        self.actions = []
        QtWidgets.QApplication.instance().setProperty(GUARD, None)
        self.active = False
        log.get().info("QStyle Pro déchargé : interface QGIS d'origine restaurée.")
        log.shutdown()

    # ------------------------------------------------------------------ menu
    def _act(self, text, icon_name, slot, tip=""):
        a = QAction(W.icon(icon_name), text, self.iface.mainWindow())
        a.setObjectName("xp_action_" + icon_name)
        a.triggered.connect(slot)
        if tip:
            a.setToolTip(tip)
            a.setStatusTip(tip)
        self.iface.addPluginToMenu("&QStyle Pro", a)
        self.actions.append(a)
        return a

    def _build_menu(self):
        self.a_studio = self._act(tr("Centre de configuration…"), "logo", self.open_studio,
                                  tr("Thèmes, espaces de travail, barres d'outils, raccourcis, profils"))
        self.palette_action = self._act(tr("Centre de commandes"), "search", self.show_palette,
                                        tr("Rechercher et lancer une commande"))
        self.iface.mainWindow().addAction(self.palette_action)   # raccourci actif même menu masqué
        self._act(tr("Tableau de bord de démarrage"), "rocket", self.show_dashboard)
        self.a_toggle = self._act(tr("Basculer clair / sombre"), "theme", self.toggle_dark,
                                  tr("Passe du thème clair au thème sombre préféré, et inversement"))
        self._act(tr("Assistant de bienvenue…"), "magic", self.show_welcome)
        self._act(tr("Coller un code de partage…"), "share", self.paste_code,
                  tr("Importer un thème ou un espace de travail reçu sous forme de code"))
        self._act(tr("Espace de travail suivant"), "workspace", self.next_workspace)
        self._act(tr("Revenir à QGIS d'origine (session)"), "undo", self.original_session,
                  tr("Retire toute personnalisation jusqu'au prochain redémarrage ou réapplication"))
        self.toolbar = self.iface.addToolBar("QStyle Pro")
        self.toolbar.setObjectName("xp_main_toolbar")
        self.toolbar.addAction(self.a_studio)
        self.toolbar.addAction(self.palette_action)
        self.theme_button = QtWidgets.QToolButton()
        self.theme_button.setObjectName("xp_theme_button")
        self.theme_button.setDefaultAction(self.a_toggle)
        self.theme_button.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.theme_menu = QtWidgets.QMenu(self.theme_button)
        self.theme_menu.setObjectName("xp_theme_menu")
        self.theme_menu.aboutToShow.connect(self._fill_theme_menu)
        self.theme_button.setMenu(self.theme_menu)
        self.toolbar.addWidget(self.theme_button)
        self.ws_button = QtWidgets.QToolButton()
        self.ws_button.setObjectName("xp_ws_button")
        self.ws_button.setIcon(W.icon("workspace"))
        self.ws_button.setToolTip(tr("Espace de travail"))
        self.ws_button.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.ws_menu = QtWidgets.QMenu(self.ws_button)
        self.ws_menu.setObjectName("xp_ws_menu")
        self.ws_menu.aboutToShow.connect(self._fill_ws_menu)
        self.ws_button.setMenu(self.ws_menu)
        self.toolbar.addWidget(self.ws_button)

    def _fill_ws_menu(self):
        self.ws_menu.clear()
        active = self.ctl.doc["workspace"].get("active")
        none = self.ws_menu.addAction(tr("(aucun espace)"))
        none.setCheckable(True)
        none.setChecked(not active)
        none.triggered.connect(lambda: self.ctl.set_workspace(""))
        self.ws_menu.addSeparator()
        for wid in self.ctl.workspaces.ids():
            ws = self.ctl.workspaces.get(wid)
            if not ws:
                continue
            a = self.ws_menu.addAction(W.icon("ws_" + ws.get("icon", "star")), ws["name"])
            a.setCheckable(True)
            a.setChecked(wid == active)
            a.triggered.connect(lambda _=False, w=wid: self.ctl.set_workspace(w))
        self.ws_menu.addSeparator()
        self.ws_menu.addAction(tr("Gérer les espaces…")).triggered.connect(lambda: self.open_studio("workspaces"))

    def _fill_theme_menu(self):
        m = self.theme_menu
        m.clear()
        th = self.ctl.doc["theme"]
        cur = th.get("active")
        auto = m.addAction(W.icon("theme"), tr("Automatique (suit Windows)"))
        auto.setCheckable(True)
        auto.setChecked(cur == "auto")
        auto.triggered.connect(lambda: self.ctl.set_theme("auto"))
        m.addSeparator()
        for ident in self.ctl.themes.ids():
            t = self.ctl.themes.get(ident)
            if not t or t.get("native"):
                continue
            a = m.addAction(QtGui.QIcon(W.theme_swatch(t, 28, 18)), t["name"])
            a.setCheckable(True)
            a.setChecked(ident == cur)
            a.triggered.connect(lambda _=False, i=ident: self.ctl.set_theme(i))
        m.addSeparator()
        m.addAction(W.icon("share"), tr("Coller un code de partage…")).triggered.connect(self.paste_code)
        m.addAction(W.icon("palette"), tr("Créer ou modifier un thème…")).triggered.connect(
            lambda: self.open_studio("themes"))
        m.addSeparator()
        m.addAction(W.icon("undo"), tr("Revenir à QGIS d'origine (session)")).triggered.connect(self.original_session)

    def toggle_dark(self):
        if not self.active:
            return
        self.ctl.toggle_dark()

    def paste_code(self):
        if not self.active:
            return
        from .core import sharecode as SC
        text = W.ask_code(self.iface.mainWindow(), tr("Coller un code de partage"))
        if not text:
            return
        try:
            kind = SC.detect(text)
            if kind == "theme":
                ident, _w = self.ctl.themes.import_code(text)
                self.ctl.set_theme(ident)
                name = self.ctl.themes.get(ident)["name"]
            elif kind == "workspace":
                ident = self.ctl.workspaces.import_code(text)
                self.ctl.set_workspace(ident)
                name = self.ctl.workspaces.get(ident)["name"]
            else:
                raise ValueError(tr("Ce texte ne contient pas de code QStyle Pro."))
        except ValueError as exc:
            self.iface.messageBar().pushWarning("QStyle Pro", tr("Code non reconnu : %s") % exc)
            return
        self.iface.messageBar().pushSuccess("QStyle Pro", tr("Importé et appliqué : %s") % name)

    def show_welcome(self):
        if not self.active:
            return
        from .ui.welcome import WelcomeDialog
        if self.welcome is not None and is_alive(self.welcome):
            self.welcome.raise_()
            return
        self.welcome = WelcomeDialog(self, self.iface.mainWindow())
        self.welcome.show()

    def update_hotkey(self):
        if self.palette_action is not None and self.ctl is not None:
            seq = self.ctl.doc["command_center"].get("hotkey") or "Ctrl+Shift+P"
            self.palette_action.setShortcut(QtGui.QKeySequence(seq))
            self.palette_action.setShortcutContext(QtCore.Qt.ShortcutContext.ApplicationShortcut)

    # ------------------------------------------------------------------ fenêtres
    def open_studio(self, page=None):
        if not self.active:
            return
        if self.studio is None or not is_alive(self.studio):
            if not self.ctl.registry.commands:
                self.ctl.registry.refresh()
            from .ui.studio import StudioDialog
            self.studio = StudioDialog(self, self.iface.mainWindow())
            self.studio.finished.connect(self._studio_closed)
        if page:
            self.studio.goto(page)
        self.studio.show()
        self.studio.raise_()
        self.studio.activateWindow()

    def _studio_closed(self, *_):
        if self.studio is not None:
            self.studio.deleteLater()
        self.studio = None

    def show_palette(self):
        if not self.active:
            return
        if self.palette is None or not is_alive(self.palette):
            from .ui.palette import CommandPalette
            self.palette = CommandPalette(self, self.iface.mainWindow())
        self.palette.popup()

    def show_dashboard(self):
        if not self.active:
            return
        from .ui.dashboard import Dashboard
        if self.dashboard is not None and is_alive(self.dashboard):
            self.dashboard.close()
        self.dashboard = Dashboard(self, self.iface.mainWindow())
        self.dashboard.show()

    def next_workspace(self):
        ids = self.ctl.workspaces.ids()
        cur = self.ctl.doc["workspace"].get("active")
        nxt = ids[(ids.index(cur) + 1) % len(ids)] if cur in ids else ids[0]
        self.ctl.set_workspace(nxt)
        ws = self.ctl.workspaces.get(nxt)
        self.iface.messageBar().pushInfo(tr("Espace de travail"), ws["name"] if ws else nxt)

    def original_session(self):
        self.ctl.restore_all()
        self.iface.messageBar().pushInfo(
            "QStyle Pro", tr("QGIS d'origine affiché. Le centre de configuration ou un redémarrage "
            "réapplique votre profil."))
