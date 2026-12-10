# -*- coding: utf-8 -*-
"""Composants d'interface réutilisés par le centre de configuration."""
import os

from ..core.compat import Qt, QtCore, QtGui, QtWidgets
from ..engine import themes as TH
from ..core.i18n import tr

HERE = os.path.dirname(os.path.dirname(__file__))
ICON_DIR = os.path.join(HERE, "resources", "icons")


def icon(name):
    p = os.path.join(ICON_DIR, name + ".svg")
    return QtGui.QIcon(p) if os.path.exists(p) else QtGui.QIcon()


def title(text):
    lb = QtWidgets.QLabel(text)
    lb.setProperty("xpRole", "title")
    f = lb.font()
    f.setPointSize(f.pointSize() + 4)
    f.setBold(True)
    lb.setFont(f)
    return lb


def muted(text):
    lb = QtWidgets.QLabel(text)
    lb.setWordWrap(True)
    lb.setProperty("xpRole", "muted")
    return lb


def hline():
    f = QtWidgets.QFrame()
    f.setFrameShape(QtWidgets.QFrame.Shape.HLine)
    f.setFrameShadow(QtWidgets.QFrame.Shadow.Sunken)
    return f


def button(text, slot=None, primary=False, icon_name=None, tip=""):
    b = QtWidgets.QPushButton(text)
    b.setAutoDefault(False)     # sinon Entrée déclenche le premier bouton de la fenêtre
    if primary:
        b.setProperty("xpRole", "primary")
    if icon_name:
        b.setIcon(icon(icon_name))
    if tip:
        b.setToolTip(tip)
    if slot:
        b.clicked.connect(slot)
    return b


class Page(QtWidgets.QWidget):
    """Page du centre de configuration : titre, description, zone défilante."""
    section = None      # section du document gérée (pour « Réinitialiser »)

    def __init__(self, studio, heading, description=""):
        super().__init__()
        self.studio = studio
        self.ctl = studio.ctl
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        inner = QtWidgets.QWidget()
        self.body = QtWidgets.QVBoxLayout(inner)
        self.body.setContentsMargins(18, 14, 18, 14)
        self.body.setSpacing(10)
        self.body.addWidget(title(heading))
        if description:
            self.body.addWidget(muted(description))
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        self.scroll = scroll

    def finish(self):
        self.body.addStretch(1)

    def refresh(self):
        """Relit le document courant (appelé après annuler, changement de profil…)."""


class ColorButton(QtWidgets.QToolButton):
    colorChanged = QtCore.pyqtSignal(str)

    def __init__(self, color="#FFFFFF", parent=None):
        super().__init__(parent)
        self.setFixedSize(46, 22)
        self._color = color
        self.clicked.connect(self._pick)
        self._paint()

    def color(self):
        return self._color

    def setColor(self, c, emit=False):
        if TH.is_hex(c):
            self._color = c.upper()
            self._paint()
            if emit:
                self.colorChanged.emit(self._color)

    def _paint(self):
        self.setStyleSheet("QToolButton { background: %s; border: 1px solid #888; border-radius: 3px; }"
                           % self._color)
        self.setToolTip(self._color)

    def _pick(self):
        c = QtWidgets.QColorDialog.getColor(QtGui.QColor(self._color), self, tr("Choisir une couleur"))
        if c.isValid():
            self.setColor(c.name(), emit=True)


