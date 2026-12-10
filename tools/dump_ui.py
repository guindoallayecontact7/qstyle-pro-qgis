# Inventaire de l'interface QGIS (docks, barres, menus) -> JSON ; lancé avec qgis --code
import json, os
from qgis.utils import iface
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QDockWidget, QToolBar, QApplication
def dump():
    w = iface.mainWindow()
    out = {"docks": [(d.objectName(), d.windowTitle()) for d in w.findChildren(QDockWidget)],
           "toolbars": [(t.objectName(), t.windowTitle(), t.isVisible()) for t in w.findChildren(QToolBar)],
           "menus": [(a.menu().objectName() if a.menu() else "", a.text()) for a in w.menuBar().actions()]}
    with open(os.environ["XP_DUMP"], "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    QApplication.instance().exit(0)
QTimer.singleShot(4000, dump)
