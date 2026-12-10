# -*- coding: utf-8 -*-
"""Couche de compatibilité Qt5 (QGIS 3.x) / Qt6 (QGIS 4.x).

Tout le reste du plugin importe Qt depuis ici : un seul endroit à corriger
le jour où une API change.
"""
from qgis.PyQt import QtCore, QtGui, QtWidgets  # noqa: F401
from qgis.PyQt.QtCore import Qt  # noqa: F401

try:  # Qt5 : QAction dans QtWidgets ; Qt6 : dans QtGui
    from qgis.PyQt.QtWidgets import QAction, QActionGroup, QShortcut  # noqa: F401
except ImportError:  # pragma: no cover - Qt6
    from qgis.PyQt.QtGui import QAction, QActionGroup, QShortcut  # noqa: F401

QT_MAJOR = int(QtCore.QT_VERSION_STR.split(".")[0])
IS_QT6 = QT_MAJOR >= 6


def exec_dialog(dlg):
    """`exec()` existe partout en Python 3, `exec_()` seulement en Qt5."""
    fn = getattr(dlg, "exec", None) or getattr(dlg, "exec_")
    return fn()


def key_sequence_text(seq):
    """Texte portable d'un QKeySequence (format natif indépendant de la langue)."""
    try:
        return seq.toString(QtGui.QKeySequence.SequenceFormat.PortableText)
    except AttributeError:  # pragma: no cover
        return seq.toString()


def is_alive(obj):
    """Vrai si l'objet C++ derrière un wrapper Python existe encore."""
    if obj is None:
        return False
    try:
        obj.objectName()
        return True
    except RuntimeError:
        return False
