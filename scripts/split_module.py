#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Переносить набір top-level функцій з game_tracker.py в окремий модуль.

Тіла функцій переносяться дослівно. Імпорти беруться з game_tracker.py
(лише stdlib). Імена, які лишились глобальними, оголошуються як None і
заповнюються bind(ns, names) із game_tracker.py — тому статичний аналіз
(ruff F821) чистий, а поведінка ідентична.

Usage: python scripts/split_module.py --module ledger_reports.py --names a,b,c
"""
import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GT = ROOT / "game_tracker.py"

LOCAL_PREFIXES = ("ledger_", "game_tracker", "license", "platforms", "taobao",
                  "remote_proxy", "desktop", "ui")


def stdlib_imports(tree):
    out = []
    for n in tree.body:
        if isinstance(n, ast.Import):
            names = [a for a in n.names]
            keep = [a for a in names if not a.name.split(".")[0].startswith(LOCAL_PREFIXES)]
            if keep:
                out.append("import " + ", ".join(a.name + (" as " + a.asname if a.asname else "") for a in keep))
        elif isinstance(n, ast.ImportFrom):
            mod = n.module or ""
            if mod.split(".")[0].startswith(LOCAL_PREFIXES) or mod.split(".")[0] in ("__future__",):
                continue
            names = ", ".join(a.name + (" as " + a.asname if a.asname else "") for a in n.names)
            out.append("from %s import %s" % (mod, names))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", required=True)
    ap.add_argument("--names", required=True)
    ap.add_argument("--doc", default="Витягнуто з game_tracker.py.")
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

    blocks = {n: "".join(lines[funcs[n].lineno - 1:funcs[n].end_lineno]) for n in names}

    module_names = set()
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                module_names.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    module_names.add(t.id)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            module_names.add(n.target.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            module_names.add(n.name)

    used = set()
    for name in names:
        for node in ast.walk(funcs[name]):
            if isinstance(node, ast.Name):
                used.add(node.id)
            elif isinstance(node, ast.arg):
                used.add(node.arg)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for a in node.names:
                    used.add((a.asname or a.name).split(".")[0])

    import_block = "\n".join(stdlib_imports(tree))
    imported_names = set()
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                imported_names.add((a.asname or a.name).split(".")[0])

    bind_names = sorted((used & module_names) - set(names) - imported_names)

    body_ph = "\n".join("%s = None" % n for n in bind_names)
    mod = (
        "#!/usr/bin/env python3\n"
        "# -*- coding: utf-8 -*-\n"
        '"""%s"""\n' % args.doc
        + import_block
        + "\n\n# Заповнюються bind() із game_tracker.py (див. кінець game_tracker.py):\n"
        + (body_ph + "\n" if body_ph else "")
        + "\n\ndef bind(ns, names):\n"
        "    \"\"\"Підставляє глобальні імена game_tracker.py у namespace цього модуля.\"\"\"\n"
        "    for n in names:\n"
        "        globals()[n] = ns[n]\n\n\n"
        + "\n\n".join(blocks[n].rstrip() + "\n" for n in names)
    )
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

    binding = "%s.bind(globals(), %r)\n" % (mod_name, bind_names)
    marker2 = "def main():"
    assert marker2 in out
    out = out.replace(marker2, binding + "\n\n" + marker2, 1)

    GT.write_text(out, encoding="utf-8")
    print("moved:", ", ".join(names))
    print("bind (%d): %s" % (len(bind_names), ", ".join(bind_names)))
    print("game_tracker lines:", len(out.splitlines()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
