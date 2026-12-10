# -*- coding: utf-8 -*-
"""Entoure de tr(...) les chaînes d'interface qui ont une traduction dans i18n_en.EN.

Idempotent : une chaîne déjà passée à tr() n'est pas reprise. Les docstrings,
les messages de journal et les clés d'indexation ne sont jamais touchés.

python -I tools/i18n_wrap.py
"""
import ast
import glob
import io
import os
import re
import sys
import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "qstyle_pro")
sys.path.insert(0, os.path.join(HERE, ".."))
from qstyle_pro.core.i18n_en import EN  # noqa: E402

LOGS = {"info", "warning", "error", "exception", "debug", "critical"}
SKIP_FILES = {"i18n.py", "i18n_en.py", "compat.py", "log.py", "sharecode.py", "os_theme.py"}


def protected_positions(tree):
    """(ligne, colonne) de départ des constantes à ne pas traduire."""
    out = set()

    def mark(node):
        for m in ast.walk(node):
            if isinstance(m, ast.Constant) and isinstance(m.value, str):
                out.add((m.lineno, m.col_offset))
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body:
            b = n.body[0]
            if isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant):
                mark(b.value)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in LOGS:
            for a in n.args:
                mark(a)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr":
            for a in n.args:
                mark(a)
        if isinstance(n, ast.Subscript):
            mark(n.slice)
    return out


def rewrite(src):
    tree = ast.parse(src)
    prot = protected_positions(tree)
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    lines = src.splitlines(keepends=True)
    offsets = [0]
    for ln in lines:
        offsets.append(offsets[-1] + len(ln))

    def pos(rc):
        return offsets[rc[0] - 1] + rc[1]

    edits = []   # (début, fin, texte)
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.type == tokenize.STRING:
            run = [t]
            j = i + 1
            while j < len(toks) and toks[j].type in (tokenize.STRING, tokenize.NL, tokenize.COMMENT):
                if toks[j].type == tokenize.STRING:
                    run.append(toks[j])
                j += 1
            i = j
            if (run[0].start[0], run[0].start[1]) in prot:
                continue
            if any(r.string.lstrip("rRbBuU")[:1] not in ("'", '"') for r in run):
                continue   # f-strings, octets
            try:
                value = "".join(ast.literal_eval(r.string) for r in run)
            except (ValueError, SyntaxError):
                continue
            if value in EN:
                edits.append((pos(run[0].start), pos(run[-1].end)))
            continue
        i += 1
    out = src
    for a, b in reversed(edits):
        out = out[:a] + "tr(" + out[a:b] + ")" + out[b:]
    return out, len(edits)


def ensure_import(src, rel):
    if re.search(r"i18n import trb", src):
        return src
    depth = rel.count(os.sep)
    dots = "." * (depth + 1)
    line = "from %score.i18n import tr\n" % dots if depth else "from .core.i18n import tr\n"
    lines = src.splitlines(keepends=True)
    # après le dernier import de premier niveau du bloc d'en-tête
    last = 0
    for k, ln in enumerate(lines):
        if ln.startswith(("import ", "from ")):
            last = k
        elif ln.startswith(("def ", "class ")) or (ln.strip() and not ln.startswith((" ", "#", '"', ")")) and k > 0
                                                    and last and k > last + 3):
            break
    lines.insert(last + 1, line)
    return "".join(lines)


def main():
    total = 0
    for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True)):
        rel = os.path.relpath(f, ROOT)
        if os.path.basename(f) in SKIP_FILES:
            continue
        src = open(f, encoding="utf-8").read()
        new, n = rewrite(src)
        if n:
            new = ensure_import(new, rel)
            with open(f, "w", encoding="utf-8", newline="") as fh:
                fh.write(new)
            print("%-32s %d" % (rel, n))
            total += n
    print("total", total)


if __name__ == "__main__":
    main()
