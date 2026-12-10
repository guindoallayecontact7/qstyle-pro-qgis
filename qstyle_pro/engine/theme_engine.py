# -*- coding: utf-8 -*-
"""Application d'un thème et de la typographie à QGIS, et retour à l'état d'origine.

Principe repris de GIS in Style : notre feuille de style est insérée entre deux
marqueurs dans celle de l'application ; on peut donc l'enlever sans toucher à
ce que QGIS (ou une autre extension) y a mis.
"""
import os
import re

from ..core.compat import QtCore, QtGui, QtWidgets
from ..core import log
from . import themes as T

QSS_BEGIN = "/* qstyle_pro begin */"
QSS_END = "/* qstyle_pro end */"
_BLOCK = re.compile(r"\n?" + re.escape(QSS_BEGIN) + r".*?" + re.escape(QSS_END), re.S)


def strip_ours(qss):
    return _BLOCK.sub("", qss or "")


def arrow_files(folder, color):
    """Petites flèches SVG à la couleur du thème (les flèches Qt par défaut
    disparaissent dès qu'on stylise une liste déroulante)."""
    out = {"down": "", "up": ""}
    if not folder:
        return out
    tag = color.lstrip("#")
    for name, path in (("down", "M0 0 L5 6 L10 0 Z"), ("up", "M0 6 L5 0 L10 6 Z")):
        f = os.path.join(folder, "arrow_%s_%s.svg" % (name, tag))
        try:
            if not os.path.exists(f):
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="6" '
                             'viewBox="0 0 10 6"><path d="%s" fill="%s"/></svg>' % (path, color))
        except OSError:
            continue
        out[name] = f.replace("\\", "/")
    return out


def check_file(folder, color):
    """Coche SVG à la couleur du texte sur l'accent (cases à cocher)."""
    if not folder:
        return ""
    f = os.path.join(folder, "check_%s.svg" % color.lstrip("#"))
    try:
        if not os.path.exists(f):
            with open(f, "w", encoding="utf-8") as fh:
                fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12">'
                         '<path d="M2.5 6.2 5 8.6 9.6 3.6" fill="none" stroke="%s" stroke-width="1.8" '
                         'stroke-linecap="round" stroke-linejoin="round"/></svg>' % color)
    except OSError:
        return ""
    return f.replace("\\", "/")


def build_palette(tk):
    pal = QtGui.QPalette()
    R = QtGui.QPalette.ColorRole
    for role, key in ((R.Window, "bg"), (R.WindowText, "fg"), (R.Base, "input"),
                      (R.AlternateBase, "bg2"), (R.Text, "fg"), (R.Button, "bg2"),
                      (R.ButtonText, "fg"), (R.Highlight, "sel"), (R.HighlightedText, "selfg"),
                      (R.ToolTipBase, "menu_bg"), (R.ToolTipText, "fg"), (R.Link, "accent_text"),
                      (R.PlaceholderText, "fg3"), (R.BrightText, "accent")):
        pal.setColor(role, QtGui.QColor(tk[key]))
    for role in (R.Text, R.ButtonText, R.WindowText):
        pal.setColor(QtGui.QPalette.ColorGroup.Disabled, role, QtGui.QColor(tk["fg3"]))
    return pal


class ThemeEngine:
    def __init__(self, iface, cache_dir):
        self.iface = iface
        self.win = iface.mainWindow()
        self.app = QtWidgets.QApplication.instance()
        self.cache_dir = cache_dir
        self.saved = None
        self.our_palette = None
        self.applied = False
        self.current_tokens = None
        self._icon_size_saved = None

    def save_originals(self):
        if self.saved is None:
            self.saved = {"palette": QtGui.QPalette(self.app.palette()),
                          "font": QtGui.QFont(self.app.font()),
                          "icon_size": QtCore.QSize(self.win.iconSize())}

    # ------------------------------------------------------------------ QSS
    def qss_for(self, tokens, typography):
        arrows = arrow_files(self.cache_dir, tokens["fg2"])
        arrows["check"] = check_file(self.cache_dir, tokens["accent_fg"])
        return T.build_qss(tokens, typography, arrows)

    def apply(self, tokens, typography):
        """tokens=None : thème « QGIS d'origine » (on ne garde que la typographie)."""
        self.save_originals()
        ty = typography or {}
        if tokens is None:
            self._remove_qss()
            self._restore_palette()
            self.current_tokens = None
            qss = self._typo_only_qss(ty)
            if qss:
                self._set_qss(qss)
        else:
            self._set_qss(self.qss_for(tokens, ty))
            self.app.setPalette(build_palette(tokens))
            self.our_palette = QtGui.QPalette(self.app.palette())
            self.current_tokens = tokens
        self._apply_font(ty)
        self._apply_icon_size(ty.get("icon_size", 0))
        self.applied = True

    def _typo_only_qss(self, ty):
        rules = []
        if ty.get("family"):
            rules.append('font-family: "%s";' % ty["family"].replace('"', ""))
        if ty.get("size_pt"):
            rules.append("font-size: %dpt;" % int(ty["size_pt"]))
        return "QWidget { %s }" % " ".join(rules) if rules else ""

    def _set_qss(self, qss):
        block = "\n" + QSS_BEGIN + "\n" + qss + "\n" + QSS_END
        self.app.setStyleSheet(strip_ours(self.app.styleSheet()) + block)

    def _remove_qss(self):
        self.app.setStyleSheet(strip_ours(self.app.styleSheet()))
        self.win.setStyleSheet(strip_ours(self.win.styleSheet()))

    def _restore_palette(self):
        if self.saved and (self.our_palette is None or self.app.palette() == self.our_palette):
            self.app.setPalette(self.saved["palette"])
        self.our_palette = None

    def _apply_font(self, ty):
        if not self.saved:
            return
        f = QtGui.QFont(self.saved["font"])
        if ty.get("family"):
            f.setFamily(ty["family"])
        if ty.get("size_pt"):
            f.setPointSize(int(ty["size_pt"]))
        ls = int(ty.get("letter_spacing", 0) or 0)
        if ls:
            f.setLetterSpacing(QtGui.QFont.SpacingType.PercentageSpacing, 100 + ls)
        self.app.setFont(f)

    def _apply_icon_size(self, size):
        if not self.saved:
            return
        size = int(size or 0)
        target = QtCore.QSize(size, size) if size else self.saved["icon_size"]
        self.win.setIconSize(target)

    # ----------------------------------------------------------- restauration
    def restore(self):
        if not self.saved:
            return
        try:
            self._remove_qss()
            self._restore_palette()
            self.app.setFont(self.saved["font"])
            self.win.setIconSize(self.saved["icon_size"])
        except RuntimeError as exc:  # fenêtre déjà détruite à la fermeture
            log.get("theme").debug("Restauration partielle : %s", exc)
        self.applied = False
        self.current_tokens = None
