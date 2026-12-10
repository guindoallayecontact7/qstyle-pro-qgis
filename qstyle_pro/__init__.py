# -*- coding: utf-8 -*-
"""QStyle Pro : personnalisation avancée de l'environnement de travail QGIS."""


def classFactory(iface):  # noqa: N802 - nom imposé par QGIS
    from .plugin import QStylePro
    return QStylePro(iface)
