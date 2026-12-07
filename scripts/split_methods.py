#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Переносить методи Handler у mixin-модуль.

Тіла методів переносяться дослівно (метод уже має відступ 4 — рівно як тіло
класу). Глобальні імена game_tracker.py замінюються на живий доступ через
_G().<name>, тому модуль бачить актуальний стан, а не копію на момент bind.

Usage:
  python scripts/split_methods.py --module ledger_api_get.py --mixin GetRoutes \
      --methods _route_get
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

HEADER = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""{doc}"""
import sys
{imports}


def _G():
    """Модуль game_tracker.py (живий стан застосунку).

    Скрипт може бути запущений як __main__, тести імпортують його як
    game_tracker — обидва варіанти мають повертати один і той самий модуль.
    """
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


RE_GLOBALS_SET = re.compile(r'globals\(\)\[["\']([A-Za-z_][\w]*)["\']\]\s*=\s*(.+)$', re.M)


def rewrite_globals(raw_method, global_names, import_names):
    """Повертає текст методу (відступ 4), де глобальні імена -> _G().name."""
    raw_method = RE_GLOBALS_SET.sub(lambda m: 'setattr(_G(), "%s", %s)' % (m.group(1), m.group(2)),
                                    raw_method)
    wrapped = "class _W:\n" + raw_method
    tree = ast.parse(wrapped)
    lines = wrapped.splitlines(keepends=True)
    method = tree.body[0].body[0]

    func_globals = {x for node in ast.walk(method) if isinstance(node, ast.Global) for x in node.names}
    locals_ = set()
    for node in ast.walk(method):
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
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not method:
            locals_.add(node.name)

    locals_ -= func_globals

    edits = []
    for node in ast.walk(method):
        if not isinstance(node, ast.Name):
            continue
        if node.id in import_names or node.id not in global_names or node.id in locals_:
            continue
        if isinstance(node.ctx, ast.Load) or (isinstance(node.ctx, ast.Store) and node.id in func_globals):
            edits.append((node.lineno, node.col_offset, node.end_col_offset, "_G()." + node.id))

    drop = set()
    for node in ast.walk(method):
        if isinstance(node, ast.Global):
            drop.add(node.lineno)

    # ast col_offset — це зсув у БАЙТАХ UTF-8, а не в символах: конвертуємо,
    # інакше на рядках із кирилицею правка з'їжджає в середину токена.
    for ln, col_b, end_b, text in sorted(edits, key=lambda e: (e[0], -e[1])):
        line = lines[ln - 1]
        raw = line.encode("utf-8")
        col = len(raw[:col_b].decode("utf-8", "ignore"))
        end = len(raw[:end_b].decode("utf-8", "ignore"))
        lines[ln - 1] = line[:col] + text + line[end:]
    for ln in sorted(drop, reverse=True):
        lines[ln - 1] = ""

    return "".join(lines[1:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", required=True)
    ap.add_argument("--mixin", required=True)
    ap.add_argument("--methods", required=True)
    ap.add_argument("--doc", default="Методи HTTP-обробника. Витягнуто з game_tracker.py.")
    args = ap.parse_args()
    names = [n.strip() for n in args.methods.split(",") if n.strip()]

    src = GT.read_text(encoding="utf-8")
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)

    handler = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Handler")
    meths = {m.name: m for m in handler.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}
    missing = [n for n in names if n not in meths]
    if missing:
        print("methods not found:", missing)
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
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    module_names.add(t.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            module_names.add(n.name)

    chunks = []
    for name in names:
        m = meths[name]
        raw = "".join(lines[m.lineno - 1:m.end_lineno])
        chunks.append(rewrite_globals(raw, module_names, import_names).rstrip() + "\n")

    mod = HEADER.format(doc=args.doc, imports="\n".join(stdlib_imports(tree)))
    mod += "class %s:\n" % args.mixin
    mod += "\n\n".join(chunks)
    (ROOT / args.module).write_text(mod, encoding="utf-8")

    for name in sorted(names, key=lambda n: meths[n].lineno, reverse=True):
        a, b = meths[name].lineno, meths[name].end_lineno
        del lines[a - 1:b]
    out = "".join(lines)

    mod_name = args.module[:-3]
    cls = "from %s import %s\n" % (mod_name, args.mixin)
    marker = "import ledger_fx\n"
    out = out.replace(marker, marker + cls, 1)

    m = re.search(r"^class Handler\(([^)]*)\):", out, re.M)
    assert m, "Handler base not found"
    out = out[:m.start()] + "class Handler(%s, %s):" % (args.mixin, m.group(1)) + out[m.end():]

    GT.write_text(out, encoding="utf-8")
    print("moved methods:", ", ".join(names))
    print("game_tracker lines:", len(out.splitlines()))
    return 0


if __name__ == "__main__":
    sys.exit(main())