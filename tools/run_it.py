# -*- coding: utf-8 -*-
"""Installe le plugin dans un profil QGIS isolé (.test_profiles) et lance l'essai
d'intégration tests/it_qgis.py. Le profil QGIS habituel n'est jamais utilisé.

Usage : python tools/run_it.py [chemin vers qgis-ltr.bat]
"""
import configparser
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def _find_qgis():
    import glob
    found = sorted(glob.glob(r"C:\Program Files\QGIS 3*\bin\qgis-ltr.bat") +
                   glob.glob(r"C:\Program Files\QGIS 3*\bin\qgis.bat"))
    return found[-1] if found else "qgis"


QGIS = sys.argv[1] if len(sys.argv) > 1 else _find_qgis()
PROFILES = os.path.join(ROOT, ".test_profiles")
PROFILE = os.path.join(PROFILES, "profiles", "default")
OUT = os.path.join(ROOT, "tests", "out" + ("_" + os.environ["QSTYLE_LANG"] if os.environ.get("QSTYLE_LANG") else ""))


def main():
    plug = os.path.join(PROFILE, "python", "plugins", "qstyle_pro")
    if os.path.exists(plug):
        shutil.rmtree(plug)
    shutil.copytree(os.path.join(ROOT, "qstyle_pro"), plug,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    data = os.path.join(PROFILE, "qstyle_pro")
    if os.path.exists(data):
        shutil.rmtree(data)            # chaque essai part d'une installation neuve
    # réglages laissés par l'ancien nom « Experience Pro » : ils doivent être repris
    legacy = os.path.join(PROFILE, "experience_pro")
    if os.path.exists(legacy):
        shutil.rmtree(legacy)
    os.makedirs(os.path.join(legacy, "profiles"))
    with open(os.path.join(legacy, "profiles", "default.json"), "w", encoding="utf-8") as fh:
        json.dump({"schema": 2, "profile": {"id": "default", "name": "Profil repris"}}, fh)
    ini_dir = os.path.join(PROFILE, "QGIS")
    os.makedirs(ini_dir, exist_ok=True)
    ini = os.path.join(ini_dir, "QGIS3.ini")
    cp = configparser.RawConfigParser()
    cp.optionxform = str
    if os.path.exists(ini):
        cp.read(ini, encoding="utf-8")
    if not cp.has_section("PythonPlugins"):
        cp.add_section("PythonPlugins")
    cp.set("PythonPlugins", "qstyle_pro", "true")
    with open(ini, "w", encoding="utf-8") as fh:
        cp.write(fh)
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    env = dict(os.environ, XP_OUT=OUT)
    t0 = time.time()
    subprocess.call([QGIS, "--profiles-path", PROFILES, "--nologo", "--code",
                     os.path.join(ROOT, "tests", "it_qgis.py")], env=env)
    res = os.path.join(OUT, "it_result.json")
    for _ in range(120):               # le .bat rend la main avant la fin de QGIS
        if os.path.exists(res):
            break
        time.sleep(2)
    time.sleep(2)
    if not os.path.exists(res):
        print("Pas de résultat après %.0f s" % (time.time() - t0))
        return 2
    with open(res, encoding="utf-8") as fh:
        r = json.load(fh)
    ok = sum(c["ok"] for c in r["checks"])
    for c in r["checks"]:
        print(("OK   " if c["ok"] else "ÉCHEC") + "  " + c["name"] + ("" if c["ok"] else "  -> " + c["detail"]))
    for e in r["errors"] + r["exceptions"]:
        print("ERREUR :\n" + e)
    print("%d/%d contrôles réussis, %d erreurs, %d exceptions" % (ok, len(r["checks"]), len(r["errors"]),
                                                                 len(r["exceptions"])))
    return 0 if ok == len(r["checks"]) and not r["errors"] and not r["exceptions"] else 1


if __name__ == "__main__":
    sys.exit(main())
