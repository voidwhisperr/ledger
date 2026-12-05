#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Переносить top-level функції з game_tracker.py в окремий модуль.

Два режими:
  (типово)  bind()  — модуль отримує копії глобалів на момент bind;
  --live    — кожне глобальне ім'я читається/пишеться через _G().name,
              тому модуль завжди бачить актуальний стан (для кешів/лічильників).

Usage:
  python scripts/split_module.py --module ledger_gmail.py --names check_gmail,_gmail_cfg --live
"""
import argparse
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GT = ROOT / "game_tracker.py"

LOCAL_PREFIXES = ("ledger_", "game_tracker", "license", "platforms", "taobao",
                  "remote_proxy", "desktop", "ui")

G_HELPER = '''

def _G():
    """Модуль game_tracker.py (живий стан застосунку)."""
    mod = sys.modules.get("game_tracker")
    if mod is not None:
        return mod
    mod = sys.modules.get("__main__")
    if mod is not None and getattr(mod, "APP_VERSION", None):
        return mod
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", "") or ""
        if f.endswith("game_tracker.py"):
            return m
    return mod

'''


def stdlib_imports(tree):
    out = []
    for n in tree.body:
        if isinstance(n, ast.Import):
            keep = [a for a in n.names if not a.name.split(".")[0].startswith(LOCAL_PREFIXES)]
            if keep:
                out.append("import " + ", ".join(a.name + (" as " + a.asname if a.asname else "") for a in keep))
        elif isinstance(n, ast.ImportFrom):
            mod = n.module or ""
            if mod.split(".")[0].startswith(LOCAL_PREFIXES) or mod == "__future__":
                continue
            out.append("from %s import %s" % (mod, ", ".join(
                a.name + (" as " + a.asname if a.asname else "") for a in n.names)))
    return out


def rewrite_live(code, global_names, import_names):
    tree = ast.parse(code)
    fn = tree.body[0]
    lines = code.splitlines(keepends=True)
    func_globals = {x for node in ast.walk(fn) if isinstance(node, ast.Global) for x in node.names}
    locals_ = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            locals_.add(node.id)
        elif isinstance(node, ast.arg):
            locals_.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                locals_.add((a.asname or a.name).split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            locals_.add(node.name)
        elif isinstance(node, ast.comprehension):
            for y in ast.walk(node.target):
                if isinstance(y, ast.Name):
                    locals_.add(y.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not fn:
            locals_.add(node.name)
    locals_ -= func_globals

    edits = []
    for node in ast.walk(fn):
        if not isinstance(node, ast.Name):
            continue
        if node.id in import_names or node.id not in global_names or node.id in locals_:
            continue
        if isinstance(node.ctx, ast.Load) or (isinstance(node.ctx, ast.Store) and node.id in func_globals):
            edits.append((node.lineno, node.col_offset, node.end_col_offset, "_G()." + node.id))

    drop = {node.lineno for node in ast.walk(fn) if isinstance(node, ast.Global)}
    for ln, col_b, end_b, text in sorted(edits, key=lambda e: (e[0], -e[1])):
        line = lines[ln - 1]
        raw = line.encode("utf-8")
        col = len(raw[:col_b].decode("utf-8", "ignore"))
        end = len(raw[:end_b].decode("utf-8", "ignore"))
        lines[ln - 1] = line[:col] + text + line[end:]
    for ln in sorted(drop, reverse=True):
        lines[ln - 1] = ""
    return "".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", required=True)
    ap.add_argument("--names", required=True)
    ap.add_argument("--doc", default="Витягнуто з game_tracker.py.")
    ap.add_argument("--live", action="store_true")
    args = ap.parse_args()
    names = [n.strip() for n in args.names.split(",") if n.strip()]

    src = GT.read_text(encoding="utf-8")
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)

    funcs = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    missing = [n for n in names if n not in funcs]
    if missing:
        print("not found:", missing)
        return 1

    module_names = set()
    import_names = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                nm = (a.asname or a.name).split(".")[0]
                module_names.add(nm)
                mod = getattr(n, "module", None) or (a.name if isinstance(n, ast.Import) else "")
                if not str(mod).split(".")[0].startswith(LOCAL_PREFIXES):
                    import_names.add(nm)
    for n in tree.body:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    module_names.add(t.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            module_names.add(n.name)

    blocks = {n: "".join(lines[funcs[n].lineno - 1:funcs[n].end_lineno]) for n in names}
    header = '#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"""%s"""\nimport sys\n%s\n' % (
        args.doc, "\n".join(stdlib_imports(tree)))

    if args.live:
        body = "\n\n".join(rewrite_live(blocks[n], module_names, import_names).rstrip() + "\n" for n in names)
        mod = header + G_HELPER + "\n\n" + body
    else:
        used = set()
        for name in names:
            for node in ast.walk(funcs[name]):
                if isinstance(node, ast.Name):
                    used.add(node.id)
                elif isinstance(node, ast.arg):
                    used.add(node.arg)
        bind_names = sorted((used & module_names) - set(names) - import_names)
        ph = "\n".join("%s = None" % n for n in bind_names)
        body = "\n\n".join(blocks[n].rstrip() + "\n" for n in names)
        mod = (header + "\n# Заповнюються bind() із game_tracker.py:\n" + (ph + "\n" if ph else "")
               + "\n\ndef bind(ns, names):\n    for n in names:\n        globals()[n] = ns[n]\n\n\n" + body)

    (ROOT / args.module).write_text(mod, encoding="utf-8")

    for name in sorted(names, key=lambda n: funcs[n].lineno, reverse=True):
        a, b = funcs[name].lineno, funcs[name].end_lineno
        del lines[a - 1:b]
    out = "".join(lines)

    mod_name = args.module[:-3]
    imp = "import %s\nfrom %s import (%s)\n" % (mod_name, mod_name, ",\n    ".join(names))
    marker = "import ledger_fx\n"
    assert marker in out
    out = out.replace(marker, marker + imp, 1)

    if not args.live:
        binding = "%s.bind(globals(), %r)\n" % (mod_name, bind_names)
        marker2 = "def main():"
        assert marker2 in out
        out = out.replace(marker2, binding + "\n\n" + marker2, 1)

    GT.write_text(out, encoding="utf-8")
    print("moved:", ", ".join(names))
    print("live:", args.live, "| game_tracker lines:", len(out.splitlines()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
