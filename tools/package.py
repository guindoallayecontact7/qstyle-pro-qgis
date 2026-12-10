# -*- coding: utf-8 -*-
"""Construit le zip installable (gestionnaire d'extensions de QGIS ou dépôt officiel).

Usage : python tools/package.py   ->  dist/qstyle_pro-<version>.zip
Contrôle aussi les champs obligatoires de metadata.txt.
"""
import configparser
import os
import sys
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PKG = "qstyle_pro"
REQUIRED = ["name", "qgisMinimumVersion", "description", "about", "version", "author", "email", "repository"]


def main():
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(os.path.join(ROOT, PKG, "metadata.txt"), encoding="utf-8")
    meta = cp["general"]
    missing = [k for k in REQUIRED if not meta.get(k, "").strip()]
    if missing:
        print("Champs manquants dans metadata.txt :", ", ".join(missing))
        return 1
    if not os.path.exists(os.path.join(ROOT, PKG, "LICENSE")):
        print("LICENSE absent du dossier du plugin")
        return 1
    version = meta["version"]
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    out = os.path.join(ROOT, "dist", "%s-%s.zip" % (PKG, version))
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, dirs, files in os.walk(os.path.join(ROOT, PKG)):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                if f.endswith((".pyc", ".pyo")):
                    continue
                full = os.path.join(folder, f)
                z.write(full, os.path.relpath(full, ROOT))
                n += 1
    print("%s (%d fichiers, %.0f Ko)" % (out, n, os.path.getsize(out) / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
