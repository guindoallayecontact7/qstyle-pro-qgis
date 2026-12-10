# -*- coding: utf-8 -*-
"""Journal technique : panneau « Journal des messages » de QGIS + fichier tournant.

Le fichier est écrit dans le dossier du profil QGIS, jamais envoyé ailleurs.
"""
import logging
import logging.handlers
import os

TAG = "QStyle Pro"
_logger = None


def _qgis_log(msg, level):
    try:
        from qgis.core import Qgis, QgsMessageLog
    except ImportError:  # hors QGIS (tests) : le fichier journal suffit
        return
    lv = {logging.DEBUG: Qgis.MessageLevel.Info, logging.INFO: Qgis.MessageLevel.Info,
          logging.WARNING: Qgis.MessageLevel.Warning}.get(level, Qgis.MessageLevel.Critical)
    QgsMessageLog.logMessage(msg, TAG, lv)


class _QgisHandler(logging.Handler):
    def emit(self, record):
        if record.levelno >= logging.INFO:
            _qgis_log(self.format(record), record.levelno)


def setup(folder):
    """Initialise le journal ; `folder` est le dossier de données du plugin."""
    global _logger
    lg = logging.getLogger("qstyle_pro")
    lg.setLevel(logging.DEBUG)
    for h in list(lg.handlers):
        lg.removeHandler(h)
        h.close()
    lg.propagate = False
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    if folder:
        try:
            os.makedirs(folder, exist_ok=True)
            fh = logging.handlers.RotatingFileHandler(
                os.path.join(folder, "qstyle_pro.log"), maxBytes=512 * 1024,
                backupCount=3, encoding="utf-8", delay=True)
            fh.setFormatter(fmt)
            lg.addHandler(fh)
        except OSError:
            pass
    qh = _QgisHandler()
    qh.setFormatter(logging.Formatter("%(message)s"))
    lg.addHandler(qh)
    _logger = lg
    return lg


def get(name=None):
    base = _logger or logging.getLogger("qstyle_pro")
    return base.getChild(name) if name else base


def shutdown():
    lg = logging.getLogger("qstyle_pro")
    for h in list(lg.handlers):
        lg.removeHandler(h)
        try:
            h.close()
        except (OSError, ValueError):  # fichier déjà fermé ou disque indisponible
            continue
