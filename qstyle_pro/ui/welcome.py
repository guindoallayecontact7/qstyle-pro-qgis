# -*- coding: utf-8 -*-
"""Assistant de premier lancement : apparence, métier, taille, sur un seul écran.

L'apparence et la taille s'appliquent en direct ; « Annuler » remet tout comme avant.
"""
import copy

from ..core.compat import Qt, QtCore, QtGui, QtWidgets
from ..core import i18n
from ..engine import themes as TH
from . import widgets as W
from ..core.i18n import tr

APPEARANCES = [
    # (identifiant de thème, libellé, icône si pas d'aperçu)
    ("pro_light", tr("Clair"), None),
    ("pro_dark", tr("Sombre"), None),
    ("auto", tr("Automatique (suit Windows)"), "theme"),
    ("qgis_native", tr("QGIS d'origine"), None),
]
SIZES = [("compact", tr("Compacte")), ("standard", tr("Normale")), ("confortable", tr("Confortable"))]
LANG_LABELS = [("auto", tr("Automatique (langue de QGIS)")), ("fr", "Français"), ("en", "English")]


class WelcomeDialog(QtWidgets.QDialog):
    def __init__(self, plugin, parent=None):
        super().__init__(parent)
        self.plugin = plugin
        self.ctl = plugin.ctl
        self._before = copy.deepcopy(self.ctl.doc)
        self.setObjectName("xp_welcome")
        self.setWindowTitle(tr("QStyle Pro – Bienvenue"))
        self.setWindowIcon(W.icon("logo"))
        self.resize(760, 560)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 16)
        head = QtWidgets.QHBoxLayout()
        logo = QtWidgets.QLabel()
        logo.setPixmap(W.icon("logo").pixmap(48, 48))
        head.addWidget(logo)
        col = QtWidgets.QVBoxLayout()
        col.addWidget(W.title(tr("Bienvenue dans QStyle Pro")))
        col.addWidget(W.muted(tr("Trois choix et votre QGIS est prêt. Tout se modifie ensuite dans le "
                              "centre de configuration, et « Revenir à QGIS d'origine » reste à un clic "
                              "dans le bouton Thème.")))
        head.addLayout(col, 1)
        lay.addLayout(head)

        # 1. apparence
        lay.addWidget(self._step("1", tr("Apparence")))
        row = QtWidgets.QHBoxLayout()
        self.look = QtWidgets.QButtonGroup(self)
        self.look.setExclusive(True)
        current = self.ctl.doc["theme"].get("active")
        for ident, label, ic in APPEARANCES:
            b = QtWidgets.QToolButton()
            b.setObjectName("xp_welcome_" + ident)
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setIconSize(QtCore.QSize(132, 74))
            th = self.ctl.themes.get(ident) if ident != "auto" else None
            if th is not None:
                b.setIcon(QtGui.QIcon(W.theme_swatch(th, 132, 74)))
            else:
                b.setIcon(self._auto_icon())
            b.setText(label)
            b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
            b.setProperty("xp_theme", ident)
            b.setChecked(ident == current)
            self.look.addButton(b)
            row.addWidget(b)
        self.look.buttonClicked.connect(self._look_clicked)
        lay.addLayout(row)

        # 2. métier
        lay.addWidget(self._step("2", tr("Votre métier")))
        self.ws = QtWidgets.QComboBox()
        self.ws.setObjectName("xp_welcome_ws")
        self.ws.addItem(W.icon("layout"), tr("Garder ma disposition actuelle"), "")
        for wid in self.ctl.workspaces.ids():
            ws = self.ctl.workspaces.get(wid)
            if ws:
                self.ws.addItem(W.icon("ws_" + ws.get("icon", "star")), ws["name"], wid)
        i = self.ws.findData(self.ctl.doc["workspace"].get("active") or "")
        self.ws.setCurrentIndex(max(0, i))
        self.ws_desc = W.muted("")
        self.ws.currentIndexChanged.connect(self._ws_desc)
        lay.addWidget(self.ws)
        lay.addWidget(self.ws_desc)
        self._ws_desc()

        # 3. taille
        lay.addWidget(self._step("3", tr("Taille des éléments")))
        row = QtWidgets.QHBoxLayout()
        self.size = QtWidgets.QButtonGroup(self)
        dens = self.ctl.doc["typography"].get("density", "standard")
        for key, label in SIZES:
            r = QtWidgets.QRadioButton(label)
            r.setProperty("xp_density", key)
            r.setChecked(key == dens)
            self.size.addButton(r)
            row.addWidget(r)
        row.addStretch(1)
        self.size.buttonClicked.connect(self._size_clicked)
        lay.addLayout(row)

        lay.addStretch(1)
        foot = QtWidgets.QHBoxLayout()
        foot.addWidget(QtWidgets.QLabel(tr("Langue")))
        self.lang = QtWidgets.QComboBox()
        for key, label in LANG_LABELS:
            self.lang.addItem(label, key)
        self.lang.setCurrentIndex(max(0, self.lang.findData(i18n.preference())))
        self.lang.setToolTip(tr("Prend effet au prochain démarrage de QGIS"))
        foot.addWidget(self.lang)
        foot.addStretch(1)
        foot.addWidget(W.button(tr("Passer"), self._skip))
        foot.addWidget(W.button(tr("Annuler"), self.reject))
        self.ok = W.button(tr("C'est parti"), self._finish, primary=True)
        foot.addWidget(self.ok)
        lay.addLayout(foot)

    # ------------------------------------------------------------------ aide
    def _step(self, num, text):
        lb = QtWidgets.QLabel("%s.  %s" % (num, text))
        f = lb.font()
        f.setBold(True)
        f.setPointSize(f.pointSize() + 1)
        lb.setFont(f)
        return lb

    def _auto_icon(self):
        light = W.theme_swatch(TH.BUILTIN_THEMES["pro_light"], 132, 74)
        dark = W.theme_swatch(TH.BUILTIN_THEMES["pro_dark"], 132, 74)
        pm = QtGui.QPixmap(light)
        p = QtGui.QPainter(pm)
        half = pm.width() // 2
        p.drawPixmap(half, 0, dark, half, 0, pm.width() - half, pm.height())
        p.end()
        return QtGui.QIcon(pm)

    def _ws_desc(self, *_):
        wid = self.ws.currentData()
        ws = self.ctl.workspaces.get(wid) if wid else None
        self.ws_desc.setText(ws.get("description", "") if ws else
                             tr("Les panneaux et barres d'outils restent comme aujourd'hui."))

    # ------------------------------------------------------------------ actions
    def _look_clicked(self, b):
        self.ctl.set_theme(b.property("xp_theme"))

    def _size_clicked(self, b):
        key = b.property("xp_density")
        self.ctl.update(lambda d: d["typography"].__setitem__("density", key), ("typography",))

    def _mark_done(self):
        self.ctl.update(lambda d: d["startup"].__setitem__("welcome_done", True), ("startup",), record=False)
        self.ctl.save_now()
        lang = self.lang.currentData()
        if lang != i18n.preference():
            try:
                i18n.set_preference(lang)
            except ImportError:
                return
            self.ctl.iface.messageBar().pushInfo("QStyle Pro", tr("La langue choisie s'appliquera au prochain "
                                                               "démarrage de QGIS."))

    def _finish(self):
        wid = self.ws.currentData()
        if wid != (self.ctl.doc["workspace"].get("active") or ""):
            keep = self.ctl.doc["theme"].get("active")
            self.ctl.set_workspace(wid)
            # le thème choisi ici l'emporte sur celui de l'espace
            if self.ctl.doc["theme"].get("active") != keep:
                self.ctl.set_theme(keep)
        self._mark_done()
        self.accept()

    def _skip(self):
        self._restore()
        self._mark_done()
        self.accept()

    def _restore(self):
        before = self._before
        if self.ctl.doc != before:
            self.ctl.update(lambda d: (d.clear(), d.update(copy.deepcopy(before))),
                            ("theme", "typography", "workspace"))

    def reject(self):
        self._restore()
        super().reject()
