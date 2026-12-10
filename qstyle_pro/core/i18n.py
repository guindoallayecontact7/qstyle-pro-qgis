# -*- coding: utf-8 -*-
"""Langue de l'interface (français d'origine, anglais traduit).

La langue est fixée au chargement du plugin :
- réglage « qstyle_pro/language » de QGIS (auto | fr | en) ;
- en « auto » : français si QGIS est en français, anglais sinon ;
- hors QGIS (tests) : variable d'environnement QSTYLE_LANG, sinon français.
Un changement de langue prend effet au prochain démarrage de QGIS.
"""
import os

SETTING = "qstyle_pro/language"
LANGS = ("auto", "fr", "en")


def _qgis_locale():
    try:
        from qgis.core import QgsSettings
        s = QgsSettings()
        if str(s.value("locale/overrideFlag", False)).lower() in ("true", "1"):
            loc = s.value("locale/userLocale", "") or ""
        else:
            from qgis.PyQt.QtCore import QLocale
            loc = QLocale.system().name()
        return str(loc)
    except Exception:  # hors QGIS
        return None


def preference():
    try:
        from qgis.core import QgsSettings
        v = QgsSettings().value(SETTING, "auto")
    except ImportError:
        v = os.environ.get("QSTYLE_LANG", "auto")
    return v if v in LANGS else "auto"


def set_preference(value):
    from qgis.core import QgsSettings
    QgsSettings().setValue(SETTING, value if value in LANGS else "auto")


def detect():
    env = os.environ.get("QSTYLE_LANG")
    if env in ("fr", "en"):
        return env
    pref = preference()
    if pref in ("fr", "en"):
        return pref
    loc = _qgis_locale()
    if loc is None:
        return "fr"
    return "fr" if loc.lower().startswith("fr") else "en"


LANG = detect()
_TABLE = None


def _table():
    global _TABLE
    if _TABLE is None:
        from .i18n_en import EN
        _TABLE = EN
    return _TABLE


def tr(text):
    """Traduit une chaîne d'interface (la source est en français).

    « texte||contexte » distingue deux sens d'un même mot (Annuler = Undo ou
    Cancel) ; le contexte n'est jamais affiché."""
    if not isinstance(text, str):
        return text
    if LANG == "fr":
        return text.split("||", 1)[0]
    return _table().get(text, text.split("||", 1)[0])
