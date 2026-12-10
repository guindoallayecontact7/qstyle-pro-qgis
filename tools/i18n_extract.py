# -*- coding: utf-8 -*-
"""Liste les chaînes d'interface (françaises) du paquet, pour la traduction.

python -I tools/i18n_extract.py > strings.json
"""
import ast
import glob
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "qstyle_pro")
LOGS = {"info", "warning", "error", "exception", "debug", "critical"}
SKIP_FILES = {"i18n.py", "i18n_en.py", "compat.py", "log.py", "sharecode.py", "os_theme.py"}


def candidates(path):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    skip = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body:
            b = n.body[0]
            if isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant):
                skip.add(id(b.value))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in LOGS:
            for a in n.args:
                for m in ast.walk(a):
                    skip.add(id(m))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr":
            for a in n.args:
                skip.add(id(a))
        if isinstance(n, ast.Subscript):          # d["clé"]
            for m in ast.walk(n.slice):
                skip.add(id(m))
        if isinstance(n, ast.JoinedStr):
            for m in ast.walk(n):
                skip.add(id(m))
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Constant) and isinstance(n.value, str)) or id(n) in skip:
            continue
        v = n.value
        if not re.search(r"[A-Za-zÀ-ÿ]", v) or "{" in v or v.startswith(("xp", "mAction", "qstyle", "QSTYLE")):
            continue
        if re.fullmatch(r"[a-z0-9_.:/\*-]+", v):     # identifiants, clés, chemins
            continue
        if re.fullmatch(r"#[0-9A-Fa-f]{6}", v) or re.fullmatch(r"(Ctrl|Alt|Shift|F\d)[A-Za-z0-9+]*", v):
            continue
        yield n.lineno, v


def main():
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True)):
        if os.path.basename(f) in SKIP_FILES:
            continue
        rel = os.path.relpath(f, ROOT)
        for line, v in candidates(f):
            out.setdefault(v, []).append("%s:%d" % (rel, line))
    dest = sys.argv[1] if len(sys.argv) > 1 else "strings.json"
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=0)
    print(len(out), "chaînes ->", dest)


if __name__ == "__main__":
    main()
