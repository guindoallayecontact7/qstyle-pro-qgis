# -*- coding: utf-8 -*-
"""Mode clair/sombre du système (lecture seule).

Qt 6.5+ : QStyleHints.colorScheme() ; sinon, sous Windows, la clé
AppsUseLightTheme du registre (lecture seule) ; ailleurs : clair.
"""
import sys

from ..core.compat import Qt, QtGui

_KEY = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


def _from_qt():
    try:
        hints = QtGui.QGuiApplication.styleHints()
        scheme = hints.colorScheme()
    except AttributeError:
        return None
    try:
        if scheme == Qt.ColorScheme.Dark:
            return True
        if scheme == Qt.ColorScheme.Light:
            return False
    except AttributeError:
        return None
    return None


def _from_registry():
    if sys.platform != "win32":
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _KEY) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return int(value) == 0
    except (ImportError, OSError, ValueError, TypeError):
        return None


def system_is_dark():
    for probe in (_from_qt, _from_registry):
        v = probe()
        if v is not None:
            return v
    return False


def connect_change(slot):
    """Branche `slot` sur le signal Qt 6.5+ s'il existe. Retourne True si branché."""
    try:
        QtGui.QGuiApplication.styleHints().colorSchemeChanged.connect(lambda *_: slot())
        return True
    except AttributeError:
        return False
