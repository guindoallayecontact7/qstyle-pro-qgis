# -*- coding: utf-8 -*-
"""Registre des commandes : toutes les QAction de QGIS et des extensions.

Chaque commande reçoit un identifiant stable :
  - l'objectName de l'action quand il existe (« mActionOpenTable ») ;
  - sinon « menu:<chemin> » construit à partir des libellés sans « & ».
Les algorithmes de traitement sont ajoutés sous « processing:<id> ».
"""
import re

from ..core.compat import QtWidgets, is_alive
from ..core import log
from ..core.i18n import tr

OWN_PREFIX = "xp_"          # objectName de tout ce que crée le plugin
_AMP = re.compile(r"&(?!&)")
_GENERIC = {"", "qt_menubar_ext_button", "qt_toolbar_ext_button"}


def clean_text(text):
    return _AMP.sub("", text or "").replace("&&", "&").replace("…", "").replace("...", "").strip()


class Command:
    __slots__ = ("id", "text", "path", "source", "action", "algorithm", "tooltip")

    def __init__(self, ident, text, path, source, action=None, algorithm=None, tooltip=""):
        self.id, self.text, self.path, self.source = ident, text, path, source
        self.action, self.algorithm, self.tooltip = action, algorithm, tooltip

    def icon(self):
        from ..core.compat import QtGui
        if self.action is not None and is_alive(self.action):
            return self.action.icon()
        if self.algorithm is not None:
            try:
                return self.algorithm.icon()
            except (AttributeError, RuntimeError):  # algorithme retiré entre-temps
                return QtGui.QIcon()
        return QtGui.QIcon()

    def shortcut(self):
        if self.action is not None and is_alive(self.action):
            from ..core.compat import key_sequence_text
            return key_sequence_text(self.action.shortcut())
        return ""

    def enabled(self):
        if self.action is not None:
            return is_alive(self.action) and self.action.isEnabled()
        return True

    def run(self, iface=None):
        if self.action is not None:
            if is_alive(self.action) and self.action.isEnabled():
                self.action.trigger()
                return True
            return False
        if self.algorithm is not None:
            try:
                import processing
                processing.execAlgorithmDialog(self.algorithm.id(), {})
                return True
            except Exception as exc:  # pragma: no cover - dépend de QGIS
                log.get("actions").warning("Algorithme %s : %s", self.id, exc)
        return False


class ActionRegistry:
    def __init__(self, iface):
        self.iface = iface
        self.win = iface.mainWindow()
        self.commands = {}
        self._plugin_menus = set()

    # ------------------------------------------------------------ inventaire
    def refresh(self, with_processing=True):
        import time
        self._last_refresh = time.monotonic()
        cmds = {}
        try:
            plug = self.iface.pluginMenu()
            self._plugin_menus = {id(plug)}
        except Exception:
            self._plugin_menus = set()
        mb = self.win.menuBar()
        for top in mb.actions():
            menu = top.menu()
            if menu is not None:
                self._walk(menu, [clean_text(top.text())], cmds, self._source_for(menu))
        # actions présentes seulement dans des barres d'outils (extensions surtout)
        for tb in self.win.findChildren(QtWidgets.QToolBar):
            if tb.objectName().startswith(OWN_PREFIX):
                continue
            tb_title = clean_text(tb.windowTitle()) or tb.objectName()
            for act in tb.actions():
                self._add(cmds, act, [tr("Barre « %s »") % tb_title], "toolbar")
        if with_processing:
            self._processing(cmds)
        else:  # on garde les algorithmes déjà indexés
            for k, c in self.commands.items():
                if c.source == "processing":
                    cmds.setdefault(k, c)
        self.commands = cmds
        log.get("actions").debug("Registre : %d commandes", len(cmds))
        return cmds

    def _source_for(self, menu):
        name = menu.objectName()
        if name in ("mPluginMenu", "mVectorMenu", "mRasterMenu", "mDatabaseMenu", "mWebMenu"):
            return "plugin"
        return "qgis"

    def _walk(self, menu, path, cmds, source, depth=0):
        if depth > 6 or not is_alive(menu):
            return
        for act in menu.actions():
            if act.isSeparator():
                continue
            sub = act.menu()
            if sub is not None:
                self._walk(sub, path + [clean_text(act.text())], cmds, source, depth + 1)
            else:
                self._add(cmds, act, path, source)

    def _add(self, cmds, act, path, source):
        if act.isSeparator() or act.menu() is not None:
            return
        name = act.objectName()
        if name.startswith(OWN_PREFIX):
            return
        text = clean_text(act.text()) or clean_text(act.toolTip())
        if not text:
            return
        if name and name not in _GENERIC:
            ident = name
        else:
            ident = "menu:" + "/".join(path + [text])
        if ident in cmds:
            # même objectName dans deux menus : on garde le premier vu
            if cmds[ident].action is act:
                return
            ident = "menu:" + "/".join(path + [text])
            if ident in cmds:
                return
        cmds[ident] = Command(ident, text, " › ".join(path), source, action=act,
                              tooltip=clean_text(act.toolTip()))

    def _processing(self, cmds):
        try:
            from qgis.core import QgsApplication
            reg = QgsApplication.processingRegistry()
            for alg in reg.algorithms():
                ident = "processing:" + alg.id()
                prov = alg.provider().name() if alg.provider() else tr("Traitements")
                cmds[ident] = Command(ident, alg.displayName(), tr("Traitements › ") + prov,
                                      "processing", algorithm=alg)
        except Exception as exc:  # pas de processing (QGIS sans l'extension)
            log.get("actions").debug("Traitements indisponibles : %s", exc)

    # ------------------------------------------------------------ accès
    def get(self, ident):
        import time
        cmd = self.commands.get(ident)
        stale = cmd is not None and cmd.action is not None and not is_alive(cmd.action)
        # une commande inconnue (extension désactivée…) ne relance l'inventaire
        # qu'une fois toutes les 3 s, pour ne pas le refaire à chaque élément
        recent = time.monotonic() - getattr(self, "_last_refresh", 0) < 3
        if stale or (cmd is None and not recent):
            self.refresh(with_processing=ident.startswith("processing:"))
            cmd = self.commands.get(ident)
        return cmd

    def action(self, ident):
        cmd = self.get(ident)
        return cmd.action if cmd is not None else None

    def search(self, query, limit=60):
        """Recherche approximative : tous les mots doivent apparaître (texte ou chemin)."""
        words = [w for w in normalize(query).split() if w]
        res = []
        for cmd in self.commands.values():
            hay = normalize(cmd.text + " " + cmd.path + " " + cmd.id)
            if all(w in hay for w in words):
                score = 0
                t = normalize(cmd.text)
                if words and t.startswith(words[0]):
                    score -= 10
                if cmd.source == "processing":
                    score += 3
                res.append((score, len(cmd.text), cmd))
        res.sort(key=lambda r: (r[0], r[1]))
        return [r[2] for r in res[:limit]]


_ACCENTS = str.maketrans("àâäéèêëîïôöùûüç", "aaaeeeeiioouuuc")


def normalize(text):
    return (text or "").lower().translate(_ACCENTS)
