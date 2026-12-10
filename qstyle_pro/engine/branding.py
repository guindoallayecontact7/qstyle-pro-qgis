# -*- coding: utf-8 -*-
"""Identité visuelle : préfixe du titre, badge (logo + texte) dans la barre de
menus, texte permanent dans la barre d'état, icône de la fenêtre, bibliothèque
d'icônes importées."""
import os
import shutil

from ..core.compat import Qt, QtCore, QtGui, QtWidgets, is_alive
from ..core import log
from ..core.config import slugify
from .actions import OWN_PREFIX
from ..core.i18n import tr

L = log.get("branding")
ICON_EXT = (".svg", ".png", ".jpg", ".jpeg", ".ico", ".bmp", ".gif", ".webp")


class _TitleGuard(QtCore.QObject):
    """Garde le préfixe dans le titre même quand QGIS le réécrit (projet ouvert…)."""

    def __init__(self, win, prefix):
        super().__init__(win)
        self.win, self.prefix, self.busy = win, prefix, False
        win.windowTitleChanged.connect(self.fix)
        self.fix(win.windowTitle())

    def fix(self, title):
        if self.busy or not self.prefix or title.startswith(self.prefix):
            return
        self.busy = True
        self.win.setWindowTitle(self.prefix + title)
        self.busy = False

    def remove(self):
        try:
            self.win.windowTitleChanged.disconnect(self.fix)
            t = self.win.windowTitle()
            if t.startswith(self.prefix):
                self.win.setWindowTitle(t[len(self.prefix):])
        except (TypeError, RuntimeError):
            pass
        self.deleteLater()


class BrandingEngine:
    def __init__(self, iface, icons_dir):
        self.iface = iface
        self.win = iface.mainWindow()
        self.app = QtWidgets.QApplication.instance()
        self.icons_dir = icons_dir
        self.guard = None
        self.badge = None
        self.status = None
        self.saved = None

    def _save(self):
        if self.saved is None:
            self.saved = {"corner": self.win.menuBar().cornerWidget(Qt.Corner.TopRightCorner),
                          "win_icon": QtGui.QIcon(self.win.windowIcon()),
                          "app_icon": QtGui.QIcon(self.app.windowIcon())}

    def apply(self, conf, tokens=None):
        self._save()
        conf = conf or {}
        self._title(conf.get("title_prefix", ""))
        self._badge(conf, tokens)
        self._status(conf.get("status_text", ""))
        self._app_icon(conf)

    # -- titre
    def _title(self, prefix):
        prefix = (prefix.strip() + "  ") if prefix and prefix.strip() else ""
        if self.guard is not None and self.guard.prefix != prefix:
            self.guard.remove()
            self.guard = None
        if prefix and self.guard is None:
            self.guard = _TitleGuard(self.win, prefix)

    # -- badge dans le coin de la barre de menus
    def _badge(self, conf, tokens):
        text = (conf.get("badge_text") or "").strip()
        logo = conf.get("logo_path") or ""
        show = conf.get("show_badge", True) and (text or os.path.exists(logo))
        mb = self.win.menuBar()
        if not show:
            self._remove_badge()
            return
        if self.badge is None or not is_alive(self.badge):
            w = QtWidgets.QWidget()
            w.setObjectName(OWN_PREFIX + "badge")
            lay = QtWidgets.QHBoxLayout(w)
            lay.setContentsMargins(8, 1, 10, 1)
            lay.setSpacing(6)
            w.logo = QtWidgets.QLabel()
            w.text = QtWidgets.QLabel()
            lay.addWidget(w.logo)
            lay.addWidget(w.text)
            self.badge = w
            mb.setCornerWidget(w, Qt.Corner.TopRightCorner)
        pm = QtGui.QPixmap(logo) if os.path.exists(logo) else QtGui.QPixmap()
        if not pm.isNull():
            pm = pm.scaledToHeight(18, Qt.TransformationMode.SmoothTransformation)
        self.badge.logo.setPixmap(pm)
        self.badge.logo.setVisible(not pm.isNull())
        self.badge.text.setText(text)
        self.badge.text.setVisible(bool(text))
        acc = (tokens or {}).get("accent", "#1F6FB2")
        afg = (tokens or {}).get("accent_fg", "#FFFFFF")
        self.badge.setStyleSheet(
            "#%sbadge { background: %s; border-radius: 10px; margin: 2px 4px; }"
            "#%sbadge QLabel { background: transparent; color: %s; font-weight: 600; }"
            % (OWN_PREFIX, acc, OWN_PREFIX, afg))
        self.badge.show()
        mb.adjustSize()

    def _remove_badge(self):
        if self.badge is None:
            return
        mb = self.win.menuBar()
        old = self.saved.get("corner") if self.saved else None
        try:
            mb.setCornerWidget(old if is_alive(old) else None, Qt.Corner.TopRightCorner)
            self.badge.hide()
            self.badge.deleteLater()
        except RuntimeError:
            pass
        self.badge = None

    # -- barre d'état
    def _status(self, text):
        sb = self.iface.statusBarIface()
        if not text:
            if self.status is not None and is_alive(self.status):
                sb.removeWidget(self.status)
                self.status.deleteLater()
            self.status = None
            return
        if self.status is None or not is_alive(self.status):
            self.status = QtWidgets.QLabel()
            self.status.setObjectName(OWN_PREFIX + "status")
            sb.addPermanentWidget(self.status, 0)
        self.status.setText(text)

    # -- icône de la fenêtre
    def _app_icon(self, conf):
        logo = conf.get("logo_path") or ""
        if conf.get("app_icon_from_logo") and os.path.exists(logo):
            ic = QtGui.QIcon(logo)
            if not ic.isNull():
                self.win.setWindowIcon(ic)
                self.app.setWindowIcon(ic)
                return
        if self.saved:
            self.win.setWindowIcon(self.saved["win_icon"])
            self.app.setWindowIcon(self.saved["app_icon"])

    def restore(self):
        try:
            if self.guard is not None:
                self.guard.remove()
            self.guard = None
            self._remove_badge()
            self._status("")
            if self.saved:
                self.win.setWindowIcon(self.saved["win_icon"])
                self.app.setWindowIcon(self.saved["app_icon"])
        except RuntimeError as exc:
            L.debug("Restauration identité partielle : %s", exc)

    # -- bibliothèque d'icônes
    def library(self):
        try:
            names = sorted(f for f in os.listdir(self.icons_dir) if f.lower().endswith(ICON_EXT))
        except OSError:
            return []
        return [os.path.join(self.icons_dir, n) for n in names]

    def import_icon(self, src):
        """Copie une icône dans la bibliothèque du plugin ; retourne le chemin copié."""
        base, ext = os.path.splitext(os.path.basename(src))
        if ext.lower() not in ICON_EXT:
            raise ValueError(tr("Format non pris en charge : %s") % ext)
        if QtGui.QIcon(src).isNull() and QtGui.QPixmap(src).isNull():
            raise ValueError(tr("Image illisible : %s") % os.path.basename(src))
        name = slugify(base, "icone") + ext.lower()
        dst = os.path.join(self.icons_dir, name)
        n = 2
        while os.path.exists(dst):
            dst = os.path.join(self.icons_dir, "%s_%d%s" % (slugify(base, "icone"), n, ext.lower()))
            n += 1
        shutil.copyfile(src, dst)
        return dst
