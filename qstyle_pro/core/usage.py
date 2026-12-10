# -*- coding: utf-8 -*-
"""Historique local des commandes lancées depuis le centre de commandes.

Reste sur le poste (usage.json dans le dossier du plugin) : rien n'est transmis.
"""
from . import config as C


class Usage:
    def __init__(self, storage, max_recent=20):
        self.st = storage
        self.path = storage.path("usage.json")
        self.max_recent = max_recent
        try:
            data = C.read_json(self.path)
        except (OSError, ValueError):
            data = {}
        self.recent = [x for x in data.get("recent", []) if isinstance(x, str)]
        cnt = data.get("counts", {})
        self.counts = {k: int(v) for k, v in cnt.items() if isinstance(v, (int, float))} if isinstance(cnt, dict) else {}

    def record(self, ident):
        if ident in self.recent:
            self.recent.remove(ident)
        self.recent.insert(0, ident)
        del self.recent[self.max_recent:]
        self.counts[ident] = self.counts.get(ident, 0) + 1
        self.save()

    def frequent(self, n=10):
        return [k for k, _ in sorted(self.counts.items(), key=lambda kv: -kv[1])[:n]]

    def clear(self):
        self.recent, self.counts = [], {}
        self.save()

    def save(self):
        try:
            C.write_json_atomic(self.path, {"recent": self.recent, "counts": self.counts})
        except OSError:
            pass
