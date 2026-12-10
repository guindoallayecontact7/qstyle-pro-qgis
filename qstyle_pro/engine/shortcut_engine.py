# -*- coding: utf-8 -*-
"""Raccourcis clavier personnels.

Les raccourcis sont posés directement sur les actions (pas dans le gestionnaire
de raccourcis de QGIS) : rien n'est écrit dans les réglages de QGIS et tout
revient à l'origine quand le plugin est désactivé.
"""
from ..core.compat import QtGui, is_alive, key_sequence_text
from ..core import log

L = log.get("shortcuts")


def portable(seq_text):
    """Texte saisi (« ctrl+shift+a ») → forme portable (« Ctrl+Shift+A »), ou ""."""
    seq = QtGui.QKeySequence(seq_text or "")
    return key_sequence_text(seq)


class ShortcutEngine:
    def __init__(self, registry):
        self.registry = registry
        self.originals = {}      # action -> QKeySequence d'origine (clé : id(action))

    def conflicts(self, mapping):
        """Séquences utilisées plusieurs fois (nos raccourcis + ceux de QGIS)."""
        used = {}
        for cmd in self.registry.commands.values():
            if cmd.action is None or not is_alive(cmd.action):
                continue
            seq = mapping.get(cmd.id) if cmd.id in mapping else cmd.shortcut()
            if seq:
                used.setdefault(portable(seq), []).append(cmd.id)
        return {s: ids for s, ids in used.items() if s and len(ids) > 1}

    def apply(self, mapping):
        self.restore()
        missing = []
        for ident, seq in (mapping or {}).items():
            act = self.registry.action(ident)
            if act is None:
                missing.append(ident)
                continue
            self.originals[id(act)] = (act, QtGui.QKeySequence(act.shortcut()))
            act.setShortcut(QtGui.QKeySequence(seq or ""))
        if missing:
            L.info("Raccourcis sans commande (extension absente ?) : %s", ", ".join(missing))
        return missing

    def restore(self):
        for act, seq in self.originals.values():
            if is_alive(act):
                act.setShortcut(seq)
        self.originals = {}