def theme_swatch(theme, w=150, h=84):
    """Vignette d'un thème (fenêtre miniature)."""
    pm = QtGui.QPixmap(w, h)
    pm.fill(Qt.GlobalColor.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    if theme.get("native"):
        tk = TH.complete_tokens({"bg": "#EFEFEF", "fg": "#202020", "accent": "#589632"}, False)
    else:
        tk = TH.complete_tokens(theme.get("tokens"), theme.get("dark"))
    C = QtGui.QColor
    path = QtGui.QPainterPath()
    path.addRoundedRect(QtCore.QRectF(0.5, 0.5, w - 1, h - 1), 6, 6)
    p.setClipPath(path)
    p.fillRect(0, 0, w, h, C(tk["bg"]))
    p.fillRect(0, 0, w, 12, C(tk["bar"]))
    p.fillRect(0, 12, w, 14, C(tk["bar"]))
    for i in range(5):
        p.fillRect(6 + i * 13, 15, 9, 8, C(tk["fg2"]))
    p.fillRect(0, 26, 40, h - 36, C(tk["bg2"]))
    p.fillRect(0, 26, 40, 8, C(tk["dock_title"]))
    p.fillRect(0, 26, 3, 8, C(tk["accent"]))
    for i in range(4):
        p.fillRect(5, 38 + i * 9, 28 - (i % 2) * 8, 4, C(tk["fg2"]))
    p.fillRect(5, 47, 30, 6, C(tk["sel"]))
    p.fillRect(44, 30, w - 48, h - 44, C(tk["input"]))
    p.setPen(QtGui.QPen(C(tk["accent"]), 2))
    p.drawLine(52, h - 22, 80, 40)
    p.drawLine(80, 40, w - 14, h - 28)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(C(tk["accent2"]))
    p.drawEllipse(QtCore.QPointF(w - 30, 44), 5, 5)
    p.fillRect(0, h - 10, w, 10, C(tk["status_bg"]))
    p.fillRect(4, h - 7, 30, 4, C(tk["status_fg"]))
    p.setClipping(False)
    p.setPen(QtGui.QPen(C(tk["border"]), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QtCore.QRectF(0.5, 0.5, w - 1, h - 1), 6, 6)
    p.end()
    return pm


class LivePreview(QtWidgets.QFrame):
    """Maquette d'une fenêtre QGIS stylée avec une feuille QSS candidate,
    sans rien appliquer au reste de l'application."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("xp_preview")
        self.setMinimumSize(380, 260)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        win = QtWidgets.QMainWindow()
        win.setWindowFlags(Qt.WindowType.Widget)
        mb = QtWidgets.QMenuBar()
        for t in (tr("Projet"), tr("Éditer"), tr("Vue"), tr("Couche"), tr("Vecteur")):
            m = mb.addMenu(t)
            m.addAction(tr("Ouvrir…"))
            m.addSeparator()
            m.addAction(tr("Enregistrer"))
        win.setMenuBar(mb)
        tb = QtWidgets.QToolBar(tr("Aperçu"))
        style = QtWidgets.QApplication.style()
        SP = QtWidgets.QStyle.StandardPixmap
        for sp in (SP.SP_DialogOpenButton, SP.SP_DialogSaveButton, SP.SP_FileDialogDetailedView,
                   SP.SP_BrowserReload, SP.SP_DirHomeIcon):
            tb.addAction(style.standardIcon(sp), "")
        tb.addSeparator()
        act = tb.addAction(style.standardIcon(SP.SP_ArrowRight), "")
        act.setCheckable(True)
        act.setChecked(True)
        win.addToolBar(tb)
        dock = QtWidgets.QDockWidget(tr("Couches"))
        tree = QtWidgets.QTreeWidget()
        tree.setHeaderHidden(True)
        for name, kids in ((tr("Limites administratives"), [tr("Régions"), tr("Cercles")]),
                           (tr("Hydrographie"), [tr("Cours d'eau"), tr("Plans d'eau")])):
            it = QtWidgets.QTreeWidgetItem([name])
            it.setCheckState(0, Qt.CheckState.Checked)
            for k in kids:
                c = QtWidgets.QTreeWidgetItem([k])
                c.setCheckState(0, Qt.CheckState.Checked)
                it.addChild(c)
            tree.addTopLevelItem(it)
            it.setExpanded(True)
        tree.setCurrentItem(tree.topLevelItem(1))
        dock.setWidget(tree)
        dock.setFeatures(QtWidgets.QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        win.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
        center = QtWidgets.QWidget()
        cl = QtWidgets.QVBoxLayout(center)
        tabs = QtWidgets.QTabWidget()
        page = QtWidgets.QWidget()
        form = QtWidgets.QFormLayout(page)
        form.addRow(tr("Nom"), QtWidgets.QLineEdit(tr("Bassin versant")))
        cb = QtWidgets.QComboBox()
        cb.addItems(["EPSG:32630", "EPSG:4326"])
        form.addRow(tr("SCR"), cb)
        sp = QtWidgets.QSpinBox()
        sp.setValue(25)
        form.addRow(tr("Tampon (m)"), sp)
        chk = QtWidgets.QCheckBox(tr("Ajouter le résultat à la carte"))
        chk.setChecked(True)
        form.addRow(chk)
        row = QtWidgets.QHBoxLayout()
        b1 = QtWidgets.QPushButton(tr("Annuler"))
        b2 = QtWidgets.QPushButton(tr("Exécuter"))
        b2.setProperty("xpRole", "primary")
        b2.setDefault(True)
        row.addStretch(1)
        row.addWidget(b1)
        row.addWidget(b2)
        form.addRow(row)
        tabs.addTab(page, tr("Paramètres"))
        tabs.addTab(QtWidgets.QWidget(), tr("Journal"))
        cl.addWidget(tabs)
        pb = QtWidgets.QProgressBar()
        pb.setValue(62)
        cl.addWidget(pb)
        win.setCentralWidget(center)
        sb = QtWidgets.QStatusBar()
        sb.showMessage(tr("Coordonnée  -7.9852, 12.6392    Échelle 1:50 000"))
        win.setStatusBar(sb)
        lay.addWidget(win)
        self.win = win

    def set_qss(self, qss):
        self.win.setStyleSheet(qss or "")


class CommandPicker(QtWidgets.QWidget):
    """Liste filtrable des commandes du registre (glisser-déposer possible)."""
    activated = QtCore.pyqtSignal(str)

    def __init__(self, registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText(tr("Rechercher une commande (QGIS, extensions, traitements)…"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.fill)
        self.src = QtWidgets.QComboBox()
        self.src.addItem(tr("Toutes les sources"), "")
        self.src.addItem("QGIS", "qgis")
        self.src.addItem(tr("Extensions"), "plugin")
        self.src.addItem(tr("Barres d'outils"), "toolbar")
        self.src.addItem(tr("Traitements"), "processing")
        self.src.currentIndexChanged.connect(self.fill)
        top = QtWidgets.QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(self.src)
        lay.addLayout(top)
        self.list = QtWidgets.QListWidget()
        self.list.setDragEnabled(True)
        self.list.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.DragOnly)
        self.list.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.itemDoubleClicked.connect(lambda it: self.activated.emit(it.data(Qt.ItemDataRole.UserRole)))
        lay.addWidget(self.list, 1)
        self.fill()

    def fill(self, *_):
        self.list.clear()
        src = self.src.currentData()
        n = 0
        for cmd in self.registry.search(self.search.text(), limit=400):
            if src and cmd.source != src:
                continue
            it = QtWidgets.QListWidgetItem(cmd.icon(), cmd.text)
            it.setToolTip("%s\n%s\n%s" % (cmd.text, cmd.path, cmd.id))
            it.setData(Qt.ItemDataRole.UserRole, cmd.id)
            self.list.addItem(it)
            n += 1
            if n >= 300:
                break

    def selected_ids(self):
        return [it.data(Qt.ItemDataRole.UserRole) for it in self.list.selectedItems()]


def item_label(registry, ident):
    if ident == "|":
        return tr("────────  séparateur")
    cmd = registry.commands.get(ident)
    return cmd.text if cmd else tr("%s  (introuvable)") % ident


def ask_text(parent, heading, label, default=""):
    text, ok = QtWidgets.QInputDialog.getText(parent, heading, label, QtWidgets.QLineEdit.EchoMode.Normal, default)
    return text.strip() if ok and text.strip() else None


def confirm(parent, heading, text):
    B = QtWidgets.QMessageBox.StandardButton
    return QtWidgets.QMessageBox.question(parent, heading, text, B.Yes | B.No, B.No) == B.Yes


def show_code(parent, heading, code):
    """Copie un code de partage dans le presse-papiers et l'affiche."""
    QtWidgets.QApplication.clipboard().setText(code)
    dlg = QtWidgets.QDialog(parent)
    dlg.setWindowTitle(heading)
    dlg.resize(560, 260)
    lay = QtWidgets.QVBoxLayout(dlg)
    lay.addWidget(muted(tr("Le code est copié dans le presse-papiers. Collez-le dans un courriel, un forum "
                        "ou une messagerie : la personne qui le reçoit l'ouvre avec « Coller un code » "
                        "dans QStyle Pro.")))
    ed = QtWidgets.QPlainTextEdit(code)
    ed.setReadOnly(True)
    lay.addWidget(ed, 1)
    row = QtWidgets.QHBoxLayout()
    row.addStretch(1)
    row.addWidget(button(tr("Fermer"), dlg.accept, primary=True))
    lay.addLayout(row)
    from ..core.compat import exec_dialog
    exec_dialog(dlg)


def ask_code(parent, heading):
    """Demande un code de partage (prérempli depuis le presse-papiers)."""
    from ..core import sharecode as SC
    from ..core.compat import exec_dialog
    dlg = QtWidgets.QDialog(parent)
    dlg.setWindowTitle(heading)
    dlg.resize(560, 260)
    lay = QtWidgets.QVBoxLayout(dlg)
    lay.addWidget(muted(tr("Collez ici un code QStyle Pro (il commence par QSTYLE-).")))
    ed = QtWidgets.QPlainTextEdit()
    clip = QtWidgets.QApplication.clipboard().text() or ""
    if SC.detect(clip):
        ed.setPlainText(clip.strip())
    lay.addWidget(ed, 1)
    row = QtWidgets.QHBoxLayout()
    row.addStretch(1)
    row.addWidget(button(tr("Annuler"), dlg.reject))
    row.addWidget(button(tr("Importer"), dlg.accept, primary=True))
    lay.addLayout(row)
    if not exec_dialog(dlg):
        return None
    return ed.toPlainText().strip() or None
